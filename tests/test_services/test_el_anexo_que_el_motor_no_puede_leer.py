"""El motor no puede jurar que cumple un anexo que no tiene cargado.

15-09-2026. La primera tanda de la mesa de pruebas fueron cinco glosas de
SOPORTES y las cinco se ratificaron. Contra una glosa de soportes solo gana el
soporte, y el documento que dice **cuáles son exigibles** es un anexo técnico —
justamente el único que el motor no tiene.

TRES de esos cinco escritos se defendieron diciendo que CUMPLÍAN el anexo:

  · «…CUMPLIENDO CON EL ANEXO TÉCNICO 1 DE LA RESOLUCIÓN 2284/2023»
  · «…LA TOTALIDAD DE LOS SOPORTES MÍNIMOS EXIGIDOS POR EL ANEXO TÉCNICO No. 5»

A la entidad le basta abrir el anexo para tumbarlo. Y el motor ni siquiera
puede comprobar lo que está afirmando.

La guarda se levanta SOLA el día que el anexo se cargue: ahí la afirmación pasa
a ser comprobable y deja de ser un salto al vacío.
"""

from __future__ import annotations

import json

import pytest

from app.services.glosa_service import (
    _afirma_cumplir_un_anexo_que_no_se_puede_leer as detectar,
)

CUMPLE_2284 = (
    "LOS RIPS Y LA FACTURA ELECTRÓNICA SE ENCUENTRAN INTEGRADOS EN EL EXPEDIENTE "
    "INSTITUCIONAL, CUMPLIENDO CON EL ANEXO TÉCNICO 1 DE LA RESOLUCIÓN 2284/2023."
)
CUMPLE_3047 = (
    "LA FACTURA FUE RADICADA ACOMPAÑADA DE LA TOTALIDAD DE LOS SOPORTES MÍNIMOS "
    "EXIGIDOS POR EL ANEXO TÉCNICO No. 5 DE LA RESOLUCIÓN 3047 DE 2008."
)


class TestHoyElMotorNoTieneNingunAnexo:
    def test_y_lo_dice_sin_rodeos(self):
        from app.services.anexos_soportes import aviso_para_el_gestor, hay_algun_anexo_cargado

        assert not hay_algun_anexo_cargado()
        assert "NO tiene cargado" in aviso_para_el_gestor()

    def test_no_se_inventa_los_soportes_exigidos(self):
        """Sin el anexo, la respuesta es vacía. Nunca una lista «probable»."""
        from app.services.anexos_soportes import soportes_exigidos

        for servicio in ("internación", "urgencias", "cirugía", "", "lo que sea"):
            assert soportes_exigidos(servicio) == []


class TestLosTresEscritosDeLaTanda1QuedanFrenados:
    @pytest.mark.parametrize("texto", [CUMPLE_2284, CUMPLE_3047])
    def test_jurar_cumplimiento_bloquea(self, texto):
        assert detectar(texto)

    def test_el_motivo_le_dice_al_gestor_que_hacer(self):
        motivo = detectar(CUMPLE_2284)
        assert "folio" in motivo
        assert "AFIRMA CUMPLIR UN ANEXO" in motivo

    def test_la_marca_esta_en_la_lista_que_bloquea(self):
        from app.services.glosa_service import _MARCAS_DE_BLOQUEO

        assert any("ANEXO QUE EL MOTOR NO PUEDE LEER" in m for m, _ in _MARCAS_DE_BLOQUEO)


class TestNoSeAcusaEnFalso:
    @pytest.mark.parametrize(
        "texto",
        [
            # Citar el anexo es legítimo: lo que no se puede es jurar cumplirlo.
            "EL ANEXO TÉCNICO No. 3 DE LA RESOLUCIÓN 2284 DE 2023 CONTIENE UN "
            "LISTADO TAXATIVO DE CÓDIGOS DE GLOSA.",
            # Relacionar lo que SÍ está, con su folio, es exactamente lo correcto.
            "SE APORTA LA EPICRISIS SUSCRITA EL 12 DE AGOSTO DE 2026, FOLIO 14 DEL EXPEDIENTE.",
            # Nada que ver.
            "LA GLOSA SE FORMULÓ DE MANERA EXTEMPORÁNEA.",
            "",
        ],
    )
    def test_no_bloquea_lo_que_no_le_toca(self, texto):
        assert not detectar(texto)


class TestLaGuardaSeLevantaSolaCuandoElAnexoSeCargue:
    def test_con_el_anexo_cargado_ya_no_bloquea(self, tmp_path, monkeypatch):
        """Es lo que hace que la estructura valga: el día que el área consiga
        el PDF y se transcriba, la afirmación pasa a ser comprobable."""
        import app.services.anexos_soportes as anx

        ruta = tmp_path / "anexos_soportes.json"
        ruta.write_text(
            json.dumps(
                {
                    "_meta": {
                        "fuente": "PDF oficial",
                        "transcrito_por": "área",
                        "fecha": "2026-09-16",
                    },
                    "anexos": {
                        "1885-2024-A1": {
                            "servicios": {
                                "internación": ["Epicrisis", "Factura electrónica de venta"]
                            }
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(anx, "_RUTA", str(ruta))

        assert anx.hay_algun_anexo_cargado()
        assert anx.soportes_exigidos("internación") == [
            "Epicrisis",
            "Factura electrónica de venta",
        ]
        assert anx.aviso_para_el_gestor() == ""
        assert not detectar(CUMPLE_2284), "con el anexo cargado ya no hay nada que frenar"

    def test_un_anexo_a_medias_no_cuenta_como_cargado(self, tmp_path, monkeypatch):
        """Un anexo vacío se vería cargado y sería peor que ninguno."""
        import app.services.anexos_soportes as anx

        ruta = tmp_path / "anexos_soportes.json"
        ruta.write_text(
            json.dumps({"anexos": {"1885-2024-A1": {"servicios": {}}}}), encoding="utf-8"
        )
        monkeypatch.setattr(anx, "_RUTA", str(ruta))

        assert not anx.hay_algun_anexo_cargado()
        assert detectar(CUMPLE_2284)

    def test_un_archivo_roto_no_tumba_el_motor(self, tmp_path, monkeypatch):
        import app.services.anexos_soportes as anx

        ruta = tmp_path / "anexos_soportes.json"
        ruta.write_text("{esto no es json", encoding="utf-8")
        monkeypatch.setattr(anx, "_RUTA", str(ruta))

        assert not anx.hay_algun_anexo_cargado()
        assert anx.soportes_exigidos("internación") == []
