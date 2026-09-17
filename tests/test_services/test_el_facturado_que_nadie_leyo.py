"""El panel y el cuadro de la tarifa decían cosas distintas del mismo dato.

17-09-2026, factura HUS0000548808 del DISPENSARIO MÉDICO, concepto 5 (TA2301,
CUPS 468013H, MOVILIZACIÓN DE INTESTINO GRUESO). En la misma pantalla, con dos
renglones de distancia:

    «Lo que usted va a auditar»
        Facturado por el HUS ....... no se pudo leer
        Objetado por la entidad .... no se pudo leer
        No se puede calcular la diferencia porque falta el valor facturado…

    «📋 Tarifa pactada encontrada en el contrato»
        Valor facturado HUS ........ $5.349.321
        Valor objetado EPS ......... $5.349.321
        El hospital facturó $5.349.321, MENOR al pactado. La glosa es
        INJUSTIFICADA.

Un auditor que ve a la misma pantalla afirmar y negar el mismo dato deja de
creerle a las dos mitades, y hace bien.

LA CAUSA. Hay dos consultas de tarifa. La PREVIA corre antes de la IA y nace
ciega a la plata del caso: entra con `valor_objetado=0.0` fijo. La segunda
corre después y sí tiene el objetado del formulario. El panel se armaba con la
ciega; el cuadro, con la que sabe. Ahora las dos mitades se arman con la misma.

LO QUE DESTAPA EL ARREGLO. Ese facturado tampoco se leyó de la factura: cuando
la glosa no lo trae, el motor lo supone igual a lo objetado —que es lo típico,
porque la entidad suele objetar el renglón completo—. Hasta hoy el supuesto se
perdía por el camino y el número salía en pantalla igual de firme que uno
leído, sosteniendo un «facturó menos de lo pactado, la glosa es injustificada»
que descansa sobre algo que nadie comprobó. El supuesto no se quita: se marca.
Es la regla de la casa —no inventar— aplicada a un número propio.
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.api.routers.analizar import _evidencia_de_la_tarifa
from app.services.tarifa_lookup_service import evaluar_glosa_tarifa
from app.utils.parsers_glosa import _generar_banner_tarifa_html


def _tarifa(**kw):
    defaults = {
        "id": 7,
        "eps": "DISPENSARIO",
        "codigo_cups": "468013",
        "codigo_ips": None,
        "descripcion": "MOVILIZACION DE INTESTINO GRUESO VIA ABIERTA",
        "contrato_numero": "CONTRATO 440-DIGSA-DMBUG-2025",
        "valor_pactado": 5_724_748.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "TARIFA PROPIA",
        "fuente_archivo": "PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX",
        "vigencia_desde": datetime(2025, 7, 31),
        "vigencia_hasta": datetime(2026, 7, 30),
        "activa": 1,
    }
    defaults.update(kw)
    return SimpleNamespace(**defaults)


def _db(tarifa):
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.first.return_value = tarifa
    db.query.return_value = q
    return db


# El concepto 5 tal como llega: la entidad objeta $5.349.321 y la glosa no dice
# cuánto se facturó.
def _caso_548808():
    return evaluar_glosa_tarifa(
        _db(_tarifa()),
        eps="DISPENSARIO",
        cups="468013H",
        valor_facturado=0.0,
        valor_objetado=5_349_321.0,
    )


class TestElSupuestoViajaConElNumero:
    def test_se_marca_cuando_el_facturado_se_supuso(self):
        r = _caso_548808()
        assert r["encontrada"]
        assert r["valor_facturado"] == 5_349_321.0, "El supuesto sigue siendo el mismo."
        assert r["facturado_asumido"] is True

    def test_no_se_marca_cuando_el_facturado_si_se_leyo(self):
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=5_100_000.0,
            valor_objetado=5_349_321.0,
        )
        assert r["valor_facturado"] == 5_100_000.0
        assert r["facturado_asumido"] is False

    def test_sin_objetado_no_hay_nada_que_suponer(self):
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=0.0,
            valor_objetado=0.0,
        )
        assert r["facturado_asumido"] is False
        assert not r["valor_facturado"]


class TestLaPantallaLoDice:
    def test_el_panel_lleva_la_marca(self):
        ev = _evidencia_de_la_tarifa(_caso_548808())
        assert ev is not None
        assert ev["las_cifras_del_caso"]["facturado_asumido"] is True

    def test_el_panel_no_la_pone_cuando_el_dato_se_leyo(self):
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=5_100_000.0,
            valor_objetado=5_349_321.0,
        )
        assert _evidencia_de_la_tarifa(r)["las_cifras_del_caso"]["facturado_asumido"] is False

    def test_el_cuadro_de_la_tarifa_tambien_lo_dice(self):
        html = _generar_banner_tarifa_html(_caso_548808())
        assert "5.349.321" in html
        assert "no se leyó de la factura" in html, (
            "El cuadro afirma el facturado con la misma firmeza que uno leído."
        )

    def test_el_cuadro_no_lo_dice_cuando_el_dato_se_leyo(self):
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=5_100_000.0,
            valor_objetado=5_349_321.0,
        )
        assert "no se leyó de la factura" not in _generar_banner_tarifa_html(r)


class TestLasDosMitadesDicenLoMismo:
    """Es el defecto que vio el auditor: el panel negaba lo que el cuadro
    imprimía, con dos renglones de distancia."""

    def test_el_panel_no_dice_que_falta_lo_que_el_cuadro_imprime(self):
        info = _caso_548808()
        ev = _evidencia_de_la_tarifa(info)
        html = _generar_banner_tarifa_html(info)

        faltan = ev["las_cifras_del_caso"]["no_se_pudo_leer"]
        assert "el valor objetado" not in faltan, (
            f"El panel dice que falta el objetado y el cuadro lo imprime: {faltan}"
        )
        assert "el valor facturado" not in faltan
        assert "5.349.321" in html
        assert ev["las_cifras_del_caso"]["objetado"] == 5_349_321.0
        assert ev["las_cifras_del_caso"]["facturado"] == 5_349_321.0

    def test_la_consulta_ciega_es_la_que_producia_el_hueco(self):
        """La previa entra con `valor_objetado=0.0` fijo. Contra ella el panel
        sí queda sin datos — por eso el panel no se puede armar con ella."""
        ciega = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=0.0,
            valor_objetado=0.0,
        )
        faltan = _evidencia_de_la_tarifa(ciega)["las_cifras_del_caso"]["no_se_pudo_leer"]
        assert "el valor objetado" in faltan and "el valor facturado" in faltan


class TestElCableado:
    """La prueba que habría cazado el defecto: no qué dice cada mitad por
    separado, sino CUÁL de las dos consultas termina pintando el panel.

    Las de arriba pasaban antes del arreglo — probaban los datos, no el
    cableado. El panel se armaba temprano, con la consulta ciega, y nadie lo
    volvía a tocar cuando aparecían las cifras de verdad.
    """

    GLOSA = (
        "TA2301 - Los cargos por otros procedimientos no quirúrgicos que vienen "
        "relacionados o justificados en los soportes de cobro presentan diferencias "
        "con los valores pactados - CUPS 468013H - MOVILIZACIÓN DE INTESTINO GRUESO "
        "VÍA ABIERTA - Valor objetado: $ 5.349.321"
    )

    def _panel_ciego(self):
        """Lo que el panel traía antes: armado sin la plata del caso."""
        ciega = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="468013H",
            valor_facturado=0.0,
            valor_objetado=0.0,
        )
        return _evidencia_de_la_tarifa(ciega)

    def test_el_panel_se_rearma_con_la_consulta_que_si_sabe(self):
        from app.api.routers.analizar import _agregar_banner_tarifa_post

        resultado = SimpleNamespace(
            codigo_glosa="TA2301",
            dictamen="<p>ARGUMENTACIÓN</p>",
            evidencia_tarifa=self._panel_ciego(),
        )
        assert (
            "el valor objetado"
            in resultado.evidencia_tarifa["las_cifras_del_caso"]["no_se_pudo_leer"]
        ), "El punto de partida tiene que ser el panel ciego."

        _agregar_banner_tarifa_post(
            _db(_tarifa()),
            resultado,
            "DISPENSARIO",
            self.GLOSA,
            "",
            5_349_321.0,
            0.0,
            "test",
        )

        cifras = resultado.evidencia_tarifa["las_cifras_del_caso"]
        assert cifras["objetado"] == 5_349_321.0, "El panel siguió ciego al objetado."
        assert cifras["no_se_pudo_leer"] == []
        assert cifras["facturado_asumido"] is True, (
            "El panel ya muestra el facturado, pero calla que lo supuso."
        )
        assert "5.349.321" in resultado.dictamen

    def test_si_no_hay_tarifa_el_panel_previo_no_se_pisa(self):
        """Sin fila en el contrato NI en el catálogo oficial del HUS no hay
        nada mejor que poner: se deja lo que estaba en vez de borrarlo."""
        from app.api.routers.analizar import _agregar_banner_tarifa_post

        previo = self._panel_ciego()
        resultado = SimpleNamespace(
            codigo_glosa="TA2301", dictamen="<p>X</p>", evidencia_tarifa=previo
        )
        _agregar_banner_tarifa_post(
            _db(None),
            resultado,
            "DISPENSARIO",
            "TA2301 - diferencias con lo pactado - CUPS 999999 - SERVICIO QUE NO "
            "ESTÁ EN NINGÚN CATÁLOGO - Valor objetado: $ 5.349.321",
            "",
            5_349_321.0,
            0.0,
            "test",
        )
        assert resultado.evidencia_tarifa is previo
        assert resultado.dictamen == "<p>X</p>", "No había con qué armar el cuadro."

    def test_una_glosa_que_no_es_de_tarifas_no_pasa_por_acá(self):
        from app.api.routers.analizar import _agregar_banner_tarifa_post

        previo = self._panel_ciego()
        resultado = SimpleNamespace(
            codigo_glosa="SO4201", dictamen="<p>X</p>", evidencia_tarifa=previo
        )
        _agregar_banner_tarifa_post(
            _db(_tarifa()), resultado, "DISPENSARIO", self.GLOSA, "", 5_349_321.0, 0.0, "test"
        )
        assert resultado.evidencia_tarifa is previo
        assert resultado.dictamen == "<p>X</p>"
