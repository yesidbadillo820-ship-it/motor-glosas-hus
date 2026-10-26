"""El contrato que confirmó coordinación entra al dictamen (MG-13, pieza 3a, 26-10-2026).

Caso real GL-6763: ASMET SALUD no está en la malla ni en el catálogo, y el
dictamen decía «SIN CONTRATO PACTADO» y afirmaba ante la entidad que no existe
contrato, aunque coordinación ya había confirmado en «Contratos y tarifas» el
contrato de ASMET. Decisiones de Yesid del 26-10 (docs/DECISIONES_DEL_AUDITOR.md,
MG-13):

- el dictamen usa el contrato confirmado, sin citar cláusulas, porcentajes ni
  valores que el motor no ha leído;
- una glosa de tarifa sale «como EPS con contrato»: sin el texto fijo de «sin
  contrato» ni el RE9602, y sin el dictamen directo;
- el papel dice «EL CONTRATO SUSCRITO ENTRE LA ESE HUS Y <EPS>», sin el archivo
  interno ni quién lo confirmó (eso se ve en la pantalla del auditor);
- manda la malla: el share solo cuenta cuando la malla no conoce a la EPS.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
from app.database import Base
from app.models.db import ContratoShareConfirmadoRecord as Conf
from app.services import contratos_share as cs


@pytest.fixture
def base(monkeypatch):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    cs.olvidar_confirmados()
    yield Session
    cs.olvidar_confirmados()


def _confirmar(Session, pagador, rol, ruta, activo=1):
    s = Session()
    s.add(
        Conf(
            pagador=pagador,
            rol=rol,
            ruta_relativa=ruta,
            nombre=ruta.split("\\")[-1],
            confirmado_por="coord@hus.gov.co",
            activo=activo,
        )
    )
    s.commit()
    s.close()
    cs.olvidar_confirmados()


@pytest.fixture
def asmet(base):
    _confirmar(
        base,
        "ASMET SALUD",
        "contrato",
        "ASMET SALUD\\CONTRATO 2020\\CONTRATO ASMED SALUD CONTRIBUTIVO.PDF",
    )
    _confirmar(
        base,
        "ASMET SALUD",
        "contrato",
        "ASMET SALUD\\CONTRATO 2020\\CONTRATO ASMED SALUD SUBSIDIADO.PDF",
    )
    _confirmar(
        base,
        "ASMET SALUD",
        "tarifario",
        "ASMET SALUD\\CONTRATO 2019\\4618_GA-F-162F anexo tarifas.xlsx",
    )
    return base


def _ficha(eps, fecha=None):
    from app.services.glosa_ia_prompts import get_contrato

    return get_contrato(eps, fecha)


class TestLaFicha:
    def test_asmet_deja_de_decir_sin_contrato(self, asmet):
        f = _ficha("ASMET SALUD")
        assert f["numero"] == "CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD"
        assert f["_texto_no_leido"] is True
        assert f["factor"] == 1.0
        # Sin una tarifa que el motor no ha leído: ni SOAT pleno ni porcentajes.
        assert "SOAT" not in f["tarifa"].upper() and "%" not in f["tarifa"]
        docs = f["_documentos_confirmados"]
        assert [(d["rol"], d["anio"]) for d in docs] == [
            ("contrato", 2020),
            ("contrato", 2020),
            ("tarifario", 2019),
        ]
        assert docs[0]["confirmado_por"] == "coord@hus.gov.co"

    def test_con_fecha_del_servicio_tambien(self, asmet):
        assert _ficha("ASMET SALUD", "2026-05-10")["_texto_no_leido"] is True

    def test_el_nombre_largo_de_la_eps_tambien_la_encuentra(self, asmet):
        assert _ficha("ASMET SALUD EPS S.A.S. - SUBSIDIADO")["_texto_no_leido"] is True

    def test_el_contrato_rige(self, asmet):
        from app.services.glosa_ia_prompts import el_contrato_rige

        assert el_contrato_rige(_ficha("ASMET SALUD")) is True

    def test_sin_confirmar_sigue_sin_contrato(self, base):
        assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"

    def test_solo_el_tarifario_no_basta(self, base):
        _confirmar(base, "ASMET SALUD", "tarifario", "ASMET SALUD\\TARIFAS.xlsx")
        assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"

    def test_quitado_vuelve_a_sin_contrato(self, base):
        _confirmar(base, "ASMET SALUD", "contrato", "ASMET SALUD\\C.pdf", activo=0)
        assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"

    def test_una_eps_que_solo_comparte_una_palabra_no_lo_recibe(self, asmet):
        assert _ficha("SALUD TOTAL")["numero"] != "CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD"

    def test_manda_la_malla(self, base):
        """COMPENSAR está en la malla (venció el 03-04-2026): con la fecha del
        servicio después de esa, la malla dice que no había contrato, y un
        contrato confirmado en el share no la pisa."""
        _confirmar(base, "COMPENSAR", "contrato", "COMPENSAR\\2024\\CONTRATO CSS009-2024.pdf")
        f = _ficha("COMPENSAR", "2026-06-01")
        assert not f.get("_texto_no_leido")
        assert f["numero"] == "SIN CONTRATO PACTADO"

    def test_la_base_caida_no_tumba_la_ficha(self, monkeypatch):
        def roto():
            raise RuntimeError("sin base")

        monkeypatch.setattr(database, "SessionLocal", roto)
        cs.olvidar_confirmados()
        assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"
        cs.olvidar_confirmados()


class TestLoQueRecibeLaIA:
    def _bloque_1(self, eps, codigo="TA0201"):
        from app.services.glosa_ia_prompts import build_user_prompt

        p = build_user_prompt(
            "se glosa mayor valor cobrado en radiografia de cadera se cobra $50.000 y esta "
            "pactado en $80.000",
            "",
            codigo,
            eps,
            valor_objetado="$ 50.000",
        )
        i = p.index("BLOQUE 1")
        return p[i : p.index("REGLA CRÍTICA DE DATOS", i)]

    def test_no_dice_sin_contrato_ni_soat_pleno(self, asmet):
        b1 = self._bloque_1("ASMET SALUD")
        assert "SIN CONTRATO PACTADO" not in b1
        assert "SOAT PLENO" not in b1
        assert "no tiene contrato identificado" not in b1
        assert "CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD" in b1

    def test_le_dice_que_no_cite_lo_que_no_se_ha_leido(self, asmet):
        b1 = self._bloque_1("ASMET SALUD")
        assert "NO HA LEÍDO" in b1.upper()
        assert "CLÁUSULA" in b1.upper() and "PORCENTAJE" in b1.upper()

    def test_el_archivo_y_quien_lo_confirmo_no_van_a_la_ia(self, asmet):
        """Van solo a la pantalla del auditor: lo que la IA ve puede terminar en el papel."""
        b1 = self._bloque_1("ASMET SALUD")
        assert "ASMED" not in b1 and "coord@hus.gov.co" not in b1


class TestLoQueArmaElMotor:
    def test_el_parrafo_de_tarifa_no_afirma_una_tarifa_no_leida(self, asmet):
        from app.services.glosa_service import _parrafo_tarifario_determinista

        p = _parrafo_tarifario_determinista(
            "EL VALOR UNITARIO SUPERA EL TOPE CONTRACTUAL",
            _ficha("ASMET SALUD"),
            "$ 50.000",
            eps="ASMET SALUD",
            codigo="TA0201",
        )
        assert (
            "LAS ATENCIONES SE RIGEN POR EL CONTRATO SUSCRITO ENTRE LA ESE HUS Y ASMET SALUD." in p
        )
        assert "CUYA TARIFA PACTADA" not in p and "NO EXISTE" not in p

    def test_la_premisa_no_niega_el_contrato(self, asmet):
        from app.services.glosa_service import _premisa_del_contrato

        assert "NO EXISTE" not in _premisa_del_contrato("ASMET SALUD", None)

    def test_el_freno_para_el_escrito_que_lo_niega_o_dice_soat_pleno(self, asmet):
        from app.services.glosa_service import _contradice_la_ficha_contractual

        ficha = _ficha("ASMET SALUD")
        assert _contradice_la_ficha_contractual(
            "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES.", ficha
        )
        assert _contradice_la_ficha_contractual("SE FACTURÓ A TARIFA SOAT PLENA.", ficha)
        assert not _contradice_la_ficha_contractual(
            "LA ENTIDAD ESCRIBE QUE SE COBRÓ $50.000 Y QUE LO PACTADO ES $80.000.", ficha
        )

    def test_hay_contrato_para_el_codigo_ta(self, asmet):
        from app.services.glosa_service import _hay_contrato_confirmado

        assert _hay_contrato_confirmado("ASMET SALUD") is True
        assert _hay_contrato_confirmado("SALUD TOTAL") is False


def test_confirmar_o_quitar_olvida_lo_guardado(base, tmp_path, monkeypatch):
    """La ficha se guarda unos segundos (get_contrato corre ~12 veces por
    análisis); confirmar o quitar en la pantalla la renueva de una vez."""
    assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"
    s = base()
    share = {
        "accesible": True,
        "pagadores": [
            {
                "pagador": "ASMET SALUD",
                "documentos": [
                    {
                        "ruta_relativa": "ASMET SALUD\\C 2020.pdf",
                        "nombre": "C 2020.pdf",
                        "extension": ".pdf",
                    }
                ],
            }
        ],
    }
    c, _ = cs.confirmar(
        s, "ASMET SALUD", "contrato", "ASMET SALUD\\C 2020.pdf", "c@hus", share=share
    )
    assert _ficha("ASMET SALUD")["_texto_no_leido"] is True
    cs.quitar(s, c.id, "c@hus")
    assert _ficha("ASMET SALUD")["numero"] == "SIN CONTRATO PACTADO"
    s.close()


def test_no_llama_ajeno_al_contrato_que_cita_la_entidad(asmet):
    """Con el texto sin leer el motor no sabe el número de su contrato: no puede
    afirmar que el que cita la entidad es de otra (salía «EL EL CONTRATO»)."""
    from app.services.glosa_service import _parrafo_contrato_ajeno

    texto = "SEGÚN EL CONTRATO No. 4618-2019 LA TARIFA ES MENOR. MAYOR VALOR COBRADO."
    assert _parrafo_contrato_ajeno(texto, _ficha("ASMET SALUD"), "ASMET SALUD") == ""
