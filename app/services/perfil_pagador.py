"""Motor Universal: el perfil único de cada pagador.

EL PROBLEMA. Lo que el sistema sabe hacer con un pagador estaba repartido
en tres registros y un catálogo curado: el contrato en la malla, el perfil
de lotes masivos en perfiles_lote, los conversores en el Centro de
Automatización y los datos de defensa (contacto, notas) en el catálogo de
prompts. Para saber «¿qué puede hacer el sistema con COOSALUD?» había que
saberse los cuatro lugares — y agregar un pagador era tocar código en
varios.

Acá se unifica: UN perfil por pagador, armado leyendo los registros que ya
existen (cero duplicación — esto no copia datos, los consulta). Agregar
capacidad para un pagador sigue siendo agregar una ficha en el registro
que corresponde, y este perfil la muestra solo: en la pantalla de
Contratos, en la API y en el chat IA.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from app.core.logging_utils import logger


def _norm(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "")).strip().upper()


def _malla_de(pagador: str) -> dict[str, Any]:
    from datetime import date

    from app.services import malla_contractual as mc

    hoy = date.today()
    vigente = mc.vigente(pagador, hoy)
    todos = mc.contratos_de(pagador)
    return {
        "en_malla": bool(todos),
        "contrato_vigente_hoy": vigente.como_dict() if vigente else None,
        "contratos": [c.como_dict() for c in todos],
    }


def _lotes_de(pagador: str) -> dict[str, Any] | None:
    from app.services import perfiles_lote

    clave = _norm(pagador)
    for p in perfiles_lote.PERFILES:
        if _norm(p.pagador) in clave or clave in _norm(p.pagador):
            return {
                "pagador_del_perfil": p.pagador,
                "bot_que_carga": p.bot,
                "soporta_calidad": p.soporta_calidad,
                "ayuda": p.ayuda,
                # F3 (02-12-2026): qué hoja del Excel lee el robot, para la ficha.
                "hoja_por_defecto": p.hoja_por_defecto,
                "hoja_que_lee": p.hoja_que_lee,
            }
    return None


def _conversores_de(pagador: str) -> list[dict[str, Any]]:
    from app.services import automatizaciones as autos

    clave = _norm(pagador)
    palabras = {w for w in clave.split() if len(w) >= 4}
    salida = []
    for a in autos.CATALOGO:
        nombre = _norm(a.nombre)
        if any(w in nombre for w in palabras):
            salida.append({"id": a.id, "nombre": a.nombre, "que_hace": a.que_hace})
    return salida


def _defensa_de(pagador: str) -> dict[str, Any] | None:
    """Los datos curados del catálogo de prompts (contacto, notas de
    defensa) que la malla no trae."""
    try:
        from app.services.glosa_ia_prompts import CONTRATOS_HUS, _clave_curada

        clave = _clave_curada(pagador)
        if not clave:
            return None
        ficha = CONTRATOS_HUS.get(clave) or {}
        util = {k: v for k, v in ficha.items() if k in ("contacto", "nit", "nota", "regimen") and v}
        return {"clave_catalogo": clave, **util} if util else {"clave_catalogo": clave}
    except Exception:
        return None


def perfil(pagador: str) -> dict[str, Any]:
    """TODO lo que el sistema sabe hacer con un pagador, en una respuesta."""
    partes: dict[str, Any] = {"pagador": pagador}
    for nombre, fn in (
        ("malla", _malla_de),
        ("lotes_masivos", _lotes_de),
        ("conversores", _conversores_de),
        ("defensa", _defensa_de),
    ):
        try:
            partes[nombre] = fn(pagador)
        except Exception:
            logger.warning(f"[PERFIL-PAGADOR] fuente '{nombre}' falló", exc_info=True)
            partes[nombre] = None

    capacidades = []
    m = partes.get("malla") or {}
    if m.get("contrato_vigente_hoy"):
        capacidades.append("El análisis cita su contrato vigente por fecha del hecho")
    elif m.get("en_malla"):
        capacidades.append("Está en la malla pero HOY sin contrato vigente: defensa a SOAT pleno")
    if partes.get("lotes_masivos"):
        capacidades.append(
            f"Respuesta masiva por lotes (bot: {partes['lotes_masivos']['bot_que_carga']})"
        )
    for c in partes.get("conversores") or []:
        capacidades.append(f"Conversor en Automatización: {c['nombre']}")
    if partes.get("defensa", {}) and (partes["defensa"] or {}).get("contacto"):
        capacidades.append("Contacto de radicación registrado")
    partes["capacidades"] = capacidades
    partes["total_capacidades"] = len(capacidades)
    return partes


def catalogo() -> list[dict[str, Any]]:
    """El mapa completo: cada pagador de la malla con sus capacidades."""
    from app.services import malla_contractual as mc

    return [perfil(p) for p in mc.pagadores()]


# ─── F3 · La ficha del pagador (plan único, 02-12-2026) ──────────────────────
#
# El plan, F3: «un endpoint de lectura y una tarjeta con qué exige esa entidad:
# formato, soportes, canal, plazo y cláusula, con el archivo de donde salió cada
# dato. Entidad sin perfil dice «sin ficha», no tarjeta vacía ni error.»
#
# PU-04: «La auditoría encontró cinco servicios de pagador: la ficha los usa, no
# crea el sexto.» Son los cinco que en su descripción hablan del pagador: este
# perfil, `perfil_eps`, `pagador_normalizer`, `perfiles_lote` y `catalogo_eps`.
# La ficha vive aquí, en el perfil único, y no copia ningún dato. Lee:
#   · canal: la ficha de entidades de Cartera (`radicacion_entidades.canal_de`);
#   · formato: la plantilla de correos, los perfiles de lote y los de radicación;
#   · soportes: los perfiles de radicación de facturas;
#   · plazo: los del reloj de F1 (`motor_vencimientos.hitos`);
#   · cláusula: la malla de contratación y las cláusulas cargadas en el motor.
#
# Nada de usuarios ni claves: del canal solo salen el medio, la dirección web
# limpia y las direcciones de correo; nunca las observaciones de la ficha, que en
# algunas entidades traían el usuario y la clave del portal.

_RAIZ = Path(__file__).resolve().parents[2]

ARCHIVO_FICHA_DE_ENTIDADES = "tools/suite_cartera_hus/config/entidades.json"
ARCHIVO_CORREO_DE_RESPUESTA = "app/data/correo_de_respuesta_de_glosas.json"
ARCHIVO_PERFILES_DE_RADICACION = "data/perfiles_radicacion.json"
ARCHIVO_PERFILES_DE_LOTE = "app/services/perfiles_lote.py"
ARCHIVO_PORTALES = "app/services/radicacion_eps.py"
ARCHIVO_CANAL = "app/services/radicacion_entidades.py"
ARCHIVO_MALLA = "app/services/malla_contractual.py"
ARCHIVO_CLAUSULAS_BASE = "data/clausulas_contrato_base.json"
ARCHIVO_CLAUSULAS_EN_LA_BASE = "la tabla clausulas_contrato del motor"
ARCHIVO_CONTRATOS_CONFIRMADOS = "la tabla contratos_share_confirmados del motor"

#: Los dos plazos que la entidad le pone al HUS, con el archivo que tiene cada número.
#: El reloj de F1 los toma de ahí mismo, para que no haya dos.
ARCHIVO_DE_CADA_PLAZO = {
    "radicar": "app/services/plazo_radicacion.py",
    "responder": "app/services/vencimiento_dinamico.py",
}

#: Los cinco campos de la tarjeta, en el orden del plan.
CAMPOS = (
    ("formato", "Formato"),
    ("soportes", "Soportes"),
    ("canal", "Canal"),
    ("plazo", "Plazo"),
    ("clausula", "Cláusula"),
)

_SIN_DATO = {
    "formato": "El motor no tiene escrito cómo se le entrega a esta entidad la respuesta ni la factura.",
    "soportes": "No está en los perfiles de radicación de facturas.",
    "canal": "No está en la ficha de entidades de Cartera.",
    "plazo": "",
    "clausula": "",
}

#: Dónde se busca a la entidad. Si ninguno la conoce, la ficha dice «sin ficha».
REGISTROS = (
    ARCHIVO_FICHA_DE_ENTIDADES,
    ARCHIVO_CORREO_DE_RESPUESTA,
    ARCHIVO_PERFILES_DE_LOTE,
    ARCHIVO_PERFILES_DE_RADICACION,
    ARCHIVO_MALLA,
    ARCHIVO_CLAUSULAS_EN_LA_BASE,
)

#: Con qué fecha se miró el contrato. No es la del servicio (P-45), y se dice.
_FECHA_EVALUADA = {
    "radicacion": "la fecha de radicación de la factura",
    "recepcion": "la fecha de recepción de la glosa",
    "hoy": "hoy",
}

#: Cuántas cláusulas se muestran; las demás se cuentan.
MAX_CLAUSULAS = 8

_RE_UN_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_RE_CODIGO_DGH = re.compile(r"^\s*([A-Za-z]\d{5,})\s*[-–:·]\s*(.+)$")

_PAQUETE = {"ZIP_FACTURA": "un .zip por factura", "CARPETA": "una carpeta por factura"}
_SERVICIOS = {
    "consultas": "consultas",
    "procedimientos": "procedimientos",
    "urgencias": "urgencias",
    "hospitalizacion": "hospitalización",
    "medicamentos": "medicamentos",
    "otrosServicios": "otros servicios",
    "recienNacidos": "recién nacidos",
}
_ROL_CONFIRMADO = {"contrato": "Contrato", "otrosi": "Otrosí", "tarifario": "Tarifario"}


def _renglon(texto: str, archivo: str, detalle: str = "") -> dict[str, str]:
    return {"texto": texto, "archivo": archivo, "detalle": detalle}


def _dia(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def _y(cosas: Iterable[str]) -> str:
    """«a», «a y b», «a, b y c»."""
    cosas = [c for c in cosas if c]
    if len(cosas) <= 1:
        return "".join(cosas)
    return ", ".join(cosas[:-1]) + " y " + cosas[-1]


def _sin_tildes(texto: str) -> str:
    """Mayúsculas, sin tildes y un solo espacio: `_norm` de
    `tools/radicar_facturacion.py`, que es el que busca en los perfiles."""
    s = (texto or "").strip().upper()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return " ".join(s.split())


@lru_cache(maxsize=1)
def _de_donde_la_ficha_de_entidades() -> str:
    """«de RADICAR_FACTURAS_ENTIDADES.xlsx, al 2026-11-04». Solo toma esas dos
    claves de arriba: el resto del archivo no se guarda aquí."""
    from app.services.radicacion_entidades import FICHA

    try:
        datos = json.loads(FICHA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    origen = str(datos.get("origen") or "").strip()
    al = str(datos.get("actualizado") or "").strip()
    return ", ".join(p for p in (f"de {origen}" if origen else "", f"al {al}" if al else "") if p)


@lru_cache(maxsize=1)
def _perfiles_de_radicacion() -> dict[str, Any]:
    try:
        return json.loads((_RAIZ / ARCHIVO_PERFILES_DE_RADICACION).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=1)
def _clausulas_de_la_semilla() -> frozenset[tuple[str, str]]:
    """(número, comienzo del texto) de las cláusulas que el motor siembra al
    arrancar, para decir de qué archivo salió cada una."""
    try:
        datos = json.loads((_RAIZ / ARCHIVO_CLAUSULAS_BASE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    return frozenset(
        (str(c.get("numero_clausula") or "").strip(), str(c.get("texto_literal") or "")[:80])
        for c in datos.get("clausulas") or []
    )


def _perfil_de_radicacion(nombres: list[str]) -> dict[str, Any] | None:
    """El perfil de radicación de la entidad, buscado como lo busca
    `tools/radicar_facturacion.resolver_entidad`: por el nombre o un alias y,
    entre los que caben, el más largo. Sin NIT: el archivo los trae vacíos a
    propósito (lo dice su `_meta`)."""
    entidades = _perfiles_de_radicacion().get("entidades") or []
    for nombre in nombres:
        m = _RE_CODIGO_DGH.match(nombre or "")
        buscado = _sin_tildes(m.group(2) if m else nombre)
        if not buscado:
            continue
        mejor: dict[str, Any] | None = None
        largo = -1
        for e in entidades:
            for alias in [e.get("nombre", ""), *(e.get("alias") or [])]:
                a = _sin_tildes(alias)
                if not a:
                    continue
                if a == buscado:
                    return e
                if (a in buscado or buscado in a) and len(a) > largo:
                    mejor, largo = e, len(a)
        if mejor is not None:
            return mejor
    return None


def _de_que_perfil(perfil_rad: dict[str, Any]) -> str:
    al = str((_perfiles_de_radicacion().get("_meta") or {}).get("actualizado") or "").strip()
    return f"perfil «{perfil_rad.get('nombre', '')}»" + (f", actualizado {al}" if al else "")


def _con_su_nombre(codigo: str) -> str:
    """«EPI (Epicrisis)»: el nombre del Anexo Técnico 2 de la Res. 2284 de 2023,
    como lo tiene el informe de radicación. Sin nombre, solo el código."""
    from app.services.informe_radicacion_y import CODIGOS_ANEXO_2, CONVENCIONES

    nombre = CODIGOS_ANEXO_2.get(codigo) or CONVENCIONES.get(codigo) or ""
    nombre = nombre.split(" (")[0].strip()
    return f"{codigo} ({nombre})" if nombre else codigo


def _canal(
    nombres: list[str], nit: str, cr: dict[str, Any] | None
) -> tuple[list[dict[str, str]], list[str], dict[str, Any]]:
    """Por dónde se contesta: `radicacion_entidades.canal_de`, el mismo de la
    ventana de «Marcar radicada». `cr` es el correo de respuesta de la entidad
    (`correo_de_respuesta`): si es el de la plantilla, sus direcciones mandan,
    porque las confirmó un correo enviado. Devuelve los renglones, los avisos y
    el canal."""
    from app.services.radicacion_entidades import _solo_la_direccion, canal_de

    c = canal_de(nombres[0], nit, nombres[1:], con_el_correo=False)
    de_la_plantilla = bool(cr and cr.get("origen") == "PLANTILLA" and cr.get("para"))
    renglones: list[dict[str, str]] = []
    avisos: list[str] = []
    ficha = c.get("ficha")
    de_la_ficha = ""
    if ficha:
        hallada = "por el NIT" if c.get("hallada_por") == "NIT" else "por el nombre"
        cuando = _de_donde_la_ficha_de_entidades()
        de_la_ficha = f"ficha «{ficha}», hallada {hallada}" + (f"; {cuando}" if cuando else "")
    modo = c.get("modo") or "SIN_DEFINIR"
    medio = str(c.get("medio") or "").strip()
    portal = str(c.get("portal_rpa") or "").replace("_", " ")
    # P-252: la plataforma no viene de la ficha cuando la ficha dice otro medio.
    del_portal_y_no_de_la_ficha = modo == "PORTAL" and "PLATAFORMA" not in medio
    # En «por correo», el único aviso de `canal_de` es el del FTP: la ficha se llama
    # «… - Por filezilla» o «… - FTP FILEZILLA» (`se_envia_por_ftp`). Si el correo es
    # el de la plantilla, manda el correo: FAMISANAR se llama así, y su correo lo
    # confirmó el que se envió el 06-11-2026.
    por_ftp = modo == "CORREO" and bool(c.get("aviso")) and not de_la_plantilla
    if modo == "ROBOT":
        renglones.append(
            _renglon(
                f"En el portal {portal}, con el robot del motor.",
                ARCHIVO_PORTALES,
                "los portales con robot",
            )
        )
    elif modo == "PERSONA":
        renglones.append(
            _renglon(
                f"En el portal {portal}: lo radica una persona, no el robot.",
                ARCHIVO_PORTALES,
                "los portales que piden a una persona",
            )
        )
    elif modo == "PORTAL":
        renglones.append(
            _renglon(
                "En la plataforma de la entidad" + (f" ({portal})" if portal else "") + ".",
                ARCHIVO_CANAL if del_portal_y_no_de_la_ficha else ARCHIVO_FICHA_DE_ENTIDADES,
                f"P-252; la ficha dice «{medio}»" if del_portal_y_no_de_la_ficha else de_la_ficha,
            )
        )
    elif por_ftp:
        renglones.append(
            _renglon(
                f"Por FTP, no por correo: la ficha se llama «{ficha}». El motor no le arma "
                "el correo.",
                ARCHIVO_CANAL,
                de_la_ficha,
            )
        )
    elif modo == "CORREO":
        renglones.append(_renglon("Por correo.", ARCHIVO_FICHA_DE_ENTIDADES, de_la_ficha))
    elif modo == "FISICO":
        renglones.append(_renglon("En físico.", ARCHIVO_FICHA_DE_ENTIDADES, de_la_ficha))
    elif ficha:
        renglones.append(
            _renglon(
                "La ficha no dice por dónde se contesta"
                + (f" (medio «{medio}»)." if medio else "."),
                ARCHIVO_FICHA_DE_ENTIDADES,
                de_la_ficha,
            )
        )
    direccion = str(c.get("direccion") or "")
    if modo == "CORREO" and de_la_plantilla and cr is not None:
        renglones.append(
            _renglon(
                "A: " + ", ".join(str(p) for p in cr["para"]) + ".",
                ARCHIVO_CORREO_DE_RESPUESTA,
                str(cr.get("fuente") or "").strip(),
            )
        )
    elif modo == "CORREO" and not por_ftp:
        correos = list(
            dict.fromkeys(
                m.lower().rstrip(".")
                for m in _RE_UN_CORREO.findall(f"{c.get('correo') or ''}\n{direccion}")
            )
        )
        if correos:
            renglones.append(
                _renglon("A: " + ", ".join(correos) + ".", ARCHIVO_FICHA_DE_ENTIDADES, de_la_ficha)
            )
    elif por_ftp:
        pass  # ni correos ni dirección: lo que se radica va por FTP
    elif modo == "FISICO":
        lugar = direccion.splitlines()[0].strip() if direccion.strip() else ""
        if lugar:
            renglones.append(
                _renglon(f"Dirección: {lugar[:160]}", ARCHIVO_FICHA_DE_ENTIDADES, de_la_ficha)
            )
    else:
        link = _solo_la_direccion(direccion)
        if link:
            renglones.append(
                _renglon(
                    f"Dirección: {link}",
                    ARCHIVO_CANAL if del_portal_y_no_de_la_ficha else ARCHIVO_FICHA_DE_ENTIDADES,
                    "P-252" if del_portal_y_no_de_la_ficha else de_la_ficha,
                )
            )
    if modo != "CORREO" and de_la_plantilla and cr is not None and cr.get("opcional"):
        renglones.append(
            _renglon(
                "Si la plataforma no deja responder, por correo a: "
                + ", ".join(str(p) for p in cr["para"])
                + ".",
                ARCHIVO_CORREO_DE_RESPUESTA,
                str(cr.get("fuente") or "").strip(),
            )
        )
    # El del FTP ya es el renglón del canal; el de la plantilla no lleva aviso.
    if c.get("aviso") and modo != "CORREO":
        avisos.append(str(c["aviso"]))
    if c.get("por_confirmar") and c.get("motivo"):
        avisos.append(str(c["motivo"]))
    return renglones, avisos, c


def _formato(
    nombres: list[str],
    cr: dict[str, Any] | None,
    canal: dict[str, Any],
    perfil_rad: dict[str, Any] | None,
) -> tuple[list[dict[str, str]], bool]:
    """Cómo se entrega: la respuesta (el correo de la plantilla o de la ficha, el
    perfil de lote o el robot que la escribe) y la factura (perfil de
    radicación). Devuelve también si algún registro de respuesta conoce a la
    entidad."""
    from app.services.radicacion_eps import PORTALES_QUE_ESCRIBEN_LA_RESPUESTA

    renglones: list[dict[str, str]] = []
    conoce = False
    if cr and str(cr.get("adjuntos") or "").strip():
        conoce = True
        cuando = (
            "Si la plataforma no deja responder, por correo: "
            if cr.get("opcional")
            else "La respuesta, por correo: "
        )
        if cr.get("origen") == "FICHA":
            renglones.append(
                _renglon(
                    cuando
                    + str(cr["adjuntos"]).strip()
                    + " Sin confirmar: ningún correo enviado lo ha confirmado.",
                    ARCHIVO_FICHA_DE_ENTIDADES,
                    str(cr.get("fuente") or "").strip(),
                )
            )
        else:
            renglones.append(
                _renglon(
                    cuando + str(cr["adjuntos"]).strip(),
                    ARCHIVO_CORREO_DE_RESPUESTA,
                    str(cr.get("fuente") or "").strip(),
                )
            )
    lotes = None
    for nombre in [*nombres, str(canal.get("portal_rpa") or "")]:
        lotes = _lotes_de(nombre) if nombre else None
        if lotes:
            break
    if lotes:
        conoce = True
        hoja = ""
        if lotes.get("hoja_por_defecto"):
            hoja = f" Lee la hoja «{lotes['hoja_por_defecto']}»."
        elif lotes.get("hoja_que_lee"):
            hoja = f" Lee la hoja {lotes['hoja_que_lee']}."
        renglones.append(
            _renglon(
                f"La respuesta, en lote: el robot {lotes['bot_que_carga']} carga en el portal "
                f"el Excel de la entidad.{hoja}",
                ARCHIVO_PERFILES_DE_LOTE,
                f"perfil «{lotes['pagador_del_perfil']}»",
            )
        )
    if canal.get("portal_rpa") in PORTALES_QUE_ESCRIBEN_LA_RESPUESTA:
        renglones.append(
            _renglon(
                "La respuesta, en el portal: el robot la escribe renglón por renglón, con el "
                "código, el texto, lo aceptado y el PDF.",
                ARCHIVO_PORTALES,
                "los portales donde el robot escribe la respuesta",
            )
        )
    if perfil_rad:
        datos = _perfiles_de_radicacion()
        nit_hus = str((datos.get("prestador") or {}).get("nit") or "").strip()
        paquete = perfil_rad.get("formato_paquete") or "CARPETA"
        nomenclatura = perfil_rad.get("nomenclatura") or "ADRES"
        nombre = f"TIPO_{nit_hus}_FACTURA" if nit_hus else "TIPO_NIT_FACTURA"
        if nomenclatura == "ADRES":
            como = f"cada soporte se llama {nombre}, con el NIT del HUS"
        elif nomenclatura == "DISPENSARIO_HUS_CORTO":
            como = (
                f"cada soporte se llama {nombre}, con la factura corta (HUS409621, sin los ceros)"
            )
        else:
            como = f"los soportes van con la nomenclatura «{nomenclatura}»"
        renglones.append(
            _renglon(
                f"La factura, para radicarla: {_PAQUETE.get(paquete, paquete)}; {como}.",
                ARCHIVO_PERFILES_DE_RADICACION,
                _de_que_perfil(perfil_rad) + "; lo usa tools/radicar_facturacion.py",
            )
        )
    return renglones, conoce


def _soportes(perfil_rad: dict[str, Any] | None) -> list[dict[str, str]]:
    """Los soportes de la factura, contados como los cuenta
    `tools/radicar_facturacion.py`: los obligatorios, sin el CUV si la entidad no
    lo pide, más los que esa entidad pide además; y los que se esperan según los
    servicios, que se recomiendan pero no frenan la radicación."""
    if not perfil_rad:
        return []
    datos = _perfiles_de_radicacion()
    sop = datos.get("soportes") or {}
    de_que = _de_que_perfil(perfil_rad)
    obligatorios = [str(x) for x in sop.get("base_obligatorios") or []]
    if not perfil_rad.get("cuv_obligatorio", True):
        obligatorios = [x for x in obligatorios if x != "CUV"]
    extra = [str(x) for x in perfil_rad.get("soportes_extra") or [] if x not in obligatorios]
    renglones = [
        _renglon(
            "Obligatorios para radicar la factura: "
            + _y(_con_su_nombre(x) for x in obligatorios + extra)
            + ".",
            ARCHIVO_PERFILES_DE_RADICACION,
            de_que,
        )
    ]
    if not perfil_rad.get("cuv_obligatorio", True):
        renglones.append(_renglon("No exige el CUV.", ARCHIVO_PERFILES_DE_RADICACION, de_que))
    por_codigo: dict[str, list[str]] = {}
    for servicio, codigos in (sop.get("por_servicio") or {}).items():
        for codigo in codigos or []:
            por_codigo.setdefault(str(codigo), []).append(_SERVICIOS.get(servicio, servicio))
    if por_codigo:
        renglones.append(
            _renglon(
                "Según los servicios (se recomiendan, no frenan): "
                + "; ".join(f"{_con_su_nombre(c)} en {_y(s)}" for c, s in por_codigo.items())
                + ".",
                ARCHIVO_PERFILES_DE_RADICACION,
                "los mismos para todas las entidades (Res. 2284 de 2023)",
            )
        )
    nota = str(sop.get("_nota_quirurgico") or "").strip()
    if nota:
        renglones.append(
            _renglon(nota, ARCHIVO_PERFILES_DE_RADICACION, "los mismos para todas las entidades")
        )
    return renglones


def _plazo() -> list[dict[str, str]]:
    """Los dos plazos que la entidad le pone al HUS, del reloj de F1. Son los
    mismos para todas las entidades: el motor no tiene uno propio de ninguna."""
    from app.services.motor_vencimientos import hitos

    return [
        _renglon(
            f"{h.nombre}: {h.dias_habiles} días hábiles desde {h.desde}. "
            "Es el mismo para todas las entidades.",
            ARCHIVO_DE_CADA_PLAZO[h.clave],
            h.fuente,
        )
        for h in hitos()
        if h.clave in ARCHIVO_DE_CADA_PLAZO
    ]


def _clausulas_cargadas(db: Any, nombres: list[str]) -> list[dict[str, str]]:
    """Las cláusulas del contrato que el motor tiene cargadas para la entidad,
    con el mismo nombre con que se las da a la IA (`eps_de_las_clausulas`). Dos
    consultas para las cláusulas y una para el PDF."""
    if db is None:
        return []
    from app.models.db import ClausulaContrato, ContratoRecord
    from app.services.citation_verifier import eps_de_las_clausulas

    guardadas = [r[0] for r in db.query(ClausulaContrato.eps).distinct().all() if r[0]]
    if not guardadas:
        return []
    por_mayuscula = {g.upper(): g for g in guardadas}
    clave = next(
        (
            por_mayuscula[e]
            for e in (eps_de_las_clausulas(n, guardadas).upper() for n in nombres if n)
            if e in por_mayuscula
        ),
        None,
    )
    if clave is None:
        return []
    filas = (
        db.query(ClausulaContrato)
        .filter(ClausulaContrato.eps == clave)
        .order_by(ClausulaContrato.tema, ClausulaContrato.id)
        .all()
    )
    pdf = db.query(ContratoRecord.pdf_path).filter(ContratoRecord.eps == clave).scalar()
    sembradas = _clausulas_de_la_semilla()
    renglones = []
    for f in filas[:MAX_CLAUSULAS]:
        numero = str(f.numero_clausula or "").strip()
        titulo = str(f.titulo or "").strip()
        texto = (
            f"Cláusula {numero or 'sin número'}"
            + (f": {titulo}" if titulo else "")
            + (f" (página {f.pagina})" if f.pagina else "")
            + "."
        )
        if (numero, str(f.texto_literal or "")[:80]) in sembradas:
            archivo, detalle = (
                ARCHIVO_CLAUSULAS_BASE,
                "las cláusulas literales que siembra el motor",
            )
        elif pdf:
            archivo, detalle = Path(pdf).name, "el PDF del contrato subido en «Contratos y tarifas»"
        else:
            archivo, detalle = ARCHIVO_CLAUSULAS_EN_LA_BASE, f"las de «{clave}»"
        renglones.append(_renglon(texto, archivo, detalle))
    if len(filas) > MAX_CLAUSULAS:
        renglones.append(
            _renglon(
                f"Y {len(filas) - MAX_CLAUSULAS} cláusulas más.",
                ARCHIVO_CLAUSULAS_EN_LA_BASE,
                f"las de «{clave}»",
            )
        )
    return renglones


def _confirmados(db: Any, pagador_de_la_malla: str) -> list[dict[str, str]]:
    """El contrato, el otrosí y el tarifario que coordinación confirmó en
    «Contratos y tarifas» (MG-13): el archivo de verdad en el servidor."""
    if db is None or not pagador_de_la_malla:
        return []
    from app.models.db import ContratoShareConfirmadoRecord as Confirmado
    from app.services.contratos_share import PAGADOR_EN_LA_MALLA

    # La pantalla de contratos guarda al Dispensario con su nombre largo; en la
    # malla se llama más corto (`PAGADOR_EN_LA_MALLA`).
    como_se_guarda = {pagador_de_la_malla} | {
        pantalla for pantalla, malla in PAGADOR_EN_LA_MALLA.items() if malla == pagador_de_la_malla
    }
    filas = (
        db.query(Confirmado.rol, Confirmado.nombre, Confirmado.ruta_relativa)
        .filter(Confirmado.pagador.in_(sorted(como_se_guarda)), Confirmado.activo == 1)
        .order_by(Confirmado.rol, Confirmado.id)
        .all()
    )
    return [
        _renglon(
            f"{_ROL_CONFIRMADO.get(rol, str(rol).capitalize())} confirmado por coordinación: "
            f"{nombre}.",
            str(ruta or nombre),
            f"{ARCHIVO_CONTRATOS_CONFIRMADOS} (MG-13)",
        )
        for rol, nombre, ruta in filas
    ]


def _clausula(
    db: Any, nombres: list[str], pagador_de_la_malla: str, dia: date, dia_es: str
) -> tuple[list[dict[str, str]], bool]:
    """El contrato de la malla que regía en la fecha, lo que confirmó
    coordinación y las cláusulas cargadas. Devuelve también si la malla o las
    cláusulas conocen a la entidad."""
    from app.services import malla_contractual as mc

    candidatos = [n for n in dict.fromkeys([pagador_de_la_malla, *nombres]) if n]
    contratos: list[Any] = []
    con_que = ""
    for nombre in candidatos:
        contratos = mc.contratos_de(nombre)
        if contratos:
            con_que = nombre
            break
    malla_del = f"malla de contratación del {_dia(mc.FECHA_MALLA)}"
    fecha_de = _FECHA_EVALUADA.get(dia_es, dia_es)
    renglones: list[dict[str, str]] = []
    canonico = ""
    if contratos:
        canonico = contratos[0].pagador
        vig = mc.vigente(con_que, dia)
        if vig is not None:
            canonico = vig.pagador
            if vig.hasta:
                vigencia = f"del {_dia(vig.desde)} al {_dia(vig.hasta)}"
            else:
                vigencia = f"desde el {_dia(vig.desde)}, sin fecha de fin"
            if vig.hasta_agotar_recurso:
                vigencia += ", o hasta agotar el recurso"
            numero = f"Contrato {vig.numero}" if vig.numero else "Contrato sin número en la malla"
            renglones.append(
                _renglon(
                    f"{numero}, {vig.nombre_malla}: {vigencia}.",
                    ARCHIVO_MALLA,
                    f"{malla_del}; el que regía el {_dia(dia)}, {fecha_de}"
                    + ("" if dia_es == "servicio" else " (no es la fecha del servicio, P-45)"),
                )
            )
            renglones.append(_renglon(f"Tarifa: {vig.tarifa_texto}.", ARCHIVO_MALLA, malla_del))
            if vig.exclusiones:
                renglones.append(
                    _renglon(
                        "Exclusiones: " + "; ".join(x.rstrip(".") for x in vig.exclusiones) + ".",
                        ARCHIVO_MALLA,
                        malla_del,
                    )
                )
            if vig.observacion:
                renglones.append(
                    _renglon(vig.observacion.rstrip(".") + ".", ARCHIVO_MALLA, malla_del)
                )
        else:
            renglones.append(
                _renglon(
                    f"La malla no trae un contrato vigente con esta entidad el {_dia(dia)} "
                    f"({fecha_de}).",
                    ARCHIVO_MALLA,
                    f"{malla_del}; con ella tiene {len(contratos)} contrato(s) en otras fechas",
                )
            )
    else:
        renglones.append(
            _renglon(
                "La malla de contratación no trae contratos con esta entidad.",
                ARCHIVO_MALLA,
                malla_del,
            )
        )
    renglones.extend(_confirmados(db, canonico))
    clausulas = _clausulas_cargadas(db, [*candidatos, canonico])
    renglones.extend(clausulas)
    return renglones, bool(contratos or clausulas)


def ficha(
    entidad: str,
    nit: str = "",
    otros_nombres: Iterable[str] = (),
    *,
    db: Any = None,
    pagador_de_la_malla: str = "",
    dia: date | None = None,
    dia_es: str = "hoy",
) -> dict[str, Any]:
    """Lo que exige la entidad: formato, soportes, canal, plazo y cláusula, cada
    renglón con el archivo de donde salió (F3 del plan único). Solo lee.

    `entidad` y `otros_nombres` son los nombres con que el motor conoce a la
    entidad (en la Bandeja: el que muestra la ficha, el de la glosa y el del
    tercero); `nit`, el del pagador. `pagador_de_la_malla` es el nombre con que
    el motor busca su contrato (el `eps` de la glosa, como el expediente), y
    `dia`, la fecha con que se mira: `dia_es` dice cuál es («radicacion»,
    «recepcion» u «hoy»).

    Si ningún registro conoce a la entidad, `con_ficha` es False y `sin_ficha`
    lo dice: ni tarjeta vacía ni error. Si un registro no se pudo leer, su campo
    lo dice y el error queda en el registro del motor."""
    nombres = [
        str(n).strip() for n in dict.fromkeys([entidad, *otros_nombres]) if str(n or "").strip()
    ]
    titulo = str(entidad or "").strip() or (nombres[0] if nombres else "")
    nit = re.sub(r"\D", "", str(nit or ""))[:9]
    dia = dia or date.today()
    filas: dict[str, list[dict[str, str]]] = {clave: [] for clave, _ in CAMPOS}
    fallas: dict[str, str] = {}
    avisos: list[str] = []
    conocen: set[str] = set()

    canal: dict[str, Any] = {}
    perfil_rad = None
    cr: dict[str, Any] | None = None
    if nombres:
        try:
            from app.services.radicacion_entidades import correo_de_respuesta

            cr = correo_de_respuesta(nombres, [nit] if nit else [])
        except Exception:
            logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer el correo de respuesta")
            fallas["formato"] = "la plantilla de correos"
        try:
            filas["canal"], avisos, canal = _canal(nombres, nit, cr)
            if canal.get("ficha") or canal.get("portal_rpa"):
                conocen.add(ARCHIVO_FICHA_DE_ENTIDADES)
        except Exception:
            logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer el canal")
            fallas["canal"] = "la ficha de entidades de Cartera"
        try:
            perfil_rad = _perfil_de_radicacion(nombres)
            if perfil_rad:
                conocen.add(ARCHIVO_PERFILES_DE_RADICACION)
        except Exception:
            logger.exception(
                f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer los perfiles de radicación"
            )
            fallas["soportes"] = "los perfiles de radicación"
        if "formato" not in fallas:
            try:
                filas["formato"], conoce_formato = _formato(nombres, cr, canal, perfil_rad)
                if conoce_formato:
                    conocen.add(ARCHIVO_CORREO_DE_RESPUESTA)
            except Exception:
                logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer el formato")
                fallas["formato"] = "la plantilla de correos y los perfiles de lote"
        if "soportes" not in fallas:
            try:
                filas["soportes"] = _soportes(perfil_rad)
            except Exception:
                logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer los soportes")
                fallas["soportes"] = "los perfiles de radicación"
        try:
            filas["clausula"], conoce_malla = _clausula(
                db, nombres, pagador_de_la_malla, dia, dia_es
            )
            if conoce_malla:
                conocen.add(ARCHIVO_MALLA)
        except Exception:
            logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer la malla")
            if db is not None:
                db.rollback()
            fallas["clausula"] = "la malla de contratación y las cláusulas cargadas"
    try:
        filas["plazo"] = _plazo()
    except Exception:
        logger.exception(f"[FICHA-PAGADOR] «{titulo}»: no se pudo leer los plazos")
        fallas["plazo"] = "los plazos del reloj"

    base = {"entidad": titulo, "nit": nit or None, "revisados": list(REGISTROS)}
    if not conocen:
        if fallas:
            texto = (
                f"No se pudo leer la ficha de «{titulo}»: falló la lectura de "
                f"{_y(dict.fromkeys(fallas.values()))}. El error quedó en el registro del motor."
            )
        else:
            texto = (
                f"Sin ficha: el motor no tiene a «{titulo or 'esta entidad'}» en ninguno de sus "
                "registros de entidades."
            )
        return {**base, "con_ficha": False, "sin_ficha": texto, "campos": [], "avisos": []}
    campos = []
    for clave, nombre in CAMPOS:
        sin_dato = None
        if clave in fallas:
            sin_dato = f"No se pudo leer {fallas[clave]}. El error quedó en el registro del motor."
        elif not filas[clave]:
            sin_dato = _SIN_DATO[clave] or "Sin dato."
        campos.append(
            {"clave": clave, "titulo": nombre, "renglones": filas[clave], "sin_dato": sin_dato}
        )
    return {**base, "con_ficha": True, "sin_ficha": None, "campos": campos, "avisos": avisos}
