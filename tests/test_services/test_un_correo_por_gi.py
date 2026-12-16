"""Un solo correo por GI y el GI del día (PN-87, 26-11-2026).

Yesid, 26-11-2026: «cuando son de la misma entidad y las respondo el mismo dia les coloco
el mismo GI para no tener que estar sacando GI a lo loco». Y después: «haga las dos
mejoras»:

1. la ventana propone el GI con que el gestor ya radicó hoy otra factura de la entidad
   (`app/services/gi_del_dia.py`);
2. «Radicar respuestas por entidad» manda UN correo con las facturas del GI y un PDF por
   factura, como el del 06-11 (GI-33-5678-2026) (`envio_de_la_respuesta.enviar_el_paquete`).

Se prueba contra el servidor de correo falso de `tests/correo_falso.py`: nada sale de
este equipo. Las facturas y los valores son inventados.
"""

from __future__ import annotations

import email
import email.policy
import io
import json
import re
import shutil
import subprocess
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pdfplumber
import pytest

from app.models.db import EnvioCorreoRecord
from app.services import envio_de_la_respuesta as er
from app.services.gi_del_dia import gi_del_dia_de_la_glosa
from tests.correo_falso import USUARIO
from tests.test_services.test_el_motor_envia_la_respuesta import (  # noqa: F401
    ESCRITO,
    FAMISANAR,
    GI,
    PARA_FAMISANAR,
    YO,
    _acciones,
    _nueva_glosa,
    client,
    correo,
    db,
)

RAIZ = Path(__file__).resolve().parents[2]
PANTALLA = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
FACTURAS = ["HUS0000990001", "HUS0000990002", "HUS0000990003"]
NUEVA_EPS = dict(eps="NUEVA EPS", tercero_nombre="NUEVA EPS S.A.", tercero_nit="900156264")


def _tres(db):  # noqa: F811
    """Tres de FAMISANAR: $ 100.000, $ 200.000 y $ 300.000, con $ 0, $ 1.000 y $ 2.000
    aceptados."""
    return [
        _nueva_glosa(db, factura=f, valor_objetado=100000 * (i + 1), valor_aceptado=1000 * i)
        for i, f in enumerate(FACTURAS)
    ]


def _paquete(client, glosas, **cuerpo):  # noqa: F811
    datos = {"glosa_ids": [g.id for g in glosas], "consecutivo": GI}
    datos.update(cuerpo)
    return client.post("/radicacion/entidades/enviar-correo", json=datos)


def _mensaje(datos: bytes):
    return email.message_from_bytes(datos, policy=email.policy.default)


def _adjuntos(datos: bytes) -> list[tuple[str, bytes]]:
    return [
        (p.get_filename(), p.get_payload(decode=True))
        for p in _mensaje(datos).walk()
        if p.get_filename()
    ]


def _texto(datos: bytes) -> str:
    return next(
        p.get_content() for p in _mensaje(datos).walk() if p.get_content_type() == "text/plain"
    )


def _texto_pdf(datos: bytes) -> str:
    with pdfplumber.open(io.BytesIO(datos)) as doc:
        return re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in doc.pages))


# ═══════════════════════════════════════════════════════════════════════
#  1 · Un solo correo con las facturas del GI
# ═══════════════════════════════════════════════════════════════════════


def test_la_prueba_lleva_las_tres_facturas_en_un_solo_correo(client, db, correo):  # noqa: F811
    glosas = _tres(db)
    r = _paquete(client, glosas, prueba=True)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert [x["para"] for x in correo.recibidos] == [[USUARIO]], "un correo, al buzón"
    datos = correo.recibidos[0]["datos"]
    adjuntos = _adjuntos(datos)
    assert [n for n, _ in adjuntos] == [f"{f}.pdf" for f in FACTURAS]
    assert all(pdf.startswith(b"%PDF") for _, pdf in adjuntos)
    texto = _texto(datos)
    assert f"de las facturas HUS0000990001, HUS0000990002 y HUS0000990003 ({GI})" in texto
    assert "Valor glosado: $ 600.000. Valor aceptado: $ 3.000." in texto
    # La prueba no toca las glosas, y cada factura queda con su anotación.
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA" and g.numero_radicado is None
        assert _acciones(db, g.id) == [er.ACCION_PRUEBA]
    assert db.query(EnvioCorreoRecord).count() == 1, "es un solo correo"
    constancia = _texto_pdf(r.content)
    assert "CONSTANCIA DE ENVÍO DE PRUEBA" in constancia
    assert all(f"{f}.pdf" in constancia for f in FACTURAS), "la huella de cada adjunto"


