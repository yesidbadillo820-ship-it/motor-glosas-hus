"""Radicar facturas, paso 1: Revisar (04-11-2026, RF-10 y RF-11).

Yesid, 04-11-2026, a las preguntas del camino de la página: «Un solo flujo de 4
pasos. Recomiendo esto 100%» (1. Revisar → 2. Armar paquete → 3. Radicar → 4.
Seguimiento) y, para el primero, «Escoger entidad/mes y ver facturas LISTA o NO
LISTA con el porqué».

De dónde sale cada fila: del último «Informe de lo radicado en Y:»
(`informe_radicacion_y.armar_informe`). Al generarlo, `guardar(datos)` deja en
`data/informes_radicacion_y/revisar.json` las facturas que faltan por radicar:
- las de la carpeta de Facturación del mes («1. COMPARTIDA»): pendientes;
- las de «Con inconvenientes»: les falta un soporte médico (RF-11);
- las de las carpetas de manejo interno de la raíz de Y: (RF-11);
- las expedidas en net22 que todavía no tienen carpeta en Y:.
Las radicadas no entran.

LISTA quiere decir lo mismo que en el informe: pendiente, completa y a tiempo
(`informe_radicacion_y.veredicto_antes_de_radicar`). Todo lo demás es NO LISTA y
dice por qué, con las mismas palabras del informe (mandamiento 10: cada motivo
se rastrea hasta su hoja del Excel).

La entidad lleva un solo nombre (11-11-2026): el del NIT de la factura en la
ficha de entidades; sin NIT, el del DGH, y solo al final el de la carpeta de
Y:. Antes la misma entidad salía dos veces en el selector: con el nombre de la
carpeta las que estaban en Y: y con el del DGH o el del NIT las que no habían
llegado (`_un_solo_nombre`). El mes es el de la carpeta de Y: («11. NOVIEMBRE
2026 - SOPORTES RADICACION»); sin carpeta de mes, el de la factura.

La pantalla no recibe rutas del disco, como en la bandeja: dice en palabras
dónde está la factura. Las rutas se quedan en el archivo, para el paso 2.

Lo que salió en la prueba y error del 10-11-2026 (Yesid, 11-11: «Sigue con
todos los arreglos»):
- los días hábiles se cuentan a HOY cada vez que se abre la pantalla, no al día
  del informe: la que ya pasó de 22 sale NO LISTA aunque el informe sea viejo
  (`al_dia`);
- la pantalla sabe lo que ya se trabajó: la factura con paquete armado sale
  «ARMADA» y la que el radicador marcó, «RADICADA SEGÚN EL RADICADOR». Ninguna
  de las dos cuenta como lista por armar (`revisar`, con el `trabajo` que arma
  `radicar_marcas.trabajo`);
- se puede buscar una factura por su número y bajar la tabla a Excel, sin el
  tope de la pantalla (`excel`).
"""

from __future__ import annotations

import json
import re
import threading
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from app.services import informe_radicacion_y as inf

LISTA = "LISTA"
NO_LISTA = "NO LISTA"
SIN_MES = "sin-mes"
#: Lo que ya se trabajó de una factura que el informe todavía tiene por radicar.
ARMADA = "ARMADA"
MARCADA = "RADICADA SEGÚN EL RADICADOR"
#: Los cuatro grupos del paso 1, en el orden en que salen.
GRUPOS = ("lista", "armada", "marcada", "no_lista")
#: Lo que se puede pedir en «Ver».
VER = {"": GRUPOS, LISTA: ("lista",), ARMADA: ("armada", "marcada"), NO_LISTA: ("no_lista",)}
#: Las filas que salen en la pantalla; el Excel las trae todas.
TOPE_FILAS = 3000
_SIN_ENTIDAD = ("(sin entidad)", "(sin entidad en el XML)")

_RE_MES_ANIO = re.compile(r"^\s*([A-Z]+)\s+(\d{4})\s*$")
# Después de quitarle las tildes y pasarlo a mayúsculas: «SEPTIEMBRE (SIN ANO)».
_RE_MES_SIN_ANIO = re.compile(r"^\s*([A-Z]+)\s+\(SIN ANO\)\s*$")
_RE_FUERA = re.compile(r"\(fuera de las carpetas de mes:\s*(.*)\)\s*$")

_cache: dict[str, Any] = {"mtime": None, "contenido": None}
_lock = threading.Lock()


def ruta() -> Path:
    return inf.carpeta_informes() / "revisar.json"


def hoy() -> date:
    """El día de hoy, para toda la pantalla: el del PC del motor, que está en
    hora de Colombia. Las pruebas lo fijan."""
    return date.today()


