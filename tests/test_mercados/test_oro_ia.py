"""La IA y su guardia: lo que la IA invente se borra, y sin IA el bot sigue.

Groq se simula: aquí no hay clave ni se gasta cupo. La primera corrida con la
IA de verdad es en el PC de cartera (está dicho en la bitácora).
"""

from __future__ import annotations

import io
import urllib.error

import pytest

from mercados.oro import ia

DATOS = (
    "- Precio del oro al cierre del 18-11-2026: 3.741,90 USD por onza.\n"
    "- Cambio del oro: en el mes -9,67 %.\n"
    "- Tasa real a 10 años: 2,88 %; subió 8,0 pb en el último mes. r = -0,14.\n"
    "- Con apalancamiento 1:100 un 1,00 % en contra borra la cuenta."
)
FICHAS = "[F07] (verificado) un récord del 45 % de los bancos centrales — Consejo Mundial del Oro."


# ------------------------------------------------------------------ la guardia
def test_las_cifras_de_los_datos_pasan_aunque_se_redondeen_o_cambien_de_formato():
    texto = (
        "El oro cerró en 3.741,90 USD el 18 de noviembre. Bajó 9,7 % en el mes. "
        "La tasa real subió 8 pb (r = -0,14). En formato inglés: 3,741.9 USD. "
        "El 45 % de los bancos centrales quiere más oro [F07]."
    )
    g = ia.vigilar(texto, DATOS, FICHAS)
    assert g.quitadas == []
    assert "3.741,90" in g.texto and "[F07]" in g.texto


def test_una_cifra_inventada_borra_la_frase_y_dice_cual():
    texto = "El oro cerró en 3.741,90 USD. Los analistas esperan 4.500 USD a fin de año."
    g = ia.vigilar(texto, DATOS, FICHAS)
    assert "4.500" not in g.texto and "3.741,90" in g.texto
    assert len(g.quitadas) == 1 and "4.500" in g.quitadas[0]["motivo"]


def test_las_ordenes_de_compra_o_venta_se_borran():
    for orden in (
        "Compre ahora que está barato.",
        "Le recomiendo vender antes de la Fed.",
        "Es buen momento para entrar en largo.",
        "Abra una posición con stop corto.",
    ):
        g = ia.vigilar(f"El oro cerró en 3.741,90 USD. {orden}", DATOS)
        assert g.quitadas and g.quitadas[0]["motivo"] == "da una orden de compra o venta", orden
        assert orden not in g.texto


def test_una_fecha_que_no_esta_en_los_datos_se_borra():
    g = ia.vigilar(
        "El 3 de diciembre la Fed subirá tasas. El cierre del 18-11-2026 fue malo.", DATOS
    )
    assert len(g.quitadas) == 1 and "fecha" in g.quitadas[0]["motivo"]
    assert "18-11-2026" in g.texto


def test_cuentas_pequenas_y_anios_no_necesitan_estar_en_los_datos():
    g = ia.vigilar("Son tres factores en contra y dos a favor, como en 2022. Hay 4 grupos.", DATOS)
    assert g.quitadas == []


def test_ee_uu_no_parte_la_frase():
    g = ia.vigilar("La bolsa de EE. UU. cayó 9,67 % en el mes.", DATOS)
    assert g.quitadas == [] and "EE. UU." in g.texto


# ------------------------------------------------------------------ la llamada
class FalsoGroq:
    """Contesta como Groq, según el modelo, sin red."""

    def __init__(self, por_modelo):
        self.por_modelo = por_modelo
        self.cuerpos = []
        self.cabeceras = []

    def __call__(self, url, cuerpo, cabeceras, espera):
        self.cuerpos.append(cuerpo)
        self.cabeceras.append(cabeceras)
        respuesta = self.por_modelo[cuerpo["model"]]
        if isinstance(respuesta, tuple):  # (código, lo que trae la respuesta)
            codigo, texto = respuesta
            raise urllib.error.HTTPError(url, codigo, "error", {}, io.BytesIO(texto))
        if isinstance(respuesta, int):
            raise urllib.error.HTTPError(url, respuesta, "error", {}, io.BytesIO(b""))
        return {"choices": [{"message": {"content": respuesta}}]}


def test_si_el_primer_modelo_no_tiene_cupo_pasa_al_segundo():
    falso = FalsoGroq({"openai/gpt-oss-120b": 429, "openai/gpt-oss-20b": "texto"})
    texto, modelo = ia.preguntar("s", "u", "clave", enviar=falso)
    assert (texto, modelo) == ("texto", "openai/gpt-oss-20b")
    assert (
        falso.cuerpos[0]["reasoning_effort"] == "low"
        and falso.cuerpos[0]["include_reasoning"] is False
    )


