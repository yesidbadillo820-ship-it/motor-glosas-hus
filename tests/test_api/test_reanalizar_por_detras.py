"""«Re-analizar» ya no depende de que la conexión aguante (18-11-2026, glosa #9444).

LO QUE PASÓ. Yesid abrió la glosa #9444, escogió «IA de pago» y oprimió la
flecha. El motor acababa de reiniciarse y estaba armando otra vez la lista de
soportes. A los 100 s el túnel cortó la petición («error 524») y la pantalla
dijo «No se pudo regenerar el dictamen… El dictamen anterior sigue vigente».

Ese día se comprobó, cortando la conexión a mitad de un re-análisis en el motor
de prueba, que el motor NO se detiene: sigue, llama a la IA y cambia el escrito.
La pantalla decía una cosa y el motor hacía otra, y con la IA de pago la plata
se gastaba igual.

LO QUE QUEDA. Cuando la pantalla manda su número de trabajo (`trace_id`), la
misma ruta contesta enseguida y el re-análisis corre aparte. El resultado se
recoge con `GET /analizar/resultado/{trace_id}`, como en «Analizar». Sin número
la ruta espera hasta el final, como siempre.

Y «Re-analizar» lee los soportes de la factura igual que «Analizar». Antes le
pasaba a la IA los soportes vacíos. El 18-11 se hizo con la «IA de pago» (PN-44:
«se necesita que vea el soporte y saque un buen concepto»), y desde el 19-11
también con «Automático» (PN-47, Yesid: «si claro debe leer los soportes»).

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from app.models.db import AuditLogRecord, DictamenVersionRecord, GlosaRecord
from app.services import resultados_analisis as res
from app.services.glosa_service import GlosaService, IANoDisponibleError
from tests.test_api.test_la_ia_lee_lo_que_exige_la_causal import (  # noqa: F401 — fixtures
    CL0101,
    expediente_en_el_share,
)
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    FACTURA,
    _guardada,
    client,
    db_session,
    llamadas_ia,
)

ARGUMENTO = (
    "<argumento>LA ESE HUS NO ACEPTA LA GLOSA PORQUE EL SERVICIO SE PRESTÓ CON LA AUTORIZACIÓN "
    "NÚMERO 123 VIGENTE Y ESTÁ SOPORTADO EN LA HISTORIA CLÍNICA DEL PACIENTE. LA ESTANCIA FUE "
    "ORDENADA POR EL MÉDICO TRATANTE. SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA.</argumento>"
)


@pytest.fixture(autouse=True)
def _registro_limpio():
    res._vaciar_para_pruebas()
    yield
    res._vaciar_para_pruebas()


def _esperar(client, numero: str, segundos: float = 10.0) -> dict:  # noqa: F811
    """Consulta corta, repetida: igual que hace la pantalla."""
    fin = time.time() + segundos
    ultimo: dict = {}
    while time.time() < fin:
        r = client.get(f"/analizar/resultado/{numero}")
        assert r.status_code == 200, r.text
        ultimo = r.json()
        if ultimo.get("estado") != "en_curso":
            return ultimo
        time.sleep(0.05)
    return ultimo


def _sin_soportes_en_el_indice(monkeypatch) -> None:
    """Un índice de soportes que no tiene nada de ninguna factura."""
    import app.services.soportes_autodiscovery_service as sas

    class _SinNada:
        def lookup(self, factura, auto_rebuild=True):
            return []

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinNada())


def _la_glosa(db_session, gid: int) -> GlosaRecord:  # noqa: F811
    db_session.expire_all()
    return db_session.get(GlosaRecord, gid)


def _ia_lenta(monkeypatch, segundos: float = 0.6) -> list:
    """La IA tarda: lo que en el PC son los minutos del servidor y de Claude."""
    llamadas: list = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        llamadas.append(system + "\n" + user)
        await asyncio.sleep(segundos)
        return ARGUMENTO, "prueba/lenta"

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    return llamadas


# ── 1. Con número, la ruta contesta enseguida ────────────────────────────────


def test_con_numero_contesta_enseguida_y_no_espera_a_la_ia(client, db_session, monkeypatch):  # noqa: F811
    _ia_lenta(monkeypatch, 0.8)
    g = _guardada(db_session)
    t0 = time.time()

    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador", "trace_id": "n-1"})

    assert r.status_code == 202, r.text
    assert r.json() == {"trace_id": "n-1", "estado": "en_curso"}
    assert time.time() - t0 < 0.8, "la respuesta esperó a la IA"
    # Mientras tanto el escrito de antes sigue en la glosa.
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"
    assert _esperar(client, "n-1")["estado"] == "listo"


def test_el_resultado_es_el_mismo_de_la_ruta_de_siempre(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    monkeypatch,
):
    _sin_soportes_en_el_indice(monkeypatch)
    g = _guardada(db_session)

    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador", "trace_id": "n-2"})
    assert r.status_code == 202, r.text
    e = _esperar(client, "n-2")

    assert e["estado"] == "listo" and e["glosa_id"] == g.id
    resultado = e["resultado"]
    assert resultado["message"] == "Glosa reanalizada" and resultado["glosa_id"] == g.id
    assert set(resultado) == {
        "message",
        "glosa_id",
        "modo",
        "tono",
        "modelo_ia",
        "dictamen",
        "tipo",
        "valor_aceptado",
        "estado",
        "codigo_respuesta",
        "soportes_leidos",
        "soportes_en_el_indice",
        "avisos",
        # P-89 (09-12-2026): si el texto dice otra cifra que lo guardado, se avisa.
        "aviso_objetado",
    }
    # Desde el 19-11 (PN-47) los busca también en «Automático»: el índice no
    # tiene ninguno de esta factura, y eso se dice con 0, no con None.
    assert (resultado["soportes_leidos"], resultado["soportes_en_el_indice"]) == (0, 0)
    assert resultado["avisos"] == []
    despues = _la_glosa(db_session, g.id)
    assert despues.dictamen == resultado["dictamen"] != "<div>papel de antes</div>"
    assert despues.modelo_ia == "prueba/fija"
    # Queda la versión y el renglón de auditoría, a nombre de quien lo pidió.
    version = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == g.id)
        .order_by(DictamenVersionRecord.id.desc())
        .first()
    )
    assert (version.accion, version.autor_email) == ("REANALIZAR", "gestor@hus.gov.co")
    rastro = (
        db_session.query(AuditLogRecord)
        .filter(AuditLogRecord.accion == "REANALIZAR_GLOSA", AuditLogRecord.registro_id == g.id)
        .one()
    )
    assert rastro.usuario_email == "gestor@hus.gov.co"


def test_sin_numero_espera_hasta_el_final_como_siempre(client, db_session, llamadas_ia):  # noqa: F811
    """Para las pruebas, los bots y una pantalla que quedó abierta de antes."""
    g = _guardada(db_session)

    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"})

    assert r.status_code == 200, r.text
    assert r.json()["message"] == "Glosa reanalizada"
    assert _la_glosa(db_session, g.id).modelo_ia == "prueba/fija"
    assert res.en_curso() == 0


def test_la_glosa_que_no_existe_se_dice_de_una_vez(client, db_session):  # noqa: F811
    r = client.post("/glosas/999/reanalizar", json={"trace_id": "n-3"})

    assert r.status_code == 404 and r.json()["detail"] == "Glosa no encontrada"
    # Y su número no queda «en curso» media hora.
    assert client.get("/analizar/resultado/n-3").status_code == 404
    assert res.en_curso() == 0


@pytest.mark.parametrize("numero", ["con espacio", "../../etc", "a" * 81, "ñandú"])
def test_un_numero_raro_no_entra(client, db_session, numero):  # noqa: F811
    """Con el número se nombra el archivo del resultado."""
    g = _guardada(db_session)

    r = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": numero})

    assert r.status_code == 422, r.text
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"


# ── 2. Lo que el motor frena llega con su porqué ─────────────────────────────


def test_un_freno_del_motor_llega_con_su_codigo_y_su_texto(client, db_session, llamadas_ia):  # noqa: F811
    g = _guardada(db_session)

    r = client.post(
        f"/glosas/{g.id}/reanalizar",
        json={"modo_respuesta": "aceptar_parcial", "trace_id": "n-4"},
    )
    assert r.status_code == 202, r.text
    e = _esperar(client, "n-4")

    assert (e["estado"], e["status"]) == ("error", 422)
    assert "acept" in e["detail"].lower()
    # No se llamó a la IA ni cambió nada.
    assert llamadas_ia == []
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"
    assert res.en_curso() == 0


def test_si_la_ia_no_responde_se_dice_en_claro_y_el_escrito_queda(client, db_session, monkeypatch):  # noqa: F811
    async def _caida(self, *a, **k):
        raise IANoDisponibleError("Ningún proveedor de IA respondió. Vuelva a intentar.")

    monkeypatch.setattr(GlosaService, "analizar", _caida)
    g = _guardada(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-5"})
    e = _esperar(client, "n-5")

    assert (e["estado"], e["status"]) == ("error", 503)
    assert e["detail"] == "Ningún proveedor de IA respondió. Vuelva a intentar."
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"


def test_un_error_por_dentro_no_muestra_el_error_de_python(client, db_session, monkeypatch):  # noqa: F811
    from app.api.routers.analizar import ERROR_INTERNO_DEL_ANALISIS

    async def _revienta(self, *a, **k):
        raise RuntimeError("KeyError: 'contrato' en la línea 123")

    monkeypatch.setattr(GlosaService, "analizar", _revienta)
    g = _guardada(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-6"})
    e = _esperar(client, "n-6")

    assert (e["estado"], e["status"]) == ("error", 500)
    assert e["detail"] == ERROR_INTERNO_DEL_ANALISIS and "KeyError" not in e["detail"]


# ── 3. No arranca dos veces ──────────────────────────────────────────────────


def test_el_mismo_numero_no_arranca_dos_veces(client, db_session, monkeypatch):  # noqa: F811
    """La pantalla reintenta con el mismo número si el motor no le contesta."""
    llamadas = _ia_lenta(monkeypatch)
    g = _guardada(db_session)

    uno = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-7"})
    dos = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-7"})

    assert (uno.status_code, dos.status_code) == (202, 202)
    assert dos.json() == {"trace_id": "n-7", "estado": "en_curso"}
    assert _esperar(client, "n-7")["estado"] == "listo"
    # Y pedirlo otra vez después de terminado tampoco lo repite.
    tres = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-7"})
    assert tres.json() == {"trace_id": "n-7", "estado": "listo"}
    primeras = len(llamadas)
    time.sleep(0.2)
    assert len(llamadas) == primeras, "se volvió a llamar a la IA con un número ya terminado"


def test_una_glosa_no_se_rehace_dos_veces_a_la_vez(client, db_session, monkeypatch):  # noqa: F811
    """Dos a la vez se pisarían, y con la IA de pago se cobrarían las dos."""
    llamadas = _ia_lenta(monkeypatch)
    g = _guardada(db_session)

    uno = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-8"})
    otro = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-9"})

    assert uno.status_code == 202
    assert otro.status_code == 409, otro.text
    detalle = otro.json()["detail"]
    assert detalle.startswith(f"La glosa #{g.id} ya se está re-analizando desde hace ")
    assert "No se lanzó otra vez." in detalle
    assert client.get("/analizar/resultado/n-9").status_code == 404
    assert _esperar(client, "n-8")["estado"] == "listo"
    # Terminado el primero, sí se puede rehacer otra vez.
    assert client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-10"}).status_code == 202
    assert _esperar(client, "n-10")["estado"] == "listo"
    assert len(llamadas) >= 2


def test_dos_glosas_distintas_si_corren_a_la_vez(client, db_session, monkeypatch):  # noqa: F811
    from sqlalchemy.orm import sessionmaker

    from app.database import get_db
    from app.main import app

    # Como en el motor de verdad: cada trabajo con su propia sesión de base de
    # datos (la de las demás pruebas es una sola, compartida).
    fabrica = sessionmaker(bind=db_session.get_bind())

    def _una_por_trabajo():
        sesion = fabrica()
        try:
            yield sesion
        finally:
            sesion.close()

    app.dependency_overrides[get_db] = _una_por_trabajo
    _ia_lenta(monkeypatch, 0.3)
    a = _guardada(db_session)
    b = _guardada(db_session, factura="HUS0000538276")

    assert client.post(f"/glosas/{a.id}/reanalizar", json={"trace_id": "n-a"}).status_code == 202
    assert client.post(f"/glosas/{b.id}/reanalizar", json={"trace_id": "n-b"}).status_code == 202
    assert _esperar(client, "n-a")["estado"] == "listo"
    assert _esperar(client, "n-b")["estado"] == "listo"


def test_mientras_corre_el_motor_se_ve_ocupado(client, db_session, monkeypatch):  # noqa: F811
    """El autodespliegue pregunta `en_curso()` antes de reiniciar el motor: un
    re-análisis a medias se perdía con el reinicio, y la IA ya estaba pagada."""
    _ia_lenta(monkeypatch)
    g = _guardada(db_session)
    assert res.en_curso() == 0

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-11"})

    assert res.en_curso() == 1
    assert res.el_que_rehace(g.id)["trace_id"] == "n-11"
    assert _esperar(client, "n-11")["estado"] == "listo"
    assert res.en_curso() == 0 and res.el_que_rehace(g.id) is None


# ── 4. Mientras espera la lista de soportes, lo dice ─────────────────────────


def test_dice_que_esta_esperando_la_lista_de_soportes(client, db_session, llamadas_ia, monkeypatch):  # noqa: F811
    """Si el recorrido de la madrugada no se hizo, el motor recorre el servidor
    antes de analizar (`HORAS_QUE_VALE_EL_INDICE`): son
    minutos, y la pantalla no decía por qué tardaba."""
    import app.services.soportes_autodiscovery_service as sas

    async def _indice_frio(al_esperar=None):
        if al_esperar:
            al_esperar(0)
            await asyncio.sleep(0.25)
            al_esperar(40)
            await asyncio.sleep(0.25)
        return True

    monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _indice_frio)
    g = _guardada(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-12"})
    notas = set()
    fin = time.time() + 5
    while time.time() < fin:
        e = client.get("/analizar/resultado/n-12").json()
        if e["estado"] != "en_curso":
            break
        notas.add(e["nota"])
        time.sleep(0.03)

    assert e["estado"] == "listo"
    # 30-11-2026: después de la lista de soportes viene otro aviso, «El motor está
    # leyendo los soportes…» (`_leyendo_los_soportes`). Con el equipo cargado la
    # consulta alcanzaba a verlo y la prueba fallaba sin que el motor hiciera nada mal
    # (batería del PR #1322, y se repitió a propósito con el procesador ocupado). Lo
    # que se prueba es que el aviso de la lista diga por qué tarda.
    de_la_lista = [
        n for n in notas if n.startswith("El motor está poniendo al día la lista de soportes")
    ]
    assert de_la_lista, notas
    assert any("(lleva 40 s)" in n for n in de_la_lista), notas
    assert all("no se alcanzó a recorrer en la madrugada" in n for n in de_la_lista), notas
    otras = {n for n in notas if n and n not in de_la_lista}
    assert all(n.startswith("El motor está leyendo los soportes") for n in otras), notas


# ── 5. Con la IA de pago, «Re-analizar» lee los soportes ─────────────────────


@pytest.fixture
def con_la_ia_de_pago(client, monkeypatch):  # noqa: F811
    """El administrador, con la clave de la IA de pago puesta."""
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord

    admin = UsuarioRecord(id=1, email="admin@hus.gov.co", nombre="A", rol="SUPER_ADMIN", activo=1)
    app.dependency_overrides[get_usuario_actual] = lambda: admin
    app.dependency_overrides[get_auditor_o_superior] = lambda: admin
    monkeypatch.setattr(ruta.cfg, "anthropic_api_key", "sk-de-prueba", raising=False)
    # PN-57 (19-11-2026): la factura de estas pruebas tiene soportes en el
    # servidor (los da `_sumar_los_soportes_del_servidor` en cada prueba).
    monkeypatch.setattr(ruta, "_la_factura_no_tiene_soportes", lambda factura: False)
    return client


def _lo_que_recibe_la_ia(monkeypatch) -> list:
    pedidos: list = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        pedidos.append(system + "\n" + user)
        return ARGUMENTO, "prueba/fija"

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    return pedidos


def _de_estancia(db_session):  # noqa: F811
    return _guardada(
        db_session,
        codigo_glosa="CL0101",
        texto_glosa_original=CL0101,
        valor_objetado=438400,
        cups_servicio="129A02H",
    )


def test_con_la_ia_de_pago_la_ia_recibe_el_texto_de_los_soportes(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    expediente_en_el_share,  # noqa: F811
    monkeypatch,
):
    """PN-44, Yesid: «se necesita que vea el soporte y saque un buen concepto»."""
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    r = con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-1"}
    )
    assert r.status_code == 202, r.text
    e = _esperar(con_la_ia_de_pago, "pago-1")

    assert e["estado"] == "listo", e
    todo = "\n".join(pedidos)
    assert pedidos, "la IA no se llamó"
    # Lo que dicen los documentos, no solo cómo se llaman.
    assert "texto clínico" in todo
    assert "═══ SOPORTE AUTO (HEV): HEV_900006037_HUS538275.pdf" in todo
    assert "═══ SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf" in todo


def test_lee_lo_mismo_que_analizar(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    expediente_en_el_share,  # noqa: F811
    monkeypatch,
):
    """Las dos rutas leen con la misma función: los mismos documentos."""
    import re as _re

    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    r = con_la_ia_de_pago.post(
        "/analizar",
        data=dict(
            eps="COOSALUD",
            etapa="RESPUESTA",
            valor_aceptado="0",
            tabla_excel=CL0101,
            numero_factura=FACTURA,
            modo_ia="pago",
        ),
    )
    assert r.status_code == 200, r.text
    rotulo = _re.compile(r"═══ SOPORTE AUTO \((\w+)\)")
    en_analizar = sorted(set(rotulo.findall("\n".join(pedidos))))
    pedidos.clear()
    g = _de_estancia(db_session)

    con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-2"}
    )
    assert _esperar(con_la_ia_de_pago, "pago-2")["estado"] == "listo"

    assert en_analizar and sorted(set(rotulo.findall("\n".join(pedidos)))) == en_analizar


def test_en_automatico_tambien_lee_los_soportes(
    client,  # noqa: F811
    db_session,  # noqa: F811
    expediente_en_el_share,  # noqa: F811
    monkeypatch,
):
    """Yesid, 19-11-2026, al preguntarle si «Re-analizar» en «Automático» también
    debía leer los soportes (P-228): «si claro debe leer los soportes» (PN-47).
    Hasta ese día, en «Automático» la IA solo sabía cómo se llamaban los
    archivos."""
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    r = client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "auto-1"})
    assert r.status_code == 202, r.text
    e = _esperar(client, "auto-1")

    assert e["estado"] == "listo", e
    todo = "\n".join(pedidos)
    assert pedidos, "la IA no se llamó"
    # Lo que dicen los documentos, no solo cómo se llaman.
    assert "texto clínico" in todo
    assert "═══ SOPORTE AUTO (HEV): HEV_900006037_HUS538275.pdf" in todo
    assert "═══ SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf" in todo
    # Y la pantalla sabe cuántos leyó y cuántos tiene el índice.
    assert e["resultado"]["soportes_leidos"] == 5
    assert e["resultado"]["soportes_en_el_indice"] == 13


def test_en_automatico_lee_lo_mismo_que_con_la_ia_de_pago(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    expediente_en_el_share,  # noqa: F811
    monkeypatch,
):
    """La misma función, los mismos documentos: lo que cambia es quién escribe."""
    import re as _re

    rotulo = _re.compile(r"═══ SOPORTE AUTO \((\w+)\)")
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-6"}
    )
    assert _esperar(con_la_ia_de_pago, "pago-6")["estado"] == "listo"
    con_pago = sorted(set(rotulo.findall("\n".join(pedidos))))
    pedidos.clear()

    con_la_ia_de_pago.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "auto-2"})
    assert _esperar(con_la_ia_de_pago, "auto-2")["estado"] == "listo"

    assert con_pago and sorted(set(rotulo.findall("\n".join(pedidos)))) == con_pago


def test_dice_que_esta_leyendo_los_soportes(client, db_session, monkeypatch):  # noqa: F811
    """Leer los folios de la historia clínica tarda 1 o 2 minutos: mientras
    tanto, la tarjeta dice por qué tarda."""
    from app.api.routers import analizar as ruta

    async def _lento(**_k):
        await asyncio.sleep(0.4)
        return "", 0, []

    monkeypatch.setattr(ruta, "_sumar_los_soportes_del_servidor", _lento)
    _lo_que_recibe_la_ia(monkeypatch)
    g = _guardada(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "n-13"})
    notas = set()
    fin = time.time() + 5
    while time.time() < fin:
        e = client.get("/analizar/resultado/n-13").json()
        if e["estado"] != "en_curso":
            break
        notas.add(e["nota"])
        time.sleep(0.03)

    assert e["estado"] == "listo", e
    assert (
        "El motor está leyendo los soportes de la factura para el escrito nuevo. Si tiene que "
        "leer los folios de la historia clínica, tarda 1 o 2 minutos más."
    ) in notas, notas


def test_en_automatico_con_el_servidor_caido_sale_y_no_dice_que_no_hay(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    tmp_path,
):
    """Como en «Analizar»: sin el servidor el escrito corriente no se frena
    (solo la IA de pago, PN-44). Sale, y dice que no pudo abrir los soportes.
    El índice sí los tiene: la pantalla no puede decir que no hay."""
    import app.services.soportes_autodiscovery_service as sas
    from tests._servidor_caido import MENSAJE, tumbar_el_servidor
    from tests.test_api.test_la_ia_lee_lo_que_exige_la_causal import _soportes

    servidor = tmp_path / "prime"
    servidor.mkdir()
    soportes = _soportes(servidor)

    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    tumbar_el_servidor(monkeypatch, servidor)
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "auto-3"})
    e = _esperar(client, "auto-3")

    assert e["estado"] == "listo", e
    assert pedidos, "en «Automático» el re-análisis no se frena sin el servidor"
    assert "texto clínico" not in "\n".join(pedidos)
    resultado = e["resultado"]
    assert resultado["soportes_leidos"] == 0
    assert resultado["soportes_en_el_indice"] == len(soportes) == 13
    avisos = " ".join(resultado["avisos"])
    assert "en el servidor de radicación: no lo alcanza en este momento." in avisos
    assert MENSAJE in avisos


def test_si_la_lectura_de_los_soportes_se_corta_la_ia_de_pago_no_se_llama(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    monkeypatch,
):
    from app.api.routers import analizar as ruta
    from app.services.pdf_service import ErrorOCR

    async def _se_corta(**_k):
        raise ErrorOCR("el OCR no contestó en 60 s")

    monkeypatch.setattr(ruta, "_sumar_los_soportes_del_servidor", _se_corta)
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-3"}
    )
    e = _esperar(con_la_ia_de_pago, "pago-3")

    assert (e["estado"], e["status"]) == ("error", 503)
    assert "la lectura de los soportes se cortó por la red, y la IA no se llamó" in (e["detail"])
    assert "El escrito anterior sigue igual." in e["detail"]
    assert pedidos == []
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"


def test_en_automatico_si_la_lectura_se_corta_tampoco_se_llama_la_ia(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Como en «Analizar»: sin leer los soportes no hay escrito honesto, y la
    glosa se queda con el que tenía."""
    from app.api.routers import analizar as ruta
    from app.services.pdf_service import ErrorOCR

    async def _se_corta(**_k):
        raise ErrorOCR("el OCR no contestó en 60 s")

    monkeypatch.setattr(ruta, "_sumar_los_soportes_del_servidor", _se_corta)
    pedidos = _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    client.post(f"/glosas/{g.id}/reanalizar", json={"trace_id": "auto-4"})
    e = _esperar(client, "auto-4")

    assert (e["estado"], e["status"]) == ("error", 503)
    assert "la lectura de los soportes se cortó por la red, y la IA no se llamó" in e["detail"]
    assert "de pago" not in e["detail"]
    assert pedidos == []
    assert _la_glosa(db_session, g.id).dictamen == "<div>papel de antes</div>"


