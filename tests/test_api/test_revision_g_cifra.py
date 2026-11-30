"""La cifra que escribe el motor no se cambia por la frase neutra (séptima revisión, 20-10-2026).

Hallazgo de la séptima revisión en contra (frente «cifra»). La red de la Ronda
11 (`_neutralizar_alucinaciones_prompt`) cambia toda cifra de $100.000 o de
$1.000.000 por «EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE», porque el
prompt viejo las enseñaba como ejemplo y la IA las copiaba. Lo hacía sin mirar
nada, así que también se llevaba la cifra que el propio motor escribió. Con la
AU0601 de la HUS0000538275:

1. «Aceptar parcial» de $100.000 sobre $804.000: la base quedaba en $100.000 y
   RE9801, y el papel decía «SE RECONOCE COMO PROCEDENTE LA SUMA DE EL VALOR
   OBJETADO CONSIGNADO EN EL EXPEDIENTE». Igual con $1.000.000 de $2.500.000,
   por /analizar y por «Re-analizar».
2. «Aceptar 100 %» de una glosa de $100.000: ni el cuadro ni el párrafo decían
   la cifra.
3. Una diferencia de $100.000 ($100.000 aceptados de $200.000): la red borraba
   la diferencia, el router no encontraba la defensa y cambiaba el papel por la
   plantilla vieja («… SE SUSTENTA EN LA ARGUMENTACIÓN … QUE SE ANEXA»).
4. Restaurar una versión de esa glosa de $100.000 aceptada al 100 %, con la
   misma plata, daba 409: el papel no traía la cifra que había que comparar.

El arreglo es un dato, no una red nueva: la red recibe las cifras que no
inventó la IA (las de la glosa y las que puso el motor, las mismas que ya
recibe la red de la Ronda 13) y las dos reglas de plata se saltan la cifra que
está en esa lista. Sin la lista hace lo mismo que antes. Un $100.000 que no
está en la glosa ni lo puso el motor se sigue cambiando.

Corre el motor de verdad, con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.glosa_service import GlosaService, _neutralizar_alucinaciones_prompt
from tests.test_api.test_restaurar_version_no_cambia_la_plata import (  # noqa: F401 — fixtures
    _foto,
    _la_glosa,
    _restaurar,
    _version,
)
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    TEXTO,
    _analizar,
    _guardada,
    client,
    db_session,
    llamadas_ia,
)

NEUTRA = "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE"
GLOSA_DE = (
    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ {} - SIN AUTORIZACION"
)
# La defensa que escribe la IA de prueba (`test_revision_b_plata.client`).
DEFENSA = "AUTORIZACIÓN NÚMERO 123 VIGENTE"


def _plano(html: str | None) -> str:
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _ultima(db_session) -> GlosaRecord:  # noqa: F811
    g = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    db_session.refresh(g)
    return g


# ── La red sola ────────────────────────────────────────────────────────────
class TestLaRedConLaLista:
    def test_sin_la_lista_hace_lo_de_siempre(self):
        """Sin cifras legítimas, igual que en la Ronda 11."""
        for d in ("LA SUMA DE $100.000, SOBRE LA CUAL", "FACTURADO POR $1.000.000 EN TOTAL"):
            r = _neutralizar_alucinaciones_prompt(d)
            assert "$1" not in r and NEUTRA in r.upper(), r

    @pytest.mark.parametrize(
        "texto,legitimas",
        [
            ("LA SUMA DE $100.000, SOBRE LA CUAL", ("100000",)),
            ("LA SUMA DE $ 100.000, SOBRE LA CUAL", ("100000",)),
            ("LA SUMA DE $1.000.000, SOBRE LA CUAL", ("1000000",)),
            ("LA SUMA DE $1000000, SOBRE LA CUAL", ("1000000",)),
            # La cifra que trae el texto de la glosa, con o sin centavos.
            ("POR $100.000, RECONOCIENDO", (GLOSA_DE.format("100.000"),)),
            ("POR $100.000, RECONOCIENDO", (GLOSA_DE.format("100.000,00"),)),
            ("POR $1.000.000,00 RECONOCIENDO", (GLOSA_DE.format("1.000.000"),)),
            # Lo facturado y lo pactado, como los escribe el motor.
            ("FACTURADO POR $1.000.000 Y PACTADO", ("$1.000.000", "$900.000")),
        ],
    )
    def test_la_cifra_legitima_se_queda(self, texto, legitimas):
        r = _neutralizar_alucinaciones_prompt(texto, cifras_legitimas=legitimas)
        assert r == texto, r

    @pytest.mark.parametrize(
        "texto,legitimas",
        [
            # El caso de la Ronda 11: TRAMADOL de $1.800, la IA escribió $100.000.
            ("SERVICIO FACTURADO POR $100.000.", (GLOSA_DE.format("1.800"), "$ 1.800")),
            ("SERVICIO FACTURADO POR $1.000.000.", (GLOSA_DE.format("1.800"), "$ 1.800")),
            # Una cifra que solo se parece a una legítima no cuenta.
            ("SERVICIO FACTURADO POR $100.000.", ("1000000", "10000")),
            ("SERVICIO FACTURADO POR $100.000.", (GLOSA_DE.format("100.000.000"),)),
        ],
    )
    def test_la_cifra_inventada_se_sigue_cambiando(self, texto, legitimas):
        r = _neutralizar_alucinaciones_prompt(texto, cifras_legitimas=legitimas)
        assert "$1" not in r and NEUTRA in r.upper(), r

    def test_la_lista_no_salva_los_otros_rellenos(self):
        """La lista es solo para las dos de plata: «CUPS 1234» y «GLOSA 12345»
        se cambian aunque esos números estén en la glosa."""
        d = "CON CUPS 1234 DE LA GLOSA 12345 POR $100.000."
        r = _neutralizar_alucinaciones_prompt(d, cifras_legitimas=("1234 12345 100000",))
        assert "CUPS 1234" not in r and "GLOSA 12345" not in r
        assert "$100.000" in r

    def test_una_legitima_y_una_inventada_en_el_mismo_texto(self):
        d = "LA SUMA DE $100.000 Y EL TOTAL DE $1.000.000."
        r = _neutralizar_alucinaciones_prompt(d, cifras_legitimas=("100000",))
        assert "$100.000" in r and "$1.000.000" not in r and NEUTRA in r.upper()


# ── Aceptar parcial: el papel dice cuánto se acepta ──────────────────────────
CASOS_PARCIAL = [
    pytest.param("804.000", 804_000, 100_000, "$100.000", "$704.000", id="100000-de-804000"),
    pytest.param("2.500.000", 2_500_000, 1_000_000, "$1.000.000", "$1.500.000", id="1M-de-2.5M"),
]


@pytest.mark.parametrize("objetado_txt,objetado,aceptado,cifra,diferencia", CASOS_PARCIAL)
def test_parcial_por_analizar_dice_la_cifra(
    client,  # noqa: F811
    db_session,  # noqa: F811
    objetado_txt,
    objetado,
    aceptado,
    cifra,
    diferencia,  # noqa: F811
):
    r = _analizar(
        client,
        tabla_excel=GLOSA_DE.format(objetado_txt),
        modo_respuesta="aceptar_parcial",
        valor_aceptado_parcial=str(aceptado),
    )
    assert r.status_code == 200, r.text
    g = _ultima(db_session)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == (
        "PARCIALMENTE_ACEPTADA",
        aceptado,
        "RE9801",
    )
    papel = _plano(g.dictamen)
    assert f"LA SUMA DE {cifra}," in papel, papel[:900]
    assert f"LA DIFERENCIA DE {diferencia} NO ES ACEPTADA" in papel
    assert NEUTRA not in papel, papel[:900]
    assert _plano(r.json().get("dictamen")) == papel


@pytest.mark.parametrize("objetado_txt,objetado,aceptado,cifra,diferencia", CASOS_PARCIAL)
def test_parcial_por_reanalizar_dice_la_cifra(
    client,  # noqa: F811
    db_session,  # noqa: F811
    objetado_txt,
    objetado,
    aceptado,
    cifra,
    diferencia,  # noqa: F811
):
    g = _guardada(
        db_session, valor_objetado=objetado, texto_glosa_original=GLOSA_DE.format(objetado_txt)
    )
    r = client.post(
        f"/glosas/{g.id}/reanalizar",
        json={
            "tono": "conciliador",
            "modo_respuesta": "aceptar_parcial",
            "valor_aceptado_parcial": aceptado,
        },
    )
    assert r.status_code == 200, r.text
    db_session.refresh(g)
    assert (g.valor_aceptado, g.codigo_respuesta) == (aceptado, "RE9801")
    papel = _plano(g.dictamen)
    assert f"LA SUMA DE {cifra}," in papel, papel[:900]
    assert f"LA DIFERENCIA DE {diferencia} NO ES ACEPTADA" in papel
    assert NEUTRA not in papel, papel[:900]


# ── Una glosa de $100.000: la cifra en el cuadro y en el párrafo ─────────────
def test_aceptar_total_de_una_glosa_de_100000(client, db_session):  # noqa: F811
    r = _analizar(client, tabla_excel=GLOSA_DE.format("100.000"), modo_respuesta="aceptar_total")
    assert r.status_code == 200, r.text
    g = _ultima(db_session)
    assert (g.estado, g.valor_aceptado, g.codigo_respuesta) == ("ACEPTADA", 100_000, "RE9702")
    papel = _plano(g.dictamen)
    assert re.search(r"AU0601 \$ ?100\.000 RE9702", papel), papel[:600]
    assert re.search(r"ACEPTA LA GLOSA AU0601 POR \$ ?100\.000", papel), papel[:900]
    assert NEUTRA not in papel, papel[:900]


@pytest.mark.parametrize("modo", ["defender", "aceptar_parcial"])
def test_lo_objetado_de_una_glosa_de_100000(client, db_session, modo):  # noqa: F811
    campos = dict(tabla_excel=GLOSA_DE.format("100.000"), modo_respuesta=modo)
    if modo == "aceptar_parcial":
        campos["valor_aceptado_parcial"] = "40000"
    r = _analizar(client, **campos)
    assert r.status_code == 200, r.text
    papel = _plano(_ultima(db_session).dictamen)
    assert re.search(r"AU0601 \$ ?100\.000 RE9[89]01", papel), papel[:600]
    if modo == "aceptar_parcial":
        assert "DEL VALOR TOTAL OBJETADO ($100.000)" in papel, papel[:900]
    assert NEUTRA not in papel, papel[:900]


# ── Una diferencia de $100.000 ya no tumba el papel ─────────────────────────
@pytest.mark.parametrize(
    "objetado_txt,aceptado,cifra",
    [("200.000", 100_000, "$100.000"), ("804.000", 704_000, "$704.000")],
)
def test_la_diferencia_de_100000_conserva_la_defensa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    objetado_txt,
    aceptado,
    cifra,  # noqa: F811
):
    r = _analizar(
        client,
        tabla_excel=GLOSA_DE.format(objetado_txt),
        modo_respuesta="aceptar_parcial",
        valor_aceptado_parcial=str(aceptado),
    )
    assert r.status_code == 200, r.text
    papel = _plano(_ultima(db_session).dictamen)
    assert f"LA SUMA DE {cifra}," in papel, papel[:900]
    assert "LA DIFERENCIA DE $100.000 NO ES ACEPTADA" in papel, papel[:900]
    assert DEFENSA in papel, "se perdió la defensa de la diferencia"
    assert "QUE SE ANEXA" not in papel, "volvió la plantilla vieja"
    motivos = " ".join(str(m) for m in (r.json().get("motivos_bloqueo") or []))
    assert "argumentación" not in motivos.lower(), motivos


# ── La cifra inventada se sigue cambiando, por la ruta de verdad ─────────────
@pytest.mark.parametrize(
    "inventada,modo,parcial",
    [("$100.000", "defender", ""), ("$1.000.000", "aceptar_parcial", "80000")],
)
def test_la_cifra_que_invento_la_ia_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    inventada,
    modo,
    parcial,  # noqa: F811
):
    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO "
            f"FACTURADO POR {inventada} SE PRESTÓ CON LA {DEFENSA}. SE SOLICITA EL "
            "LEVANTAMIENTO TOTAL.</argumento>",
            "prueba/fija",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    campos = dict(tabla_excel=TEXTO + " - SIN AUTORIZACION", modo_respuesta=modo)
    if parcial:
        campos["valor_aceptado_parcial"] = parcial
    r = _analizar(client, **campos)
    assert r.status_code == 200, r.text
    papel = _plano(_ultima(db_session).dictamen)
    assert DEFENSA in papel
    assert inventada not in papel, papel[:900]
    if parcial:
        assert "LA SUMA DE $80.000," in papel


# ── Restaurar la versión de la aceptada de $100.000 con la misma plata ───────
def test_restaurar_la_aceptada_de_100000_con_la_misma_plata(client, db_session):  # noqa: F811
    r = _analizar(client, tabla_excel=GLOSA_DE.format("100.000"), modo_respuesta="aceptar_total")
    assert r.status_code == 200, r.text
    g = _la_glosa(db_session)
    crear = _version(db_session, g.id, "CREAR")
    r = client.post(
        f"/glosas/{g.id}/reanalizar",
        json={"tono": "conciliador", "modo_respuesta": "aceptar_total"},
    )
    assert r.status_code == 200, r.text
    antes = _foto(db_session, g)
    assert antes[1:4] == ("ACEPTADA", 100_000, "RE9702")

    r = _restaurar(client, g.id, crear.id)
    assert r.status_code == 200, r.text
    despues = _foto(db_session, g)
    assert despues[1:4] == antes[1:4], "la plata cambió al restaurar"
    assert _plano(despues[0]) == _plano(crear.dictamen_html)


# ── La red corre con la lista por los dos caminos ───────────────────────────
@pytest.fixture
def espia(monkeypatch):
    """Lo que recibe la red en cada análisis. Si armar la lista fallara, la red
    entera dejaría de correr (la llamada va dentro de un try): por eso se
    comprueba que la llamen, en el camino de la IA y en el del texto fijo."""
    import app.services.glosa_service as gs

    original = gs._neutralizar_alucinaciones_prompt
    vistas: list[tuple[str, ...]] = []

    def _espia(texto, cifras_legitimas=()):
        vistas.append(tuple(cifras_legitimas))
        return original(texto, cifras_legitimas=cifras_legitimas)

    monkeypatch.setattr(gs, "_neutralizar_alucinaciones_prompt", _espia)
    return vistas


def test_por_el_camino_de_la_ia_recibe_lo_aceptado_y_las_clausulas(
    client,  # noqa: F811
    db_session,  # noqa: F811
    espia,
    monkeypatch,
):
    clausula = "CLÁUSULA QUINTA. EL VALOR DEL ANTICIPO ES DE UN MILLÓN DE PESOS ($1.000.000)."
    monkeypatch.setattr(
        "app.services.glosa_ia_prompts.get_clausulas_para_glosa",
        lambda **kw: [{"texto_literal": clausula}],
    )
    r = _analizar(
        client,
        tabla_excel=GLOSA_DE.format("804.000"),
        modo_respuesta="aceptar_parcial",
        valor_aceptado_parcial="100000",
    )
    assert r.status_code == 200, r.text
    assert len(espia) == 1, "la red no corrió"
    lista = espia[0]
    assert "100000" in lista and "704000" in lista
    assert any("804.000" in c for c in lista), lista
    assert clausula in lista


def test_por_el_camino_del_texto_fijo_la_red_sigue_corriendo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    espia,
):
    r = _analizar(client, tabla_excel=GLOSA_DE.format("100.000"), modo_respuesta="aceptar_total")
    assert r.status_code == 200, r.text
    assert len(espia) == 1, "la red no corrió en el texto fijo"
    assert any("100.000" in c for c in espia[0]), espia[0]


# ── Los textos fijos que traen la tarifa del motor (revisión del arreglo) ────
# La revisión en contra del arreglo de arriba encontró el mismo defecto por
# otro camino: los textos que arma el motor sin la IA y que llevan la tarifa
# (la ratificación con la cuenta, decisión de Yesid del 07-10; el texto
# canónico del Dispensario con el ítem del anexo; la tarifa exacta) perdían la
# cifra cuando la tarifa era de $100.000 o de $1.000.000 y no estaba escrita en
# la glosa. El papel quedaba diciendo que la tarifa del anexo era «EL VALOR
# OBJETADO CONSIGNADO EN EL EXPEDIENTE», y eso es falso: la glosa objeta otra
# cifra. Con $17.000 o $87.500 la cifra se conservaba.
@pytest.fixture
def motor_sin_ia(monkeypatch):
    """`GlosaService.analizar` completo, sin expediente y sin la IA: lo que
    escriba sale del motor. Devuelve las llamadas a la IA (deben ser cero)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from tests.test_services.test_lo_que_mostro_la_repeticion_del_07_10 import _SinExpediente

    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[str] = []

    async def _ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(user)
        return "<argumento>NO DEBERÍA LLAMARSE</argumento>", "prueba/fija"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", _ia)
    return llamadas


