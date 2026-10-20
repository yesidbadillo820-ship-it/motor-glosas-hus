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
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.exportar_dgh import limpiar_dictamen_para_dgh
from app.services.glosa_service import GlosaService, _bloqueos_para_radicar
from app.services.marcas_de_bloqueo import MARCA_DOSIS_SIN_CONFIRMAR, separar_datos_y_defectos
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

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

CASOS = [
    pytest.param(GLOSA_SO, POR_DIA_Y_EL_TOTAL, 1_980_000, id="3-por-dia-total-18"),
    pytest.param(GLOSA_SO, EL_TOTAL_Y_POR_DIA, 1_980_000, id="las-18-a-razon-de-3-por-dia"),
    pytest.param(GLOSA_SO, POR_SERVICIO, 1_980_000, id="2-en-urgencias-y-16"),
    pytest.param(GLOSA_PE, PERTINENCIA, 500_000, id="pe0101-enoxaparina-cada-24h"),
    pytest.param(GLOSA_CL, CLINICA, 420_000, id="cl0101-ceftriaxona-cada-12h"),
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