def test_de_verdad_un_correo_radica_las_tres_y_arma_el_gi_una_vez(
    client,  # noqa: F811
    db,  # noqa: F811
    correo,  # noqa: F811
    tmp_path,
    monkeypatch,
):
    from app.services import carpeta_del_gi as cg

    glosas = _tres(db)
    armados: list[int] = []
    original = cg.armar_el_pdf

    def contar(*a, **k):
        armados.append(1)
        return original(*a, **k)

    monkeypatch.setattr(cg, "armar_el_pdf", contar)
    r = _paquete(client, glosas)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert [x["para"] for x in correo.recibidos] == [PARA_FAMISANAR], "un correo, a FAMISANAR"
    enviado = correo.recibidos[0]["datos"]
    m = _mensaje(enviado)
    assert m["Subject"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR " + GI
    assert unquote(r.headers["x-correo-facturas"]) == "HUS0000990001, HUS0000990002 y HUS0000990003"
    for g in glosas:
        db.refresh(g)
        assert g.workflow_state == "RADICADA_EN_EPS" and g.numero_radicado == GI
        assert (
            "en un solo correo con las facturas HUS0000990001, HUS0000990002 y HUS0000990003"
            in g.radicado_observacion
        )
        assert m["Message-ID"] in g.radicado_observacion
        assert _acciones(db, g.id) == [er.ACCION_REAL, "MARCAR_RADICADA", "CARPETA_GI"]
    assert armados == [1], "el PDF del GI se arma una sola vez, con todo"
    # SOPORTES: la constancia y el correo tal cual salió, una vez, y el PDF de cada factura.
    soportes = sorted((tmp_path / "carpetas_gi" / GI / "SOPORTES").iterdir())
    nombres = [p.name for p in soportes]
    assert len(nombres) == 5, nombres
    assert sum(n.endswith(f"constancia-envio-correo-{GI}.pdf") for n in nombres) == 1
    eml = [p for p in soportes if p.suffix == ".eml"]
    assert len(eml) == 1 and eml[0].read_bytes() == enviado
    for f in FACTURAS:
        assert sum(n.endswith(f"_{f}.pdf") for n in nombres) == 1, f
    # La carátula del GI nombra las tres con sus valores: ninguna «sin dato».
    caratula = _texto_pdf((tmp_path / "carpetas_gi" / GI / f"{GI}.pdf").read_bytes())
    assert all(f in caratula for f in FACTURAS)
    assert "sin dato" not in caratula
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert f"{GI}/{GI}.pdf" in z.namelist()


def test_un_correo_va_a_una_sola_entidad(client, db, correo):  # noqa: F811
    fam = _nueva_glosa(db, factura="HUS0000990001")
    otra = _nueva_glosa(db, factura="HUS0000990009", **NUEVA_EPS)
    r = _paquete(client, [fam, otra], prueba=True)
    d = r.json()["detail"]
    assert r.status_code == 409 and d["motivo"] == "ENTIDADES"
    assert "HUS0000990009" in d["mensaje"] and "No salió nada" in d["mensaje"]
    assert correo.recibidos == []


def test_una_no_lista_frena_el_correo_y_dice_cual(client, db, correo):  # noqa: F811
    from app.services.veredicto_guardado import huella

    a = _nueva_glosa(db, factura="HUS0000990001")
    b = _nueva_glosa(
        db, factura="HUS0000990002", veredicto_radicar="NO_LISTO", veredicto_huella=huella(ESCRITO)
    )
    r = _paquete(client, [a, b])
    d = r.json()["detail"]
    assert r.status_code == 409 and d["motivo"] == "NO_LISTO"
    assert "HUS0000990002 el escrito está NO LISTO PARA RADICAR" in d["mensaje"]
    assert "HUS0000990001" not in d["mensaje"]
    assert correo.recibidos == []
    # La prueba al buzón sí sale.
    assert _paquete(client, [a, b], prueba=True).status_code == 200
    assert [x["para"] for x in correo.recibidos] == [[USUARIO]]


def test_lo_ya_radicado_pide_confirmar_el_reenvio(client, db, correo):  # noqa: F811
    a = _nueva_glosa(db, factura="HUS0000990001")
    b = _nueva_glosa(db, factura="HUS0000990002")
    assert _paquete(client, [a]).status_code == 200
    r = _paquete(client, [a, b])
    d = r.json()["detail"]
    assert r.status_code == 409 and d["motivo"] == "YA_RADICADA"
    assert f"HUS0000990001 ya está radicada (N° {GI})" in d["mensaje"]
    assert len(correo.recibidos) == 1, "no salió el segundo"
    assert _paquete(client, [a, b], reenviar=True).status_code == 200
    assert len(correo.recibidos) == 2


def test_mas_del_tope_no_sale_y_dice_que_hacer():
    glosas = [SimpleNamespace(id=i) for i in range(er.TOPE_DEL_PAQUETE + 1)]
    with pytest.raises(er.NoSeEnvia) as e:
        er.enviar_el_paquete(None, glosas, YO, GI, prueba=True)
    assert e.value.motivo == "MUCHAS"
    assert "dos correos, con el mismo GI" in e.value.mensaje


def test_si_los_pdf_pesan_mas_de_lo_que_recibe_gmail_no_sale(client, db, correo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(er, "PESO_MAXIMO", 1000)
    r = _paquete(client, _tres(db), prueba=True)
    d = r.json()["detail"]
    assert r.status_code == 409 and d["motivo"] == "PESADO"
    assert "dos correos, con el mismo GI" in d["mensaje"]
    assert correo.recibidos == []


def test_el_gestor_solo_envia_las_suyas(client, db, correo):  # noqa: F811
    mia = _nueva_glosa(db, factura="HUS0000990001")
    ajena = _nueva_glosa(db, factura="HUS0000990002", auditor_email="otra@prueba.local")
    r = _paquete(client, [mia, ajena], prueba=True)
    d = r.json()["detail"]
    assert r.status_code == 403 and d["motivo"] == "NO_ES_SUYA"
    assert "HUS0000990002" in d["mensaje"]
    assert correo.recibidos == []


def test_dos_glosas_de_la_misma_factura_llevan_cada_una_su_pdf(client, db, correo):  # noqa: F811
    a = _nueva_glosa(db, factura="HUS0000990001")
    b = _nueva_glosa(db, factura="HUS0000990001", codigo_glosa="SO0101")
    assert _paquete(client, [a, b], prueba=True).status_code == 200
    datos = correo.recibidos[0]["datos"]
    assert [n for n, _ in _adjuntos(datos)] == ["HUS0000990001.pdf", "HUS0000990001 (2).pdf"]
    # Una sola factura, aunque lleve dos PDF: en singular (P-269, G-73).
    assert f"de la factura HUS0000990001 ({GI}), con su trámite de objeción." in _texto(datos)


def test_la_misma_factura_dos_veces_en_el_pedido_va_una_vez(client, db, correo):  # noqa: F811
    a = _nueva_glosa(db, factura="HUS0000990001")
    r = client.post(
        "/radicacion/entidades/enviar-correo",
        json={"glosa_ids": [a.id, a.id], "consecutivo": GI, "prueba": True},
    )
    assert r.status_code == 200, r.text
    assert [n for n, _ in _adjuntos(correo.recibidos[0]["datos"])] == ["HUS0000990001.pdf"]


def test_la_carpeta_del_gi_cuenta_lo_radicado_con_el_gi_como_numero(db):  # noqa: F811
    """Antes, con el mismo GI en dos envíos del mismo día, la carátula del segundo decía
    «sin dato» en la factura del primero si su observación no llevaba el GI."""
    from app.services import carpeta_del_gi as cg

    primera = _nueva_glosa(db, factura="HUS0000990001", valor_objetado=100000)
    primera.numero_radicado = GI
    primera.radicado_observacion = "Enviado por correo"
    db.commit()
    segunda = _nueva_glosa(db, factura="HUS0000990002", valor_objetado=200000)
    filas = cg.filas_del_gi(db, GI, segunda)
    assert [(f.factura, f.objetado) for f in filas] == [
        ("HUS0000990001", 100000.0),
        ("HUS0000990002", 200000.0),
    ]


# ═══════════════════════════════════════════════════════════════════════
#  2 · La pantalla y el motor dicen lo mismo
# ═══════════════════════════════════════════════════════════════════════


def _correr_en_node(guion: str, casos) -> list:
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    salida = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, timeout=60
    )
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout)