def _a_fecha(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        try:
            return datetime.fromisoformat(v.strip()[:19]).date()
        except ValueError:
            return None
    return None


def mes_clave(mes_texto: str, *fechas: Any) -> str:
    """«2026-11» del mes de la carpeta de Y:; sin carpeta de mes, el de la
    primera fecha que haya. Sin nada, «sin-mes»."""
    texto = inf._sin_tildes(mes_texto or "").upper()
    m = _RE_MES_ANIO.match(texto)
    if m and m.group(1) in inf._MESES:
        return f"{m.group(2)}-{inf._MESES.index(m.group(1)) + 1:02d}"
    sin_anio = _RE_MES_SIN_ANIO.match(texto)
    dias = [d for d in (_a_fecha(f) for f in fechas) if d]
    if sin_anio and sin_anio.group(1) in inf._MESES and dias:
        # «9.SEPTIEMBRE» no dice el año: el de la factura.
        return f"{dias[0].year}-{inf._MESES.index(sin_anio.group(1)) + 1:02d}"
    if dias:
        return f"{dias[0].year}-{dias[0].month:02d}"
    return SIN_MES


def mes_texto(clave: str) -> str:
    if clave == SIN_MES or not re.match(r"^\d{4}-\d{2}$", clave or ""):
        return "Sin mes"
    anio, mes = clave.split("-")
    return f"{inf._MESES[int(mes) - 1]} {anio}"


def _motivos(veredicto: str) -> list[str]:
    return [p.strip() for p in str(veredicto or "").split(";") if p.strip()]


def _donde(estado: str, mes: str) -> str:
    if estado == inf.ESTADO_SIN_LLEGAR:
        return "En net22: Facturación no ha dejado sus soportes en Y:"
    if estado == inf.ESTADO_CON_INCONVENIENTES:
        return "En Y:, en «Con inconvenientes»"
    if estado == inf.ESTADO_PENDIENTE:
        return f"En Y:, en la carpeta de Facturación de {mes}"
    fuera = _RE_FUERA.search(mes or "")
    if fuera:
        return f"En Y:, en «{fuera.group(1)}», fuera de las carpetas de mes"
    return "En Y:, fuera de las carpetas de mes"


def _iso(v: Any) -> Optional[str]:
    d = _a_fecha(v)
    return d.isoformat() if d else None


def _nit(v: Any) -> str:
    """El NIT sin puntos ni dígito de verificación: sus nueve primeros dígitos.
    Con menos de seis no se toma como NIT."""
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) >= 9:
        return d[:9]
    return d if len(d) >= 6 else ""


def _mas_usado(nombres: Counter) -> str:
    """El nombre que más se repite; si empatan, el primero por orden alfabético."""
    return min(nombres.items(), key=lambda kv: (-kv[1], kv[0]))[0] if nombres else ""


def _nombres_de(cruda: dict) -> list[str]:
    return [
        n for n in (cruda["dgh"], cruda["carpeta"], cruda["xml"]) if n and n not in _SIN_ENTIDAD
    ]


