"""La evidencia de que el envío se subió a la plataforma (RF-13, 09-11-2026).

Yesid, 09-11-2026: la evidencia son «pantallazos, pdf y imagenes». Los nombres de
estas pruebas son los que salieron en la medición de ese día en el PC de cartera
(19.093 envíos de febrero a noviembre de `\\\\Prime\\radicacion_2026`), con los
números cambiados. Ningún dato de pacientes.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import evidencia_radicacion as ev

ENVIO = "237885"
FACTURAS = ["576677"]


@pytest.mark.parametrize(
    "nombre",
    [
        "Certificado_Carga_Soporte_20261105161338782_900006037.pdf",
        "Captura de pantalla 2026-11-05 161338.png",
        "Captura de pantalla (12).png",
        "Captura12.PNG",
        "Captura.PNG",
        "Correo de Hospital Universitario de Santander - Proceso en revisión Radicado No 123.pdf",
        "Correo de Hospital Universitario de Santander - Cargue exitoso_ 3 facturas procesadas.pdf",
        "Acta Radicacion RAD-1_2_3.pdf",
        "Acta Radicacion RAD-1_2_3 (1).pdf",
        "ActaRadicacionLight.pdf",
        "ConstanciaRadicacion12.pdf",
        "(2) Bandeja de entrada _ Correo _ SOGo.pdf",
        "Radicacion.pdf",
        "Reporte_Facturas_Radicadas_Cargue_1_2_3.pdf",
        "CertificadoRadicado.pdf",
        "reporte_radicado_99.pdf",
        "Certificado_1_2_3.pdf",
        "COMPROBANTE_FACTURA_CARGADA 4.pdf",
        "ResultadoCargue7.pdf",
        "CERTIFICADO.pdf",
        "Oficio de radicacion.pdf",
        "IMG_20261105.jpg",
    ],
)
def test_lo_que_dice_que_se_subio_es_evidencia(nombre):
    assert ev.clase_de_archivo(nombre, ENVIO, FACTURAS)[0] == ev.EVIDENCIA


@pytest.mark.parametrize(
    "nombre",
    [
        "ERROR-1.png",
        "ERROR-2.pdf",
        "ERRORES.pdf",
        "ERROR-5-CUV FALSE.png",
        "ERROR PLATAFORMA MINISTERIO.png",
        "Error CUV.PNG",
        "CUV-FALSE-ERROR-3.png",
        "ERROR-HUS576677.png",  # el error manda aunque traiga el número de la factura
    ],
)
def test_el_pantallazo_de_error_es_error(nombre):
    assert ev.clase_de_archivo(nombre, ENVIO, FACTURAS)[0] == ev.ERROR


@pytest.mark.parametrize(
    "nombre",
    [
        "OTROS.pdf",
        "FURIPS.pdf",
        "FURIPS.PDF",
        "HISTORIA CLINICA.pdf",
        "FACTURA.pdf",
        "Certificado de Furips.pdf",
        "Certificado de Rips.pdf",
        "VALIDADOR.pdf",
        "RELACION FACTURAS.pdf",
        "AUTORIZACION 5.pdf",
        "LISTA DE CHEQUEO.pdf",
        "PDFsam_merge.pdf",
        "ORDEN MEDICA.pdf",
        "CRC.PDF",
        "PDX.pdf",
        "Validador Archivos Rips.pdf",
        "HUWS576677.pdf",  # «HUS» mal escrito
        # Pasados a soporte el 09-11 sin preguntar: no dicen que algo se subió.
        "Resultado Validación.pdf",
        "VALIDACION-OK.pdf",
        "SOPORTES.PDF",
        "PARAFISCALES.pdf",
        "Formato de Devolucion.pdf",
        "fv09000060370002600484921.pdf",  # la factura de la DIAN
        "576677.pdf",  # el número de la factura sin «HUS»
        "576677-recibido.pdf",  # el comprobante de recibido de la factura
    ],
)
def test_el_soporte_sin_el_nombre_de_la_norma_no_es_evidencia(nombre):
    assert ev.clase_de_archivo(nombre, ENVIO, FACTURAS)[0] == ev.SOPORTE


@pytest.mark.parametrize(
    "nombre, motivo",
    [
        ("237885.pdf", ev.MOTIVO_NUMERO_DEL_ENVIO),
        ("238762653.pdf", ev.MOTIVO_OTRO_NUMERO),
        ("1-2.pdf", ev.MOTIVO_OTRO_NUMERO),
        ("HUS576677.png", ev.MOTIVO_IMAGEN_CON_FACTURA),
        ("NOTA AJUSTE HUS576677.png", ev.MOTIVO_IMAGEN_CON_FACTURA),
        ("Direccion de Sanidad Policia Nacional.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("CMVIQ123.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("Acta.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("reporte.html.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("ACTIVA IT.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("creandosoft__FCV.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("PLATAFORMA.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("ADRES.pdf", ev.MOTIVO_NOMBRE_MUDO),
        ("Conexiones Savia.pdf", ev.MOTIVO_NOMBRE_MUDO),
    ],
)
def test_lo_que_no_se_sabe_que_es_queda_por_aclarar(nombre, motivo):
    assert ev.clase_de_archivo(nombre, ENVIO, FACTURAS) == (ev.DUDOSO, motivo)


def test_el_recibido_con_otro_numero_no_se_adivina():
    """«238000-recibido.pdf» puede ser el acuse de la entidad: no se dice que es
    un soporte si el número no es el de la factura."""
    assert ev.clase_de_archivo("238000-recibido.pdf", ENVIO, FACTURAS)[0] == ev.DUDOSO


@pytest.mark.parametrize(
    "nombre",
    [
        "FEV_900006037_HUS576677.pdf",
        "HEV_900006037_HUS576677.pdf",
        "PDE_900006037_HUS576677.PDF",
        "900006037_HUS_576677.pdf",
        "HUS576677.zip",
        "HUS576677.xml",
        "Rips_HUS576677.json",
        "Thumbs.db",
        "ad09000060370002600484921.xml",
    ],
)
def test_el_paquete_de_la_factura_no_cuenta(nombre):
    assert ev.clase_de_archivo(nombre, ENVIO, FACTURAS) is None


class TestElVeredictoDelEnvio:
    def test_el_envio_del_ejemplo_de_yesid_tiene_evidencia(self):
        """ALIANZA MEDELLIN\\KARIN\\ENV-237885-OK-C, el listado que mandó el 09-11."""
        nombres = [
            "Certificado_Carga_Soporte_20261105161338782_900006037.pdf",
            "CRC_900006037_HUS576677.PDF",
            "DQX_900006037_HUS576677.pdf",
            "FEV_900006037_HUS576677.pdf",
            "HEV_900006037_HUS576677.pdf",
            "HUS576677.zip",
            "PDE_900006037_HUS576677.PDF",
        ]
        v = ev.veredicto_del_envio(nombres, ENVIO, FACTURAS)
        assert v.estado == ev.CON_EVIDENCIA
        assert v.archivo == "Certificado_Carga_Soporte_20261105161338782_900006037.pdf"

    def test_el_soat_con_soportes_sueltos_no_tiene_evidencia(self):
        """El caso que la primera medición contaba mal: MUNDIAL DE SEGUROS salía
        con evidencia por su FURIPS.pdf y su HISTORIA CLINICA.pdf."""
        v = ev.veredicto_del_envio(
            ["FURIPS.pdf", "HISTORIA CLINICA.pdf", "FACTURA.pdf", "OTROS.pdf"], ENVIO, FACTURAS
        )
        assert v.estado == ev.SIN_EVIDENCIA
        assert len(v.soportes_sin_norma) == 4

    def test_la_evidencia_manda_sobre_el_error(self):
        """Un error y después el cargue bueno: se subió."""
        v = ev.veredicto_del_envio(["ERROR-1.png", "Captura.PNG"], ENVIO, FACTURAS)
        assert v.estado == ev.CON_EVIDENCIA and v.tiene_error

    def test_solo_el_error(self):
        v = ev.veredicto_del_envio(["ERROR-5-CUV FALSE.png", "FEV_900006037_HUS576677.pdf"])
        assert v.estado == ev.SOLO_ERROR and v.archivo == "ERROR-5-CUV FALSE.png"

    def test_lo_dudoso_queda_por_aclarar(self):
        v = ev.veredicto_del_envio(["237885.pdf"], ENVIO, FACTURAS)
        assert v.estado == ev.POR_ACLARAR and v.dudosos == ["237885.pdf"]

    def test_sin_nada(self):
        v = ev.veredicto_del_envio([], ENVIO, FACTURAS)
        assert v.estado == ev.SIN_EVIDENCIA and v.archivo == ""


class TestLaCarpetaDelEnvio:
    def test_ruta_del_pc(self):
        carpeta = (
            r"\\Prime\radicacion_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION"
            r"\ALIANZA MEDELLIN\KARIN\ENV-237885-OK-C\HUS576677"
        )
        assert ev.carpeta_del_envio(carpeta) == (
            r"\\Prime\radicacion_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION"
            r"\ALIANZA MEDELLIN\KARIN\ENV-237885-OK-C"
        )
        assert ev.numero_del_envio(ev.carpeta_del_envio(carpeta)) == "237885"
        assert ev.dice_ok(ev.carpeta_del_envio(carpeta))

    def test_sin_envio(self):
        assert ev.carpeta_del_envio("/y/3. MARZO 2026/FAMISANAR/04-03-2026/HUS1") is None
        assert not ev.dice_ok("/y/ENV-240001")


class TestListarLosEnvios:
    def _arbol(self, tmp_path: Path) -> Path:
        env = tmp_path / "ENV-237885-OK-C"
        (env / "HUS576677").mkdir(parents=True)
        (env / "PANTALLAZOS").mkdir()
        (env / "Certificado_Carga_Soporte_1_900006037.pdf").write_text("x")
        (env / "HUS576677" / "FEV_900006037_HUS576677.pdf").write_text("x")
        (env / "PANTALLAZOS" / "Captura.PNG").write_text("x")
        return env

    def test_lee_el_envio_y_sus_subcarpetas(self, tmp_path):
        env = self._arbol(tmp_path)
        nombres, ilegibles = ev.listar_envios([str(env)])
        assert sorted(nombres[str(env)]) == [
            "Captura.PNG",
            "Certificado_Carga_Soporte_1_900006037.pdf",
            "FEV_900006037_HUS576677.pdf",
        ]
        assert not ilegibles

    def test_no_vuelve_a_leer_lo_que_ya_se_listo(self, tmp_path):
        """La carpeta de la factura ya la listó el informe: se toma de ahí."""

        class _A:
            def __init__(self, nombre):
                self.nombre = nombre

        env = self._arbol(tmp_path)
        ya = {str(env / "HUS576677"): [_A("DE_LA_LISTA_DEL_INFORME.pdf")]}
        nombres, _ = ev.listar_envios([str(env)], ya)
        assert "DE_LA_LISTA_DEL_INFORME.pdf" in nombres[str(env)]
        assert "FEV_900006037_HUS576677.pdf" not in nombres[str(env)]

    def test_el_envio_que_ya_no_existe_se_dice(self, tmp_path):
        nombres, ilegibles = ev.listar_envios([str(tmp_path / "ENV-1-OK")])
        assert not nombres and "Ya no existe" in ilegibles[str(tmp_path / "ENV-1-OK")]
