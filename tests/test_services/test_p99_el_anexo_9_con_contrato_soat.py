"""P-99: el párrafo del Anexo 9 con un contrato SOAT −X % (decisión del 03-11-2026).

Yesid, 03-11-2026: «dale, aplica la propuesta del P-99». La propuesta: con un
contrato «SOAT −X %», el párrafo del material de osteosíntesis (Anexo 9 de la
Res. 100 de 2026, apoyado en el art. 87 del Decreto 2423) va, si el contrato no
le pone un precio propio al material; el gestor lo confirma en el contrato.

Hasta ese día el freno «contradice el contrato» lo dejaba NO LISTO: el art. 87
es la norma de lo que NO tiene tarifa, y el contrato pacta SOAT −X %. Pero el
material de osteosíntesis no tiene tarifa en el SOAT, y la Res. 100 se apoya
justo en ese artículo. Fuera del material, el freno sigue igual.
"""

from __future__ import annotations

from app.services.glosa_service import (
    _contradice_la_ficha_contractual,
    confirmar_el_precio_del_material,
)
from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

COOSALUD = {
    "numero": "68001C00060340-24 / 68001S00060339-24",
    "tarifa": "SOAT -15 %",
    "factor": 0.85,
}

ANEXO_9 = (
    "ESE HUS NO ACEPTA LA GLOSA. EL MATERIAL DE OSTEOSÍNTESIS OBJETADO CORRESPONDE AL CÓDIGO "
    "INSTITUCIONAL FMO01645 — INSERTO TIBIAL, CUYO PRECIO DE VENTA UNITARIO ES DE $1.301.400, "
    "ESTABLECIDO EN EL ANEXO No. 9 DE LA RESOLUCIÓN No. 100 DEL 6 DE MARZO DE 2026, EXPEDIDA "
    "POR LA GERENCIA. DICHA TARIFA ES UN ACTO ADMINISTRATIVO EN FIRME, PROFERIDO CON "
    "FUNDAMENTO EN EL ARTÍCULO 87 DEL DECRETO 2423 DE 1996, QUE FACULTA A LA INSTITUCIÓN "
    "PRESTADORA PARA FIJAR EL VALOR DE LO NO PREVISTO EN EL MANUAL TARIFARIO. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
OTRO = (
    "ESE HUS NO ACEPTA LA GLOSA DE LA CONSULTA. CON FUNDAMENTO EN EL ARTÍCULO 87 DEL DECRETO "
    "2423 DE 1996, LA INSTITUCIÓN FIJA EL VALOR DE LO NO PREVISTO. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)


def test_el_parrafo_del_material_ya_no_contradice_el_contrato():
    assert _contradice_la_ficha_contractual(ANEXO_9, COOSALUD) == []


def test_pero_pide_confirmar_el_contrato():
    aviso = confirmar_el_precio_del_material(ANEXO_9, COOSALUD)
    assert "CONFIRME QUE EL CONTRATO NO LE PONE PRECIO PROPIO AL MATERIAL" in aviso
    assert "SOAT -15 %" in aviso


def test_es_un_dato_que_completa_el_gestor_no_un_defecto():
    motivo = next(m for marca, m in MARCAS_DE_BLOQUEO if "PRECIO PROPIO AL MATERIAL" in marca)
    assert motivo in MOTIVOS_QUE_SON_DATOS


def test_fuera_del_material_el_freno_sigue_igual():
    assert any("art. 87" in h for h in _contradice_la_ficha_contractual(OTRO, COOSALUD))
    assert confirmar_el_precio_del_material(OTRO, COOSALUD) == ""


def test_sin_contrato_pactado_no_hay_nada_que_confirmar():
    assert confirmar_el_precio_del_material(ANEXO_9, {"tarifa": "", "numero": ""}) == ""
