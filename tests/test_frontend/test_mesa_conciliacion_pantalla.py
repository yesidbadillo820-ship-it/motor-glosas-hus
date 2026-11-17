"""La mesa de conciliación en pantalla (07-09-2026).

El acta se arma, se queda en el motor y se trabaja acá renglón por renglón
durante la audiencia. Lo que estas pruebas cuidan es lo que se rompe en una
mesa de verdad, con cien renglones y una EPS del otro lado:

  · que la plata se muestre con el formato único del hospital;
  · que los renglones que necesitan a una persona **se vean**;
  · que la tabla ancha se recorra en su propia caja y no desborde la página;
  · que una mesa cerrada no se pueda editar por accidente;
  · y que el panel que ya existía siga en su sitio.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    """El cuerpo de una función del index, para mirarla de cerca.

    Se corta en la función SIGUIENTE, no a tantos caracteres: con un tope
    fijo, agregarle una línea a la función deja el resto fuera y las
    pruebas de «esto no aparece» (`toLocaleString`) pasan sin haber mirado
    el trozo donde podría estar.
    """
    i = HTML.index(f"function {nombre}(")
    fin = HTML.find("\nfunction ", i + 1)
    return HTML[i:fin] if fin != -1 else HTML[i:]


class TestLaMesaLlamaLoQueExiste:
    @pytest.mark.parametrize(
        "ruta",
        [
            "'/conciliaciones/mesa/abrir'",
            "'/conciliaciones/mesa?limite=50'",
            "'/conciliaciones/mesa/' + MESA.id + '/acta.xlsx'",
            "'/conciliaciones/mesa/' + MESA.id + '/cerrar'",
        ],
    )
    def test_las_rutas_estan_escritas_como_las_sirve_el_motor(self, ruta):
        assert ruta in HTML

    def test_guardar_un_renglon_va_por_patch(self):
        cuerpo = _funcion("_mesaGuardar")
        assert "'/conciliaciones/mesa/' + MESA.id + '/linea/'" in cuerpo
        assert "method:'PATCH'" in cuerpo


class TestLoQueVeElAuditor:
    def test_la_plata_usa_el_formato_unico(self):
        """Regla del repo: fmtCOP, nunca un toLocaleString suelto."""
        for fn in ("mesaFilaHtml", "mesaCifras"):
            cuerpo = _funcion(fn)
            assert "fmtCOP(" in cuerpo, f"{fn} no usa fmtCOP"
            assert "toLocaleString" not in cuerpo, f"{fn} formatea la plata a mano"

    def test_los_renglones_que_faltan_decidir_se_marcan(self):
        cuerpo = _funcion("mesaFilaHtml")
        assert "falta" in cuerpo and "l.aviso" in cuerpo
        assert ".mesa-tabla tr.falta{" in HTML, "sin el color, la marca no se ve"

    def test_el_pendiente_se_ve_distinto_en_cero_que_en_rojo(self):
        assert ".mesa-pend-0{" in HTML and ".mesa-pend-x{" in HTML
        # Desde el 06-10-2026 el pendiente se muestra en la celda del
        # ratificado, que se calcula solo: «sin decidir», el valor, o lo que
        # se repartió de más.
        assert "mesaCeldaRatificado(l)" in _funcion("mesaFilaHtml")
        assert "mesa-pend-" in _funcion("mesaCeldaRatificado")

    def test_el_texto_del_servicio_no_estira_la_tabla(self):
        """Una descripción de glosa es larguísima: se corta y se ve completa
        al pasar el mouse."""
        assert ".mesa-tabla .serv{" in HTML
        assert "text-overflow:ellipsis" in HTML[HTML.index(".mesa-tabla .serv{") :][:200]
        assert 'class="serv" title=' in _funcion("mesaFilaHtml")


class TestLaTablaAnchaNoRompeLaPagina:
    def test_se_recorre_dentro_de_su_caja(self):
        regla = HTML[HTML.index(".mesa-tabla-wrap{") :][:160]
        assert "overflow:auto" in regla, "la tabla tiene doce columnas: sin esto desborda la página"
        assert "max-height" in regla, "sin tope de alto se pierde el encabezado en una mesa larga"

    def test_el_encabezado_se_queda_fijo(self):
        """Con cien renglones, sin encabezado fijo no se sabe qué columna se
        está llenando."""
        regla = HTML[HTML.index(".mesa-tabla th{") :][:160]
        assert "position:sticky" in regla


class TestUnaMesaCerradaNoSeToca:
    def test_los_campos_quedan_deshabilitados(self):
        cuerpo = _funcion("mesaFilaHtml")
        assert "cerrada" in cuerpo and "disabled" in cuerpo

    def test_y_los_botones_de_un_clic_desaparecen(self):
        """Dejarlos puestos invita a tocar algo que el motor va a rechazar."""
        assert "cerrada ? '' : '<div class=\"mesa-todo\">" in _funcion("mesaFilaHtml")

    def test_cerrar_avisa_lo_que_queda_sin_repartir(self):
        # 17-11-2026: la frase vive en `mesaAvisoAlCerrar`, que se prueba sola
        # (tests/test_frontend/test_lo_que_faltaba_de_la_cadena.py).
        cuerpo = _funcion("mesaCerrar")
        assert "mesaAvisoAlCerrar(MESA.resumen)" in cuerpo and "confirm(" in cuerpo
        assert "sin_repartir" in _funcion("mesaAvisoAlCerrar")


class TestNoSeLlevoPorDelanteLoQueYaEstaba:
    @pytest.mark.parametrize("fn", ["actaxRevisar", "actaxOptimizar", "armarVer", "armarDescargar"])
    def test_los_paneles_anteriores_siguen(self, fn):
        assert f"function {fn}" in HTML

    def test_el_area_de_conciliacion_sigue_scrolleando(self):
        """El arreglo del scroll no puede perderse al agregar la mesa."""
        regla = re.search(r"\.concil-area\{([^}]*)\}", HTML).group(1)
        assert "overflow-y:auto" in regla and "flex:1" in regla


def _llamadas_a_toast(texto: str) -> list[list[str]]:
    """Los datos de cada toast(...) del texto, separados por las comas de
    primer nivel (las de adentro de otra llamada o de un texto no cuentan)."""
    llamadas = []
    for m in re.finditer(r"\btoast\(", texto):
        nivel, actual, datos, comillas = 0, "", [], None
        for c in texto[m.end() :]:
            if comillas:
                actual += c
                if c == comillas:
                    comillas = None
                continue
            if c in "'\"":
                comillas = c
            elif c == "(":
                nivel += 1
            elif c == ")":
                if nivel == 0:
                    break
                nivel -= 1
            elif c == "," and nivel == 0:
                datos.append(actual.strip())
                actual = ""
                continue
            actual += c
        datos.append(actual.strip())
        llamadas.append(datos)
    return llamadas


class TestLoQueEncontroElInventarioDel24_10:
    """Inventario con evidencia del 24-10-2026 (pantalla de Conciliación)."""

    def test_la_factura_queda_a_la_vista_al_recorrer_la_tabla(self):
        """A 1366 px la tabla mide casi el doble que su caja: al escribir en
        «Acepta IPS» no se veía de qué factura era el renglón. Comprobado en
        Chromium: corrida la tabla 900 px, ítem y factura siguen a la vista."""
        assert (
            ".mesa-tabla th:nth-child(-n+3),.mesa-tabla tr:not(.mesa-detalle) td:nth-child(-n+3){position:sticky"
            in HTML
        )
        assert "left:84px" in HTML  # la factura empieza después de ▸ (30) e ítem (54)
        # El renglón que pide una persona sigue en ámbar también en las fijas.
        assert ".mesa-tabla tr.falta td:nth-child(-n+3){background:color-mix(" in HTML

    def test_en_modo_oscuro_las_tarjetas_no_quedan_blancas(self):
        assert "body.dark #p-conciliacion .form-card{background:var(--bg-card)}" in HTML

    def test_los_botones_secundarios_no_se_ven_como_los_principales(self):
        assert "#p-conciliacion .btn-ghost.btn-sm{background:transparent" in HTML
        # «Quitar» (sin mallas escogidas) no ocupa lugar.
        assert "#p-conciliacion .btn[hidden]{display:none}" in HTML

    @pytest.mark.parametrize(
        "nombre", ["mesaVisorDescargar", "mesaBajarSoporte", "mesaQuitarSoporte"]
    )
    def test_los_errores_de_los_soportes_salen_como_error(self, nombre):
        """Antes: toast('…', 'error') con dos datos, así que salía como aviso
        informativo azul con la palabra «error» suelta y un «HTTP 404»."""
        cuerpo = _funcion(nombre)
        llamadas = _llamadas_a_toast(cuerpo)
        assert llamadas, nombre
        # Todos con sus tres datos (título, mensaje y tipo)…
        assert all(len(datos) == 3 for datos in llamadas), (nombre, llamadas)
        # …y los de esta función, que avisan que algo no se hizo, como error.
        assert any(datos[2] == "'error'" for datos in llamadas), (nombre, llamadas)
        assert "HTTP ' + r.status" not in cuerpo

    def test_si_no_se_guardan_los_datos_del_acta_se_dice_junto_a_ellos(self):
        """El aviso salía en el pie de la mesa, 380 px por debajo de la
        pantalla: el gestor creía que había guardado el NIT o el periodo."""
        aviso = _funcion("mesaAvisarDatosNoGuardados")
        assert "getElementById('mesa-d-archivo')" in aviso
        assert "toast('No se guardaron los datos del acta', detalle, 'error')" in aviso
        guardar = _funcion("_mesaGuardarDatosActa")
        assert guardar.count("mesaAvisarDatosNoGuardados(") == 2  # error del motor y de conexión