def _un_solo_nombre(crudas: list[dict]) -> tuple[list[str], dict[str, str]]:
    """Un solo nombre por entidad (11-11-2026, lo que no cuadra 4).

    Cada factura puede traer hasta tres nombres de la misma entidad: el de la
    carpeta de Y: («COOSALUD»), el del tercero en el DGH y el del NIT de su XML
    («COOSALUD ENTIDAD PROMOTORA DE SALUD S.A.»). Con eso la misma entidad
    salía dos veces en el selector, y al escoger una no salían las facturas de
    la otra.

    El nombre sale así, y nunca por parecido (juntar dos entidades distintas
    sería radicar una factura donde no es):
    1. el de la ficha de entidades para el NIT de la factura (el del XML; sin
       él, el del DGH);
    2. con NIT pero fuera de la ficha, el nombre que más traen las facturas de
       ese NIT: el del DGH, el del XML y, al final, el de la carpeta;
    3. sin NIT, el de su nombre del DGH o de su carpeta, si TODAS las facturas
       con NIT que traen ese nombre son de un solo NIT; si son de varios, se
       queda con el suyo.

    Devuelve el nombre de cada fila y, aparte, los nombres viejos que llevan a
    uno solo (`alias`): con ellos se siguen encontrando los paquetes armados
    antes, en la carpeta del nombre viejo.
    """
    from app.services.radicacion_entidades import entidad_por_nit

    por_nit: dict[str, dict[str, Counter]] = {}
    for c in crudas:
        if not c["nit"]:
            continue
        d = por_nit.setdefault(c["nit"], {"dgh": Counter(), "xml": Counter(), "carpeta": Counter()})
        for k in d:
            if c[k] and c[k] not in _SIN_ENTIDAD:
                d[k][c[k]] += 1
    nombre_del_nit = {
        nit: entidad_por_nit(nit)
        or _mas_usado(d["dgh"])
        or _mas_usado(d["xml"])
        or _mas_usado(d["carpeta"])
        for nit, d in por_nit.items()
    }
    nits_del_nombre: dict[str, set[str]] = {}
    for c in crudas:
        if c["nit"]:
            for n in [*_nombres_de(c), nombre_del_nit.get(c["nit"]) or ""]:
                if n:
                    nits_del_nombre.setdefault(_clave(n), set()).add(c["nit"])
    unicos: list[str] = []
    for c in crudas:
        nit = c["nit"]
        if not nit:
            for n in _nombres_de(c):
                suyos = nits_del_nombre.get(_clave(n)) or set()
                if len(suyos) == 1:
                    nit = next(iter(suyos))
                    break
        unicos.append((nombre_del_nit.get(nit) if nit else "") or c["viejo"])
    claves_unicas = {_clave(u) for u in unicos}
    destinos: dict[str, set[str]] = {}
    for c, unico in zip(crudas, unicos):
        for n in {*_nombres_de(c), c["viejo"]}:
            if n and n not in _SIN_ENTIDAD and _clave(n) not in claves_unicas:
                destinos.setdefault(n, set()).add(unico)
    alias = {n: next(iter(d)) for n, d in sorted(destinos.items()) if len(d) == 1}
    return unicos, alias


def _cruda(x: dict, viejo: str) -> dict:
    return {
        "nit": _nit(x.get("nit_comprador")) or _nit(x.get("nit_dgh")),
        "dgh": str(x.get("entidad_dgh") or "").strip(),
        "xml": str(x.get("entidad_xml") or "").strip(),
        "carpeta": str(x.get("entidad_carpeta") or "").strip(),
        "viejo": viejo,
    }


def _filas_y_alias(datos: dict) -> tuple[list[dict], dict[str, str]]:
    salida: list[dict] = []
    crudas: list[dict] = []
    for x in list(datos.get("facturas", [])) + list(datos.get("fuera_del_periodo", [])):
        estado = x.get("estado_radicacion") or ""
        if estado == inf.ESTADO_RADICADA or not estado:
            continue
        veredicto = str(x.get("veredicto") or "")
        # 17-11-2026: LISTA es el veredicto exacto. Antes una factura sin fecha
        # salía «LISTA PARA RADICAR (el DGH no trae la fecha…)» y aquí contaba
        # como lista; ahora el informe dice que no se sabe la fecha.
        lista = estado == inf.ESTADO_PENDIENTE and veredicto == inf.LISTA_PARA_RADICAR
        if lista:
            motivos = []
        elif veredicto:
            motivos = _motivos(veredicto)
        else:
            por_que = str(x.get("por_que_estado") or "")
            motivos = [por_que[:1].upper() + por_que[1:]] if por_que else []
        f_factura = x.get("f_factura") or x.get("f_expedicion")
        viejo = (x.get("entidad") or "(sin entidad)").strip()
        crudas.append(_cruda(x, viejo))
        salida.append(
            {
                "factura": x.get("factura", ""),
                "entidad": viejo,
                "nit": crudas[-1]["nit"],
                "mes": mes_clave(x.get("mes", ""), f_factura),
                "estado": LISTA if lista else NO_LISTA,
                "motivos": motivos,
                "situacion": estado,
                "donde": _donde(estado, x.get("mes", "")),
                "valor": x.get("valor") if x.get("valor") is not None else x.get("valor_xml"),
                "f_factura": _iso(f_factura),
                "dias_desde_factura": x.get("dias_desde_factura"),
                # P-184: de qué envío es (en Y: y en el DGH el trabajo va por envío).
                "envio": str(x.get("envios") or x.get("envio_dgh") or ""),
                "codigos": x.get("codigos", ""),
                "falta_en_net22": x.get("falta_en_net22", ""),
                # Para el paso 2 (armar el paquete). Nunca sale a la pantalla.
                "carpeta": x.get("carpeta", ""),
                "carpeta_net22": x.get("carpeta_net22", ""),
                "archivos": list(x.get("archivos") or []),
            }
        )
    for x in datos.get("sin_llegar_a_y", []):
        if x.get("estado") != inf.ESTADO_SIN_LLEGAR:
            continue  # radicada en el DGH aunque no tenga carpeta en Y:
        f_factura = x.get("f_expedicion")
        mes = mes_clave("", f_factura)
        if mes == SIN_MES and re.match(r"^\d{6}$", str(x.get("mes_expedicion") or "")):
            m = str(x["mes_expedicion"])
            mes = f"{m[:4]}-{m[4:]}"
        viejo = (x.get("entidad") or "(sin entidad)").strip()
        crudas.append(_cruda(x, viejo))
        salida.append(
            {
                "factura": x.get("factura", ""),
                "entidad": viejo,
                "nit": crudas[-1]["nit"],
                "mes": mes,
                "estado": NO_LISTA,
                "motivos": _motivos(x.get("veredicto", "")),
                "situacion": inf.ESTADO_SIN_LLEGAR,
                "donde": _donde(inf.ESTADO_SIN_LLEGAR, ""),
                "valor": x.get("valor_xml"),
                "f_factura": _iso(f_factura),
                "dias_desde_factura": x.get("dias_desde_factura"),
                "envio": "",
                "codigos": "",
                "falta_en_net22": x.get("falta_en_net22", ""),
                "carpeta": "",
                "carpeta_net22": x.get("carpeta_net22", ""),
            }
        )
    unicos, alias = _un_solo_nombre(crudas)
    for fila, unico in zip(salida, unicos):
        fila["entidad"] = unico
    salida.sort(key=lambda f: (f["entidad"], f["mes"], f["factura"]))
    return salida, alias


