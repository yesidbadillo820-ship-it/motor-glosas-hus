"""El ZIP de COOSALUD entra por «Subir Excel» (CO-32, Parte 1, 03-12-2026).

Yesid: «que todo esto no sea aparte que se integre bien con lo que ya tenemos hoy en el
motor». El paquete es un proceso más de la entrada única: con su código, su historial,
su resultado y sus descargas. La radicación (CO-04) sale de la hoja que se sube con el
ZIP o de los libros de Cartera que ya se subieron a «Subir Excel».

El proceso corre en un hilo en el motor de verdad; aquí corre en el mismo hilo.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ProcesoEntradaRecord, UsuarioRecord
from app.services import paquete_coosalud, procesos_entrada
from app.services.entrada_unica import TIPO_LIBRO_CARTERA
from tests.test_services.test_paquete_coosalud import FACTURAS, _libro_de_cartera, _zip_vco

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def base(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path / "entrada"))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    monkeypatch.setattr(
        paquete_coosalud,
        "lanzar",
        lambda pid, *, fecha_cargue, hojas: paquete_coosalud.correr(
            pid, fecha_cargue=fecha_cargue, hojas=hojas, hoy=date(2026, 12, 9)
        ),
    )
    monkeypatch.setattr(paquete_coosalud, "lanzar_objeciones", paquete_coosalud.correr_objeciones)
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


COORD = UsuarioRecord(id=7, email="coord@hus.test", nombre="coord", rol="COORDINADOR", activo=1)


@pytest.fixture
def cliente(base):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: base
    app.dependency_overrides[get_usuario_actual] = lambda: COORD
    yield TestClient(app)
    app.dependency_overrides.clear()


def _subir(c, tmp_path, *, con_hoja=True, fecha="26/11/2026"):
    files = [("archivo", ("COOSALUD_25-11-2026.zip", _zip_vco(), "application/zip"))]
    if con_hoja:
        libro = _libro_de_cartera(tmp_path / "GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx")
        files.append(("hojas", (libro.name, libro.read_bytes(), XLSX)))
    return c.post("/entrada-unica/procesos", files=files, data={"fecha_cargue": fecha})


def test_el_zip_de_vco_sale_armado_desde_subir_excel(cliente, tmp_path):
    r = _subir(cliente, tmp_path)
    assert r.status_code == 202, r.text
    pid = r.json()["id"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO", d.get("error")
    assert d["tipo_archivo"] == paquete_coosalud.TIPO
    res = d["resultado"]
    assert res["facturas"] == 4 and res["glosas"] == 7
    assert res["verificacion"]["verde"] is True
    assert res["radicacion"]["fuentes"] == [
        {"etiqueta": "Hoja subida con el paquete: GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx", "facturas": 3}
    ]
    # El historial dice lo que se hizo, como en un libro (PRI-07).
    acciones = [e["accion"] for e in d["historial"]]
    assert acciones[0] == "RECIBIDO" and acciones[-1] == "TERMINADO"
    assert any("Planilla de VCO VERDE" in e["detalle"] for e in d["historial"])
    # En la lista de procesos sale como uno más, con sus facturas.
    lista = cliente.get("/entrada-unica/procesos").json()["procesos"]
    assert lista[0]["id"] == pid and lista[0]["resumen"]["facturas"] == 4


def test_se_baja_todo_y_cada_archivo(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    z = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/zip")
    assert z.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        assert "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx" in zf.namelist()
        assert "LEEME.txt" in zf.namelist()
    leeme = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/archivo", params={"ruta": "LEEME.txt"}
    )
    assert leeme.status_code == 200 and "VERDE" in leeme.text
    # Solo los archivos de la entrega: nada de rutas para salirse de la carpeta.
    afuera = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/archivo", params={"ruta": "../PAQUETE VCO.zip"}
    )
    assert afuera.status_code == 404


def test_lo_del_libro_no_se_ofrece_en_un_paquete(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    assert cliente.get(f"/entrada-unica/procesos/{pid}/reporte").status_code == 409
    assert cliente.get(f"/entrada-unica/procesos/{pid}/avance").status_code == 409
    assert cliente.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={}).status_code == 409
    assert cliente.get(f"/entrada-unica/procesos/{pid}/envios").status_code == 409


def test_sin_hoja_toma_el_libro_que_ya_se_subio_y_se_puede_volver_a_armar(cliente, base, tmp_path):
    # Sin ningún libro: el paquete sale, pero sin planilla de VCO (CO-04, CO-06).
    pid = _subir(cliente, tmp_path, con_hoja=False).json()["id"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    assert d["resultado"]["radicacion"]["planilla"] is False
    # Ahora se sube el libro de Cartera por «Subir Excel» (queda guardado en el motor).
    libro = ProcesoEntradaRecord(
        codigo="PRC-LIBRO",
        usuario_email=COORD.email,
        archivo_nombre="GLOSAS_Y_DEVOLUCIONES_25_NOV.xlsx",
        archivo_sha256="a" * 64,
        tipo_archivo=TIPO_LIBRO_CARTERA,
        estado=procesos_entrada.TERMINADO,
        creado_en=datetime(2026, 11, 25, 9, 0),
    )
    base.add(libro)
    base.commit()
    ruta = procesos_entrada._carpeta_libros() / procesos_entrada._nombre_del_libro(libro)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    _libro_de_cartera(ruta)
    # Y se vuelve a armar el mismo paquete, sin subir el ZIP otra vez.
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={"fecha_cargue": "26/11/2026"})
    assert r.status_code == 202, r.text
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    rad = d["resultado"]["radicacion"]
    assert rad["planilla"] is True and rad["con"] == 3
    assert rad["fuentes"][0]["etiqueta"].startswith("Libro de Cartera PRC-LIBRO")
    assert any("Se vuelve a armar" in e["detalle"] for e in d["historial"])


def test_un_zip_que_no_es_de_vco_se_dice_al_subirlo(cliente):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("factura.pdf", b"%PDF")
    r = cliente.post(
        "/entrada-unica/procesos",
        files={"archivo": ("otra cosa.zip", b.getvalue(), "application/zip")},
    )
    assert r.status_code == 400
    assert "no trae los archivos de VCO" in r.json()["detail"]
    r = cliente.post(
        "/entrada-unica/procesos", files={"archivo": ("notas.txt", b"hola", "text/plain")}
    )
    assert r.status_code == 400
    assert "ZIP de COOSALUD" in r.json()["detail"]


# ── Parte 2: contestar en VCO desde el paquete, por la cola de Lotes ─────────


def test_el_piloto_y_el_resto_salen_a_la_cola_de_vco(cliente, base, tmp_path):
    from app.models.db import LOTE_ESTADO_COMPLETADO, FacturaLoteRecord, LoteRecord

    pid = _subir(cliente, tmp_path).json()["id"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert r.status_code == 201, r.text
    # El piloto es el del paquete: pequeño, sin calidad ni soportes (CO-10).
    assert r.json()["piloto"] == "HUS560001" and r.json()["facturas"] == 1
    lote = base.get(LoteRecord, r.json()["lote"])
    assert lote.pagador == "COOSALUD" and lote.hoja == "BASE"
    # Con la calidad incluida: la extemporánea va con RE9502 y la de a tiempo queda
    # para las médicas (así se corrieron los paquetes del 09-10 y del 09-11).
    assert lote.incluir_calidad == 1
    assert lote.nombre_archivo == "RESPUESTAS GLOSAS COOSALUD 26-11-2026.xlsx"
    # Mientras está en la cola, no sale otro.
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert otra.status_code == 409 and "todavía está en la cola" in otra.json()["detail"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    vivos = d["resultado"]["lotes_vco_vivos"]
    assert [(x["id"], x["piloto"], x["estado"], x["pendientes"]) for x in vivos] == [
        (lote.id, "HUS560001", "EN_COLA", 1)
    ]
    assert any("Mandó a VCO el piloto HUS560001" in e["detalle"] for e in d["historial"])
    # El robot termina el piloto; se revisa en el portal y sale el resto.
    lote.estado = LOTE_ESTADO_COMPLETADO
    base.query(FacturaLoteRecord).filter(FacturaLoteRecord.lote_id == lote.id).update(
        {"estado": "OK"}
    )
    base.commit()
    resto = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={"resto": True})
    assert resto.status_code == 201, resto.text
    assert resto.json()["piloto"] is None
    # La sin radicación no va: el robot ignora la glosa sin respuesta.
    assert resto.json()["facturas"] == 3
    vivos = cliente.get(f"/entrada-unica/procesos/{pid}").json()["resultado"]["lotes_vco_vivos"]
    assert [x["piloto"] for x in vivos] == ["HUS560001", None]
    assert vivos[0]["listas"] == 1


def test_sin_planilla_no_se_manda_a_vco(cliente, tmp_path):
    pid = _subir(cliente, tmp_path, con_hoja=False).json()["id"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={})
    assert r.status_code == 409
    assert "No salió la planilla de VCO" in r.json()["detail"]


def test_volver_a_armar_no_olvida_lo_que_salio_a_vco(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    lote = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/vco", json={}).json()["lote"]
    assert cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={}).status_code == 202
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    assert [x["id"] for x in d["resultado"]["lotes_vco_vivos"]] == [lote]


# ── Parte 3: los OBJECIONES para DGH desde el paquete (CO-16 a CO-24) ───────

TOKEN = "llave-del-agente-de-prueba"


def _base_dgh(facturas=FACTURAS[:3]) -> bytes:
    """La base de DGH de las facturas del paquete: cada servicio con su código y su
    valor. La HUS560004 no viene (CO-21)."""
    import openpyxl

    from app.services.perfiles_lote import _importar

    coo = _importar("consolidar_coosalud")
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for fac, _rad, glosas in facturas:
        for g in glosas:
            fila = [None] * len(cols)
            fila[cols.index("FACTURA")] = coo.factura_dgh(fac)
            fila[cols.index("SLNSERPRO_SERVICIO")] = f"S{g[0]}"
            fila[cols.index("SLNSERPRO_CUPS")] = f"S{g[0]}"
            fila[cols.index("DESCRIPCION INSTITUCIONAL")] = "SERVICIO"
            fila[cols.index("Vr_SERVICIO")] = g[3] * 2
            fila[cols.index("SALDO_FACT")] = 100000
            ws.append(fila)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _errores_dgh(mensajes: list[tuple[int, str]]) -> bytes:
    """El Excel que devuelve DGH al cargar el OBJECIONES: el consecutivo y el mensaje."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "VALIDACIONIMPORTACION"
    ws.append(["Documento", "MensajeValidacion"])
    for consec, mensaje in mensajes:
        ws.append([str(consec), mensaje])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _objeciones(cliente, pid, **archivos):
    files = {k: v for k, v in archivos.items() if k in ("base", "errores", "ya_objetadas")}
    data = {k: v for k, v in archivos.items() if k not in files}
    return cliente.post(f"/entrada-unica/procesos/{pid}/paquete/objeciones", files=files, data=data)