def _tarifa_del_anexo(pactado: int, facturado: int = 0) -> dict:
    """La creatinina del anexo de COOSALUD (prueba del 07-10), con otro valor.

    Es del contrato del contributivo (68001C00060340-24). Desde la malla del
    18-11-2026 los dos contratos de COOSALUD rigen en septiembre, y el motor solo
    hace la cuenta con el del régimen que diga el nombre: por eso las glosas de
    estas pruebas van a «COOSALUD CONTRIBUTIVO» (30-11-2026)."""
    from tests.test_services.test_lo_que_mostro_la_repeticion_del_07_10 import _info

    info = _info()
    info["valor_pactado_calc"] = float(pactado)
    info["tarifa"]["valor_pactado"] = float(pactado)
    if facturado:
        info["valor_facturado"] = float(facturado)
        info["recomendacion"] = {"accion": "DEFENDER_TOTAL"}
    return info


async def _escrito_del_motor(datos: dict, info_tarifa: dict | None = None) -> str:
    import app.services.glosa_service as gs
    from app.models.schemas import GlosaInput

    r = await gs.GlosaService(groq_api_key=None).analizar(
        GlosaInput(**datos), contratos_db={}, info_tarifa=info_tarifa
    )
    return gs._solo_texto_argumento(r.dictamen)


