"""reanalizar_aseguradoras_extemporaneas.py — Las glosas de aseguradora que quedaron
como extemporáneas, otra vez como texto normal.

30-11-2026 (MG-30). Yesid: «RECORDAR LA REGLA QUE TENIAMOS QUE PARA ASEGURADORAS NO
APLICABA EXTEMPORANEADAD DEBEN SALIR COMO TEXTO NORMAL». Desde ese día el motor no le
alega la extemporaneidad a una aseguradora o una ARL (`glosa_service.es_aseguradora_o_arl`).
Pero las glosas que la importación marcó EXTEMPORANEA antes del arreglo siguen con el
texto fijo de extemporánea y RE9502. En la base del PC eran 39 (lista del 30-11: AXA
Colpatria 20, Mundial 10, Bolívar 3, La Previsora 2, Sura SOAT 2, Positiva 1, Sura ARL
1). Yesid: «ARMA EL ROBOT DE LOTE PARA REANALIZAR LAS 39».

Con cada una, el robot hace lo mismo que el botón «🧠 Re-analizar con IA»
(`glosas._reanalizar_impl`), sin cambiar nada de lo que hace el botón:

- rehace el escrito con las fechas guardadas y lee los soportes del servidor;
- defiende el 100 % (MG-25);
- guarda la versión y el registro de actividad (REANALIZAR_GLOSA);
- deja el LISTO o NO LISTO del motor.

Cada glosa es una llamada a la IA, con la misma IA que usa el botón, y tarda de 20
segundos a 2 minutos. La primera puede tardar más, mientras el servidor de soportes arma
su índice.

No toca:

- las que ya se radicaron (tienen fecha de «Marcar radicada»): queda el escrito que se
  mandó; salen en la lista para que el auditor decida;
- las que tienen la decisión de la entidad (levantada, ratificada o conciliada) o nota
  crédito;
- las que no son de aseguradora: las EPS, y Mutual Ser y las demás Empresas Solidarias
  de Salud.

Corre en el PC del motor. Sin opciones SOLO LEE y no llama a la IA. Siempre deja la lista
en Excel en Documentos (fuera del repositorio, que el autodespliegue limpia), con la hora
en el nombre. La guarda después de cada glosa: si se corta, lo hecho queda en el Excel y
en el motor.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuáles son (sin IA, no cambia nada)
    venv\\Scripts\\python.exe tools\\reanalizar_aseguradoras_extemporaneas.py

    :: 2) Piloto: UNA sola (la #9445 si está pendiente) y mirarla en el motor
    venv\\Scripts\\python.exe tools\\reanalizar_aseguradoras_extemporaneas.py --piloto

    ::    o una en particular:   --piloto --glosa 8042

    :: 3) Todas las pendientes
    venv\\Scripts\\python.exe tools\\reanalizar_aseguradoras_extemporaneas.py --aplicar

    :: Solo una aseguradora:  --entidad AXA
    :: A nombre de quién queda en «Auditoría»:  --usuario correo@del.motor
    ::    (sin --usuario, el primer administrador activo del motor)
    :: La lista, en otra carpeta:  --lista "D:\\...\\lista.xlsx"
    :: Ver también el registro técnico del motor:  --detalle

Si se corta (o se cierra la ventana), se vuelve a correr igual: las que ya se
re-analizaron quedan RESPONDIDA y no vuelven a salir. Si la IA falla 3 veces seguidas, el
robot para solo, para no gastar el tiempo; se vuelve a correr cuando la IA responda.

01-12-2026 (la corrida del PC del 30-11, 17:01; Yesid: «ARREGLA … LA COLUMNA DEL
EXCEL»). Dos columnas del Excel no decían lo que decían ser:

- «POR QUÉ NO ESTÁ LISTO» juntaba los defectos del escrito con lo que falta completar
  antes de radicar. Tres glosas LISTO salieron ahí con «Falta el soporte de la causal».
  Ahora van aparte, como en la ficha del motor («LISTO — antes de radicar, complete…»):
  «POR QUÉ NO ESTÁ LISTO» y «ANTES DE RADICAR, COMPLETE».
- «CÓDIGO DE GLOSA» salió vacía en las 38: las glosas que entran por la recepción de
  Cartera no guardan el código en la glosa, sino en cada concepto. Ahora, si la glosa no
  lo trae, salen los códigos de sus conceptos.

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _dinero import a_texto  # noqa: E402  (los pesos se muestran con la regla única)

ANCHO = 74
#: La glosa de Bolívar que destapó el caso (30-11-2026): es el piloto si sigue pendiente.
PILOTO_POR_DEFECTO = 9445
#: Fallas seguidas de la IA (503 o 502) con las que el robot para solo.
FALLAS_SEGUIDAS_PARA_PARAR = 3

PENDIENTE = "PENDIENTE"
YA_RADICADA = "YA RADICADA"
CON_DECISION = "CON DECISIÓN DE LA ENTIDAD"
CON_NOTA = "CON NOTA CRÉDITO"


# ── Cuáles son ───────────────────────────────────────────────────────────


def las_de_aseguradora(db, entidad: str = "") -> list:
    """Las glosas EXTEMPORANEA de una aseguradora o una ARL, en orden de número.

    La regla es la del motor (`es_aseguradora_o_arl`), con la entidad guardada y el
    tercero de la factura, la misma lista que le dio a Yesid las 39 del 30-11."""
    from app.models.db import GlosaRecord
    from app.services.glosa_service import es_aseguradora_o_arl

    filtro = (entidad or "").strip().upper()
    salida = []
    consulta = (
        db.query(GlosaRecord).filter(GlosaRecord.estado == "EXTEMPORANEA").order_by(GlosaRecord.id)
    )
    for g in consulta:
        if not es_aseguradora_o_arl(g.eps or "", g.tercero_nombre or ""):
            continue
        if filtro and filtro not in (g.eps or "").upper():
            continue
        salida.append(g)
    return salida


def clasificar(glosa) -> str:
    """PENDIENTE, o por qué el robot no la toca."""
    if getattr(glosa, "radicado_en", None):
        return YA_RADICADA
    from app.api.routers.glosas import _nota_credito_de, _veredicto_de_la_eps

    if _veredicto_de_la_eps(glosa):
        return CON_DECISION
    if _nota_credito_de(glosa):
        return CON_NOTA
    return PENDIENTE


def escoger_piloto(pendientes: list, glosa_id: Optional[int] = None):
    """La del piloto: la que se pidió, o la #9445, o la primera pendiente."""
    if glosa_id:
        return next((g for g in pendientes if g.id == glosa_id), None)
    return next(
        (g for g in pendientes if g.id == PILOTO_POR_DEFECTO), pendientes[0] if pendientes else None
    )