def _funcion(nombre: str) -> str:
    i = PANTALLA.index(f"function {nombre}(")
    return PANTALLA[i : PANTALLA.index("\n  }\n", i) + 4]


CASOS = [
    [],
    ["HUS1"],
    ["HUS1", "HUS2"],
    ["HUS1", "HUS2", "HUS3"],
    ["HUS1", "HUS1", "HUS2"],
    ["HUS1", "", "HUS2"],
]


def test_las_facturas_se_nombran_como_en_la_pantalla():
    guion = (
        _funcion("lasFacturas") + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) {"
        " return lasFacturas(c.map(function (f) { return { factura: f }; })); })));"
    )
    assert _correr_en_node(guion, CASOS) == [er.las_facturas(c) for c in CASOS]


def test_los_adjuntos_se_llaman_como_dice_la_pantalla():
    guion = (
        _funcion("losAdjuntos") + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) {"
        " return losAdjuntos(c.map(function (f) { return { factura: f }; })); })));"
    )
    casos = [c for c in CASOS if c]
    del_motor = [
        [
            n
            for n, _ in er.armar_el_correo_del_paquete(
                FAMISANAR,
                [(f, b"%PDF-1.4") for f in c],
                GI,
                USUARIO,
                prueba=True,
                glosado=0,
                aceptado=0,
            ).adjuntos
        ]
        for c in casos
    ]
    assert _correr_en_node(guion, casos) == del_motor


