"""Una defensa total que cuenta el kardex por partes no es una aceptación parcial
(décima revisión en contra, 20-10-2026).

La partición por dosis del 01-09 (`_particion_por_dosis`) tomaba la PRIMERA
cifra «N DOSIS … ADMINISTRADAS/APLICADAS/REGISTRADAS» del escrito de la IA.
Cuando la IA defiende el 100 % y desglosa el kardex —por día («3 DOSIS
ADMINISTRADAS POR DÍA DURANTE 6 DÍAS, PARA UN TOTAL DE 18»), por servicio («2
DOSIS APLICADAS EN URGENCIAS Y 16 EN HOSPITALIZACIÓN») o por la posología («1
DOSIS DE 40 MG ADMINISTRADA CADA 24 HORAS»)—, esa primera cifra es un pedazo, y
el motor la tomaba por el total probado. El papel salía «SE DEMUESTRAN 3 DOSIS …
ACEPTA PARCIALMENTE LA GLOSA POR 15 DOSIS NO SOPORTADAS, EQUIVALENTES A
$1.650.000» con RE9801, la pantalla recomendaba aceptar esa plata con el botón
«Aplicar recomendación» y el escrito quedaba NO LISTO sin otra salida que
aceptarla.

Ahora no se parte cuando alguna cifra de dosis probadas del escrito llega a las
facturadas, cuando el escrito nombra varias cifras distintas (un desglose: no se
sabe cuál es el total) o cuando la cifra es la posología («POR DÍA», «DIARIAS»,
«POR TURNO», «CADA 8 HORAS»). Sin partición no hay párrafo del motor, ni RE9801,
ni recomendación de aceptar, ni freno. La parcial verdadera (15 de 18, 9 de 12)
sigue partiendo y frenando: eso lo prueba `test_revision_i_dosis.py`.

Corre el motor de verdad, con la IA reemplazada por un texto fijo. Los textos
son los de la sonda de la décima revisión.

26-11-2026 (MG-25, P-251; Yesid: «el motor nunca va aceptar nada»). La parcial
verdadera sigue partiendo, pero ya no acepta: el párrafo dice que el hospital
verificará las dosis restantes y lo pondrá a disposición de la entidad en la mesa
de conciliación, con RE9901, y la cuenta va en un aviso para el auditor que no
frena. Si la IA escribe que el hospital acepta, el escrito queda NO LISTO.
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.exportar_dgh import limpiar_dictamen_para_dgh
from app.services.glosa_service import GlosaService, _bloqueos_para_radicar
from app.services import marcas_de_bloqueo
from app.services.marcas_de_bloqueo import MARCA_DOSIS_SIN_CONFIRMAR, separar_datos_y_defectos
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

# Undécima revisión en contra: el freno de la duda (con el código de antes no
# existe, y las pruebas que lo usan fallan en vez de no cargar el archivo).
MARCA_DOSIS_EN_DUDA = getattr(marcas_de_bloqueo, "MARCA_DOSIS_EN_DUDA", "(sin marca de duda)")
MOTIVO_DOSIS_EN_DUDA = getattr(marcas_de_bloqueo, "MOTIVO_DOSIS_EN_DUDA", "(sin motivo de duda)")

GLOSA_SO = (
    "SO0102 | HUS0000602741 | ALIANZA MEDELLIN ANTIOQUIA EPS SAS\n"
    "FALTA SOPORTE DE LA ATENCION. NO SE EVIDENCIA REGISTRO DE ADMINISTRACION\n"
    "DEL MEDICAMENTO MEROPENEM 1G FACTURADO POR 18 DOSIS. LA HISTORIA CLINICA\n"
    "APORTADA NO REGISTRA LA APLICACION. SE GLOSA EL TOTAL DEL MEDICAMENTO.\n"
    "VALOR FACTURADO: $3.870.000  VALOR GLOSADO: $1.980.000"
)
GLOSA_PE = (
    "PE0101 | HUS0000602745 | NUEVA EPS\n"
    "PERTINENCIA: NO SE JUSTIFICA LA FORMULACION DE ENOXAPARINA 40 MG POR 10 DOSIS\n"
    "EN PACIENTE CON MOVILIDAD CONSERVADA. SE GLOSA EL VALOR DEL MEDICAMENTO.\n"
    "VALOR FACTURADO: $900.000  VALOR GLOSADO: $500.000"
)
GLOSA_CL = (
    "CL0101 | HUS0000602746 | SANITAS EPS\n"
    "NO PERTINENTE EL USO DE CEFTRIAXONA 1 G POR 14 DOSIS. NO SE JUSTIFICA LA\n"
    "ANTIBIOTICOTERAPIA PROLONGADA SEGUN LA EVOLUCION CLINICA.\n"
    "VALOR FACTURADO: $700.000  VALOR GLOSADO: $420.000"
)

POR_DIA_Y_EL_TOTAL = (
    "ESE HUS NO ACEPTA LA GLOSA SO0102. EL KARDEX DE ENFERMERÍA REGISTRA 3 DOSIS "
    "ADMINISTRADAS POR DÍA DURANTE 6 DÍAS, PARA UN TOTAL DE 18 DOSIS ADMINISTRADAS, CADA "
    "UNA CON HORA Y FIRMA. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
EL_TOTAL_Y_POR_DIA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0102. EL KARDEX DE ENFERMERÍA APORTADO REGISTRA LA "
    "ADMINISTRACIÓN DE LAS 18 DOSIS FACTURADAS DE MEROPENEM 1 G, A RAZÓN DE 3 DOSIS "
    "ADMINISTRADAS POR DÍA DURANTE 6 DÍAS, CADA UNA CON HORA Y FIRMA DE LA ENFERMERA. "
    "POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
POR_SERVICIO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0102. EN EL KARDEX DE ENFERMERÍA CONSTAN 2 DOSIS "
    "APLICADAS EN URGENCIAS Y 16 EN HOSPITALIZACIÓN, PARA LAS 18 DOSIS FACTURADAS, "
    "CON HORA Y FIRMA. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
# El texto de la sonda decía «SEGÚN LA ESCALA DE PADUA REGISTRADA EN LA HISTORIA
# CLÍNICA». Sin expediente en el servidor, eso tiene sus propios frenos («AFIRMA
# SIN PROBAR» y un hallazgo GRAVE de la revisión de citas), que no tienen que ver
# con las dosis. Para probar el LISTO se usa la misma frase de dosis sin afirmar
# lo que dice un documento; el texto de la sonda se prueba aparte, abajo.
PERTINENCIA = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101. LA ENOXAPARINA SE FORMULÓ COMO PROFILAXIS "
    "ANTITROMBÓTICA EN UN PACIENTE CON RIESGO ALTO SEGÚN LA ESCALA DE PADUA, CON 1 "
    "DOSIS DE 40 MG ADMINISTRADA CADA 24 HORAS DURANTE LA ESTANCIA. POR LO ANTERIOR SE "
    "SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
PERTINENCIA_DE_LA_SONDA = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101. LA ENOXAPARINA SE FORMULÓ COMO PROFILAXIS "
    "ANTITROMBÓTICA SEGÚN LA ESCALA DE PADUA REGISTRADA EN LA HISTORIA CLÍNICA, CON 1 "
    "DOSIS DE 40 MG ADMINISTRADA CADA 24 HORAS DURANTE LA ESTANCIA. POR LO ANTERIOR SE "
    "SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)
CLINICA = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101. LA CEFTRIAXONA SE FORMULÓ POR NEUMONÍA ADQUIRIDA "
    "EN LA COMUNIDAD CON CURB-65 DE 3 PUNTOS, CON 2 DOSIS DE 1 G ADMINISTRADAS CADA 12 "
    "HORAS DURANTE 7 DÍAS, SEGÚN LA GUÍA INSTITUCIONAL. POR LO ANTERIOR SE SOLICITA EL "
    "LEVANTAMIENTO TOTAL DE LA GLOSA."
)

# ── Undécima revisión en contra (20-10-2026): las redacciones vecinas ──
# La décima se arregló con una lista de frases y estas se colaban: el papel
# seguía diciendo «SE DEMUESTRAN 2 (o 3, o 1) DOSIS … ACEPTA PARCIALMENTE», con
# RE9801, ACEPTAR_PARCIAL con botón y el freno. Los textos son los de la sonda
# del revisor (scratchpad arreglos_j/dosis/rev/test_probe_api.py, probe1.py y
# probe2.py), con el mismo encabezado y la misma petición de arriba.
_NO_ACEPTA_SO = "ESE HUS NO ACEPTA LA GLOSA SO0102. "
_PETICION = " POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
LAS_16_RESTANTES = (
    _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA CONSTAN 2 DOSIS APLICADAS EN URGENCIAS Y LAS 16 "
    "RESTANTES EN HOSPITALIZACIÓN, PARA LAS 18 DOSIS FACTURADAS, CON HORA Y FIRMA." + _PETICION
)
LETRAS_Y_CIFRA = (
    _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA CONSTAN DOS (2) DOSIS APLICADAS EN URGENCIAS Y "
    "DIECISÉIS (16) EN HOSPITALIZACIÓN, CON HORA Y FIRMA." + _PETICION
)
Y_OTRAS_16 = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA 2 DOSIS ADMINISTRADAS EN URGENCIAS Y OTRAS "
    "16 EN HOSPITALIZACIÓN, CON HORA Y FIRMA." + _PETICION
)
MIENTRAS_QUE_16 = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA 2 DOSIS ADMINISTRADAS EN URGENCIAS, "
    "MIENTRAS QUE 16 FUERON ADMINISTRADAS EN HOSPITALIZACIÓN, CON HORA Y FIRMA." + _PETICION
)
INCLUIDAS_2 = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA EVIDENCIA LAS 18 DOSIS FACTURADAS, INCLUIDAS 2 "
    "DOSIS ADMINISTRADAS EN URGENCIAS, CON HORA Y FIRMA." + _PETICION
)
EN_CADA_UNO_DE_LOS_SEIS_DIAS = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA TRES (3) DOSIS ADMINISTRADAS EN CADA UNO DE "
    "LOS SEIS (6) DÍAS DE ESTANCIA, LO QUE CORRESPONDE A LAS 18 DOSIS FACTURADAS, CON HORA Y "
    "FIRMA." + _PETICION
)
POR_CADA_DIA = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA 3 DOSIS ADMINISTRADAS POR CADA DÍA DE "
    "ESTANCIA, PARA UN TOTAL DE 18 DOSIS, CON HORA Y FIRMA." + _PETICION
)
A_DIARIO = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA 3 DOSIS ADMINISTRADAS A DIARIO DURANTE 6 "
    "DÍAS, QUE SUMAN LAS 18 FACTURADAS, CON HORA Y FIRMA." + _PETICION
)
EN_24_HORAS = (
    _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA REGISTRA 3 DOSIS ADMINISTRADAS EN 24 HORAS DURANTE 6 "
    "DÍAS, PARA LAS 18 FACTURADAS, CON HORA Y FIRMA." + _PETICION
)
PE_UNA_DIARIA = (
    "ESE HUS NO ACEPTA LA GLOSA PE0101. LA ENOXAPARINA SE FORMULÓ COMO PROFILAXIS "
    "ANTITROMBÓTICA EN UN PACIENTE CON RIESGO ALTO SEGÚN LA ESCALA DE PADUA, CON UNA (1) DOSIS "
    "DE 40 MG ADMINISTRADA DIARIA DURANTE LA ESTANCIA." + _PETICION
)
_CL = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101. LA CEFTRIAXONA SE FORMULÓ POR NEUMONÍA ADQUIRIDA EN LA "
    "COMUNIDAD CON CURB-65 DE 3 PUNTOS, CON {} DURANTE 7 DÍAS, SEGÚN LA GUÍA INSTITUCIONAL."
    + _PETICION
)
CL_C_12_H = _CL.format("DOS (2) DOSIS DE 1 G ADMINISTRADAS C/12 H")
CL_DOS_VECES_AL_DIA = _CL.format("DOS (2) DOSIS DE 1 G ADMINISTRADAS DOS VECES AL DÍA")
CL_CADA_UNO_DE_LOS_7_DIAS = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101. LA CEFTRIAXONA SE FORMULÓ POR NEUMONÍA ADQUIRIDA EN LA "
    "COMUNIDAD CON CURB-65 DE 3 PUNTOS, CON 2 DOSIS DE 1 G ADMINISTRADAS DURANTE CADA UNO DE LOS "
    "7 DÍAS DE TRATAMIENTO, SEGÚN LA GUÍA INSTITUCIONAL." + _PETICION
)

CASOS = [
    pytest.param(GLOSA_SO, POR_DIA_Y_EL_TOTAL, 1_980_000, id="3-por-dia-total-18"),
    pytest.param(GLOSA_SO, EL_TOTAL_Y_POR_DIA, 1_980_000, id="las-18-a-razon-de-3-por-dia"),
    pytest.param(GLOSA_SO, POR_SERVICIO, 1_980_000, id="2-en-urgencias-y-16"),
    pytest.param(GLOSA_PE, PERTINENCIA, 500_000, id="pe0101-enoxaparina-cada-24h"),
    pytest.param(GLOSA_CL, CLINICA, 420_000, id="cl0101-ceftriaxona-cada-12h"),
    # Undécima revisión en contra.
    pytest.param(GLOSA_SO, LAS_16_RESTANTES, 1_980_000, id="2-y-las-16-restantes"),
    pytest.param(GLOSA_SO, LETRAS_Y_CIFRA, 1_980_000, id="dos-2-y-dieciseis-16"),
    pytest.param(GLOSA_SO, Y_OTRAS_16, 1_980_000, id="2-y-otras-16"),
    pytest.param(GLOSA_SO, MIENTRAS_QUE_16, 1_980_000, id="2-mientras-que-16"),
    pytest.param(GLOSA_SO, INCLUIDAS_2, 1_980_000, id="las-18-incluidas-2"),
    pytest.param(GLOSA_SO, EN_CADA_UNO_DE_LOS_SEIS_DIAS, 1_980_000, id="tres-3-en-cada-uno-6-dias"),
    pytest.param(GLOSA_SO, POR_CADA_DIA, 1_980_000, id="3-por-cada-dia-total-18"),
    pytest.param(GLOSA_SO, A_DIARIO, 1_980_000, id="3-a-diario-6-dias"),
    pytest.param(GLOSA_SO, EN_24_HORAS, 1_980_000, id="3-en-24-horas-6-dias"),
    pytest.param(GLOSA_PE, PE_UNA_DIARIA, 500_000, id="pe0101-una-1-diaria"),
    pytest.param(GLOSA_CL, CL_C_12_H, 420_000, id="cl0101-c-12-h"),
    pytest.param(GLOSA_CL, CL_DOS_VECES_AL_DIA, 420_000, id="cl0101-dos-veces-al-dia"),
    pytest.param(GLOSA_CL, CL_CADA_UNO_DE_LOS_7_DIAS, 420_000, id="cl0101-cada-uno-de-los-7-dias"),
]


def _plano(html):
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _ia_fija(monkeypatch, texto):
    async def _ia(self, system, user, eps="", codigo="", **kw):
        return ("<argumento>" + texto + "</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)


def _datos(glosa):
    factura = re.search(r"HUS\d+", glosa).group(0)
    eps = glosa.split("|")[2].split("\n")[0].strip()
    return dict(
        eps=eps,
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=glosa,
        numero_factura=factura,
        modo_respuesta="defender",
    )


def _ultima(sesion):
    g = sesion.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    sesion.refresh(g)
    return g


def _sin_rastro_de_particion(g):
    """Ni el párrafo del motor, ni la aceptación, ni el freno de las dosis: en
    el papel que se radica, en la OBSERVACION del DGH ni en el dictamen."""
    papel = _plano(quitar_cuadros_de_trabajo(g.dictamen))
    assert "SE DEMUESTRAN" not in papel, papel[:600]
    assert "ACEPTA PARCIALMENTE" not in papel, papel[:600]
    assert "RE9801" not in papel, papel[:600]
    obs = limpiar_dictamen_para_dgh(g.dictamen or "", g).upper()
    assert "ACEPTA PARCIALMENTE" not in obs, obs[:600]
    assert MARCA_DOSIS_SIN_CONFIRMAR not in (g.dictamen or "")
    defectos = separar_datos_y_defectos(_bloqueos_para_radicar(g.dictamen))[0]
    assert not any("partición por dosis" in d.lower() for d in defectos), defectos


@pytest.mark.parametrize("glosa,argumento,objetado", CASOS)
def test_la_defensa_total_sale_re9901_listo_y_sin_recomendar_aceptar(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    glosa,
    argumento,
    objetado,
):
    _ia_fija(monkeypatch, argumento)
    r = client.post("/analizar", data=_datos(glosa))
    assert r.status_code == 200, r.text[:300]
    j = r.json()

    # La pantalla: sin recomendación de aceptar (no hay botón «Aplicar
    # recomendación» con plata) y sin el freno de la partición.
    assert j.get("accion_ia") != "ACEPTAR_PARCIAL", j.get("accion_ia")
    assert not float(j.get("valor_aceptar_ia") or 0), j.get("valor_aceptar_ia")
    motivos = " · ".join(j.get("motivos_bloqueo") or [])
    assert "partición por dosis" not in motivos.lower(), motivos
    assert j["bloqueado_para_radicar"] is False, motivos

    # La base: la defensa total, con lo objetado y $0 aceptados.
    g = _ultima(db_session)
    assert g.estado == "RESPONDIDA"
    assert float(g.valor_objetado) == objetado
    assert float(g.valor_aceptado or 0) == 0.0
    assert g.codigo_respuesta == "RE9901"
    _sin_rastro_de_particion(g)


def test_el_pe0101_de_la_sonda_tampoco_parte(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """El texto tal cual lo probó la sonda. Ya no parte ni recomienda aceptar
    $450.000, ni le atribuye a la entidad «LA AUSENCIA TOTAL DE REGISTRO DE
    ADMINISTRACIÓN». Sigue NO LISTO por lo suyo: dice que la escala está
    registrada en la historia clínica y no hay expediente en el servidor."""
    _ia_fija(monkeypatch, PERTINENCIA_DE_LA_SONDA)
    r = client.post("/analizar", data=_datos(GLOSA_PE))
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert j.get("accion_ia") != "ACEPTAR_PARCIAL", j.get("accion_ia")
    assert not float(j.get("valor_aceptar_ia") or 0), j.get("valor_aceptar_ia")
    motivos = " · ".join(j.get("motivos_bloqueo") or [])
    assert "partición por dosis" not in motivos.lower(), motivos
    g = _ultima(db_session)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9901",
    )
    assert "AUSENCIA TOTAL DE REGISTRO" not in _plano(quitar_cuadros_de_trabajo(g.dictamen))
    _sin_rastro_de_particion(g)


@pytest.mark.parametrize("glosa,argumento,objetado", CASOS[:1] + CASOS[2:3])
def test_reanalizar_tampoco_parte(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    glosa,
    argumento,
    objetado,
):
    _ia_fija(monkeypatch, argumento)
    r = client.post("/analizar", data=_datos(glosa))
    assert r.status_code == 200, r.text[:300]
    g = _ultima(db_session)
    r = client.post(
        f"/glosas/{g.id}/reanalizar",
        json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
    )
    assert r.status_code == 200, r.text[:300]
    db_session.refresh(g)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9901",
    )
    _sin_rastro_de_particion(g)


# ── Undécima revisión en contra (20-10-2026): la parcial verdadera ──
# La décima dejó de partir estas parciales verdaderas (15 de 18) y salían RE9901,
# LISTO para radicar y sin ningún aviso: el escrito mismo dice que solo hay 15
# dosis probadas y pedía los $1.980.000. Tienen que partir, como la prueba 4 de
# `test_revision_i_dosis.py`. Desde el 26-11-2026 (MG-25) partir ya no es aceptar.
PARCIALES = [
    pytest.param(
        "ESE HUS ACEPTA PARCIALMENTE LA GLOSA SO0102. EL KARDEX DETALLA QUINCE (15) DOSIS DE "
        "MEROPENEM 1 G IV CADA 8 HORAS ADMINISTRADAS Y REGISTRADAS.",
        id="la-frecuencia-de-la-orden-dentro-de-la-cifra",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "EL KARDEX DETALLA QUINCE (15) DOSIS DE MEROPENEM 1 G ADMINISTRADAS Y "
        "REGISTRADAS; NO SE EVIDENCIAN 3 DOSIS ADMINISTRADAS EL ÚLTIMO DÍA." + _PETICION,
        id="las-3-que-faltan-con-el-verbo",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "DE ACUERDO CON LA ORDEN MÉDICA DE MEROPENEM 1 G IV CADA 8 HORAS SE "
        "EVIDENCIAN 15 DOSIS ADMINISTRADAS Y REGISTRADAS EN EL KARDEX DE ENFERMERÍA." + _PETICION,
        id="la-orden-cada-8-horas-antes-de-la-cifra",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA SE EVIDENCIAN QUINCE (15) DOSIS ADMINISTRADAS "
        "Y REGISTRADAS. POR TANTO, ES FALSO QUE NO EXISTA REGISTRO DE LAS 18 DOSIS "
        "ADMINISTRADAS." + _PETICION,
        id="la-cita-de-la-glosa-con-las-18",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA SE EVIDENCIAN 15 DOSIS ADMINISTRADAS, 5 EN "
        "URGENCIAS Y 10 EN HOSPITALIZACIÓN." + _PETICION,
        id="el-desglose-suma-las-15",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA SE EVIDENCIAN 15 DOSIS ADMINISTRADAS, Y 3 EN "
        "LAS QUE NO HAY REGISTRO." + _PETICION,
        id="y-3-en-las-que-no-hay-registro",
    ),
]


#: El motivo del escrito que acepta sin «Valor aceptado» (26-11-2026, MG-25).
MOTIVO_ESCRITO_QUE_ACEPTA = (
    "El escrito acepta una parte y nadie escribió nada en «Valor aceptado»: desde el motor "
    "no se acepta nada"
)


@pytest.mark.parametrize("argumento", PARCIALES)
def test_la_parcial_verdadera_parte_sin_aceptar(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    argumento,
):
    _ia_fija(monkeypatch, argumento)
    r = client.post("/analizar", data=_datos(GLOSA_SO))
    assert r.status_code == 200, r.text[:300]
    j = r.json()

    # La recomendación: revisar, con $ 0 aceptados (MG-25).
    assert j.get("accion_ia") == "REVISAR", j.get("accion_ia")
    assert float(j.get("valor_aceptar_ia") or 0) == 0.0
    motivos = j.get("motivos_bloqueo") or []
    if "ACEPTA PARCIALMENTE" in argumento:
        # La IA escribió que el hospital acepta: NO LISTO.
        assert j["bloqueado_para_radicar"] is True, motivos
        assert MOTIVO_ESCRITO_QUE_ACEPTA in motivos, motivos
    else:
        # Ni la partición ni la aceptación frenan. Otros frenos sí pueden (en
        # «la orden cada 8 horas», el escrito dice que el kardex lo evidencia y
        # aquí no se leyó ningún soporte: MG-02).
        assert not any("dosis" in m.lower() or "acepta" in m.lower() for m in motivos), motivos

    # El papel con la partición, sin plata; la base, con la defensa.
    g = _ultima(db_session)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9901",
    )
    papel = _plano(quitar_cuadros_de_trabajo(g.dictamen))
    assert "SE DEMUESTRAN 15 DOSIS" in papel, papel[:600]
    assert (
        "EL HOSPITAL VERIFICARÁ EN EL REGISTRO DE ADMINISTRACIÓN LAS 3 DOSIS RESTANTES Y LO "
        "PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN"
    ) in papel, papel[:600]
    assert "ACEPTA PARCIALMENTE LA GLOSA POR" not in papel, papel[:600]
    assert "$330.000" not in papel
    assert MARCA_DOSIS_EN_DUDA not in (g.dictamen or "")
    # La cuenta, en el aviso para el auditor.
    assert "LOS SOPORTES PRUEBAN 15 DE LAS 18 DOSIS FACTURADAS" in _plano(g.dictamen)
    assert "$330.000" in _plano(g.dictamen)


# ── Undécima revisión en contra: lo que no se lee sin adivinar ──
# El escrito nombra menos dosis probadas que las facturadas, pero el motor no
# puede saber si es el total o un pedazo. Antes salía LISTO callado (o con una
# partición falsa). Ahora: NO LISTO, con la cifra en el motivo, sin plata, sin
# RE9801 y sin el párrafo de la partición en el papel.
DUDAS = [
    pytest.param(
        _NO_ACEPTA_SO + "EL KARDEX DE ENFERMERÍA DETALLA 15 DOSIS DE MEROPENEM 1 G ADMINISTRADAS "
        "CADA 8 HORAS, CON HORA Y FIRMA." + _PETICION,
        15,
        id="15-administradas-cada-8-horas",
    ),
    pytest.param(
        _NO_ACEPTA_SO + "EN EL KARDEX DE ENFERMERÍA SE EVIDENCIAN 15 DOSIS ADMINISTRADAS Y LAS 3 "
        "RESTANTES FUERON SUSPENDIDAS." + _PETICION,
        15,
        id="las-3-restantes-suspendidas",
    ),
]


@pytest.mark.parametrize("argumento,cifra", DUDAS)
def test_la_duda_queda_no_lista_sin_plata(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    argumento,
    cifra,
):
    _ia_fija(monkeypatch, argumento)
    r = client.post("/analizar", data=_datos(GLOSA_SO))
    assert r.status_code == 200, r.text[:300]
    j = r.json()

    # NO LISTO, con un motivo que nombra la cifra frente a las facturadas.
    assert j["bloqueado_para_radicar"] is True, j.get("motivos_bloqueo")
    motivos = " · ".join(j.get("motivos_bloqueo") or [])
    assert f"{cifra} dosis" in motivos and "18 facturadas" in motivos, motivos
    assert "partición por dosis acepta" not in motivos.lower(), motivos

    # Sin plata: ni recomendación de aceptar, ni botón, ni RE9801.
    assert j.get("accion_ia") != "ACEPTAR_PARCIAL", j.get("accion_ia")
    assert not float(j.get("valor_aceptar_ia") or 0), j.get("valor_aceptar_ia")
    g = _ultima(db_session)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9901",
    )
    _sin_rastro_de_particion(g)

    # El freno queda escrito en el dictamen guardado y no viaja en el papel.
    assert MOTIVO_DOSIS_EN_DUDA in separar_datos_y_defectos(_bloqueos_para_radicar(g.dictamen))[0]
    assert MARCA_DOSIS_EN_DUDA not in _plano(quitar_cuadros_de_trabajo(g.dictamen))
    assert MARCA_DOSIS_EN_DUDA not in limpiar_dictamen_para_dgh(g.dictamen or "", g).upper()


@pytest.mark.parametrize("argumento,cifra", DUDAS[:1])
def test_la_duda_se_resuelve_con_lo_aceptado_escrito(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    argumento,
    cifra,
):
    """Con la cifra en «Valor aceptado» manda lo del gestor: no hay duda que
    frenar, y el papel y la base cuadran (la parcial del 06-10)."""
    _ia_fija(monkeypatch, argumento)
    d = _datos(GLOSA_SO)
    d["valor_aceptado"] = "330000"
    r = client.post("/analizar", data=d)
    assert r.status_code == 200, r.text[:300]
    motivos = " · ".join(r.json().get("motivos_bloqueo") or [])
    assert "18 facturadas" not in motivos, motivos
    g = _ultima(db_session)
    assert (g.estado, float(g.valor_aceptado), g.codigo_respuesta) == (
        "PARCIALMENTE_ACEPTADA",
        330_000,
        "RE9801",
    )
    assert MARCA_DOSIS_EN_DUDA not in (g.dictamen or "")


@pytest.mark.parametrize("argumento,cifra", DUDAS[:1])
def test_reanalizar_sin_cifra_sigue_en_duda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    argumento,
    cifra,
):
    _ia_fija(monkeypatch, argumento)
    r = client.post("/analizar", data=_datos(GLOSA_SO))
    assert r.status_code == 200, r.text[:300]
    g = _ultima(db_session)
    r = client.post(
        f"/glosas/{g.id}/reanalizar",
        json={"tono": "conciliador", "modo_respuesta": "defender", "valor_aceptado": "0"},
    )
    assert r.status_code == 200, r.text[:300]
    db_session.refresh(g)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9901",
    )
    assert MOTIVO_DOSIS_EN_DUDA in separar_datos_y_defectos(_bloqueos_para_radicar(g.dictamen))[0]
    _sin_rastro_de_particion(g)
