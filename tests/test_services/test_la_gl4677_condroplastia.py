"""GL-4677, 29-09-2026: el CL0301 de la condroplastia (HUS0000542954).

La entidad objetó el CUPS 814725 «CONDROPLASTIA DE ABRASION PARA ZONA PATELAR
POR ARTROSCOPIA» porque, según la descripción quirúrgica, la lesión y la
condroplastia fueron en el cóndilo femoral medial y no en la zona patelar. Su
observación cierra con «VALOR OBJETADO 759426 PESOS.».

Tres fallas del motor salieron en esa pantalla:

1. La observación no se reconocía: el motor tomaba ese «VALOR OBJETADO» de la
   entidad por otro concepto pegado. La IA no recibió «lo que la entidad
   objeta» y el freno del 28-09 no la miró.
2. Una limpieza del motor cortó la cita del documento: «…HUS542954.PDF (PÁG.
   2) DETALLA…» salió «…HUS542954. 2) DETALLA…». Tomó la extensión «.PDF» por
   el rabo de una palabra mutilada.
3. El panel de soportes listó cada archivo dos veces.

El escrito, además, le dio la razón a la entidad en el hecho (la lesión en el
cóndilo femoral) y concluyó que eso «CORRESPONDE AL CUPS FACTURADO». Eso no lo
arregla un control: es una decisión del auditor, y queda en la bitácora con el
dato que la sostiene (abajo, la homologación SOAT).

Los textos son los de la pantalla. No llevan datos del paciente.
"""

from __future__ import annotations

import pytest

from app.services.lo_que_pide_la_entidad import (
    instruccion_para_la_ia,
    lo_que_echa_de_menos,
    observacion_de_la_entidad,
)

OBS = (
    "SE OBJETA EL CUPS 814725 CONDROPLASTIA DE ABRASION PARA ZONA PATELAR POR "
    "ARTROSCOPIA DEBIDO A DISCORDANCIA ENTRE EL PROCEDIMIENTO CODIFICADO Y LA "
    "LOCALIZACION ANATOMICA DOCUMENTADA EN LA DESCRIPCION QUIRURGICA YA QUE LA LESION "
    "OSTEOCONDRAL GRADO III IV Y LA CONDROPLASTIA REALIZADA CORRESPONDEN AL CONDILO "
    "FEMORAL MEDIAL Y NO A LA ZONA PATELAR. VALOR OBJETADO 759426 PESOS."
)
CL0301 = (
    "CL0301 - Los cargos por honorarios profesionales en procedimientos quirúrgicos o "
    "intervencionistas, de hemodinamia, radiología u otros procedimientos que vienen "
    "relacionados en los soportes de cobro no son pertinentes - CUPS 814725 - "
    "CONDROPLASTIA DE ABRASION PARA ZONA PATELAR POR ARTROSCOPIA - Valor objetado: "
    "$ 759.426 - " + OBS
)


class TestLaObservacionConSuPropioValor:
    def test_se_reconoce(self):
        obs, cabeza = observacion_de_la_entidad(CL0301)
        assert obs.startswith("SE OBJETA EL CUPS 814725")
        assert obs.endswith("VALOR OBJETADO 759426 PESOS")
        assert cabeza.startswith("CL0301 - Los cargos por honorarios")

    def test_la_ia_la_recibe_entera(self):
        """Con el tope de 300 se cortaba justo antes de lo que objeta."""
        bloque = instruccion_para_la_ia(lo_que_echa_de_menos(CL0301))
        assert bloque.startswith("═══ LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO")
        assert "CORRESPONDEN AL CONDILO FEMORAL MEDIAL Y NO A LA ZONA PATELAR" in bloque

    def test_dos_conceptos_pegados_siguen_sin_partirse(self):
        """Lo que delata otro concepto es el formato de la pantalla, no las palabras."""
        dos = CL0301 + " - CL0601 - CUPS FMO01712 - BOTON - Valor objetado: $ 3.104.700 - OTRA"
        assert observacion_de_la_entidad(dos) == ("", "")


