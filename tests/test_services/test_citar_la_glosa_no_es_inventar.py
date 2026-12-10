"""P-66 (G-73, 09-12-2026): copiar la glosa entre comillas.

Si el escrito copiaba la glosa al pie de la letra entre comillas, el revisor de citas la
marcaba como cita falsa y el escrito quedaba NO LISTO, porque solo buscaba en las normas,
las cláusulas y el anexo. Yesid, 09-12-2026: «R: de acuerdo con las 54». Quedó: «Que la
glosa cuente como lo que el motor le entrega a la IA (MG-08): citarla tal cual no es
inventar».

La glosa es la N08 de la batería (inventada, sin pacientes).
"""

from __future__ import annotations

from types import SimpleNamespace

from app.services.citation_verifier import verificar_citas
from app.services.validador_dictamen import defectos_de_la_revision_de_citas

GLOSA = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
CITA_DE_LA_GLOSA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801. LA ENTIDAD SEÑALA «NO SE ANEXA ORDEN MÉDICA NI "
    "RESULTADO DEL HEMOGRAMA»; EL HOSPITAL OFRECE LA ORDEN Y EL RESULTADO DEL HEMOGRAMA. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
CITA_INVENTADA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801. LA ENTIDAD SEÑALA «EL HEMOGRAMA NO TIENE NINGUNA "
    "INDICACIÓN CLÍNICA QUE LO JUSTIFIQUE EN ESTE PACIENTE»; EL HOSPITAL OFRECE LA ORDEN. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _falsas(reporte: dict) -> list[dict]:
    return [i for i in reporte.get("issues") or [] if i.get("tipo") == "CITA_LITERAL_FALSA"]


def test_sin_la_glosa_era_cita_falsa():
    # Lo que pasaba antes, y lo que pasa en un camino que no tiene el texto de la glosa.
    assert _falsas(verificar_citas(CITA_DE_LA_GLOSA, eps="NUEVA EPS"))


def test_con_la_glosa_citarla_tal_cual_no_es_inventar():
    assert not _falsas(verificar_citas(CITA_DE_LA_GLOSA, eps="NUEVA EPS", texto_glosa=GLOSA))


def test_lo_inventado_sigue_siendo_cita_falsa():
    assert _falsas(verificar_citas(CITA_INVENTADA, eps="NUEVA EPS", texto_glosa=GLOSA))


def test_el_segundo_intento_tampoco_la_pide_corregir():
    con = defectos_de_la_revision_de_citas(CITA_DE_LA_GLOSA, eps="NUEVA EPS", texto_glosa=GLOSA)
    sin = defectos_de_la_revision_de_citas(CITA_DE_LA_GLOSA, eps="NUEVA EPS")
    assert not any("cita_literal_falsa" in d.get("regla", "") for d in con)
    assert any("cita_literal_falsa" in d.get("regla", "") for d in sin)


def test_el_escrito_guardado_se_califica_con_la_glosa_de_su_ficha(monkeypatch):
    """La recalificación sin IA lee `texto_glosa_original` de la ficha."""
    import app.services.citation_verifier as cv
    from app.services import veredicto_guardado as vg

    visto: dict = {}
    original = cv.verificar_citas

    def espia(dictamen, **kw):
        visto.update(kw)
        return original(dictamen, **kw)

    monkeypatch.setattr(cv, "verificar_citas", espia)
    glosa = SimpleNamespace(
        dictamen=f"<p>{CITA_DE_LA_GLOSA}</p>", eps="NUEVA EPS", texto_glosa_original=GLOSA
    )
    vg.calificar_sin_ia(glosa)
    assert visto.get("texto_glosa") == GLOSA
