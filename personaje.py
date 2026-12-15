"""
Generador de sets de personaje con la API de Gemini.

Desde UNA imagen base por personaje (bases/<ID>.png) genera:
  1. expresiones  -> salida/<ID>/expresiones/<ID>_<expr>.png      (feliz, triste, enojo, sorpresa, amor)
  2. atuendos     -> salida/<ID>/atuendos/<ID>_<ropa>.png          (casual, playa, invierno, verano, pijama, cita, yukata + extras)
  3. combinar     -> salida/<ID>/sprites/<ID>_<ropa>_<expr>.png    (cada atuendo con cada expresión)
  4. final        -> salida/<ID>/cg/<ID>_final.png                 (ilustración del final: escena íntima propia)
  poses           -> salida/<ID>/poses/<ID>_pose_<nombre>.png      (sprites con actitud, desde personajes.json)
  eventos         -> salida/<ID>/cg/<ID>_<evento>.png              (CG de eventos de química, 'cgs' en personajes.json)
Extras:
  revisar         -> hojas de contacto en revision/ (local, gratis)
  zip             -> sprites_gemini.zip
  todo            -> 1 + 2 + 3 + poses + eventos + 4 + revisar + zip

Ejemplos:
  python personaje.py todo --dry-run
  python personaje.py expresiones --chars F_08
  python personaje.py todo --chars F_08 M_02
  python personaje.py combinar --chars F_08 --ropa playa --expr feliz enojo
  python personaje.py final --chars F_08 --rehacer
"""

import argparse
import base64
import csv
import json
import os
import shutil
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import re
import requests
import gemini_batch as batch

RAIZ = Path(__file__).resolve().parent
BASES = RAIZ / "bases"
SALIDA = RAIZ / "salida"
REVISION = RAIZ / "revision"
CONFIG = RAIZ / "personajes.json"
LOG = RAIZ / "log_generacion.csv"
EXT = (".png", ".jpg", ".jpeg", ".webp")
COSTO_IMAGEN = 0.04  # USD aprox. por imagen con gemini-2.5-flash-image. Revisa tu consola.

# ------------------------------------------------------------------ textos
ESTILO = (
    "Art style: late-1990s / early-2000s Japanese OVA anime: sharp angular face, large glossy eyes "
    "with sharp highlights, thin precise line art, hair in sharp strand clusters with glossy bands, "
    "hard-edged cel shading with soft airbrushed gradients, slightly desaturated moody palette. "
    "The character is a university student (adult, 18-25), fully clothed, safe-for-work. "
    "No text, no logos, no watermark, one character only."
)
SPRITE = (
    "Visual-novel sprite: waist-up, same pose, same size and position in the canvas as the reference, "
    "vertical 3:4, solid flat pure green #00FF00 background."
)
IDENTIDAD = (
    "Keep the SAME character: face shape, hairstyle, hair color, eye color, skin tone, body type "
    "and accessories must match the reference exactly."
)

EXPRESIONES = {
    "feliz":    "happy: warm smile, eyes slightly curved, relaxed brows",
    "triste":   "sad: brows tilted up in the middle, eyes looking down and glossy, small frown",
    "enojo":    "angry: furrowed brows, narrowed eyes, tight frown or clenched teeth",
    "sorpresa": "surprised: raised brows, wide eyes with small pupils, small open 'o' mouth",
    "amor":     "in love: gentle dreamy smile, half-lidded sparkling eyes, soft blush on the cheeks",
}

ATUENDOS = {
    "casual":   "everyday casual university clothes",
    "playa":    "beach outfit: modest swimwear with a cover-up (open shirt, rash guard, sarong or "
                "board shorts), sandals, sunglasses on the head; tasteful and non-revealing",
    "invierno": "winter clothes: warm coat, scarf and layered knitwear",
    "verano":   "light summer clothes for a hot sunny day",
    "pijama":   "comfortable full-coverage pajamas / sleepwear for home",
    "cita":     "a stylish outfit for a romantic date (dressed up but not formal)",
    "yukata":   "a summer festival yukata with an obi, matching the character's personality and colors",
}

ESCENA_FINAL = (
    "a special emotional moment at the end of the school year: the character hugs the protagonist tightly, "
    "eyes closed and blushing, in a meaningful place for them, with dramatic warm light"
)