def _filas_del_objeciones(cliente, pid, ruta):
    import openpyxl

    r = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/objeciones/archivo", params={"ruta": ruta}
    )
    assert r.status_code == 200, r.text
    ws = openpyxl.load_workbook(io.BytesIO(r.content)).active
    enc = [c.value for c in ws[1]]
    return [dict(zip(enc, f)) for f in ws.iter_rows(min_row=2, values_only=True)]


def test_sin_base_no_salen_y_el_robot_del_pc_la_busca(cliente, base, tmp_path):
    from app.models.db import TrabajoBotRecord

    pid = _subir(cliente, tmp_path).json()["id"]
    # CO-16: sin la base de DGH no se arma el OBJECIONES.
    r = _objeciones(cliente, pid)
    assert r.status_code == 409 and "Falta la base de DGH" in r.json()["detail"]
    # «Buscar la base en el PC»: un trabajo de la cola de Robots, con el proceso.
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/base-dgh/buscar")
    assert r.status_code == 201, r.text
    t = base.get(TrabajoBotRecord, r.json()["trabajo"])
    assert t.bot_id == "coosalud-base-dgh" and '"proceso": "%d"' % pid in t.parametros
    # Mientras el robot lo tiene, no se pide otra vez.
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/base-dgh/buscar")
    assert otra.status_code == 409 and "ya tiene ese trabajo" in otra.json()["detail"]
    o = cliente.get(f"/entrada-unica/procesos/{pid}").json()["resultado"]["objeciones"]
    assert o["trabajo_base"]["estado"] == "PENDIENTE" and o["base_actual"] is None