def usuario_del_robot(db, correo: str = ""):
    """A nombre de quién queda el re-análisis en «Auditoría» y en las versiones.

    El que se pase con --usuario (activo), o el primer administrador activo."""
    from sqlalchemy import func

    from app.models.db import UsuarioRecord

    consulta = db.query(UsuarioRecord).filter(UsuarioRecord.activo == 1)
    if correo:
        return consulta.filter(func.lower(UsuarioRecord.email) == correo.strip().lower()).first()
    return consulta.filter(UsuarioRecord.rol == "SUPER_ADMIN").order_by(UsuarioRecord.id).first()


# ── Una glosa ─────────────────────────────────────────────────────────────


def codigos_de_la_glosa(glosa) -> str:
    """El código de la glosa o, si la glosa no lo guarda, los de sus conceptos.

    La recepción de Cartera guarda el código en cada concepto (`ConceptoGlosaRecord`) y
    deja vacío el de la glosa: en la corrida del 30-11 la columna salió vacía en las 38.
    Van sin repetir y en el orden de los conceptos («TA0201, SO0201»)."""
    propio = (glosa.codigo_glosa or "").strip()
    if propio:
        return propio
    from sqlalchemy.orm import object_session

    from app.models.db import ConceptoGlosaRecord

    db = object_session(glosa)
    if db is None or glosa.id is None:
        return ""
    filas = (
        db.query(ConceptoGlosaRecord.codigo_glosa)
        .filter(ConceptoGlosaRecord.glosa_id == glosa.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    codigos = [(c or "").strip() for (c,) in filas]
    return ", ".join(dict.fromkeys(c for c in codigos if c))


def _base(glosa) -> dict:
    return {
        "glosa_id": glosa.id,
        "factura": glosa.factura or "",
        "eps": glosa.eps or "",
        "codigo_glosa": codigos_de_la_glosa(glosa),
        "valor_objetado": float(glosa.valor_objetado or 0),
        "codigo_antes": glosa.codigo_respuesta or "",
        "estado_antes": glosa.estado or "",
    }


async def reanalizar_una(db, glosa, usuario, avisar: Callable[[str], None] = print) -> dict:
    """Lo mismo que el botón «🧠 Re-analizar con IA», con una glosa.

    Devuelve la fila de la lista. Si el motor no puede, no se cambia nada de esa glosa
    y la fila dice por qué; el lote sigue con la siguiente."""
    from fastapi import HTTPException

    from app.api.routers.glosas import ReanalizarRequest, _reanalizar_impl
    from app.services.glosa_service import (
        DictamenSinArgumentoError,
        GlosaSinDatosError,
        IANoDisponibleError,
    )
    from app.services.veredicto_guardado import leer

    fila = _base(glosa)
    t0 = time.monotonic()
    try:
        await _reanalizar_impl(
            glosa.id,
            ReanalizarRequest(modo_respuesta="defender", tono="conciliador"),
            db,
            usuario,
            al_esperar_el_indice=lambda s: avisar(
                f"      … el servidor de soportes todavía arma su índice ({int(s)} s)"
            ),
            al_leer_los_soportes=lambda: avisar("      … leyendo los soportes de la factura"),
        )
    except HTTPException as e:
        db.rollback()
        fila.update(
            que_paso=f"NO SE PUDO: {e.detail}",
            fallo_de_la_ia=e.status_code in (502, 503),
            segundos=round(time.monotonic() - t0),
        )
        return fila
    except (GlosaSinDatosError, DictamenSinArgumentoError, IANoDisponibleError) as e:
        # Los mismos avisos que da el re-análisis por detrás (`glosas.py`): falta un
        # dato de la glosa, o la IA no devolvió argumento o no está disponible. Las
        # dos últimas son de la IA y cuentan para parar el lote.
        db.rollback()
        fila.update(
            que_paso=f"NO SE PUDO: {getattr(e, 'mensaje', '') or e}",
            fallo_de_la_ia=not isinstance(e, GlosaSinDatosError),
            segundos=round(time.monotonic() - t0),
        )
        return fila
    except Exception as e:  # noqa: BLE001 — se dice y se sigue con la siguiente
        db.rollback()
        fila.update(
            que_paso=f"NO SE PUDO: {type(e).__name__}: {e}",
            fallo_de_la_ia=False,
            segundos=round(time.monotonic() - t0),
        )
        return fila
    db.refresh(glosa)
    veredicto = leer(glosa)
    motivos = "; ".join(str(m) for m in (veredicto.get("motivos") or []))
    faltan = "; ".join(str(f) for f in (veredicto.get("faltan") or []))
    fila.update(
        que_paso="RE-ANALIZADA",
        fallo_de_la_ia=False,
        codigo_despues=glosa.codigo_respuesta or "",
        estado_despues=glosa.estado or "",
        listo=veredicto.get("estado") or "",
        # Aparte, como en la ficha: los defectos (NO LISTO) y lo que falta completar
        # antes de radicar, que no le quita el LISTO (07-10-2026, `faltan_datos`).
        por_que=motivos[:2000],
        antes_de_radicar=faltan[:2000],
        segundos=round(time.monotonic() - t0),
    )
    return fila


# ── La lista en Excel ─────────────────────────────────────────────────────


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre, con la hora en el nombre."""
    return Path.home() / "Documents" / f"REANALIZAR_ASEGURADORAS_{momento:%d%m%Y_%H%M}.xlsx"


_COLUMNAS_HECHAS = [
    ("GLOSA", lambda f: f"GL-{f['glosa_id']}"),
    ("FACTURA", lambda f: f["factura"]),
    ("ENTIDAD", lambda f: f["eps"]),
    ("CÓDIGO DE GLOSA", lambda f: f["codigo_glosa"]),
    ("VALOR OBJETADO", lambda f: f["valor_objetado"]),
    ("CÓDIGO ANTES", lambda f: f["codigo_antes"]),
    ("CÓDIGO AHORA", lambda f: f.get("codigo_despues", "")),
    ("ESTADO AHORA", lambda f: f.get("estado_despues", f["estado_antes"])),
    ("LISTO / NO LISTO", lambda f: f.get("listo", "")),
    ("QUÉ PASÓ", lambda f: f.get("que_paso", "")),
    ("POR QUÉ NO ESTÁ LISTO", lambda f: f.get("por_que", "")),
    ("ANTES DE RADICAR, COMPLETE", lambda f: f.get("antes_de_radicar", "")),
    ("SEGUNDOS", lambda f: f.get("segundos", "")),
]
_COLUMNAS_LISTA = [
    ("GLOSA", lambda f: f"GL-{f['glosa_id']}"),
    ("FACTURA", lambda f: f["factura"]),
    ("ENTIDAD", lambda f: f["eps"]),
    ("CÓDIGO DE GLOSA", lambda f: f["codigo_glosa"]),
    ("VALOR OBJETADO", lambda f: f["valor_objetado"]),
    ("CÓDIGO HOY", lambda f: f["codigo_antes"]),
    ("QUÉ HACE EL ROBOT", lambda f: f["clase"]),
]


def guardar_lista(hechas: list[dict], todas: list[dict], ruta: Path) -> Path:
    """Dos hojas: lo que el robot hizo y todas las glosas con lo que hace con cada una."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hoja = wb.active
    hoja.title = "LO QUE HIZO"
    hoja.append([c for c, _ in _COLUMNAS_HECHAS])
    for f in hechas:
        hoja.append([valor(f) for _, valor in _COLUMNAS_HECHAS])
    lista = wb.create_sheet("TODAS")
    lista.append([c for c, _ in _COLUMNAS_LISTA])
    for f in todas:
        lista.append([valor(f) for _, valor in _COLUMNAS_LISTA])
    for h in (hoja, lista):
        for celda in h[1]:
            celda.font = Font(bold=True)
        h.freeze_panes = "A2"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


# ── El lote ───────────────────────────────────────────────────────────────


async def _lote(db, a_hacer: list, usuario, todas: list[dict], ruta: Path) -> list[dict]:
    hechas: list[dict] = []
    fallas_seguidas = 0
    total = len(a_hacer)
    for i, g in enumerate(a_hacer, 1):
        print(
            f"  [{i}/{total}] GL-{g.id}  {g.factura or '':<16} {(g.eps or '')[:26]:<26} "
            f"{a_texto(g.valor_objetado)} … re-analizando",
            flush=True,
        )
        fila = await reanalizar_una(db, g, usuario, avisar=lambda m: print(m, flush=True))
        hechas.append(fila)
        guardar_lista(hechas, todas, ruta)
        if fila["que_paso"] == "RE-ANALIZADA":
            fallas_seguidas = 0
            print(
                f"      → {fila['codigo_antes'] or '-'} a {fila['codigo_despues'] or '-'}, "
                f"{fila['estado_despues']}, {fila['listo'] or 'SIN CALIFICAR'} "
                f"({fila['segundos']} s)",
                flush=True,
            )
        else:
            print(f"      → {fila['que_paso'][:120]}", flush=True)
            fallas_seguidas = fallas_seguidas + 1 if fila.get("fallo_de_la_ia") else 0
            if fallas_seguidas >= FALLAS_SEGUIDAS_PARA_PARAR:
                print(
                    f"  La IA falló {fallas_seguidas} veces seguidas: el robot para aquí. "
                    "Lo hecho quedó guardado. Vuelva a correrlo cuando la IA responda.",
                    flush=True,
                )
                break
    return hechas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Re-analiza, como el botón «Re-analizar con IA», las glosas de aseguradora que "
            "quedaron como EXTEMPORANEA (MG-30). Sin opciones, solo lee."
        )
    )
    p.add_argument("--piloto", action="store_true", help="hacerlo con UNA sola glosa")
    p.add_argument("--aplicar", action="store_true", help="hacerlo con todas las pendientes")
    p.add_argument("--glosa", type=int, help="con --piloto: el número de la glosa (GL-…)")
    p.add_argument("--entidad", default="", help="solo las de esta aseguradora (parte del nombre)")
    p.add_argument("--usuario", default="", help="correo del motor a cuyo nombre queda")
    p.add_argument("--lista", type=Path, help="dónde dejar la lista en Excel")
    p.add_argument(
        "--detalle", action="store_true", help="mostrar también el registro técnico del motor"
    )
    args = p.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass  # adorno: si la salida no se deja ajustar, sigue: solo cambia cómo se ven las tildes
    if args.piloto and args.aplicar:
        print("Escoja una: --piloto (una glosa) o --aplicar (todas). No se cambió nada.")
        return 2
    if args.glosa and not args.piloto:
        print("--glosa va con --piloto. No se cambió nada.")
        return 2

    # El motor escribe su registro técnico en la consola (INFO, en JSON) y taparía el
    # avance. Se deja solo lo que avisa de un problema, salvo con --detalle.
    import logging

    import app.core.logging_utils  # noqa: F401 — arma el registro del motor antes de bajarlo

    if not args.detalle:
        logging.getLogger().setLevel(logging.WARNING)

    from app.database import SessionLocal

    db = SessionLocal()
    ruta = args.lista or ruta_de_la_lista(datetime.now())
    try:
        print("=" * ANCHO)
        print("  Glosas de aseguradora que quedaron como EXTEMPORANEA (MG-30)")
        print("=" * ANCHO, flush=True)
        glosas = las_de_aseguradora(db, entidad=args.entidad)
        todas = [dict(_base(g), clase=clasificar(g)) for g in glosas]
        pendientes = [g for g, f in zip(glosas, todas) if f["clase"] == PENDIENTE]
        cuentas: dict[str, int] = {}
        for f in todas:
            cuentas[f["clase"]] = cuentas.get(f["clase"], 0) + 1
        print(
            f"  Son {len(todas)}, por {a_texto(sum(f['valor_objetado'] for f in todas))} objetados."
        )
        for clase in (PENDIENTE, YA_RADICADA, CON_DECISION, CON_NOTA):
            if cuentas.get(clase):
                que = "se re-analizan" if clase == PENDIENTE else "no se tocan"
                print(f"    {clase:<28} {cuentas[clase]:>3}  ({que})")
        for f in todas:
            if f["clase"] != PENDIENTE:
                print(f"    · GL-{f['glosa_id']} {f['factura']}: {f['clase']}")

        if not (args.piloto or args.aplicar):
            guardar_lista([], todas, ruta)
            print(f"  Lista en Excel: {ruta}")
            print("  Solo se leyó, sin IA. Para hacerlo: --piloto (una glosa) o --aplicar (todas).")
            return 0
        if not pendientes:
            guardar_lista([], todas, ruta)
            print("  No hay ninguna pendiente: no hay nada que re-analizar.")
            print(f"  Lista en Excel: {ruta}")
            return 0

        usuario = usuario_del_robot(db, args.usuario)
        if usuario is None:
            quien = f"el usuario {args.usuario}" if args.usuario else "un administrador activo"
            print(f"  No encontré {quien} en el motor. No se cambió nada.")
            return 2
        print(f"  Queda en «Auditoría» a nombre de {usuario.email}.")

        if args.piloto:
            g = escoger_piloto(pendientes, args.glosa)
            if g is None:
                print(f"  La GL-{args.glosa} no está entre las pendientes. No se cambió nada.")
                return 2
            a_hacer = [g]
        else:
            a_hacer = pendientes
            minutos = max(1, round(len(a_hacer) * 1.2))
            print(
                f"  Van {len(a_hacer)} glosas: cada una llama a la IA. Calcule unos {minutos} "
                "minutos; avisa en cada una.",
                flush=True,
            )
        try:
            hechas = asyncio.run(_lote(db, a_hacer, usuario, todas, ruta))
        except KeyboardInterrupt:
            print("\n  Se detuvo. Lo hecho quedó guardado; vuelva a correrlo para seguir.")
            return 1
        listas = sum(1 for f in hechas if f.get("listo") == "LISTO")
        no_listas = sum(1 for f in hechas if f.get("listo") == "NO_LISTO")
        no_se_pudo = sum(1 for f in hechas if f["que_paso"] != "RE-ANALIZADA")
        print("-" * ANCHO)
        print(
            f"  Re-analizadas: {len(hechas) - no_se_pudo} de {len(a_hacer)} | LISTO: {listas} | "
            f"NO LISTO: {no_listas} | no se pudo: {no_se_pudo}"
        )
        print(f"  Lista en Excel: {ruta}")
        if args.piloto:
            g = a_hacer[0]
            print(
                f"  Mírela en el motor: GL-{g.id}, factura {g.factura}. Si está bien, siga con "
                "--aplicar."
            )
        return 0 if no_se_pudo == 0 else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
