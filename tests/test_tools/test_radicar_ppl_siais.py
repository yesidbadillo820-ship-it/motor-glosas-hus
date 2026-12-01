"""`tools/radicar_ppl_siais.py`: el robot que contesta en SIAIS (PPL) lo que tiene el motor.

30-11-2026. Las reglas las escogió Yesid ese día (OT-13): contestar por «Individual», no
subir lo que pase de 2.000 caracteres, adjuntar el PDF del motor, y el valor sustentado es
la glosa menos lo aceptado. Aquí se prueba lo que no necesita el portal: cómo se emparejan
los renglones de SIAIS con los del motor, qué se deja para revisar y qué lee del motor.
La parte del navegador se prueba con el piloto de un renglón, contra SIAIS de verdad.

Los renglones de SIAIS imitan los de la HUS0000577048 (los valores y los códigos); los
textos y la factura del motor son inventados.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "tools") not in sys.path:
    sys.path.insert(0, str(RAIZ / "tools"))
robot = importlib.import_module("radicar_ppl_siais")

TEXTO = "ESE HUS NO ACEPTA LA GLOSA. " + "SE DOCUMENTA EN LA HISTORIA CLÍNICA. " * 5


def _r(codigo: str, valor: int, texto: str = TEXTO, **mas) -> "robot.Respuesta":
    datos = dict(codigo_respuesta="RE9901", valor_aceptado=0)
    datos.update(mas)
    return robot.Respuesta(
        concepto_id=None, codigo_glosa=codigo, valor_glosa=valor, texto=texto, **datos
    )


def _fila(i: int, codigo: str, valor: str, fac: str = "-HUS577048") -> list[str]:
    return [
        fac,
        "$ 35.324.779,00",
        "VCO-FIDUPREVISORA-2024-R1-18931",
        f"{codigo}-APOYO DIAGNÓSTICO",
        valor,
        "10/22",
        "CC - Cédula de Ciudadanía",
        "13243320",
    ]


SIAIS_577048 = [
    _fila(0, "CL0101", "$ 1.315.200,00"),
    _fila(1, "CL0101", "$ 2.027.620,00"),
    _fila(2, "CL0801", "$ 1.034.000,00"),
    _fila(3, "CL0801", "$ 105.602,00"),
    _fila(4, "CL0801", "$ 218.145,00"),
    _fila(5, "CL0801", "$ 90.728,00"),
]


def _filas(celdas: list[list[str]]) -> list:
    return [robot.fila_de_siais(i, c) for i, c in enumerate(celdas)]


class TestLosDatosDeSiais:
    def test_la_factura_se_compara_sin_ceros_ni_guion(self):
        assert robot.factura_corta("HUS0000577048") == "HUS577048"
        assert robot.factura_corta("-HUS577048") == "HUS577048"
        assert robot.factura_corta("HUS577048-13243320") == "HUS577048"
        assert robot.factura_corta("") == ""

    def test_los_pesos_de_siais(self):
        assert robot.pesos("$ 1.315.200,00") == 1315200
        assert robot.pesos("$ 90.728,00") == 90728
        assert robot.pesos(2027620.0) == 2027620
        assert robot.pesos("") is None

    def test_un_renglon_de_la_tabla(self):
        f = robot.fila_de_siais(3, SIAIS_577048[3])
        assert (f.factura, f.codigo_glosa, f.valor_glosa, f.indice) == (
            "HUS577048",
            "CL0801",
            105602,
            3,
        )

    def test_la_tabla_vacia_no_es_un_renglon(self):
        assert robot.fila_de_siais(0, ["Ningún dato disponible en esta tabla"]) is None

    def test_el_codigo_de_respuesta_se_busca_en_la_lista_de_siais(self):
        opciones = {
            "4": "RE9602 - GLOSA O DEVOLUCIÓN INJUSTIFICADA.",
            "8": "RE9901 - GLOSA NO ACEPTADA Y SUBSANADA EN SU TOTALIDAD.",
            "7": "RE9801 - GLOSA PARCIALMENTE ACEPTADA Y SUBSANADA PARCIALMENTE.",
        }
        assert robot.id_del_codigo(opciones, "RE9901") == "8"
        assert robot.id_del_codigo(opciones, "re9801") == "7"
        assert robot.id_del_codigo(opciones, "RE2201") is None


class TestQueSeSube:
    def test_la_respuesta_normal_se_sube(self):
        assert _r("CL0101", 1315200).por_que_no() == ""

    def test_mas_de_2000_caracteres_queda_para_revisar_y_no_se_corta(self):
        r = _r("TA0601", 200, texto="X" * 2001)
        assert "2.001 caracteres" in r.por_que_no()
        assert r.texto == "X" * 2001

    def test_2000_justos_si_caben(self):
        assert _r("TA0601", 200, texto="X" * 2000).por_que_no() == ""

    def test_sin_escrito_o_sin_codigo(self):
        assert "Analizar" in _r("CL0801", 100, texto="").por_que_no()
        assert "código de respuesta" in _r("CL0801", 100, codigo_respuesta="").por_que_no()
        assert "corto" in _r("CL0801", 100, texto="NO ACEPTA").por_que_no()

    def test_lo_aceptado_tiene_que_cuadrar_con_el_codigo(self):
        assert "pide $0" in _r("CL0801", 100, valor_aceptado=50).por_que_no()
        assert _r("CL0801", 100, codigo_respuesta="RE9702", valor_aceptado=100).por_que_no() == ""
        assert "aceptar todo" in _r("CL0801", 100, codigo_respuesta="RE9702").por_que_no()
        assert _r("CL0801", 100, codigo_respuesta="RE9801", valor_aceptado=40).por_que_no() == ""
        assert "entre $0" in _r("CL0801", 100, codigo_respuesta="RE9801").por_que_no()

    def test_un_codigo_que_siais_no_llena_solo(self):
        assert "no sabe llenar RE2201" in _r("CL0801", 100, codigo_respuesta="RE2201").por_que_no()

    def test_lo_que_el_motor_frena_no_se_sube(self):
        r = _r("CL0801", 100, motivo_motor="el motor lo tiene NO LISTO")
        assert r.por_que_no() == "el motor lo tiene NO LISTO"


class TestEmparejar:
    def test_la_hus0000577048_se_contesta_entera(self):
        motor = [
            _r("CL0101", 2027620, "UCI. " + TEXTO),
            _r("CL0101", 1315200, "HABITACION. " + TEXTO),
            _r("CL0801", 90728, "HEMOGLOBINA. " + TEXTO),
            _r("CL0801", 218145, "B12 Y FOLICO. " + TEXTO),
            _r("CL0801", 105602, "B12 Y FOLICO. " + TEXTO),
            _r("CL0801", 1034000, "TOMOGRAFIA. " + TEXTO),
        ]
        plan = robot.emparejar(_filas(SIAIS_577048), motor, "HUS0000577048")
        assert [p.se_contesta for p in plan.pasos] == [True] * 6
        # Cada renglón de SIAIS se lleva el texto de su renglón del motor.
        por_valor = {p.fila.valor_glosa: p.respuesta.texto.split(".")[0] for p in plan.pasos}
        assert por_valor[2027620] == "UCI"
        assert por_valor[1315200] == "HABITACION"
        assert por_valor[1034000] == "TOMOGRAFIA"
        assert plan.sin_renglon_en_siais == []

    def test_renglones_iguales_con_la_misma_respuesta_se_contestan(self):
        siais = _filas([_fila(0, "TA0601", "$ 200,00"), _fila(1, "TA0601", "$ 200,00")])
        plan = robot.emparejar(siais, [_r("TA0601", 200), _r("TA0601", 200)], "HUS577048")
        assert [p.se_contesta for p in plan.pasos] == [True, True]

    def test_renglones_iguales_con_respuestas_distintas_no_se_adivinan(self):
        siais = _filas([_fila(0, "TA0601", "$ 200,00"), _fila(1, "TA0601", "$ 200,00")])
        motor = [_r("TA0601", 200, "A " + TEXTO), _r("TA0601", 200, "B " + TEXTO)]
        plan = robot.emparejar(siais, motor, "HUS577048")
        assert not any(p.se_contesta for p in plan.pasos)
        assert "respuestas distintas" in plan.pasos[0].motivo

    def test_si_la_cuenta_no_cuadra_queda_para_revisar(self):
        siais = _filas([_fila(0, "TA0601", "$ 200,00"), _fila(1, "TA0601", "$ 200,00")])
        plan = robot.emparejar(siais, [_r("TA0601", 200)], "HUS577048")
        assert not any(p.se_contesta for p in plan.pasos)
        assert "SIAIS trae 2" in plan.pasos[0].motivo

    def test_lo_que_no_esta_en_el_motor_ni_el_renglon_de_otra_factura(self):
        siais = _filas(
            [_fila(0, "SO0801", "$ 81.300,00"), _fila(1, "CL0801", "$ 90.728,00", "-HUS577320")]
        )
        plan = robot.emparejar(siais, [_r("CL0801", 90728)], "HUS0000577048")
        assert "no tiene un renglón" in plan.pasos[0].motivo
        assert "HUS577320" in plan.pasos[1].motivo
        assert not any(p.se_contesta for p in plan.pasos)

    def test_lo_que_esta_en_el_motor_y_no_en_siais_se_avisa(self):
        siais = _filas([_fila(0, "CL0801", "$ 90.728,00")])
        motor = [_r("CL0801", 90728), _r("CL0101", 2027620)]
        plan = robot.emparejar(siais, motor, "HUS577048")
        assert [r.codigo_glosa for r in plan.sin_renglon_en_siais] == ["CL0101"]

    def test_mientras_se_contestan_los_iguales_la_cuenta_sigue_cuadrando(self):
        motor = [_r("TA0601", 200), _r("TA0601", 200), _r("TA0201", 14228)]
        # Ya se contestó uno de los dos TA0601: SIAIS muestra uno solo.
        siais = _filas([_fila(0, "TA0601", "$ 200,00"), _fila(1, "TA0201", "$ 14.228,00")])
        quedan = robot.pendientes(motor, {("TA0601", 200): 1})
        plan = robot.emparejar(siais, quedan, "HUS577048")
        assert [p.se_contesta for p in plan.pasos] == [True, True]
        assert len(quedan) == 2


# ── Lo que lee del motor (factura inventada de las pruebas de pegar escritos) ──

from tests.test_tools.test_pegar_escritos_en_el_motor import (  # noqa: E402
    ESCRITO_IA,
    FACTURA,
    db,  # noqa: F401  (el fixture)
    factura,  # noqa: F401  (el fixture)
)


class TestLoQueLeeDelMotor:
    def test_lee_cada_renglon_con_su_escrito_codigo_y_valor(self, db, factura):  # noqa: F811
        libro, respuestas = robot.respuestas_del_motor(db, FACTURA)
        assert libro.id == factura.libro.id
        assert [(r.codigo_glosa, r.valor_glosa) for r in respuestas] == [
            ("SO3601", 50000),
            ("SO3601", 10000),
            ("FA0601", 20000),
            ("SO3601", 15000),
        ]
        con_escrito = [r for r in respuestas if r.texto]
        assert len(con_escrito) == 3
        assert all(r.texto.strip() == ESCRITO_IA for r in con_escrito)
        assert all(r.codigo_respuesta == "RE9901" for r in con_escrito)
        assert all(r.valor_aceptado == 0 for r in con_escrito)
        # El FA0601 no se analizó: queda para revisar con el motivo.
        sin = respuestas[2]
        assert sin.texto == "" and "Analizar" in sin.por_que_no()

    def test_lo_que_el_motor_tiene_no_listo_no_se_sube(self, db, factura):  # noqa: F811
        from app.services import veredicto_guardado as vg

        factura.origen.veredicto_radicar = vg.NO_LISTO
        db.commit()
        _, respuestas = robot.respuestas_del_motor(db, FACTURA)
        assert "NO LISTO" in respuestas[0].por_que_no()

    def test_arma_el_pdf_radicable_de_la_factura(self, db, factura, tmp_path):  # noqa: F811
        ruta = robot.guardar_el_pdf(db, factura.libro, tmp_path / "PPL SIAIS")
        assert ruta.name == f"{FACTURA}.pdf"
        assert ruta.read_bytes()[:4] == b"%PDF"


def test_el_chrome_del_robot_abre_siais_y_conserva_crlf():
    cmd = (RAIZ / "tools" / "ABRIR_CHROME_SIAIS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    texto = cmd.decode("utf-8")
    assert "https://siais.fiduprevisora.danteti.co/login" in texto
    assert "--remote-debugging-port=9222" in texto
    assert "sia.adres" not in texto


@pytest.mark.parametrize("bandera", ["--aplicar", "--max-renglones"])
def test_sin_aplicar_solo_ensaya_y_el_piloto_existe(bandera):
    fuente = (RAIZ / "tools" / "radicar_ppl_siais.py").read_text(encoding="utf-8")
    assert bandera in fuente
    assert "ENSAYO, no se toca nada" in fuente


# ── Esperar a SIAIS (01-12-2026: el ensayo paró sin decir qué veía) ───────────


class _Pestana:
    def __init__(self, url: str, tabla: bool = False, escogida: str = ""):
        self.url, self._tabla, self._factura = url, tabla, escogida

    def locator(self, _sel):
        return type("L", (), {"count": lambda s: 1 if self._tabla else 0})()

    def evaluate(self, _js):
        return self._factura


def _chrome(*pestanas):
    return type("B", (), {"contexts": [type("C", (), {"pages": list(pestanas)})()]})()


class _Reloj:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.t += s


class TestEsperarASiais:
    def test_con_la_factura_escogida_sigue_de_una(self):
        pg = _Pestana(
            "https://siais.fiduprevisora.danteti.co/disan/respuesta", True, "HUS577048-13243320"
        )
        assert robot.pagina_de_siais(_chrome(pg), "HUS0000577048") is pg

    @pytest.mark.parametrize(
        "pestanas,dice",
        [
            ((_Pestana("chrome://newtab/"),), "ninguna es de SIAIS"),
            ((_Pestana("https://siais.fiduprevisora.danteti.co/login"),), "inicie sesión"),
            (
                (_Pestana("https://siais.fiduprevisora.danteti.co/disan/inicio"),),
                "no en «Respuesta Glosa",
            ),
            (
                (_Pestana("https://siais.fiduprevisora.danteti.co/disan/r", True, ""),),
                "«ninguna»",
            ),
            (
                (_Pestana("https://siais.fiduprevisora.danteti.co/disan/r", True, "HUS577320-1"),),
                "«HUS577320»",
            ),
        ],
    )
    def test_si_no_esta_lista_espera_y_dice_que_ve(self, pestanas, dice, capsys):
        reloj = _Reloj()
        with pytest.raises(robot.SinSiais) as e:
            robot.pagina_de_siais(
                _chrome(*pestanas), "HUS0000577048", 2, dormir=reloj.dormir, reloj=reloj
            )
        assert dice in str(e.value)
        assert "Pasaron 2 minutos" in str(e.value)
        assert reloj.t >= 120
        assert "Esperando:" in capsys.readouterr().out

    def test_sigue_cuando_el_auditor_escoge_la_factura(self):
        pg = _Pestana("https://siais.fiduprevisora.danteti.co/disan/r", True, "")
        reloj = _Reloj()

        def dormir(s):
            reloj.dormir(s)
            pg._factura = "HUS577048-13243320"

        assert (
            robot.pagina_de_siais(_chrome(pg), "HUS0000577048", 5, dormir=dormir, reloj=reloj) is pg
        )
        assert reloj.t == 30


def test_la_ventana_se_abre_con_el_boton_del_libro_y_no_con_el_renglon():
    """01-12-2026: el piloto paró con «No se abrió "Responder glosa"». En SIAIS el clic en
    el renglón solo lo selecciona; la ventana la abre el botón del libro (📖), que la
    página trae como `buttons-prestador-create` sobre la tabla."""
    fuente = (RAIZ / "tools" / "radicar_ppl_siais.py").read_text(encoding="utf-8")
    assert robot.BOTON_RESPONDER == (
        "a.buttons-prestador-create[aria-controls='tableIndexRespuesta']"
    )
    abrir = fuente[fuente.index("def abrir_la_ventana") : fuente.index("def contestar")]
    assert '"selected" not in' in abrir and "boton.first.click()" in abrir
    assert "abrir_la_ventana(page, paso.fila.indice)" in fuente


# ── La evidencia del cargue (G-30, 01-12-2026) ───────────────────────────────
# Yesid, después de contestar 4 renglones de la HUS0000577048 con el robot: «pero no me
# esta sacando pantallazos de evidencia del cargue me saco fue un cvs». Sin pantallazo,
# un cargue queda SIN EVIDENCIA (G-30).


class _Pantalla:
    """Una pestaña que toma pantallazos (o que falla al tomarlos)."""

    def __init__(
        self,
        url: str = "https://siais.fiduprevisora.danteti.co/disan/respuesta",
        falla=False,
        se_ve=True,
    ):
        self.url, self.falla, self.tomados = url, falla, []
        self.se_ve, self.acciones = se_ve, []

    def evaluate(self, guion, dato=None):
        if "RegExp" in guion:  # ¿se ve la factura?
            return self.se_ve
        self.acciones.append(dato[0])  # lo que el robot le pide a las tablas de SIAIS
        return [] if dato[0] == "tablas" else True

    def bring_to_front(self):
        return None

    def screenshot(self, path):
        if self.falla:
            raise RuntimeError("el Chrome del robot se cerró")
        Path(path).write_bytes(b"png")
        self.tomados.append(path)


class TestLaEvidencia:
    def test_el_nombre_dice_la_factura_el_renglon_y_que_muestra(self):
        nombre = robot.nombre_de_la_evidencia("HUS0000577048", "CL0801", 1034000, "cierre")
        assert nombre == "HUS0000577048_CL0801_1034000_cierre"

    def test_un_pantallazo_no_pisa_otro(self, tmp_path):
        pg = _Pantalla()
        a = robot.pantallazo(pg, tmp_path, "HUS0000577048_CL0801_90728_cierre")
        b = robot.pantallazo(pg, tmp_path, "HUS0000577048_CL0801_90728_cierre")
        assert a.name == "HUS0000577048_CL0801_90728_cierre.png"
        assert b.name == "HUS0000577048_CL0801_90728_cierre_2.png"
        assert a.exists() and b.exists()

    def test_si_no_se_puede_tomar_lo_dice_y_no_da_una_ruta(self, tmp_path, capsys):
        assert robot.pantallazo(_Pantalla(falla=True), tmp_path, "X_cierre") is None
        assert "no se pudo tomar el pantallazo" in capsys.readouterr().out

    def test_contestar_toma_el_de_antes_y_el_de_cierre(self):
        """El de antes, con la ventana llena y antes de «Responder»; el de cierre, cuando
        SIAIS ya contestó."""
        import inspect

        fuente = inspect.getsource(robot.contestar)
        antes = fuente.index('nombre.format("antes")')
        responder = fuente.index('#botonInsert").click()')
        cierre = fuente.index('nombre.format("cierre")')
        assert antes < responder < cierre
        # El pantallazo de cierre se toma antes de cerrar la ventana y de volver a la tabla.
        assert cierre < fuente.index("_esperar_la_tabla(page)")

    def test_el_informe_trae_la_ruta_del_pantallazo(self, tmp_path):
        fila = {
            "codigo": "CL0801",
            "valor_glosa": 1034000,
            "estado": "RESPONDIDA",
            "detalle": "La glosa fue respondida",
            "caracteres": 968,
            "pantallazo": r"C:\Users\cartera\Documents\PPL SIAIS\HUS0000577048_CL0801_1034000_cierre.png",
        }
        ruta = robot._escribir_el_informe(tmp_path, "HUS0000577048", [fila])
        lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
        assert lineas[0].split(";")[-1] == "pantallazo"
        assert lineas[1].endswith("HUS0000577048_CL0801_1034000_cierre.png")

    def test_solo_el_pantallazo_es_de_las_pestanas_de_siais(self, tmp_path):
        from types import SimpleNamespace

        siais, otra = _Pantalla(), _Pantalla(url="https://www.google.com")
        navegador = SimpleNamespace(contexts=[SimpleNamespace(pages=[otra, siais])])
        hechos = robot.solo_el_pantallazo(navegador, tmp_path, "HUS0000577048", "reporte glosas")
        assert len(hechos) == 1 and otra.tomados == []
        ruta, se_ve = hechos[0]
        assert se_ve and ruta.name.startswith("HUS0000577048_reporte_glosas_")
        assert "SIN_LA_FACTURA" not in ruta.name
        # La tabla se busca por la factura para la foto, y después queda como estaba.
        assert siais.acciones[0] == "buscar" and siais.acciones[-1] == "deshacer"

    def test_si_no_se_ve_la_factura_el_pantallazo_no_sirve(self, tmp_path, capsys):
        """01-12-2026: el primer pantallazo de «Reporte Glosas IPS» salió con la HUS574847 y
        el robot dijo «Pantallazo: …» como si fuera la evidencia de la HUS0000577048."""
        from types import SimpleNamespace

        navegador = SimpleNamespace(contexts=[SimpleNamespace(pages=[_Pantalla(se_ve=False)])])
        hechos = robot.solo_el_pantallazo(
            navegador, tmp_path, "HUS0000577048", "reporte", segundos=0
        )
        ((ruta, se_ve),) = hechos
        assert not se_ve and ruta.name.endswith("_SIN_LA_FACTURA.png")
        assert robot.decir_la_evidencia(hechos, "HUS0000577048") == 1
        dicho = capsys.readouterr().out
        assert "NO MUESTRA LA FACTURA" in dicho and "NO SIRVE COMO EVIDENCIA" in dicho

    def test_con_la_factura_a_la_vista_sirve(self, tmp_path, capsys):
        ruta = tmp_path / "HUS0000577048_pendientes_20261201_1140.png"
        assert robot.decir_la_evidencia([(ruta, True)], "HUS0000577048") == 0
        assert "NO SIRVE" not in capsys.readouterr().out

    def test_sin_siais_abierto_no_hay_evidencia(self, capsys):
        assert robot.decir_la_evidencia([], "HUS0000577048") == 1
        assert "no tiene SIAIS abierto" in capsys.readouterr().out

    def test_la_opcion_para_lo_ya_contestado_existe(self):
        fuente = (RAIZ / "tools" / "radicar_ppl_siais.py").read_text(encoding="utf-8")
        assert '"--pantallazo"' in fuente and "--pantallazo reporte" in fuente


class _Reporte(_Pantalla):
    """«Reporte Glosas IPS» como lo dejó ver Yesid el 01-12-2026: DataTables de a 10
    renglones, que pide cada página a su servidor y no atiende el buscador. La factura
    está en la segunda página de a 100."""

    def __init__(self, en_la_pagina=1, paginas_de_100=3):
        super().__init__()
        self.pagina, self.largo = 0, 10
        self.en_la_pagina, self.paginas_de_100 = en_la_pagina, paginas_de_100

    def evaluate(self, guion, dato=None):
        if "RegExp" in guion:
            return self.largo == 100 and self.pagina == self.en_la_pagina
        accion, valor = dato
        self.acciones.append(accion)
        if accion == "tablas":
            paginas = self.paginas_de_100 if self.largo == 100 else 21
            return [
                {
                    "id": "tableIndexReporte",
                    "pagina": self.pagina,
                    "paginas": paginas,
                    "largo": self.largo,
                    "ocupada": False,
                }
            ]
        if accion == "largo":
            self.largo, self.pagina = valor["n"], 0
        elif accion == "pagina":
            self.pagina = valor["n"]
        elif accion == "deshacer":
            self.largo, self.pagina = 10, 0
        return True


class TestElReporteDeSiais:
    def test_busca_la_factura_pagina_por_pagina_de_a_100(self):
        reporte = _Reporte(en_la_pagina=1)
        assert robot._poner_la_factura_a_la_vista(reporte, "HUS577048", segundos=0)
        assert "largo" in reporte.acciones and "pagina" in reporte.acciones
        # Para la foto: las columnas que prueban la respuesta.
        assert reporte.acciones[-1] == "columnas" or "columnas" in reporte.acciones

    def test_despues_de_la_foto_la_tabla_queda_como_estaba(self, tmp_path):
        from types import SimpleNamespace

        reporte = _Reporte(en_la_pagina=1)
        navegador = SimpleNamespace(contexts=[SimpleNamespace(pages=[reporte])])
        ((ruta, se_ve),) = robot.solo_el_pantallazo(
            navegador, tmp_path, "HUS0000577048", "reporte", segundos=0
        )
        assert se_ve and "SIN_LA_FACTURA" not in ruta.name
        assert reporte.acciones[-1] == "deshacer" and (reporte.largo, reporte.pagina) == (10, 0)

    def test_si_no_esta_en_ninguna_pagina_no_sirve(self):
        reporte = _Reporte(en_la_pagina=99)
        assert not robot._poner_la_factura_a_la_vista(reporte, "HUS577048", segundos=0)

    def test_las_columnas_de_la_evidencia_son_las_del_reporte(self):
        """Los títulos tal como los trae la página que guardó Yesid el 01-12-2026, en
        mayúscula: la del documento del paciente no va en la foto."""
        assert "CÓDIGO DE LA RESPUESTA GLOSA" in robot.COLUMNAS_DE_LA_EVIDENCIA
        assert "ESTADO" in robot.COLUMNAS_DE_LA_EVIDENCIA
        assert "NÚMERO DOCUMENTO PACIENTE" not in robot.COLUMNAS_DE_LA_EVIDENCIA
