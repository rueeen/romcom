"""Pruebas de los CLI con Files y Batch servidos exclusivamente en loopback."""

import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from PIL import Image


def image(data):
    return {
        "candidates": [
            {
                "content": {
                    "parts": [{"inlineData": {"data": base64.b64encode(data).decode()}}]
                }
            }
        ]
    }


def parts(row):
    return row["request"]["contents"][0]["parts"]


class Gemini(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, **headers):
        self.send_response(200)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(obj if isinstance(obj, bytes) else json.dumps(obj).encode())

    def do_POST(self):
        s = self.server
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/upload/v1beta/files":
            assert self.headers["X-Goog-Upload-Command"] == "start"
            assert json.loads(body)["file"]["displayName"]
            return self.reply({}, **{"X-Goog-Upload-URL": s.url + "/session"})
        if self.path == "/session":
            assert self.headers["X-Goog-Upload-Command"] == "upload, finalize"
            name = "files/" + str(len(s.files))
            s.files[name] = body
            return self.reply({"file": {"name": name, "uri": s.url + "/" + name}})
        if self.path.endswith(":generateContent"):
            part = json.loads(body)["contents"][0]["parts"][0]
            return self.reply(image(base64.b64decode(part["inline_data"]["data"])))
        if self.path.endswith(":batchGenerateContent"):
            config = json.loads(body)["batch"]
            assert config["displayName"].startswith("romcom-")
            rows = [
                json.loads(line)
                for line in s.files[config["inputConfig"]["fileName"]].splitlines()
            ]
            i = len(s.jobs)
            s.jobs.append(rows)
            s.polls.append(0)
            return self.reply(
                {"name": f"batches/{i}", "metadata": {"state": "BATCH_STATE_PENDING"}}
            )
        if self.path.endswith(":cancel"):
            s.cancelled = True
            return self.reply({})
        self.send_error(404)

    def do_GET(self):
        s = self.server
        if self.path.startswith("/v1beta/batches/"):
            i = int(self.path.split("/")[-1])
            s.polls[i] += 1
            meta = {"state": "BATCH_STATE_RUNNING"}
            if s.cancelled:
                meta["state"] = "BATCH_STATE_CANCELLED"
            elif s.polls[i] >= 2:
                meta = {
                    "state": "BATCH_STATE_SUCCEEDED",
                    "output": {"responsesFile": f"files/result{i}"},
                }
            return self.reply({"metadata": meta})
        if self.path.startswith("/download/v1beta/files/result") and self.path.endswith(
            ":download?alt=media"
        ):
            i = int(self.path.split("result")[1].split(":")[0])
            output = []
            for row in reversed(s.jobs[i]):
                uri = parts(row)[0]["file_data"]["file_uri"]
                data = s.files[uri.removeprefix(s.url + "/")]
                result = {"key": row["key"], "response": image(data)}
                if row["key"] == s.fail:
                    result = {"key": s.fail, "error": {"message": "bloqueo"}}
                output.append(json.dumps(result))
            return self.reply(("\n".join(output)).encode())
        self.send_error(404)


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        repo = Path(__file__).resolve().parent
        for file in [
            "normalizar.py",
            "personaje.py",
            "gemini_batch.py",
            "batch.py",
            "normalizar/prompt_sprite.txt",
            "normalizar/prompt_fondo.txt",
        ]:
            (self.root / file).parent.mkdir(exist_ok=True)
            shutil.copy(repo / file, self.root / file)
        s = self.s = ThreadingHTTPServer(("127.0.0.1", 0), Gemini)
        s.files, s.jobs, s.polls, s.fail, s.cancelled = {}, [], [], None, False
        s.url = f"http://127.0.0.1:{s.server_port}"
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        Thread(target=s.serve_forever, args=(0.05,), daemon=True).start()

    def cli(self, command):
        env = dict(
            os.environ,
            GEMINI_BASE_URL=self.s.url + "/v1beta",
            GEMINI_API_KEY="test-secret",
            NO_PROXY="127.0.0.1",
            no_proxy="127.0.0.1",
            GEMINI_IMAGE_MODEL="mock",
            GEMINI_CG_MODEL="mock",
        )
        result = subprocess.run(
            [sys.executable, "-B", *command.split()],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def sprites(self, n=1):
        ref = self.root / "estilo_referencia/personaje_a.png"
        ref.parent.mkdir()
        Image.new("RGB", (40, 80), "orange").save(ref)
        for i in range(n):
            path = self.root / f"assets_crudos/P{i}/P{i}_default.png"
            path.parent.mkdir(parents=True)
            im = Image.new("RGBA", (60, 120))
            im.paste((150, 0, i, 255), (10, 10, 50, 110))
            im.save(path)
        rows = [
            dict(
                ruta=f"assets_crudos/P{i}/P{i}_default.png",
                tipo="sprite",
                personaje=f"P{i}",
                pose="base",
                expresion="default",
                incluir=True,
                canonica=True,
                id_destino="",
                notas="",
            )
            for i in range(n)
        ]
        (self.root / "normalizar/inventario.json").write_text(json.dumps(rows))
        return self.root / "normalizar/salida/sprites/P0_base.png"

    def collect(self):
        self.assertIn("en curso", self.cli("batch.py estado"))
        self.cli("batch.py recoger")

    def test_same_png(self):
        path = self.sprites()
        self.cli("normalizar.py sprites --si")
        expected = path.read_bytes()
        path.unlink()
        self.cli("normalizar.py sprites --si --batch --copiar-a-bases")
        self.collect()
        self.assertEqual(path.read_bytes(), expected)
        self.assertEqual((self.root / "bases" / path.name).read_bytes(), expected)
        with Image.open(path) as im:
            self.assertEqual(im.size, (900, 1350))
        for p in (self.root / "batch").glob("*.json"):
            self.assertNotIn("test-secret", p.read_text())

    def test_retry(self):
        path = self.sprites(2)
        self.s.fail = path.relative_to(self.root).as_posix()
        self.cli("normalizar.py sprites --batch --si")
        self.collect()
        self.assertFalse(path.exists())
        self.assertTrue(path.with_name("P1_base.png").exists())
        self.assertIn("bloqueo", (self.root / "normalizar/log.csv").read_text())
        self.cli("batch.py reintentar 0 --si")
        self.assertEqual([r["key"] for r in self.s.jobs[1]], [self.s.fail])
        self.s.fail = None
        self.collect()
        self.assertTrue(path.exists())

    def test_idempotent(self):
        path = self.sprites()
        self.cli("normalizar.py sprites --batch --si")
        self.collect()
        log = self.root / "normalizar/log.csv"
        before = path.stat().st_mtime_ns, log.read_bytes()
        self.cli("batch.py recoger --todos")
        self.assertEqual(before, (path.stat().st_mtime_ns, log.read_bytes()))

    def test_pending(self):
        self.sprites()
        self.cli("normalizar.py sprites --batch --dry-run")
        self.assertFalse((self.root / "batch").exists())
        for _ in range(2):
            self.cli("normalizar.py sprites --batch --si")
        self.assertEqual(len(self.s.jobs), 1)
        self.assertIn("cancelado", self.cli("batch.py cancelar 0"))

    def test_cache(self):
        self.sprites(10)
        self.cli("normalizar.py sprites --batch --si")
        ref = (self.root / "estilo_referencia/personaje_a.png").read_bytes()
        self.assertEqual(list(self.s.files.values()).count(ref), 1)
        self.assertEqual(len(self.s.jobs[0]), 10)
        self.assertEqual(
            len({parts(r)[1]["file_data"]["file_uri"] for r in self.s.jobs[0]}), 1
        )

    def test_expiry_and_cleanup(self):
        self.sprites(2)
        self.cli("normalizar.py sprites --batch --si --limit 1")
        self.collect()
        folder = self.root / "batch"
        jobs = folder / "trabajos.json"
        history = json.loads(jobs.read_text())
        history["batches/0"]["descargado"] -= 8 * 86400
        jobs.write_text(json.dumps(history))
        cache = folder / "archivos.json"
        files = json.loads(cache.read_text())
        for entry in files.values():
            entry["subido_en"] -= 46 * 3600
        cache.write_text(json.dumps(files))
        self.cli("normalizar.py sprites --batch --si")
        ref = (self.root / "estilo_referencia/personaje_a.png").read_bytes()
        self.assertEqual(list(self.s.files.values()).count(ref), 2)
        self.cli("batch.py limpiar")
        self.assertEqual(list(json.loads(jobs.read_text())), ["batches/1"])
        self.assertFalse(list((folder / "preparados").iterdir()))

    def test_personaje_wait_limit(self):
        (self.root / "bases").mkdir()
        Image.new("RGB", (50, 100), "red").save(self.root / "bases/F_09.png")
        self.cli(
            "personaje.py todo --chars F_09 --expr amor --ropa cita --batch --si --esperar --intervalo 1 --limit 3"
        )
        self.assertEqual(list(map(len, self.s.jobs)), [2, 1])
        self.assertTrue((self.root / "salida/F_09/sprites/F_09_cita_amor.png").exists())

    def test_days(self):
        folder = self.root / "assets_crudos/fondos/Train"
        folder.mkdir(parents=True)
        for variant in ["Day", "Night", "Day_Rain"]:
            Image.new("RGB", (160, 90), "purple").save(folder / f"Train_{variant}.png")
        self.cli("normalizar.py inventario")
        self.cli("normalizar.py fondos --batch --esperar --intervalo 1 --si")
        self.assertEqual(list(map(len, self.s.jobs)), [1, 2])
        day = (self.root / "normalizar/salida/fondos/Train/Train_Day.png").read_bytes()
        for row in self.s.jobs[1]:
            uri = parts(row)[1]["file_data"]["file_uri"]
            self.assertEqual(self.s.files[uri.removeprefix(self.s.url + "/")], day)

    def test_personaje(self):
        (self.root / "bases").mkdir()
        Image.new("RGB", (50, 100), "red").save(self.root / "bases/F_09.png")
        cmd = "personaje.py todo --chars F_09 --expr amor --ropa cita --batch --si"
        self.cli(cmd)
        self.assertEqual(list(map(len, self.s.jobs)), [2])
        self.collect()
        self.cli(cmd)
        self.assertEqual(len(self.s.jobs), 2)
        self.collect()
        self.assertTrue((self.root / "salida/F_09/cg/F_09_final.png").exists())
        self.assertIn("expresiones", (self.root / "log_generacion.csv").read_text())
        self.cli("batch.py limpiar")
        self.assertEqual(
            len(json.loads((self.root / "batch/trabajos.json").read_text())), 2
        )

    def test_ref_batch(self):
        base = self.root / "bases/F_09.png"
        ref = self.root / "referencias_poses/pose.png"
        for path, color in [(base, "red"), (ref, "blue")]:
            path.parent.mkdir()
            Image.new("RGB", (10, 10), color).save(path)
        config = {
            "F_09": {
                "poses": {
                    name: {"ref": "referencias_poses/pose.png", "desc": name}
                    for name in ["uno", "dos"]
                }
            }
        }
        (self.root / "personajes.json").write_text(json.dumps(config))
        self.assertIn("F_09/uno", self.cli("personaje.py poses --listar-refs"))
        self.cli("personaje.py poses --batch --si")
        self.assertEqual(list(self.s.files.values()).count(ref.read_bytes()), 1)
        self.assertEqual(len(self.s.jobs[0]), 2)
        for row in self.s.jobs[0]:
            images = [
                self.s.files[p["file_data"]["file_uri"].removeprefix(self.s.url + "/")]
                for p in parts(row)[:-1]
            ]
            self.assertEqual(images, [ref.read_bytes(), base.read_bytes()])
            self.assertTrue(parts(row)[-1]["text"].startswith("Edit the FIRST image"))
            self.assertEqual(
                row["request"]["generationConfig"]["imageConfig"]["aspectRatio"], "3:4"
            )

    def test_pose_batch_casual_jpeg(self):
        base = self.root / "bases/F_07.png"
        casual = self.root / "salida/F_07/atuendos/F_07_casual.jpeg"
        for path, color in [(base, "red"), (casual, "blue")]:
            path.parent.mkdir(parents=True)
            Image.new("RGB", (10, 10), color).save(path)
        config = {"F_07": {"poses": {"quieta": "standing still"}}}
        (self.root / "personajes.json").write_text(json.dumps(config))
        self.cli("personaje.py poses --chars F_07 --batch --si")
        first = parts(self.s.jobs[0][0])[0]["file_data"]
        self.assertEqual(first["mime_type"], "image/jpeg")
        key = first["file_uri"].removeprefix(self.s.url + "/")
        self.assertEqual(self.s.files[key], casual.read_bytes())

    def test_pose_swap_batch_filtrada(self):
        base = self.root / "bases/F_01.png"
        casual = self.root / "salida/F_01/atuendos/F_01_casual.jpeg"
        ref = self.root / "referencias_poses/pose.png"
        for path, color in [(base, "red"), (casual, "blue"), (ref, "green")]:
            path.parent.mkdir(parents=True)
            Image.new("RGB", (10, 10), color).save(path)
        poses = {
            "otra": "standing",
            "relajada": {
                "ref": "referencias_poses/pose.png",
                "desc": "arms behind head",
            },
        }
        (self.root / "personajes.json").write_text(
            json.dumps({"F_01": {"poses": poses}})
        )
        dest = self.root / "salida/F_01/poses/F_01_pose_relajada.png"
        dest.parent.mkdir()
        dest.touch()
        self.cli(
            "personaje.py poses --chars F_01 --pose relajada --rehacer --batch --si"
        )
        (row,) = self.s.jobs[0]
        self.assertEqual(row["key"], dest.relative_to(self.root).as_posix())
        first, second, prompt = parts(row)
        for part, expected in [(first, ref), (second, casual)]:
            uri = part["file_data"]["file_uri"]
            self.assertEqual(
                self.s.files[uri.removeprefix(self.s.url + "/")], expected.read_bytes()
            )
        self.assertIn("Edit the FIRST image", prompt["text"])
        self.assertIn("Pose and expression: arms behind head.", prompt["text"])