def test_clave_rechazada_lo_dice_claro():
    with pytest.raises(ia.SinIA, match="rechazó la clave"):
        ia.preguntar("s", "u", "mala", enviar=FalsoGroq({"openai/gpt-oss-120b": 401}))


def test_si_ninguno_contesta_lo_dice():
    falso = FalsoGroq({"openai/gpt-oss-120b": 503, "openai/gpt-oss-20b": ""})
    with pytest.raises(ia.SinIA, match="vacía"):
        ia.preguntar("s", "u", "clave", enviar=falso)


def test_sin_clave_no_falla_y_dice_como_ponerla(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ia, "clave_groq", lambda: None)
    r = ia.redactar(DATOS, FICHAS, ia.TAREA_LECTURA)
    assert r["texto"] is None and "setx GROQ_API_KEY" in r["motivo"]


def test_la_clave_se_lee_del_entorno_o_del_env(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "de-entorno")
    assert ia.clave_groq(tmp_path) == "de-entorno"
    monkeypatch.delenv("GROQ_API_KEY")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "# comentario\nexport GROQ_API_KEY='del-env'\n", encoding="utf-8"
    )
    assert ia.clave_groq(tmp_path) == "del-env"


def test_redactar_pasa_la_respuesta_por_la_guardia():
    respuesta = (
        "El oro cerró en 3.741,90 USD el 18-11-2026.\n\n"
        "La tasa real subió 8 pb. El oro llegará a 3.000 USD.\n\n"
        "Compre si baja más."
    )
    falso = FalsoGroq({"openai/gpt-oss-120b": respuesta})
    r = ia.redactar(DATOS, FICHAS, ia.TAREA_LECTURA, clave="x", enviar=falso)
    assert r["modelo"] == "openai/gpt-oss-120b"
    assert "3.000" not in r["texto"] and "Compre" not in r["texto"]
    assert "3.741,90" in r["texto"] and "8 pb" in r["texto"]
    assert len(r["guardia"]["quitadas"]) == 2
    # Lo que la IA recibe: los datos, las fichas y la tarea, nada más.
    usuario = falso.cuerpos[0]["messages"][1]["content"]
    assert DATOS in usuario and FICHAS in usuario
    assert "No pronostique" in falso.cuerpos[0]["messages"][0]["content"]


def test_si_la_guardia_borra_todo_se_dice_y_no_se_rotula_como_ia():
    falso = FalsoGroq({"openai/gpt-oss-120b": "El oro llegará a 9.999 USD. Compre ya."})
    r = ia.redactar(DATOS, FICHAS, ia.TAREA_LECTURA, clave="x", enviar=falso)
    assert r["texto"] is None and r["modelo"] == "openai/gpt-oss-120b"
    assert "la guardia borró todo" in r["motivo"]
    assert len(r["guardia"]["quitadas"]) == 2


# ------------------------------------------------------------------ el 403 del 20-11
def test_el_bot_se_presenta_ante_groq():
    """Sin identificación, el escudo de Cloudflare de Groq contesta 403 (código
    1010) antes de mirar la clave. Pasó en la primera corrida real en el PC."""
    falso = FalsoGroq({"openai/gpt-oss-120b": "texto"})
    ia.preguntar("s", "u", "clave", enviar=falso)
    agente = falso.cabeceras[0]["User-Agent"]
    assert agente == ia.AGENTE and "urllib" not in agente.lower()


def test_la_identificacion_llega_de_verdad_a_la_peticion(monkeypatch):
    vistas = []

    class Respuesta:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return b'{"choices": [{"message": {"content": "hola"}}]}'

    def urlopen(peticion, timeout):
        vistas.append(peticion)
        return Respuesta()

    monkeypatch.setattr(ia.urllib.request, "urlopen", urlopen)
    texto, _ = ia.preguntar("s", "u", "clave")
    assert texto == "hola"
    assert vistas[0].get_header("User-agent") == ia.AGENTE


def test_el_motivo_dice_que_paso_con_cada_modelo():
    bloqueo = (403, b"error code: 1010\n")
    falso = FalsoGroq({"openai/gpt-oss-120b": bloqueo, "openai/gpt-oss-20b": 429})
    with pytest.raises(ia.SinIA) as error:
        ia.preguntar("s", "u", "clave", enviar=falso)
    mensaje = str(error.value)
    assert "openai/gpt-oss-120b: 403, el escudo de Cloudflare" in mensaje
    assert "openai/gpt-oss-20b: 429, se acabó el cupo gratis" in mensaje
