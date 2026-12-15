import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from PIL import Image
import normalizar as n


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        work = root / "normalizar"
        work.mkdir()
        for p in n.WORK.glob("prompt*.txt"):
            (work / p.name).write_bytes(p.read_bytes())
        for obj, kwargs in [
            (
                n,
                dict(
                    ROOT=root,
                    WORK=work,
                    RAW=root / "assets_crudos",
                    OUT=work / "salida",
                    INV=work / "inventario.json",
                    REF=root / "estilo_referencia",
                ),
            ),
            (n.api, dict(BASES=root / "bases", LOG=work / "log.csv", RAIZ=root)),
        ]:
            patches = patch.multiple(obj, **kwargs)
            patches.start()
            self.addCleanup(patches.stop)
        env = patch.dict(os.environ, GEMINI_API_KEY="mock")
        env.start()
        self.addCleanup(env.stop)

        def echo(url, json, **kwargs):
            first = json["contents"][0]["parts"][0]
            reply = Mock(status_code=200)
            reply.json.return_value = {"candidates": [{"content": {"parts": [first]}}]}
            return reply

        mock = patch.object(n.api.requests, "post", side_effect=echo)
        self.http = mock.start()
        self.addCleanup(mock.stop)
        self.body = Image.new("RGBA", (100, 200))
        self.body.paste("red", (20, 40, 80, 160))
        n.REF.mkdir()
        self.body.save(n.REF / "personaje_a.png")

    def save(self, name, im):
        p = n.RAW / name
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p)

    def test_sprite(self):
        base = "Veronika_png/arms_back_png/arms_back_"
        self.save(base + "Neutral.png", self.body)
        self.save(base + "Neutral.webp", self.body)
        self.save(base + "Neutral_50.png", self.body.resize((50, 100)))
        self.save(base + "Happy.png", self.body)
        n.main(["inventario", "--dry-run"])
        self.assertFalse(n.INV.exists())
        n.main(["inventario"])
        rows = json.loads(n.INV.read_text())
        self.assertEqual(len(rows), 2)
        (chosen,) = [r for r in rows if r["canonica"]]
        self.assertEqual(chosen["expresion"], "Neutral")
        self.assertTrue(chosen["ruta"].endswith("Neutral.png"))
        chosen["id_destino"] = "F_09"
        n.INV.write_text(json.dumps(rows))
        args = ["sprites", "--si", "--ids", "F_09"]
        n.main(args + ["--dry-run"])
        self.http.assert_not_called()
        n.main(args)
        n.main(args + ["--copiar-a-bases"])
        self.http.assert_called_once()
        with Image.open(n.api.BASES / "F_09.png") as im:
            self.assertEqual(im.size, (900, 1350))
            self.assertEqual(im.getbbox(), (150, 150, 750, 1350))
            self.assertEqual(im.getpixel((450, 750)), (255, 0, 0, 255))
        n.main(["revisar"])
        self.assertTrue((n.WORK / "revision/todos_juntos.png").exists())

    def test_layer(self):
        self.save("Abigail/png/Abigail_hand-on-hip.png", self.body)
        path = "Abigail/png/faces/Abigail_face-default.png"
        self.save(path, Image.new("RGBA", (5, 5)))
        n.main(["inventario"])
        n.main(["sprites", "--si"])
        self.http.assert_not_called()
        face = Image.new("RGBA", self.body.size)
        face.paste("blue", (40, 80, 60, 120))
        self.save(path, face)
        n.main(["sprites", "--si"])
        with Image.open(n.OUT / "sprites/Abigail_hand-on-hip.png") as im:
            self.assertEqual(im.getpixel((450, 750)), (0, 0, 255, 255))

    def test_retry(self):
        self.save("Pack/Pack_default.png", self.body)
        n.main(["inventario"])
        echo = self.http.side_effect
        busy = Mock(status_code=429, text="busy")
        busy.json.return_value = {}

        def retry(*args, **kwargs):
            return busy if self.http.call_count <= 2 else echo(*args, **kwargs)

        self.http.side_effect = retry
        with patch.object(n.api.time, "sleep") as wait:
            n.main(["sprites", "--si"])
        self.assertEqual([c.args[0] for c in wait.call_args_list], [10, 20])
        self.assertIn("Pack_base.png,ok", n.api.LOG.read_text())

    def test_background(self):
        for s in ("Night", "Day", "Day_Rain", "Transparent"):
            self.save(
                "Train/Train_" + s + ".png", Image.new("RGB", (160, 90), "purple")
            )
        n.main(["inventario"])
        n.main(["fondos", "--si", "--limit", "1"])
        with Image.open(n.OUT / "fondos/Train_Day.png") as im:
            self.assertEqual(im.size, (1920, 1080))
        n.main(["fondos", "--si"])
        parts = [
            call.kwargs["json"]["contents"][0]["parts"]
            for call in self.http.call_args_list
        ]
        self.assertEqual(list(map(len, parts)), [2, 3, 3])
        n.main(["creditos"])
        self.assertIn("SIN LICENCIA", (n.WORK / "CREDITOS.md").read_text())


if __name__ == "__main__":
    unittest.main()