def filas_por_radicar(datos: dict) -> list[dict]:
    """Las facturas que faltan por radicar, con su LISTA / NO LISTA y el porqué."""
    return _filas_y_alias(datos)[0]


def radicadas_del_informe(datos: dict) -> dict[str, dict]:
    """Las facturas que el informe ya tiene por radicadas, por su clave (los
    dígitos sin ceros), con el porqué y la fecha del DGH si la hay.

    Para el paso 3 (04-11-2026): la marca del radicador queda «según el
    radicador» hasta que el informe la vea radicada por una de sus tres
    razones (RF-07): la fecha del DGH, la carpeta de la entidad en Y: o el «OK»
    del envío."""
    salida: dict[str, dict] = {}
    for x in list(datos.get("facturas", [])) + list(datos.get("fuera_del_periodo", [])):
        if x.get("estado_radicacion") != inf.ESTADO_RADICADA:
            continue
        clave = inf.clave_factura(x.get("factura"))
        if clave:
            salida[clave] = {
                "por_que": str(x.get("por_que_estado") or ""),
                "f_radicacion": _iso(x.get("f_radicacion")),
            }
    for x in datos.get("sin_llegar_a_y", []):
        if not str(x.get("estado") or "").startswith(inf.ESTADO_RADICADA):
            continue
        clave = inf.clave_factura(x.get("factura"))
        if clave and clave not in salida:
            salida[clave] = {
                "por_que": "el DGH tiene la fecha de radicación (no tiene carpeta en Y:)",
                "f_radicacion": _iso(x.get("f_radicacion")),
            }
    return salida


def guardar(datos: dict, destino: Optional[Path] = None) -> int:
    """Deja en disco las facturas por radicar del informe que se acaba de armar
    y, aparte, las que ya ve radicadas (para el paso 3) y los nombres viejos de
    cada entidad (para encontrar los paquetes armados antes)."""
    filas, alias = _filas_y_alias(datos)
    destino = destino or ruta()
    destino.parent.mkdir(parents=True, exist_ok=True)
    contenido = {
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "filas": filas,
        "radicadas": radicadas_del_informe(datos),
        "alias": alias,
    }
    temporal = destino.with_suffix(".tmp")
    temporal.write_text(json.dumps(contenido, ensure_ascii=False, default=str), encoding="utf-8")
    temporal.replace(destino)
    return len(filas)


