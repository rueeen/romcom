"""Gemini Files + Batch REST. El manifiesto conserva las recetas para reintentar."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
from collections import defaultdict
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parent
DIR = ROOT / "batch"
CACHE = DIR / "archivos.json"
JOBS = DIR / "trabajos.json"
COSTO_IMAGEN_BATCH = 0.0195
ACTIVE = {"pendiente", "en curso", "listo"}
STATES = {
    "BATCH_STATE_" + k: v
    for k, v in dict(
        UNSPECIFIED="pendiente",
        PENDING="pendiente",
        RUNNING="en curso",
        SUCCEEDED="listo",
        FAILED="fallido",
        CANCELLED="cancelado",
        EXPIRED="expirado",
    ).items()
}


def flags(parser):
    parser.add_argument("--batch", action="store_true")
    parser.add_argument("--esperar", action="store_true")
    parser.add_argument("--intervalo", type=int, default=60)


def validate(parser, args):
    if getattr(args, "esperar", False) and not args.batch:
        parser.error("--esperar requiere --batch")
    if getattr(args, "intervalo", 60) < 1:
        parser.error("--intervalo debe ser positivo")


def read(path):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else {}


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, obj):
    atomic(path, json.dumps(obj, ensure_ascii=False, indent=2).encode())


def record(job):
    jobs = read(JOBS)
    jobs[job["nombre"]] = job
    save(JOBS, jobs)


def base():
    return os.getenv(
        "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"
    ).rstrip("/")


def endpoint(prefix, resource):
    url = base()
    parts = urlsplit(url)
    root = f"{parts.scheme}://{parts.netloc}"
    return f"{root}/{prefix}{parts.path}/{resource}"


def http(method, url, headers=None, **kwargs):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Falta GEMINI_API_KEY")
    r = requests.request(
        method,
        url,
        headers={"x-goog-api-key": key, **(headers or {})},
        timeout=300,
        **kwargs,
    )
    if not r.ok:
        raise SystemExit(
            f'Gemini HTTP {r.status_code}: {r.text[:350].replace(key,"***")}'
        )
    return r


def upload(data, name, mime):
    r = http(
        "POST",
        endpoint("upload", "files"),
        {
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(data)),
            "X-Goog-Upload-Header-Content-Type": mime,
        },
        json={"file": {"displayName": name}},
    )
    url = r.headers["X-Goog-Upload-URL"]
    # La URL de la sesión ya autentica la segunda petición.
    r = requests.post(
        url,
        headers={
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
            "Content-Type": mime,
        },
        data=data,
        timeout=300,
    )
    if not r.ok:
        raise SystemExit(f"Falló la subida de {name}: HTTP {r.status_code}")
    return r.json()["file"]


def image_part(path, cache):
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    entry = cache.get(sha)
    if not entry or time.time() - entry["subido_en"] >= 46 * 3600:
        mime = {".png": "image/png", ".webp": "image/webp"}.get(
            path.suffix.lower(), "image/jpeg"
        )
        f = upload(data, path.name, mime)
        entry = cache[sha] = dict(
            name=f["name"], uri=f["uri"], mime=mime, subido_en=time.time()
        )
        save(CACHE, cache)
    return {"file_data": {"mime_type": entry["mime"], "file_uri": entry["uri"]}}


def relative(path):
    return path.relative_to(ROOT).as_posix()


def task(dest, prompt, images, aspect, model, kind="ninguno", **meta):
    return dict(
        destino=relative(dest),
        prompt=prompt,
        imagenes=list(map(relative, images)),
        aspecto=aspect,
        modelo=model,
        posproceso=kind,
        metadatos=meta,
    )


def line(t, cache):
    images = [ROOT / p for p in t["imagenes"]]
    if t["posproceso"] == "sprite":
        import normalizar

        face = t["metadatos"]["cara"]
        images = normalizar.preparar_imagenes(
            images[0],
            ROOT / face if face else None,
            images[1:],
            None,
            DIR / "preparados",
            True,
        )
    parts = [image_part(p, cache) for p in images] + [{"text": t["prompt"]}]
    return json.dumps(
        {
            "key": t["destino"],
            "request": {
                "contents": [{"parts": parts}],
                "generationConfig": {
                    "responseModalities": ["TEXT", "IMAGE"],
                    "imageConfig": {"aspectRatio": t["aspecto"]},
                },
            },
        }
    )


def create(script, stage, model, tasks, redo):
    cache = read(CACHE)
    payload = "".join(line(t, cache) + "\n" for t in tasks.values()).encode()
    name = f"romcom-{script}-{stage}-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    src = upload(payload, name + ".jsonl", "application/json")
    op = http(
        "POST",
        f"{base()}/models/{model.removeprefix('models/')}:batchGenerateContent",
        json={"batch": {"displayName": name, "inputConfig": {"fileName": src["name"]}}},
    ).json()
    job = dict(
        nombre=op["name"],
        script=script,
        etapa=stage,
        creado=time.time(),
        estado="pendiente",
        modelo=model,
        tareas=tasks,
        rehacer=redo,
    )
    record(job)
    print(f"Trabajo {job['nombre']} — python batch.py recoger {job['nombre']}")
    return job


def active_keys():
    return {
        k for j in read(JOBS).values() if j["estado"] in ACTIVE for k in j["tareas"]
    }


def confirmar_tope(n, args):
    total = getattr(args, "total_imagenes", 0) + n
    if total > 300 and not getattr(args, "sin_tope", False):
        respuesta = input(
            f"Esta corrida suma {total} imágenes. Escribe {total} para confirmar: "
        )
        if respuesta.strip() != str(total):
            raise SystemExit("Cancelado.")
    args.total_imagenes = total


def submit(script, stage, tasks, args):
    busy = active_keys()
    unique = {t["destino"]: t for t in tasks}
    excluded = busy.intersection(unique)
    if excluded:
        print(
            f"Excluidas {len(excluded)} solicitudes pendientes o listas para recoger."
        )
    pending = [t for k, t in unique.items() if k not in busy]
    pending = pending[: args.limit]
    cost = len(pending) * COSTO_IMAGEN_BATCH
    print(
        f"{stage}: {len(pending)} imágenes batch, US${cost:.4f}, ahorro US${cost:.4f}"
    )
    if args.dry_run:
        for t in pending:
            print("  ", t["destino"])
        return []
    if not pending:
        return []
    if script == "personaje":
        confirmar_tope(len(pending), args)
    if not args.si and input("¿Continuar? (s/n) ").strip().lower() != "s":
        raise SystemExit("Cancelado")
    groups = defaultdict(dict)
    for t in pending:
        groups[t["modelo"]][t["destino"]] = t
    jobs = [create(script, stage, m, g, args.rehacer) for m, g in groups.items()]
    if args.esperar:
        for job in jobs:
            wait(job, args.intervalo)
    return jobs


def refresh(job):
    if job["estado"] not in ACTIVE:
        return
    op = http("GET", base() + "/" + job["nombre"]).json()
    meta = op.get("metadata", {})
    state = meta.get(
        "state", "BATCH_STATE_FAILED" if op.get("error") else "BATCH_STATE_PENDING"
    )
    if state not in STATES:
        raise SystemExit(f"Estado desconocido: {state}")
    job["estado"] = STATES[state]
    if job["estado"] == "listo":
        output = meta.get("output") or op.get("response", {})
        if not output.get("responsesFile"):
            raise SystemExit("Gemini no proporcionó el archivo de resultados")
        job["archivo"] = output["responsesFile"]
    elif job["estado"] not in ACTIVE:
        job["fallidas"] = list(job["tareas"])
        if op.get("error"):
            print(op["error"])
    record(job)


def status(job):
    print(
        job["nombre"],
        job["estado"],
        len(job["tareas"]),
        "solicitudes,",
        int(time.time() - job["creado"]),
        "s transcurridos",
    )


def wait(job, interval):
    try:
        while True:
            refresh(job)
            status(job)
            if job["estado"] == "listo":
                return collect(job)
            if job["estado"] not in ACTIVE:
                raise SystemExit("El trabajo no terminó correctamente")
            time.sleep(interval)
    except KeyboardInterrupt:
        raise SystemExit(
            f"Consulta después con python batch.py recoger {job['nombre']}"
        )


def decode(row):
    if row.get("error"):
        raise ValueError(row["error"])
    response = row.get("response", {})
    candidates = response.get("candidates") or []
    for candidate in candidates:
        for part in candidate.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data") or {}
            if inline.get("data"):
                return base64.b64decode(inline["data"], validate=True)
    raise ValueError(
        response.get("promptFeedback")
        or [c.get("finishReason") for c in candidates]
        or "Sin imagen"
    )


def output(t, data, redo):
    dest = ROOT / t["destino"]
    meta = t["metadatos"]
    if redo or not dest.exists():
        if t["posproceso"] != "ninguno":
            from normalizar import postprocesar

            im = postprocesar(
                data, t["posproceso"], meta.get("altura"), meta.get("lienzo")
            )
            buf = io.BytesIO()
            im.save(buf, "PNG")
            data = buf.getvalue()
        atomic(dest, data)
    if meta.get("copiar_a_bases"):
        target = ROOT / "bases" / dest.name
        if redo or not target.exists():
            atomic(target, dest.read_bytes())


def collect(job, redo=False):
    import personaje

    if job["estado"] == "descargado" and not redo:
        return
    if job["estado"] not in ("listo", "descargado"):
        return
    tasks = job["tareas"]
    failed = []
    seen = set()

    def process(key, row):
        if not isinstance(key, str) or key not in tasks or key in seen:
            return
        seen.add(key)
        t = tasks[key]
        meta = t["metadatos"]
        try:
            output(t, decode(row), redo or job["rehacer"])
            state, msg = "ok", ""
        except Exception as e:
            state, msg = "error", str(e)
            failed.append(key)
            print(key, msg[:250])
        log = ROOT / (
            "normalizar/log.csv"
            if job["script"] == "normalizar"
            else "log_generacion.csv"
        )
        log.parent.mkdir(parents=True, exist_ok=True)
        personaje.registrar(
            meta.get("etapa", job["etapa"]),
            meta["pid"],
            meta["detalle"],
            Path(key).name,
            state,
            msg,
            log=log,
        )

    resource = job["archivo"] + ":download?alt=media"
    # Completar la transferencia antes de modificar salidas o logs.
    with tempfile.TemporaryFile(dir=DIR) as buf:
        with http("GET", endpoint("download", resource), stream=True) as r:
            for chunk in r.iter_content(1024 * 1024):
                buf.write(chunk)
        buf.seek(0)
        for raw in buf:
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                print("Línea JSONL inválida")
                continue
            if isinstance(row, dict):
                process(row.get("key"), row)
    for key in tasks.keys() - seen:
        process(key, {"error": "Sin respuesta para esta key"})
    job.update(estado="descargado", descargado=time.time(), fallidas=failed)
    record(job)
    ok = len(tasks) - len(failed)
    print(
        f"{job['nombre']}: {ok} ok, {len(failed)} fallidas, gasto estimado US${ok*COSTO_IMAGEN_BATCH:.4f}"
    )


def cancel(job):
    if job["estado"] not in ("pendiente", "en curso"):
        raise SystemExit("El trabajo ya terminó")
    http("POST", base() + "/" + job["nombre"] + ":cancel", json={})
    print("Cancelación solicitada")
    refresh(job)
    status(job)


def clean():
    jobs = read(JOBS)
    keep = {
        k: j
        for k, j in jobs.items()
        if j["estado"] != "descargado" or time.time() - j["descargado"] <= 7 * 86400
    }
    save(JOBS, keep)
    for p in (DIR / "preparados").glob("*.png"):
        p.unlink()
    print(len(jobs) - len(keep), "trabajos eliminados")
