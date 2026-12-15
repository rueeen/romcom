"""Inventario, normalización y revisión de recursos para la novela visual."""

import argparse
import hashlib
import gemini_batch as batch
import io
import json
import os
import re
import shutil
import tempfile
from threading import Event
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageFilter
import personaje as api

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "assets_crudos"
REF = ROOT / "estilo_referencia"
WORK = ROOT / "normalizar"
INV = WORK / "inventario.json"
OUT = WORK / "salida"
COST = 0.039


def clean(s):
    return re.sub(r"(?i)(?:[_-](?:png|webp|50%?|100%?))+$", "", s)


EMOTIONS = set("""
angry annoyed happy sad smile smirk surprised shy crying normal neutral default
blush frown worry shock tsun sarcastic confident nervous confused disgusted scary
smug interested questioningly shamed sorry thoughtful unpleasant talking cry
evil fear hah noclue oh pout tears worried tired curious
enojo enfado enfadado enfadada enojado enojada molesto molesta feliz triste sonrisa
sonriendo sorprendido sorprendida sorpresa timido timida tímido tímida llorando
llanto predeterminado defecto sonrojo rubor ceño preocupado preocupada asombro
sarcástico sarcástica sarcastico sarcastica confiado confiada nervioso nerviosa
confundido confundida asco miedo aterrador aterradora presumido presumida
interesado interesada pregunta avergonzado avergonzada arrepentido arrepentida
pensativo pensativa desagradable hablando amor
""".split())
PRIORITY = {"neutral": 0, "normal": 1, "default": 2, "smile": 3}
FRANCHISE = "personaje de franquicia, no usar en juego comercial"


def emotion(token):
    token = token.casefold().rstrip("0123456789")
    return token in EMOTIONS or any(
        token[:i] in EMOTIONS and token[i:] in EMOTIONS for i in range(1, len(token))
    )


def sprite_parts(name, dirs):
    # Los nombres sin prefijo pueden ser emociones sueltas o poses de un pack.
    tokens = name.split("_")
    number = None
    if len(tokens) > 1 and tokens[-1].isdigit() and emotion(tokens[-2]):
        number = tokens.pop()
        name = "_".join(tokens)
    first = tokens[0]
    parent = dirs[-1] if dirs else "png_suelto"
    char = parent
    if emotion(first):
        return char, number or "1", name
    if len(tokens) > 1:
        # Liz_home y arms_back son carpetas de pose, no de personaje.
        matching = next(
            (d for d in reversed(dirs) if d.casefold() == first.casefold()), None
        )
        if matching or not dirs:
            char = first if not matching or parent == matching else matching
            tokens.pop(0)
        elif (
            len(dirs) > 1 and re.split("[_-]", parent)[0].casefold() == first.casefold()
        ):
            char = dirs[-2]
        elif len(first) <= 2 and emotion(tokens[-1]):
            tokens.pop(0)
    expr = ""
    if tokens and emotion(tokens[-1]):
        expr = tokens.pop()
    elif tokens and "-" in tokens[-1]:
        stem, tail = tokens[-1].rsplit("-", 1)
        if emotion(tail):
            tokens[-1] = stem
            expr = tail
    pose = "_".join(tokens)
    if number:
        pose = f"{pose}_{number}" if pose else number
    return char, pose or "1", expr