def test_el_robot_baja_la_lista_sube_la_base_y_salen_en_verde(cliente, tmp_path, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    pid = _subir(cliente, tmp_path).json()["id"]
    llave = {"X-Agente-Token": TOKEN}
    # Sin la llave del agente, nada.
    assert cliente.get(f"/entrada-unica/agente/procesos/{pid}/facturas").status_code == 401
    lista = cliente.get(f"/entrada-unica/agente/procesos/{pid}/facturas", headers=llave)
    assert lista.status_code == 200
    assert lista.text.split() == [
        "HUS0000560001",
        "HUS0000560002",
        "HUS0000560003",
        "HUS0000560004",
    ]
    r = cliente.post(
        f"/entrada-unica/agente/procesos/{pid}/base-dgh",
        headers=llave,
        files={"archivo": ("BASE DGH DEL PROCESO.xlsx", _base_dgh(), XLSX)},
    )
    assert r.status_code == 202 and r.json()["armando"] is True
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    o = d["resultado"]["objeciones"]
    assert o["estado"] == "LISTO", o.get("error")
    assert o["verde"] is True
    [lote] = o["lotes"]
    # CO-18: los nombres de siempre; G-01: la fecha del cargue.
    assert lote["objeciones"] == "LOTE 01/OBJECIONES COOSALUD 26-11-2026 LOTE 01.xlsx"
    assert lote["facturas"] == 3 and lote["filas"] == 6 and lote["verde"] is True
    # CO-21: la que no está en la base va aparte, con cuánto suma.
    assert o["faltan"]["facturas"] == 1 and o["faltan"]["lista"] == ["HUS0000560004"]
    assert o["faltan"]["valor"] == 900
    filas = _filas_del_objeciones(cliente, pid, lote["objeciones"])
    assert {f["CRNCXC"] for f in filas} == {"HUS0000560001", "HUS0000560002", "HUS0000560003"}
    assert all(f["CDFECDOC"] == datetime(2026, 11, 26) for f in filas)
    assert all(f["CTNCENCOS"] is None for f in filas)  # regla 1
    assert {f["SLNSERPRO"] for f in filas} == {"S1", "S2", "S3", "S4", "S5", "S6"}
    detalles = " ".join(e["detalle"] for e in d["historial"])
    assert "la buscó el robot del PC" in detalles
    assert "Verificador de OBJECIONES: LOTE 01 VERDE" in detalles


def test_se_bajan_y_el_zip_lleva_lo_que_se_sube(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    r = _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX))
    assert r.status_code == 202, r.text
    z = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/objeciones/zip")
    assert z.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        nombres = set(zf.namelist())
        leeme = zf.read("LEEME OBJECIONES.txt").decode("utf-8")
    assert "LOTE 01/OBJECIONES COOSALUD 26-11-2026 LOTE 01.xlsx" in nombres
    assert "LOTE 01/REVISAR COOSALUD 26-11-2026 LOTE 01 (no se sube).xlsx" in nombres
    assert "FALTAN EN LA BASE DE DGH (1).txt" in nombres
    assert "VERDE en el verificador" in leeme and "HUS0000560004" in leeme
    afuera = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/objeciones/archivo",
        params={"ruta": "../PAQUETE VCO.zip"},
    )
    assert afuera.status_code == 404


