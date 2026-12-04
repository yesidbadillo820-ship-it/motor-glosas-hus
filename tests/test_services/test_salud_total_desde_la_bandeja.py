"""Salud Total desde la Bandeja: el archivo de respuesta sale de lo contestado (PN-90).

Yesid, 30-11-2026: «la idea es que todo quede y que lo puedan hacer desde la bandeja».
A «¿Qué va en la casilla "Observación IPS" (500 letras)?» escogió «Versión corta
aparte»: «Para cada grupo, el motor arma un resumen de hasta 500 letras con lo
esencial: no acepta, por qué y la norma».

Con una factura y una notificación inventadas, del mismo formato de la del 30-11
(ningún nombre, documento ni cifra es de un paciente). Se comprueba:
  - la versión corta: la posición, la razón, la norma y la petición en 500 letras, sin
    la plata del grupo ni los datos de contacto, y sin nada que el escrito no diga;
  - cada registro de la notificación toma la respuesta de su grupo en la Bandeja,
    aunque el libro traiga el código de 6 letras y el valor pegado a la observación;
  - el registro en $ 0 sin renglón en el libro va con la respuesta de la pantalla de
    Salud Total;
  - lo que falta contestar, o no se sabe de cuál renglón es, deja la factura por fuera
    con el motivo: no se adivina;
  - el archivo: 12 columnas, en ANSI, con el nombre de siempre.
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import salud_total_desde_la_bandeja as st

FACTURA = "HUS0000990001"
ENTIDAD = "SALUD TOTAL EPS"

ESCRITO_TA = (
    "ESE HUS NO ACEPTA LA GLOSA TA2301 APLICADA POR CONCEPTO DE TARIFAS, INTERPUESTA POR LA "
    "ENTIDAD SALUD TOTAL EPS, POR VALOR OBJETADO DE $ 38.315. LA OBJECIÓN NO SE AJUSTA AL "
    "MARCO CONTRACTUAL NI NORMATIVO POR LAS SIGUIENTES RAZONES: EN PRIMER LUGAR, NO EXISTE "
    "CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA DISTINTA. LA "
    "FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA. EN SEGUNDO LUGAR, NO ES ADMISIBLE APLICAR "
    "DESCUENTOS UNILATERALES SIN SOPORTE CONTRACTUAL. EN TERCER LUGAR, LA GLOSA CARECE DE "
    "EVIDENCIA DE UNA TARIFA DISTINTA QUE JUSTIFIQUE LA REDUCCIÓN APLICADA. DE CONFORMIDAD "
    "CON LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD (MANUAL TARIFARIO SOAT 2026 "
    "INDEXADO A UVB — VALOR UVB 2026: $12.110) Y EL DECRETO 780 DE 2016, EL MANUAL TARIFARIO "
    "SOAT RIGE SUPLETORIAMENTE A FALTA DE CONTRATO. EN ESE ORDEN DE IDEAS, SE SOLICITA "
    "RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR "
    "FACTURADO CONFORME AL MANUAL TARIFARIO SOAT. DE PERSISTIR LA OBJECIÓN, SE INVITA A MESA "
    "DE CONCILIACIÓN DE AUDITORÍA (ART. 23 DEC. 4747/2007). COMUNICACIONES: "
    "CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO."
)
ESCRITO_SO = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, INTERPUESTA POR SALUD TOTAL EPS, POR "
    "VALOR OBJETADO DE $ 59.800, RESPECTO DE LA FACTURA HUS0000990001. LA ENTIDAD SOLICITA LA "
    "FACTURA TOPE SOAT, PERO EL ARTÍCULO 617 DEL ESTATUTO TRIBUTARIO EXIGE LOS REQUISITOS DE "
    "LA FACTURA DE VENTA, Y LA FACTURA ELECTRÓNICA RADICADA LOS CUMPLE. LA RESOLUCIÓN 2284 DE "
    "2023 NO EXIGE UNA FACTURA TOPE SOAT COMO SOPORTE DE LA CUENTA. LOS $ 59.800 OBJETADOS "
    "CORRESPONDEN A SERVICIOS EFECTIVAMENTE PRESTADOS. POR LO EXPUESTO, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
OBS_SO = (
    "Se solicita factura tope soat ya que al verificarla no cumple con estandares "
    "establecidos en el articulo 617 del Estatuto Tributario"
)
DESC_TA23 = (
    "Los cargos por otros procedimientos no quirurgicos que vienen relacionados o "
    "justificados en los soportes de cobro presentan diferencias con los valores pactados"
)


def _html(escrito: str) -> str:
    return f'<div style="font-size:12px;line-height:1.9;color:#111;">{escrito}</div>'


# ── La versión corta ─────────────────────────────────────────────────────


def test_la_version_corta_del_texto_fijo_de_tarifas():
    corta = st.version_corta(_html(ESCRITO_TA), valores_del_grupo=[38315])
    assert len(corta) <= 500
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA TA2301 APLICADA POR CONCEPTO DE TARIFAS")
    assert "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES" in corta  # por qué
    # La oración de la norma no cabe: van sus citas, copiadas del escrito.
    assert "NORMA: CIRCULAR EXTERNA 047 DE 2025; DECRETO 780 DE 2016." in corta
    assert corta.endswith("SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA.")
    assert "38.315" not in corta  # la plata va en su columna
    assert "@" not in corta and "COMUNICACIONES" not in corta


def test_la_version_corta_quita_la_plata_del_grupo():
    """Cada registro lleva su valor; la cifra del grupo, pegada a cada uno, diría otra cosa."""
    corta = st.version_corta(_html(ESCRITO_SO), valores_del_grupo=[59800, 47800, 12000])
    assert "59.800" not in corta
    assert "LOS OBJETADOS" not in corta  # la oración de la plata del grupo sale entera
    assert "ARTÍCULO 617 DEL ESTATUTO TRIBUTARIO" in corta
    assert "RESOLUCIÓN 2284 DE 2023" in corta
    assert corta.endswith("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")
    assert "POR LO EXPUESTO" not in corta


def test_la_version_corta_no_inventa():
    """Cada oración de la versión corta está en el escrito (salvo «NORMA: …», que copia
    sus citas)."""
    corta = st.version_corta(_html(ESCRITO_TA), valores_del_grupo=[38315])
    for oracion in corta.split(". "):
        oracion = oracion.strip().rstrip(".")
        if oracion.startswith("NORMA:"):
            for cita in oracion[len("NORMA: ") :].split("; "):
                assert cita in ESCRITO_TA
            continue
        assert oracion in ESCRITO_TA.replace(", POR VALOR OBJETADO DE $ 38.315", ""), oracion


def test_sin_escrito_no_hay_version_corta():
    assert st.version_corta("") == ""
    assert st.version_corta(None) == ""


def test_una_posicion_mas_larga_que_la_casilla_se_corta_en_una_coma():
    larga = "ESE HUS NO ACEPTA LA GLOSA SO0101, " + ", ".join(["POR UNA RAZÓN MUY LARGA"] * 40)
    corta = st.version_corta(_html(larga + "."))
    assert 0 < len(corta) <= 500
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA SO0101") and corta.endswith(".")


# ── Lo facturado no es la plata del grupo, y la petición no se pierde (03-12-2026) ──
#
# Visto el 30-11-2026 con la HUS0000566818 y la HUS0000568783: la versión corta de 7
# grupos se escribió a mano, porque la del motor dejaba «FACTURADA POR.» y «CO0601 POR.»,
# sacaba la razón principal y, en el SO3601, se cortaba sin la petición. Los escritos de
# aquí son inventados con esa misma forma: los de verdad están en la base del PC.

ESCRITO_GLOSA_TOTAL = (
    "ESE HUS NO ACEPTA LA GLOSA CO0601 POR $ 72.900, INTERPUESTA POR SALUD TOTAL EPS. LA "
    "CONSULTA DE URGENCIAS POR MEDICINA GENERAL FUE FACTURADA POR $ 72.900, QUE ES LA TARIFA "
    "DEL MANUAL TARIFARIO INSTITUCIONAL DEL HUS VIGENTE EN LA FECHA DE LA ATENCIÓN. LA ENTIDAD "
    "NO APORTA CONTRATO NI ACUERDO DE TARIFAS QUE PERMITA RECONOCER UN VALOR MENOR. CONFORME "
    "AL ARTÍCULO 57 DE LA LEY 1438 DE 2011, LA GLOSA DEBE ESTAR DEBIDAMENTE SUSTENTADA. POR LO "
    "EXPUESTO, SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
# Una preposición, o «la suma de», pegada a un punto o a una coma: la frase coja.
_COJA = re.compile(r"\b(?:POR|DE|EN|CON|A|LA\s+SUMA\s+DE|VALOR\s+DE)\s*[.,;]")


def test_lo_facturado_se_queda_aunque_sea_igual_a_lo_objetado():
    """Glosa total: se objetó todo lo facturado, y las dos cifras son la misma."""
    corta = st.version_corta(_html(ESCRITO_GLOSA_TOTAL), valores_del_grupo=[72900, 72900])
    assert len(corta) <= 500
    # La plata de la glosa sale, con su «POR»; la coma se queda.
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA CO0601, INTERPUESTA POR SALUD TOTAL EPS.")
    # La razón principal —por cuánto se facturó y por qué— va entera, con su cifra.
    assert "FUE FACTURADA POR $ 72.900, QUE ES LA TARIFA DEL MANUAL TARIFARIO" in corta
    assert corta.endswith("SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.")
    assert not _COJA.search(corta), corta


@pytest.mark.parametrize(
    "posicion, queda",
    [
        (
            "ESE HUS NO ACEPTA LA GLOSA TA2301 INTERPUESTA POR SALUD TOTAL EPS SOBRE LA "
            "RADIOGRAFÍA DE TÓRAX, FACTURADA POR $ 62.200.",
            "RADIOGRAFÍA DE TÓRAX, FACTURADA POR $ 62.200.",
        ),
        (
            "ESE HUS NO ACEPTA LA GLOSA TA2301 SOBRE LA RADIOGRAFÍA DE TÓRAX, QUE SE FACTURÓ EN "
            "$ 62.200.",
            "QUE SE FACTURÓ EN $ 62.200.",
        ),
        (
            "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, POR LA SUMA DE $ 62.200.",
            "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES.",
        ),
        (
            "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES EN CUANTÍA DE $ 62.200, INTERPUESTA "
            "POR SALUD TOTAL EPS.",
            "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, INTERPUESTA POR SALUD TOTAL EPS.",
        ),
        (
            "ESE HUS NO ACEPTA LA GLOSA DE $ 62.200 INTERPUESTA POR SALUD TOTAL EPS.",
            "ESE HUS NO ACEPTA LA GLOSA INTERPUESTA POR SALUD TOTAL EPS.",
        ),
    ],
)
def test_la_posicion_no_queda_coja(posicion, queda):
    escrito = (
        f"{posicion} EL VALOR ES EL DEL MANUAL DEL HUS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    corta = st.version_corta(_html(escrito), valores_del_grupo=[62200])
    assert queda in corta, corta
    assert not _COJA.search(corta), corta


def test_en_un_grupo_de_varios_renglones_lo_objetado_sigue_saliendo():
    """La cifra del grupo, pegada a cada registro, diría otra cosa: esa no cambia."""
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA TA2301 POR TARIFAS, INTERPUESTA POR SALUD TOTAL EPS, POR "
        "VALOR OBJETADO DE $ 143.400. CADA CONSULTA FUE FACTURADA POR $ 47.800, CONFORME AL "
        "MANUAL TARIFARIO DEL HUS. LA ENTIDAD OBJETA $ 47.800 EN CADA UNA SIN DECIR QUÉ TARIFA "
        "APLICA. LOS $ 143.400 GLOSADOS CORRESPONDEN A SERVICIOS PRESTADOS. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )
    corta = st.version_corta(_html(escrito), valores_del_grupo=[143400, 47800, 47800, 47800])
    assert corta == (
        "ESE HUS NO ACEPTA LA GLOSA TA2301 POR TARIFAS, INTERPUESTA POR SALUD TOTAL EPS. CADA "
        "CONSULTA FUE FACTURADA POR $ 47.800, CONFORME AL MANUAL TARIFARIO DEL HUS. SE SOLICITA "
        "EL LEVANTAMIENTO DE LA GLOSA."
    )


def test_el_concepto_de_la_glosa_no_hace_de_la_cifra_lo_facturado():
    """«GLOSA POR FACTURACIÓN» y «POR TARIFAS» nombran la causal: la cifra es la objetada."""
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201 POR FACTURACIÓN POR $ 62.200. EL SERVICIO SE PRESTÓ. "
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    corta = st.version_corta(_html(escrito), valores_del_grupo=[62200])
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA FA0201 POR FACTURACIÓN.")
    assert "62.200" not in corta


RAZON_LARGA = (
    "LA ENTIDAD SOLICITA UNA FACTURA TOPE SOAT QUE NINGUNA NORMA EXIGE COMO SOPORTE DE LA "
    "CUENTA, PUES LA FACTURA ELECTRÓNICA DE VENTA RADICADA CON SUS ANEXOS CONTIENE TODOS LOS "
    "DATOS DEL SERVICIO PRESTADO Y DEL COBRO."
)
NORMA = "CONFORME A LA RESOLUCIÓN 2284 DE 2023, LOS SOPORTES DE LA CUENTA SON LOS ALLÍ SEÑALADOS."
PETICION = (
    "POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO DE LOS SERVICIOS."
)
PETICION_CORTA = "SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."


def test_la_peticion_tiene_su_lugar_aunque_el_escrito_sea_largo():
    """Antes entraban la posición, la razón y la norma entera, y la petición no cabía."""
    posicion = (
        "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, INTERPUESTA POR SALUD TOTAL EPS, RESPECTO "
        "DE LA FACTURA HUS0000990001 Y DE LOS SERVICIOS DE URGENCIAS PRESTADOS AL PACIENTE EN EL "
        "MES DE OCTUBRE."
    )
    # Lo que pasaba: las tres primeras caben justas, y con ellas ya no cabe ni la corta.
    las_tres = len(posicion) + 1 + len(RAZON_LARGA) + 1 + len(NORMA)
    assert las_tres <= 500 < las_tres + 1 + len(PETICION_CORTA)
    corta = st.version_corta(
        _html(" ".join([posicion, RAZON_LARGA, NORMA, PETICION])), valores_del_grupo=[47800]
    )
    assert len(corta) <= 500
    assert corta.startswith(posicion) and RAZON_LARGA in corta
    assert "NORMA: RESOLUCIÓN 2284 DE 2023." in corta  # la norma, en su forma corta
    assert corta.endswith(PETICION_CORTA)


def test_una_posicion_mas_larga_que_la_casilla_deja_lugar_a_la_peticion():
    posicion = (
        "ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, INTERPUESTA POR SALUD TOTAL EPS, "
        + ", ".join(["PORQUE LA FACTURA ELECTRÓNICA RADICADA CUMPLE LOS REQUISITOS DE LEY"] * 9)
        + "."
    )
    assert len(posicion) > 500
    corta = st.version_corta(_html(f"{posicion} {RAZON_LARGA} {PETICION}"))
    assert len(corta) <= 500
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA SO3601 POR SOPORTES, INTERPUESTA POR")
    # La posición, cortada en una coma, y detrás la petición (entera si alcanza).
    assert "REQUISITOS DE LEY. SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA" in corta
    assert corta.endswith(".")


def test_la_posicion_va_siempre_aunque_no_quepa_entera():
    """Sin petición: antes, si la posición no cabía, salían las demás oraciones sin ella."""
    posicion = (
        "ESE HUS NO ACEPTA LA GLOSA SO3601, "
        + ", ".join(["PORQUE LA FACTURA ELECTRÓNICA RADICADA CUMPLE LOS REQUISITOS DE LEY"] * 9)
        + "."
    )
    corta = st.version_corta(_html(f"{posicion} LA ENTIDAD NO DICE QUÉ REQUISITO FALTA."))
    assert 0 < len(corta) <= 500
    assert corta.startswith("ESE HUS NO ACEPTA LA GLOSA SO3601, PORQUE")


def test_con_el_arreglo_sigue_sin_inventar():
    corta = st.version_corta(_html(ESCRITO_GLOSA_TOTAL), valores_del_grupo=[72900, 72900])
    sin_la_plata = ESCRITO_GLOSA_TOTAL.replace("CO0601 POR $ 72.900,", "CO0601,").replace(
        "POR LO EXPUESTO, ", ""
    )
    for oracion in corta.split(". "):
        assert oracion.strip().rstrip(".") in sin_la_plata, oracion


# ── La notificación contra la Bandeja ────────────────────────────────────

CABECERA = (
    "FechaRad_|NumeroRad_|PrefijoFac_|NumeroFac_|Numreg|NumeroDocAfl_|NombreComplAfl|Nap|"
    "NombreServicio|ValorTotalServ|CantidadFac|ValorUnitario|ValorGlosaFinal|"
    "ValorGlosaTotalxServ|DescripcionMotivo|Observaciones|CodMotvGlosaGeneral|"
    "MotvGlosaGeneral|CodMotvGlosaEspc|MotvGlosaEspc|DescripcionDevolucion|CausalDevolucion|"
    "MotivoDevolucion|ValorBrutoFactura|"
)


def _registro(
    numreg: str,
    servicio: str,
    valor: str,
    cod: str,
    observacion: str = "",
    descripcion: str = "",
    numero: str = "990001",
) -> str:
    return "|".join(
        [
            "10/15/2026 9:35:00 PM",
            "350000000000001",
            "HUS",
            numero,
            numreg,
            "0000000001",
            "PACIENTE DE PRUEBA",
            "0",
            servicio,
            valor,
            "1",
            valor,
            valor,
            valor,
            descripcion,
            observacion,
            cod[:2],
            "Motivo general",
            cod,
            "Motivo específico",
            "",
            "",
            "",
            "1000000.00",
        ]
    )


def _notificacion(*renglones: str) -> bytes:
    return ("\r\n".join([CABECERA, *renglones]) + "\r\n").encode("latin-1")


NOTIFICACION = _notificacion(
    _registro("100000001", "CONSULTA DE PRUEBA", "47800.00", "SO36", OBS_SO),
    _registro("100000002", "RADIOGRAFIA DE PRUEBA", "12000.00", "SO36", OBS_SO),
    _registro("100000003", "PROCEDIMIENTO DE PRUEBA", "38315.00", "TA23", "", DESC_TA23),
    _registro("100000004", "DISPOSITIVO DE PRUEBA", "0.00", "TA06", "", "Dispositivos"),
)


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _libro(db, factura: str = FACTURA) -> GlosaRecord:
    g = GlosaRecord(
        eps=ENTIDAD,
        factura=factura,
        codigo_glosa="SO3601",
        valor_objetado=98115.0,
        etapa="INICIAL",
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        texto_glosa_original="",
        creado_en=datetime(2026, 11, 20, 9, 0),
    )
    db.add(g)
    db.commit()
    return g


def _renglon(
    db,
    libro,
    codigo: str,
    observacion: str,
    valor: float,
    servicio: str,
    escrito: str | None,
    codigo_re: str = "RE9901",
    aceptado: float = 0.0,
) -> ConceptoGlosaRecord:
    """Un renglón del libro como lo deja el DGH («SO3601 <observación>$<valor>») y, si
    tiene escrito, su respuesta como la deja «Analizar todos»."""
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=libro.factura,
        codigo_glosa=codigo,
        valor_objetado=valor,
        observacion_eps=f"{codigo} {observacion}${int(valor)}",
        cups_descripcion=servicio,
    )
    if escrito:
        c.dictamen_html = _html(escrito)
        c.respondido_en = datetime(2026, 11, 28, 10, 0)
    db.add(c)
    db.commit()
    if escrito:
        db.add(
            GlosaRecord(
                eps=ENTIDAD,
                factura=libro.factura,
                codigo_glosa=codigo,
                valor_objetado=valor,
                valor_aceptado=aceptado,
                etapa="INICIAL",
                estado="DUPLICADA_OCULTA",
                responde_concepto_id=c.id,
                codigo_respuesta=codigo_re,
                dictamen=_html(escrito),
            )
        )
        db.commit()
    return c


def _la_factura_contestada(db, *, ta: str | None = ESCRITO_TA):
    libro = _libro(db)
    _renglon(db, libro, "SO3601", OBS_SO, 47800.0, "890201 CONSULTA", ESCRITO_SO)
    _renglon(db, libro, "SO3601", OBS_SO, 12000.0, "871121 RADIOGRAFIA", ESCRITO_SO)
    _renglon(db, libro, "TA2301", DESC_TA23, 38315.0, "8901 PROCEDIMIENTO", ta, "RE9602")
    return libro


def test_cada_registro_con_la_respuesta_de_su_grupo(db):
    libro = _la_factura_contestada(db)
    salida = st.armar(db, NOTIFICACION)
    (factura,) = salida["facturas"]
    assert factura["glosa_id"] == libro.id and factura["incluida"], factura
    assert (factura["registros"], factura["de_la_bandeja"], factura["en_cero_fuera"]) == (4, 3, 1)
    assert factura["en_cero_con_plantilla"] == 0 and not factura["solo_en_cero"]
    por_registro = {r["NUMREG"]: r for r in salida["respuestas"]}
    so = por_registro["100000001"]
    assert so["Codigo_Respuesta_a_glosas"] == "RE9901"
    assert so["ValorGlosaTotalxServ"] == 47800.0 and so["ValorAceptadoIPS"] == 0.0
    assert so["Observacion_IPS"] == st.version_corta(
        _html(ESCRITO_SO), valores_del_grupo=[59800.0, 47800.0, 12000.0]
    )
    assert so["ConceptoRespuesta"].startswith("El prestador de servicios de salud")
    assert por_registro["100000002"]["Observacion_IPS"] == so["Observacion_IPS"]
    # La TA23 no trae observación: se encuentra por el texto del motivo.
    ta = por_registro["100000003"]
    assert ta["Codigo_Respuesta_a_glosas"] == "RE9602"
    assert ta["Observacion_IPS"].startswith("ESE HUS NO ACEPTA LA GLOSA TA2301")
    # PN-94 (Yesid, 30-11-2026): «CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR PORQUE
    # QUIERE DECIR QUE ESE ITEM NO SE GLOSO». La de $ 0 no va en el archivo.
    assert "100000004" not in por_registro and len(salida["respuestas"]) == 3


def test_la_factura_con_todo_en_cero_no_va(db):
    """PN-94: si todos sus registros vienen en $ 0, no hay glosa que contestar."""
    _la_factura_contestada(db)
    solo_cero = _notificacion(
        _registro("100000009", "DISPOSITIVO DE PRUEBA", "0.00", "TA06", "", "Dispositivos")
    )
    salida = st.armar(db, solo_cero)
    (factura,) = salida["facturas"]
    assert factura["solo_en_cero"] and factura["en_cero_fuera"] == 1
    assert not factura["completa"] and not factura["incluida"]
    assert salida["respuestas"] == []


def test_el_archivo_que_va_a_salud_total(db):
    _la_factura_contestada(db)
    salida = st.armar(db, NOTIFICACION)
    archivo = st.el_archivo(salida["respuestas"])
    texto = archivo.decode("cp1252")
    renglones = texto.split("\n")
    assert renglones[0].startswith("NumeroRad|PrefijoFac|NumeroFac|NUMREG")
    assert len(renglones) == 4  # el encabezado y los 3 con plata: el de $ 0 no va (PN-94)
    assert all(len(r.split("|")) == 12 for r in renglones)
    assert all(len(r.split("|")[11]) <= 500 for r in renglones[1:])
    assert "100000003" in texto and "100000004" not in texto


def test_un_escrito_no_listo_no_va_en_el_archivo(db):
    """PN-92 (30-11-2026): todo contestado, pero el escrito quedó NO LISTO PARA RADICAR
    (la HUS0000570465 de SANITAS ese día). La factura no va, y el motivo lo dice. Es la
    misma regla del envío por correo y del robot."""
    import json

    from app.services import respuesta_del_concepto as rdc
    from app.services import veredicto_guardado as vg

    libro = _la_factura_contestada(db)
    for copia in db.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id.isnot(None)):
        copia.veredicto_radicar = vg.NO_LISTO
        copia.veredicto_motivos = json.dumps(["Afirma lo que dice un documento que no se aportó"])
        copia.veredicto_huella = vg.huella(copia.dictamen)
    db.commit()
    rdc.poner_al_dia(db, libro)
    db.commit()
    salida = st.armar(db, NOTIFICACION)
    (factura,) = salida["facturas"]
    assert not factura["completa"] and not factura["incluida"] and salida["respuestas"] == []
    assert factura["problemas"][0]["motivo"].startswith("el escrito está NO LISTO PARA RADICAR")


def test_un_grupo_sin_contestar_deja_la_factura_por_fuera(db):
    _la_factura_contestada(db, ta=None)
    salida = st.armar(db, NOTIFICACION)
    (factura,) = salida["facturas"]
    assert not factura["completa"] and not factura["incluida"]
    assert [p["numreg"] for p in factura["problemas"]] == ["100000003"]
    assert "no tiene respuesta" in factura["problemas"][0]["motivo"]
    assert salida["respuestas"] == []


def test_dos_respuestas_distintas_no_se_adivina(db):
    libro = _libro(db)
    otro = ESCRITO_SO.replace("ESE HUS NO ACEPTA", "ESE HUS NO ACEPTA, POR OTRA RAZÓN,")
    _renglon(db, libro, "SO3601", OBS_SO, 30000.0, "890201 CONSULTA", ESCRITO_SO)
    _renglon(db, libro, "SO3601", OBS_SO, 29800.0, "871121 RADIOGRAFIA", otro, "RE9602")
    salida = st.armar(
        db,
        _notificacion(
            _registro("100000001", "CONSULTA DE PRUEBA", "47800.00", "SO36", OBS_SO),
            _registro("100000002", "OTRA DE PRUEBA", "30000.00", "SO36", OBS_SO),
        ),
    )
    (factura,) = salida["facturas"]
    # El de $ 30.000 se decide por el valor; el de $ 47.800, no.
    assert [p["numreg"] for p in factura["problemas"]] == ["100000001"]
    assert "respuestas distintas" in factura["problemas"][0]["motivo"]
    assert not factura["incluida"]


def test_si_el_grupo_acepta_todo_el_registro_acepta_su_valor(db):
    libro = _libro(db)
    acepta = "LA ESE HUS ACEPTA LA GLOSA SO3601 POR SOPORTES. SE ACEPTA EL VALOR OBJETADO."
    _renglon(db, libro, "SO3601", OBS_SO, 47800.0, "890201 CONSULTA", acepta, "RE9702", 47800.0)
    _renglon(db, libro, "SO3601", OBS_SO, 12000.0, "871121 RADIOGRAFIA", acepta, "RE9702", 12000.0)
    salida = st.armar(
        db,
        _notificacion(
            _registro("100000001", "CONSULTA DE PRUEBA", "47800.00", "SO36", OBS_SO),
            _registro("100000002", "RADIOGRAFIA DE PRUEBA", "12000.00", "SO36", OBS_SO),
        ),
    )
    assert [r["ValorAceptadoIPS"] for r in salida["respuestas"]] == [47800.0, 12000.0]
    assert {r["Codigo_Respuesta_a_glosas"] for r in salida["respuestas"]} == {"RE9702"}


def test_la_factura_que_no_esta_en_la_bandeja(db):
    _la_factura_contestada(db)
    salida = st.armar(
        db,
        _notificacion(
            *NOTIFICACION.decode("latin-1").strip().split("\r\n")[1:],
            _registro("100000009", "OTRA", "5000.00", "SO36", OBS_SO, numero="990002"),
        ),
    )
    por_numero = {f["numero"]: f for f in salida["facturas"]}
    assert por_numero["990001"]["incluida"]
    otra = por_numero["990002"]
    assert not otra["incluida"] and otra["glosa_id"] is None
    assert otra["problemas"][0]["motivo"] == "la factura no está en la Bandeja"
    assert {r["NumeroFac"] for r in salida["respuestas"]} == {"990001"}


def test_solo_las_facturas_escogidas(db):
    _la_factura_contestada(db)
    salida = st.armar(db, NOTIFICACION, facturas=["HUS0000990009"])
    (factura,) = salida["facturas"]
    assert factura["completa"] and not factura["incluida"]
    assert salida["respuestas"] == []


def test_la_glosa_de_otra_entidad_no_es_de_salud_total(db):
    libro = _la_factura_contestada(db)
    libro.eps = "FAMISANAR EPS"
    db.commit()
    (factura,) = st.armar(db, NOTIFICACION)["facturas"]
    assert factura["glosa_id"] is None and not factura["incluida"]


def test_el_nombre_del_archivo():
    dia = datetime(2026, 11, 30, 10, 0)
    assert st.nombre_del_archivo(hoy=dia) == "RTAGLOSA_900006037_30112026_1.txt"
    assert st.nombre_del_archivo(True, hoy=dia) == "RTAGLOSA_900006037_30112026_2.txt"


def test_la_notificacion_trae_la_observacion():
    from app.services.salud_total_service import leer_notificacion_dict

    glosas, avisos = leer_notificacion_dict(NOTIFICACION)
    assert avisos == []
    assert glosas[0]["Observaciones"] == OBS_SO
    assert glosas[2]["Observaciones"] == "" and glosas[2]["DescripcionMotivo"] == DESC_TA23


# ── La ruta de la ventana ────────────────────────────────────────────────


@pytest.fixture()
def como(db):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    quien = {"u": None}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: quien["u"]

    def _como(usuario):
        quien["u"] = usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


def _usuario(rol: str = "COORDINADOR", correo: str = "coordinacion@hus.test"):
    from app.models.db import UsuarioRecord

    return UsuarioRecord(id=7, email=correo, rol=rol, activo=1, nombre="Prueba")


def _subir(cliente, glosa_id: int, contenido: bytes = NOTIFICACION, **params):
    url = f"/glosas/{glosa_id}/salud-total/archivo"
    if params.get("descargar"):
        url += "?descargar=1"
    return cliente.post(url, files={"notificacion": ("Detalle.txt", contenido, "text/plain")})


def test_la_ruta_revisa_y_baja_el_archivo(db, como):
    libro = _la_factura_contestada(db)
    c = como(_usuario())
    r = _subir(c, libro.id)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["trae_esta_factura"] and d["registros"] == 3
    assert d["nombre"].startswith("RTAGLOSA_900006037_") and d["nombre"].endswith("_1.txt")
    assert d["facturas"][0]["incluida"]
    baja = _subir(c, libro.id, descargar=True)
    assert baja.status_code == 200, baja.text
    assert "RTAGLOSA_900006037_" in baja.headers["content-disposition"]
    assert baja.headers["x-registros"] == "3"
    assert baja.content.decode("cp1252").startswith("NumeroRad|PrefijoFac|NumeroFac|NUMREG")


def test_sin_nada_completo_no_baja_nada(db, como):
    libro = _la_factura_contestada(db, ta=None)
    r = _subir(como(_usuario()), libro.id, descargar=True)
    assert r.status_code == 409
    assert "Ninguna factura" in r.text


def test_una_glosa_de_otra_entidad_no_tiene_archivo_de_salud_total(db, como):
    libro = _la_factura_contestada(db)
    libro.eps = "FAMISANAR EPS"
    db.commit()
    r = _subir(como(_usuario()), libro.id)
    assert r.status_code == 400


def test_el_gestor_no_arma_la_factura_de_otro(db, como):
    """PN-65: la glosa de otro gestor ni se abre; y en la notificación, la factura que no
    es suya no va en el archivo."""
    libro = _la_factura_contestada(db)
    libro.auditor_email = "otra@hus.test"
    db.commit()
    r = _subir(como(_usuario("AUDITOR", "gestor@hus.test")), libro.id)
    assert r.status_code == 403
    salida = st.armar(db, NOTIFICACION, usuario=_usuario("AUDITOR", "gestor@hus.test"))
    (factura,) = salida["facturas"]
    assert not factura["incluida"]
    assert factura["problemas"][0]["motivo"] == "la factura está asignada a otro gestor"


def test_la_ventana_sabe_que_es_salud_total(db):
    from app.services.bandeja_glosas import canal_para_la_ventana

    libro = _la_factura_contestada(db)
    canal = canal_para_la_ventana(db, libro, None)
    assert canal["salud_total"] is True
    assert "RTAGLOSA" in canal["texto"] and "RESPUESTA_GLOSA" in canal["texto"]
