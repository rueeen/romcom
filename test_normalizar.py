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

    def manual_sprites(self, name, pose, path, face=None, ident=""):
        # El comando histórico sprites admite inventarios escritos a mano.
        row = dict(
            ruta="assets_crudos/" + path,
            tipo="sprite",
            personaje=name,
            pose=pose,
            expresion="",
            incluir=True,
            canonica=True,
            id_destino=ident,
            notas="",
        )
        rows = [row]
        if face:
            rows.append(
                dict(
                    row,
                    ruta="assets_crudos/" + face,
                    tipo="cara",
                    expresion="default",
                    incluir=False,
                )
            )
        n.INV.write_text(json.dumps(rows))

    def test_sprite(self):
        path = "Veronika_png/arms_back_png/arms_back_Neutral.png"
        self.save(path, self.body)
        self.manual_sprites("Veronika", "arms_back", path, ident="F_09")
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
        self.manual_sprites(
            "Abigail", "hand-on-hip", "Abigail/png/Abigail_hand-on-hip.png", path
        )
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
        self.manual_sprites("Pack", "base", "Pack/Pack_default.png")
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
                "fondos/Train/Train_" + s + ".png",
                Image.new("RGB", (160, 90), "purple"),
            )
        n.main(["inventario"])
        n.main(["fondos", "--si", "--limit", "1"])
        with Image.open(n.OUT / "fondos/Train/Train_Day.png") as im:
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
        expected = {
            "Veronika_png/arms_back_png/arms_back_Neutral.png": "Veronika_arms_back",
            "png/Abigail_hand-on-hip.png": "Abigail_hand-on-hip",
            "Hiyori_1080p_PNG/hiyori_outing_angrysmile.png": "Hiyori_outing",
            "Hiyori_1080p_PNG/hiyori_schoolsummer_normal.png": "Hiyori_schoolsummer",
            "Hiyori_1080p_PNG/hiyori_schoolwinter_default.png": "Hiyori_schoolwinter",
            "Characters set 1/Ayanami/Ayanami_Angry_2.png": "Characters set 1_Ayanami_2",
            "Characters set 1/Ayanami/Ayanami_Smile.png": "Characters set 1_Ayanami_1",
            "png/Lea_3.png": "Lea_3",
            "png/maomao_front.png": "maomao_front",
            "png/normal.PNG": "png_suelto_1",
            "png/annoyed_2.PNG": "png_suelto_2",
            "liz_png/Liz_home/Liz_home_angry.png": "liz_home",
            "lacie/lc_neutral.png": "lacie_1",
            "Coral/coral_default.png": "Coral_1",
        }
        for path in expected:
            self.save("personajes/" + path, Image.new("RGBA", (10, 10), "red"))
        for path in [
            "png/faces/Abigail_face-default.png",
            "png/angry.PNG",
            "png/smile.PNG",
            "png/Lea_3.webp",
            "png/png_50/Lea_4.png",
            "png/Lea_5_50.png",
            "lacie/cover.png",
            "lacie/lc_blush.png",
            "Veronika_png/arms_back_png/arms_back_Angry.png",
            "Coral/coral_smile.png",
            "Characters set 1/Ayanami/Ayanami_Angry.png",
            "Hiyori_1080p_PNG/hiyori_schoolsummer_blushtalking.png",
        ]:
            self.save("personajes/" + path, Image.new("RGBA", (10, 10), "blue"))
        n.main(["poses-extraer"])
        folder = n.ROOT / "referencias_poses"
        self.assertEqual(
            {p.stem for p in folder.glob("*.png")}, set(expected.values()) | {"hoja"}
        )
        index = (folder / "indice.md").read_text()
        for name in expected.values():
            self.assertIn(name + ".png", index)
            with Image.open(folder / (name + ".png")) as im:
                self.assertEqual(im.getpixel((0, 0)), (255, 0, 0, 255))
        self.assertTrue((n.RAW / "personajes/lacie/cover.png").exists())
        self.http.assert_not_called()

    def test_pose_alta(self):
        self.save("personajes/png/Lea_1.PNG", Image.new("RGBA", (500, 1000), "red"))
        n.main(["poses-extraer", "--dry-run"])
        folder = n.ROOT / "referencias_poses"
        self.assertFalse(folder.exists())
        n.main(["poses-extraer"])
        with Image.open(folder / "Lea_1.png") as im:
            self.assertEqual(im.size, (384, 768))

    def test_licencia(self):
        self.save("fondos/Noraneko_Pack/Sala.png", Image.new("RGB", (10, 10), "blue"))
        self.save("personajes/lacie/lc_neutral.png", self.body)
        (n.RAW / "personajes/lacie/ReadMe.txt").write_text("Solo referencia")
        (n.RAW / "fondos/Noraneko_Pack/ReadMe.txt").write_text("Credit Noraneko Games")
        n.main(["inventario"])
        self.assertEqual([r["tipo"] for r in json.loads(n.INV.read_text())], ["fondo"])
        n.main(["creditos"])
        text = (n.WORK / "CREDITOS.md").read_text()
        self.assertIn("Credit Noraneko Games", text)
        self.assertNotIn("Solo referencia", text)

    def test_apariencia_txt(self):
        self.assertEqual(n.api.apariencia_txt({}), "")
        self.assertEqual(
            n.api.apariencia_txt({"apariencia": "green eyes"}),
            "The character MUST look exactly like this: green eyes.",
        )

    def test_apariencia_etapas(self):
        from argparse import Namespace

        args = Namespace(
            chars=None,
            ropa=["casual", "playa"],
            expr=["feliz"],
            pose=None,
            batch=False,
            dry_run=True,
        )
        ref = n.ROOT / "pose.png"
        ref.touch()
        cpj = {
            "apariencia": "green eyes; braids; outfit: stained overalls",
            "poses": {"gesto": {"ref": "pose.png", "desc": "wave"}, "otra": "smile"},
            "cgs": {"q80": "festival"},
        }
        full = (
            n.api.IDENTIDAD
            + " The character MUST look exactly like this: "
            + cpj["apariencia"]
            + "."
        )
        with patch.object(n.api, "config", return_value={"F_07": cpj}), patch.object(
            n.api, "bases", return_value=[n.api.BASES / "F_07.png"]
        ), patch.object(n.api, "ejecutar") as run:
            for stage in (
                "expresiones",
                "atuendos",
                "combinar",
                "poses",
                "eventos",
                "final",
            ):
                n.api.ETAPAS[stage](args)
                tasks = run.call_args.args[1]
                self.assertTrue(tasks, stage)
                for _, detail, _, prompt, *_ in tasks:
                    with self.subTest(stage=stage, detail=detail):
                        if stage == "atuendos" or (
                            stage == "combinar" and detail.startswith("playa/")
                        ):
                            self.assertIn(
                                n.api.IDENTIDAD
                                + " The character MUST look exactly like this: green eyes; braids.",
                                prompt,
                            )
                            self.assertNotIn("stained overalls", prompt)
                        else:
                            self.assertIn(full, prompt)
                        if detail == "pose/gesto":
                            self.assertIn(
                                "The final character MUST match this description: "
                                + cpj["apariencia"]
                                + ".",
                                prompt,
                            )
                            self.assertIn("must be completely replaced", prompt)

    def test_imagen_poses(self):
        base = n.api.BASES / "F_07.png"
        casual = n.ROOT / "salida/F_07/atuendos/F_07_casual.jpeg"
        casual.parent.mkdir(parents=True)
        casual.touch()
        custom = n.ROOT / "marco.png"
        cpj = {"imagen_poses": "marco.png"}
        with patch.object(n.api, "SALIDA", n.ROOT / "salida"):
            self.assertEqual(n.api.imagen_poses("F_07", {}, base), casual)
            self.assertEqual(n.api.imagen_poses("F_07", cpj, base), casual)
            custom.touch()
            self.assertEqual(n.api.imagen_poses("F_07", cpj, base), custom)

    def test_pose_con_referencia(self):
        from argparse import Namespace
        import base64

        n.api.BASES.mkdir()
        base = n.api.BASES / "F_01.png"
        Image.new("RGB", (10, 10), "red").save(base)
        ref = n.ROOT / "referencias_poses/pose.png"
        ref.parent.mkdir()
        Image.new("RGB", (10, 10), "blue").save(ref)
        args = Namespace(
            chars=None,
            pose=None,
            batch=False,
            rehacer=True,
            limit=None,
            dry_run=False,
            si=True,
            pausa=0,
            workers=1,
        )
        poses = {
            "ref": {"desc": "happy", "ref": "referencias_poses/pose.png"},
            "original": "smiling",
        }
        with patch.object(
            n.api, "config", return_value={"F_01": {"poses": poses}}
        ), patch.object(n.api, "SALIDA", n.ROOT / "salida"):
            n.api.etapa_poses(args)
            self.assertEqual(self.http.call_count, 2)
            parts = self.http.call_args_list[0].kwargs["json"]["contents"][0]["parts"]
            self.assertEqual(
                [base64.b64decode(p["inline_data"]["data"]) for p in parts[:-1]],
                [ref.read_bytes(), base.read_bytes()],
            )
            prompt = parts[-1]["text"]
            self.assertTrue(prompt.startswith("Edit the FIRST image"))
            self.assertNotIn("The final character MUST match", prompt)
            self.assertNotIn("must be completely replaced", prompt)
            self.assertIn("Pose and expression: happy.", prompt)
            self.assertIn("exactly two arms and two hands", prompt)
            self.assertNotIn("same pose, same size", prompt)
            self.assertTrue(prompt.endswith(n.api.ESTILO))
            original = self.http.call_args_list[1].kwargs["json"]["contents"][0][
                "parts"
            ]
            self.assertEqual(len(original), 2)
            self.assertEqual(
                base64.b64decode(original[0]["inline_data"]["data"]), base.read_bytes()
            )
            self.assertTrue(
                original[1]["text"].startswith("Redraw the attached character")
            )
            self.assertIn(n.api.SPRITE, original[1]["text"])
            self.assertNotIn("Edit the FIRST image", original[1]["text"])
            self.http.reset_mock()
            args.pose = ["ref"]
            poses["ref"]["ref"] = "referencias_poses/ausente.png"
            with patch("builtins.print") as info:
                n.api.etapa_poses(args)
                self.assertIn("ausente.png", str(info.call_args_list))
            self.http.assert_not_called()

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
        self.save("fondos/Pack/Sala.png", Image.new("RGB", (10, 10), "black"))
        self.save("fondos/Otro/Sala.png", Image.new("RGBA", (10, 10), (10, 10, 10, 0)))
        n.main(["inventario"])
        (n.WORK / "filtro_fondo.json").write_bytes(
            (Path(__file__).parent / "normalizar/filtro_fondo.json").read_bytes()
        )
        dest = n.OUT / "fondos/Pack/Sala.png"
        with patch.dict(os.environ, GEMINI_API_KEY=""):
            self.save("fondos/Extra/Sala.png", Image.new("RGB", (10, 10), "red"))
            n.main(["fondos", "--local", "--dry-run"])
            self.assertFalse(dest.exists())
            n.main(["fondos", "--local"])
            self.assertTrue((n.OUT / "fondos/Extra/Sala.png").exists())
            self.assertFalse((n.OUT / "fondos/Otro/Sala.png").exists())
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