class TestLaExtensionDelArchivoNoEsUnRabo:
    def test_la_cita_del_documento_queda_entera(self):
        from app.services.glosa_service import _quitar_frase_mutilada

        frase = (
            "EN PRIMER LUGAR, EL REGISTRO QUIRÚRGICO CONTENIDO EN EL DOCUMENTO "
            "HEV_900006037_HUS542954.PDF (PÁG. 2) DETALLA UNA LESIÓN OSTEOCONDRAL."
        )
        assert _quitar_frase_mutilada(frase) == frase

    def test_la_frase_mutilada_de_verdad_se_sigue_quitando(self):
        """El caso que la originó (glosa #3049 de FAMISANAR)."""
        from app.services.glosa_service import _quitar_frase_mutilada

        texto = (
            "LO CUAL ES APLICABLE AL PRESENTE SERVICIO.OS A LA UVB MENOS CINCO POR CIENTO. "
            "SE SOLICITA EL LEVANTAMIENTO."
        )
        assert ".OS A LA UVB" not in _quitar_frase_mutilada(texto)


class _IndiceRepetido:
    """El índice de la 542954 devolvió cada archivo dos veces."""

    def lookup(self, numero_factura):
        una = [
            {"tipo": "historia_clinica", "nombre_archivo": "HEV_900006037_HUS542954.pdf"},
            {"tipo": "epicrisis", "nombre_archivo": "EPI_900006037_HUS542954.pdf"},
            {"tipo": "otro", "nombre_archivo": "DQX_900006037_HUS542954.pdf"},
            {"tipo": "otro", "nombre_archivo": "RAN_900006037_HUS542954.pdf"},
        ]
        return una + [dict(x) for x in una]

    def stats(self):
        return {}


def test_el_panel_no_repite_los_archivos(monkeypatch):
    import app.services.soportes_autodiscovery_service as sas
    from app.api.routers.analizar import _evidencia_de_los_soportes

    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceRepetido())
    ev = _evidencia_de_los_soportes(None, "HUS0000542954", "CL0301", None)
    archivos = [h["archivo"] for h in ev["hay_en_el_expediente"]]
    assert len(archivos) == len(set(archivos)) == 4
    # Dos archivos distintos del mismo tipo («otro») siguen apareciendo los dos.
    assert "DQX_900006037_HUS542954.pdf" in archivos
    assert "RAN_900006037_HUS542954.pdf" in archivos


def test_el_dato_que_sostiene_la_decision_del_auditor():
    """814725 (zona patelar) y 814731 (rodilla) van al mismo código SOAT.

    Es el dato que se le pasó a Yesid para decidir la GL-4677: la tarifa del
    contrato es SOAT −20 %, y los dos códigos se homologan al SOAT 18215
    «CONDROPLASTIA DE HOMBRO O RODILLA», 11 UVB. Si la tabla cambia, esta prueba
    avisa antes de que alguien lo repita.
    """
    import gzip
    import json
    from pathlib import Path

    ruta = Path(__file__).resolve().parents[2] / "app" / "data" / "cups_soat_homologacion.json.gz"
    tabla = json.loads(gzip.open(ruta).read())["cups_a_soat"]
    for cups in ("814725", "814731"):
        (fila,) = tabla[cups]
        assert fila["soat"] == "18215"
        assert fila["desc_soat"] == "CONDROPLASTIA DE HOMBRO O RODILLA"
        assert fila["uvb"] == "11"


@pytest.mark.asyncio
async def test_el_motor_le_pasa_la_observacion_a_la_ia_y_no_corta_la_cita(monkeypatch):
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    respuesta = (
        "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA CLÍNICA, RESPECTO DEL "
        "SERVICIO DE CONDROPLASTIA DE ABRASION FACTURADO CON CUPS 814725. EN PRIMER "
        "LUGAR, EL REGISTRO QUIRÚRGICO CONTENIDO EN EL DOCUMENTO "
        "HEV_900006037_HUS542954.PDF (PÁG. 2) DETALLA LA CONDROPLASTIA DE ABRASIÓN "
        "REALIZADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    resultado, sistemas = await _motor(monkeypatch, CL0301, respuesta=respuesta)
    assert sistemas, "no se llamó a la IA"
    assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in sistemas[0]
    assert "Y NO A LA ZONA PATELAR" in sistemas[0]
    assert "HEV_900006037_HUS542954.PDF (PÁG. 2) DETALLA" in (resultado.dictamen or "")