def describe(path):
    rel = path.relative_to(RAW)
    names = [clean(d) for d in rel.parts[:-1]]
    dirs = [
        re.sub(r"(?i)_\d+p$", "", d)
        for d in names
        if d.lower() not in ("png", "webp", "50", "100", "faces")
    ]
    name = clean(path.stem)
    char = pose = expr = notes = ""
    with Image.open(path) as im:
        w, h = im.size
        alpha = "A" in im.getbands() or "transparency" in im.info
        # Algunos fondos panorámicos antiguos exceden 16:9.
        landscape = 4 / 3 - 0.001 <= w / h <= 16 / 9 + 0.001 or (
            w > h and "background" in rel.parts[0].lower()
        )
        if (
            rel.parts[0].casefold() == "schoolminipack_4k"
            and (RAW / "SchoolMiniPack_1080p_PNG" / path.name).exists()
        ):
            # La variante duplicada no se enviará. Evita decodificar el lienzo 4K.
            alpha = False
        transparent = (
            landscape
            and alpha
            and im.convert("RGBA").getchannel("A").getextrema()[0] < 245
        )
    if name.casefold() == "cover":
        kind = "portada"
        notes = "portada del pack"
    elif any(d.lower() == "faces" for d in names):
        kind = "cara"
        char = dirs[-1] if dirs else name.split("_")[0]
        expr = re.split(r"(?i)face[-_]", name)[-1]
    elif landscape or rel.parts[0].casefold().startswith("schoolminipack_"):
        kind = "fondo"
        if transparent or "transparent" in name.lower():
            notes = "Fondo transparente"
    elif alpha and h >= w:
        kind = "sprite"
        char, pose, expr = sprite_parts(name, dirs)
    else:
        print("Sin clasificar:", rel)
        return
    row = dict(
        ruta=path.relative_to(ROOT).as_posix(),
        tipo=kind,
        personaje=char,
        pose=pose,
        expresion=expr,
        canonica=False,
        incluir=kind == "fondo" and not notes,
        id_destino="",
        notas=notes,
    )
    key = (
        rel.parts[0].casefold(),
        tuple(d.casefold() for d in dirs),
        kind,
        name.casefold(),
    )
    return key, (path.suffix.lower() == ".png", w * h), row


def read_license(path):
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def pack_info():
    old = batch.read(WORK / "packs.json")
    packs = {}
    for folder in sorted(RAW.iterdir()):
        if not folder.is_dir():
            continue
        texts = [
            read_license(p)
            for p in sorted(folder.rglob("*"))
            if p.is_file()
            and (
                p.name.lower() in ("readme.txt", "note.txt")
                or p.name.lower().startswith("license")
            )
        ]
        packs[folder.name] = dict(
            licencia="\n\n".join(texts),
            franquicia=old.get(folder.name, {}).get("franquicia", ""),
        )
    return packs


def pack_name(row):
    return Path(row["ruta"]).parts[1]


def exclusions(rows, packs):
    blocked = {
        name
        for name, info in packs.items()
        if info.get("franquicia", "").strip()
        or re.search(
            r"(?i)\b(?:from (?:the )?(?:series|anime|manga)|(?:character|personaje) (?:is |es )?(?:belongs to|from|pertenece a|de la serie)|de la serie)\b",
            info.get("licencia", ""),
        )
    }
    for r in rows:
        if pack_name(r) in blocked:
            r["incluir"] = False
            if FRANCHISE not in r["notas"]:
                r["notas"] = "; ".join(filter(None, [r["notas"], FRANCHISE]))


def summary(rows, detail):
    poses = defaultdict(list)
    places = defaultdict(list)
    for r in rows:
        if not r["incluir"]:
            continue
        if r["tipo"] == "sprite" and r["canonica"]:
            poses[r["personaje"]].append(r["pose"])
        if r["tipo"] == "fondo":
            places[pack_name(r)].append(location(source(r)).casefold())
    if detail:
        print("Personaje | Poses incluidas | Llamadas")
        for char, values in sorted(poses.items()):
            print(char, ", ".join(sorted(values)), len(values), sep=" | ")
        print("Pack de fondos | Lugares distintos | Variantes incluidas")
        for pack, values in sorted(places.items()):
            print(pack, len(set(values)), len(values), sep=" | ")
    sprites = sum(map(len, poses.values()))
    backgrounds = sum(map(len, places.values()))
    print(f"{len(poses)} personajes, {sprites} poses, {backgrounds} fondos incluidos")
    for mode, n in [
        ("Todo con Gemini", sprites + backgrounds),
        ("Fondos --local (US$0)", sprites),
    ]:
        print(
            f"{mode}: {n} llamadas, normal US${n*COST:.4f}, batch US${n*batch.COSTO_IMAGEN_BATCH:.4f}"
        )


