"""reanalizar_glosas.py — Vuelve a analizar una lista de glosas, como el botón
«🧠 Re-analizar con IA».

03-12-2026. Con el `--aplicar` de `recomponer_texto_de_conceptos.py` (MG-35), 706 glosas
quedaron con el texto nuevo: los conceptos repetidos juntos y, en 341, sin cortar. Pero el
escrito sigue siendo el que salió del texto de antes, que la IA leyó cortado. Para que lo
use, la glosa se vuelve a analizar. De las 706, 206 no son de COOSALUD (las de COOSALUD
se contestan en VCO con la planilla del paquete, P-300). El motor solo tenía el botón, de
una en una, y el robot de las aseguradoras extemporáneas (MG-30), que escoge solo esas.
Este robot hace lo mismo que el botón con la lista de glosas que se le dé.

Con cada glosa hace lo mismo que el botón (`glosas._reanalizar_impl`), con las piezas del
robot de las aseguradoras (`reanalizar_aseguradoras_extemporaneas`):

- rehace el escrito con las fechas guardadas y lee los soportes del servidor;
- defiende el 100 % (MG-25);
- guarda la versión del escrito y el registro de actividad (REANALIZAR_GLOSA);
- deja el LISTO o NO LISTO del motor.

Cada glosa es una llamada a la IA, con la misma IA que usa el botón, y tarda de 20
segundos a 2 minutos.

No toca (salen en la lista, para que el auditor decida):

- las que ya se radicaron, o tienen la decisión de la entidad o nota crédito;
- las que tienen el escrito cambiado por una persona («✍ Corregir a mano» o «Refinar»):
  volver a analizarlas se lo cambiaría;
- las que se contestaron concepto por concepto en «Analizar» (PN-82): su escrito es el de
  sus conceptos, que no salieron del texto cortado, y volver a analizar la glosa entera
  se lo cambiaría (03-12-2026, con la regla del motor `manda_lo_de_los_conceptos`);
- las que todavía no tienen escrito: cuando se analicen, ya usan el texto nuevo;
- las copias ocultas (la respuesta de un concepto, PN-82);
- las que ya tienen un escrito de después de --desde. Así, si se corta, se vuelve a
  correr igual y no repite lo hecho.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver qué haría con cada una (sin IA, no cambia nada)
    venv\\Scripts\\python.exe tools\\reanalizar_glosas.py --glosas 7071,8045 --desde "03-12-2026 14:30"

    :: 2) Piloto: UNA sola (la primera pendiente) y mirarla en el motor
    venv\\Scripts\\python.exe tools\\reanalizar_glosas.py --glosas 7071,8045 --desde "03-12-2026 14:30" --piloto

    ::    o una en particular:   --piloto --glosa 7071

    :: 3) Todas las pendientes
    venv\\Scripts\\python.exe tools\\reanalizar_glosas.py --glosas 7071,8045 --desde "03-12-2026 14:30" --aplicar

    :: La lista en un archivo de texto (separadas por comas, espacios o renglones;
    ::   «GL-7071» o «7071»):   --archivo "D:\\...\\glosas.txt"
    :: Solo una entidad:  --entidad MUNDIAL
    :: A nombre de quién queda en «Auditoría»:  --usuario correo@del.motor
    ::    (sin --usuario, el primer administrador activo del motor)
    :: La lista en Excel, en otra carpeta:  --lista "D:\\...\\lista.xlsx"
    :: Ver también el registro técnico del motor:  --detalle

--desde es la hora del PC desde la que un escrito cuenta como nuevo: la hora en que se
rehízo el texto. Es obligatorio con --piloto y --aplicar, para no pagar dos veces la misma
glosa.

Siempre deja la lista en Excel en Documentos (fuera del repositorio, que el
autodespliegue limpia), con la hora en el nombre, y la guarda después de cada glosa. Si la
IA falla 3 veces seguidas, el robot para solo; se vuelve a correr cuando la IA responda.

Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools import reanalizar_aseguradoras_extemporaneas as robot  # noqa: E402

PENDIENTE = robot.PENDIENTE
SIN_ESCRITO = "SIN ESCRITO TODAVÍA"
DE_UNA_PERSONA = "ESCRITO CAMBIADO POR UNA PERSONA"
POR_CONCEPTO = "SE CONTESTÓ CONCEPTO POR CONCEPTO"
YA_HECHA = "YA TIENE UN ESCRITO NUEVO"
COPIA_OCULTA = "ES UNA COPIA OCULTA"
NO_EXISTE = "NO EXISTE EN EL MOTOR"
#: En este orden salen en el resumen.
CLASES = (
    PENDIENTE,
    YA_HECHA,
    robot.YA_RADICADA,
    robot.CON_DECISION,
    robot.CON_NOTA,
    DE_UNA_PERSONA,
    POR_CONCEPTO,
    SIN_ESCRITO,
    COPIA_OCULTA,
    NO_EXISTE,
)

_NUMERO_DE_GLOSA = re.compile(r"^(?:GL-?)?(\d{1,7})$", re.IGNORECASE)


# ── La lista ──────────────────────────────────────────────────────────────


def leer_glosas(texto: str) -> tuple[list[int], list[str]]:
    """Los números de glosa del texto, sin repetir y en su orden, y lo que no se
    entendió. Cada pedazo es «GL-7071» o «7071»: un número de factura no se toma por una
    glosa."""
    ids: list[int] = []
    raros: list[str] = []
    for pedazo in re.split(r"[\s,;]+", texto or ""):
        if not pedazo:
            continue
        m = _NUMERO_DE_GLOSA.match(pedazo)
        if not m:
            raros.append(pedazo)
        elif int(m.group(1)) not in ids:
            ids.append(int(m.group(1)))
    return ids, raros


def leer_desde(texto: str) -> datetime:
    """La hora del PC («03-12-2026 14:30» o «03-12-2026»), en hora universal: así guarda
    el motor la del escrito (`dictamen_generado_en`). ValueError si no se entiende."""
    for formato in ("%d-%m-%Y %H:%M", "%d-%m-%Y", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            local = datetime.strptime((texto or "").strip(), formato)
        except ValueError:
            continue  # adorno: no es esta forma; se prueba la siguiente, y si ninguna sirve, avisa abajo
        return local.astimezone(timezone.utc)  # sin zona, Python la toma como la del PC
    raise ValueError(f"No entiendo la fecha «{texto}». Escríbala así: 03-12-2026 14:30")


def _en_utc(momento: Optional[datetime]) -> Optional[datetime]:
    """La hora guardada, en hora universal. La base del PC la devuelve sin zona, y el
    motor siempre la guarda en hora universal."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        return momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc)