CIFRAS_DE_TARIFA = [
    pytest.param(17_000, "$ 17.000", id="17000-control"),
    pytest.param(100_000, "$ 100.000", id="100000"),
    pytest.param(1_000_000, "$ 1.000.000", id="1000000"),
]


@pytest.mark.parametrize("pactado,cifra", CIFRAS_DE_TARIFA)
async def test_la_ratificacion_con_la_cuenta_dice_la_tarifa(motor_sin_ia, pactado, cifra):
    from tests.test_services.test_lo_que_mostro_la_repeticion_del_07_10 import RATIFICADA_TA

    escrito = await _escrito_del_motor(
        dict(
            eps="COOSALUD CONTRIBUTIVO",
            etapa="RATIFICACION",
            tabla_excel=RATIFICADA_TA,
            valor_aceptado="0",
            numero_factura="HUS0000999920",
            fecha_radicacion="2026-09-15",
        ),
        _tarifa_del_anexo(pactado),
    )
    assert motor_sin_ia == [], "la ratificación con la cuenta la escribe el motor"
    assert f"CONSTA EN EL ANEXO TARIFARIO DE ESE CONTRATO: {cifra}." in escrito, escrito[:1500]
    assert NEUTRA not in escrito.upper(), escrito[:1500]
    # La cifra de la glosa sigue ahí, y no se volvió la de la tarifa.
    assert "$ 6.300" in escrito