def inventory(args):
    if args.resumen and INV.exists() and not args.rehacer:
        rows = batch.read(INV)
        exclusions(rows, batch.read(WORK / "packs.json"))
        return summary(rows, True)
    if not RAW.is_dir():
        raise SystemExit(f"Falta {RAW}")
    packs = pack_info()
    best = {}
    for path in sorted(RAW.rglob("*")):
        if path.suffix.lower() not in api.EXT or not path.is_file():
            continue
        item = describe(path)
        if item:
            key, rank, row = item
            if key not in best or rank > best[key][0]:
                best[key] = (rank, row)
    rows = [r for _, r in best.values()]
    low = {
        source(r).name.lower()
        for r in rows
        if pack_name(r).lower() == "schoolminipack_1080p_png"
    }
    groups = defaultdict(list)
    for r in rows:
        if (
            pack_name(r).lower() == "schoolminipack_4k"
            and source(r).name.lower() in low
        ):
            r.update(incluir=False, notas="duplicado 4K")
        if r["tipo"] == "sprite":
            groups[r["personaje"], r["pose"]].append(r)
    for group in groups.values():
        # Conserva la ruta histórica <personaje>_base para los cuerpos default sin variantes.
        if (
            len(group) == 1
            and group[0]["pose"] == "1"
            and group[0]["expresion"].lower() == "default"
        ):
            group[0]["pose"] = "base"
        chosen = min(
            group,
            key=lambda r: (
                PRIORITY.get(r["expresion"].lower(), 4),
                r["ruta"].casefold(),
            ),
        )
        chosen.update(canonica=True, incluir=True)
        if chosen["expresion"].lower() != "neutral":
            chosen["notas"] = "sin neutral, revisar"
    exclusions(rows, packs)
    summary(rows, args.resumen)
    write_text(INV, json.dumps(rows, ensure_ascii=False, indent=2) + "\n", args)
    if not args.dry_run:
        batch.save(WORK / "packs.json", packs)