PROTAGONISTA = (
    "The protagonist (the player) appears only partially: seen from behind, or only their arms, hands and "
    "shoulder; their face is NEVER visible; gender-neutral clothing and hair, so any player can imagine themselves."
)

COMPOSICION_CG = (
    "Composition like a 1990s dating-sim ending still: intimate close framing (knee-up or closer), a slightly tilted "
    "camera, the character's face and emotion as the focal point, a meaningful dynamic pose (not standing stiffly), "
    "strong mood lighting, a painted background that tells where they are. 16:9 landscape, full background, no green screen."
)

# ------------------------------------------------------------------ utilidades
_lock = threading.Lock()
_detener = threading.Event()


class PermisoError(RuntimeError):
    pass


def cargar_env():
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {}


def registrar(etapa, pid, detalle, archivo, estado, msg="", *, log=None):
    log = log or LOG
    with _lock:
        nuevo = not log.exists()
        with log.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(["fecha", "etapa", "personaje", "detalle", "archivo", "estado", "mensaje"])
            w.writerow([datetime.now().isoformat(timespec="seconds"), etapa, pid, detalle, archivo, estado, msg[:300]])


def parte_imagen(ruta: Path):
    mime = {".png": "image/png", ".webp": "image/webp"}.get(ruta.suffix.lower(), "image/jpeg")
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(ruta.read_bytes()).decode()}}


def gemini_imagen(prompt: str, imagenes: list, aspecto: str, modelo: str) -> bytes:
    base = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    url = f"{base}/models/{modelo}:generateContent"
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [parte_imagen(i) for i in imagenes] + [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": aspecto}},
    }
    espera = 10
    for intento in range(1, 5):
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=300)
        except requests.RequestException as e:
            print(f"    error de red ({e}), reintento {intento}/4 en {espera}s")
            time.sleep(espera)
            espera *= 2
            continue
        if r.status_code == 429:
            try:
                msg = r.json().get("error", {}).get("message", r.text)
            except ValueError:
                msg = r.text
            if "limit: 0" in msg or "billing" in msg.lower() or "free_tier" in msg.lower():
                raise PermisoError(
                    "Cuota de Gemini agotada o no disponible en el plan gratuito para este modelo.\n"
                    f"  Detalle: {msg[:400]}\n"
                    "  Solución: activa la facturación del proyecto en aistudio.google.com o espera al reinicio de la cuota diaria.")
            print(f"    HTTP 429 (límite de uso): {msg[:150]}")
            print(f"    reintento {intento}/4 en {espera}s")
            time.sleep(espera)
            espera *= 2
            continue
        if r.status_code in (500, 502, 503, 504):
            print(f"    HTTP {r.status_code}, reintento {intento}/4 en {espera}s")
            time.sleep(espera)
            espera *= 2
            continue
        if r.status_code in (400, 401, 403) and ("API key" in r.text or "PERMISSION" in r.text or r.status_code != 400):
            raise PermisoError(f"HTTP {r.status_code}: {r.text[:300]}")
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        resp = r.json()
        cands = resp.get("candidates") or []
        if not cands:
            motivo = (resp.get("promptFeedback") or {}).get("blockReason", "sin resultado")
            raise RuntimeError(f"Gemini no devolvió imagen ({motivo})")
        textos = []
        for p in (cands[0].get("content") or {}).get("parts") or []:
            dato = p.get("inlineData") or p.get("inline_data")
            if dato and dato.get("data"):
                return base64.b64decode(dato["data"])
            if p.get("text"):
                textos.append(p["text"])
        raise RuntimeError(f"Sin imagen (finishReason={cands[0].get('finishReason')}): {' '.join(textos)[:200]}")
    raise RuntimeError("Se agotaron los reintentos (¿cuota diaria agotada?)")


def bases(chars):
    if not BASES.exists():
        BASES.mkdir()
    images = sorted(f for f in BASES.iterdir() if f.is_file() and f.suffix.lower() in EXT)
    archivos = [f for f in images if re.fullmatch(r"[A-Z]_\d{2,3}", f.stem)]
    ignored = [f for f in images if f not in archivos]
    if ignored:
        print(f"Ignorados {len(ignored)} archivos en bases/ que no parecen IDs (ej: {ignored[0].name})")
    return [f for f in archivos if not chars or f.stem in chars]


def carpeta(pid, sub):
    return SALIDA / pid / sub