@pytest.mark.parametrize(
    "valor,cifra",
    [
        pytest.param(87_500, "$87.500", id="87500-control"),
        pytest.param(100_000, "$100.000", id="100000"),
        pytest.param(1_000_000, "$1.000.000", id="1000000"),
    ],
)
async def test_el_texto_del_dispensario_dice_el_valor_del_item(
    motor_sin_ia, monkeypatch, valor, cifra
):
    """El ítem lo arma `_item_del_anexo_dmbug` de verdad; solo el catálogo
    (la base que cargó el coordinador) se reemplaza por una fila."""
    from types import SimpleNamespace

    import app.services.tarifa_lookup_service as tls

    fila = SimpleNamespace(descripcion="CONSULTA", codigo_cups="890201", valor=float(valor))
    monkeypatch.setattr(tls, "_buscar", lambda db, eps, cups: fila if cups == "890201" else None)
    escrito = await _escrito_del_motor(
        dict(
            eps="DISPENSARIO MEDICO",
            etapa="RESPUESTA",
            tabla_excel=(
                "TA0301 - SE LIQUIDA POR SOAT AL NO HABER TARIFA PACTADA - CUPS 890201 - "
                "CONSULTA - VALOR OBJETADO: $ 16.200"
            ),
            valor_aceptado="0",
            numero_factura="HUS0000999921",
        )
    )
    assert motor_sin_ia == [], "el texto canónico del Dispensario lo escribe el motor"
    assert "CORRESPONDE AL ÍTEM 890201 (CONSULTA) DEL ANEXO NO. 1" in escrito.upper()
    assert f"TARIFADO EN {cifra}." in escrito.upper(), escrito[:1500]
    assert NEUTRA not in escrito.upper(), escrito[:1500]