def conceptos_de(db, ids: list[int]) -> dict[int, list]:
    """Los conceptos de cada glosa de la lista, en una sola consulta."""
    from app.models.db import ConceptoGlosaRecord

    por_glosa: dict[int, list] = {}
    if not ids:
        return por_glosa
    consulta = db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.glosa_id.in_(ids))
    for c in consulta.order_by(ConceptoGlosaRecord.id):
        por_glosa.setdefault(c.glosa_id, []).append(c)
    return por_glosa


def clasificar(glosa, desde: Optional[datetime] = None, conceptos: Optional[list] = None) -> str:
    """PENDIENTE, o por qué el robot no la toca.

    `conceptos`: los de la glosa (`conceptos_de`); sin ellos se buscan aquí."""
    from app.services.detector_requiere_soportes import sin_dictamen_real
    from app.services.escrito_cambiado import ORIGEN_A_MANO, ORIGEN_REFINAR
    from app.services.respuesta_del_concepto import OCULTA, manda_lo_de_los_conceptos

    if (glosa.estado or "") == OCULTA:
        return COPIA_OCULTA
    clase = robot.clasificar(glosa)  # radicada, con decisión, con nota crédito
    if clase != PENDIENTE:
        return clase
    if (getattr(glosa, "veredicto_origen", None) or "") in (ORIGEN_A_MANO, ORIGEN_REFINAR):
        return DE_UNA_PERSONA
    if conceptos is None:
        from sqlalchemy.orm import object_session

        db = object_session(glosa)
        conceptos = conceptos_de(db, [glosa.id]).get(glosa.id, []) if db else []
    # 03-12-2026: la glosa contestada concepto por concepto en «Analizar» (PN-82) tiene
    # el escrito de sus conceptos, y esos no salieron del texto cortado. Volver a analizar
    # la glosa entera se lo cambiaría. La regla es la del motor.
    if manda_lo_de_los_conceptos(glosa, conceptos):
        return POR_CONCEPTO
    if sin_dictamen_real(glosa.dictamen):
        return SIN_ESCRITO
    escrito = _en_utc(glosa.dictamen_generado_en)
    if desde is not None and escrito is not None and escrito >= desde:
        return YA_HECHA
    return PENDIENTE