# ------------------------------------------------------------------ ejecución
def pendientes(tareas, args):
    """tareas: (pid, detalle, destino, prompt, [imagenes], aspecto, modelo)"""
    if not args.rehacer:
        tareas = [t for t in tareas if not t[2].exists()]
    return tareas if args.batch or not args.limit else tareas[:args.limit]


def ejecutar(etapa, tareas, args):
    candidatas = tareas
    tareas = pendientes(tareas, args)
    if args.batch:
        for pid, detalle, dest, prompt, refs, aspecto, modelo in tareas:
            args.lote.append(batch.task(dest, prompt, refs, aspecto, modelo,
                                         etapa=etapa, pid=pid, detalle=detalle))
        return
    print(f"\n== {etapa.upper()} == pendientes: {len(tareas)} | costo estimado: ~US${len(tareas) * COSTO_IMAGEN:.2f}")
    if args.dry_run and candidatas:
        ejemplo = (tareas or candidatas)[0]
        estado = "pendiente" if tareas else "ya generado, sin costo"
        print(f"  Ejemplo {ejemplo[0]} {ejemplo[1]} ({estado})")
        for i, imagen in enumerate(ejemplo[4], 1):
            print(f"  Imagen {i}: {imagen.relative_to(RAIZ)}")
        print(f"  Prompt: {ejemplo[3]}")
    if not tareas:
        return
    if args.dry_run:
        for t in tareas[:20]:
            print(f"  {t[0]:6} {t[1]:16} -> {t[2].relative_to(RAIZ)}")
        if len(tareas) > 20:
            print(f"  ... y {len(tareas) - 20} más")
        return
    batch.confirmar_tope(len(tareas), args)
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("Falta GEMINI_API_KEY en el archivo .env")
    if not args.si and len(tareas) * COSTO_IMAGEN >= 0.5:
        if input("¿Continuar? (s/n): ").strip().lower() != "s":
            sys.exit("Cancelado.")

    _detener.clear()

    def uno(t):
        pid, det, destino, prompt, imgs, aspecto, modelo = t
        if _detener.is_set():
            return
        try:
            datos = gemini_imagen(prompt, imgs, aspecto, modelo)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(datos)
            registrar(etapa, pid, det, destino.name, "ok")
            print(f"  ok    {pid} {det}")
        except PermisoError as e:
            if not _detener.is_set():
                _detener.set()
                print(f"\n  DETENIDO: problema con la API key o permisos.\n  {e}")
            registrar(etapa, pid, det, destino.name, "error", str(e))
        except Exception as e:
            registrar(etapa, pid, det, destino.name, "error", str(e))
            print(f"  FALLÓ {pid} {det}: {e}")
        finally:
            time.sleep(args.pausa)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        for f in as_completed([ex.submit(uno, t) for t in tareas]):
            f.result()
    if _detener.is_set():
        sys.exit("Proceso detenido.")


def modelo_sprites():
    return os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")


def modelo_cg():
    return os.environ.get("GEMINI_CG_MODEL", modelo_sprites())


def expresiones_de(cpj):
    return {**EXPRESIONES, **(cpj.get("expresiones_extra") or {})}


def atuendos_de(cpj):
    base = {**ATUENDOS, **(cpj.get("atuendos_extra") or {})}
    for k, v in (cpj.get("atuendos") or {}).items():
        base[k] = v
    return base


def protagonista_de(cpj):
    return cpj.get("protagonista") or PROTAGONISTA


def apariencia_txt(cpj, *, solo_rasgos=False):
    descripcion = (cpj.get("apariencia") or "").strip()
    if solo_rasgos:
        descripcion = descripcion.partition("; outfit:")[0]
    return f"The character MUST look exactly like this: {descripcion}." if descripcion else ""


def identidad_txt(cpj, *, solo_rasgos=False):
    apariencia = apariencia_txt(cpj, solo_rasgos=solo_rasgos)
    return f"{IDENTIDAD} {apariencia}" if apariencia else IDENTIDAD


def personalidad_txt(cfg_pj):
    partes = []
    if cfg_pj.get("arquetipo"):
        partes.append(f"Personality: {cfg_pj['arquetipo']}.")
    return " ".join(partes)