def test_dice_cuantos_soportes_leyo_y_lo_que_no_pudo_leer(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    monkeypatch,
):
    """Quien paga para que la IA vea el soporte tiene que saber si lo vio."""
    from app.api.routers import analizar as ruta

    aviso = "No se pudo leer «EPI_900006037_HUS538275.pdf» del servidor: la red no respondió."

    async def _con_un_aviso(**_k):
        return "═══ SOPORTE AUTO (HEV): HEV.pdf ═══\ntexto clínico", 1, [aviso]

    monkeypatch.setattr(ruta, "_sumar_los_soportes_del_servidor", _con_un_aviso)
    _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-4"}
    )
    e = _esperar(con_la_ia_de_pago, "pago-4")

    assert e["estado"] == "listo", e
    assert e["resultado"]["soportes_leidos"] == 1
    assert e["resultado"]["avisos"] == [aviso]


def test_si_la_factura_no_tiene_soportes_lo_dice_con_cero(
    con_la_ia_de_pago,
    db_session,  # noqa: F811
    monkeypatch,
):
    """Hoy la IA de pago se lanza igual (P-226, sin decidir): al menos se dice."""
    import app.services.soportes_autodiscovery_service as sas

    class _SinNada:
        def lookup(self, factura, auto_rebuild=True):
            return []

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinNada())
    _lo_que_recibe_la_ia(monkeypatch)
    g = _de_estancia(db_session)

    con_la_ia_de_pago.post(
        f"/glosas/{g.id}/reanalizar", json={"modo_ia": "pago", "trace_id": "pago-5"}
    )
    e = _esperar(con_la_ia_de_pago, "pago-5")

    assert e["estado"] == "listo", e
    assert e["resultado"]["soportes_leidos"] == 0
    assert e["resultado"]["soportes_en_el_indice"] == 0
