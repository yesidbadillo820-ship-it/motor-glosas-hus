"""Las fechas del contrato en el escrito salen de la malla (26-11-2026).

El TA0201 de la HUS0000577566 (FAMISANAR) lo escribió el motor (MG-28) con «LA
TARIFA … CONSTA EN EL CONTRATO S-13-1-03-1-04958, CON VIGENCIA DEL 15-04-2026 AL
15-04-2027». El 15 salía del renglón del anexo cargado en la base del PC
(«Vigencia hasta: 2027-04-15»). El contrato firmado (cláusula SEGUNDA) y la malla
dicen 14-04-2027. Yesid lo tuvo que corregir con «Refinar».

Con dos fuentes que no coinciden, «Manda la malla» (Yesid, 26-10-2026): la malla
pone las fechas cuando tiene ese mismo contrato. Si no lo tiene, quedan las del
anexo, como antes.

Las cifras son las del concepto 42 de esa factura; no hay datos de pacientes.
"""

from __future__ import annotations

from datetime import date

from app.services.generador.tarifas import cuenta_de_tarifa
from app.services.malla_contractual import contrato_por_numero

SERVICIO = date(2026, 9, 10)


def _famisanar(**cambios) -> dict:
    """El renglón del anexo de FAMISANAR como lo deja `evaluar_glosa_tarifa` en el PC."""
    tarifa = {
        "eps": "FAMISANAR",
        "codigo_cups": "890602",
        "descripcion": "CUIDADO (MANEJO) INTRAHOSPITALARIO POR MEDICINA ESPECIALIZADA",
        "contrato_numero": "S-13-1-03-1-04958",
        "valor_pactado": 609600.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "UVB POR GRUPOS",
        "fuente_archivo": "PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx",
        "vigencia_desde": "2026-04-15",
        "vigencia_hasta": "2027-04-15",
    }
    tarifa.update(cambios.pop("tarifa", {}))
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 522000.0,
        "valor_objetado": 435000.0,
        "valor_reconocido": 87000.0,
        "valor_pactado_calc": 609600.0,
        "recomendacion": {"accion": "DEFENDER_TOTAL"},
        "tarifa": tarifa,
    }
    info.update(cambios)
    return info


def _texto(info: dict, eps: str = "FAMISANAR") -> str:
    cuenta = cuenta_de_tarifa(
        info, "TA0201", eps=eps, fecha_servicio=SERVICIO, valor_objetado="$ 435.000"
    )
    assert cuenta is not None, "el motor tiene la cuenta comprobada"
    return cuenta.texto()


def test_famisanar_dice_las_fechas_del_contrato_firmado():
    texto = _texto(_famisanar())
    assert (
        "CONSTA EN EL CONTRATO S-13-1-03-1-04958, CON VIGENCIA DEL 15-04-2026 AL 14-04-2027"
        in texto
    )
    assert "15-04-2027" not in texto
    # La cuenta no cambia.
    assert "$ 609.600" in texto
    assert "$ 522.000, ES INFERIOR AL PACTADO" in texto


def test_con_la_palabra_contrato_en_el_numero_tambien():
    texto = _texto(_famisanar(tarifa={"contrato_numero": "CONTRATO S-13-1-03-1-04958"}))
    assert "CON VIGENCIA DEL 15-04-2026 AL 14-04-2027" in texto


def test_el_numero_tiene_que_ser_el_mismo():
    """Un pedazo del número no basta para poner unas fechas en el papel."""
    assert contrato_por_numero("S-13-1-03-1-04958") is not None
    assert contrato_por_numero("S13103104958") is not None
    assert contrato_por_numero("04958") is None
    assert contrato_por_numero("S-13-1-03-1-049580") is None
    assert contrato_por_numero("") is None


def test_si_la_malla_y_el_anexo_coinciden_no_cambia_nada():
    """COOSALUD contributivo: el anexo y la malla dicen lo mismo."""
    info = _famisanar(
        tarifa={
            "eps": "COOSALUD",
            "codigo_cups": "903895",
            "descripcion": "CREATININA EN SUERO",
            "contrato_numero": "68001C00060340-24",
            "valor_pactado": 17000.0,
            "vigencia_desde": "2024-05-01",
            "vigencia_hasta": "2027-04-30",
        },
        valor_facturado=10700.0,
        valor_reconocido=4400.0,
        valor_objetado=6300.0,
        valor_pactado_calc=17000.0,
    )
    cuenta = cuenta_de_tarifa(
        info,
        "TA0201",
        # Con el régimen: desde la malla del 18-11-2026 rigen los dos de COOSALUD.
        eps="COOSALUD CONTRIBUTIVO",
        fecha_servicio=SERVICIO,
        valor_objetado="$ 6.300",
    )
    assert cuenta is not None
    assert "CON VIGENCIA DEL 01-05-2024 AL 30-04-2027" in cuenta.texto()
