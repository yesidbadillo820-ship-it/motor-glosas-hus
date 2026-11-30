"""Medir cuántos escritos de las dos baterías salen NO LISTO con el código de HOY, SIN IA.

Se armó el 07-10-2026 para el pedido de Yesid «que ya se deje de salir respuestas con
NO LISTO»: con el motor de ese día (40f87cf5) y la IA falsa «contesta», 51 de los 58
casos salían NO LISTO; con el cambio que separa los datos que faltan de los defectos
(`app/services/marcas_de_bloqueo.py`), ninguno por datos.

QUÉ ES
------
Corre los 58 casos inventados de las dos baterías de prueba
(`tools/bateria_ia_casos.json`, 32 casos B01…, y `tools/bateria_ia_casos_2.json`,
26 casos N01…) por el MISMO camino de la pantalla «Analizar glosa» que usa
`tools/probar_ia.py` (el router `_analizar_impl`), pero con la IA reemplazada
por un texto fijo. Cuenta cuántos salen NO LISTO y por qué.

Sirve para medir el «antes y después» de un cambio en el motor sin gastar un
peso: lo que sale NO LISTO con una IA que no dice nada comprometedor es lo que
el MOTOR frena por su cuenta (datos que faltan, cuentas que no se muestran…),
no lo que la IA escribe mal.

LAS TRES IA FALSAS (--texto)
----------------------------
  ensayo    el texto de `probar_ia.py --ensayo` (`_texto_de_ensayo` de tools/probar_ia.py),
            palabra por palabra. Comparable con las corridas --ensayo viejas.
            No nombra lo que objeta la entidad: dispara «Responde a otra cosa».
  minimo    «ESE HUS NO ACEPTA LA GLOSA <código>. … SE SOLICITA EL
            LEVANTAMIENTO…». Sin citas, sin documentos, sin cifras.
  contesta  el mínimo + la objeción de la entidad con sus propias palabras (la
            que el motor le pasa a la IA en el prompt, «LO QUE LA ENTIDAD
            OBJETA…»). Es lo más parecido a «plantilla + datos del caso».
  todos     las tres, cada una en su propio proceso y con su propia base.

QUÉ NO TOCA
-----------
  · No llama a ninguna IA: `_llamar_ia` se reemplaza, los proveedores se
    bloquean (`repeticion_glosas.bloquear_la_ia`) y además se apaga la red del
    proceso (cualquier conexión revienta y queda anotada en el resumen).
  · No toca la base del motor: arma una base NUEVA en la carpeta de salida y la
    siembra con el mismo arranque del motor (`app.main.lifespan`: contratos por
    defecto, plantillas Gold, banco HUS, cláusulas), sin los programadores
    (DISABLE_SCHEDULERS=1).
  · No graba glosas (GLOSA_GRABAR_GLOSAS=0), no guarda resultados en disco
    (RESULTADOS_ANALISIS_EN_DISCO=0) y no escribe .pyc en el repositorio.
  · Al final revisa que no haya quedado ningún archivo nuevo o cambiado en el
    repositorio y lo dice.

LO QUE NO ES IGUAL AL PC DEL MOTOR
----------------------------------
  · En el PC la batería trabaja sobre una COPIA de la base real (contratos,
    tarifas cargadas, historial, plantillas editadas). Aquí la base es nueva:
    solo trae lo que siembra el arranque. Lo que dependa de tarifas cargadas a
    mano en el PC puede salir distinto.
  · Las facturas son inventadas y el expediente se simula vacío, igual que en
    `probar_ia.py` (`_SinSoportes`, `_fechas_del_rips = None`).

USO (desde la raíz del repositorio, con el Python del motor)
------------------------------------------------------------
  python tools/medir_bateria_sin_ia.py                 # las 3 IA falsas, 58 casos, 1 vuelta
  python tools/medir_bateria_sin_ia.py --texto contesta
  python tools/medir_bateria_sin_ia.py --bateria 2 --vueltas 3
  python tools/medir_bateria_sin_ia.py --bateria 3 --texto contesta   # casos súper difíciles
  python tools/medir_bateria_sin_ia.py --salida C:\\temp\\medicion

  En el PC: PowerShell en la carpeta del repositorio, sesión normal (sin
  «Ejecutar como administrador»), con el Python del motor. No toca la base ni
  el .env del motor y no gasta un peso.

  Con la IA falsa cada caso sale igual en todas las vueltas (comprobado con la
  corrida --ensayo del 06-10: ningún caso cambió entre la vuelta 1, 2 y 3), así
  que 1 vuelta basta. Tarda unos segundos por caso.

SALIDA
------
  <salida>/<texto>/resultados.jsonl   un renglón por análisis (con el escrito)
  <salida>/<texto>/dictamenes/        el documento completo de cada análisis (HTML)
  <salida>/<texto>/resumen.json       las cuentas
  <salida>/resumen.txt                las cuentas en español, caso por caso

  La salida por defecto va a la carpeta temporal del sistema
  (medicion_bateria_sin_ia), nunca dentro del repositorio.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # ni un .pyc dentro del repositorio

import argparse  # noqa: E402
import asyncio  # noqa: E402
import collections  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

SALIDA_POR_DEFECTO = Path(tempfile.gettempdir()) / "medicion_bateria_sin_ia"
VARIANTES = ("ensayo", "minimo", "contesta")

# El texto de `probar_ia.py --ensayo`, tal cual (`_texto_de_ensayo` de tools/probar_ia.py;
# una prueba comprueba que sigan iguales).
TEXTO_ENSAYO = (
    "ESE HUS NO ACEPTA LA GLOSA POR CUANTO LA OBJECIÓN NO PRECISA EL HECHO CONCRETO QUE "
    "LA SUSTENTA NI EL SOPORTE QUE ECHA DE MENOS, COMO LO EXIGE EL MANUAL ÚNICO DE "
    "GLOSAS, DEVOLUCIONES Y RESPUESTAS. ESTE ES UN TEXTO DE ENSAYO DE LA BATERÍA DE "
    "PRUEBA: NO LO ESCRIBIÓ NINGUNA IA Y SOLO SIRVE PARA COMPROBAR QUE EL MOTOR, LA "
    "COPIA DE LA BASE, LOS CHEQUEOS Y EL EXCEL FUNCIONAN DE PUNTA A PUNTA ANTES DE LA "
    "CORRIDA DE VERDAD. LA ENTIDAD PUEDE SOLICITAR LOS DOCUMENTOS QUE ESTIME "
    "NECESARIOS Y EL HOSPITAL LOS PONDRÁ A SU DISPOSICIÓN. EN CONSECUENCIA, SE SOLICITA "
    "EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)

# Lo que la entidad objeta, tal como el motor se lo pasa a la IA
# (app/services/lo_que_pide_la_entidad.py, instruccion_para_la_ia).
_OBJECION_EN_EL_PROMPT = re.compile(
    r"(?:escribió esta observación[^«]{0,80}|Con sus palabras:\s*)«([^»]{3,600})»"
)
_CODIGO = re.compile(r"\b[A-Z]{2}\d{4}\b")


# ─────────────────────────────────────────────────────────────────────────
# Modo «todos»: una variante por proceso (cada una con su base nueva)
# ─────────────────────────────────────────────────────────────────────────
def _dentro_de(ruta: Path, carpeta: Path) -> bool:
    ruta, carpeta = ruta.resolve(), carpeta.resolve()
    return ruta == carpeta or carpeta in ruta.parents


def correr_todas(args: argparse.Namespace) -> int:
    resumenes = {}
    for v in VARIANTES:
        print(f"\n════ IA falsa «{v}» ════", flush=True)
        cmd = [
            sys.executable,
            "-B",
            str(Path(__file__).resolve()),
            "--texto",
            v,
            "--bateria",
            args.bateria,
            "--vueltas",
            str(args.vueltas),
            "--repo",
            str(args.repo),
            "--salida",
            str(args.salida),
        ]
        if args.casos:
            cmd += ["--casos", args.casos]
        # En UTF-8 aunque la salida vaya a un archivo o a Tee-Object: en
        # Windows, desviada, Python escribe en cp1252 y «═» lo revienta.
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        r = subprocess.run(cmd, cwd=str(args.repo), env=env)
        archivo = Path(args.salida) / v / "resumen.json"
        if r.returncode != 0 or not archivo.is_file():
            print(f"[ERROR] la variante «{v}» no terminó (código {r.returncode}).")
            continue
        resumenes[v] = json.loads(archivo.read_text(encoding="utf-8"))
    texto = informe(resumenes, args)
    Path(args.salida).mkdir(parents=True, exist_ok=True)
    (Path(args.salida) / "resumen.txt").write_text(texto, encoding="utf-8")
    print("\n" + texto)
    print(f"\nResumen: {Path(args.salida) / 'resumen.txt'}")
    return 0 if len(resumenes) == len(VARIANTES) else 1


# ─────────────────────────────────────────────────────────────────────────
# Una variante
# ─────────────────────────────────────────────────────────────────────────
_LOCALES = {"127.0.0.1", "::1", "localhost"}


def _es_local(direccion) -> bool:  # noqa: ANN001
    return isinstance(direccion, tuple) and bool(direccion) and str(direccion[0]) in _LOCALES


def apagar_la_red(intentos: list[str]) -> None:
    """Toda conexión de red revienta y queda anotada: así es imposible llegar a una IA.

    24-11-2026, en el PC de cartera: la medición del libro no arrancó («la red está
    apagada a propósito» al crear el bucle de asyncio). En Windows,
    `socket.socketpair()` une dos sockets del MISMO proceso por 127.0.0.1: es como
    el bucle de asyncio se despierta a sí mismo, y no sale a ninguna red. Esa
    conexión, y solo esa, pasa mientras se arma el par. Cualquier otra, también a
    127.0.0.1, revienta y queda anotada como siempre.
    """
    connect_de_verdad = socket.socket.connect
    par_de_verdad = socket.socketpair
    armando_el_par = threading.local()

    def _par(*a, **k):  # noqa: ANN002, ANN003
        armando_el_par.si = True
        try:
            return par_de_verdad(*a, **k)
        finally:
            armando_el_par.si = False

    def _no(self, direccion, *a, **k):  # noqa: ANN001
        if getattr(armando_el_par, "si", False) and _es_local(direccion):
            return connect_de_verdad(self, direccion, *a, **k)
        intentos.append(str(direccion)[:120])
        raise ConnectionRefusedError("medir_bateria: la red está apagada a propósito")

    socket.socketpair = _par  # type: ignore[assignment]
    socket.socket.connect = _no  # type: ignore[assignment]
    socket.socket.connect_ex = _no  # type: ignore[assignment]

    def _no_create(direccion, *a, **k):  # noqa: ANN001
        intentos.append(str(direccion)[:120])
        raise ConnectionRefusedError("medir_bateria: la red está apagada a propósito")

    socket.create_connection = _no_create  # type: ignore[assignment]

    # 08-10-2026: en Windows el bucle de asyncio por defecto (Proactor) conecta
    # con ConnectEx y no pasa por socket.connect: una conexión asíncrona que se
    # escapara llegaría a la red sin quedar anotada. Con el bucle de selector,
    # conecta con sock.connect, que ya está cortado.
    if sys.platform == "win32":
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def preparar_entorno(base: Path) -> None:
    for k in (
        "GROQ_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GEMINI_API_KEY_DICTAMEN",
        "OPENAI_API_KEY",
        "POSTHOG_API_KEY",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "AGENTE_LOTES_TOKEN",
    ):
        os.environ.pop(k, None)
    os.environ["DATABASE_URL"] = f"sqlite:///{base.as_posix()}"
    os.environ["DISABLE_SCHEDULERS"] = "1"
    os.environ["GLOSA_GRABAR_GLOSAS"] = "0"
    os.environ["RESULTADOS_ANALISIS_EN_DISCO"] = "0"
    os.environ["MULTI_AGENT_HABILITADO"] = "0"  # el auditor pre-IA llama a Anthropic por fuera


def texto_falso(variante: str, codigo: str, system: str, user: str, caso: dict) -> str:
    if variante == "ensayo":
        return TEXTO_ENSAYO
    codigo = (codigo or caso.get("codigo_principal") or "").strip().upper()
    if not codigo:
        m = _CODIGO.search(caso.get("glosa") or "")
        codigo = m.group(0) if m else ""
    glosa = f"LA GLOSA {codigo}" if codigo else "LA GLOSA"
    minimo = (
        f"ESE HUS NO ACEPTA {glosa}. EL HOSPITAL NO COMPARTE LA OBJECIÓN FORMULADA POR LA "
        "ENTIDAD. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO DEL VALOR "
        "OBJETADO."
    )
    if variante == "minimo":
        return minimo
    # «contesta»: la objeción con las palabras de la entidad, como la ve la IA.
    m = _OBJECION_EN_EL_PROMPT.search(system or "") or _OBJECION_EN_EL_PROMPT.search(user or "")
    objecion = m.group(1).strip() if m else ""
    if not objecion:
        try:
            from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

            objecion = (lo_que_echa_de_menos(caso.get("glosa") or "") or {}).get("objeto", "")
        except Exception:  # noqa: BLE001
            objecion = ""
    objecion = re.sub(r"\s+", " ", objecion).strip(" .").upper()
    if not objecion:
        return minimo
    return (
        f"ESE HUS NO ACEPTA {glosa}. LA ENTIDAD OBJETA: {objecion}. EL HOSPITAL NO COMPARTE "
        "ESA OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO DEL "
        "VALOR OBJETADO."
    )


def archivos_del_repo(repo: Path) -> dict[str, float]:
    """Fotografía (ruta → fecha de cambio) de lo que versiona git, más lo nuevo.

    08-10-2026: solo los archivos que git ve (los versionados y los nuevos que
    no ignora). En el PC el motor publicado corre desde la misma carpeta y
    escribe sin parar en data/motorglosas.db y data/servidor.log, que git
    ignora: contarlos daba una alarma falsa de «la medición tocó el
    repositorio». Tampoco se recorre el venv.
    """
    try:
        salida = subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
            ],
            capture_output=True,
            timeout=60,
        ).stdout.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 — sin git no hay con qué comparar
        return {}
    foto: dict[str, float] = {}
    for rel in filter(None, salida.split("\0")):
        p = str(repo / rel)
        try:
            foto[p] = os.stat(p).st_mtime
        except OSError:
            pass  # adorno: un archivo que se borró mientras se miraba no entra a la foto
    return foto


def correr_una(args: argparse.Namespace) -> int:
    variante = args.texto
    repo = Path(args.repo).resolve()
    salida = Path(args.salida).resolve() / variante
    if _dentro_de(salida, repo):
        raise SystemExit("La salida no puede quedar dentro del repositorio.")
    salida.mkdir(parents=True, exist_ok=True)
    base = salida / "base_de_prueba.db"
    for sufijo in ("", "-wal", "-shm", "-journal"):
        Path(str(base) + sufijo).unlink(missing_ok=True)
    jsonl = salida / "resultados.jsonl"
    jsonl.unlink(missing_ok=True)
    for viejo in (salida / "dictamenes").glob("*.html"):
        viejo.unlink()

    foto_antes = archivos_del_repo(repo)
    intentos_de_red: list[str] = []
    preparar_entorno(base)
    apagar_la_red(intentos_de_red)
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    sys.path.insert(0, str(repo / "tools"))

    from app.core import config as _config

    _config.Settings.model_config["env_file"] = None  # ni el .env del motor
    _config.get_settings.cache_clear()
    if "app.database" in sys.modules:
        raise SystemExit("La base del motor ya estaba abierta: no se corre nada.")
    import app.database as database

    usada = Path(str(database.engine.url).replace("sqlite:///", "", 1)).resolve()
    if usada != base.resolve():
        raise SystemExit(f"El motor no quedó apuntando a la base de prueba ({usada}).")

    # El mismo arranque del motor: tablas + contratos + plantillas + banco HUS.
    import app.main as app_main

    async def _arrancar() -> None:
        async with app_main.lifespan(app_main.app):
            pass

    asyncio.run(_arrancar())

    import probar_ia as pia  # tools/probar_ia.py: casos, facturas y chequeos

    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.api.routers.analizar import _analizar_impl, get_glosa_service
    from app.models.db import PlantillaGoldRecord, UsuarioRecord
    from app.services.repeticion_glosas import bloquear_la_ia
    from fastapi import HTTPException

    class _SinSoportes:  # igual que probar_ia.py: facturas inventadas, expediente vacío
        def lookup(self, factura, auto_rebuild=True):  # noqa: ANN001
            return []

        def stats(self):
            return {}

    sas.get_indexer = lambda: _SinSoportes()
    gs._fechas_del_rips = lambda data: None  # noqa: ARG005

    caso_actual: dict = {}
    llamadas: list[dict] = []

    async def _ia_falsa(self, system, user, eps="", codigo="", **k):  # noqa: ANN001, ARG001
        llamadas.append(
            {
                "caso": caso_actual.get("id"),
                "codigo": codigo,
                "system": len(system or ""),
                "user": len(user or ""),
            }
        )
        texto = texto_falso(variante, codigo, system, user, caso_actual)
        return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", f"falsa/{variante}"

    gs.GlosaService._llamar_ia = _ia_falsa

    llamadas_bloqueadas: list[str] = []
    servicio = get_glosa_service()
    bloquear_la_ia(servicio, llamadas_bloqueadas)

    db = database.SessionLocal()
    try:
        plantillas_en_base = db.query(PlantillaGoldRecord).count()
        usuario = (
            db.query(UsuarioRecord)
            .filter(UsuarioRecord.activo == 1)
            .order_by(UsuarioRecord.id)
            .first()
        )
        if usuario is None:
            usuario = UsuarioRecord(
                email="medicion@prueba.local", nombre="Medición", rol="AUDITOR", activo=1
            )
            db.add(usuario)
            db.commit()
        usuario_id = usuario.id
    finally:
        db.close()

    baterias = ["1", "2"] if args.bateria == "ambas" else [args.bateria]
    solo = args.casos.split(",") if args.casos else None
    casos = [(b, c) for b in baterias for c in pia.cargar_casos(bateria=b, solo=solo)]
    total = len(casos) * args.vueltas
    print(
        f"IA falsa «{variante}» · {len(casos)} casos × {args.vueltas} vuelta(s) = {total} "
        f"análisis · base de prueba con {plantillas_en_base} plantillas",
        flush=True,
    )

    async def _analizar(caso: dict, factura: str) -> dict:
        db = database.SessionLocal()
        try:
            yo = db.get(UsuarioRecord, usuario_id)
            r = await _analizar_impl(
                eps=caso["eps"],
                etapa=caso.get("etapa", "INICIAL"),
                fecha_radicacion=caso.get("fecha_radicacion"),
                fecha_recepcion=caso.get("fecha_recepcion"),
                valor_aceptado="0",
                tabla_excel=caso["glosa"],
                numero_factura=factura,
                numero_radicado=None,
                tono="conciliador",
                modo_respuesta="defender",
                valor_aceptado_parcial=0.0,
                usar_pdf_nativo_soportes=False,
                trace_id=None,
                archivos=None,
                db=db,
                service=servicio,
                current_user=yo,
            )
            datos = r.model_dump(mode="json") if hasattr(r, "model_dump") else dict(r)
            return {"ok": True, "resultado": datos}
        except HTTPException as e:
            return {"ok": False, "error": f"{e.status_code}: {e.detail}"}
        except Exception as e:  # noqa: BLE001 — cada caso se informa
            return {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
        finally:
            db.close()

    async def _todas() -> list[dict]:
        filas = []
        n = 0
        for bateria, caso in casos:
            for vuelta in range(1, args.vueltas + 1):
                n += 1
                caso_actual.clear()
                caso_actual.update(caso)
                antes = len(llamadas)
                factura = pia.factura_de_prueba(caso["id"], vuelta)
                inicio = time.monotonic()
                corrida = await _analizar(caso, factura)
                seg = round(time.monotonic() - inicio, 1)
                r = corrida.get("resultado") or {}
                if corrida.get("ok"):
                    corrida["argumento"], corrida["bloques"] = pia.argumento_de(
                        r.get("dictamen") or ""
                    )
                chequeos = pia.revisar(caso, corrida)
                fila = {
                    "bateria": bateria,
                    "caso": caso["id"],
                    "vuelta": vuelta,
                    "eps": caso["eps"],
                    "etapa": caso.get("etapa", "INICIAL"),
                    "codigos": caso.get("codigos") or [],
                    "con_fechas": bool(caso.get("fecha_radicacion") or caso.get("fecha_recepcion")),
                    "ok": bool(corrida.get("ok")),
                    "error": corrida.get("error") or "",
                    "error_esperado": caso.get("error_esperado") or "",
                    "modelo": r.get("modelo_ia") or "",
                    "llamadas_ia": len(llamadas) - antes,
                    "bloqueado": bool(r.get("bloqueado_para_radicar")),
                    "motivos": list(r.get("motivos_bloqueo") or []),
                    "faltan_datos": list(r.get("faltan_datos") or []),
                    "accion_ia": r.get("accion_ia") or "",
                    "chequeos_que_fallan": {k: v for k, v in chequeos.items() if v},
                    "segundos": seg,
                    "argumento": corrida.get("argumento") or "",
                }
                with jsonl.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(fila, ensure_ascii=False) + "\n")
                # El documento completo (con la ficha y los recuadros del motor),
                # para ver de dónde sale cada freno.
                if r.get("dictamen"):
                    carpeta_d = salida / "dictamenes"
                    carpeta_d.mkdir(exist_ok=True)
                    (carpeta_d / f"{caso['id']}_v{vuelta}.html").write_text(
                        r["dictamen"], encoding="utf-8"
                    )
                filas.append(fila)
                marca = (
                    "NO LISTO"
                    if fila["bloqueado"]
                    else (
                        "error"
                        if not fila["ok"]
                        else ("listo con un dato" if fila["faltan_datos"] else "listo")
                    )
                )
                print(
                    f"[{n}/{total}] {caso['id']} v{vuelta} · {seg:.1f} s · {marca}"
                    + (f" · {'; '.join(fila['motivos'])}" if fila["motivos"] else "")
                    + (f" · {fila['error'][:120]}" if fila["error"] else ""),
                    flush=True,
                )
        return filas

    inicio_total = time.monotonic()
    filas = asyncio.run(_todas())
    minutos = round((time.monotonic() - inicio_total) / 60, 2)

    database.engine.dispose()
    cambiados = sorted(p for p, t in archivos_del_repo(repo).items() if foto_antes.get(p) != t)

    resumen = cuentas(filas)
    resumen.update(
        {
            "variante": variante,
            "vueltas": args.vueltas,
            "minutos": minutos,
            "plantillas_en_base": plantillas_en_base,
            "llamadas_a_la_ia_falsa": len(llamadas),
            "llamadas_a_proveedores_bloqueadas": llamadas_bloqueadas,
            "intentos_de_red": intentos_de_red,
            "archivos_del_repo_cambiados": cambiados,
            "commit": _commit(repo),
        }
    )
    (salida / "resumen.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        json.dumps({k: resumen[k] for k in ("analisis", "no_listo", "errores")}, ensure_ascii=False)
    )
    if cambiados:
        print(f"[OJO] cambiaron {len(cambiados)} archivo(s) del repositorio: {cambiados[:5]}")
    return 0


def _commit(repo: Path) -> str:
    """El commit medido, y si había cambios sin commitear, con su huella.

    08-10-2026: con solo el commit, la medición de un cambio sin commitear
    llevaba el mismo sello que la del código de antes (mandamiento 10).
    """

    errores: list[str] = []

    def _git(*a: str) -> str:
        r = subprocess.run(
            ["git", "-C", str(repo), *a],
            capture_output=True,
            # Git entrega UTF-8; en Windows, sin esto, una «Í» en los cambios sin
            # commitear rompía la lectura y el sello salía vacío sin avisar.
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if r.stderr and r.stderr.strip():
            errores.append(r.stderr.strip())
        return r.stdout

    try:
        sello = _git("log", "-1", "--format=%h %ci").strip()
    except Exception as e:  # noqa: BLE001 — sin git: se lee la carpeta .git
        sello = ""
        errores.append(str(e))
    if not sello:
        # 09-10-2026 (batería 20261009_b2): en el PC el Excel salió con «Código
        # del motor: no se pudo saber» y sin decir por qué. Si git no responde
        # (por ejemplo, «dubious ownership» con el repositorio a nombre de otra
        # cuenta), el commit se lee de la carpeta .git y se dice qué contestó git.
        commit = _commit_de_la_carpeta_git(repo)
        if not commit:
            return ""
        motivo = errores[0].splitlines()[0][:150] if errores else "sin respuesta"
        return f"{commit[:8]} (leído de .git; git no respondió: {motivo})"
    try:
        if _git("status", "--porcelain", "--untracked-files=no").strip():
            import hashlib

            huella = hashlib.sha256(_git("diff", "HEAD").encode("utf-8", "replace")).hexdigest()
            sello += f" + cambios sin commitear (huella {huella[:10]})"
    except Exception:  # noqa: BLE001
        pass  # adorno: sin git a la vista, el sello sale sin la huella de los cambios; la medición no cambia
    return sello


def _commit_de_la_carpeta_git(repo: Path) -> str:
    """El commit de HEAD leído de los archivos de .git, sin llamar a git."""
    try:
        git = repo / ".git"
        if git.is_file():  # una copia de trabajo extra: «gitdir: …»
            git = Path(git.read_text(encoding="utf-8").split(":", 1)[1].strip())
        comun = git
        if (git / "commondir").exists():
            comun = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
        cabeza = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not cabeza.startswith("ref:"):
            return cabeza
        ref = cabeza.split(":", 1)[1].strip()
        for base in (git, comun):
            if (base / ref).is_file():
                return (base / ref).read_text(encoding="utf-8").strip()
        empacadas = comun / "packed-refs"
        if empacadas.is_file():
            for linea in empacadas.read_text(encoding="utf-8").splitlines():
                if linea.endswith(" " + ref):
                    return linea.split()[0]
    except (OSError, IndexError):
        pass  # adorno: sin git a la vista, el sello sale sin el commit; la medición no cambia
    return ""


# ─────────────────────────────────────────────────────────────────────────
# Las cuentas
# ─────────────────────────────────────────────────────────────────────────
def _motivo_corto(m: str) -> str:
    # «2 hallazgo(s) GRAVE(S)…» y «Un hallazgo GRAVE…» son el mismo motivo.
    return "Hallazgo GRAVE en la revisión de citas" if re.search(r"GRAVE", m) else m


def cuentas(filas: list[dict]) -> dict:
    """NO LISTO (defecto del escrito) aparte de LISTO con un dato por completar.

    La clase la decide el motor (`marcas_de_bloqueo.MOTIVOS_QUE_SON_DATOS`) y
    llega en el resultado: `motivos_bloqueo` y `faltan_datos`.
    """
    por_bateria: dict[str, dict] = {}
    for b in sorted({f["bateria"] for f in filas}) + ["todas"]:
        grupo = [f for f in filas if b == "todas" or f["bateria"] == b]
        nl = [f for f in grupo if f["bloqueado"]]
        con_dato = [f for f in grupo if f["ok"] and not f["bloqueado"] and f["faltan_datos"]]
        limpios = [f for f in grupo if f["ok"] and not f["bloqueado"] and not f["faltan_datos"]]
        motivos = collections.Counter(_motivo_corto(m) for f in nl for m in set(f["motivos"]))
        solo = collections.Counter(
            _motivo_corto(f["motivos"][0]) for f in nl if len(set(f["motivos"])) == 1
        )
        datos = collections.Counter(m for f in grupo for m in set(f["faltan_datos"]))
        por_bateria[b] = {
            "analisis": len(grupo),
            "no_listo": len(nl),
            "listo_con_un_dato_por_completar": len(con_dato),
            "listo_sin_pendientes": len(limpios),
            "errores": sum(1 for f in grupo if not f["ok"]),
            "errores_esperados": sum(
                1
                for f in grupo
                if not f["ok"]
                and f["error_esperado"]
                and f["error_esperado"].lower() in f["error"].lower()
            ),
            "texto_fijo_del_motor": sum(1 for f in grupo if f["llamadas_ia"] == 0 and f["ok"]),
            "motivos": dict(motivos.most_common()),
            "solo_por_ese_motivo": dict(solo.most_common()),
            "datos_que_faltan": dict(datos.most_common()),
        }
    total = por_bateria["todas"]
    return {
        "analisis": total["analisis"],
        "no_listo": total["no_listo"],
        "listo_con_un_dato_por_completar": total["listo_con_un_dato_por_completar"],
        "errores": total["errores"],
        "por_bateria": por_bateria,
        "por_caso": {
            f["caso"]: {
                "no_listo": f["bloqueado"],
                "motivos": f["motivos"],
                "faltan_datos": f["faltan_datos"],
                "modelo": f["modelo"],
                "llamadas_ia": f["llamadas_ia"],
                "error": f["error"][:200],
            }
            for f in filas
            if f["vuelta"] == 1
        },
    }


def informe(resumenes: dict[str, dict], args: argparse.Namespace) -> str:
    r = [
        "MEDICIÓN SIN IA — escritos NO LISTO con el código de hoy",
        f"Código: {next(iter(resumenes.values()), {}).get('commit', '?')} · "
        f"baterías: {args.bateria} · {args.vueltas} vuelta(s) por caso",
        "Cada IA falsa corre por el mismo camino de «Analizar glosa» (router _analizar_impl), "
        "con base nueva sembrada por el arranque del motor y el expediente vacío.",
        "NO LISTO = defecto del escrito. LISTO CON UN DATO = el escrito está bien y el "
        "auditor completa algo antes de radicar (el soporte, la fecha, la cifra de la tarifa).",
        "",
    ]
    for v, s in resumenes.items():
        r.append(f"── IA falsa «{v}» ──")
        for b, d in s["por_bateria"].items():
            nombre = {"1": "batería 1 (B01…)", "2": "batería 2 (N01…)", "todas": "las dos"}[b]
            r.append(
                f"  {nombre}: {d['no_listo']} de {d['analisis']} NO LISTO · "
                f"{d['listo_con_un_dato_por_completar']} listos con un dato por completar · "
                f"{d['listo_sin_pendientes']} listos sin pendientes · "
                f"errores {d['errores']} (esperados {d['errores_esperados']}) · "
                f"texto fijo del motor {d['texto_fijo_del_motor']}"
            )
        d = s["por_bateria"]["todas"]
        if d["motivos"]:
            r.append("  Por qué quedaron NO LISTO:")
        for m, n in d["motivos"].items():
            r.append(f"     {n:>3} (solo eso: {d['solo_por_ese_motivo'].get(m, 0):>2}) {m}")
        if d["datos_que_faltan"]:
            r.append("  Los datos que faltan (no son NO LISTO):")
        for m, n in d["datos_que_faltan"].items():
            r.append(f"     {n:>3} {m}")
        r.append(
            f"  llamadas a la IA falsa: {s['llamadas_a_la_ia_falsa']} · a proveedores "
            f"bloqueadas: {len(s['llamadas_a_proveedores_bloqueadas'])} · intentos de red: "
            f"{len(s['intentos_de_red'])} · archivos del repo cambiados: "
            f"{len(s['archivos_del_repo_cambiados'])} · {s['minutos']} min"
        )
        r.append("")
    if resumenes:
        variantes = list(resumenes)
        r.append("── Caso por caso ──")
        r.append(
            "  caso  "
            + "  ".join(f"{v[:8]:>8}" for v in variantes)
            + "  motivos (IA falsa «contesta» o la última)"
        )
        casos = sorted(
            {c for s in resumenes.values() for c in s["por_caso"]},
            key=lambda c: (c[0], int(re.sub(r"\D", "", c) or 0)),
        )
        ref = resumenes.get("contesta") or resumenes[variantes[-1]]
        for c in casos:
            cols = []
            for v in variantes:
                pc = resumenes[v]["por_caso"].get(c)
                if not pc:
                    cols.append("—")
                elif pc["error"]:
                    cols.append("error")
                elif pc["no_listo"]:
                    cols.append("NO LISTO")
                else:
                    cols.append("dato" if pc["faltan_datos"] else "listo")
            pc = ref["por_caso"].get(c) or {}
            mot = "; ".join(_motivo_corto(m) for m in pc.get("motivos", []))
            r.append(f"  {c:<5} " + "  ".join(f"{x:>8}" for x in cols) + f"  {mot[:150]}")
    return "\n".join(r)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--texto", choices=(*VARIANTES, "todos"), default="todos")
    # 28-10-2026: «3» es la de casos súper difíciles (D01…); «ambas» sigue siendo la 1 y la 2.
    p.add_argument("--bateria", choices=("1", "2", "3", "ambas"), default="ambas")
    p.add_argument("--vueltas", type=int, default=1)
    p.add_argument("--casos", default="", help="solo estos casos (B05,N17)")
    p.add_argument("--repo", default=os.getcwd(), help="raíz del repositorio del motor")
    p.add_argument("--salida", default=str(SALIDA_POR_DEFECTO))
    args = p.parse_args(argv)
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 — si no se puede, sigue como venía
            pass  # adorno: si la salida no se deja ajustar, sigue como venía
    args.repo = str(Path(args.repo).resolve())
    if not (Path(args.repo) / "app" / "services" / "glosa_service.py").is_file():
        raise SystemExit(f"{args.repo} no parece el repositorio del motor (falta app/).")
    # Absoluta desde donde se escribió el comando: los hijos corren con la
    # carpeta del repositorio como carpeta de trabajo.
    args.salida = str(Path(args.salida).resolve())
    if _dentro_de(Path(args.salida), Path(args.repo)):
        raise SystemExit(
            "La salida no puede quedar dentro del repositorio (use --salida en otra carpeta)."
        )
    if args.texto == "todos":
        return correr_todas(args)
    return correr_una(args)


if __name__ == "__main__":
    sys.exit(main())