def leer(origen: Optional[Path] = None) -> Optional[dict]:
    """Lo guardado del último informe, o None si todavía no hay ninguno. Se
    vuelve a leer solo si el archivo cambió."""
    origen = origen or ruta()
    try:
        mtime = origen.stat().st_mtime
    except OSError:
        return None
    with _lock:
        if _cache["mtime"] == (str(origen), mtime) and _cache["contenido"] is not None:
            return _cache["contenido"]
        try:
            contenido = json.loads(origen.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        _cache.update(mtime=(str(origen), mtime), contenido=contenido)
        return contenido


def _clave(nombre: str) -> str:
    return inf.clave_entidad(nombre or "")


def nombre_unico(entidad: str, contenido: Optional[dict]) -> str:
    """El nombre con que el informe conoce a esa entidad. Sirve cuando llega el
    de la carpeta de Y: o el del DGH (un enlace viejo, una carpeta de paquetes
    armada antes del 11-11-2026)."""
    clave = _clave(entidad)
    if not clave or not contenido:
        return entidad
    for viejo, unico in (contenido.get("alias") or {}).items():
        if _clave(viejo) == clave:
            return unico
    # Escrito de otra manera («coosalud», con otro espacio): como está en el informe.
    for nombre in {str(f.get("entidad") or "") for f in contenido.get("filas", [])}:
        if _clave(nombre) == clave:
            return nombre
    return entidad


def dias_del_informe(contenido: Optional[dict], dia: Optional[date] = None) -> Optional[int]:
    """Cuántos días tiene el informe: 0 si es de hoy, 1 si es de ayer…"""
    hecho = _a_fecha((contenido or {}).get("generado_en"))
    if not hecho:
        return None
    return max(0, ((dia or hoy()) - hecho).days)


def _de56(dias: int) -> str:
    return (
        f"PASARON {dias} DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por DE56 "
        f"(más de {inf.PLAZO_DIAS_HABILES} días hábiles)"
    )


#: Los motivos que van antes del de los 22 días hábiles (como en el informe).
_VAN_PRIMERO = (inf.FALTA_SOPORTE_MEDICO, "FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:")


def al_dia(fila: dict, dia: date, memo: Optional[dict] = None) -> dict:
    """La fila con los días hábiles contados a `dia`, no al día del informe.

    10-11-2026 (lo que no cuadra 2): el informe de Y: no se actualiza solo, y
    los días hábiles y el «LISTA» de cada factura eran los del día en que se
    armó. Con un informe de dos semanas, una factura que ya había pasado los
    22 días hábiles seguía saliendo «LISTA · Completa y a tiempo», y se armaba.

    Solo se vuelven a contar donde el informe los contó (la pendiente, la de
    «Con inconvenientes» y la que no ha llegado a Y:). Lo demás del veredicto
    —lo que le falta, los nombres— sí es del día del informe: para eso está el
    aviso de la pantalla."""
    desde = _a_fecha(fila.get("f_factura"))
    if desde is None or fila.get("dias_desde_factura") is None:
        return fila
    memo = {} if memo is None else memo
    dias = memo.get(desde)
    if dias is None:
        dias = memo[desde] = inf._dias_habiles(desde, dia)
    if dias == fila["dias_desde_factura"]:
        return fila
    otros = [m for m in fila.get("motivos") or [] if not str(m).startswith("PASARON ")]
    nueva = dict(fila, dias_desde_factura=dias)
    if dias > inf.PLAZO_DIAS_HABILES:
        donde = 1 if otros and otros[0] in _VAN_PRIMERO else 0
        nueva["motivos"] = otros[:donde] + [_de56(dias)] + otros[donde:]
        nueva["estado"] = NO_LISTA
    else:
        nueva["motivos"] = otros
        pendiente = fila.get("situacion") == inf.ESTADO_PENDIENTE
        nueva["estado"] = LISTA if pendiente and not otros else NO_LISTA
    return nueva


#: P-184 (Yesid, 09-12-2026, G-73): las LISTAS a 2 o 3 días de pasar los 22 días
#: hábiles salen primero y en amarillo. Cuenta también la que vence hoy o mañana.
DIAS_DE_AVISO = 3


def dias_que_le_quedan(fila: dict) -> Optional[int]:
    """Los días hábiles que le quedan a la factura antes de pasar los 22 (DE56), o
    None si no se sabe la fecha de la factura."""
    dias = fila.get("dias_desde_factura")
    if dias is None:
        return None
    return inf.PLAZO_DIAS_HABILES - int(dias)


def _grupo(fila: dict, suyo: dict) -> str:
    if suyo.get("marca"):
        return "marcada"
    if fila.get("estado") != LISTA:
        return "no_lista"
    return "armada" if suyo.get("armado") else "lista"


def filas_vivas(
    contenido: Optional[dict],
    dia: Optional[date] = None,
    trabajo: Optional[dict[str, dict]] = None,
) -> list[dict]:
    """Las filas del informe como están HOY: con los días hábiles al día y con
    lo que ya se trabajó de cada una (`trabajo`: por la clave de la factura, la
    fecha de su paquete armado y su marca de radicada, si las tiene).

    Cada fila lleva su `grupo`: «lista» (completa, a tiempo y sin paquete: la
    que falta armar), «armada» (lista y con paquete), «marcada» (el radicador
    ya la marcó radicada) o «no_lista»."""
    dia = dia or hoy()
    trabajo = trabajo or {}
    memo: dict = {}
    salida = []
    for cruda in (contenido or {}).get("filas", []):
        fila = al_dia(cruda, dia, memo)
        suyo = trabajo.get(inf.clave_factura(fila.get("factura"))) or {}
        marca = suyo.get("marca") or {}
        grupo = _grupo(fila, suyo)
        quedan = dias_que_le_quedan(fila)
        salida.append(
            dict(
                fila,
                grupo=grupo,
                armado=suyo.get("armado") or None,
                marca_fecha=marca.get("fecha") or None,
                marca_radicado=marca.get("radicado") or "",
                quedan=quedan,
                urgente=grupo == "lista" and quedan is not None and 0 <= quedan <= DIAS_DE_AVISO,
            )
        )
    return salida


def opciones(
    contenido: Optional[dict],
    entidad: str = "",
    mes: str = "",
    dia: Optional[date] = None,
    trabajo: Optional[dict[str, dict]] = None,
) -> dict:
    """Las entidades y los meses que se pueden escoger, con cuántas facturas
    tiene cada uno y cuántas están listas por armar.

    Las cuentas son las de lo escogido (10-11-2026): con una entidad escogida,
    cada mes dice las facturas de esa entidad; con un mes, cada entidad dice las
    de ese mes. Antes el mes decía «NOVIEMBRE 2026 · 6» y la tarjeta de al lado,
    «Por radicar 3»."""
    if not contenido:
        return {
            "hay_informe": False,
            "generado_en": None,
            "informe_dias": None,
            "entidad": entidad,
            "mes": mes,
            "entidades": [],
            "meses": [],
        }
    entidad = nombre_unico(entidad, contenido) if entidad.strip() else ""
    clave = _clave(entidad) if entidad else ""
    ent_n: Counter = Counter()
    ent_listas: Counter = Counter()
    mes_n: Counter = Counter()
    mes_listas: Counter = Counter()
    for f in filas_vivas(contenido, dia, trabajo):
        suya = not clave or _clave(f["entidad"]) == clave
        if not mes or f["mes"] == mes:
            ent_n[f["entidad"]] += 1
            ent_listas[f["entidad"]] += f["grupo"] == "lista"
        if suya:
            mes_n[f["mes"]] += 1
            mes_listas[f["mes"]] += f["grupo"] == "lista"
    # Lo escogido no desaparece del selector aunque el otro filtro lo deje en cero.
    if clave and not any(_clave(e) == clave for e in ent_n):
        ent_n[entidad] = 0
    if mes and mes not in mes_n:
        mes_n[mes] = 0
    return {
        "hay_informe": True,
        "generado_en": contenido.get("generado_en"),
        "informe_dias": dias_del_informe(contenido, dia),
        # Lo escogido, con el nombre de hoy de la entidad (por si llegó el viejo).
        "entidad": entidad,
        "mes": mes,
        "entidades": [
            {"nombre": e, "facturas": n, "listas": ent_listas[e]}
            for e, n in sorted(ent_n.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        # El más nuevo primero; «Sin mes», al final.
        "meses": [
            {"clave": m, "texto": mes_texto(m), "facturas": mes_n[m], "listas": mes_listas[m]}
            for m in sorted((m for m in mes_n if m != SIN_MES), reverse=True)
            + ([SIN_MES] if SIN_MES in mes_n else [])
        ],
    }


_PUBLICOS = (
    "factura",
    "entidad",
    "mes",
    "estado",
    "motivos",
    "situacion",
    "donde",
    "valor",
    "f_factura",
    "dias_desde_factura",
    "envio",
    "quedan",
    "urgente",
    "codigos",
    "falta_en_net22",
    "grupo",
    "armado",
    "marca_fecha",
    "marca_radicado",
)
_TOTALES_EN_CERO = {
    "facturas": 0,
    "listas": 0,
    "armadas": 0,
    "marcadas": 0,
    "no_listas": 0,
    "urgentes": 0,
    "valor": 0.0,
    "valor_listas": 0.0,
}


def _coincide(factura: str, buscar: str) -> bool:
    """«950001», «HUS950001» y «hus 0000950001» encuentran la HUS950001."""
    texto = re.sub(r"\s+", "", buscar).upper()
    if not texto:
        return True
    digitos = re.sub(r"\D", "", texto).lstrip("0")
    if digitos:
        return digitos in re.sub(r"\D", "", factura)
    return texto in factura.upper()


def revisar(
    contenido: Optional[dict],
    entidad: str = "",
    mes: str = "",
    tope: Optional[int] = TOPE_FILAS,
    ver: str = "",
    buscar: str = "",
    dia: Optional[date] = None,
    trabajo: Optional[dict[str, dict]] = None,
) -> dict:
    """Las facturas de esa entidad y ese mes (vacío = todas), como están hoy:
    primero las listas por armar, después las armadas, las que el radicador ya
    marcó y, al final, las que no están listas.

    `ver` deja un solo grupo («LISTA», «ARMADA» o «NO LISTA») y `buscar`, las
    facturas con ese número: los dos se aplican antes de cortar en `tope`, para
    que la factura que se busca salga aunque la entidad tenga más de 3.000. Los
    totales son los de la entidad y el mes, sin esos dos filtros. Con
    `tope=None` salen todas (el Excel)."""
    if not contenido:
        return {
            "hay_informe": False,
            "generado_en": None,
            "informe_dias": None,
            "entidad": entidad,
            "mes": mes,
            "totales": dict(_TOTALES_EN_CERO),
            "filas": [],
            "encontradas": 0,
            "recortadas": 0,
        }
    entidad = nombre_unico(entidad, contenido) if entidad.strip() else ""
    clave = _clave(entidad) if entidad else ""
    elegidas = [
        f
        for f in filas_vivas(contenido, dia, trabajo)
        if (not clave or _clave(f["entidad"]) == clave) and (not mes or f["mes"] == mes)
    ]
    # P-184: dentro de cada grupo, primero las urgentes y después por envío.
    elegidas.sort(
        key=lambda f: (
            GRUPOS.index(f["grupo"]),
            not f.get("urgente"),
            f.get("envio") or "~",
            f["factura"],
        )
    )
    listas = [f for f in elegidas if f["grupo"] == "lista"]
    totales = {
        "facturas": len(elegidas),
        "listas": len(listas),
        "armadas": sum(1 for f in elegidas if f["grupo"] == "armada"),
        "marcadas": sum(1 for f in elegidas if f["grupo"] == "marcada"),
        "no_listas": sum(1 for f in elegidas if f["grupo"] == "no_lista"),
        "urgentes": sum(1 for f in elegidas if f.get("urgente")),
        "valor": float(sum(f.get("valor") or 0 for f in elegidas)),
        "valor_listas": float(sum(f.get("valor") or 0 for f in listas)),
    }
    grupos = VER.get(ver, GRUPOS)
    vistas = [
        f for f in elegidas if f["grupo"] in grupos and _coincide(f.get("factura") or "", buscar)
    ]
    mostradas = vistas if tope is None else vistas[:tope]
    return {
        "hay_informe": True,
        "generado_en": contenido.get("generado_en"),
        "informe_dias": dias_del_informe(contenido, dia),
        "entidad": entidad,
        "mes": mes,
        "totales": totales,
        "filas": [{k: f.get(k) for k in _PUBLICOS} for f in mostradas],
        "encontradas": len(vistas),
        "recortadas": len(vistas) - len(mostradas),
    }


# ── La tabla del paso 1 en Excel (10-11-2026, lo que no cuadra 5) ─────────

QUE_ES_LISTA = (
    "LISTA quiere decir: está en la carpeta de Facturación de Y:, trae el XML, el RIPS y el "
    "CUV, sus nombres cumplen el Anexo Técnico 2 y no han pasado 22 días hábiles desde la "
    "factura. El motor no mira los soportes médicos ni lo que pide cada entidad."
)
_EN_PALABRAS = {
    "lista": LISTA,
    "armada": ARMADA,
    "marcada": MARCADA,
    "no_lista": NO_LISTA,
}
_VER_EN_PALABRAS = {
    "": "todas",
    LISTA: "solo las listas por armar",
    ARMADA: "solo las ya armadas o radicadas",
    NO_LISTA: "solo las que no están listas",
}


def _dia_y_hora(iso: Any) -> str:
    """«2026-11-11T12:03:22» como «11/11/2026 12:03»."""
    try:
        return datetime.fromisoformat(str(iso)[:19]).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return str(iso or "—")


def nombre_del_excel(entidad: str, mes: str, dia: Optional[date] = None) -> str:
    quien = re.sub(r"[^A-Z0-9]+", "_", inf._sin_tildes(entidad or "").upper()).strip("_")[:60]
    cuando = mes_texto(mes).replace(" ", "_") if mes else "TODOS_LOS_MESES"
    return f"POR_RADICAR_{quien or 'TODAS'}_{cuando.upper()}_{(dia or hoy()):%d-%m-%Y}.xlsx"


def excel(revisado: dict, ver: str = "", buscar: str = "", dia: Optional[date] = None) -> bytes:
    """Lo que el paso 1 tiene a la vista, en un Excel que se explica solo."""
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    dia = dia or hoy()
    libro = Workbook()
    hoja = libro.active
    hoja.title = "POR RADICAR"
    cabeza = [
        "N°",
        "Factura",
        "Entidad",
        "Envío",
        "Mes",
        "Fecha de la factura",
        "Días hábiles desde la factura",
        "Días hábiles que le quedan",
        "Valor",
        "Estado",
        "Por qué",
        "Dónde está",
        "Paquete armado el",
        "Radicada según el radicador el",
        "N° de radicado",
    ]
    hoja.append(cabeza)
    for c in hoja[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, f in enumerate(revisado.get("filas") or [], 1):
        motivos = "; ".join(f.get("motivos") or [])
        hoja.append(
            [
                i,
                f.get("factura"),
                f.get("entidad"),
                f.get("envio") or None,
                mes_texto(f.get("mes") or ""),
                _a_fecha(f.get("f_factura")),
                f.get("dias_desde_factura"),
                f.get("quedan"),
                f.get("valor"),
                _EN_PALABRAS.get(f.get("grupo") or "", f.get("estado")),
                motivos or ("Completa y a tiempo" if f.get("estado") == LISTA else ""),
                f.get("donde"),
                _a_fecha(f.get("armado")),
                _a_fecha(f.get("marca_fecha")),
                f.get("marca_radicado") or None,
            ]
        )
    # P-184: las LISTAS a 3 días hábiles o menos de pasar los 22, en amarillo.
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    for fila, f in zip(hoja.iter_rows(min_row=2), revisado.get("filas") or []):
        for c in (fila[5], fila[12], fila[13]):
            c.number_format = "DD/MM/YYYY"
        fila[8].number_format = "#,##0"
        fila[10].alignment = Alignment(wrap_text=True, vertical="top")
        if f.get("urgente"):
            for c in fila:
                c.fill = amarillo
    for col, ancho in zip(
        "ABCDEFGHIJKLMNO", (6, 16, 38, 14, 18, 13, 12, 12, 14, 30, 70, 44, 13, 16, 22)
    ):
        hoja.column_dimensions[col].width = ancho
    hoja.freeze_panes = "A2"
    t = revisado.get("totales") or {}
    leame = libro.create_sheet("LEAME")
    viejo = revisado.get("informe_dias")
    for linea in (
        "Qué es: las facturas que faltan por radicar ante las entidades, como las muestra el paso 1 "
        "(Revisar) de «Radicar facturas nuevas», en el Motor de Glosas.",
        f"De dónde sale: del informe de lo radicado en Y: del {_dia_y_hora(revisado.get('generado_en'))}"
        + (f" (de hace {viejo} día(s))" if viejo else "")
        + ". Los días hábiles sí están contados al día en que se bajó este archivo.",
        f"Cuándo se bajó: el {dia:%d/%m/%Y}.",
        f"Qué trae: entidad: {revisado.get('entidad') or 'todas'}; mes: "
        f"{mes_texto(revisado['mes']) if revisado.get('mes') else 'todos'}; "
        f"ver: {_VER_EN_PALABRAS.get(ver, 'todas')}"
        + (f"; facturas con «{buscar.strip()}» en el número" if buscar.strip() else "")
        + f". Son {len(revisado.get('filas') or [])} factura(s).",
        f"De esa entidad y ese mes hay por radicar {t.get('facturas', 0)}: {t.get('listas', 0)} "
        f"listas por armar, {t.get('armadas', 0)} con paquete armado, {t.get('marcadas', 0)} que el "
        f"radicador ya marcó radicadas y {t.get('no_listas', 0)} que no están listas.",
        QUE_ES_LISTA,
        f"En amarillo y primero: las LISTAS a {DIAS_DE_AVISO} días hábiles o menos de pasar los "
        f"{inf.PLAZO_DIAS_HABILES} ({t.get('urgentes', 0)}). Dentro de cada grupo van por envío.",
        "ARMADA: está lista y ya tiene su paquete armado (paso 2). RADICADA SEGÚN EL RADICADOR: el "
        "radicador ya la marcó (paso 3) y falta que el informe de Y: la vea radicada.",
        "Nada de esto se envió a ninguna entidad.",
    ):
        leame.append([linea])
    leame.column_dimensions["A"].width = 150
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