def test_la_pantalla_tiene_el_tope_del_motor():
    assert f"var TOPE_CORREO = {er.TOPE_DEL_PAQUETE};" in PANTALLA


def test_la_pantalla_envia_las_listas_en_su_orden_y_vuelve_a_abrir():
    f = _funcion("enviarElCorreo")
    assert "api('/radicacion/entidades/enviar-correo'" in f
    assert "glosa_ids: listas.map(function (g) { return g.id; })" in f
    assert "abrir(cont, ent);" in f
    # El reenvío se confirma, como en la Bandeja.
    assert "motivo === 'YA_ENVIADO' || motivo === 'YA_RADICADA'" in f


def test_sin_la_autorizacion_la_pantalla_no_ofrece_enviar():
    f = _funcion("envioDelMotorHtml")
    assert "if (!elMotorEnvia(cr)) return '';" in f
    # «Enviar a FAMISANAR» solo con la orden de Yesid (P-258).
    assert "cr.motor.modo === 'real'" in f


# ═══════════════════════════════════════════════════════════════════════
#  3 · El GI del día
# ═══════════════════════════════════════════════════════════════════════

#: Las 10:00 del 26-11-2026 en Colombia.
AHORA = datetime(2026, 11, 26, 15, 0, tzinfo=timezone.utc)
HOY_TEMPRANO = datetime(2026, 11, 26, 13, 0, tzinfo=timezone.utc)  # 08:00 en Colombia
#: Las 11:59 de la noche del 25-11 en Colombia: ya es 26 en UTC, pero no es hoy.
ANOCHE = datetime(2026, 11, 26, 4, 59, tzinfo=timezone.utc)


def _radicada(db, factura, numero, *, por=YO.email, cuando=HOY_TEMPRANO, **kw):  # noqa: F811
    g = _nueva_glosa(db, factura=factura, **kw)
    g.numero_radicado = numero
    g.radicado_por = por
    g.radicado_en = cuando
    g.workflow_state = "RADICADA_EN_EPS"
    db.commit()
    return g


def _propuesto(db, glosa):  # noqa: F811
    d = gi_del_dia_de_la_glosa(db, glosa, YO, ahora=AHORA)
    return d and d["consecutivo"]


def test_propone_el_gi_que_el_gestor_uso_hoy_con_la_entidad(db):  # noqa: F811
    _radicada(db, "HUS0000990001", GI)
    nueva = _nueva_glosa(db, factura="HUS0000990002")
    d = gi_del_dia_de_la_glosa(db, nueva, YO, ahora=AHORA)
    assert (d["consecutivo"], d["factura"]) == (GI, "HUS0000990001")


def test_la_subsidiada_cuenta_como_la_misma_entidad_por_el_nit(db):  # noqa: F811
    _radicada(db, "HUS0000990001", GI)
    subsidiada = _nueva_glosa(
        db,
        factura="HUS0000990002",
        eps="FAMISANAR SUBSIDIADO",
        tercero_nombre="ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS",
        tercero_nit="830003564",
    )
    assert _propuesto(db, subsidiada) == GI


