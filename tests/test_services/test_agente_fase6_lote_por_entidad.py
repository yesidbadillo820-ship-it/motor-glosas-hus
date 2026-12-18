"""Fase 6 del agente de IA (18-12-2026, G-81): responder una entidad completa.

Yesid: «que entre el gestor pueda seleccionar digamos sanitas [...] el gestor sube el excel
que envia sanitas el motor empieza su proceso [...] ARMA EL EXCEL PARA ENVIAR A SANITAS -
CREA EL CORREO Y LO ENVIA - SACA EL ZIP CON LA EVIDENCIA [...] asi de esta manera el gestor
no tendria que estar haciendolo uno a uno las facturas».

Se prueba que:
1. con el Excel de SANITAS, el lote trae las facturas de ese Excel y un solo clic envía UN
   correo con el Excel lleno y un PDF por factura, deja radicado y baja el ZIP del GI;
2. armar y preparar no envían nada; preparar no gasta IA en lo que ya tiene respuesta y
   sigue donde iba si se cortó; «detener» lo para;
3. no sale nada si un escrito cambió desde que el gestor abrió el tablero, si una factura
   no es suya, si el verificador frena un borrador del agente o si la entidad pide su Excel
   y no se subió; las NO LISTO solo van con «Incluir las NO LISTO» (G-79);
4. la prueba al buzón no libera ni radica nada;
5. lo que cuesta la IA sale del registro de llamadas, y la pantalla usa las rutas.

Contra el servidor de correo falso: nada sale del equipo. Todo es inventado.
"""

from __future__ import annotations

import asyncio
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.db import (
    AgenteAprobacionRecord,
    AgenteLotePorEntidadRecord,
    AgenteTrabajoRecord,
    AICallRecord,
    GlosaRecord,
)
from app.services import radicacion_entidades
from app.services import veredicto_guardado as vg
from app.services.agente import lote_por_entidad as lote
from app.services.agente import orquestador
from app.services.auto_pilot_worker import ESTADO_CUARENTENA
from tests.test_services import test_el_correo_de_sanitas_lleva_el_excel as _c
from tests.test_services import test_sanitas_dos_facturas_en_un_excel as _d
from tests.test_services.test_el_motor_envia_la_respuesta import (
    ESCRITO,
    GI,
    PARA_FAMISANAR,
    YO,
    _nueva_glosa,
)

# La base, el cliente (el gestor YO) y el servidor de correo falso de las pruebas del correo.
db = _c.db
client = _c.client
correo = _c.correo

URL = "/agente/lotes-por-entidad"
RAIZ = Path(__file__).resolve().parents[2]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _listo(db, glosa) -> None:
    """El escrito de la glosa, calificado LISTO por el motor."""
    vg.guardar(
        glosa,
        SimpleNamespace(
            bloqueado_para_radicar=False, motivos_bloqueo=[], faltan_datos=[], soportes_citados=None
        ),
        glosa.dictamen,
    )
    db.commit()


def _libro_listo(db, factura=None):
    """Una glosa del libro de SANITAS con sus conceptos contestados y calificados LISTO."""
    from app.services import respuesta_del_concepto as rdc

    libro = _d._libro_de(db, factura) if factura else _c._libro(db)
    for copia in db.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id.isnot(None)):
        copia.veredicto_radicar = vg.LISTO
        copia.veredicto_motivos = "[]"
        copia.veredicto_huella = vg.huella(copia.dictamen)
    db.commit()
    rdc.poner_al_dia(db, libro)
    db.commit()
    db.refresh(libro)
    return libro


def _armar(client, entidad, excel: bytes | None = None):
    archivos = {"excel": ("900006037.xlsx", io.BytesIO(excel), XLSX)} if excel else None
    return client.post(URL, data={"entidad": entidad}, files=archivos)


def _vistas(tab, incluir_no_listo: bool = False) -> dict:
    """Lo que la pantalla manda: la huella de cada escrito que le mostró para enviar."""
    van = ("LISTO", "NO_LISTO", "SIN_CALIFICAR") if incluir_no_listo else ("LISTO",)
    return {str(f["glosa_id"]): f["huella"] for f in tab["glosas"] if f["estado"] in van}


