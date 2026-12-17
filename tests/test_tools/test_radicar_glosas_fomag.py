"""El robot de FOMAG en Horus (G-59, 27-11-2026).

Tres capas:

1. Lo que se compara sin navegador: el código de glosa, la plata, la factura sin
   los ceros, el servicio del HUS contra el CUPS de Horus, y el emparejamiento de
   cada renglón de Horus con el suyo del motor (si no cuadra, no se adivina).
2. El ciclo de la cola con `avisa_el_bot`: lo que falla antes del primer ✓ no
   queda «dudoso» (no se envió nada); lo que falla después, sí.
3. Un Horus de mentira en Chromium, con la pantalla de los pantallazos del 27-11
   (pestaña PENDIENTES, formulario «Respuesta» con Cod. rta1, el lápiz del
   detalle, los dos valores, Archivo y el ✓). Ahí el robot llena, sube el PDF,
   guarda y oprime GUARDAR RESPUESTA; y el ensayo llena y sale sin guardar.

Una prueba sintética prueba la lógica (mandamiento 12): el piloto con la
HUS0000580849 es el que dice si encaja con el Horus de verdad.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_TOOLS = RAIZ / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import radicador_comun  # noqa: E402
import radicar_glosas_fomag as rgf  # noqa: E402

TEXTO_TA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 por $ 117.300.\n\n"
    "El servicio se prestó y la entidad no dice qué valor reconoce ni cómo lo calculó."
)
TEXTO_FA = "ESE HUS NO ACEPTA LA GLOSA FA0105 por $ 4.700. La glucometría se ordenó."
#: Como el escrito de la HUS0000585876 en Horus (16-12-2026): empieza con el cuadro.
TEXTO_CON_CUADRO = (
    "CÓDIGO GLOSA: TA0201 | VALOR OBJETADO: $ 117.300 | CÓDIGO RESPUESTA: RE9901 GLOSA NO "
    "ACEPTADA - SUBSANADA EN SU TOTALIDAD\n\n" + TEXTO_TA
)


def _del_motor(
    codigo, servicio, valor, texto, respuesta="RE9901", aceptado=0.0, desc="", motivo=""
):
    return {
        "concepto_id": 1,
        "codigo_glosa": codigo,
        "servicio": servicio,
        "descripcion": desc,
        "valor_objetado": float(valor),
        "valor_aceptado": float(aceptado),
        "codigo_respuesta": respuesta if texto else "",
        "texto": texto,
        "motivo": motivo,
    }


def _de_horus(pos, codigo, servicio, valor, desc="", contestado=""):
    return rgf.RenglonDeHorus(
        posicion=pos,
        servicio=servicio,
        descripcion=desc,
        codigo_glosa=codigo,
        valor_objetado=valor,
        contestado=contestado,
    )


# ══════════════════════════════════════════════════════════════════════════
#  1) Lo que se compara sin navegador
# ══════════════════════════════════════════════════════════════════════════


class TestLoQueSeCompara:
    @pytest.mark.parametrize(
        "texto,esperado",
        [
            ("117300", 117300),
            ("$ 117.300", 117300),
            (117300.0, 117300),
            ("4700", 4700),
            ("", None),
            ("1.466.289", 1466289),
            ("117300,00", 117300),
        ],
    )
    def test_la_plata(self, texto, esperado):
        assert rgf.pesos(texto) == esperado

    @pytest.mark.parametrize(
        "texto,esperado",
        [
            ("TA0201...", "TA0201"),
            ("TA02 01 TARIFAS", "TA0201"),
            ("FA0105 - NO LUGAR", "FA0105"),
            ("", ""),
        ],
    )
    def test_el_codigo_de_glosa(self, texto, esperado):
        assert rgf.codigo_de_glosa(texto) == esperado

    def test_la_factura_como_la_escribe_horus(self):
        assert rgf.corta("HUS0000580849") == "HUS580849"
        assert rgf.corta("HUS580849") == "HUS580849"

    def test_el_codigo_del_hus_y_el_cups_de_horus_son_el_mismo_servicio(self):
        assert rgf.mismo_servicio("890282H", "890282")
        assert rgf.mismo_servicio("890282", "890282")
        assert not rgf.mismo_servicio("890282H", "903883")
        assert not rgf.mismo_servicio("8902", "890282")  # muy corto para decir que sí

    def test_las_descripciones_que_nombran_lo_mismo(self):
        assert rgf.misma_descripcion(
            "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGÍA",
            "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
        )
        assert not rgf.misma_descripcion("GLUCOSA SEMIAUTOMATIZADA", "CONSULTA DE PRIMERA VEZ")

    def test_el_texto_que_quedo_es_el_que_se_escribio(self):
        assert rgf.mismo_texto("a\r\nb ", "a\nb")
        assert not rgf.mismo_texto("a\nb", "a\nb y algo más")

    def test_el_radicado_es_el_numero_de_la_cuenta_en_horus(self):
        assert rgf.radicado_de("17590465", "HUS0000580849") == "FOMAG-17590465"
        assert rgf.radicado_de("", "HUS0000580849").startswith("FOMAG-HUS580849-")


class TestElEmparejamiento:
    def test_la_hus0000580849(self):
        horus = [_de_horus(0, "TA0201", "890282", 117300)]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        ((h, m),) = rgf.emparejar(horus, motor)
        assert m["texto"] == TEXTO_TA
        assert rgf.valores_del_renglon(h, m) == (0, 117300)

    def test_cada_renglon_con_el_suyo_aunque_vengan_en_otro_orden(self):
        horus = [_de_horus(0, "FA0105", "903883", 4700), _de_horus(1, "TA0201", "890282", 117300)]
        motor = [
            _del_motor("TA0201", "890282H", 117300, TEXTO_TA),
            _del_motor("FA0105", "903883H", 4700, TEXTO_FA, respuesta="RE9602"),
        ]
        pares = rgf.emparejar(horus, motor)
        assert [(h.codigo_glosa, m["codigo_respuesta"]) for h, m in pares] == [
            ("FA0105", "RE9602"),
            ("TA0201", "RE9901"),
        ]

    def test_dos_iguales_se_desempatan_por_el_servicio(self):
        horus = [_de_horus(0, "TA0201", "890283", 58650), _de_horus(1, "TA0201", "890282", 58650)]
        motor = [
            _del_motor("TA0201", "890282H", 58650, TEXTO_TA),
            _del_motor("TA0201", "890283H", 58650, TEXTO_TA + " Pediatría."),
        ]
        pares = rgf.emparejar(horus, motor)
        assert [m["servicio"] for _, m in pares] == ["890283H", "890282H"]

    def test_varios_con_su_codigo_y_su_valor_pero_ninguno_es_su_servicio(self):
        """27-11-2026 (auditoría): con dos candidatos del mismo código y valor, y ninguno de
        su servicio, se tomaba el primero si los escritos eran iguales. Ahora no se adivina,
        igual que con uno solo."""
        horus = [_de_horus(0, "TA0201", "890701", 58650)]
        motor = [
            _del_motor("TA0201", "890282H", 58650, TEXTO_TA),
            _del_motor("TA0201", "890283H", 58650, TEXTO_TA),
        ]
        with pytest.raises(radicador_comun.RequierePersona, match="ninguno es su servicio"):
            rgf.emparejar(horus, motor)

    def test_un_renglon_de_horus_que_el_motor_no_tiene_no_se_adivina(self):
        horus = [_de_horus(0, "TA0201", "890282", 117300), _de_horus(1, "FA0105", "903883", 4700)]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        with pytest.raises(radicador_comun.RequierePersona, match="FA0105 903883 \\$4.700"):
            rgf.emparejar(horus, motor)

    def test_un_renglon_del_motor_que_horus_no_muestra_tampoco(self):
        horus = [_de_horus(0, "TA0201", "890282", 117300)]
        motor = [
            _del_motor("TA0201", "890282H", 117300, TEXTO_TA),
            _del_motor("FA0105", "903883H", 4700, TEXTO_FA),
        ]
        with pytest.raises(radicador_comun.RequierePersona, match="que Horus no muestra"):
            rgf.emparejar(horus, motor)

    def test_el_valor_distinto_no_cuadra(self):
        horus = [_de_horus(0, "TA0201", "890282", 110400)]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        with pytest.raises(radicador_comun.RequierePersona):
            rgf.emparejar(horus, motor)

    def test_mismo_codigo_y_valor_pero_otro_servicio_no_pasa(self):
        horus = [_de_horus(0, "TA0201", "903883", 117300, desc="GLUCOSA SEMIAUTOMATIZADA")]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA, desc="CONSULTA DE PRIMERA VEZ")]
        with pytest.raises(radicador_comun.RequierePersona, match="es otro servicio"):
            rgf.emparejar(horus, motor)

    def test_el_que_ya_esta_contestado_en_horus_no_se_escribe_encima(self):
        horus = [
            _de_horus(0, "TA0201", "890282", 117300, contestado="RE9602 - Glosa injustificada")
        ]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        with pytest.raises(radicador_comun.RequierePersona, match="no escribe encima"):
            rgf.emparejar(horus, motor)

    def test_el_contestado_con_el_codigo_del_motor_se_empareja(self):
        """16-12-2026, HUS0000585876: el ✓ guardó el renglón y el PDF no entró. Ese renglón
        trae el código del motor, y el robot sigue desde ahí si lo guardado es lo del motor."""
        horus = [_de_horus(0, "TA0201", "890282", 117300, contestado="RE9901 - El prestador")]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        assert rgf.emparejar(horus, motor) == [(horus[0], motor[0])]

    def test_el_contestado_sin_codigo_legible_se_compara_despues(self):
        """Si «Cod. rta1» no deja leer ningún código (un número de Horus), no se decide
        aquí: el robot compara después el renglón guardado completo."""
        horus = [_de_horus(0, "TA0201", "890282", 117300, contestado="3")]
        motor = [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]
        assert rgf.emparejar(horus, motor) == [(horus[0], motor[0])]

    @pytest.mark.parametrize(
        ("texto", "codigo", "dice"),
        [
            (TEXTO_CON_CUADRO, "RE9901", True),
            (TEXTO_CON_CUADRO, "RE9602", False),
            ("codigo respuesta re9901 glosa no aceptada", "RE9901", True),
            ("CÓDIGO DE RESPUESTA\nRE9901", "RE9901", True),
            (TEXTO_TA, "RE9901", False),
            ("La entidad dice que el código RE9901 no aplica.", "RE9901", False),
            (TEXTO_CON_CUADRO, "", False),
        ],
    )
    def test_el_escrito_dice_el_codigo_solo_en_su_cuadro(self, texto, codigo, dice):
        assert rgf.el_escrito_dice_el_codigo(texto, codigo) is dice

    def test_dos_candidatos_con_escritos_distintos_no_se_adivina(self):
        horus = [_de_horus(0, "TA0201", "", 58650)]
        motor = [
            _del_motor("TA0201", "", 58650, TEXTO_TA),
            _del_motor("TA0201", "", 58650, TEXTO_TA + " Otro."),
        ]
        with pytest.raises(radicador_comun.RequierePersona, match="escritos distintos"):
            rgf.emparejar(horus, motor)

    def test_el_renglon_sin_escrito_frena_con_el_motivo_del_motor(self):
        horus = [_de_horus(0, "TA0201", "890282", 117300)]
        motor = [
            _del_motor("TA0201", "890282H", 117300, "", motivo="no tiene respuesta en el motor")
        ]
        with pytest.raises(radicador_comun.RequierePersona, match="no tiene respuesta en el motor"):
            rgf.emparejar(horus, motor)

    def test_lo_aceptado_no_puede_pasar_de_lo_objetado(self):
        h = _de_horus(0, "TA0201", "890282", 117300)
        with pytest.raises(radicador_comun.RequierePersona):
            rgf.valores_del_renglon(
                h, _del_motor("TA0201", "890282H", 117300, TEXTO_TA, aceptado=200000)
            )
        assert rgf.valores_del_renglon(
            h, _del_motor("TA0201", "890282H", 117300, TEXTO_TA, aceptado=6900)
        ) == (
            6900,
            110400,
        )


class TestLaClave:
    def test_sale_del_entorno(self, monkeypatch):
        monkeypatch.setenv("FOMAG_USER", "usuario@fomag.com")
        monkeypatch.setenv("FOMAG_PASSWORD", "x")
        assert rgf.credenciales() == ("usuario@fomag.com", "x")

    def test_si_el_agente_nacio_antes_del_setx_la_lee_de_windows(self, monkeypatch):
        monkeypatch.delenv("FOMAG_USER", raising=False)
        monkeypatch.delenv("FOMAG_PASSWORD", raising=False)
        monkeypatch.setattr(
            rgf, "_variable_de_windows", lambda n: {"FOMAG_USER": "u", "FOMAG_PASSWORD": "c"}[n]
        )
        assert rgf.credenciales() == ("u", "c")

    def test_sin_clave_la_glosa_va_a_una_persona_con_el_como(self, monkeypatch):
        monkeypatch.delenv("FOMAG_USER", raising=False)
        monkeypatch.delenv("FOMAG_PASSWORD", raising=False)
        monkeypatch.setattr(rgf, "_variable_de_windows", lambda n: "")
        with pytest.raises(radicador_comun.SesionNoDisponible, match="README_radicar_glosas_fomag"):
            rgf.credenciales()


class TestLaSesion:
    """El captcha que nadie marcó va a una persona; la red caída vuelve a la cola.

    17-12-2026 (Yesid: «este bot no genera una pestaña de navegacion adicional esto se
    podria implementar para las demas entiidades»): con la sesión de Horus viva, el robot
    trabaja sin ventana; la ventana se abre solo si Horus pide entrar de nuevo."""

    def _pw(self, cerrados, abiertos=None):
        """Un Playwright de mentira: anota con o sin ventana cada navegador que abre, y
        qué navegador se cerró (0 el primero, 1 el segundo)."""
        abiertos = [] if abiertos is None else abiertos

        def lanzar(**kw):
            n = len(abiertos)
            abiertos.append("sin ventana" if kw["headless"] else "con ventana")
            pagina = SimpleNamespace(
                n=n,
                set_default_navigation_timeout=lambda *a: None,
                set_default_timeout=lambda *a: None,
                on=lambda *a: None,
            )
            return SimpleNamespace(pages=[pagina], close=lambda: cerrados.append(n))

        return SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=lanzar))

    def _args(self, tmp_path, con_cabeza=False):
        return SimpleNamespace(
            perfil=str(tmp_path / "perfil"), lento=False, espera_captcha=240, con_cabeza=con_cabeza
        )

    def test_el_captcha_sin_marcar_va_a_una_persona(self, monkeypatch, tmp_path):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))
        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", lambda page: False)

        def login(*a, **kw):
            raise RuntimeError("No se completó el login en 240s.")

        monkeypatch.setattr(responder_glosas_fomag, "login", login)
        cerrados: list[int] = []
        with pytest.raises(radicador_comun.SesionNoDisponible, match="No soy un robot"):
            rgf.abrir_sesion(self._pw(cerrados), self._args(tmp_path))
        assert cerrados == [0, 1]

    def test_la_red_caida_no_es_asunto_de_una_persona(self, monkeypatch, tmp_path):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))
        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", lambda page: False)

        class SinRed(Exception):
            pass

        def login(*a, **kw):
            raise SinRed("net::ERR_INTERNET_DISCONNECTED")

        monkeypatch.setattr(responder_glosas_fomag, "login", login)
        cerrados: list[int] = []
        with pytest.raises(SinRed):
            rgf.abrir_sesion(self._pw(cerrados), self._args(tmp_path))
        assert cerrados == [0, 1]

    def test_con_la_sesion_viva_no_abre_ventana(self, monkeypatch, tmp_path, caplog):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))
        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", lambda page: True)

        def login(*a, **kw):  # con la sesión viva no hace falta
            raise AssertionError("no debía pedir el login")

        monkeypatch.setattr(responder_glosas_fomag, "login", login)
        caplog.set_level("INFO", logger="radicador.fomag")
        cerrados: list[int] = []
        abiertos: list[str] = []
        page, cerrar = rgf.abrir_sesion(self._pw(cerrados, abiertos), self._args(tmp_path))
        assert abiertos == ["sin ventana"]
        assert page.n == 0 and cerrados == []
        cerrar()
        assert cerrados == [0]
        assert "sigue sin abrir ventana" in caplog.text

    def test_si_horus_pide_entrar_abre_la_ventana(self, monkeypatch, tmp_path, caplog):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))
        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", lambda page: False)
        entradas: list[int] = []
        monkeypatch.setattr(
            responder_glosas_fomag, "login", lambda page, u, c, **kw: entradas.append(page.n)
        )
        caplog.set_level("INFO", logger="radicador.fomag")
        cerrados: list[int] = []
        abiertos: list[str] = []
        page, _ = rgf.abrir_sesion(self._pw(cerrados, abiertos), self._args(tmp_path))
        # El navegador sin ventana se cierra antes de abrir el mismo perfil con ventana.
        assert abiertos == ["sin ventana", "con ventana"]
        assert cerrados == [0] and page.n == 1 and entradas == [1]
        assert "abro su ventana" in caplog.text

    def test_si_no_pudo_mirar_la_sesion_abre_la_ventana(self, monkeypatch, tmp_path):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))

        def no_pude(page):
            raise RuntimeError("Timeout 120000ms exceeded")

        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", no_pude)
        monkeypatch.setattr(responder_glosas_fomag, "login", lambda *a, **kw: None)
        abiertos: list[str] = []
        page, _ = rgf.abrir_sesion(self._pw([], abiertos), self._args(tmp_path))
        assert abiertos == ["sin ventana", "con ventana"] and page.n == 1

    def test_si_no_abre_sin_ventana_abre_con_ventana(self, monkeypatch, tmp_path):
        """Si el navegador sin ventana no arranca (por ejemplo, porque el PC no lo tiene),
        el robot no se cae: abre Horus con la ventana, como antes del 17-12."""
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))
        monkeypatch.setattr(responder_glosas_fomag, "login", lambda *a, **kw: None)
        abiertos: list[str] = []
        normal = self._pw([], abiertos).chromium.launch_persistent_context

        def lanzar(**kw):
            if kw["headless"]:
                abiertos.append("no arrancó sin ventana")
                raise RuntimeError("Executable doesn't exist at …chromium_headless_shell…")
            return normal(**kw)

        pw = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=lanzar))
        page, _ = rgf.abrir_sesion(pw, self._args(tmp_path))
        assert abiertos == ["no arrancó sin ventana", "con ventana"]

    def test_con_cabeza_abre_la_ventana_desde_el_principio(self, monkeypatch, tmp_path):
        import responder_glosas_fomag

        monkeypatch.setattr(rgf, "credenciales", lambda: ("u", "c"))

        def no_debia(page):
            raise AssertionError("con --con-cabeza no se mira sin ventana")

        monkeypatch.setattr(rgf, "_ya_tiene_la_sesion", no_debia)
        monkeypatch.setattr(responder_glosas_fomag, "login", lambda *a, **kw: None)
        abiertos: list[str] = []
        rgf.abrir_sesion(self._pw([], abiertos), self._args(tmp_path, con_cabeza=True))
        assert abiertos == ["con ventana"]

    def test_mira_la_sesion_como_la_mira_el_login(self, monkeypatch):
        """La revisión sin ventana usa la misma puerta y la misma señal que `login`."""
        import responder_glosas_fomag

        visitas: list[str] = []
        monkeypatch.setattr(
            responder_glosas_fomag, "_goto_tolerante", lambda page, url: visitas.append(url)
        )
        monkeypatch.setattr(responder_glosas_fomag, "_logueado", lambda page: True)
        page = SimpleNamespace(wait_for_timeout=lambda ms: None)
        assert rgf._ya_tiene_la_sesion(page) is True
        assert visitas == [responder_glosas_fomag.PORTAL_LOGIN]


class TestElBotEnElCatalogo:
    def test_declara_su_portal_y_usa_el_molde_comun(self):
        assert rgf.PORTAL == "FOMAG" and rgf.PESTANA == "PENDIENTES"
        assert callable(rgf.abrir_sesion) and callable(rgf.radicar) and callable(rgf.main)
        assert rgf.limite_efectivo(1, False) == 1
        with pytest.raises(rgf.PilotoNoConfirmado):
            rgf.limite_efectivo(20, piloto_ok=False)

    def test_habla_con_el_motor_solo_por_el_modulo_comun(self):
        fuente = (_TOOLS / "radicar_glosas_fomag.py").read_text(encoding="utf-8")
        assert "radicador_comun" in fuente and "/radicacion/" not in fuente
        assert "FOMAG_PASSWORD" in fuente  # la lee del PC; el motor nunca la ve

    def test_el_ensayo_sin_factura_no_arranca(self, capsys):
        assert rgf.main(["--ensayo"]) == 2
        assert "--factura" in capsys.readouterr().err


# ══════════════════════════════════════════════════════════════════════════
#  2) El ciclo de la cola cuando el bot avisa
# ══════════════════════════════════════════════════════════════════════════


class _ColaFalsa:
    def __init__(self):
        self.llamadas: list[tuple] = []
        self.reclamos = 0

    def reclamar(self):
        self.reclamos += 1
        return (
            {"radicacion_id": 77, "factura": "HUS0000580849", "glosa_id": 5}
            if self.reclamos == 1
            else None
        )

    def en_portal(self, rid):
        self.llamadas.append(("en_portal", rid))

    def radicada(self, rid, radicado, ruta="", sha=""):
        self.llamadas.append(("radicada", rid, radicado))
        return {}

    def fallida(self, rid, error):
        self.llamadas.append(("fallida", rid, error))

    def humano_requerido(self, rid, motivo):
        self.llamadas.append(("humano_requerido", rid, motivo))

    def rescatar(self, rid, error):
        self.llamadas.append(("rescatar", rid, error))

    def cerrar(self):
        pass


@pytest.fixture
def cola(monkeypatch):
    monkeypatch.setenv("AGENTE_LOTES_TOKEN", "token-del-agente-para-pruebas-0123456789")
    falsa = _ColaFalsa()
    monkeypatch.setattr(radicador_comun, "ColaMotor", lambda *a, **kw: falsa)

    class _Gestor:
        def __enter__(self):
            return SimpleNamespace()

        def __exit__(self, *a):
            return False

    monkeypatch.setitem(
        sys.modules, "playwright.sync_api", SimpleNamespace(sync_playwright=lambda: _Gestor())
    )
    return falsa


ARGS = SimpleNamespace(
    limite=1, piloto_ok=False, motor="http://127.0.0.1:8080", con_cabeza=False, lento=False
)


def _correr(radicar):
    return radicador_comun.correr(
        "FOMAG", ARGS, lambda pw, a: (object(), lambda: None), radicar, avisa_el_bot=True
    )


class TestElAvisoLoDaElBot:
    def test_lo_que_falla_antes_del_primer_guardar_no_queda_dudoso(self, cola):
        def falla_antes(page, fila, avisar):
            raise RuntimeError("Horus no abrió el formulario")

        assert _correr(falla_antes) == 1
        assert [c[0] for c in cola.llamadas] == ["fallida"]
        assert cola.llamadas[0][2].startswith("No se envió nada")

    def test_lo_que_no_cuadra_va_a_una_persona_sin_tocar_nada(self, cola):
        def no_cuadra(page, fila, avisar):
            raise radicador_comun.RequierePersona(
                "El renglón FA0105 903883 $ 4.700 no está en el motor."
            )

        _correr(no_cuadra)
        assert [c[0] for c in cola.llamadas] == ["humano_requerido"]
        assert "FA0105" in cola.llamadas[0][2]

    def test_lo_que_falla_despues_del_aviso_queda_dudoso(self, cola):
        def falla_despues(page, fila, avisar):
            avisar()
            raise RuntimeError("Horus no dijo «Respuesta guardada con éxito»")

        _correr(falla_despues)
        assert [c[0] for c in cola.llamadas] == ["en_portal", "fallida"]
        assert cola.llamadas[1][2].startswith("Se envió y no se pudo confirmar")

    def test_bien_avisa_una_sola_vez_y_queda_radicada(self, cola):
        def bien(page, fila, avisar):
            avisar()
            avisar()  # dos renglones: el aviso va una sola vez
            return "FOMAG-17590465", ""

        assert _correr(bien) == 0
        assert [c[0] for c in cola.llamadas] == ["en_portal", "radicada"]
        assert cola.llamadas[1][2] == "FOMAG-17590465"

    def test_los_demas_robots_siguen_avisando_antes_de_llamar(self, cola):
        radicador_comun.correr(
            "COOSALUD", ARGS, lambda pw, a: (object(), lambda: None), lambda p, f: ("R-1", "")
        )
        assert [c[0] for c in cola.llamadas] == ["en_portal", "radicada"]


# ══════════════════════════════════════════════════════════════════════════
#  3) Un Horus de mentira, como el de los pantallazos del 27-11-2026
# ══════════════════════════════════════════════════════════════════════════

_ENCABEZADOS_GRILLA = [
    "Nit",
    "Fecha notificacion",
    "Fecha radicación factura",
    "Quien Radica",
    "Radicado",
    "# Factura",
    "Valor factura",
    "Estado",
    "Tipo",
    "Semaforo",
    "Responder glosa",
]
_ENCABEZADOS_FORMULARIO = [
    "Afiliado",
    "Codigo servicio",
    "Descripcion del servicio",
    "Vr. TI facturado",
    "Cod. objecion",
    "Descripción glosa secundaria",
    "Descripción glosa terciario",
    "Detalle objecion inicial",
    "Valor inicial objetado",
    "Cod. rta1",
    "Cod. rta2",
    "Cod. rta3",
    "Detalle rta1 prestador",
    "Vr. inicial acepta prestador",
    "Vr. inicial no acepta prestador",
    "Nota credito",
    "Archivo",
    "Guardar",
]

HORUS = r"""<!doctype html><html><head><meta charset="utf-8"><style>
.oculto{display:none} .aviso{position:fixed;top:4px;right:4px;background:#2e7d32;color:#fff;padding:4px}
.cuadro{position:fixed;top:140px;left:420px;background:#fff;border:1px solid #888;padding:8px}
td,th{border:1px solid #ddd;font-size:11px}
</style></head><body>
<div id="grilla">
  <label for="nf">Número factura</label> <input id="nf" type="text">
  <button onclick="filtrar()">FILTRAR</button>
  <table><thead><tr>__GRILLA__</tr></thead><tbody id="filas_grilla"></tbody></table>
</div>
<div id="formulario" class="oculto">
  <div><button id="cerrar">✕</button> Respuesta <button onclick="guardarRespuesta()">GUARDAR RESPUESTA</button></div>
  <div id="titulo"></div>
  <table><thead><tr>__FORMULARIO__</tr></thead><tbody id="filas_form"></tbody></table>
</div>
<div id="cuadro" class="cuadro oculto"><textarea id="ta"></textarea>
  <div><button onclick="cancelarCuadro()">CANCELAR</button><button onclick="aceptarCuadro()">GUARDAR</button></div></div>
<div id="aviso" class="aviso oculto" role="status"></div>
<script>
const CFG = __CFG__;
window.__log = [];
const servidor = {};         // lo que Horus guardó, por factura
for (const f in CFG.facturas) servidor[f] = (CFG.facturas[f].guardados || {});
// 16-12-2026: contestada con GUARDAR RESPUESTA, la factura sale de PENDIENTES; y el ✓ puede
// tardar en dejar guardado el renglón (`tardaEnGuardar`, en milisegundos).
const contestadas = {}, guardando = {};
let abierta = null, borrador = [], renglonDelCuadro = -1;
function avisar(t){ const a = document.getElementById('aviso'); a.textContent = t; a.classList.remove('oculto');
  clearTimeout(window.__t); window.__t = setTimeout(() => a.classList.add('oculto'), 1200); }
function mostrarGrilla(){ document.getElementById('formulario').classList.add('oculto');
  document.getElementById('grilla').classList.remove('oculto'); document.getElementById('nf').value='';
  document.getElementById('filas_grilla').innerHTML=''; abierta = null; }
function filtrar(){
  const q = document.getElementById('nf').value.trim().toUpperCase();
  const tb = document.getElementById('filas_grilla'); tb.innerHTML = '';
  for (const f in CFG.facturas) { if (!q || !f.includes(q) || contestadas[f]) continue;
    const d = CFG.facturas[f];
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>900006037</td><td>2026-11-09</td><td>2026-11-09</td><td>OSCAR</td><td>' + d.radicado
      + '</td><td>' + f + '</td><td>' + d.valor + '</td><td>Auditada objetada</td><td>Evento</td><td>13 dias</td>'
      + '<td><button>RESPUESTA GLOSA</button></td>';
    tr.querySelector('button').onclick = () => abrir(f);
    tb.appendChild(tr); }
}
function abrir(f){
  abierta = f; document.getElementById('grilla').classList.add('oculto');
  document.getElementById('formulario').classList.remove('oculto');
  document.getElementById('titulo').textContent = 'Factura # ' + f;
  const tb = document.getElementById('filas_form'); tb.innerHTML = '';
  borrador = CFG.facturas[f].renglones.map(() => ({}));
  CFG.facturas[f].renglones.forEach((r, i) => {
    const g = servidor[f][i];
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>CC - 0000</td><td>' + r.servicio + '</td><td>' + r.desc + '</td><td>' + r.valor + '</td><td>'
      + r.cod + '</td><td>...</td><td>...</td><td>' + r.detalle + '</td><td>' + r.valor + '</td>'
      + (CFG.listaVuetify || CFG.listaVue ? '<td class="codrta1"></td>'
         : '<td><select><option value=""></option><option value="RE9901">RE9901 - El prestador informa que la glosa</option>'
           + '<option value="RE9602">RE9602 - Glosa injustificada</option></select></td>')
      + '<td><select></select></td><td><select></select></td>'
      + '<td><button class="edit">✏</button></td>'
      + '<td><input class="acepta"></td><td><input class="noacepta"></td><td></td>'
      + '<td><button class="clip">📎</button><input type="file" class="oculto"></td>'
      + '<td><button class="check">✓</button></td>';
    if (CFG.listaVuetify) listaVuetify(i, tr, r);
    if (CFG.listaVue) listaVue(i, tr, r);
    const sel = tr.querySelector('select');
    // Guardado, Horus muestra en el renglón el código, la plata y el escrito (16-12-2026).
    if (g) { sel.value = g.codigo; sel.disabled = true; ponerReiniciar(i, tr);
      if (g.acepta != null) tr.querySelector('.acepta').value = g.acepta;
      if (g.noAcepta != null) tr.querySelector('.noacepta').value = g.noAcepta;
      if (g.detalle) { const s = document.createElement('span'); s.textContent = g.detalle;
        tr.querySelector('.edit').before(s); } }
    sel.onchange = () => { borrador[i].codigo = sel.value;
      if (sel.value && !CFG.sinAutollenar) { tr.querySelector('.noacepta').value = r.valor; } };
    tr.querySelector('.edit').onclick = () => abrirCuadro(i);
    // 27-11-2026, el piloto (trabajo #51): en PENDIENTES la respuesta nace con el ✓. Con el
    // PDF antes, Horus contesta «Aun no existe una respuesta!» y vuelve a pintar el renglón,
    // y se pierde lo escrito.
    tr.querySelector('input[type=file]').onchange = (e) => {
      // 16-12-2026: si el ✓ todavía está guardando, Horus dice lo mismo, pero no borra nada.
      if (!servidor[abierta][i]) { avisar('Aun no existe una respuesta!'); if (!guardando[i]) limpiar(i, tr); return; }
      if (CFG.rechazaElAdjunto) { avisar(CFG.rechazaElAdjunto); return; }
      servidor[abierta][i].archivo = e.target.files[0].name; window.__log.push('📎');
      // 17-12-2026, HUS0000585876: con el renglón guardado, Horus dijo «Aun no existe una
      // respuesta!», y la respuesta quedó con su PDF (`aunNoExistePeroLoGuarda`).
      if (CFG.aunNoExistePeroLoGuarda) { avisar('Aun no existe una respuesta!'); return; }
      if (!CFG.sinAvisoDeAdjunto) avisar('Adjunto cargado con éxito!'); };
    const chk = tr.querySelector('.check');
    if (chk) chk.onclick = () => guardarFila(i, tr);
    tb.appendChild(tr);
  });
}
// 16-12-2026, HUS0000585876, el ensayo de las 14:22: el menú de la lista no pinta nada,
// ni con el clic ni con lo escrito. La lista es un componente de Vuetify 2, y Vue lo deja
// en `__vue__` de su elemento: ahí están sus códigos (`items`) y `selectItem`, que es lo
// que hace el clic en una opción. Este menú nunca se abre.
//   alAbrir: Horus pide los códigos a su servidor al abrir la casilla (llegan después);
//   alEscribir: los busca en su servidor con lo que se escribe (2 letras o más);
//   envuelta: Horus envuelve la lista en un componente suyo (`__vue__` es el de afuera);
//   conId: el valor de cada código es un número de Horus, no el código.
// El ensayo de las 14:57 enseñó cómo cambia lo escogido en Vuetify 2: `selectItem` pone
// el valor (`internalValue`) en el acto, y `selectedItems` y la casilla se ponen al día
// en el ciclo siguiente, cuando corre su vigilante. Así lo hace esta lista.
function listaVue(i, tr, r){
  const td = tr.querySelector('td.codrta1');
  td.innerHTML = '<div class="v-input v-autocomplete v-select"><div class="v-input__control">'
    + '<div role="combobox" aria-haspopup="listbox" aria-expanded="false" class="v-input__slot">'
    + '<div class="v-select__slot"><div class="v-select__selections"><input type="text" autocomplete="off">'
    + '</div></div></div></div></div>';
  const raiz = td.querySelector('.v-autocomplete'), caja = td.querySelector('input');
  const cfg = CFG.listaVue;
  const todos = cfg.codigos.map((c, n) => ({text: c, value: cfg.conId ? 100 + n : c.split(' ')[0]}));
  const vm = {
    $el: raiz, items: [], loading: false, isDisabled: false, isReadonly: false, selectedItems: [],
    lazyValue: null, get internalValue(){ return this.lazyValue; },
    getText(it){ return it.text; }, getValue(it){ return it.value; },
    selectItem(it){
      this.lazyValue = this.getValue(it); window.__escogidos = (window.__escogidos || 0) + 1;
      borrador[i].codigo = it.text.split(' ')[0];
      if (!CFG.sinAutollenar) tr.querySelector('.noacepta').value = r.valor;
      setTimeout(() => {
        this.selectedItems = [it];
        const sel = td.querySelector('.v-select__selections');
        sel.querySelectorAll('.v-select__selection').forEach((e) => e.remove());
        const d = document.createElement('div'); d.className = 'v-select__selection'; d.textContent = it.text;
        sel.insertBefore(d, caja); caja.value = ''; }, 60); },
  };
  if (cfg.alAbrir) {
    td.querySelector('[role=combobox]').addEventListener('click', () => {
      vm.loading = true; setTimeout(() => { vm.loading = false; vm.items = todos; }, cfg.alAbrir); });
  } else if (cfg.alEscribir) {
    caja.addEventListener('input', () => { const q = caja.value.trim().toUpperCase();
      vm.items = q.length >= 2 ? todos.filter((t) => t.text.toUpperCase().includes(q)) : []; });
  } else { vm.items = todos; }
  raiz.__vue__ = cfg.envuelta ? {$el: raiz, $children: [vm]} : vm;
}
// 16-12-2026, HUS0000585876: en Horus la «Cod. rta1» es un autocompletar de Vuetify
// (v-autocomplete). Al abrirlo pinta solo los primeros códigos; los demás salen al bajar
// o al escribir. Sin coincidencias dice «No data available».
function listaVuetify(i, tr, r){
  const td = tr.querySelector('td.codrta1');
  td.innerHTML = '<div class="v-input v-autocomplete v-select"><div class="v-input__control">'
    + '<div role="combobox" aria-haspopup="listbox" aria-expanded="false" class="v-input__slot">'
    + '<div class="v-select__slot"><div class="v-select__selections"><input type="text" autocomplete="off">'
    + '</div></div></div></div></div>';
  const slot = td.querySelector('[role=combobox]'), caja = td.querySelector('input');
  const codigos = CFG.listaVuetify.codigos, primeros = CFG.listaVuetify.primeros || 8;
  let menu = document.getElementById('menu-vuetify');
  if (!menu) { menu = document.createElement('div'); menu.id = 'menu-vuetify';
    menu.className = 'v-menu__content'; menu.style.cssText = 'position:fixed;top:60px;left:10px;background:#fff;display:none';
    document.body.appendChild(menu); }
  function pintar(){
    const q = caja.value.trim().toUpperCase();
    const hay = codigos.filter((c) => c.toUpperCase().includes(q)).slice(0, primeros);
    menu.innerHTML = '<div role="listbox">' + (hay.length
      ? hay.map((c) => '<div class="v-list-item" role="option">' + c + '</div>').join('')
      : '<div class="v-list-item">No data available</div>') + '</div>';
    menu.querySelectorAll('[role=option]').forEach((o) => { o.onclick = () => escoger(o.textContent); });
    menu.style.display = 'block'; slot.setAttribute('aria-expanded', 'true'); }
  function escoger(texto){
    const sel = td.querySelector('.v-select__selections');
    sel.querySelectorAll('.v-select__selection').forEach((e) => e.remove());
    const d = document.createElement('div'); d.className = 'v-select__selection'; d.textContent = texto;
    sel.insertBefore(d, caja); caja.value = ''; menu.style.display = 'none';
    slot.setAttribute('aria-expanded', 'false');
    borrador[i].codigo = texto.split(' ')[0];
    if (!CFG.sinAutollenar) tr.querySelector('.noacepta').value = r.valor; }
  slot.onclick = pintar; caja.oninput = pintar;
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { menu.style.display = 'none';
    slot.setAttribute('aria-expanded', 'false'); } });
}
// 27-11-2026, el pantallazo de Yesid: guardado el renglón, el ✓ pasa a ser «Reiniciar glosa».
// Oprimirlo borra la respuesta: es la trampa para que el robot nunca lo haga.
function ponerReiniciar(i, tr){ const td = tr.lastElementChild;
  td.innerHTML = '<button class="v-btn" title="Reiniciar glosa"><i class="v-icon mdi mdi-refresh"></i></button>';
  td.querySelector('button').onclick = () => { delete servidor[abierta][i]; window.__log.push('REINICIAR');
    limpiar(i, tr); tr.querySelector('select').disabled = false; avisar('Glosa reiniciada'); }; }
function abrirCuadro(i){ renglonDelCuadro = i; const ta = document.getElementById('ta');
  if (CFG.maxlength) ta.setAttribute('maxlength', CFG.maxlength); ta.value = borrador[i].detalle || '';
  // 27-11-2026, el ensayo de verdad: con un escrito largo el cuadro (fijo en la pantalla)
  // crece y su GUARDAR queda por debajo del borde, donde ningún desplazamiento lo alcanza.
  if (CFG.cuadroAlto) ta.style.height = CFG.cuadroAlto + 'px';
  document.getElementById('cuadro').classList.remove('oculto'); }
function limpiar(i, tr){ borrador[i] = {}; tr.querySelector('select').value = '';
  tr.querySelector('.acepta').value = ''; tr.querySelector('.noacepta').value = ''; }
function cancelarCuadro(){ document.getElementById('cuadro').classList.add('oculto'); }
function aceptarCuadro(){ borrador[renglonDelCuadro].detalle = document.getElementById('ta').value; cancelarCuadro(); }
function guardarFila(i, tr){
  if (CFG.fallaEnElRenglon === i) return;  // Horus no contesta
  if (CFG.errorAlGuardar) { avisar(CFG.errorAlGuardar); return; }  // Horus dice por qué no
  const b = borrador[i];
  b.acepta = tr.querySelector('.acepta').value; b.noAcepta = tr.querySelector('.noacepta').value;
  if (!b.codigo || !b.detalle || !b.noAcepta) { avisar('Debe diligenciar los datos obligatorios!'); return; }
  window.__log.push('✓');
  avisar('Respuesta a glosa guardada con éxito!');
  const f = abierta;
  const guardar = () => { servidor[f][i] = Object.assign({}, b);
    tr.querySelector('select').disabled = true; ponerReiniciar(i, tr); };
  // 16-12-2026, HUS0000585876: Horus dijo que guardó, pero el renglón quedó guardado un
  // rato después («Procesando Información»); el PDF de antes no entró.
  if (CFG.tardaEnGuardar) { guardando[i] = true;
    setTimeout(() => { delete guardando[i]; guardar(); }, CFG.tardaEnGuardar); }
  else guardar();
}
function guardarRespuesta(){
  const n = CFG.facturas[abierta].renglones.length;
  if (Object.keys(servidor[abierta]).length !== n) { avisar('Hay renglones sin contestar'); return; }
  if (Object.values(servidor[abierta]).some(r => !r.archivo)) { avisar('Falta el soporte'); return; }
  window.__log.push('GUARDAR RESPUESTA'); window.__respuesta = servidor[abierta];
  if (!CFG.sigueEnPendientes) contestadas[abierta] = true;
  mostrarGrilla(); if (!CFG.sinAvisoAlGuardar) avisar('Respuesta guardada con éxito.');
}
</script></body></html>"""

_UNA = {
    "servicio": "890282",
    "desc": "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGÍA",
    "valor": "117300",
    "cod": "TA0201...",
    "detalle": "El valor del servicio radicado 890282 con un valor de 117300 no corresponde con el acuerdo de voluntades 79206",
}
_GLUCO = {
    "servicio": "903883",
    "desc": "GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRÍA]",
    "valor": "4700",
    "cod": "FA0105...",
    "detalle": "NO LUGAR A COBRO INCLUIDA EN LAS ACTIVIDADES DE ENFERMERÍA",
}


def _horus(**cfg) -> str:
    base = {
        "facturas": {
            "HUS580849": {"radicado": "17590465", "valor": "$ 117.300", "renglones": [_UNA]},
            # La trampa: contiene el número de la de verdad.
            "HUS5808490": {"radicado": "99999999", "valor": "$ 4.700", "renglones": [_GLUCO]},
        }
    }
    base.update(cfg)
    return (
        HORUS.replace("__CFG__", json.dumps(base, ensure_ascii=False))
        .replace("__GRILLA__", "".join(f"<th>{h}</th>" for h in _ENCABEZADOS_GRILLA))
        .replace("__FORMULARIO__", "".join(f"<th>{h}</th>" for h in _ENCABEZADOS_FORMULARIO))
    )


def _lanzar(pw):
    for kw in ({}, {"executable_path": "/opt/pw-browsers/chromium"}):
        try:
            return pw.chromium.launch(**kw)
        except Exception:  # noqa: BLE001
            continue
    pytest.skip("este equipo no tiene Chromium para Playwright")


@pytest.fixture
def navegador():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        browser = _lanzar(pw)
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def horus(navegador, tmp_path, monkeypatch):
    """Abre el Horus de mentira y deja al robot «en la grilla» sin red."""

    # Los pantallazos de diagnóstico del robot viejo van a «debug_screenshots» de la
    # carpeta donde se corre: que no caigan en el repositorio.
    monkeypatch.chdir(tmp_path)

    def abrir(**cfg):
        archivo = tmp_path / "horus.html"
        archivo.write_text(_horus(**cfg), encoding="utf-8")
        page = navegador.new_page(viewport={"width": 1600, "height": 900})
        page.set_default_timeout(8000)
        page.goto(archivo.as_uri())
        monkeypatch.setattr(rgf, "_a_la_grilla", lambda p: p.evaluate("mostrarGrilla()"))
        # La grilla de mentira es instantánea: la espera de Horus (45 s) sobra.
        monkeypatch.setattr(rgf, "ESPERA_GRILLA_S", 3)
        # Los avisos de mentira salen al instante: las esperas de Horus (30 y 15 s) sobran.
        monkeypatch.setattr(rgf, "ESPERA_DEL_ADJUNTO_S", 2)
        monkeypatch.setattr(rgf, "ESPERA_DEL_GUARDADO_S", 3)
        # La lista de mentira carga en menos de 2 s: la espera de Horus (16 s) sobra.
        monkeypatch.setattr(rgf, "ESPERA_DE_LA_LISTA_S", 4)
        # El renglón de mentira queda guardado en menos de 3 s, y GUARDAR RESPUESTA
        # contesta al instante: las esperas de Horus (30 y 45 s) sobran.
        monkeypatch.setattr(rgf, "ESPERA_DEL_RENGLON_S", 6)
        monkeypatch.setattr(rgf, "ESPERA_DE_GUARDAR_RESPUESTA_S", 4)
        return page

    return abrir


class _ElMotor:
    """Lo que el motor le da al robot: el PDF radicable."""

    def pdf(self, glosa_id):
        return b"%PDF-1.4 respuesta de la HUS0000580849", "HUS0000580849.pdf"

    def cerrar(self):
        pass


def _fila(renglones):
    return {
        "radicacion_id": 77,
        "glosa_id": 9457,
        "factura": "HUS0000580849",
        "renglones": renglones,
    }


@pytest.fixture
def con_el_motor(monkeypatch, tmp_path):
    monkeypatch.setattr(rgf, "_la_cola", lambda: _ElMotor())
    monkeypatch.setattr(rgf.radicar, "evidencias", str(tmp_path / "evidencias"))
    return tmp_path / "evidencias"


class TestEnElHorusDeMentira:
    def test_radica_la_hus0000580849_y_avisa_antes_del_primer_guardar(self, horus, con_el_motor):
        page = horus()
        avisos: list[str] = []

        def avisar():
            avisos.append("avisar")
            page.evaluate("window.__log.push('avisar')")

        radicado, prueba = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), avisar
        )

        assert radicado == "FOMAG-17590465"  # la cuenta de la fila exacta, no la trampa
        assert Path(prueba).is_file()
        # El PDF (📎) va después del ✓: en PENDIENTES la respuesta nace con el ✓.
        assert page.evaluate("window.__log") == ["avisar", "✓", "📎", "GUARDAR RESPUESTA"]
        guardado = page.evaluate("window.__respuesta")["0"]
        assert guardado == {
            "codigo": "RE9901",
            "detalle": TEXTO_TA,
            "archivo": "HUS0000580849.pdf",
            "acepta": "0",
            "noAcepta": "117300",
        }
        assert (con_el_motor / "HUS0000580849.pdf").read_bytes().startswith(b"%PDF")

    def test_la_lista_de_horus_que_solo_pinta_los_primeros_codigos(self, horus, con_el_motor):
        """16-12-2026, HUS0000585876: el ensayo falló con «No pude dejar RE9901 en
        «Cod. rta1»». La lista de Horus (Vuetify) pinta solo los primeros códigos y
        RE9901 va al final: el robot ahora lo escribe para que la lista lo traiga."""
        codigos = [f"RE{n:04d} - Código {n}" for n in range(101, 3001, 100)] + [
            "RE9901 - El prestador informa que la glosa no procede"
        ]
        page = horus(listaVuetify={"codigos": codigos, "primeros": 8})
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        guardado = page.evaluate("window.__respuesta")["0"]
        assert (guardado["codigo"], guardado["noAcepta"]) == ("RE9901", "117300")

    def test_si_horus_no_trae_el_codigo_lo_dice_y_no_guarda_nada(self, horus, con_el_motor):
        codigos = ["RE9502 - Glosa extemporánea", "RE9602 - Glosa injustificada"]
        page = horus(listaVuetify={"codigos": codigos})
        with pytest.raises(radicador_comun.RequierePersona) as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert "no trae el código RE9901" in str(e.value)
        assert "RE9502 - Glosa extemporánea" in str(e.value)
        assert "RE9602 - Glosa injustificada" in str(e.value)
        assert page.evaluate("window.__log") == []

    _CODIGOS_DE_HORUS = [f"RE{n:04d} - Código {n}" for n in range(101, 3001, 100)] + [
        "RE9901 - El prestador informa que la glosa no procede"
    ]

    def test_la_lista_que_no_se_pinta_se_lee_de_su_componente(self, horus, con_el_motor):
        """16-12-2026, HUS0000585876, el ensayo de las 14:22: la lista «Cod. rta1» no
        mostró ninguna opción, ni con el clic ni con lo escrito. El robot ahora lee la
        lista desde su componente de Vue y escoge ahí, como el clic en la opción."""
        page = horus(listaVue={"codigos": self._CODIGOS_DE_HORUS})
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        guardado = page.evaluate("window.__respuesta")["0"]
        assert (guardado["codigo"], guardado["noAcepta"]) == ("RE9901", "117300")
        assert page.evaluate("window.__escogidos") == 1

    @pytest.mark.parametrize(
        "como",
        [{"alAbrir": 1500}, {"alEscribir": True}, {"envuelta": True}, {"conId": True}],
        ids=[
            "la_pide_al_abrirla",
            "la_busca_con_lo_escrito",
            "envuelta_en_otro_componente",
            "el_valor_es_un_numero_de_horus",
        ],
    )
    def test_la_lista_que_horus_llena_tarde_o_envuelve(self, horus, con_el_motor, como):
        page = horus(listaVue={"codigos": self._CODIGOS_DE_HORUS, **como})
        rgf.radicar(page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None)
        assert page.evaluate("window.__respuesta")["0"]["codigo"] == "RE9901"

    def test_si_la_lista_llega_vacia_lo_dice_y_no_guarda_nada(self, horus, con_el_motor):
        """Si Horus no trae ningún código, no hay qué escoger: el robot para, dice
        cuántos trajo y qué le pidió Horus a su servidor, y no guarda nada."""
        page = horus(listaVue={"codigos": []})
        with pytest.raises(RuntimeError) as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert "Horus no trajo ningún código" in str(e.value)
        assert "(0 códigos)" in str(e.value)
        assert page.evaluate("window.__log") == []

    def test_si_la_lista_no_trae_el_codigo_dice_lo_que_trae(self, horus, con_el_motor):
        codigos = ["RE9502 - Glosa extemporánea", "RE9602 - Glosa injustificada"]
        page = horus(listaVue={"codigos": codigos})
        with pytest.raises(radicador_comun.RequierePersona) as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert "no trae el código RE9901" in str(e.value)
        assert "RE9502 - Glosa extemporánea" in str(e.value)
        assert page.evaluate("window.__log") == []

    def test_dos_renglones_cada_uno_con_su_escrito(self, horus, con_el_motor):
        dos = {"radicado": "17590465", "valor": "$ 122.000", "renglones": [_GLUCO, _UNA]}
        page = horus(facturas={"HUS580849": dos})
        motor = [
            _del_motor("TA0201", "890282H", 117300, TEXTO_TA),
            _del_motor("FA0105", "903883H", 4700, TEXTO_FA, respuesta="RE9602"),
        ]
        rgf.radicar(page, _fila(motor), lambda: None)
        r = page.evaluate("window.__respuesta")
        assert (r["0"]["codigo"], r["0"]["detalle"], r["0"]["noAcepta"]) == (
            "RE9602",
            TEXTO_FA,
            "4700",
        )
        assert (r["1"]["codigo"], r["1"]["detalle"], r["1"]["noAcepta"]) == (
            "RE9901",
            TEXTO_TA,
            "117300",
        )

    def test_si_horus_no_autollena_el_no_acepta_el_robot_lo_escribe(self, horus, con_el_motor):
        page = horus(sinAutollenar=True)
        rgf.radicar(page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None)
        assert page.evaluate("window.__respuesta")["0"]["noAcepta"] == "117300"

    def test_el_escrito_que_no_cabe_va_a_una_persona_sin_guardar_nada(self, horus, con_el_motor):
        page = horus(maxlength=40)
        avisos: list[str] = []
        with pytest.raises(radicador_comun.RequierePersona, match="Horus recibe 40"):
            rgf.radicar(
                page,
                _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]),
                lambda: avisos.append(1),
            )
        assert avisos == [] and page.evaluate("window.__log") == []

    def test_el_renglon_ya_contestado_no_se_toca(self, horus, con_el_motor):
        ya = {
            "radicado": "17590465",
            "valor": "$ 117.300",
            "renglones": [_UNA],
            "guardados": {"0": {"codigo": "RE9901", "detalle": "x"}},
        }
        page = horus(facturas={"HUS580849": ya})
        with pytest.raises(radicador_comun.RequierePersona, match="no escribe encima"):
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert page.evaluate("window.__log") == []

    def test_el_pdf_espera_a_que_horus_tenga_guardado_el_renglon(self, horus, con_el_motor):
        """16-12-2026, 15:58, HUS0000585876 (GI-33-5883-2026). Después del ✓, Horus dijo
        «Respuesta a glosa guardada con exito!», pero seguía en «Procesando Información». El
        robot subió el PDF enseguida, y Horus contestó «Aun no existe una respuesta!». El
        renglón quedó guardado sin el PDF, y no se oprimió GUARDAR RESPUESTA. Ahora el robot
        espera a que el ✓ pase a «Reiniciar glosa» antes de subir el PDF."""
        page = horus(tardaEnGuardar=2500)
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        assert page.evaluate("window.__log") == ["✓", "📎", "GUARDAR RESPUESTA"]
        assert page.evaluate("window.__respuesta")["0"]["archivo"] == "HUS0000580849.pdf"

    _GUARDADO_POR_EL_MOTOR = {
        "radicado": "17590465",
        "valor": "$ 117.300",
        "renglones": [_UNA],
        "guardados": {
            "0": {"codigo": "RE9901", "detalle": TEXTO_TA, "acepta": "0", "noAcepta": "117300"}
        },
    }

    def test_sigue_desde_el_renglon_ya_guardado_con_lo_del_motor(self, horus, con_el_motor):
        """La segunda corrida de la HUS0000585876: el renglón ya está guardado con el código,
        la plata y el escrito del motor, y le falta el PDF. El robot no lo reinicia ni escribe
        encima: sube el PDF y oprime GUARDAR RESPUESTA."""
        page = horus(facturas={"HUS580849": self._GUARDADO_POR_EL_MOTOR})
        avisos: list[int] = []
        radicado, _ = rgf.radicar(
            page,
            _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]),
            lambda: avisos.append(1),
        )
        assert radicado == "FOMAG-17590465"
        assert avisos == [1]  # lo siguiente guarda en Horus: el motor queda avisado
        assert page.evaluate("window.__log") == ["📎", "GUARDAR RESPUESTA"]
        assert page.evaluate("window.__respuesta")["0"] == {
            "codigo": "RE9901",
            "detalle": TEXTO_TA,
            "acepta": "0",
            "noAcepta": "117300",
            "archivo": "HUS0000580849.pdf",
        }

    def test_sin_el_aviso_de_guardar_respuesta_no_queda_radicada(self, horus, con_el_motor):
        """Que se cierre el formulario no basta: tiene que salir «Respuesta guardada con
        éxito.». Sin el aviso queda dudosa, para que alguien la mire en Horus."""
        page = horus(sinAvisoAlGuardar=True)
        with pytest.raises(RuntimeError, match="no dijo «Respuesta guardada con éxito.»"):
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert page.evaluate("window.__log") == ["✓", "📎", "GUARDAR RESPUESTA"]

    def test_si_la_factura_sigue_en_pendientes_no_queda_radicada(self, horus, con_el_motor):
        """Contestada, Horus saca la factura de PENDIENTES. Si sigue ahí, queda dudosa."""
        page = horus(sigueEnPendientes=True)
        with pytest.raises(RuntimeError, match="sigue en PENDIENTES"):
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )

    def _guardado(self, **renglon):
        return {**self._GUARDADO_POR_EL_MOTOR, "guardados": {"0": renglon}}

    def test_sigue_aunque_no_se_lea_el_codigo_si_el_escrito_es_el_del_motor(
        self, horus, con_el_motor, caplog
    ):
        """En el pantallazo de Yesid (16-12-2026, 4:01 p. m.), «Cod. rta1» del renglón
        guardado casi no se ve. Si el robot no lee ningún código ahí, pero lo guardado es el
        escrito del motor con su plata, y el cuadro del escrito dice RE9901, sigue y lo dice."""
        guardado = self._guardado(
            codigo="", detalle=TEXTO_CON_CUADRO, acepta="0", noAcepta="117300"
        )
        page = horus(facturas={"HUS580849": guardado})
        caplog.set_level("INFO", logger="radicador.fomag")
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_CON_CUADRO)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        assert page.evaluate("window.__log") == ["📎", "GUARDAR RESPUESTA"]
        assert "no pude leer el código de «Cod. rta1»" in caplog.text
        assert "el escrito dice CÓDIGO RESPUESTA: RE9901" in caplog.text

    @pytest.mark.parametrize(
        ("renglon", "motivo"),
        [
            (
                {"codigo": "", "detalle": TEXTO_TA, "acepta": "0", "noAcepta": "117300"},
                "no pude leer el código de «Cod. rta1»",
            ),
            (
                {"codigo": "RE9901", "detalle": TEXTO_TA, "acepta": "0", "noAcepta": "1000"},
                "lo no aceptado no es $117.300",
            ),
            (
                {"codigo": "RE9901", "detalle": TEXTO_TA, "acepta": "117300", "noAcepta": "117300"},
                "lo aceptado no es $0",
            ),
            (
                {"codigo": "RE9602", "detalle": TEXTO_TA, "acepta": "0", "noAcepta": "117300"},
                "con otra respuesta",
            ),
        ],
        ids=[
            "sin_codigo_ni_cuadro",
            "otra_plata_no_aceptada",
            "otra_plata_aceptada",
            "otro_codigo",
        ],
    )
    def test_el_renglon_guardado_con_otra_cosa_no_se_toca(
        self, horus, con_el_motor, renglon, motivo
    ):
        page = horus(facturas={"HUS580849": self._guardado(**renglon)})
        with pytest.raises(radicador_comun.RequierePersona, match="no escribe encima") as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        assert motivo in str(e.value)
        assert page.evaluate("window.__log") == []

    def test_el_ensayo_con_el_renglon_ya_guardado_no_lo_toca(
        self, horus, con_el_motor, tmp_path, caplog
    ):
        """El ensayo de la segunda corrida dice que el renglón ya está guardado con lo del
        motor, no escribe nada y no lo cuenta como algo que el ensayo dejó guardado."""
        page = horus(facturas={"HUS580849": self._GUARDADO_POR_EL_MOTOR})
        caplog.set_level("INFO", logger="radicador.fomag")
        datos = _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)])
        assert rgf.ensayar(page, datos, tmp_path / "ensayo", None) == 0
        assert "ya está guardado en Horus con la respuesta del motor" in caplog.text
        # 17-12-2026, el ensayo #72: decía «Horus no tenía nada guardado».
        assert "Horus no tenía nada guardado" not in caplog.text
        assert "el ensayo no había guardado nada" in caplog.text
        assert page.evaluate("window.__log") == [] and page.evaluate("window.__respuesta") is None

    def test_la_factura_que_no_esta_en_pendientes_va_a_una_persona(self, horus, con_el_motor):
        page = horus(facturas={"HUS999999": {"radicado": "1", "valor": "$ 1", "renglones": [_UNA]}})
        with pytest.raises(
            radicador_comun.RequierePersona, match="no está en la pestaña PENDIENTES"
        ):
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )

    def test_si_horus_no_confirma_el_renglon_queda_dudosa(self, horus, con_el_motor):
        page = horus(fallaEnElRenglon=0)
        avisos: list[str] = []
        with pytest.raises(RuntimeError, match="guardada con éxito"):
            rgf.radicar(
                page,
                _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]),
                lambda: avisos.append(1),
            )
        assert avisos == [1]  # ya se había avisado: el motor la manda a verificación

    def test_la_dudosa_trae_el_pantallazo_y_lo_que_dijo_horus(self, horus, con_el_motor, caplog):
        """27-11-2026, 14:08, el piloto de la HUS0000580849 (trabajo #50): el robot no vio
        «Respuesta guardada con éxito» después del ✓ y la dejó dudosa, sin pantallazo y sin
        decir qué tenía Horus en la pantalla. Nadie pudo saber por qué. Ahora la dudosa
        trae lo que decía Horus, cómo quedó el renglón y la ruta del pantallazo."""
        page = horus(errorAlGuardar="Debe adjuntar el soporte del servicio")
        caplog.set_level("INFO", logger="radicador.fomag")
        with pytest.raises(RuntimeError) as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        motivo = str(e.value)
        assert "\n" not in motivo
        assert motivo.startswith("Horus no dijo «Respuesta guardada con éxito» después del ✓.")
        assert "Horus decía: «Debe adjuntar el soporte del servicio»" in motivo
        foto = Path(motivo.split("Pantallazo: ", 1)[1])
        assert foto.is_file() and foto.name.startswith("FOMAG_HUS580849_fallo_")
        # Cómo quedó el renglón: el código escrito y el ✓ todavía activo (no guardó).
        assert "después del ✓: Cod. rta1 «RE9901" in caplog.text
        assert "el ✓ activo" in caplog.text
        assert page.evaluate("window.__log") == []

    def test_si_horus_no_dice_nada_tambien_lo_dice(self, horus, con_el_motor):
        page = horus(fallaEnElRenglon=0)
        with pytest.raises(RuntimeError, match="Horus no mostró ningún aviso. Pantallazo: "):
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )

    def test_sin_el_aviso_del_adjunto_queda_el_pantallazo(self, horus, con_el_motor, caplog):
        """El piloto: «no vi el aviso Adjunto cargado; el pantallazo lo muestra», y no había
        pantallazo. Ahora lo hay, con lo que decía Horus y lo que muestra la casilla."""
        page = horus(sinAvisoDeAdjunto=True)
        caplog.set_level("INFO", logger="radicador.fomag")
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"  # el robot sigue como antes
        assert "no vi el aviso «Adjunto cargado». Horus no mostró ningún aviso." in caplog.text
        assert "La casilla «Archivo» dice: «📎»." in caplog.text
        assert list(con_el_motor.glob("FOMAG_HUS580849_sin_adjunto_*.png"))

    @pytest.mark.parametrize("venia_guardado", [True, False], ids=["venia_guardado", "en_esta"])
    def test_el_aun_no_existe_con_el_renglon_guardado_sigue(
        self, horus, con_el_motor, caplog, venia_guardado
    ):
        """17-12-2026, HUS0000585876 (trabajo #73): con el renglón guardado, Horus contestó
        «Aun no existe una respuesta!» al PDF. El robot siguió con GUARDAR RESPUESTA, la
        factura salió de PENDIENTES y la respuesta quedó con su PDF: «el pdf es el mismo
        que enviamos del motor» (Yesid). Con el renglón guardado ese aviso no para al
        robot, y el PDF se sube una sola vez, para que no quede dos veces."""
        cfg = {"aunNoExistePeroLoGuarda": True}
        if venia_guardado:
            cfg["facturas"] = {
                "HUS580849": self._guardado(
                    codigo="RE9901", detalle=TEXTO_TA, acepta="0", noAcepta="117300"
                )
            }
        page = horus(**cfg)
        caplog.set_level("INFO", logger="radicador.fomag")
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        assert "Horus dijo «Aun no existe una respuesta!» al subir el PDF" in caplog.text
        assert ("que ya venía guardado" in caplog.text) is venia_guardado
        log = page.evaluate("window.__log")
        assert log.count("📎") == 1 and log[-1] == "GUARDAR RESPUESTA"
        assert page.evaluate("window.__respuesta")["0"]["archivo"] == "HUS0000580849.pdf"
        assert list(con_el_motor.glob("FOMAG_HUS580849_aun_no_existe_*.png"))

    def test_lo_que_falla_antes_del_aviso_sigue_sin_quedar_dudoso(self, horus, con_el_motor):
        """El pantallazo no cambia lo que queda: si falla antes del primer ✓, no se envió
        nada (FALLIDA) o va a una persona, como antes."""
        page = horus(maxlength=40)
        avisos: list[int] = []
        with pytest.raises(radicador_comun.RequierePersona, match="Horus recibe 40"):
            rgf.radicar(
                page,
                _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]),
                lambda: avisos.append(1),
            )
        assert avisos == []
        assert list(con_el_motor.glob("FOMAG_HUS580849_fallo_*.png"))

    def test_el_pdf_antes_del_chulo_borra_el_renglon(self, horus, con_el_motor):
        """27-11-2026, 14:59, el piloto de la HUS0000580849 (trabajo #51), ya con el robot que
        dice qué contesta Horus:

            no vi el aviso «Adjunto cargado». Horus decía: «Procesando Información · Aun no
            existe una respuesta!».
            después del ✓: Cod. rta1 «vacío» · el ✓ activo · «Archivo» activo
            Horus decía: «Debe diligenciar los datos obligatorios!».

        En PENDIENTES la respuesta nace con el ✓. Con el PDF antes, Horus no lo recibe y
        vuelve a pintar el renglón: el código y la plata que el robot había escrito se
        pierden, y el ✓ ya no tiene qué guardar. El robot lo traía de RATIFICADAS, donde la
        respuesta ya existe y el PDF va antes del ✓."""
        from responder_glosas_fomag import _celda

        page = horus()
        page.evaluate("abrir('HUS580849')")
        form = rgf._leer_formulario(page)
        h = form.renglones[0]
        rgf._llenar_renglon(page, form, h, _del_motor("TA0201", "890282H", 117300, TEXTO_TA))
        cod_rta1 = _celda(form.filas[0], form.idx["cod_rta1"])
        assert "RE9901" in rgf._valor_del_desplegable(cod_rta1)
        pdf = con_el_motor / "HUS0000580849.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF-1.4")
        estado, dijo = rgf._subir_el_pdf(page, _celda(form.filas[0], form.idx["archivo"]), pdf)
        assert estado == rgf.NO_LO_RECIBIO and "Aun no existe una respuesta!" in dijo
        assert rgf._valor_del_desplegable(cod_rta1) == ""  # se perdió lo escrito
        assert page.evaluate("window.__log") == []

    def test_el_pdf_va_despues_del_chulo(self, horus, con_el_motor):
        """Como la radicó Yesid con la grabadora abierta (27-11-2026, 15:2x): el ✓ guarda el
        renglón («Respuesta a glosa guardada con éxito!»), el PDF entra después («Adjunto
        cargado con éxito!») y GUARDAR RESPUESTA la envía con su PDF («Respuesta guardada
        con éxito.»)."""
        page = horus()
        rgf.radicar(page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None)
        assert page.evaluate("window.__log") == ["✓", "📎", "GUARDAR RESPUESTA"]
        assert page.evaluate("window.__respuesta")["0"]["archivo"] == "HUS0000580849.pdf"

    def test_si_horus_no_recibe_el_pdf_no_se_oprime_guardar_respuesta(self, horus, con_el_motor):
        """El renglón ya quedó guardado con el ✓, pero la respuesta no sale sin su PDF: el
        robot para antes de GUARDAR RESPUESTA, con lo que dijo Horus y el pantallazo."""
        page = horus(rechazaElAdjunto="No se pudo cargar el archivo")
        with pytest.raises(RuntimeError) as e:
            rgf.radicar(
                page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
            )
        motivo = str(e.value)
        assert motivo.startswith(
            "Horus no recibió el PDF del renglón después del ✓, y no se oprimió GUARDAR"
        )
        assert "Horus decía: «No se pudo cargar el archivo»" in motivo
        assert "Pantallazo: " in motivo
        assert page.evaluate("window.__log") == ["✓"]

    def test_nunca_oprime_reiniciar_glosa(self, horus, con_el_motor):
        """Guardado el renglón, Horus cambia el ✓ por «Reiniciar glosa» (pantallazo de Yesid,
        27-11-2026), y oprimirlo borra la respuesta. Si el robot llegara a un renglón así,
        para sin tocarlo."""
        from responder_glosas_fomag import _celda

        ya = {
            "radicado": "17590465",
            "valor": "$ 117.300",
            "renglones": [_UNA],
            "guardados": {"0": {"codigo": "RE9901", "detalle": "x"}},
        }
        page = horus(facturas={"HUS580849": ya})
        page.evaluate("abrir('HUS580849')")
        form = rgf._leer_formulario(page)
        guardar = _celda(form.filas[0], form.idx["guardar"])
        assert "Reiniciar glosa" in guardar.inner_html()
        with pytest.raises(radicador_comun.RequierePersona, match="Reiniciar glosa"):
            rgf._guardar_el_renglon(page, form.filas[0], form.idx["guardar"])
        assert page.evaluate("window.__log") == []
        assert page.evaluate("Object.keys(servidor['HUS580849'])") == ["0"]

    @pytest.mark.parametrize(
        ("patron", "aviso"),
        [
            ("_AVISO_GUARDADA", "Respuesta a glosa guardada con éxito!"),
            ("_AVISO_ADJUNTO", "Adjunto cargado con éxito!"),
            ("_AVISO_GUARDADA", "Respuesta guardada con éxito."),
        ],
    )
    def test_los_avisos_de_horus_de_verdad(self, patron, aviso):
        """Los avisos de los pantallazos de Yesid (27-11-2026) son los que espera el robot."""
        import re

        cuerpo = getattr(rgf, patron).split("/")[1]
        assert re.search(cuerpo, aviso, re.IGNORECASE), (patron, aviso)

    @pytest.mark.parametrize(
        ("patron", "aviso"),
        [
            ("_NO_RECIBIO_EL_PDF", "Aun no existe una respuesta!"),
            ("_NO_GUARDO", "Debe diligenciar los datos obligatorios!"),
        ],
    )
    def test_los_no_de_horus_de_verdad(self, patron, aviso):
        assert getattr(rgf, patron).search(aviso)
        assert not getattr(rgf, patron).search("Procesando Información")

    def test_lo_que_dice_horus_no_trae_el_formulario_entero(self, navegador, tmp_path):
        page = navegador.new_page()
        page.set_content(
            "<div role='status'>Adjunto cargado con exito</div>"
            "<div role='alert' style='display:none'>oculto</div>"
            f"<div role='dialog' class='v-dialog--active'>{'x ' * 400}</div>"
        )
        assert rgf.lo_que_dice_horus(page) == ["Adjunto cargado con exito"]
        assert rgf.lo_que_dijo([]) == "Horus no mostró ningún aviso."
        assert rgf.lo_que_dijo(["A", "B"]) == "Horus decía: «A · B»."

    def test_el_guardar_del_cuadro_fuera_de_la_pantalla(self, horus, con_el_motor, monkeypatch):
        """27-11-2026, 13:15, el ensayo de verdad de la HUS0000580849 (corrida #48): el
        escrito largo estiró el cuadro de «Detalle rta1 prestador», que está fijo en la
        pantalla, y su GUARDAR quedó por debajo del borde. El clic esperó 30 s («element is
        outside of the viewport») y el robot se cayó. Ahora el botón se oprime igual."""
        monkeypatch.setattr(rgf, "ESPERA_DEL_CLIC_MS", 800)
        page = horus(cuadroAlto=1400)
        # La condición del PC: el GUARDAR del cuadro, abierto, queda fuera de la pantalla.
        page.evaluate("abrir('HUS580849'); abrirCuadro(0)")
        abajo = page.evaluate(
            "document.querySelector('#cuadro button:last-child').getBoundingClientRect().top"
        )
        assert abajo > 900, "el GUARDAR del cuadro tenía que quedar fuera de la pantalla"
        page.evaluate("cancelarCuadro(); mostrarGrilla()")
        radicado, _ = rgf.radicar(
            page, _fila([_del_motor("TA0201", "890282H", 117300, TEXTO_TA)]), lambda: None
        )
        assert radicado == "FOMAG-17590465"
        assert page.evaluate("window.__respuesta")["0"]["detalle"] == TEXTO_TA

    def test_si_el_ensayo_falla_el_ultimo_renglon_dice_que_paso(self, tmp_path):
        """27-11-2026, 13:15: el ensayo se cayó con el traceback de Playwright, y la
        ventana de «Marcar radicada» mostró su último renglón: «- waiting 500ms». Ahora
        es una sola línea: qué falló y que Horus no guardó nada."""
        error = TimeoutError(
            "Locator.click: Timeout 30000ms exceeded.\nCall log:\n  - waiting 500ms"
        )
        foto = tmp_path / "ENSAYO_FOMAG_HUS580849_fallo.png"
        linea = rgf.lo_que_fallo_en_el_ensayo(error, foto)
        assert "\n" not in linea and "waiting" not in linea
        assert linea.startswith("El ensayo no terminó (TimeoutError: Locator.click: Timeout")
        assert "Horus no guardó nada" in linea and str(foto) in linea

    def test_el_ensayo_con_el_cuadro_fuera_de_la_pantalla(self, horus, tmp_path, monkeypatch):
        monkeypatch.setattr(rgf, "ESPERA_DEL_CLIC_MS", 800)
        page = horus(cuadroAlto=1400)
        datos = {
            "factura": "HUS0000580849",
            "renglones": [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)],
        }
        assert rgf.ensayar(page, datos, tmp_path / "ensayo", None) == 0
        assert page.evaluate("window.__log") == [] and page.evaluate("window.__respuesta") is None

    def test_el_ensayo_llena_sale_sin_guardar_y_comprueba_que_nada_quedo(self, horus, tmp_path):
        page = horus()
        datos = {
            "factura": "HUS0000580849",
            "renglones": [_del_motor("TA0201", "890282H", 117300, TEXTO_TA)],
        }
        evidencias = tmp_path / "ensayo"
        assert rgf.ensayar(page, datos, evidencias, None) == 0
        assert page.evaluate("window.__log") == [] and page.evaluate("window.__respuesta") is None
        fotos = sorted(p.name for p in evidencias.glob("*.png"))
        assert len(fotos) == 2 and fotos[0].startswith("ENSAYO_FOMAG_HUS580849_")
        # Lo que va en cada renglón, con el escrito entero, para revisarlo antes del piloto.
        lo_que_va = (evidencias / "ENSAYO_FOMAG_HUS580849_lo_que_va.txt").read_text(
            encoding="utf-8"
        )
        assert "TA0201 890282 $117.300 → RE9901 · acepta $0 · no acepta $117.300" in lo_que_va
        assert TEXTO_TA in lo_que_va