@pytest.mark.parametrize("pactado,cifra", CIFRAS_DE_TARIFA)
async def test_la_tarifa_exacta_dice_lo_facturado_y_lo_pactado(motor_sin_ia, pactado, cifra):
    """El texto fijo «COINCIDE EXACTAMENTE CON LA TARIFA PACTADA» (lo facturado
    igual a lo pactado del anexo, aprobado por Yesid el 01-10)."""
    escrito = await _escrito_del_motor(
        dict(
            eps="COOSALUD CONTRIBUTIVO",
            etapa="RESPUESTA",
            tabla_excel=(
                "TA0201 - DIFERENCIA EN TARIFA - CUPS 903895 - CREATININA EN SUERO - "
                "VALOR OBJETADO: $ 6.300"
            ),
            valor_aceptado="0",
            numero_factura="HUS0000999922",
            fecha_radicacion="2026-09-15",
        ),
        _tarifa_del_anexo(pactado, facturado=pactado),
    )
    assert motor_sin_ia == [], "la tarifa exacta la escribe el motor"
    assert f"EL VALOR UNITARIO FACTURADO ({cifra}) COINCIDE EXACTAMENTE" in escrito, escrito[:1500]
    assert NEUTRA not in escrito.upper(), escrito[:1500]


@pytest.mark.parametrize("inventada", ["$100.000", "$1.000.000"])
async def test_la_cifra_que_invento_la_ia_al_defender_la_tarifa_se_sigue_cambiando(
    motor_sin_ia, monkeypatch, inventada
):
    """Por el camino de la IA no hay texto fijo: una tarifa de $100.000 que no
    está en la glosa, ni en el anexo ($17.000), ni la escribió el motor, se
    sigue cambiando por la frase neutra."""
    import app.services.glosa_service as gs

    async def _ia(self, system, user, eps="", codigo="", **k):
        return (
            "<argumento>ESE HUS NO ACEPTA LA GLOSA TA0201 PORQUE LA TARIFA APLICADA "
            f"ES LA DEL CONTRATO VIGENTE, DE {inventada} POR UNIDAD. SE SOLICITA EL "
            "LEVANTAMIENTO TOTAL.</argumento>",
            "prueba/fija",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", _ia)
    escrito = await _escrito_del_motor(
        dict(
            eps="COOSALUD CONTRIBUTIVO",
            etapa="RESPUESTA",
            tabla_excel=(
                "TA0201 - DIFERENCIA EN TARIFA - CUPS 903895 - CREATININA EN SUERO - "
                "VALOR OBJETADO: $ 6.300"
            ),
            valor_aceptado="0",
            numero_factura="HUS0000999923",
            fecha_radicacion="2026-09-15",
        ),
        _tarifa_del_anexo(17_000),
    )
    assert "LA TARIFA APLICADA ES LA DEL CONTRATO VIGENTE" in escrito, "no escribió la IA"
    assert inventada not in escrito, escrito[:1500]
    assert NEUTRA in escrito.upper(), escrito[:1500]


def test_por_el_camino_de_la_ia_no_llega_ningun_texto_fijo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    espia,
):
    """Sin texto fijo, la lista no gana nada: ni un «None» convertido en texto."""
    r = _analizar(client, tabla_excel=GLOSA_DE.format("804.000"), modo_respuesta="defender")
    assert r.status_code == 200, r.text
    assert len(espia) == 1, "la red no corrió"
    assert "None" not in espia[0], espia[0]
    assert not any("ESE HUS NO ACEPTA" in c for c in espia[0]), espia[0]