def test_no_seleccionables_dan_rojo_hasta_la_orden_del_auditor(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX))
    errores = _errores_dgh(
        [
            (
                1,
                "Consecutivo (1), fila (2), cuenta por cobrar (HUS0000560001), servicio (S1): el "
                "servicio existe en la cuenta por cobrar, pero no se encontraron servicios "
                "seleccionables para la factura.",
            )
        ]
    )
    r = _objeciones(cliente, pid, errores=("ERRORES_1.xlsx", errores, XLSX), lote="LOTE 01")
    assert r.status_code == 202, r.text
    o = r.json()["resultado"]["objeciones"]
    # DGH-01: sin la orden del auditor sigue en el archivo, y el verificador da ROJO.
    assert o["verde"] is False and o["no_seleccionables"] == ["HUS0000560001"]
    ruta = o["lotes"][0]["objeciones"]
    rojo = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/objeciones/archivo", params={"ruta": ruta}
    )
    assert rojo.status_code == 409 and "ROJO" in rojo.json()["detail"]
    z = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/objeciones/zip")
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        assert ruta not in zf.namelist()
    assert o["errores_dgh"][0]["lote"] == "LOTE 01"
    assert o["errores_dgh"][0]["no_seleccionables"] == 1
    # Con la orden (DGH-01, DGH-14): sale del archivo, va a A_MANO_EN_DGH y queda VERDE.
    r = _objeciones(cliente, pid, sacar_no_seleccionables="true")
    o = r.json()["resultado"]["objeciones"]
    assert o["verde"] is True and o["orden_sacar_no_seleccionables"]["por"] == COORD.email
    filas = _filas_del_objeciones(cliente, pid, o["lotes"][0]["objeciones"])
    assert "HUS0000560001" not in {f["CRNCXC"] for f in filas}


