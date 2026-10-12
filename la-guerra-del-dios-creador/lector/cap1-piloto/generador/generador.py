#!/usr/bin/env python3
"""Generador de viñetas — «La Guerra del Dios Creador» (Animagine XL 4.0, en CPU).

QUÉ ES
  Un solo programa para dibujar las viñetas del manga en esta máquina, sin
  tarjeta gráfica. Junta las dos mitades que había:
  - de prompts-personajes/pruebas/probar_local.py: lee los prompts IGUAL que el
    Space público Asahina2K/animagine-xl-4.0. Los pesos «(etiqueta:1.2)» pesan
    de verdad y «\\(» es un paréntesis escrito. Agrega al final «masterpiece,
    high score, great score, absurdres» y usa Euler a, 28 pasos, CFG 5 y el
    azar de CPU con la semilla. El VAE va en fp32 y por mosaicos.
  - de arte-local/gen.py: IP-Adapter (mantener la cara de un personaje a partir
    de una imagen) y ControlNet de profundidad (forzar la composición).

CÓMO LEE LOS PROMPTS (y por qué así)
  El texto se convierte con la MISMA función de la tubería del Space
  (get_weighted_text_embeddings_sdxl, del archivo lpw_stable_diffusion_xl.py
  que ya está descargado). Esos números se le pasan a las tuberías oficiales
  de diffusers (StableDiffusionXLPipeline o la de ControlNet), que son las que
  saben de IP-Adapter y de ControlNet. La tubería del Space no sirve tal cual:
  siempre recalcula el texto e ignora lo que se le pase, y no sabe de
  ControlNet. No se usa compel: escribe los pesos con otra sintaxis («(x)1.3»,
  «x++») y los aplica con otra fórmula, y los prompts probados en el Space
  darían otras imágenes.
  Comprobado con prueba_pesos.py: «(x:1.3)» pesa 1,3 con la fórmula del
  Space, y «\\(texture\\)» llega como paréntesis escrito. Con --completa se
  comprueba además que, sin IP-Adapter ni ControlNet, salen los MISMOS
  latentes que en la tubería del Space con la misma semilla.

PRECISIÓN (medido el 06-10, README)
  --precision auto (por defecto): bf16 si la CPU tiene AMX y fp32 si no.
  Esta máquina se reinició el 06-10 sin AMX. Ahí bf16 tarda 117 s por paso
  a 832x1216 y fp32 tarda 42 s. Además, fp32 queda más cerca del Space (GPU
  en fp16). A cambio usa ~10,5 GB de RAM, contra ~5,8 GB en bf16.
  Detalle: si un trabajo no cabe en fp32, ese trabajo se hace en bf16 (ver MEMORIA).

USO
  ../../arte-local/venv/bin/python generador.py trabajos.json > log.txt 2>&1
  Opciones: --solo id1,id2      solo esos trabajos
            --revisar           valida el archivo y estima el tiempo, sin dibujar
            --hojas             solo rearma las hojas de contactos
            --precision auto|fp32|bf16
            --espera-memoria N  minutos que espera si falta RAM (por defecto 30)

TRABAJO (el archivo es una lista JSON de trabajos)
  {id, prompt, negative, width, height, seeds:[...], out_dir,
   ref_image?, ref_scale? (0.4), ref_weights? ("plus-face" | "plus"),
   ref_crop? ([x0,y0,x1,y1]), ref_gray? (true),
   control_image?, control_scale? (0.5), control_end? (0.7),
   steps? (28), cfg? (5), nota?}

QUÉ DEJA, por cada semilla, en out_dir:
  <id>_s<semilla>.png        en color, tal como sale
  <id>_s<semilla>_gris.png   copia en escala de grises (el manga es en tinta)
  <id>_s<semilla>.json       prompt exacto enviado, negativo, semilla, ajustes,
                             tiempos y memoria
  <id>_hoja.png              hoja de contactos: las candidatas lado a lado,
                             con la semilla escrita debajo
  <id>_referencia.png        (con IP-Adapter) la cara tal como se le dio
  Los PNG llevan además los ajustes dentro (campo de texto «parameters»).

RETOMABLE Y A LA VISTA
  Si la candidata ya existe, se salta. Los latentes se guardan ANTES de
  decodificar: si algo se corta en el VAE, la próxima corrida solo decodifica.
  Avisa cada paso (hora, viñeta, candidata, paso n/28) y, en las fases largas
  sin pasos (cargar modelos, decodificar), dice cada 30 s que sigue vivo.

MEMORIA (lo aprendido el 06-10)
  - El techo NO es la RAM de la máquina (15,7 GB). Lo que se lanza desde la
    terminal vive en un grupo de procesos (cgroup) con tope de 13,36 GB. El
    generador lee ese tope.
  - Primero codifica TODOS los textos y caras de referencia, y suelta esos
    codificadores (texto ~3 GB y cara ~2,5 GB en fp32). Después carga la UNet.
  - Antes de empezar, estima el pico de cada trabajo con lo medido. En fp32:
    11,5 GB sin extras, 13,0 con IP-Adapter y ~13,2 con ControlNet.
    IP-Adapter + ControlNet juntos no caben en fp32: lo comprobó el sistema
    cerrando el proceso. El trabajo que no cabe en fp32 se hace solo en bf16
    (cabe en ~8 GB, pero ~117 s por paso), se anuncia en el log y se deja
    para el final, así el modelo se recarga una sola vez.
  - IP-Adapter y ControlNet se cargan solo si un trabajo los pide, y se
    sueltan cuando el siguiente no los usa.
  - Antes de cada pieza mira si hay memoria. Si no hay (por ejemplo, otro
    proceso pesado), avisa y espera; si sigue sin haber, deja el trabajo
    pendiente y dice qué hacer.
  - Si aun así el sistema cierra el proceso por falta de memoria, queda una
    marca. La próxima corrida hace ese trabajo en bf16 en vez de volver a
    caer igual.
  - Si la memoria se acaba, el sistema cierra ESTE proceso y no otro
    (oom_score_adj 500).
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import glob
import hashlib
import importlib.util
import json
import os
import resource
import shutil
import signal
import sys
import threading
import time
import warnings

AQUI = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.abspath(os.path.join(AQUI, "..", ".."))
ARTE = os.path.join(SCRATCH, "arte-local")
os.environ.setdefault("HF_HOME", os.path.join(ARTE, "hf"))
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("DIFFUSERS_VERBOSITY", "error")
os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
warnings.filterwarnings("ignore")

import torch  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin  # noqa: E402

torch.set_num_threads(os.cpu_count() or 4)

MODELO = "cagliostrolab/animagine-xl-4.0"
CALIDAD = "masterpiece, high score, great score, absurdres"  # la casilla «Quality Tags» del Space
PASOS, CFG = 28, 5.0
IP_REPO = "h94/IP-Adapter"
IP_PESOS = {
    "plus-face": "ip-adapter-plus-face_sdxl_vit-h.safetensors",  # cara (lo probado)
    "plus": "ip-adapter-plus_sdxl_vit-h.safetensors",  # personaje/estilo general (no descargado al 06-10)
}
CN_REPO = "diffusers/controlnet-depth-sdxl-1.0-mid"
VERSION = "generador.py 2026-10-06"

# RAM (GB = GiB) medida el 06-10 a 832x1216, con la máquina sola (README):
#   fp32: 10,4 recién cargado · pico 11,45 sin extras · pico 13,02 con IP-Adapter ·
#         con IP-Adapter + ControlNet el sistema cerró el proceso (pasó de 13,3, el tope del grupo).
#   bf16: 5,5 recién cargado. IP-Adapter y ControlNet pesan la mitad que en fp32.
GB_CARGADO = {"fp32": 10.4, "bf16": 5.6}  # UNet + VAE (fp32) + Python
GB_IP = {
    "fp32": 1.6,
    "bf16": 0.8,
}  # medido el 06-10: pico con IP-Adapter 13,02 GB contra 11,45 sin él (+1,57). Con 1,7 mandaba a bf16 (3 veces más lento) las viñetas de 896x1152 y 1024x1024 por 0,02-0,04 GB
GB_CN = {"fp32": 1.1, "bf16": 0.55}
# Margen sobre lo estimado. Era 0,15; desde el 08-10-2026 es 0,10: con el modelo y la cara de referencia
# cargados en un proceso recién arrancado (12,1 GB de un tope de 13,36), una viñeta de 768x1344 pedía
# 1,07 + 0,15 y había 1,22, y se quedaba esperando sin fin. Lo medido en la tanda a del capítulo 2
# (c02_p10.2, mismo tamaño y con cara): pico de 13,21 GB al decodificar, tres veces sin cierre; es
# decir, 0,15 GB de sobra con el mismo tope. Con 0,10 el chequeo sigue dejando al menos eso libre.
MARGEN_GB = 0.10
# Segundos por paso a 832x1216 con CFG, medidos el 06-10 en esta máquina sin AMX (README).
SEG_PASO = {"fp32": 42.1, "bf16": 117.2}
SEG_VAE = 50

PRECISION = {"nombre": "fp32", "dtype": torch.float32}  # la del motor cargado en este momento
DTYPES = {"fp32": torch.float32, "bf16": torch.bfloat16}


def gb_activaciones(prec: str, w: int, h: int, cn: bool = False) -> float:
    """Lo que suma el cálculo sobre lo cargado (dibujo y VAE). fp32 sin extras: 11,45 - 10,4 = 1,05 GB."""
    r = w * h / (832 * 1216)
    act = (1.05 if prec == "fp32" else 0.8) * r
    if cn:
        # El ControlNet también calcula a tamaño completo. Era un estimado sin medir (0,6 GB en fp32);
        # desde el 09-10-2026 sale de la medida: c01_p1.1 (832x1216, fp32, con ControlNet) llegó a
        # 12,77 GB al dibujar = 10,4 cargado + 1,1 de la red + 1,05 de dibujo + 0,22 del ControlNet.
        # Se deja 0,35 (lo medido más un respiro). Con 0,6, un proceso recién arrancado (2,8 GB libres)
        # pedía 2,85 para cargarlo y se quedaba esperando sin fin.
        act += (0.35 if prec == "fp32" else 0.3) * r
    return act


def pico_estimado(prec: str, ip: bool, cn: bool, w: int, h: int) -> float:
    return (
        GB_CARGADO[prec]
        + (GB_IP[prec] if ip else 0)
        + (GB_CN[prec] if cn else 0)
        + gb_activaciones(prec, w, h, cn)
    )


def cpu_con_amx() -> bool:
    try:
        with open("/proc/cpuinfo") as f:
            return "amx_bf16" in f.read()
    except OSError:
        return False


# ---------------------------------------------------------------- avisos y memoria

_lock = threading.Lock()
_estado = {"fase": "arrancando", "desde": time.time(), "ultimo_log": time.time(), "pico_fase": 0.0}


def log(msg: str) -> None:
    with _lock:
        print(time.strftime("%H:%M:%S"), msg, flush=True)
        _estado["ultimo_log"] = time.time()


def _leer(ruta: str) -> str | None:
    try:
        with open(ruta) as f:
            return f.read().strip()
    except OSError:
        return None


def _stat(ruta: str, clave: str) -> int:
    for linea in (_leer(ruta) or "").splitlines():
        k, _, v = linea.partition(" ")
        if k == clave:
            return int(v)
    return 0


def _tope_grupo() -> list[tuple[float, float]]:
    """(tope, en uso) en GB de cada nivel del grupo de procesos (cgroup) que tenga tope de memoria.

    Ojo (06-10): esta máquina tiene 15,7 GB, pero lo que se lanza desde la terminal
    vive en un grupo con tope de 13,36 GB. El sistema cerró el generador al pasarlo,
    aunque /proc/meminfo decía que sobraba memoria. «En uso» descuenta la caché de
    archivos que nadie tiene abierta en memoria: el sistema la suelta antes de cerrar nada."""
    niveles = []
    for linea in (_leer("/proc/self/cgroup") or "").splitlines():
        partes = linea.split(":", 2)
        if len(partes) != 3:
            continue
        if "memory" in partes[1].split(","):  # cgroup v1
            ruta = partes[2]
            while True:
                base = "/sys/fs/cgroup/memory" + ruta
                tope = _leer(base + "/memory.limit_in_bytes")
                uso = _leer(base + "/memory.usage_in_bytes")
                if tope and uso and int(tope) < 2**60:
                    st = base + "/memory.stat"
                    cache = (
                        _stat(st, "total_inactive_file")
                        + _stat(st, "total_active_file")
                        - _stat(st, "total_mapped_file")
                    )
                    niveles.append((int(tope) / 2**30, (int(uso) - cache) / 2**30))
                if ruta in ("/", ""):
                    break
                ruta = os.path.dirname(ruta)
        elif (
            partes[0] == "0"
            and partes[1] == ""
            and os.path.exists("/sys/fs/cgroup/cgroup.controllers")
        ):  # cgroup v2
            ruta = partes[2]
            while True:
                base = "/sys/fs/cgroup" + ruta
                tope = _leer(base + "/memory.max")
                uso = _leer(base + "/memory.current")
                if tope and uso and tope != "max":
                    st = base + "/memory.stat"
                    cache = (
                        _stat(st, "inactive_file")
                        + _stat(st, "active_file")
                        - _stat(st, "file_mapped")
                    )
                    niveles.append((int(tope) / 2**30, (int(uso) - cache) / 2**30))
                if ruta in ("/", ""):
                    break
                ruta = os.path.dirname(ruta)
    return niveles


def tope_memoria() -> float:
    """El techo real de memoria para este proceso, en GB (el menor entre la máquina y su grupo)."""
    total = 0.0
    for linea in (_leer("/proc/meminfo") or "").splitlines():
        if linea.startswith("MemTotal:"):
            total = int(linea.split()[1]) / 2**20
    return min([total] + [t for t, _ in _tope_grupo()])


def memoria() -> tuple[float, float, float]:
    """(RAM de este proceso, RAM libre DE VERDAD para él, pico de este proceso), en GB.
    «Libre» es lo menor entre lo libre de la máquina y lo que le queda a su grupo de procesos."""
    with open("/proc/self/statm") as f:
        rss = int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**30
    libre = 0.0
    for linea in (_leer("/proc/meminfo") or "").splitlines():
        if linea.startswith("MemAvailable:"):
            libre = int(linea.split()[1]) / 2**20
            break
    for tope, uso in _tope_grupo():
        libre = min(libre, tope - uso)
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    return rss, max(libre, 0.0), pico


def fase(nombre: str) -> None:
    with _lock:
        _estado["fase"] = nombre
        _estado["desde"] = time.time()
        _estado["pico_fase"] = memoria()[0]


def pico_fase() -> float:
    return _estado["pico_fase"]


def _vigia() -> None:
    """Mide la RAM cada segundo y, si nadie ha escrito en 30 s, avisa que sigue vivo."""
    while True:
        time.sleep(1)
        rss, libre, _ = memoria()
        if rss > _estado["pico_fase"]:
            _estado["pico_fase"] = rss
        if time.time() - _estado["ultimo_log"] >= 30:
            log(
                f"… sigue trabajando: {_estado['fase']} ({time.time() - _estado['desde']:.0f} s) · RAM proceso {rss:.1f} GB · libre {libre:.1f} GB"
            )


def liberar() -> None:
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)  # devuelve al sistema la memoria ya soltada
    except OSError:
        pass


class FaltaMemoria(RuntimeError):
    pass


def asegurar_memoria(necesita: float, para: str, espera_min: float) -> None:
    """Si no hay RAM libre para `para`, lo dice, espera y, si no se libera, se rinde con un mensaje claro."""
    _, libre, _ = memoria()
    if libre >= necesita + MARGEN_GB:
        return
    log(
        f"AVISO MEMORIA: para {para} hacen falta ~{necesita:.1f} GB y hay {libre:.1f} GB libres. Espero a que se libere (hasta {espera_min:.0f} min)."
    )
    fin = time.time() + espera_min * 60
    while time.time() < fin:
        time.sleep(30)
        _, libre, _ = memoria()
        if libre >= necesita + MARGEN_GB:
            log(f"memoria liberada: {libre:.1f} GB libres; sigo")
            return
        log(
            f"… esperando memoria para {para}: {libre:.1f} GB libres de ~{necesita + MARGEN_GB:.1f} GB"
        )
    raise FaltaMemoria(
        f"no alcanzó la memoria para {para} (~{necesita:.1f} GB; libres {libre:.1f} GB)"
    )


def ceder_ante_el_oom() -> None:
    """Si la máquina se queda sin RAM, que el sistema cierre ESTE proceso y no otro (p. ej. un lote en curso)."""
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("500")
    except OSError:
        pass


# ---------------------------------------------------------------- trabajos


def ruta_snapshot(repo: str) -> str:
    rutas = glob.glob(
        os.path.join(
            os.environ["HF_HOME"], "hub", "models--" + repo.replace("/", "--"), "snapshots", "*"
        )
    )
    if not rutas:
        raise SystemExit(f"No encuentro el modelo {repo} en {os.environ['HF_HOME']}")
    return rutas[0]


def leer_trabajos(archivo: str) -> list[dict]:
    with open(archivo, encoding="utf-8") as f:
        trabajos = json.load(f)
    if not isinstance(trabajos, list):
        raise SystemExit("El archivo de trabajos debe ser una LISTA JSON: [ {...}, {...} ]")
    errores, ids = [], set()
    for n, t in enumerate(trabajos, 1):
        quien = f"trabajo {n} ({t.get('id', 'sin id')})"
        for k in ("id", "prompt", "negative", "width", "height", "seeds", "out_dir"):
            if k not in t:
                errores.append(f"{quien}: falta «{k}»")
        if t.get("id") in ids:
            errores.append(f"{quien}: el id está repetido")
        ids.add(t.get("id"))
        if (
            not isinstance(t.get("seeds"), list)
            or not t.get("seeds")
            or not all(isinstance(s, int) for s in t.get("seeds", []))
        ):
            errores.append(
                f"{quien}: «seeds» debe ser una lista de números enteros, p. ej. [1201, 1202]"
            )
        elif len(set(t["seeds"])) != len(t["seeds"]):
            errores.append(f"{quien}: hay semillas repetidas")
        for k in ("width", "height"):
            if isinstance(t.get(k), int) and t[k] % 8:
                errores.append(f"{quien}: «{k}» = {t[k]} debe ser múltiplo de 8 (mejor de 64)")
        if t.get("ref_image") and not os.path.exists(t["ref_image"]):
            errores.append(f"{quien}: no existe la imagen de referencia {t['ref_image']}")
        if t.get("ref_weights", "plus-face") not in IP_PESOS:
            errores.append(f"{quien}: «ref_weights» debe ser uno de {list(IP_PESOS)}")
        if t.get("ref_crop") is not None and (
            not isinstance(t["ref_crop"], list) or len(t["ref_crop"]) != 4
        ):
            errores.append(f"{quien}: «ref_crop» debe ser [x0, y0, x1, y1] en píxeles")
        if t.get("control_image") and not os.path.exists(t["control_image"]):
            errores.append(f"{quien}: no existe el mapa de control {t['control_image']}")
        if not 0 <= float(t.get("ref_scale", 0.4)) <= 1.5:
            errores.append(f"{quien}: «ref_scale» fuera de rango (0 a 1.5)")
        if not 0 < float(t.get("control_end", 0.7)) <= 1:
            errores.append(f"{quien}: «control_end» es una fracción de los pasos (0 a 1)")
    if errores:
        raise SystemExit("El archivo de trabajos tiene errores:\n  - " + "\n  - ".join(errores))
    return trabajos


def prompt_enviado(t: dict) -> str:
    p = t["prompt"].strip().rstrip(",")
    return p if p.endswith(CALIDAD) else f"{p}, {CALIDAD}"


def _hash_archivo(ruta: str) -> str:
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def ajustes(t: dict, prec: str | None = None) -> dict:
    """Todo lo que decide la imagen, en un solo lugar (va al JSON y a la firma)."""
    a = {
        "modelo": MODELO,
        "prompt_enviado": prompt_enviado(t),
        "negativo_enviado": t["negative"],
        "ancho": t["width"],
        "alto": t["height"],
        "pasos": int(t.get("steps", PASOS)),
        "cfg": float(t.get("cfg", CFG)),
        "sampler": "Euler a (EulerAncestralDiscreteScheduler)",
        "precision": prec or PRECISION["nombre"],
        "ip_adapter": None,
        "controlnet": None,
    }
    if t.get("ref_image"):
        a["ip_adapter"] = {
            "imagen": t["ref_image"],
            "imagen_sha256": _hash_archivo(t["ref_image"]),
            "recorte": t.get("ref_crop"),
            "gris": bool(t.get("ref_gray", True)),
            "escala": float(t.get("ref_scale", 0.4)),
            "pesos": IP_PESOS[t.get("ref_weights", "plus-face")],
            "codificador": "h94/IP-Adapter models/image_encoder (ViT-H)",
        }
    if t.get("control_image"):
        a["controlnet"] = {
            "mapa": t["control_image"],
            "mapa_sha256": _hash_archivo(t["control_image"]),
            "modelo": CN_REPO,
            "escala": float(t.get("control_scale", 0.5)),
            "hasta": float(t.get("control_end", 0.7)),
        }
    return a


def firma(a: dict, semilla: int) -> str:
    return hashlib.sha256(
        json.dumps({**a, "semilla": semilla}, sort_keys=True).encode()
    ).hexdigest()[:16]


def rutas(t: dict, semilla: int) -> dict:
    base = os.path.join(t["out_dir"], f"{t['id']}_s{semilla}")
    return {
        "png": base + ".png",
        "gris": base + "_gris.png",
        "json": base + ".json",
        "lat": base + ".latentes.pt",
    }


_marca_actual = {"ruta": None}


def _arranque_maquina() -> str:
    """Identificador de este arranque de la máquina: cambia cada vez que se reinicia."""
    return (_leer("/proc/sys/kernel/random/boot_id") or "").strip()


def _cierres_por_memoria() -> int | None:
    """Cuántos procesos ha cerrado el sistema por falta de memoria en el grupo de este proceso
    (cgroup v1: «oom_kill» de memory.oom_control; v2: «oom_kill» de memory.events), sumando
    los niveles de arriba. None si no se puede leer."""
    total, leido = 0, False
    for linea in (_leer("/proc/self/cgroup") or "").splitlines():
        partes = linea.split(":", 2)
        if len(partes) != 3:
            continue
        if "memory" in partes[1].split(","):
            raiz, archivo = "/sys/fs/cgroup/memory", "/memory.oom_control"
        elif partes[0] == "0" and partes[1] == "":
            raiz, archivo = "/sys/fs/cgroup", "/memory.events"
        else:
            continue
        ruta = partes[2]
        while True:
            for renglon in (_leer(raiz + ruta.rstrip("/") + archivo) or "").splitlines():
                if renglon.startswith("oom_kill "):
                    total += int(renglon.split()[1])
                    leido = True
            if ruta in ("/", ""):
                break
            ruta = os.path.dirname(ruta)
    return total if leido else None


def marcar_en_curso(t: dict, semilla: int, prec: str) -> None:
    """Deja una marca mientras dibuja. Si el sistema cierra el proceso por falta de memoria
    (no hay aviso posible), la marca queda y la próxima corrida hace ese trabajo en bf16.
    La marca guarda el arranque de la máquina y el contador de cierres por memoria, para
    no confundir un reinicio de la máquina con falta de memoria (pasó el 06-10: el
    contenedor se apagó a mitad de un retrato y la corrida siguiente lo pasó a bf16, 3 veces más lento)."""
    ruta = os.path.join(t["out_dir"], "_cache", f"en_curso_{t['id']}_s{semilla}.json")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w") as f:
        json.dump(
            {
                "precision": prec,
                "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
                "arranque": _arranque_maquina(),
                "cierres_por_memoria": _cierres_por_memoria(),
                "pid": os.getpid(),
            },
            f,
        )
    _marca_actual["ruta"] = ruta


def quitar_marca() -> None:
    if _marca_actual["ruta"] and os.path.exists(_marca_actual["ruta"]):
        os.remove(_marca_actual["ruta"])
    _marca_actual["ruta"] = None


def _al_recibir_senal(signum, frame) -> None:
    """Un cierre pedido (kill, fin de plazo) no es falta de memoria: se va sin dejar marca."""
    quitar_marca()
    log(f"recibí la señal {signum}: me detengo sin marcar el trabajo como cortado por memoria")
    sys.exit(128 + signum)


def se_corto_antes(t: dict, prec: str) -> bool:
    """¿La corrida anterior murió por falta de memoria dibujando este trabajo en esta precisión?

    Solo cuenta si fue en este mismo arranque de la máquina y el contador de cierres por
    memoria subió desde que se puso la marca. Si la máquina se reinició, o el contador no
    subió (lo cerró otra cosa), la marca se borra y el trabajo sigue en la precisión normal.
    Si no se puede leer el contador, se asume lo prudente: falta de memoria."""
    cortado = False
    for ruta in glob.glob(
        os.path.join(t["out_dir"], "_cache", f"en_curso_{glob.escape(t['id'])}_s*.json")
    ):
        try:
            with open(ruta) as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        if m.get("precision") != prec:
            continue
        arranque, antes, ahora = (
            m.get("arranque"),
            m.get("cierres_por_memoria"),
            _cierres_por_memoria(),
        )
        if arranque and arranque != _arranque_maquina():
            log(
                f"  {t['id']}: la corrida anterior se cortó porque la máquina se reinició, no por memoria; sigue en {prec}"
            )
            os.remove(ruta)
        elif arranque and antes is not None and ahora is not None and ahora <= antes:
            log(
                f"  {t['id']}: la corrida anterior se cortó sin falta de memoria (contador {antes} → {ahora}); sigue en {prec}"
            )
            os.remove(ruta)
        else:
            cortado = True
    return cortado


def candidata_hecha(t: dict, semilla: int, a: dict) -> bool:
    r = rutas(t, semilla)
    if not (os.path.exists(r["png"]) and os.path.exists(r["json"])):
        return False
    if not os.path.exists(r["gris"]):
        Image.open(r["png"]).convert("L").save(r["gris"])
    try:
        with open(r["json"], encoding="utf-8") as f:
            vieja = json.load(f).get("firma")
    except (OSError, ValueError):
        vieja = None
    if vieja != firma(a, semilla):
        log(
            f"[{t['id']}] OJO: la semilla {semilla} ya existe pero con OTRO prompt o ajustes (o en otra precisión). No la piso: bórrela (o cambie el id) si quiere rehacerla."
        )
    return True


# ---------------------------------------------------------------- texto (igual que el Space) y caras


def cargar_lpw():
    rutas_lpw = glob.glob(
        os.path.join(
            os.environ["HF_HOME"], "modules/diffusers_modules/git/lpw_stable_diffusion_xl.py"
        )
    )
    if not rutas_lpw:
        raise SystemExit(
            "No encuentro lpw_stable_diffusion_xl.py (la tubería del Space) en HF_HOME/modules"
        )
    spec = importlib.util.spec_from_file_location("lpw_stable_diffusion_xl_space", rutas_lpw[0])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Textos:
    """Lo mínimo que pide get_weighted_text_embeddings_sdxl: los dos tokenizadores y los dos codificadores."""

    _execution_device = torch.device("cpu")

    def __init__(self, ruta: str, dtype=None):
        from transformers import CLIPTextModel, CLIPTextModelWithProjection, CLIPTokenizer

        dtype = dtype or PRECISION["dtype"]
        self.tokenizer = CLIPTokenizer.from_pretrained(ruta, subfolder="tokenizer")
        self.tokenizer_2 = CLIPTokenizer.from_pretrained(ruta, subfolder="tokenizer_2")
        self.text_encoder = CLIPTextModel.from_pretrained(
            ruta, subfolder="text_encoder", dtype=dtype
        ).eval()
        self.text_encoder_2 = CLIPTextModelWithProjection.from_pretrained(
            ruta, subfolder="text_encoder_2", dtype=dtype
        ).eval()


@torch.no_grad()
def codificar(lpw, textos, prompt: str, negativo: str) -> dict:
    pe, ne, pp, npp = lpw.get_weighted_text_embeddings_sdxl(
        textos, prompt=prompt, neg_prompt=negativo, device=torch.device("cpu")
    )
    return {
        "prompt_embeds": pe,
        "negative_prompt_embeds": ne,
        "pooled_prompt_embeds": pp,
        "negative_pooled_prompt_embeds": npp,
    }


def _cache_ref(t: dict, ip: dict) -> str:
    clave = hashlib.sha256(
        json.dumps([ip["imagen_sha256"], ip["recorte"], ip["gris"]]).encode()
    ).hexdigest()[:16]
    return os.path.join(t["out_dir"], "_cache", f"ref_{clave}.pt")


def preparar_referencia(t: dict, ip: dict) -> Image.Image:
    img = Image.open(ip["imagen"]).convert("RGB")
    if ip["recorte"]:
        img = img.crop(tuple(ip["recorte"]))
    if ip["gris"]:
        img = img.convert("L").convert("RGB")
    if abs(img.width - img.height) > 0.05 * max(img.size):
        log(
            f"[{t['id']}] OJO: la referencia mide {img.width}x{img.height}; el IP-Adapter solo mira el cuadrado del centro. Para plus-face conviene recortar la cara con «ref_crop»."
        )
    img.save(os.path.join(t["out_dir"], f"{t['id']}_referencia.png"))
    return img


@torch.no_grad()
def codificar_referencias(pendientes: list[tuple[dict, dict]]) -> None:
    """Lo que el IP-Adapter «ve» de cada cara. Mismo cálculo que diffusers (encode_image con capas ocultas,
    y una imagen en ceros para el lado negativo del CFG). Queda en disco; el codificador se suelta enseguida."""
    faltan = [
        (t, a["ip_adapter"])
        for t, a in pendientes
        if a["ip_adapter"] and not os.path.exists(_cache_ref(t, a["ip_adapter"]))
    ]
    if not faltan:
        return
    from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection

    fase("codificando caras de referencia (ViT-H)")
    log(f"cargando el codificador de imagen del IP-Adapter (ViT-H, {PRECISION['nombre']})…")
    enc = CLIPVisionModelWithProjection.from_pretrained(
        IP_REPO, subfolder="models/image_encoder", dtype=PRECISION["dtype"], local_files_only=True
    ).eval()
    fx = (
        CLIPImageProcessor()
    )  # el mismo que arma diffusers: lado corto 224 y recorte central de 224x224
    for t, ip in faltan:
        px = fx(preparar_referencia(t, ip), return_tensors="pt").pixel_values.to(PRECISION["dtype"])
        pos = enc(px, output_hidden_states=True).hidden_states[-2]
        neg = enc(torch.zeros_like(px), output_hidden_states=True).hidden_states[-2]
        destino = _cache_ref(t, ip)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        torch.save(
            torch.cat([neg[None], pos[None]]).float(), destino
        )  # (2, 1, 257, 1280): formato de diffusers con CFG
        log(f"[{t['id']}] cara de referencia codificada ({os.path.basename(destino)})")
    del enc
    liberar()
    log("codificador de imagen soltado")


# ---------------------------------------------------------------- imagen


class Motor:
    """UNet + VAE cargados una vez; IP-Adapter y ControlNet se cargan solo si un trabajo los pide, y se sueltan después."""

    def __init__(self, ruta: str, espera_min: float, prec: str | None = None):
        from diffusers import (
            AutoencoderKL,
            EulerAncestralDiscreteScheduler,
            StableDiffusionXLPipeline,
        )

        self.espera_min = espera_min
        self.prec = prec or PRECISION["nombre"]
        PRECISION.update(nombre=self.prec, dtype=DTYPES[self.prec])
        asegurar_memoria(GB_CARGADO[self.prec], f"cargar la UNet en {self.prec}", espera_min)
        fase(f"cargando UNet ({PRECISION['nombre']}) y VAE")
        t = time.time()
        log(
            f"cargando el modelo (UNet {PRECISION['nombre']} + VAE fp32, sin los codificadores de texto)…"
        )
        vae = AutoencoderKL.from_pretrained(
            ruta, subfolder="vae", dtype=torch.float32
        )  # fp32 desde el archivo fp16: sin pérdida
        self.pipe = StableDiffusionXLPipeline.from_pretrained(
            ruta,
            vae=vae,
            text_encoder=None,
            text_encoder_2=None,
            dtype=PRECISION["dtype"],
            add_watermarker=False,
        )
        self.pipe.vae.enable_tiling()  # decodificar por mosaicos: menos memoria pico (OOM del 05-10)
        self.pipe.set_progress_bar_config(disable=True)
        self.pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(
            self.pipe.scheduler.config
        )  # igual que el Space
        liberar()
        self.t_carga = time.time() - t
        self.ip_pesos = None  # nombre del archivo de pesos cargado, o None
        self.cn_pipe = None
        rss, libre, _ = memoria()
        self.rss_cargado = (
            rss  # RAM con todo lo cargado y sin dibujar: lo que pase de aquí es cálculo retenido
        )
        log(
            f"modelo cargado en {self.t_carga:.0f} s · RAM proceso {rss:.1f} GB · libre {libre:.1f} GB"
        )

    def soltar(self) -> None:
        self.cn_pipe = None
        self.pipe = None
        liberar()

    def falta(self, gb: float) -> float:
        """Lo que hace falta de RAM nueva para DIBUJAR: se descuenta la que el proceso ya retiene de la
        candidata anterior (la soltó pero no la devolvió al sistema, y el cálculo la vuelve a usar: así
        se comprobó el 08-10-2026, cuatro candidatas seguidas en fp32). Sin esto, en fp32 (máquina sin
        AMX) esperaba su propia memoria para siempre (c02_p5.2, 28 min)."""
        liberar()
        retenida = max(0.0, memoria()[0] - self.rss_cargado)
        return max(0.0, gb - retenida)

    def cargar_o_reiniciar(self, gb: float, que: str) -> None:
        """Antes de CARGAR pesos (IP-Adapter, ControlNet). Esos pesos van a memoria nueva y no reusan la
        retenida, así que no se descuenta nada. Si no alcanza y el proceso ya dibujó (retiene memoria),
        en vez de esperar se reinicia a sí mismo: el proceso nuevo carga el modelo en segundos y retoma
        donde iba, porque salta las candidatas ya hechas (08-10-2026: c02_p9.1 esperaba 1,6 GB para
        el IP-Adapter con 1,3 GB libres y 1 GB retenido de la viñeta anterior)."""
        liberar()
        _, libre, _ = memoria()
        if libre >= gb + MARGEN_GB:
            return
        retenida = max(0.0, memoria()[0] - self.rss_cargado)
        if retenida > 0.3:  # un proceso recién reiniciado no retiene nada: no se reinicia en bucle
            log(
                f"AVISO MEMORIA: para {que} hacen falta ~{gb:.1f} GB y hay {libre:.1f} GB libres; el proceso retiene {retenida:.1f} GB de dibujos anteriores. Me reinicio para empezar con la memoria limpia (retomo donde iba)."
            )
            sys.stdout.flush()
            os.execv(sys.executable, [sys.executable] + sys.argv)
        asegurar_memoria(gb, que, self.espera_min)

    def soltar_lo_que_sobra(self, a: dict) -> None:
        """Antes de cargar nada para el trabajo nuevo, suelta lo que este no usa. Sin esto, al pasar de
        un trabajo con ControlNet a uno con cara de referencia, el IP-Adapter se intentaba cargar con el
        ControlNet todavía en memoria (se soltaba recién en preparar_cn, después), no cabían los dos y se
        quedaba esperando una memoria que nunca se liberaba: así pasó el 10-10-2026, de c03_p1.1 a
        c03_p2.3 (1,7 GB libres para 1,6 + 0,1 de margen)."""
        if not a["controlnet"] and self.cn_pipe is not None:
            log("soltando el ControlNet (este trabajo no lo usa)")
            self.cn_pipe = None
            self.rss_cargado -= GB_CN[self.prec]
            liberar()
        if not a["ip_adapter"] and self.ip_pesos:
            log("soltando el IP-Adapter (este trabajo no lo usa)")
            self.pipe.unload_ip_adapter()
            self.ip_pesos = None
            self.rss_cargado -= GB_IP[self.prec]
            liberar()

    # --- IP-Adapter
    def preparar_ip(self, t: dict, a: dict) -> list | None:
        if not a["ip_adapter"]:
            if self.ip_pesos:
                log("soltando el IP-Adapter (este trabajo no lo usa)")
                self.pipe.unload_ip_adapter()
                self.ip_pesos = None
                self.rss_cargado -= GB_IP[self.prec]
                liberar()
            return None
        ip = a["ip_adapter"]
        if self.ip_pesos != ip["pesos"]:
            if self.ip_pesos:
                self.pipe.unload_ip_adapter()
                self.rss_cargado -= GB_IP[self.prec]
                liberar()
            self.cargar_o_reiniciar(GB_IP[self.prec], "cargar el IP-Adapter")
            asegurar_descarga(IP_REPO, "sdxl_models/" + ip["pesos"], "≈850 MB")
            fase(f"cargando IP-Adapter {ip['pesos']}")
            self.pipe.load_ip_adapter(
                IP_REPO,
                subfolder="sdxl_models",
                weight_name=ip["pesos"],
                image_encoder_folder=None,
                local_files_only=True,
            )
            self.ip_pesos = ip["pesos"]
            rss, libre, _ = memoria()
            self.rss_cargado += GB_IP[self.prec]
            log(
                f"IP-Adapter cargado: {ip['pesos']} · RAM proceso {rss:.1f} GB · libre {libre:.1f} GB"
            )
        self.pipe.set_ip_adapter_scale(ip["escala"])
        return [torch.load(_cache_ref(t, ip)).to(PRECISION["dtype"])]

    # --- ControlNet
    def preparar_cn(self, t: dict, a: dict) -> dict:
        if not a["controlnet"]:
            if self.cn_pipe is not None:
                log("soltando el ControlNet (este trabajo no lo usa)")
                self.cn_pipe = None
                self.rss_cargado -= GB_CN[self.prec]
                liberar()
            return {}
        cn = a["controlnet"]
        if self.cn_pipe is None:
            junto = " junto con el IP-Adapter" if self.ip_pesos else ""
            necesita = GB_CN[self.prec] + gb_activaciones(self.prec, t["width"], t["height"], True)
            try:
                self.cargar_o_reiniciar(necesita, f"ControlNet{junto}")
            except FaltaMemoria as e:
                if self.prec == "fp32":
                    raise FaltaMemoria(
                        f"{e}. Vía: córralo aparte con --precision bf16 --solo {t['id']} (cabe en ~8 GB, pero ~117 s por paso)"
                    ) from None
                raise
            fase("cargando ControlNet depth")
            from diffusers import ControlNetModel, StableDiffusionXLControlNetPipeline

            red = ControlNetModel.from_pretrained(
                ruta_snapshot(CN_REPO), variant="fp16", dtype=PRECISION["dtype"]
            )
            p = self.pipe
            self.cn_pipe = StableDiffusionXLControlNetPipeline(
                vae=p.vae, text_encoder=None, text_encoder_2=None, tokenizer=p.tokenizer, tokenizer_2=p.tokenizer_2,
                unet=p.unet, controlnet=red, scheduler=p.scheduler, add_watermarker=False,
            )  # fmt: skip
            self.cn_pipe.set_progress_bar_config(disable=True)
            rss, libre, _ = memoria()
            self.rss_cargado += GB_CN[self.prec]
            log(
                f"ControlNet depth cargado (comparte UNet y VAE) · RAM proceso {rss:.1f} GB · libre {libre:.1f} GB"
            )
        mapa = Image.open(cn["mapa"]).convert("RGB")
        if abs(mapa.width / mapa.height - t["width"] / t["height"]) > 0.01:
            log(
                f"[{t['id']}] OJO: el mapa mide {mapa.width}x{mapa.height} y la viñeta {t['width']}x{t['height']}: se estirará y la composición saldrá deformada"
            )
        return {
            "image": mapa,
            "controlnet_conditioning_scale": cn["escala"],
            "control_guidance_end": cn["hasta"],
        }

    # --- una candidata
    def dibujar(
        self,
        t: dict,
        a: dict,
        textos: dict,
        ip_embeds,
        cn_kwargs: dict,
        semilla: int,
        n: int,
        total: int,
    ) -> dict:
        r = rutas(t, semilla)
        f = firma(a, semilla)
        quien = f"[{t['id']}] candidata {n}/{total} (semilla {semilla})"
        tiempos = {"difusion": None, "vae": None}
        picos = {}
        lat = None
        if os.path.exists(r["lat"]):
            try:
                guardado = torch.load(r["lat"])
                if guardado.get("firma") == f:
                    lat = guardado["latentes"]
                    log(f"{quien}: retomo desde los latentes guardados (solo falta decodificar)")
            except Exception as e:  # noqa: BLE001
                log(f"{quien}: latentes guardados ilegibles ({e}); se dibuja de nuevo")
        if lat is None:
            asegurar_memoria(
                self.falta(gb_activaciones(self.prec, t["width"], t["height"], bool(cn_kwargs))),
                f"dibujar {t['id']}",
                self.espera_min,
            )
            marcar_en_curso(t, semilla, self.prec)
            runner = self.cn_pipe if cn_kwargs else self.pipe
            pasos = a["pasos"]
            fase(f"{quien} difusión")
            t0 = time.time()
            marca = [t0]
            log(
                f"{quien}: empieza ({pasos} pasos, {t['width']}x{t['height']}, CFG {a['cfg']}, {PRECISION['nombre']})"
            )

            def cada_paso(_p, i, _ts, kw):
                ahora = time.time()
                rss, libre, _ = memoria()
                resto = (ahora - t0) / (i + 1) * (pasos - i - 1)
                log(
                    f"{quien}: paso {i + 1}/{pasos} · {ahora - marca[0]:.0f} s este paso · faltan ~{resto / 60:.0f} min · RAM {rss:.1f} GB · libre {libre:.1f} GB"
                )
                marca[0] = ahora
                return kw

            extra = dict(cn_kwargs)
            if ip_embeds is not None:
                extra["ip_adapter_image_embeds"] = ip_embeds
            textos = {k: v.to(PRECISION["dtype"]) for k, v in textos.items()}
            gen = torch.Generator("cpu").manual_seed(semilla)
            with torch.no_grad():
                lat = runner(
                    **textos,
                    width=t["width"],
                    height=t["height"],
                    guidance_scale=a["cfg"],
                    num_inference_steps=pasos,
                    generator=gen,
                    output_type="latent",
                    callback_on_step_end=cada_paso,
                    **extra,
                ).images
            tiempos["difusion"] = round(time.time() - t0, 1)
            picos["difusion"] = round(pico_fase(), 2)
            # los latentes se guardan ANTES de decodificar: si la memoria se acaba
            # en el VAE (pasó el 05-10), no se pierde la difusión
            torch.save({"latentes": lat, "firma": f}, r["lat"])
        liberar()
        fase(f"{quien} decodificando (VAE por mosaicos)")
        log(f"{quien}: decodificando con el VAE…")
        t1 = time.time()
        with torch.no_grad():
            img = self.pipe.vae.decode(lat.float() / self.pipe.vae.config.scaling_factor).sample
            img = self.pipe.image_processor.postprocess(img, output_type="pil")[0]
        tiempos["vae"] = round(time.time() - t1, 1)
        picos["vae"] = round(pico_fase(), 2)
        return {"img": img, "tiempos": tiempos, "picos": picos, "firma": f}


def asegurar_descarga(repo: str, archivo: str, tamano: str) -> None:
    from huggingface_hub import hf_hub_download

    try:
        hf_hub_download(repo, archivo, local_files_only=True)
    except Exception:  # noqa: BLE001
        libre_disco = shutil.disk_usage(os.environ["HF_HOME"]).free / 2**30
        if libre_disco < 3:
            raise SystemExit(
                f"Falta {repo}/{archivo} ({tamano}) y quedan solo {libre_disco:.1f} GB de disco: no lo descargo"
            )
        log(
            f"no está descargado {repo}/{archivo}: lo descargo ({tamano}; quedan {libre_disco:.1f} GB de disco)"
        )
        fase(f"descargando {archivo}")
        hf_hub_download(repo, archivo)


# ---------------------------------------------------------------- salida


def guardar(t: dict, a: dict, semilla: int, res: dict, extra: dict) -> None:
    r = rutas(t, semilla)
    info = PngImagePlugin.PngInfo()
    info.add_text(
        "parameters",
        f"{a['prompt_enviado']}\nNegative prompt: {a['negativo_enviado']}\nSteps: {a['pasos']}, Sampler: Euler a, CFG scale: {a['cfg']}, "
        f"Seed: {semilla}, Size: {a['ancho']}x{a['alto']}, Model: {MODELO}, Precision: {a['precision']}"
        + (
            f", IP-Adapter: {a['ip_adapter']['pesos']} {a['ip_adapter']['escala']}"
            if a["ip_adapter"]
            else ""
        )
        + (
            f", ControlNet: depth {a['controlnet']['escala']} hasta {a['controlnet']['hasta']}"
            if a["controlnet"]
            else ""
        ),
    )
    res["img"].save(r["png"], pnginfo=info)
    res["img"].convert("L").save(r["gris"], pnginfo=info)
    registro = {
        "id": t["id"],
        "semilla": semilla,
        "archivo_color": r["png"],
        "archivo_gris": r["gris"],
        **a,
        "prompt_del_trabajo": t["prompt"],
        "tuberia": "texto: get_weighted_text_embeddings_sdxl de lpw_stable_diffusion_xl (la del Space) · imagen: "
        + (
            "StableDiffusionXLControlNetPipeline"
            if a["controlnet"]
            else "StableDiffusionXLPipeline"
        )
        + " de diffusers",
        "precision_detalle": f"UNet y codificadores en {a['precision']}; VAE en float32, por mosaicos",
        "azar": "torch.Generator('cpu').manual_seed(semilla)",
        "versiones": {
            "torch": torch.__version__,
            "diffusers": _version("diffusers"),
            "transformers": _version("transformers"),
        },
        "segundos": {**res["tiempos"], **extra.get("segundos", {})},
        "memoria_gb": {
            "pico_difusion": res["picos"].get("difusion"),
            "pico_vae": res["picos"].get("vae"),
            "pico_proceso": round(memoria()[2], 2),
        },
        "firma": res["firma"],
        "generador": VERSION,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "nota": t.get("nota", ""),
    }
    with open(r["json"], "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=2)
    if os.path.exists(r["lat"]):
        os.remove(r["lat"])  # ya está el PNG: los latentes sobran (cuidar el disco)
    quitar_marca()


def _version(paquete: str) -> str:
    try:
        from importlib.metadata import version

        return version(paquete)
    except Exception:  # noqa: BLE001
        return "?"


def _fuente(tam: int, negrita: bool = False):
    nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(os.path.join("/usr/share/fonts/truetype/dejavu", nombre), tam)
    except OSError:
        return ImageFont.load_default(size=tam)


def hoja_contactos(t: dict) -> str | None:
    """Las candidatas de una viñeta lado a lado (en gris, como irán al manga), con la semilla debajo."""
    alto_mini = 640
    piezas = []
    for s in t["seeds"]:
        g = rutas(t, s)["gris"]
        piezas.append((s, Image.open(g).convert("L") if os.path.exists(g) else None))
    if not any(img for _, img in piezas):
        return None
    ancho_mini = round(alto_mini * t["width"] / t["height"])
    sep, cab, pie = 16, 56, 44
    hoja = Image.new(
        "L", (max(sep + len(piezas) * (ancho_mini + sep), 900), cab + alto_mini + pie), 255
    )
    d = ImageDraw.Draw(hoja)
    modo = []
    if t.get("ref_image"):
        modo.append(f"IP-Adapter {t.get('ref_weights', 'plus-face')} {t.get('ref_scale', 0.4)}")
    if t.get("control_image"):
        modo.append(
            f"ControlNet depth {t.get('control_scale', 0.5)} hasta {int(100 * t.get('control_end', 0.7))}%"
        )
    titulo = f"{t['id']} · {len(piezas)} candidata(s) · {t['width']}x{t['height']}, {t.get('steps', PASOS)} pasos, CFG {t.get('cfg', CFG)}"
    d.text((sep, 8), titulo, fill=0, font=_fuente(20, True))
    if modo:
        d.text((sep, 32), " + ".join(modo), fill=0, font=_fuente(16))
    for i, (s, img) in enumerate(piezas):
        x = sep + i * (ancho_mini + sep)
        if img is None:
            d.rectangle([x, cab, x + ancho_mini, cab + alto_mini], outline=0, width=2)
            d.text((x + 20, cab + alto_mini // 2), "falta", fill=0, font=_fuente(28, True))
        else:
            hoja.paste(img.resize((ancho_mini, alto_mini), Image.LANCZOS), (x, cab))
        d.text((x, cab + alto_mini + 8), f"semilla {s}", fill=0, font=_fuente(26, True))
    destino = os.path.join(t["out_dir"], f"{t['id']}_hoja.png")
    hoja.save(destino)
    return destino


# ---------------------------------------------------------------- programa


def elegir_precision(pedida: str) -> None:
    amx = cpu_con_amx()
    nombre = pedida if pedida != "auto" else ("bf16" if amx else "fp32")
    PRECISION["nombre"] = nombre
    PRECISION["dtype"] = torch.float32 if nombre == "fp32" else torch.bfloat16
    motivo = (
        "pedida"
        if pedida != "auto"
        else ("la CPU tiene AMX" if amx else "la CPU NO tiene AMX: bf16 iría ~3 veces más lento")
    )
    log(f"precisión {nombre} ({motivo})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generador de viñetas (Animagine XL 4.0, CPU)")
    ap.add_argument("trabajos")
    ap.add_argument("--solo", help="ids separados por coma")
    ap.add_argument("--revisar", action="store_true", help="valida y estima, sin dibujar")
    ap.add_argument("--hojas", action="store_true", help="solo rearma las hojas de contactos")
    ap.add_argument("--precision", choices=["auto", "fp32", "bf16"], default="auto")
    ap.add_argument(
        "--espera-memoria", type=float, default=30, help="minutos que espera si falta RAM"
    )
    args = ap.parse_args()
    signal.signal(signal.SIGTERM, _al_recibir_senal)
    signal.signal(signal.SIGHUP, _al_recibir_senal)

    trabajos = leer_trabajos(args.trabajos)
    if args.solo:
        quiero = {x.strip() for x in args.solo.split(",")}
        trabajos = [t for t in trabajos if t["id"] in quiero]
    for t in trabajos:
        os.makedirs(t["out_dir"], exist_ok=True)
    if args.hojas:
        for t in trabajos:
            log(f"hoja de contactos: {hoja_contactos(t)}")
        return

    log(
        f"{VERSION} · {len(trabajos)} trabajo(s) · torch {torch.__version__} · {torch.get_num_threads()} hilos"
    )
    elegir_precision(args.precision)
    base = PRECISION["nombre"]
    rss, libre, _ = memoria()
    capacidad = (
        libre + rss
    )  # lo que este proceso puede llegar a usar, contando otros procesos que ya estén corriendo
    log(
        f"memoria: tope {tope_memoria():.1f} GB para este grupo de procesos; disponible para el generador ~{capacidad:.1f} GB"
    )
    planes = []
    for t in trabajos:
        ip, cn = bool(t.get("ref_image")), bool(t.get("control_image"))
        prec, motivo = base, ""
        if base == "fp32" and se_corto_antes(t, "fp32"):
            prec, motivo = (
                "bf16",
                "la corrida anterior se cortó dibujando este trabajo en fp32 (lo más probable: sin memoria)",
            )
        elif (
            base == "fp32"
            and pico_estimado("fp32", ip, cn, t["width"], t["height"]) + MARGEN_GB > capacidad
        ):
            pico = pico_estimado("fp32", ip, cn, t["width"], t["height"])
            prec, motivo = (
                "bf16",
                f"en fp32 necesitaría ~{pico:.1f} GB y hay ~{capacidad:.1f} GB"
                + (" (IP-Adapter + ControlNet juntos)" if ip and cn else ""),
            )
        a = ajustes(t, prec)
        faltan = [s for s in t["seeds"] if not candidata_hecha(t, s, a)]
        planes.append((t, a, faltan, prec))
        log(f"  {t['id']}: {len(t['seeds'])} semilla(s), faltan {len(faltan)}"
            + (" · IP-Adapter" if ip else "") + (" · ControlNet" if cn else "") + f" · {prec}")  # fmt: skip
        if motivo and faltan:
            log(f"    -> va en bf16, más lento (~117 s por paso): {motivo}")
    planes.sort(
        key=lambda p: p[3] != base
    )  # primero todo lo de la precisión base: el modelo se recarga una sola vez
    pendientes = sum(len(f) for _, _, f, _ in planes)
    minutos = sum(
        len(f)
        * (
            a["pasos"]
            * SEG_PASO[prec]
            * (t["width"] * t["height"])
            / (832 * 1216)
            * (1.15 if a["controlnet"] else 1.0)
            + SEG_VAE
        )
        / 60
        for t, a, f, prec in planes
    )
    log(
        f"{pendientes} candidata(s) por dibujar · estimado ~{minutos:.0f} min ({minutos / 60:.1f} h) con la máquina sola, sin AMX (el doble si hay otro proceso pesado)"
    )
    if args.revisar or not pendientes:
        for t, _, f, _ in planes:
            if not f:
                hoja_contactos(t)
        log("nada pendiente" if not pendientes else "solo revisión: no se dibujó nada")
        return

    ceder_ante_el_oom()
    threading.Thread(target=_vigia, daemon=True).start()
    ruta = ruta_snapshot(MODELO)
    activos = [(t, a) for t, a, f, _ in planes if f]

    # 1) Todos los textos y caras primero; después se sueltan esos codificadores (no conviven con la UNet)
    lpw = cargar_lpw()
    cache_txt = {}
    fase("codificando los prompts (como el Space)")
    t_txt = time.time()
    log(f"cargando los codificadores de texto ({PRECISION['nombre']})…")
    textos_modelo = _Textos(ruta)
    for t, a in activos:
        cache_txt[t["id"]] = codificar(
            lpw, textos_modelo, a["prompt_enviado"], a["negativo_enviado"]
        )
        n_trozos = -(-cache_txt[t["id"]]["prompt_embeds"].shape[1] // 77)
        log(f"[{t['id']}] prompt codificado: {n_trozos} trozo(s) de hasta 77 fichas")
    del textos_modelo
    liberar()
    log(f"textos listos en {time.time() - t_txt:.0f} s; codificadores de texto soltados")
    codificar_referencias(activos)

    # 2) Dibujo
    motor = None
    resumen = []
    for t, a, faltan, prec in planes:
        if not faltan:
            hoja_contactos(t)
            continue
        if motor is not None and motor.prec != prec:
            log(
                f"cambio de precisión {motor.prec} -> {prec}: suelto el modelo y lo vuelvo a cargar"
            )
            motor.soltar()
            motor = None
        if motor is None:
            motor = Motor(ruta, args.espera_memoria, prec)
        try:
            motor.soltar_lo_que_sobra(a)
            ip_embeds = motor.preparar_ip(t, a)
            cn_kwargs = motor.preparar_cn(t, a)
            for n, s in enumerate(t["seeds"], 1):
                if s not in faltan:
                    continue
                t0 = time.time()
                res = motor.dibujar(
                    t, a, cache_txt[t["id"]], ip_embeds, cn_kwargs, s, n, len(t["seeds"])
                )
                total = round(time.time() - t0, 1)
                guardar(
                    t,
                    a,
                    s,
                    res,
                    {
                        "segundos": {
                            "total_candidata": total,
                            "carga_modelo_en_esta_corrida": round(motor.t_carga, 1),
                        }
                    },
                )
                resumen.append((t["id"], s, total, res["tiempos"], res["picos"]))
                log(
                    f"[{t['id']}] semilla {s}: LISTA en {total:.0f} s (difusión {res['tiempos']['difusion']} s, VAE {res['tiempos']['vae']} s) -> {rutas(t, s)['png']}"
                )
            log(f"[{t['id']}] hoja de contactos: {hoja_contactos(t)}")
        except FaltaMemoria as e:
            quitar_marca()
            log(
                f"[{t['id']}] QUEDA PENDIENTE: {e}. Vía: vuelva a correr el mismo comando cuando no haya otro proceso pesado; retoma solo lo que falta."
            )
            resumen.append((t["id"], None, None, None, None))
        except Exception as e:  # noqa: BLE001
            quitar_marca()
            log(f"[{t['id']}] ERROR: {type(e).__name__}: {e} (sigo con el siguiente trabajo)")
            resumen.append((t["id"], None, None, None, None))
    _, _, pico = memoria()
    log("RESUMEN")
    for tid, s, total, tiempos, picos in resumen:
        if s is None:
            log(f"  {tid}: SIN TERMINAR (ver arriba)")
        else:
            log(
                f"  {tid} semilla {s}: {total:.0f} s · difusión {tiempos['difusion']} s · VAE {tiempos['vae']} s · pico RAM difusión {picos.get('difusion')} GB / VAE {picos.get('vae')} GB"
            )
    log(f"pico de RAM de todo el proceso: {pico:.1f} GB")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        quitar_marca()  # lo cortó una persona, no la memoria
        log("interrumpido: lo terminado queda guardado; la próxima corrida retoma")
        sys.exit(130)