def test_otra_entidad_no_hereda_el_gi(db):  # noqa: F811
    _radicada(db, "HUS0000990001", GI)
    assert _propuesto(db, _nueva_glosa(db, factura="HUS0000990002", **NUEVA_EPS)) is None


def test_el_gi_de_ayer_no_se_propone(db):  # noqa: F811
    _radicada(db, "HUS0000990001", GI, cuando=ANOCHE)
    assert _propuesto(db, _nueva_glosa(db, factura="HUS0000990002")) is None


def test_el_gi_de_otro_gestor_no_se_propone(db):  # noqa: F811
    """Cada gestor saca su GI: el de otro nunca se le pone a usted."""
    _radicada(db, "HUS0000990001", GI, por="otra@prueba.local")
    assert _propuesto(db, _nueva_glosa(db, factura="HUS0000990002")) is None


def test_la_ratificada_busca_un_gr(db):  # noqa: F811
    _radicada(db, "HUS0000990001", GI)
    ratificada = _nueva_glosa(db, factura="HUS0000990002", etapa="RATIFICADA")
    assert _propuesto(db, ratificada) is None
    _radicada(db, "HUS0000990003", "GR-19-2236-2026", etapa="RATIFICADA")
    assert _propuesto(db, ratificada) == "GR-19-2236-2026"


def test_un_numero_que_no_es_gi_no_se_propone(db):  # noqa: F811
    _radicada(db, "HUS0000990001", "GI-RADICADO-PORTAL-77")
    assert _propuesto(db, _nueva_glosa(db, factura="HUS0000990002")) is None


def test_la_glosa_misma_no_cuenta(db):  # noqa: F811
    yo_misma = _radicada(db, "HUS0000990001", GI)
    assert _propuesto(db, yo_misma) is None


def test_la_ventana_pide_el_gi_del_dia(client, db):  # noqa: F811
    from app.core.tz import ahora_utc

    _radicada(db, "HUS0000990001", GI, cuando=ahora_utc() - timedelta(minutes=1))
    nueva = _nueva_glosa(db, factura="HUS0000990002")
    r = client.get(f"/bandeja-glosas/{nueva.id}/gi-del-dia")
    assert r.status_code == 200 and r.json()["consecutivo"] == GI
    otra = _nueva_glosa(db, factura="HUS0000990003", **NUEVA_EPS)
    assert client.get(f"/bandeja-glosas/{otra.id}/gi-del-dia").json() == {
        "consecutivo": None,
        "factura": None,
        "entidad": None,
    }


def test_el_paquete_trae_el_gi_del_dia_y_no_lo_ya_radicado(db):  # noqa: F811
    from app.core.tz import ahora_utc
    from app.services.radicacion_entidades import lote
    from app.services.veredicto_guardado import huella

    listo = dict(veredicto_radicar="LISTO", veredicto_huella=huella(ESCRITO))
    _radicada(db, "HUS0000990001", GI, cuando=ahora_utc() - timedelta(minutes=1), **listo)
    # Sin responder en el flujo de la Bandeja (RESPONDIDA cuenta como cerrada allá).
    _nueva_glosa(db, factura="HUS0000990002", workflow_state="RADICADA", estado="RADICADA", **listo)
    d = lote(db, YO, "FAMISANAR", "todas")
    assert [f["factura"] for f in d["listas"]] == ["HUS0000990002"]
    assert d["gi_del_dia"]["consecutivo"] == GI
    # La pantalla sabe si el motor envía, desde qué buzón y en qué modo; nunca la clave.
    assert set(d["canal"]["correo_de_respuesta"]["motor"]) == {"configurado", "desde", "modo"}


def test_la_bandeja_lo_deja_escrito_por_correo_y_lo_ofrece_si_no():
    i = BANDEJA.index("function proponerElGiDeHoy(")
    f = BANDEJA[i : BANDEJA.index("\n  }\n", i)]
    assert "api('/bandeja-glosas/' + f.id + '/gi-del-dia')" in f
    # No pisa lo que el gestor ya escribió.
    assert "form.gi.value.trim()) return;" in f
    assert "if (porCorreo) {" in f and "'Usar el ' + d.consecutivo" in f
    # 27-11-2026: con el robot del portal el GI también es obligatorio, y se deja escrito.
    assert "proponerElGiDeHoy(v.cuerpo.querySelector('form'), f, !!cr || !!robot);" in BANDEJA
