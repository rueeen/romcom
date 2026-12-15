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

    def test_grupos_reales(self):
        sprite = Image.new("RGBA", (10, 10), "red")
        cases = {
            "Characters set 1/Ayanami/Ayanami_Angry_2.png": ("Ayanami", "2", "Angry"),
            "Characters set 1/Ayanami/Ayanami_Smile.png": ("Ayanami", "1", "Smile"),
            "Hiyori_1080p_PNG/hiyori_outing_angrysmile.png": (
                "hiyori",
                "outing",
                "angrysmile",
            ),
            "Hiyori_1080p_PNG/hiyori_schoolsummer_blushtalking.png": (
                "hiyori",
                "schoolsummer",
                "blushtalking",
            ),
            "Hiyori_1080p_PNG/hiyori_schoolwinter_normal.png": (
                "hiyori",
                "schoolwinter",
                "normal",
            ),
            "png/angry.PNG": ("png_suelto", "1", "angry"),
            "png/annoyed_2.PNG": ("png_suelto", "2", "annoyed"),
            "png/smile.PNG": ("png_suelto", "1", "smile"),
            "png/normal.PNG": ("png_suelto", "1", "normal"),
            "lacie/lc_neutral.png": ("lacie", "1", "neutral"),
            "lacie/lc_blush2.png": ("lacie", "1", "blush2"),
            "liz_png/Liz_home/Liz_home_angry.png": ("liz", "home", "angry"),
            "png/maomao_front.png": ("maomao", "front", ""),
        }
        for name in cases:
            self.save(name, sprite)
        self.save("lacie/cover.png", sprite)
        self.save(
            "Noraneko_Backgrounds_Pack_3/Temple_Summer_Day.png",
            Image.new("RGB", (15, 10)),
        )
        for pack in ("SchoolMiniPack_4K", "SchoolMiniPack_1080p_PNG"):
            self.save(pack + "/smp_roof_day2.png", Image.new("RGB", (16, 9)))
        n.main(["inventario", "--resumen"])
        rows = {r["ruta"].split("/", 1)[1]: r for r in json.loads(n.INV.read_text())}
        for name, expected in cases.items():
            with self.subTest(name=name):
                r = rows[name]
                self.assertEqual(r["tipo"], "sprite")
                self.assertEqual((r["personaje"], r["pose"], r["expresion"]), expected)
        self.assertTrue(rows["png/normal.PNG"]["incluir"])
        self.assertFalse(rows["png/smile.PNG"]["incluir"])
        self.assertEqual(rows["png/normal.PNG"]["notas"], "sin neutral, revisar")
        self.assertFalse(rows["lacie/cover.png"]["incluir"])
        self.assertEqual(rows["lacie/cover.png"]["notas"], "portada del pack")
        self.assertEqual(
            rows["Noraneko_Backgrounds_Pack_3/Temple_Summer_Day.png"]["tipo"], "fondo"
        )
        self.assertTrue(rows["SchoolMiniPack_1080p_PNG/smp_roof_day2.png"]["incluir"])
        self.assertFalse(rows["SchoolMiniPack_4K/smp_roof_day2.png"]["incluir"])
        self.assertEqual(
            rows["SchoolMiniPack_4K/smp_roof_day2.png"]["notas"], "duplicado 4K"
        )

    def test_licencia(self):
        self.save("lacie/lc_neutral.png", self.body)
        self.save("otro/otro_normal.png", self.body)
        note = "Character is owned by an artist from the series Pandora Hearts."
        (n.RAW / "lacie/note.txt").write_text(note)
        n.main(["inventario"])
        path = n.WORK / "packs.json"
        packs = json.loads(path.read_text())
        self.assertEqual(packs["lacie"]["licencia"], note)
        self.assertFalse(json.loads(n.INV.read_text())[0]["incluir"])
        packs["otro"]["franquicia"] = "Serie"
        path.write_text(json.dumps(packs))
        n.main(["sprites", "--si"])
        self.http.assert_not_called()
        n.main(["inventario", "--rehacer"])
        self.assertFalse(any(r["incluir"] for r in json.loads(n.INV.read_text())))

    def test_bases(self):
        n.api.BASES.mkdir()
        for name in [
            "F_01.jpeg",
            "M_123.PNG",
            "smp_roof_day2.png",
            "M_1.jpg",
            "f_01.png",
            "F_1234.png",
            "note.txt",
        ]:
            (n.api.BASES / name).touch()
        (n.api.BASES / "F_12.png").mkdir()
        with patch("builtins.print") as info:
            self.assertEqual([p.stem for p in n.api.bases(None)], ["F_01", "M_123"])
            self.assertIn("Ignorados 4", info.call_args.args[0])

    def test_tope(self):
        from argparse import Namespace

        args = Namespace(
            batch=False,
            rehacer=True,
            limit=None,
            dry_run=False,
            si=True,
            sin_tope=False,
        )
        with patch("builtins.input", return_value="s") as ask, self.assertRaises(
            SystemExit
        ):
            n.api.ejecutar("test", [None] * 301, args)
        self.assertIn("301", ask.call_args.args[0])
        self.http.assert_not_called()
        with patch("builtins.input", return_value="301") as ask:
            n.batch.confirmar_tope(301, args)
            args.sin_tope = True
            n.batch.confirmar_tope(400, args)
            ask.assert_called_once()

    def test_fondos_local(self):
        self.save("Pack/Sala.png", Image.new("RGB", (16, 9), "black"))
        n.main(["inventario"])
        (n.WORK / "filtro_fondo.json").write_bytes(
            (Path(__file__).parent / "normalizar/filtro_fondo.json").read_bytes()
        )
        dest = n.OUT / "fondos/Sala.png"
        with patch.dict(os.environ, GEMINI_API_KEY=""):
            n.main(["fondos", "--local", "--dry-run"])
            self.assertFalse(dest.exists())
            n.main(["fondos", "--local"])
            with Image.open(dest) as im:
                self.assertEqual(im.size, (1920, 1080))
                self.assertGreater(im.getextrema()[0][0], 0)
            n.main(["revisar"])
            self.assertTrue((n.WORK / "revision/fondos.png").exists())
            before = dest.stat().st_mtime_ns
            n.main(["fondos", "--local"])
            self.assertEqual(dest.stat().st_mtime_ns, before)
            n.main(["fondos", "--local", "--rehacer"])
            self.assertNotEqual(dest.stat().st_mtime_ns, before)
        self.http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