def escoger_piloto(pendientes: list, glosa_id: Optional[int] = None):
    """La del piloto: la que se pidió, si está pendiente, o la primera pendiente."""
    if glosa_id:
        return next((g for g in pendientes if g.id == glosa_id), None)
    return pendientes[0] if pendientes else None


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre, con la hora en el nombre."""
    return Path.home() / "Documents" / f"REANALIZAR_GLOSAS_{momento:%d%m%Y_%H%M}.xlsx"


def _fila_que_no_existe(glosa_id: int) -> dict:
    return {
        "glosa_id": glosa_id,
        "factura": "",
        "eps": "",
        "codigo_glosa": "",
        "valor_objetado": 0.0,
        "codigo_antes": "",
        "estado_antes": "",
        "clase": NO_EXISTE,
    }


def _hora_del_pc(momento: Optional[datetime]) -> str:
    local = _en_utc(momento)
    return local.astimezone().strftime("%d-%m-%Y %H:%M") if local else "sin fecha"


# ── El robot ──────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Vuelve a analizar, como el botón «Re-analizar con IA», las glosas de la lista. "
            "Sin --piloto ni --aplicar, solo lee."
        )
    )
    p.add_argument("--glosas", default="", help="los números de glosa: 7071,8045 o GL-7071")
    p.add_argument("--archivo", type=Path, help="un archivo de texto con los números de glosa")
    p.add_argument("--desde", default="", help="desde qué hora del PC un escrito cuenta como nuevo")
    p.add_argument("--piloto", action="store_true", help="hacerlo con UNA sola glosa")
    p.add_argument("--aplicar", action="store_true", help="hacerlo con todas las pendientes")
    p.add_argument("--glosa", type=int, help="con --piloto: el número de la glosa (GL-…)")
    p.add_argument("--entidad", default="", help="solo las de esta entidad (parte del nombre)")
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
    texto = args.glosas
    if args.archivo:
        try:
            texto += " " + args.archivo.read_text(encoding="utf-8-sig")
        except OSError as e:
            print(f"No pude leer el archivo «{args.archivo}»: {e}. No se cambió nada.")
            return 2
    ids, raros = leer_glosas(texto)
    if raros:
        print(f"No entiendo estos números de glosa: {', '.join(raros[:10])}. No se cambió nada.")
        return 2
    if not ids:
        print("Falta la lista de glosas: --glosas 7071,8045 o --archivo. No se cambió nada.")
        return 2
    desde = None
    if args.desde:
        try:
            desde = leer_desde(args.desde)
        except ValueError as e:
            print(f"{e}. No se cambió nada.")
            return 2
    elif args.piloto or args.aplicar:
        print(
            "Falta --desde: la hora en que se rehízo el texto (por ejemplo "
            '--desde "03-12-2026 14:30"). Con eso no se paga dos veces la misma glosa. '
            "No se cambió nada."
        )
        return 2

    # El motor escribe su registro técnico en la consola (INFO, en JSON) y taparía el
    # avance. Se deja solo lo que avisa de un problema, salvo con --detalle.
    import logging

    import app.core.logging_utils  # noqa: F401 — arma el registro del motor antes de bajarlo

    if not args.detalle:
        logging.getLogger().setLevel(logging.WARNING)

    from app.database import SessionLocal
    from app.models.db import GlosaRecord

    db = SessionLocal()
    ruta = args.lista or ruta_de_la_lista(datetime.now())
    try:
        print("=" * robot.ANCHO)
        print("  Volver a analizar las glosas de la lista, como el botón «Re-analizar con IA»")
        print("=" * robot.ANCHO, flush=True)
        por_id = {g.id: g for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids))}
        sus_conceptos = conceptos_de(db, list(por_id))
        filtro = args.entidad.strip().upper()
        pares: list[tuple] = []  # (glosa, su renglón de la lista)
        faltan: list[int] = []
        for gid in ids:
            g = por_id.get(gid)
            if g is None:
                faltan.append(gid)
            elif not filtro or filtro in (g.eps or "").upper():
                clase = clasificar(g, desde, sus_conceptos.get(g.id, []))
                pares.append((g, dict(robot._base(g), clase=clase)))
        if filtro:
            faltan = []  # con --entidad, la que no está en el motor no es de esa entidad
        todas = [f for _, f in pares] + [_fila_que_no_existe(gid) for gid in faltan]
        pendientes = [g for g, f in pares if f["clase"] == PENDIENTE]
        cuentas: dict[str, int] = {}
        for f in todas:
            cuentas[f["clase"]] = cuentas.get(f["clase"], 0) + 1
        total = sum(f["valor_objetado"] for f in todas)
        print(f"  Son {len(todas)} de la lista, por {robot.a_texto(total)} objetados.")
        if desde is not None:
            print(f"  Un escrito cuenta como nuevo desde el {_hora_del_pc(desde)} (hora del PC).")
        for clase in CLASES:
            if cuentas.get(clase):
                que = "se vuelven a analizar" if clase == PENDIENTE else "no se tocan"
                print(f"    {clase:<34} {cuentas[clase]:>4}  ({que})")
        for g, f in pares:
            if f["clase"] == YA_HECHA:
                cuando = _hora_del_pc(g.dictamen_generado_en)
                print(f"    · GL-{g.id} {g.factura}: {YA_HECHA}, del {cuando}")
            elif f["clase"] != PENDIENTE:
                print(f"    · GL-{g.id} {g.factura}: {f['clase']}")
        for gid in faltan:
            print(f"    · GL-{gid}: {NO_EXISTE}")

        if not (args.piloto or args.aplicar):
            robot.guardar_lista([], todas, ruta)
            print(f"  Lista en Excel: {ruta}")
            print("  Solo se leyó, sin IA. Para hacerlo: --piloto (una glosa) o --aplicar (todas).")
            return 0
        if not pendientes:
            robot.guardar_lista([], todas, ruta)
            print("  No hay ninguna pendiente: no hay nada que volver a analizar.")
            print(f"  Lista en Excel: {ruta}")
            return 0

        usuario = robot.usuario_del_robot(db, args.usuario)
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
            hechas = asyncio.run(robot._lote(db, a_hacer, usuario, todas, ruta))
        except KeyboardInterrupt:
            print("\n  Se detuvo. Lo hecho quedó guardado; vuelva a correrlo para seguir.")
            return 1
        listas = sum(1 for f in hechas if f.get("listo") == "LISTO")
        no_listas = sum(1 for f in hechas if f.get("listo") == "NO_LISTO")
        no_se_pudo = sum(1 for f in hechas if f["que_paso"] != "RE-ANALIZADA")
        print("-" * robot.ANCHO)
        print(
            f"  Re-analizadas: {len(hechas) - no_se_pudo} de {len(a_hacer)} | LISTO: {listas} | "
            f"NO LISTO: {no_listas} | no se pudo: {no_se_pudo}"
        )
        print(f"  Lista en Excel: {ruta}")
        if args.piloto:
            g = a_hacer[0]
            print(
                f"  Mírela en el motor: GL-{g.id}, factura {g.factura}. Si está bien, siga con "
                "--aplicar (la misma orden, cambiando --piloto por --aplicar)."
            )
        return 0 if no_se_pudo == 0 else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