def quitar_txt(cfg_pj, ropa):
    """Rasgos de la base que no deben aparecer con cierto atuendo (ej: pintura en la cara)."""
    q = cfg_pj.get("quitar") or {}
    rasgos = q.get("rasgos")
    if not rasgos:
        return ""
    en = q.get("en") or [r for r in ATUENDOS if r != "casual"]
    if ropa not in en:
        return ""
    return (f" Also REMOVE {rasgos} — clean skin and no trace of it, as if the character washed up "
            "and changed for the occasion. This removal overrides the 'keep the same character' rule "
            "for these details only.")


def filtrar(todos, elegidos):
    return [k for k in todos if not elegidos or k in elegidos]


# ------------------------------------------------------------------ etapas
def etapa_expresiones(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        cpj = cfg.get(pid, {})
        exprs = expresiones_de(cpj)
        for e in filtrar(exprs, args.expr):
            prompt = (
                f"Edit the attached character sprite. {identidad_txt(cpj)} Keep the same outfit, pose and framing. "
                "ONLY change the facial expression (brows, eyes, mouth, blush, tears) and, if natural, a tiny "
                f"head tilt.\nTarget expression: {exprs[e]}.\n{SPRITE}\n{ESTILO}"
            )
            tareas.append((pid, f"expr/{e}", carpeta(pid, "expresiones") / f"{pid}_{e}.png",
                           prompt, [b], "3:4", modelo_sprites()))
    ejecutar("expresiones", tareas, args)


def etapa_atuendos(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        cpj = cfg.get(pid, {})
        estilo = cpj.get("estilo", "")
        estilo_txt = (
            f" The outfit type above has priority. Only borrow the vibe of the character's usual style "
            f"(colors, small accessories, attitude) where it fits naturally; their usual style is: {estilo}. "
            "Do not keep their usual clothes."
        ) if estilo else ""
        ropas = atuendos_de(cpj)
        for ropa in filtrar(ropas, args.ropa):
            descripcion = ropas[ropa]
            prompt = (
                f"Edit the attached character sprite. {identidad_txt(cpj, solo_rasgos=True)} Keep the same pose, framing and neutral "
                f"expression. ONLY change the clothes to: {descripcion}.{estilo_txt}"
                f"{quitar_txt(cpj, ropa)}\n{SPRITE}\n{ESTILO}"
            )
            tareas.append((pid, f"ropa/{ropa}", carpeta(pid, "atuendos") / f"{pid}_{ropa}.png",
                           prompt, [b], "3:4", modelo_sprites()))
    ejecutar("atuendos", tareas, args)


def referencia_atuendo(pid, ropa):
    carpeta_ropa = carpeta(pid, "atuendos")
    for extension in EXT:
        ruta = carpeta_ropa / f"{pid}_{ropa}{extension}"
        if ruta.is_file():
            return ruta
    # Mantén la ruta esperada en los avisos y simulaciones si todavía no existe.
    return carpeta_ropa / f"{pid}_{ropa}.png"


def etapa_combinar(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        cpj = cfg.get(pid, {})
        exprs = expresiones_de(cpj)
        lista = cpj.get("combinar") or list(atuendos_de(cpj))
        for ropa in filtrar(lista, args.ropa):
            atuendo = referencia_atuendo(pid, ropa)
            if not atuendo.exists() and (args.batch or not args.dry_run):
                if args.batch:
                    print("Falta", atuendo)
                continue
            # el neutral de cada atuendo es la imagen del atuendo
            neutral = carpeta(pid, "sprites") / f"{pid}_{ropa}_neutral.png"
            if not args.dry_run and (not neutral.exists() or args.rehacer):
                neutral.parent.mkdir(parents=True, exist_ok=True)
                if atuendo.suffix == ".png":
                    shutil.copy(atuendo, neutral)
                else:
                    from PIL import Image
                    with Image.open(atuendo) as imagen:
                        imagen.convert("RGBA").save(neutral)
            for e in filtrar(exprs, args.expr):
                expr_img = carpeta(pid, "expresiones") / f"{pid}_{e}.png"
                if not expr_img.exists() and (args.batch or not args.dry_run):
                    if args.batch:
                        print("Falta", expr_img)
                    continue
                prompt = (
                    "You get two images of the same character. IMAGE 1 is the outfit sprite: keep its clothes, "
                    "pose, body, framing, canvas size and background EXACTLY. IMAGE 2 only shows the target "
                    "facial expression. Edit IMAGE 1 so the face has the expression of IMAGE 2 "
                    f"({exprs[e]}). Do not copy the clothes of IMAGE 2. Keep face markings, makeup, "
                    "paint, bandages and accessories EXACTLY as in IMAGE 1 (do not add any that IMAGE 1 lacks). "
                    f"{identidad_txt(cpj, solo_rasgos=ropa != 'casual')}\n{SPRITE}\n{ESTILO}"
                )
                tareas.append((pid, f"{ropa}/{e}", carpeta(pid, "sprites") / f"{pid}_{ropa}_{e}.png",
                               prompt, [atuendo, expr_img], "3:4", modelo_sprites()))
    if not tareas and not args.dry_run:
        print("  (faltan expresiones o atuendos: corre primero esas etapas)")
    ejecutar("combinar", tareas, args)


def tarea_cg(pid, b, cfg, nombre, escena, titulo):
    refs = [b]
    cita = referencia_atuendo(pid, "cita")
    amor = carpeta(pid, "expresiones") / f"{pid}_amor.png"
    ropa_txt = "Use clothes that fit the scene and the character's personal style."
    quitar = ""
    if nombre == "final" and cita.exists():
        refs.append(cita)
        ropa_txt = "Dress the character in the date outfit shown in the second reference image."
        quitar = quitar_txt(cfg.get(pid, {}), "cita")
    if amor.exists():
        refs.append(amor)
    prompt = (
        f"Create a special event CG illustration (not a sprite) for {titulo} of this character's route. "
        f"The character is the one in the reference images. {identidad_txt(cfg.get(pid, {}))} {ropa_txt}{quitar} "
        f"{personalidad_txt(cfg.get(pid, {}))}\nScene: {escena}.\n{protagonista_de(cfg.get(pid, {}))}\n{COMPOSICION_CG}\n{ESTILO}"
    )
    return (pid, f"cg/{nombre}", carpeta(pid, "cg") / f"{pid}_{nombre}.png", prompt, refs, "16:9", modelo_cg())


def faltan_cg(pid, final=False):
    refs = [carpeta(pid, "expresiones") / f"{pid}_amor.png"]
    if final:
        refs.append(referencia_atuendo(pid, "cita"))
    missing = [ref for ref in refs if not ref.exists()]
    for ref in missing:
        print("Falta", ref)
    return bool(missing)


def etapa_final(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        if args.batch and faltan_cg(pid, final=True):
            continue
        escena = cfg.get(pid, {}).get("escena_final") or ESCENA_FINAL
        tareas.append(tarea_cg(pid, b, cfg, "final", escena, "the ending"))
    ejecutar("final", tareas, args)


def etapa_eventos(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        if args.batch and faltan_cg(pid):
            continue
        for nombre, escena in (cfg.get(pid, {}).get("cgs") or {}).items():
            tareas.append(tarea_cg(pid, b, cfg, nombre, escena, "a special chemistry event"))
    ejecutar("eventos", tareas, args)


POSE_SWAP_APARIENCIA = """The final character MUST match this description: {apariencia}.
The person in the FIRST image must be completely replaced: if the result still shows the FIRST image's hair color, hairstyle, eye color or clothes, it is WRONG.
"""

POSE_SWAP = """Edit the FIRST image: replace the person with the character from the SECOND image.
Keep from the FIRST image ONLY the exact pose: arm and hand positions, head tilt, shoulder and body angle, weight distribution and framing.
Take EVERYTHING else from the SECOND image: face, hair, eyes, piercings and accessories, outfit, body proportions, colors and art style. Nothing from the person in the FIRST image (face, hair, clothes, body type, style) may remain.
{reemplazo}{identidad}
{personalidad}
Pose and expression: {desc}.
Anatomy: exactly two arms and two hands; each hand appears only once. No hands in pockets unless the FIRST image shows hands in pockets.
Background: perfectly flat solid #00FF00 green, no shadows or gradient. No text, no watermark."""

# Conservamos el prompt anterior por si hay que revertir el cambio. Al editar
# el personaje primero, Gemini a veces sumaba los brazos de ambas posturas.
POSE_REFERENCE = """The SECOND image is a POSE REFERENCE ONLY. Copy from it: body pose, arm and hand positions, head tilt, shoulder angle, weight distribution and camera angle/framing.
Do NOT copy anything else from the second image: not the face, hair, eye color, outfit, body type, proportions, colors or art style.
The character must remain 100% the one in the FIRST image, drawn in the FIRST image's art style."""


def listar_refs():
    folder = RAIZ / "referencias_poses"
    used = {}
    for pid, data in config().items():
        if not isinstance(data, dict):
            continue
        for name, pose in data.get("poses", {}).items():
            if isinstance(pose, dict) and pose.get("ref"):
                path = (RAIZ / pose["ref"]).resolve()
                used.setdefault(path, []).append(f"{pid}/{name}")
    available = [p for p in folder.glob("*") if p.is_file()
                 and p.suffix.lower() in EXT and p.name != "hoja.png"]
    print(f"{len(available)} referencias disponibles")
    # Conserva la numeración de la hoja incluso si se borraron algunas poses.
    numbers = {}
    index = folder / "indice.md"
    if index.is_file():
        for line in index.read_text(encoding="utf8").splitlines():
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) == 4 and cells[0].isdigit():
                numbers[cells[1]] = cells[0].zfill(2)
    for path in sorted(available, key=lambda p: p.stem):
        number = numbers.get(path.name, "--")
        names = used.pop(path.resolve(), [])
        uso = "en uso por " + ", ".join(names) if names else "sin usar"
        print(f"{number}  {path.relative_to(RAIZ)}  {uso}")
    for path, names in used.items():
        print("Fuera de la biblioteca:" if path.is_file() else "Falta:", path, ", ".join(names))


def imagen_poses(pid, cpj, base):
    if cpj.get("imagen_poses"):
        ruta = (RAIZ / cpj["imagen_poses"]).resolve()
        if ruta.is_relative_to(RAIZ) and ruta.is_file() and ruta.suffix.lower() in EXT:
            return ruta
    casual = referencia_atuendo(pid, "casual")
    return casual if casual.is_file() else base


def etapa_poses(args):
    cfg = config()
    tareas = []
    for b in bases(args.chars):
        pid = b.stem
        cpj = cfg.get(pid, {})
        poses = cpj.get("poses") or {}
        if not poses:
            print(f"  aviso: {pid} no tiene 'poses' en personajes.json")
        personaje = imagen_poses(pid, cpj, b)
        for nombre, pose in poses.items():
            if args.pose and nombre not in args.pose:
                continue
            desc = pose.get("desc", "") if isinstance(pose, dict) else pose
            if isinstance(pose, dict) and "ref" in pose:
                path = (RAIZ / (pose["ref"] or "")).resolve()
                if not path.is_relative_to(RAIZ) or not path.is_file() or path.suffix.lower() not in EXT:
                    print(f"  aviso: {pid}/{nombre} omitida, referencia inválida o ausente: {path}")
                    continue
                images = [path, personaje]
                apariencia = (cpj.get("apariencia") or "").strip()
                prompt = POSE_SWAP.format(
                    reemplazo=POSE_SWAP_APARIENCIA.format(apariencia=apariencia) if apariencia else "",
                    desc=desc, personalidad=personalidad_txt(cpj), identidad=identidad_txt(cpj)
                )
                sprite = SPRITE.replace("same pose, same size and position in the canvas as the reference, ", "")
                prompt += f"\n{sprite}\n{ESTILO}"
            else:
                images = [personaje]
                prompt = (
                    f"Redraw the attached character in a NEW pose with attitude. {identidad_txt(cpj)} Keep the same outfit. "
                    f"{personalidad_txt(cpj)}\nPose and expression: {desc}.\n"
                    "The pose must be expressive and clearly different from a stiff standing pose, while staying "
                    f"readable as a waist-up visual-novel sprite (hands and props may enter the frame).\n{SPRITE}\n{ESTILO}"
                )
            destino = carpeta(pid, "poses") / f"{pid}_pose_{nombre}.png"
            if args.dry_run and len(images) == 2 and destino.exists() and not args.rehacer:
                print(f"  {pid} pose/{nombre} ya existe, se omite (usa --rehacer para regenerar)")
            tareas.append((pid, f"pose/{nombre}", destino,
                           prompt, images, "3:4", modelo_sprites()))
    ejecutar("poses", tareas, args)


def etapa_revisar(args):
    from PIL import Image, ImageDraw

    REVISION.mkdir(exist_ok=True)
    TH = 220
    for b in bases(args.chars):
        pid = b.stem
        imgs = [b] + sorted((SALIDA / pid).rglob("*.png")) if (SALIDA / pid).exists() else [b]
        cols = min(6, len(imgs))
        filas = (len(imgs) + cols - 1) // cols
        hoja = Image.new("RGB", (cols * TH, filas * (TH + 22)), "white")
        dib = ImageDraw.Draw(hoja)
        for i, ruta in enumerate(imgs):
            im = Image.open(ruta).convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
            im.thumbnail((TH, TH))
            x, y = (i % cols) * TH, (i // cols) * (TH + 22)
            hoja.paste(im, (x + (TH - im.width) // 2, y))
            dib.text((x + 4, y + TH + 4), ruta.stem[-30:], fill="black")
        destino = REVISION / f"{pid}.png"
        hoja.save(destino)
        print(f"  hoja: {destino.relative_to(RAIZ)}")


def etapa_zip(args):
    destino = RAIZ / "sprites_gemini.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(SALIDA.rglob("*.png")) if SALIDA.exists() else []:
            z.write(f, f.relative_to(RAIZ))
    print(f"\n  zip: {destino.name}")


ETAPAS = {
    "expresiones": etapa_expresiones, "atuendos": etapa_atuendos, "combinar": etapa_combinar,
    "poses": etapa_poses, "eventos": etapa_eventos, "final": etapa_final, "revisar": etapa_revisar, "zip": etapa_zip,
}


def main():
    p = argparse.ArgumentParser(description="Sets de personaje con Gemini.")
    p.add_argument("etapa", choices=list(ETAPAS) + ["todo"])
    p.add_argument("--chars", nargs="*", help="IDs (nombre del archivo en bases/, ej: F_08)")
    p.add_argument("--expr", nargs="*", help="Solo estas expresiones")
    p.add_argument("--ropa", nargs="*", help="Solo estos atuendos")
    p.add_argument("--pose", nargs="*", help="Solo estas poses (nombres de personajes.json)")
    p.add_argument("--limit", type=int, help="Máximo de imágenes en esta corrida")
    p.add_argument("--workers", type=int, default=1, help="Llamadas en paralelo (default 1)")
    p.add_argument("--pausa", type=float, default=2.0, help="Segundos entre llamadas (default 2)")
    p.add_argument("--dry-run", action="store_true", help="Muestra el plan y el costo sin llamar a la API")
    p.add_argument("--rehacer", action="store_true", help="Regenera aunque el archivo ya exista")
    p.add_argument("--si", action="store_true", help="No pedir confirmación")
    p.add_argument("--sin-tope", action="store_true", help="Omite la verificación numérica de más de 300 imágenes")
    p.add_argument("--listar-refs", action="store_true", help="Lista las referencias y sus usos en poses")
    batch.flags(p)
    args = p.parse_args()
    batch.validate(p, args)
    if args.listar_refs:
        if args.etapa != "poses":
            p.error("--listar-refs requiere la etapa poses")
        return listar_refs()
    if args.batch and args.limit is not None and args.limit < 1:
        p.error("--limit debe ser positivo")
    if args.batch and args.etapa in ("revisar", "zip"):
        p.error("--batch solo admite etapas de generación")

    cargar_env()
    if not bases(args.chars):
        sys.exit("No hay imágenes en bases/ (o ninguna coincide con --chars). Pon ahí <ID>.png")

    pasos = ["expresiones", "atuendos", "combinar", "poses", "eventos", "final", "revisar", "zip"] if args.etapa == "todo" else [args.etapa]
    if args.batch:
        fases = [pasos[:2], pasos[2:6]] if args.etapa == "todo" else [pasos]
        for i, fase in enumerate(fases):
            args.lote = []
            for paso in fase:
                ETAPAS[paso](args)
            etapa = args.etapa if len(fases) == 1 else f"todo-{i+1}"
            jobs = batch.submit("personaje", etapa, args.lote, args)
            if i == 0 and len(fases) > 1:
                busy = batch.active_keys()
                if any(t["destino"] in busy for t in args.lote) or (args.dry_run and args.lote):
                    print("Recoge la fase 1 con python batch.py recoger y repite todo --batch sin --rehacer para la fase 2.")
                    return
                if args.limit is not None:
                    args.limit -= sum(len(job["tareas"]) for job in jobs)
                    if not args.limit:
                        print("Límite alcanzado. Repite el comando para continuar.")
                        return
                if any(job.get("fallidas") for job in jobs):
                    print("Reintenta las solicitudes fallidas antes de continuar la fase 2.")
                    return
        return
    for paso in pasos:
        ETAPAS[paso](args)


if __name__ == "__main__":
    main()