def test_lo_que_dgh_dice_que_la_cuenta_no_tiene_se_completa_y_sale_completo(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX))
    errores = _errores_dgh(
        [
            (
                2,
                "Consecutivo (2), fila (3), cuenta por cobrar (HUS0000560002), servicio (S3): la "
                "cuenta por cobrar no tiene asociado el servicio.",
            )
        ]
    )
    r = _objeciones(cliente, pid, errores=("ERRORES_2.xlsx", errores, XLSX), lote="LOTE 01")
    o = r.json()["resultado"]["objeciones"]
    assert o["estado"] == "LISTO" and o["verde"] is True
    filas = _filas_del_objeciones(cliente, pid, o["lotes"][0]["objeciones"])
    # DGH-01: el archivo COMPLETO, con el CDCONSEC corrido; S3 ya no va en la HUS560002.
    assert {f["CRNCXC"] for f in filas} == {"HUS0000560001", "HUS0000560002", "HUS0000560003"}
    assert ("HUS0000560002", "S3") not in {(f["CRNCXC"], f["SLNSERPRO"]) for f in filas}
    # CO-24: el código que DGH no acepta queda anotado en NO_ACEPTADOS_DGH del REVISAR.
    assert o["lotes"][0]["no_aceptados"] == 1
    assert o["errores_dgh"][0]["no_asociados"] == 1


def test_la_factura_ya_objetada_sale_del_reintento(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    o = _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX)).json()
    ruta = o["resultado"]["objeciones"]["lotes"][0]["objeciones"]
    filas = _filas_del_objeciones(cliente, pid, ruta)
    consec = next(f["CDCONSEC"] for f in filas if f["CRNCXC"] == "HUS0000560003")
    errores = _errores_dgh(
        [(consec, "La FACTURA se encuentra (Objetada) y por lo tanto no puede ser OBJETADA")]
    )
    r = _objeciones(cliente, pid, errores=("ERRORES_3.xlsx", errores, XLSX), lote="LOTE 01")
    o = r.json()["resultado"]["objeciones"]
    # DGH-01: la que DGH dice que ya está objetada no se repite (DGH rechazaría todo).
    assert o["ya_objetadas"] == 1 and o["verde"] is True
    filas = _filas_del_objeciones(cliente, pid, o["lotes"][0]["objeciones"])
    assert {f["CRNCXC"] for f in filas} == {"HUS0000560001", "HUS0000560002"}
    assert sorted({f["CDCONSEC"] for f in filas}) == ["1", "2"]


def test_las_ya_objetadas_de_un_txt_no_van(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    r = _objeciones(
        cliente,
        pid,
        base=("DGReport.xlsx", _base_dgh(), XLSX),
        ya_objetadas=("FACTURAS YA OBJETADAS.txt", b"HUS0000560002\r\n", "text/plain"),
    )
    o = r.json()["resultado"]["objeciones"]
    assert o["ya_objetadas"] == 1 and o["ya_objetadas_total"] == 1
    filas = _filas_del_objeciones(cliente, pid, o["lotes"][0]["objeciones"])
    assert "HUS0000560002" not in {f["CRNCXC"] for f in filas}


def test_una_base_que_no_trae_ninguna_factura_lo_dice(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    otra = [("HUS100001", "", [(1, "TA2901", "TARIFAS", 1000, "")])]
    r = _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(otra), XLSX))
    o = r.json()["resultado"]["objeciones"]
    assert o["estado"] == "ERROR" and "NINGUNA" in o["error"]
    assert "HUS0000560001" in o["error"] and "HUS0000560004" in o["error"]
    assert not o.get("lotes")


def test_otra_fecha_del_cargue_borra_los_objeciones_y_la_misma_no(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX))
    # Con la misma fecha, lo armado sigue.
    cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={"fecha_cargue": "26/11/2026"})
    o = cliente.get(f"/entrada-unica/procesos/{pid}").json()["resultado"]["objeciones"]
    assert o["estado"] == "LISTO" and o["lotes"]
    # G-01: con otra fecha, el OBJECIONES de antes ya no sirve; la base sí queda.
    cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={"fecha_cargue": "27/11/2026"})
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    o = d["resultado"]["objeciones"]
    assert not o.get("lotes") and o["base_actual"]["nombre"] == "DGReport.xlsx"
    assert any("Cambió la fecha del cargue" in e["detalle"] for e in d["historial"])
