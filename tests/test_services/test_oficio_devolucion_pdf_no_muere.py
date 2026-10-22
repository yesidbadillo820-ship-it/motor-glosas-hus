"""El oficio de devolución sale aunque algo del entorno esté dañado.

16-09-2026. Yesid, con la pantalla de Pre-auditoría → Oficios de devolución:
al pedir el PDF salía un aviso que decía **«No se pudo descargar»** y nada más.
Ni qué oficio, ni por qué, ni qué hacer. Con eso no se puede ni pedir ayuda.

Acá se prueban las dos mitades del arreglo:

  · el PDF no se cae por un adorno (el logo);
  · y cuando de verdad no se puede armar, el servidor dice POR QUÉ.
"""

from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from app.services import oficio_devolucion_pdf as modulo
from app.services.oficio_devolucion_pdf import generar_pdf_oficio_devolucion

UNA_FACTURA = [
    {
        "envio": "228254",
        "factura": "HUS405985",
        "fecha_factura": datetime(2026, 3, 28),
        "valor": 104300.0,
        "nit": "901037916",
        "entidad": "ADRES",
        "oficio": "FHUS-AS-I01390-26",
        "motivo_devolucion": "Falta el soporte de la historia clínica",
    }
]


def _armar(**cambios):
    datos = dict(
        consecutivo="DEV-PRE-AUD-0177-2026",
        fecha_generado=datetime(2026, 9, 16, 15, 41),
        numero_radicado="FHUS-AS-I01390-26",
        facturas=UNA_FACTURA,
        generado_por="ELIAS CARVAJAL",
        fecha_recibido=datetime(2026, 9, 16, 10, 0),
    )
    datos.update(cambios)
    return generar_pdf_oficio_devolucion(**datos)


@pytest.fixture
def logo(monkeypatch):
    """Deja poner cualquier archivo como logo del oficio."""

    def poner(contenido: bytes | None):
        carpeta = Path(tempfile.mkdtemp())
        ruta = carpeta / "logo.png"
        if contenido is not None:
            ruta.write_bytes(contenido)
        monkeypatch.setattr(modulo, "RUTA_LOGO", str(ruta))

    return poner


class TestElLogoNoTumbaElOficio:
    """El logo es un adorno. El oficio es el documento que se entrega."""

    def test_con_el_logo_bueno_sale(self):
        assert _armar().startswith(b"%PDF")

    def test_sin_logo_sale(self, logo):
        logo(None)
        assert _armar().startswith(b"%PDF")

    def test_con_el_logo_bajado_a_medias_sale_igual(self, logo):
        """Es lo que deja un autodespliegue que se cae a mitad de la bajada.

        Ya pasó en este repo: el PC quedó con archivos a medias. Un oficio de
        devolución no se puede perder por eso.
        """
        entero = Path("static/LOGO SINAC.png").read_bytes()
        logo(entero[:4000])
        assert _armar().startswith(b"%PDF")

    def test_con_el_logo_en_cero_bytes_sale_igual(self, logo):
        logo(b"")
        assert _armar().startswith(b"%PDF")

    def test_con_un_archivo_que_no_es_imagen_sale_igual(self, logo):
        logo(b"esto no es una imagen")
        assert _armar().startswith(b"%PDF")


class TestLoQueYaAguantaba:
    """Casos reales de la base que no pueden tumbar el documento."""

    def test_un_oficio_sin_facturas(self):
        assert _armar(facturas=[]).startswith(b"%PDF")

    def test_sin_fecha_de_recibido(self):
        assert _armar(fecha_recibido=None).startswith(b"%PDF")

    def test_sin_fecha_de_generado(self):
        assert _armar(fecha_generado=None).startswith(b"%PDF")

    def test_una_entidad_con_simbolos_raros(self):
        """«SALUD & VIDA», «IPS <LA PAZ>»: el PDF lee etiquetas, hay que escapar."""
        fila = dict(UNA_FACTURA[0], entidad="SALUD & VIDA <IPS>", factura="HUS1 & 2")
        assert _armar(facturas=[fila]).startswith(b"%PDF")


class TestLaObservacionLargaNoTumbaElOficio:
    """El caso de Yesid: un oficio —y solo ese— no abría el PDF.

    DEV-PRE-AUD-0178-2026, 12 facturas, $52.435.894. Los demás oficios abrían
    bien, así que no era el servidor ni la sesión: era algo de esos datos.
    Pasando unas 1.800 letras en una observación, la fila de esa factura quedaba
    más alta que la hoja y reportlab no podía armar el documento. Desde el
    21-10-2026 la fila se parte entre hojas (ver test_oficio_sale_completo.py).
    """

    def _con_motivo(self, texto, cuantas=1):
        filas = [
            dict(UNA_FACTURA[0], factura=f"HUS{405980 + i}", motivo_devolucion=texto)
            for i in range(cuantas)
        ]
        return _armar(facturas=filas)

    def test_una_observacion_de_ocho_mil_letras_sale(self):
        assert self._con_motivo("FALTA EL SOPORTE COMPLETO. " * 300).startswith(b"%PDF")

    def test_doce_facturas_con_observaciones_largas_salen(self):
        """Las 12 facturas del oficio que reportó Yesid."""
        assert self._con_motivo("FALTA EL SOPORTE COMPLETO. " * 93, cuantas=12).startswith(b"%PDF")

    def test_varias_observaciones_acumuladas_y_largas_salen(self):
        from app.services.oficio_devolucion_pdf import SEPARADOR_OBSERVACIONES

        muchas = SEPARADOR_OBSERVACIONES.join("OBSERVACION " * 200 for _ in range(6))
        assert self._con_motivo(muchas).startswith(b"%PDF")

    def test_cuando_se_recorta_el_oficio_lo_dice(self):
        """Un documento que se entrega no puede esconder que le falta texto.

        Solo pasa con un dato absurdo: más de MAX_LETRAS_MOTIVO (20.000) letras.
        """
        from app.services.oficio_devolucion_pdf import motivo_para_pdf

        salida = motivo_para_pdf("FALTA SOPORTE. " * 1500)
        assert "texto recortado" in salida
        assert "letras más en el sistema" in salida

    def test_una_observacion_normal_no_se_toca(self):
        from app.services.oficio_devolucion_pdf import motivo_para_pdf

        normal = "Falta el FURIPS y la epicrisis firmada por el médico tratante."
        assert motivo_para_pdf(normal) == normal


class TestLosDatosDeLaEntidadNoTumbanElOficio:
    """Los campos del cuadro vienen del archivo que manda la entidad.

    El PDF lee el texto como si fueran etiquetas: una entidad llamada
    «IPS <NUEVA> SAS», o un «&» suelto, tumbaba el oficio entero. El motivo ya
    se escapaba desde antes; los demás campos no.
    """

    @pytest.mark.parametrize(
        "veneno", ["<b sin cerrar", "</b>", "&#", "<br>", "<font", "a < b & c"]
    )
    @pytest.mark.parametrize("campo", ["entidad", "factura", "nit", "oficio", "envio"])
    def test_sale_igual(self, campo, veneno):
        fila = dict(UNA_FACTURA[0], **{campo: f"X {veneno} Y"})
        assert _armar(facturas=[fila]).startswith(b"%PDF")

    def test_un_campo_vacio_sale_como_raya(self):
        from app.services.oficio_devolucion_pdf import _texto_celda

        for vacio in (None, "", "   "):
            assert _texto_celda(vacio) == "—"