def _enviar(client, tab, **cuerpo):
    datos = {"gi": GI, "vistas": _vistas(tab, bool(cuerpo.get("incluir_no_listo")))}
    datos.update(cuerpo)
    return client.post(f"{URL}/{tab['lote_id']}/enviar", json=datos)


def _abiertas_de_famisanar(db, n: int, *, con_escrito: bool) -> list[GlosaRecord]:
    glosas = []
    for i in range(n):
        g = _nueva_glosa(
            db,
            factura=f"HUS00009904{i:02d}",
            estado="RADICADA",
            workflow_state="RADICADA",
            dictamen=ESCRITO if con_escrito else None,
        )
        if con_escrito:
            _listo(db, g)
        glosas.append(g)
    return glosas


def _famisanar(db) -> str:
    """El nombre con que «Radicar respuestas» agrupa a FAMISANAR (el que escoge el gestor)."""
    return next(
        e["entidad"]
        for e in radicacion_entidades.resumen(db, YO)
        if "FAMISANAR" in e["entidad"].upper()
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · SANITAS: el Excel que mandó, y un clic
# ═══════════════════════════════════════════════════════════════════════


def test_sanitas_con_su_excel_sale_en_un_correo_con_un_clic(client, db, correo):
    una = _libro_listo(db)
    otra = _libro_listo(db, _d.OTRA)
    r = _armar(client, "SANITAS", _d._excel_de_las_dos())
    assert r.status_code == 200, r.text
    tab = r.json()
    assert tab["total"] == 2 and tab["listas"] == 2, tab
    assert {f["estado"] for f in tab["glosas"]} == {"LISTO"}
    assert tab["excel"] == "900006037.xlsx" and tab["por_correo"] is True
    assert tab["por_preparar"] == 0, "Lo que ya tiene respuesta no pasa por la IA."
    assert tab["correo"]["para"] == _c.PARA_SANITAS
    assert correo.recibidos == [], "Armar el lote no envía nada."

    r = _enviar(client, tab)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert len(correo.recibidos) == 1, "Un solo correo para todo el lote."
    assert [x["para"] for x in correo.recibidos] == [_c.PARA_SANITAS]
    adjuntos = _c._adjuntos(correo.recibidos[0]["datos"])
    assert sorted(adjuntos) == sorted(
        [f"{una.factura}.pdf", f"{otra.factura}.pdf", "900006037.xlsx"]
    )
    for g in (una, otra):
        db.refresh(g)
        assert g.numero_radicado == GI, g.factura
    fila = db.get(AgenteLotePorEntidadRecord, tab["lote_id"])
    assert fila.estado == lote.ENVIADO and fila.gi == GI
    assert fila.excel is None, "El Excel guardado se borra al enviar (queda en la carpeta del GI)."


def test_la_factura_del_excel_que_no_esta_en_la_bandeja_se_dice_y_no_sale_nada(client, db, correo):
    _libro_listo(db)
    r = _armar(client, "SANITAS", _d._excel_de_las_dos())
    assert r.status_code == 200, r.text
    tab = r.json()
    assert tab["faltan_en_la_bandeja"] == ["HUS990302"]
    r = _enviar(client, tab)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EXCEL_CON_OTRAS"
    assert correo.recibidos == []


def test_un_excel_que_no_es_de_la_entidad_no_arma_el_lote(client, db):
    _abiertas_de_famisanar(db, 1, con_escrito=True)
    r = _armar(client, _famisanar(db), _d._excel_de_las_dos())
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EXCEL_DE_MAS"
    r = _armar(client, "SANITAS", b"esto no es un Excel")
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EXCEL_MALO"


def test_sanitas_sin_su_excel_no_arma_el_lote(client, db):
    libro = _libro_listo(db)
    libro.estado = libro.workflow_state = "RADICADA"
    db.commit()
    nombre = next(
        e["entidad"]
        for e in radicacion_entidades.resumen(db, YO)
        if "SANITAS" in e["entidad"].upper()
    )
    r = _armar(client, nombre)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SIN_EXCEL"
    assert "900006037.xlsx" in r.json()["detail"]["mensaje"]


# ═══════════════════════════════════════════════════════════════════════
#  2 · Preparar: el agente, una detrás de otra
# ═══════════════════════════════════════════════════════════════════════


def _agente_de_mentiras(monkeypatch, *, falla_en=None, al_terminar=None):
    """El agente sin IA: deja el escrito LISTO. Cuenta a quién preparó."""
    preparadas: list[int] = []

    async def _preparar(db, glosa_id, _usuario):
        preparadas.append(glosa_id)
        if falla_en is not None and glosa_id == falla_en:
            raise RuntimeError("se cayó la IA")
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = ESCRITO
        db.commit()
        _listo(db, g)
        if al_terminar:
            al_terminar(db)
        return {
            "estado": "lista_para_revision",
            "mensaje": "Quedó.",
            "resultado": {"trabajo_id": None},
        }

    monkeypatch.setattr(orquestador, "preparar_glosa", _preparar)
    return preparadas


def test_preparar_pasa_por_el_agente_solo_las_que_no_tienen_respuesta(
    client, db, correo, monkeypatch
):
    con = _abiertas_de_famisanar(db, 1, con_escrito=True)
    sin = [_nueva_glosa(db, factura=f"HUS00009905{i:02d}", estado="RADICADA", workflow_state="RADICADA", dictamen=None) for i in range(2)]  # fmt: skip
    tab = _armar(client, _famisanar(db)).json()
    assert tab["por_preparar"] == 2 and tab["costo"]["glosas_con_ia"] == 2
    preparadas = _agente_de_mentiras(monkeypatch)
    tab = asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert sorted(preparadas) == sorted(g.id for g in sin)
    assert con[0].id not in preparadas, "Lo que ya tiene escrito no gasta IA."
    assert tab["estado"] == lote.PREPARADO and tab["listas"] == 3
    assert correo.recibidos == [], "Preparar el lote no envía nada."
    # Otra vez: ya está todo, no se repite nada.
    preparadas.clear()
    asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert preparadas == []


def test_si_el_agente_se_corta_sigue_donde_iba(client, db, monkeypatch):
    sin = [_nueva_glosa(db, factura=f"HUS00009906{i:02d}", estado="RADICADA", workflow_state="RADICADA", dictamen=None) for i in range(3)]  # fmt: skip
    tab = _armar(client, _famisanar(db)).json()
    preparadas = _agente_de_mentiras(monkeypatch, falla_en=sin[1].id)
    tab = asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert len(preparadas) == 3
    caida = next(f for f in tab["glosas"] if f["glosa_id"] == sin[1].id)
    assert caida["estado"] == "SIN_ESCRITO" and caida["preparacion"] == "error"
    preparadas = _agente_de_mentiras(monkeypatch)
    asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert preparadas == [sin[1].id], "Solo se repite la que se cortó."


def test_detener_para_entre_una_glosa_y_la_siguiente(client, db, monkeypatch):
    [_nueva_glosa(db, factura=f"HUS00009907{i:02d}", estado="RADICADA", workflow_state="RADICADA", dictamen=None) for i in range(3)]  # fmt: skip
    tab = _armar(client, _famisanar(db)).json()

    def detener(db):
        fila = db.get(AgenteLotePorEntidadRecord, tab["lote_id"])
        fila.estado = lote.PREPARADO
        db.commit()

    preparadas = _agente_de_mentiras(monkeypatch, al_terminar=detener)
    asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert len(preparadas) == 1


def test_dos_clics_no_preparan_el_mismo_lote_dos_veces(client, db):
    _abiertas_de_famisanar(db, 1, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    assert lote._tomar(db, tab["lote_id"]) is True
    assert lote._tomar(db, tab["lote_id"]) is False
    with pytest.raises(lote.NoSePuede) as e:
        asyncio.run(lote.preparar(db, YO, tab["lote_id"]))
    assert e.value.codigo == "EN_CURSO"


# ═══════════════════════════════════════════════════════════════════════
#  3 · Enviar: lo que frena, antes de tocar nada
# ═══════════════════════════════════════════════════════════════════════


def test_famisanar_sale_en_un_correo_con_el_gi(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 3, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    r = _enviar(client, tab)
    assert r.status_code == 200, r.text
    assert [x["para"] for x in correo.recibidos] == [PARA_FAMISANAR]
    for g in glosas:
        db.refresh(g)
        assert g.numero_radicado == GI


def test_si_el_escrito_cambio_desde_el_tablero_no_sale_nada(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 2, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    glosas[1].dictamen = ESCRITO + "<p>Una línea más.</p>"
    db.commit()
    r = _enviar(client, tab)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CAMBIO_EL_ESCRITO"
    assert correo.recibidos == []
    for g in glosas:
        db.refresh(g)
        assert g.numero_radicado is None


def test_lo_que_se_radico_o_quedo_listo_despues_del_tablero_frena(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 2, con_escrito=True)
    glosas[1].veredicto_radicar = vg.NO_LISTO
    db.commit()
    tab = _armar(client, _famisanar(db)).json()
    _listo(db, glosas[1])  # Alguien la arregló después de que el gestor abrió el tablero.
    r = _enviar(client, tab)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CAMBIO_EL_TABLERO"
    assert glosas[1].factura in r.json()["detail"]["mensaje"]
    assert correo.recibidos == []


def test_las_no_listo_solo_van_si_el_gestor_lo_decide(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 2, con_escrito=True)
    glosas[1].veredicto_radicar = vg.NO_LISTO
    glosas[1].veredicto_motivos = json.dumps(["Un freno del motor."])
    db.commit()
    tab = _armar(client, _famisanar(db)).json()
    estados = {f["glosa_id"]: f["estado"] for f in tab["glosas"]}
    assert estados == {glosas[0].id: "LISTO", glosas[1].id: "NO_LISTO"}
    r = _enviar(client, tab, incluir_no_listo=True)
    assert r.status_code == 200, r.text
    for g in glosas:
        db.refresh(g)
        assert g.numero_radicado == GI, "Con «Incluir las NO LISTO» van las dos (G-79)."


def test_sin_incluirlas_la_no_listo_se_queda(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 2, con_escrito=True)
    glosas[1].veredicto_radicar = vg.NO_LISTO
    db.commit()
    tab = _armar(client, _famisanar(db)).json()
    r = _enviar(client, tab)
    assert r.status_code == 200, r.text
    db.refresh(glosas[0])
    db.refresh(glosas[1])
    assert glosas[0].numero_radicado == GI and glosas[1].numero_radicado is None


def test_la_prueba_al_buzon_no_libera_ni_radica(client, db, correo):
    glosas = _abiertas_de_famisanar(db, 2, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    r = _enviar(client, tab, prueba=True)
    assert r.status_code == 200, r.text
    assert len(correo.recibidos) == 1
    assert correo.recibidos[0]["para"] != PARA_FAMISANAR, "La prueba va al buzón del hospital."
    for g in glosas:
        db.refresh(g)
        assert g.numero_radicado is None
    assert db.get(AgenteLotePorEntidadRecord, tab["lote_id"]).estado == lote.ARMADO


def test_el_borrador_del_agente_se_libera_con_el_clic_y_queda_su_aprobacion(client, db, correo):
    g = _abiertas_de_famisanar(db, 1, con_escrito=True)[0]
    g.workflow_state = ESTADO_CUARENTENA
    db.add(
        AgenteTrabajoRecord(
            glosa_id=g.id,
            usuario_email=YO.email,
            estado="ESPERANDO_APROBACION",
            activo=0,
            iniciado_en=datetime.now(timezone.utc),
        )
    )
    db.commit()
    tab = _armar(client, _famisanar(db)).json()
    assert tab["glosas"][0]["borrador_sin_liberar"] is True
    r = _enviar(client, tab)
    assert r.status_code == 200, r.text
    aprobacion = db.query(AgenteAprobacionRecord).one()
    assert aprobacion.estado == "usada" and aprobacion.aprobado_por == YO.email
    db.refresh(g)
    assert g.numero_radicado == GI


def test_el_lote_de_otro_gestor_no_se_ve_ni_se_envia(client, db):
    _abiertas_de_famisanar(db, 1, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    otro = SimpleNamespace(email="otro@prueba.local", rol="AUDITOR", nombre="OTRO")
    with pytest.raises(lote.NoSePuede) as e:
        lote.tablero(db, otro, tab["lote_id"])
    assert e.value.codigo == "AJENO"
    with pytest.raises(lote.NoSePuede):
        lote.enviar(db, otro, tab["lote_id"], gi=GI, vistas={})


def test_un_gi_que_no_es_gi_no_envia(client, db, correo):
    _abiertas_de_famisanar(db, 1, con_escrito=True)
    tab = _armar(client, _famisanar(db)).json()
    r = _enviar(client, tab, gi="hola")
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "GI_MALO"
    assert correo.recibidos == []


def test_cancelar_borra_el_excel_y_no_toca_las_glosas(client, db):
    libro = _libro_listo(db)
    tab = _armar(client, "SANITAS", _d._excel_de_las_dos()).json()
    r = client.post(f"{URL}/{tab['lote_id']}/cancelar")
    assert r.status_code == 200 and r.json()["estado"] == lote.CANCELADO
    fila = db.get(AgenteLotePorEntidadRecord, tab["lote_id"])
    assert fila.excel is None
    db.refresh(libro)
    assert libro.numero_radicado is None
    r = _enviar(client, tab)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CERRADO"


# ═══════════════════════════════════════════════════════════════════════
#  4 · El costo, las rutas y la pantalla
# ═══════════════════════════════════════════════════════════════════════


def test_el_costo_sale_de_lo_que_costo_cada_glosa(db):
    for gid, usd in ((1, 0.10), (1, 0.05), (2, 0.15)):
        db.add(AICallRecord(proveedor="anthropic", modelo="m", glosa_id=gid, cost_usd=usd))
    db.add(AICallRecord(proveedor="groq", modelo="m", glosa_id=3, cost_usd=0.0))
    db.commit()
    c = lote._costo(db, 4)
    assert c["glosas_medidas"] == 2 and c["promedio_usd"] == pytest.approx(0.15)
    assert c["estimado_usd"] == pytest.approx(0.60)
    assert "ai_calls" not in c["como_se_mide"], "Se dice en palabras, sin nombres de tablas."


def test_solo_preparar_corre_por_detras():
    from app.api.routers.agente_lotes_por_entidad import router
    from app.core.por_detras import RUTAS_SIEMPRE_POR_DETRAS

    por_detras = {
        r.path
        for r in router.routes
        if "POST" in getattr(r, "methods", set())
        and RUTAS_SIEMPRE_POR_DETRAS["POST"].match(r.path.replace("{lote_id}", "7"))
    }
    assert por_detras == {"/agente/lotes-por-entidad/{lote_id}/preparar"}


def test_consulta_no_ve_los_lotes(client):
    from app.api.deps import get_usuario_actual
    from app.main import app

    consulta = SimpleNamespace(
        email="consulta@prueba.local", rol="VIEWER", nombre="C", activo=1, id=99
    )
    app.dependency_overrides[get_usuario_actual] = lambda: consulta
    try:
        assert client.get(URL).status_code == 403
    finally:
        app.dependency_overrides[get_usuario_actual] = lambda: YO


def test_la_lista_de_entidades_trae_sanitas_aunque_no_tenga_abiertas(client, db):
    """SANITAS se escoge aunque ninguna de sus glosas salga como abierta: las del libro
    quedan RESPONDIDA al importarse y su lote sale de su Excel. La ruta va antes de
    `/{lote_id}`: «entidades» no es un número de lote."""
    _abiertas_de_famisanar(db, 2, con_escrito=False)
    r = client.get(f"{URL}/entidades")
    assert r.status_code == 200, r.text
    filas = r.json()["entidades"]
    famisanar = next(f for f in filas if f["entidad"] == _famisanar(db))
    assert famisanar["abiertas"] == 2 and famisanar["pide_excel"] is False
    con_excel = [f for f in filas if f["pide_excel"]]
    assert [f["entidad"] for f in con_excel] == [lote.SANITAS]


def test_si_sanitas_ya_esta_en_la_lista_no_sale_dos_veces(db):
    """Con una glosa de SANITAS abierta, se usa el nombre de «Radicar respuestas» y no se
    agrega otro. (La del libro sola no sale como abierta: por eso existe el «SANITAS».)"""
    _c._libro(db)
    assert radicacion_entidades.resumen(db, YO) == []
    _nueva_glosa(
        db,
        eps="EPS SANITAS",
        tercero_nombre="EPS SANITAS S.A.S.",
        tercero_nit="800251440-6",
        factura="HUS0000990777",
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=None,
    )
    nombres = [e["entidad"] for e in radicacion_entidades.resumen(db, YO)]
    con_excel = [f["entidad"] for f in lote.entidades(db, YO) if f["pide_excel"]]
    assert len(nombres) == 1 and "SANITAS" in nombres[0].upper()
    assert con_excel == nombres, "Se usa el nombre de «Radicar respuestas»."


def test_la_pantalla_envia_lo_que_el_gestor_vio_y_pregunta_antes():
    """La pantalla arma con la entidad y el Excel, dice el costo antes de preparar, prepara
    por detrás, y al enviar pregunta con cuántas, cuánto y el GI, y manda la huella de cada
    escrito que mostró. Sin la casilla de las NO LISTO solo va lo LISTO."""
    js = (RAIZ / "static" / "v2" / "v2-agente.js").read_text(encoding="utf-8")

    def cuerpo(nombre: str) -> str:
        c = js[js.index(f"function {nombre}(") :]
        return c[: c.index("\n  }\n")]

    assert "api('/agente/lotes-por-entidad/entidades')" in cuerpo("cargarEntidades")
    armar = cuerpo("armarLote")
    assert "new FormData()" in armar and "forma.append('excel'" in armar
    assert "api('/agente/lotes-por-entidad', { method: 'POST', body: forma })" in armar
    accion = cuerpo("accionDelLote")
    assert "estimado_usd" in accion and "esperarDetras(api(base + '/preparar'" in accion
    assert "vistas[String(f.glosa_id)] = f.huella" in accion
    assert "incluir_no_listo: igual" in accion and "blob: true" in accion
    assert "V2.bajar(r.blob" in accion
    envio = accion.index("base + '/enviar'")
    assert accion.rfind("window.confirm(", 0, envio) > accion.index("if (!prueba)")
    assert "['LISTO']" in cuerpo("lasQueVan")
    # Lo que viene del motor se pinta como texto.
    pintar = cuerpo("pintarLote")
    for dato in ("esc(f.factura", "esc(f.motivo", "esc(tab.entidad)", "esc(tab.resultado)"):
        assert dato in pintar, dato
    assert "prompt(" not in js
    css = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
    assert ".ag-lote-campos" in css


def test_el_tablero_trae_el_ultimo_trabajo_de_cada_glosa_en_una_consulta(client, db):
    """El tablero dice el último trabajo del agente de cada glosa. Con hasta 300 glosas, se
    busca en una sola consulta (pilar 3), no una por glosa."""
    from sqlalchemy import event

    a, b = _abiertas_de_famisanar(db, 2, con_escrito=True)
    for gid in (a.id, a.id, b.id):
        db.add(
            AgenteTrabajoRecord(
                glosa_id=gid,
                usuario_email=YO.email,
                estado="CERRADO",
                activo=0,
                iniciado_en=datetime.now(timezone.utc),
            )
        )
    db.commit()
    ultimos = {
        gid: max(t.id for t in db.query(AgenteTrabajoRecord).filter_by(glosa_id=gid))
        for gid in (a.id, b.id)
    }
    assert lote._ultimos_trabajos(db, [a.id, b.id, 999999]) == ultimos
    tab = _armar(client, _famisanar(db)).json()
    assert {f["glosa_id"]: f["trabajo_id"] for f in tab["glosas"]} == ultimos

    consultas: list[str] = []

    def contar(conn, cursor, sql, *_):
        if "agente_trabajos" in sql:
            consultas.append(sql)

    motor = db.get_bind()
    event.listen(motor, "before_cursor_execute", contar)
    try:
        lote.tablero(db, YO, tab["lote_id"])
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert len(consultas) == 1, consultas


def test_los_ultimos_lotes_dicen_quien_los_armo(client, db):
    _abiertas_de_famisanar(db, 1, con_escrito=True)
    _armar(client, _famisanar(db))
    r = client.get(URL, params={"limite": 5})
    assert r.status_code == 200, r.text
    (uno,) = r.json()["lotes"]
    assert uno["creado_por"] == YO.email and uno["estado"] == lote.ARMADO


def test_la_pantalla_vuelve_a_su_lote_y_no_falla_si_ya_esta_en_otra():
    """Si el gestor se fue a otra pantalla mientras el agente preparaba, al terminar no sale
    un error (no hay dónde pintar) y al volver a «Agente de IA» encuentra su último lote."""
    js = (RAIZ / "static" / "v2" / "v2-agente.js").read_text(encoding="utf-8")

    def cuerpo(nombre: str) -> str:
        c = js[js.index(f"function {nombre}(") :]
        return c[: c.index("\n  }\n")]

    pintar = cuerpo("pintarLote")
    assert pintar.index("if (!caja) return;") < pintar.index("caja.innerHTML")
    mios = cuerpo("cargarMisLotes")
    assert "api('/agente/lotes-por-entidad?limite=5')" in mios
    assert "LOTE_ABIERTO[ultimo.estado]" in mios and "!V2.esCoordinacion()" in mios
    assert "api('/agente/lotes-por-entidad/' + encodeURIComponent(id))" in cuerpo("abrirLote")
    assert "cargarMisLotes(cont, true);" in cuerpo("mostrar")


def test_en_la_barra_el_robot_se_cambio_por_responder_una_entidad_completa():
    """Yesid, 18-12-2026, con la captura de «Mis glosas»: «quisiera que se quitara ese boton
    y mejor quede ese de responder una entidad completa». El robot de «Lo urgente de hoy»
    sale de la barra de la página de siempre; en su lugar va el botón que lleva a «Agente de
    IA» de la página nueva. «Lo urgente de hoy» no se pierde: la tecla A y el buscador de
    acciones (Ctrl K) lo siguen abriendo (PN-04: no se pierde lo que se usa)."""
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="hdr-asistente-btn"' not in html
    boton = html[html.index('<button id="hdr-lote-entidad-btn"') :]
    boton = boton[: boton.index("</button>")]
    assert 'onclick="irAResponderEntidad()"' in boton
    assert 'aria-label="Responder una entidad completa"' in boton
    assert "Responder una entidad completa</span>" in boton
    ir = html[html.index("function irAResponderEntidad(") :]
    ir = ir[: ir.index("\n}\n")]
    assert "EMBEBIDA.ir('/#/agente')" in ir
    mostrar = html[html.index("function mostrarBotonLoteEntidad(") :]
    mostrar = mostrar[: mostrar.index("\n}\n")]
    assert "'VIEWER'" in mostrar, "Consulta no tiene «Agente de IA»: no ve el botón."
    assert "mostrarBotonLoteEntidad();" in html[html.index("async function initApp(") :]
    # «Lo urgente de hoy» sigue a mano.
    assert "abrirAsistenteDrawer();" in html[html.index("e.key === 'a' || e.key === 'A'") :][:120]
    assert 'titulo:"Lo urgente de hoy"' in html and "abrirAsistenteDrawer()}}" in html
    accion = html[html.index('titulo:"Responder una entidad completa"') :]
    assert "noConsulta:true" in accion[:200] and "irAResponderEntidad()" in accion[:300]
    assert "if(a.noConsulta &&" in html
    # La página nueva lleva «/#/agente» a su pantalla (static/v2/v2-embebidas.js).
    puente = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")
    assert "u.hash.indexOf('#/') === 0 ? u.hash" in puente