def write_text(path, data, args):
    print(path, "(US$0)")
    if args.dry_run:
        return
    if path.exists() and not args.rehacer:
        raise SystemExit("Ya existe. Usa --rehacer para reemplazarlo.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="utf8")


def source(row):
    path = (ROOT / row["ruta"]).resolve()
    if not path.is_relative_to(RAW):
        raise ValueError("Ruta fuera de assets_crudos")
    return path


def destination(r):
    sprite = r["tipo"] == "sprite"
    name = (
        (r["id_destino"].strip() or f"{r['personaje']}_{r['pose']}")
        if sprite
        else clean(source(r).stem)
    )
    if not name or Path(name).name != name or "\\" in name:
        raise ValueError(f"Nombre inválido: {name}")
    return OUT / ("sprites" if sprite else "fondos") / (name + ".png")


def prepare(path, face):
    im = Image.open(path).convert("RGBA")
    if face:
        im.alpha_composite(Image.open(face).convert("RGBA"))
    if im.height > 1024:
        im.thumbnail((im.width, 1024), Image.Resampling.LANCZOS)
    bg = Image.new("RGB", im.size, "#00ff00")
    bg.paste(im, mask=im.getchannel("A"))
    return bg


def key_sprite(im, height, canvas):
    rgb = im.convert("RGB")
    h, s, v = np.asarray(rgb.convert("HSV"), dtype=float).transpose(2, 0, 1)
    # El tono de verde puro es 85 en la escala de Pillow (0..255).
    key = (
        np.clip((31 - abs(h - 85)) / 12, 0, 1)
        * np.clip((s - 55) / 90, 0, 1)
        * np.clip((v - 45) / 75, 0, 1)
    )
    alpha = Image.fromarray(((1 - key) * 255).astype("uint8"))
    edge = np.asarray(alpha.filter(ImageFilter.MinFilter(5))) < 255
    pixels = np.array(rgb)
    red, green, blue = pixels.transpose(2, 0, 1)
    green[edge] = np.minimum(green, np.maximum(red, blue))[edge]
    fg = Image.fromarray(pixels)
    fg.putalpha(alpha)
    box = alpha.getbbox()
    if not box:
        raise ValueError("No quedó contenido tras quitar el verde")
    fg = fg.crop(box)
    width = max(1, round(fg.width * height / fg.height))
    if width > canvas[0] or height > canvas[1]:
        raise ValueError("Amplía el lienzo para evitar recortes")
    result = Image.new("RGBA", canvas)
    result.paste(
        fg.resize((width, height), Image.Resampling.LANCZOS),
        ((canvas[0] - width) // 2, canvas[1] - height),
    )
    return result


def location(path):
    stem = re.sub(r"(?<=[a-z])(Day|Night|Evening)$", "", path.stem)
    return re.split(
        r"(?i)[_-](?:day|night|rain(?:ing)?|fog(?:gy)?|sunset|evening|morning|dusk|dawn|snow|transparent|afternoon|cloudy|clouds|dark|storm|stars)\d*(?:[_-]|$)",
        stem,
    )[0]


def batches(rows, args):
    sprite = args.command == "sprites"
    faces = {
        r["personaje"]: source(r)
        for r in rows
        if r["tipo"] == "cara"
        and r["expresion"].lower() == "default"
        and FRANCHISE not in r["notas"]
    }
    groups = defaultdict(list)
    seen = set()
    for r in rows:
        if not r["incluir"] or r["tipo"] != ("sprite" if sprite else "fondo"):
            continue
        if sprite and not r["canonica"]:
            continue
        dest = destination(r)
        if args.ids and dest.stem not in args.ids:
            continue
        if dest in seen:
            raise SystemExit(f"Destino duplicado: {dest}. Revisa el inventario.")
        seen.add(dest)
        path = source(r)
        face = faces.get(r["personaje"]) if sprite else None
        if face:
            with Image.open(path) as body, Image.open(face) as layer:
                if body.size != layer.size:
                    print("Omitido por tamaño de cara incompatible:", path)
                    continue
        group = (
            dest
            if sprite
            else (
                path.relative_to(RAW).parts[0] if path.parent != RAW else "",
                location(dest).casefold(),
            )
        )
        groups[group].append((path, dest, face))
    for group in groups.values():
        day = None
        if not sprite:
            day = next(
                (
                    d
                    for _, d, _ in group
                    if re.fullmatch(re.escape(location(d)) + r"[_-]day", d.stem, re.I)
                ),
                None,
            )
            group.sort(key=lambda t: t[1] != day)
        for path, dest, face in group:
            yield path, dest, face, day if day != dest else None


def preparar_imagenes(path, face, refs, day, folder, sprite):
    first = path
    if sprite:
        buf = io.BytesIO()
        prepare(path, face).save(buf, "PNG")
        data = buf.getvalue()
        first = folder / (hashlib.sha256(data).hexdigest() + ".png")
        if not first.exists():
            batch.atomic(first, data)
    return [first, *refs] + ([day] if day else [])


def postprocesar(datos, tipo, altura, lienzo):
    with Image.open(io.BytesIO(datos)) as im:
        if tipo == "sprite":
            return key_sprite(im, altura, lienzo)
        return ImageOps.fit(
            im.convert("RGB"), (1920, 1080), method=Image.Resampling.LANCZOS
        )


def enviar_lotes(tasks, refs, prompt, args):
    sprite = args.command == "sprites"
    phases = [False] if sprite else [False, True]
    failed = set()
    for variants in phases:
        recipes = []
        busy = batch.active_keys()
        for path, dest, face, day in tasks:
            if bool(day) != variants:
                continue
            if day and (not day.exists() or batch.relative(day) in busy | failed):
                print("Falta versión de día válida:", day)
                continue
            images = [path, *refs] + ([day] if day else [])
            recipes.append(
                batch.task(
                    dest,
                    prompt,
                    images,
                    "2:3" if sprite else "16:9",
                    api.modelo_sprites() if sprite else api.modelo_cg(),
                    "sprite" if sprite else "fondo",
                    pid=dest.stem,
                    detalle=batch.relative(path),
                    cara=batch.relative(face) if face else None,
                    altura=getattr(args, "altura", None),
                    lienzo=getattr(args, "lienzo", None),
                    copiar_a_bases=args.copiar_a_bases,
                )
            )
        if not recipes:
            continue
        jobs = batch.submit("normalizar", args.command, recipes, args)
        for job in jobs:
            failed.update(job.get("fallidas", []))
        if args.limit is not None:
            args.limit -= sum(len(j["tareas"]) for j in jobs)
        if (
            not variants
            and not sprite
            and any(t[3] for t in tasks)
            and (not args.esperar or args.dry_run)
        ):
            print(
                "Recoge la fase 1 y repite fondos --batch sin --rehacer para las variantes."
            )
            return


def filter_background(path, params):
    try:
        import cv2
    except ImportError:
        cv2 = None
    with Image.open(path) as im:
        rgb = ImageOps.fit(
            im.convert("RGB"), (1920, 1080), method=Image.Resampling.LANCZOS
        )
    sigma = params["desenfoque"]
    strength = params["reenfoque"]
    if cv2 is not None:
        src = np.asarray(rgb)
        soft = cv2.GaussianBlur(src, (0, 0), sigma) if sigma else src
        smooth = cv2.GaussianBlur(soft, (0, 0), 1.5)
        detail = cv2.addWeighted(soft, 1 + strength, smooth, -strength, 0)
    else:
        soft = rgb.filter(ImageFilter.GaussianBlur(sigma))
        detail = soft.filter(
            ImageFilter.UnsharpMask(
                radius=1.5, percent=round(strength * 100), threshold=0
            )
        )
    pixels = np.asarray(detail, dtype=np.float32)
    luma = pixels @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    pixels -= luma[:, :, None]
    pixels *= params["saturacion"]
    pixels += luma[:, :, None]
    luma /= 255
    mid = 4 * luma * (1 - luma) * params["calidez"]
    pixels[:, :, 0] += mid
    pixels[:, :, 2] -= mid
    # Grano monocromo repetible para poder comparar ajustes.
    rng = np.random.default_rng(params["semilla"])
    pixels += rng.normal(0, params["grano"], luma.shape)[:, :, None]
    black = params["negros"]
    pixels *= 1 - black / 255
    pixels += black
    return Image.fromarray(np.clip(pixels, black, 255).astype(np.uint8))


def local_backgrounds(tasks, args):
    print(f"{len(tasks)} fondos locales, 0 llamadas, US$0")
    params = json.loads((WORK / "filtro_fondo.json").read_text(encoding="utf8"))
    for path, dest, _, _ in tasks:
        print(path, "->", dest)
        if args.dry_run:
            continue
        buf = io.BytesIO()
        filter_background(path, params).save(buf, "PNG")
        batch.atomic(dest, buf.getvalue())


def generate(rows, args):
    sprite = args.command == "sprites"
    prefix = "personaje_" if sprite else "fondo_"
    refs = sorted(p for p in REF.glob(prefix + "*") if p.suffix.lower() in api.EXT)
    prompt = (WORK / ("prompt_sprite.txt" if sprite else "prompt_fondo.txt")).read_text(
        encoding="utf8"
    )
    tasks = []
    copies = []
    for task in batches(rows, args):
        path, dest, face, day = task
        if dest.exists() and not args.rehacer:
            if args.copiar_a_bases and not (api.BASES / dest.name).exists():
                copies.append(dest)
            continue
        if args.batch or args.limit is None or len(tasks) < args.limit:
            tasks.append(task)
    if args.local:
        return local_backgrounds(tasks, args)
    if not args.batch:
        print(f"{len(tasks)} llamadas, costo estimado US${len(tasks)*COST:.3f}")
        for path, dest, face, day in tasks:
            print(path, "->", dest, "referencia adicional: " + day.name if day else "")
        for dest in copies:
            print("Copiar a bases:", dest.name)
        if args.dry_run or not (tasks or copies):
            return
    if tasks and not args.dry_run:
        if sprite and not 1 <= len(refs) <= 3:
            raise SystemExit("Se requieren de 1 a 3 referencias personaje_*")
        if not sprite and len(refs) > 2:
            raise SystemExit("Máximo 2 referencias fondo_*")
        api.cargar_env()
        if not args.batch and not os.getenv("GEMINI_API_KEY"):
            raise SystemExit("Falta GEMINI_API_KEY")
        if (
            not args.batch
            and not args.si
            and input("¿Continuar? (s/n) ").strip().lower() != "s"
        ):
            return
    api.LOG = WORK / "log.csv"

    def copy_base(dest):
        base = api.BASES / dest.name
        if args.copiar_a_bases and (args.rehacer or not base.exists()):
            base.parent.mkdir(exist_ok=True)
            shutil.copyfile(dest, base)

    if not args.dry_run:
        for dest in copies:
            copy_base(dest)
    if args.batch:
        return enviar_lotes(tasks, refs, prompt, args)
    failed = set()
    stop = Event()

    def run(task):
        if stop.is_set():
            return
        path, dest, face, day = task
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                if day and (day in failed or not day.exists()):
                    raise ValueError("Falta versión de día válida")
                images = preparar_imagenes(path, face, refs, day, Path(tmp), sprite)
                data = api.gemini_imagen(
                    prompt,
                    images,
                    "2:3" if sprite else "16:9",
                    api.modelo_sprites() if sprite else api.modelo_cg(),
                )
                result = postprocesar(
                    data,
                    "sprite" if sprite else "fondo",
                    getattr(args, "altura", None),
                    getattr(args, "lienzo", None),
                )
                temp = Path(tmp) / "result.png"
                result.save(temp)
                temp.replace(dest)
            copy_base(dest)
            api.registrar(
                args.command, dest.stem, str(path.relative_to(ROOT)), dest.name, "ok"
            )
        except Exception as exc:
            api.registrar(
                args.command,
                dest.stem,
                str(path.relative_to(ROOT)),
                dest.name,
                "error",
                str(exc),
            )
            print("Error:", path, exc)
            if isinstance(exc, api.PermisoError):
                stop.set()
                raise SystemExit("Proceso detenido por permisos o cuota")
            return dest

    # Los fondos dependen del resultado anterior. Solo paralelizamos sprites.
    if sprite:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            failed.update(filter(None, pool.map(run, tasks)))
    else:
        for task in tasks:
            error = run(task)
            if error:
                failed.add(error)
    if failed:
        raise SystemExit(
            f"{len(failed)} entradas fallidas. Consulta normalizar/log.csv"
        )


def review(rows, args):
    folder = WORK / "revision"
    for kind in ("sprites", "fondos"):
        originals = {
            destination(r): source(r)
            for r in rows
            if r["tipo"] == kind[:-1]
            and r["incluir"]
            and (kind != "sprites" or r["canonica"])
        }
        files = sorted((OUT / kind).glob("*.png"))
        print(kind, len(files), "comparaciones en", folder, "(US$0)")
        if args.dry_run or not files:
            continue
        folder.mkdir(exist_ok=True)
        w, h = (240, 360) if kind == "sprites" else (480, 270)
        cols = min(2, len(files))
        sheet = Image.new(
            "RGB",
            (cols * w * 2, ((len(files) + cols - 1) // cols) * (h + 30)),
            "#cccccc",
        )
        draw = ImageDraw.Draw(sheet)
        if kind == "sprites":
            strip = Image.new("RGB", (w * len(files), h), "#cccccc")
        for i, path in enumerate(files):
            x, y = i % cols * w * 2, i // cols * (h + 30)
            for side, p in enumerate((originals.get(path), path)):
                if not p or not p.exists():
                    continue
                im = Image.open(p).convert("RGBA")
                im.thumbnail((w, h))
                left = (w - im.width) // 2
                sheet.paste(im, (x + side * w + left, y + h - im.height), im)
                if kind == "sprites" and side:
                    strip.paste(im, (i * w + left, h - im.height), im)
            draw.text((x + 5, y + h + 5), path.stem, fill="black")
        sheet.save(folder / (kind + ".png"))
        if kind == "sprites":
            strip.save(folder / "todos_juntos.png")


def credits(args):
    if not RAW.is_dir():
        raise SystemExit(f"Falta {RAW}")
    lines = ["# Créditos"]
    for pack in sorted(RAW.iterdir()):
        if not pack.is_dir():
            continue
        lines.append("## " + pack.name)
        licensed = False
        for p in sorted(pack.rglob("*")):
            if not p.is_file() or not (
                p.suffix.lower() == ".txt" or p.name.lower().startswith("license")
            ):
                continue
            body = read_license(p)
            author = re.search(
                r"(?im)^\s*(?:author|autor|artist|created by|by)\b\s*[:：-]?\s*(.+)$",
                body,
            )
            if author:
                lines.append("Autor: " + author[1].strip())
            if body.strip() and (
                p.name.lower().startswith("license")
                or re.search(
                    r"(?i)licen[cs]e|licencia|permission|commercial use|free to use|CC[- ](?:BY|0)",
                    body,
                )
            ):
                licensed = True
            lines.append(
                "### "
                + str(p.relative_to(pack))
                + "\n\n"
                + "\n".join("    " + line for line in body.splitlines())
            )
        if not licensed:
            lines.append("⚠ SIN LICENCIA — revisar la página de descarga")
    write_text(WORK / "CREDITOS.md", "\n\n".join(lines) + "\n", args)


def positive(value):
    n = int(value)
    if n <= 0:
        raise argparse.ArgumentTypeError("Se requiere un entero positivo")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("inventario", "sprites", "fondos", "revisar", "creditos"):
        sub = subs.add_parser(name)
        for flag in ("dry-run", "rehacer", "si"):
            sub.add_argument("--" + flag, action="store_true")
        sub.set_defaults(ids=None, copiar_a_bases=False, local=False)
        if name == "inventario":
            sub.add_argument("--resumen", action="store_true")
        if name == "fondos":
            sub.add_argument("--local", action="store_true")
        if name in ("sprites", "fondos"):
            batch.flags(sub)
            sub.add_argument("--pausa", type=float)
            sub.add_argument("--workers", type=positive, default=1)
            sub.add_argument("--limit", type=positive)
        if name == "sprites":
            sub.add_argument("--ids", nargs="+")
            sub.add_argument("--altura", type=positive, default=1200)
            sub.add_argument("--lienzo", type=positive, nargs=2, default=(900, 1350))
            sub.add_argument("--copiar-a-bases", action="store_true")
    args = parser.parse_args(argv)
    batch.validate(parser, args)
    if args.local and args.batch:
        parser.error("--local y --batch son incompatibles")
    if args.command == "inventario":
        return inventory(args)
    if args.command == "creditos":
        return credits(args)
    if not INV.exists():
        parser.error("Ejecuta inventario primero")
    rows = json.loads(INV.read_text(encoding="utf8"))
    exclusions(rows, batch.read(WORK / "packs.json"))
    if args.command == "revisar":
        return review(rows, args)
    generate(rows, args)


if __name__ == "__main__":
    main()
