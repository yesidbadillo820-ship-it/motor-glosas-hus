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
    monkeypatch.setattr(paquete_coosalud, "lanzar_masivo", paquete_coosalud.correr_masivo)
    monkeypatch.setattr(paquete_coosalud, "lanzar_bandeja", paquete_coosalud.correr_bandeja)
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


# ── Parte 4: el MASIVO para el Ing. y su correo (CO-25 a CO-30) ────────────


def _export_seguimiento(facturas=FACTURAS, sin_oid=False) -> bytes:
    """El export de SEGUIMIENTO de DGH (las 34 columnas, CO-26): un concepto por glosa,
    con la línea de la glosa en ListadoConceptos.Observaciones, como lo deja DGH."""
    import openpyxl

    from app.services.perfiles_lote import _importar
    from tests.test_services.test_masivo_del_ing import COLUMNAS, _fila

    coo = _importar("consolidar_coosalud")
    rtd = _importar("respuesta_tramites_dgh")
    columnas = [c for c in COLUMNAS if not (sin_oid and c == "ListadoConceptos.Oid")]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    ws.append(columnas)
    oid = 9001
    for consecutivo, (fac, _rad, glosas) in enumerate(facturas, start=1):
        for g in glosas:
            fila = _fila(
                coo.factura_dgh(fac),
                consecutivo,
                oid,
                codigo=g[1],
                valor=g[3],
                obs=rtd._linea_glosa(g[1], "MAYOR VALOR", g[3]) + "_x000d_\n",
            )
            if sin_oid:
                del fila[COLUMNAS.index("ListadoConceptos.Oid")]
            ws.append(fila)
            oid += 1
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _masivo(cliente, pid, *, export=True, fecha="10/12/2026", **data):
    files = {"export": ("SEGUIMIENTO.xlsx", _export_seguimiento(), XLSX)} if export else None
    return cliente.post(
        f"/entrada-unica/procesos/{pid}/paquete/masivo",
        files=files,
        data={"fecha_cargue": fecha, **data},
    )


def _filas_del_masivo(cliente, pid, ruta):
    import openpyxl

    r = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/masivo/archivo", params={"ruta": ruta})
    assert r.status_code == 200, r.text
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb.active
    return ws.title, [list(f) for f in ws.iter_rows(values_only=True)]


def test_el_masivo_sale_del_paquete_con_la_misma_regla_y_su_correo(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    r = _masivo(cliente, pid)
    assert r.status_code == 202, r.text
    m = r.json()["resultado"]["masivo"]
    assert m["estado"] == "LISTO", m.get("error")
    assert m["verde"] is True
    [archivo] = m["archivos"]
    assert archivo["nombre"] == "MASIVO COOSALUD 10122026.xlsx"
    assert (archivo["facturas"], archivo["conceptos"]) == (3, 6)
    # CO-04/CO-25: la HUS560001 (25 días en la hoja de Cartera) va con RE9502; la
    # HUS560004 no tiene radicación de Cartera y no va.
    assert (m["extemporaneas"], m["a_tiempo"], m["calidad_sin_respuesta"]) == (2, 3, 1)
    assert m["no_van"] == {"Sin fecha de radicación de la factura": 1}
    hoja, filas = _filas_del_masivo(cliente, pid, archivo["ruta"])
    assert hoja == "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    assert len(filas[0]) == 38 and filas[0][-4:] == [
        "FECHA DE CARGUE ",
        "CODIGO RESPUESTA ",
        "VALOR ACEPTADO",
        "OBSERVACION",
    ]
    por_concepto = {(f[11], f[26]): f[34:] for f in filas[1:]}
    assert por_concepto[("HUS0000560001", "TA2901")][1] == "RE9502"
    assert por_concepto[("HUS0000560002", "SO3601")][1] == "RE9901"
    # CO-29: la calidad a tiempo va dentro del lote, sin respuesta médica.
    assert por_concepto[("HUS0000560003", "CL0101")][1:] == [None, 0, None]
    assert all(f[34] == datetime(2026, 12, 10) and f[36] == 0 for f in filas[1:])  # CO-28
    # CO-30: el correo, con cada archivo, sus facturas, ítems y valor.
    assert "Asunto: Cargue masivo trámite de objeciones - COOSALUD" in m["correo"]
    assert "MASIVO COOSALUD 10122026.xlsx: 3 facturas, 6 ítems, valor $4.900" in m["correo"]
    assert "Todas las glosas van con valor aceptado en 0." in m["correo"]
    z = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/masivo/zip")
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        assert {
            "MASIVO COOSALUD 10122026.xlsx",
            "CORREO PARA EL ING.txt",
            "LEAME MASIVO.txt",
        } <= set(zf.namelist())
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert any(
        "Revisión del MASIVO: MASIVO COOSALUD 10122026.xlsx VERDE" in e["detalle"]
        for e in d["historial"]
    )
    # Nada de la bandeja se toca: solo se cuenta (P-300).
    assert m["bandeja"] == {"conceptos": 6, "en_la_bandeja": 0, "grupos": {}}


def test_con_el_texto_de_las_medicas_la_calidad_lleva_respuesta(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    m = _masivo(cliente, pid, texto_calidad="  Se adjunta la historia   clínica.  ").json()
    m = m["resultado"]["masivo"]
    assert (
        m["calidad_sin_respuesta"] == 0 and m["texto_calidad"] == "Se adjunta la historia clínica."
    )
    _hoja, filas = _filas_del_masivo(cliente, pid, m["archivos"][0]["ruta"])
    calidad = next(f for f in filas[1:] if f[26] == "CL0101")
    assert calidad[35:] == ["RE9901", 0, "Se adjunta la historia clínica."]


def test_sin_export_o_sin_oid_no_sale(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    r = _masivo(cliente, pid, export=False)
    assert r.status_code == 409 and "Suba el export de SEGUIMIENTO" in r.json()["detail"]
    sin_oid = cliente.post(
        f"/entrada-unica/procesos/{pid}/paquete/masivo",
        files={"export": ("SEGUIMIENTO.xlsx", _export_seguimiento(sin_oid=True), XLSX)},
        data={"fecha_cargue": "10/12/2026"},
    )
    assert sin_oid.status_code == 409 and "Oid" in sin_oid.json()["detail"]


def test_un_export_de_otras_facturas_lo_dice(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    otras = [("HUS100001", "", [(1, "TA2901", "TARIFAS", 1000, "")])]
    r = cliente.post(
        f"/entrada-unica/procesos/{pid}/paquete/masivo",
        files={"export": ("SEGUIMIENTO.xlsx", _export_seguimiento(otras), XLSX)},
        data={"fecha_cargue": "10/12/2026"},
    )
    m = r.json()["resultado"]["masivo"]
    assert m["estado"] == "ERROR" and "Ningún concepto del export es de este paquete" in m["error"]


def test_volver_a_armar_borra_el_masivo_y_guarda_el_export(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    _masivo(cliente, pid)
    cliente.post(f"/entrada-unica/procesos/{pid}/paquete", data={"fecha_cargue": "26/11/2026"})
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    m = d["resultado"]["masivo"]
    assert m.get("estado") is None and m["export_actual"]["nombre"] == "SEGUIMIENTO.xlsx"
    assert any("El MASIVO de antes se borró" in e["detalle"] for e in d["historial"])
    assert cliente.get(f"/entrada-unica/procesos/{pid}/paquete/masivo/zip").status_code == 409
    # Se vuelve a armar sin subir el export otra vez.
    m = _masivo(cliente, pid, export=False).json()["resultado"]["masivo"]
    assert m["estado"] == "LISTO" and m["verde"] is True


def test_dice_como_estan_esos_conceptos_en_la_bandeja_sin_tocarlos(cliente, base, tmp_path):
    """P-300: el MASIVO cuenta cuántos de sus conceptos están en la bandeja y cómo van.
    No escribe nada en ellos."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    sin_responder = GlosaRecord(
        eps="COOSALUD EPS",
        factura="HUS0000560002",
        consecutivo_dgh="2",
        codigo_glosa="TA2901",
        valor_objetado=2000.0,
        estado="RADICADA",
    )
    respondida = GlosaRecord(
        eps="COOSALUD EPS",
        factura="HUS0000560003",
        consecutivo_dgh="3",
        codigo_glosa="TA2901",
        valor_objetado=400.0,
        estado="RADICADA",
        workflow_state="RESPONDIDA",
        dictamen="<p>Respondida</p>",
    )
    base.add_all([sin_responder, respondida])
    base.commit()
    # Los Oid del export: 9001 a 9007, en el orden de las glosas del paquete.
    base.add_all(
        [
            ConceptoGlosaRecord(
                glosa_id=sin_responder.id,
                factura=sin_responder.factura,
                codigo_glosa="TA2901",
                oid_dgh="9003",
                valor_objetado=2000.0,
            ),
            ConceptoGlosaRecord(
                glosa_id=respondida.id,
                factura=respondida.factura,
                codigo_glosa="TA2901",
                oid_dgh="9006",
                valor_objetado=400.0,
            ),
        ]
    )
    base.commit()
    antes = (sin_responder.workflow_state, sin_responder.dictamen, sin_responder.estado)
    pid = _subir(cliente, tmp_path).json()["id"]
    m = _masivo(cliente, pid).json()["resultado"]["masivo"]
    assert m["bandeja"]["conceptos"] == 6 and m["bandeja"]["en_la_bandeja"] == 2
    assert m["bandeja"]["grupos"] == {"sin_analizar": 1, "respondida": 1}
    base.refresh(sin_responder)
    assert (sin_responder.workflow_state, sin_responder.dictamen, sin_responder.estado) == antes


# ── Parte 5: el GI y su carpeta (CO-31) ────────────────────────────────────

GI = "GI-33-5701-2026"


def _hoja(contenido: bytes, nombre: str = "INICIAL"):
    import openpyxl

    ws = openpyxl.load_workbook(io.BytesIO(contenido))[nombre]
    filas = [list(f) for f in ws.iter_rows(values_only=True)]
    return [dict(zip(filas[0], f)) for f in filas[1:]], filas[0]


def test_el_gi_arma_el_excel_y_se_lo_pide_al_robot(cliente, base, tmp_path):
    from app.models.db import TrabajoBotRecord

    pid = _subir(cliente, tmp_path).json()["id"]
    # G-19: el GI se usa como lo da el auditor; uno sin la forma de un GI no pasa.
    mal = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": "33-5701"})
    assert mal.status_code == 409 and "no tiene la forma" in mal.json()["detail"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": "gi 33 5701 2026"})
    assert r.status_code == 201, r.text
    g = r.json()["resultado"]["gi"]
    assert g["gi"] == GI and g["facturas"] == 3 and g["sin_radicacion"] == 1
    t = base.get(TrabajoBotRecord, g["trabajo"]["id"])
    assert t.bot_id == "coosalud-gi" and f'"gi": "{GI}"' in t.parametros
    assert g["trabajo"]["estado"] == "PENDIENTE"
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": GI})
    assert otra.status_code == 409 and "ya tiene la carpeta del GI" in otra.json()["detail"]
    x = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/gi/archivo", params={"ruta": g["excel"]}
    )
    assert x.status_code == 200 and g["excel"] == "3 FACTURAS COOSALUD 26-11-2026.xlsx"
    filas, enc = _hoja(x.content)
    assert enc == paquete_coosalud.COLS_GI
    por = {f["NUMERO DE FACTURA"]: f for f in filas}
    # La HUS560004 no tiene radicación de Cartera: no se contestó y no lleva GI.
    assert sorted(por) == ["HUS0000560001", "HUS0000560002", "HUS0000560003"]
    f1 = por["HUS0000560001"]
    assert f1["RESPONSABLE"] == "PAQUETE COOSALUD" and f1["EMPRESA"] == "COOSALUD EPS"
    assert f1["FECHA DE RADICACION"] == datetime(2026, 10, 20)  # la de Cartera (CO-04)
    assert f1["FECHA NOTIFICACION OBJECION"] == datetime(2026, 11, 18)
    assert f1["VALOR"] == 1500 and f1["CODIGO RESPUESTA"] == "RE9502" and f1["GLOSAS"] == 2
    assert por["HUS0000560002"]["CODIGO RESPUESTA"] == "RE9901"
    assert f1["CONSECUTIVO GI"] is None and f1["CONSECUTIVO DGH"] is None  # sin export aún
    import openpyxl

    leeme = openpyxl.load_workbook(io.BytesIO(x.content))["LEEME"]
    texto = " ".join(str(c) for (c,) in leeme.iter_rows(max_col=1, values_only=True) if c)
    assert "NO VAN (1)" in texto and "HUS0000560004" in texto


def test_con_el_export_del_masivo_lleva_el_consecutivo_de_dgh(cliente, tmp_path):
    pid = _subir(cliente, tmp_path).json()["id"]
    _masivo(cliente, pid)
    g = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": GI}).json()
    g = g["resultado"]["gi"]
    assert g["con_consecutivo"] == 3
    x = cliente.get(
        f"/entrada-unica/procesos/{pid}/paquete/gi/archivo", params={"ruta": g["excel"]}
    )
    filas, _enc = _hoja(x.content)
    assert {f["NUMERO DE FACTURA"]: f["CONSECUTIVO DGH"] for f in filas} == {
        "HUS0000560001": "1",
        "HUS0000560002": "2",
        "HUS0000560003": "3",
    }


def test_el_excel_del_motor_le_sirve_al_robot_del_gi_y_el_control_vuelve(
    cliente, tmp_path, monkeypatch
):
    """El contrato entre el motor y `armar_gi_notificacion.py`: el robot lee el Excel que
    arma el motor, pone el GI y la fecha del pantallazo, y el control vuelve al motor."""
    pytest.importorskip("PIL", reason="hace falta Pillow para fabricar los pantallazos")
    import os

    from PIL import Image

    from app.core.config import get_settings
    from app.services.perfiles_lote import _importar

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    llave = {"X-Agente-Token": TOKEN}
    pid = _subir(cliente, tmp_path).json()["id"]
    assert (
        cliente.get(f"/entrada-unica/agente/procesos/{pid}/excel-gi", headers=llave).status_code
        == 404
    )
    cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": GI})
    x = cliente.get(f"/entrada-unica/agente/procesos/{pid}/excel-gi", headers=llave)
    assert x.status_code == 200
    excel = tmp_path / "PC" / "FACTURAS DEL PROCESO.xlsx"
    excel.parent.mkdir(parents=True)
    excel.write_bytes(x.content)
    # Los pantallazos de cierre de VCO de dos facturas; la HUS560003 no tiene.
    for fac in ("HUS0000560001", "HUS0000560002"):
        png = tmp_path / "PC" / "EVIDENCIA" / f"{fac}_cierre.png"
        png.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (300, 200), (240, 240, 250)).save(png)
        ts = datetime(2026, 12, 5, 10).timestamp()
        os.utime(png, (ts, ts))
    ag = _importar("armar_gi_notificacion")
    assert ag.RESPONSABLE_DEL_MOTOR == paquete_coosalud.RESPONSABLE_GI
    codigo = ag.main(
        [
            "--excel",
            str(excel),
            "--gi-coosalud",
            GI,
            "--responsable",
            ag.RESPONSABLE_DEL_MOTOR,
            "--raiz",
            str(tmp_path / "PC"),
        ]
    )
    assert codigo == 0
    # P-242 (G-73): en SOPORTES, con el prefijo y el número de la factura.
    assert (tmp_path / "PC" / GI / "SOPORTES" / "HUS560001.png").is_file()
    control = excel.with_name(f"{excel.stem}_GI_CONTROL.xlsx")
    con_gi = excel.with_name(f"{excel.stem}_GI.xlsx")
    filas, _enc = _hoja(con_gi.read_bytes())
    assert {f["CONSECUTIVO GI"] for f in filas} == {GI}
    r = cliente.post(
        f"/entrada-unica/agente/procesos/{pid}/gi",
        headers=llave,
        files={
            "control": (control.name, control.read_bytes(), XLSX),
            "excel": (con_gi.name, con_gi.read_bytes(), XLSX),
        },
        data={"gi": GI, "carpeta": rf"D:\USUARIO CARTERA\Documents\{GI}", "pdf": f"{GI}.pdf"},
    )
    assert r.status_code == 200, r.text
    assert (r.json()["con"], r.json()["sin"]) == (2, 1)
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    res = d["resultado"]["gi"]["resultado"]
    assert res["sin_lista"] == ["HUS0000560003"] and res["pdf"] == f"{GI}.pdf"
    assert res["carpeta_pc"].endswith(GI)
    assert any(
        "2 factura(s) con pantallazo de cierre y 1 sin él" in e["detalle"] for e in d["historial"]
    )
    # Otro GI no se anota en este paquete.
    otro = cliente.post(
        f"/entrada-unica/agente/procesos/{pid}/gi",
        headers=llave,
        files={"control": (control.name, control.read_bytes(), XLSX)},
        data={"gi": "GI-33-9999-2026"},
    )
    assert otro.status_code == 422


# ── La copia del paquete en el PC (CO-02) ──────────────────────────────────


def _robot_al_pc():
    from app.services.perfiles_lote import _importar

    return _importar("paquete_coosalud_al_pc")


def test_guardar_en_el_pc_encola_el_robot_y_le_da_todo_el_paquete(
    cliente, base, tmp_path, monkeypatch
):
    """CO-02: todo junto en Documentos, en «COOSALUD <fecha>»: el ZIP de VCO, lo que se
    entrega en la carpeta del paquete (no en una subcarpeta), la base de DGH y los
    OBJECIONES. El motor no escribe en el disco del auditor: se lo pide al robot del PC."""
    import zipfile

    from app.core.config import get_settings
    from app.models.db import TrabajoBotRecord

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    llave = {"X-Agente-Token": TOKEN}
    pid = _subir(cliente, tmp_path).json()["id"]
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["resultado"]["al_pc"] == {"carpeta": "COOSALUD 26-11-2026"}
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/al-pc")
    assert r.status_code == 201, r.text
    v = r.json()["resultado"]["al_pc"]
    assert v["carpeta"] == "COOSALUD 26-11-2026" and v["trabajo"]["estado"] == "PENDIENTE"
    t = base.get(TrabajoBotRecord, v["trabajo"]["id"])
    assert t.bot_id == "coosalud-paquete-al-pc" and t.parametros == f'{{"proceso": "{pid}"}}'
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/al-pc")
    assert otra.status_code == 409 and "ya está guardando el paquete" in otra.json()["detail"]
    # Con la base de DGH, los OBJECIONES también van.
    assert _objeciones(cliente, pid, base=("DGReport.xlsx", _base_dgh(), XLSX)).status_code in (
        200,
        201,
        202,
    )
    assert cliente.get(f"/entrada-unica/agente/procesos/{pid}/al-pc").status_code in (401, 403)
    z = cliente.get(f"/entrada-unica/agente/procesos/{pid}/al-pc", headers=llave)
    assert z.status_code == 200
    nombres = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
    assert all(n.startswith("COOSALUD 26-11-2026/") for n in nombres)
    cortos = {n.split("/", 1)[1] for n in nombres}
    # Lo que se entrega va en la carpeta del paquete; el ZIP de VCO con su nombre.
    assert {"LEEME.txt", "COOSALUD_25-11-2026.zip", "PAQUETE DEL MOTOR.txt"} <= cortos
    assert any(c.startswith("RESPUESTAS GLOSAS COOSALUD ") for c in cortos)
    assert any(c.startswith("BASE DGH/") for c in cortos)
    assert any(c.startswith("OBJECIONES/") and c.endswith(".xlsx") for c in cortos)
    # Ni la subcarpeta de la entrega, ni lo que es solo del motor, ni los ZIP para bajar.
    assert not any(c.startswith("ENTREGA/") for c in cortos)
    assert not cortos & {"RADICACION.json", "FACTURAS.json"}
    assert [c for c in cortos if c.endswith(".zip")] == ["COOSALUD_25-11-2026.zip"]

    # El robot de verdad lo abre en Documentos; otra vez, no toca lo que está igual.
    robot = _robot_al_pc()
    docs = tmp_path / "Documents"
    hecho = robot.copiar(z.content, docs)
    assert hecho["carpeta"] == docs / "COOSALUD 26-11-2026" and hecho["nuevos"] == len(nombres)
    assert (docs / "COOSALUD 26-11-2026" / "LEEME.txt").is_file()
    otra_vez = robot.copiar(z.content, docs)
    assert (otra_vez["nuevos"], otra_vez["cambiados"]) == (0, 0)
    assert otra_vez["iguales"] == len(nombres)


def test_el_robot_al_pc_no_borra_ni_mezcla_paquetes(tmp_path):
    import zipfile
    from datetime import datetime

    robot = _robot_al_pc()

    def zip_de(codigo, leeme):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as zf:
            zf.writestr("COOSALUD 26-11-2026/PAQUETE DEL MOTOR.txt", f"PAQUETE {codigo}\r\n")
            zf.writestr("COOSALUD 26-11-2026/LEEME.txt", leeme)
            zf.writestr("COOSALUD 26-11-2026/OBJECIONES/LOTE 01/x.xlsx", "x")
        return b.getvalue()

    docs = tmp_path / "Documents"
    robot.copiar(zip_de("PRC-1", "uno"), docs)
    leeme = docs / "COOSALUD 26-11-2026" / "LEEME.txt"
    leeme.write_text("con lo que anotó el auditor", encoding="utf-8")
    # Cambió en el motor: el del auditor queda con «(anterior …)».
    h = robot.copiar(zip_de("PRC-1", "dos"), docs, ahora=datetime(2026, 12, 3, 10, 5))
    assert (h["cambiados"], h["iguales"]) == (1, 2)
    assert leeme.read_text(encoding="utf-8") == "dos"
    anterior = docs / "COOSALUD 26-11-2026" / "LEEME (anterior 03-12-2026 10-05).txt"
    assert anterior.read_text(encoding="utf-8") == "con lo que anotó el auditor"
    # Otro paquete de la misma fecha no se mezcla: «(2)».
    h = robot.copiar(zip_de("PRC-2", "otro"), docs)
    assert h["carpeta"] == docs / "COOSALUD 26-11-2026 (2)"
    # Una carpeta armada a mano, sin la marca, tampoco se toca.
    a_mano = tmp_path / "Otra" / "COOSALUD 26-11-2026"
    a_mano.mkdir(parents=True)
    (a_mano / "LEEME.txt").write_text("a mano", encoding="utf-8")
    h = robot.copiar(zip_de("PRC-1", "uno"), a_mano.parent)
    assert h["carpeta"].name == "COOSALUD 26-11-2026 (2)"
    assert (a_mano / "LEEME.txt").read_text(encoding="utf-8") == "a mano"
    # Una ruta que se sale de la carpeta no se abre (ni «..» ni «\\»).
    for malo in ("COOSALUD x/../../fuera.txt", "COOSALUD x/..\\..\\fuera.txt"):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as zf:
            zf.writestr(malo, "x")
        with pytest.raises(ValueError):
            robot.copiar(b.getvalue(), docs)
    assert not (tmp_path / "fuera.txt").exists()


def test_el_robot_al_pc_sin_el_agente_lo_dice(monkeypatch, capsys):
    for var in ("MOTOR_URL", "MOTOR_GLOSAS_URL", "AGENTE_LOTES_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    assert _robot_al_pc().main(["--proceso", "7"]) == 2
    assert "baje el paquete con «Bajar todo»" in capsys.readouterr().out


# ── P-300: la respuesta del paquete en la bandeja del motor ────────────────

ESCRITO_DE_LA_AUDITORA = (
    "<p>Respuesta escrita en la bandeja por la auditora, antes del paquete: no se toca.</p>"
)


def _bandeja_coosalud(base):
    """Tres glosas del libro de COOSALUD en la bandeja, con los Oid del export (9001-9006):
    la HUS560001 extemporánea (9001, 9002); la HUS560002 con el 9004 ya escrito a mano; y
    la HUS560003 con la calidad a tiempo (9005), que es de las médicas."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    libros = {}
    for n, (fac, valor) in enumerate(
        [("HUS0000560001", 1500.0), ("HUS0000560002", 2300.0), ("HUS0000560003", 1100.0)], 1
    ):
        libros[fac] = GlosaRecord(
            eps="COOSALUD EPS",
            paciente="",
            factura=fac,
            consecutivo_dgh=str(n),
            codigo_glosa="TA2901",
            valor_objetado=valor,
            etapa="INICIAL",
            estado="RADICADA",
        )
    base.add_all(libros.values())
    base.commit()
    conceptos = {}
    for oid, fac, codigo, valor in [
        ("9001", "HUS0000560001", "TA2901", 1000.0),
        ("9002", "HUS0000560001", "TA0701", 500.0),
        ("9003", "HUS0000560002", "TA2901", 2000.0),
        ("9004", "HUS0000560002", "SO3601", 300.0),
        ("9005", "HUS0000560003", "CL0101", 700.0),
        ("9006", "HUS0000560003", "TA2901", 400.0),
    ]:
        conceptos[oid] = ConceptoGlosaRecord(
            glosa_id=libros[fac].id,
            factura=fac,
            codigo_glosa=codigo,
            oid_dgh=oid,
            valor_objetado=valor,
            dictamen_html=ESCRITO_DE_LA_AUDITORA if oid == "9004" else None,
        )
    base.add_all(conceptos.values())
    base.commit()
    return libros, conceptos


def test_la_bandeja_recibe_la_respuesta_de_vco_concepto_por_concepto(cliente, base, tmp_path):
    from app.models.db import GlosaRecord
    from app.services import motor_vencimientos, veredicto_guardado
    from app.services.perfiles_lote import _importar

    coo = _importar("consolidar_coosalud")
    libros, conceptos = _bandeja_coosalud(base)
    pid = _subir(cliente, tmp_path).json()["id"]
    # Sin el MASIVO no hay de dónde sacar la respuesta de cada concepto (CO-25).
    sin = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/bandeja")
    assert sin.status_code == 409 and "Primero el MASIVO en VERDE" in sin.json()["detail"]
    assert _masivo(cliente, pid).json()["resultado"]["masivo"]["verde"] is True
    # Lo que haría, sin cambiar nada.
    plan = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/bandeja").json()
    assert {k: plan[k] for k in ("conceptos", "en_la_bandeja", "a_escribir", "ya_escritos")} == {
        "conceptos": 6,
        "en_la_bandeja": 6,
        "a_escribir": 4,
        "ya_escritos": 1,
    }
    assert plan["para_las_medicas"] == 1 and plan["completas"] == 2 and plan["a_radicar"] == 0
    base.refresh(conceptos["9001"])
    assert conceptos["9001"].dictamen_html is None
    # Se anota.
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja")
    assert r.status_code == 201, r.text
    hecho = r.json()["resultado"]["anotar_bandeja"]["hecho"]
    assert hecho["escritos"] == 4 and hecho["radicadas"] == 0
    for c in conceptos.values():
        base.refresh(c)
    # La extemporánea lleva el texto y el código de VCO (RE9502), por el camino de la
    # bandeja: la glosa que contesta el concepto, oculta, con su veredicto LISTO.
    assert coo.OBS_EXTEMPORANEA[:40] in conceptos["9001"].dictamen_html
    copia = (
        base.query(GlosaRecord)
        .filter(GlosaRecord.responde_concepto_id == conceptos["9001"].id)
        .one()
    )
    assert copia.estado == "DUPLICADA_OCULTA" and copia.codigo_respuesta == "RE9502"
    assert copia.modelo_ia == paquete_coosalud.MODELO_VCO and copia.valor_aceptado == 0
    leido = veredicto_guardado.leer(copia)
    assert leido["estado"] == veredicto_guardado.LISTO and leido["origen"] == "VCO_PAQUETE"
    copia3 = (
        base.query(GlosaRecord)
        .filter(GlosaRecord.responde_concepto_id == conceptos["9003"].id)
        .one()
    )
    assert copia3.codigo_respuesta == "RE9901"
    assert coo.OBS_POR_TIPO["TARIFAS"][:40] in conceptos["9003"].dictamen_html
    # Lo escrito a mano no se toca, y la calidad a tiempo queda para las médicas.
    assert conceptos["9004"].dictamen_html == ESCRITO_DE_LA_AUDITORA
    assert conceptos["9005"].dictamen_html is None
    # La glosa del libro queda RESPONDIDA cuando todos sus conceptos tienen respuesta.
    for libro in libros.values():
        base.refresh(libro)
    assert libros["HUS0000560001"].estado == "RESPONDIDA"
    assert libros["HUS0000560001"].veredicto_radicar == veredicto_guardado.LISTO
    assert libros["HUS0000560002"].estado == "RESPONDIDA"
    assert libros["HUS0000560003"].estado == "RADICADA"  # le falta la calidad a tiempo
    # Sin el GI no se radica: siguen en el reloj de Vencimientos.
    assert all(motor_vencimientos.esta_en_juego(libro) for libro in libros.values())
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert any(
        "4 concepto(s) con el código y el texto de VCO" in e["detalle"] for e in d["historial"]
    )
    assert r.json()["resultado"]["anotar_bandeja"]["hecho"]["estado"] == "LISTO"
    # Otra vez: no hay nada que anotar, y no repite nada.
    otra = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja")
    assert otra.status_code == 409 and "No hay nada que anotar" in otra.json()["detail"]
    assert (
        base.query(GlosaRecord)
        .filter(GlosaRecord.responde_concepto_id == conceptos["9001"].id)
        .count()
        == 1
    )


def _gi_devuelto(cliente, pid, monkeypatch, fechas):
    """El GI pedido y lo que devuelve el robot: el control y el Excel con el GI, con la
    fecha del pantallazo de cierre de las facturas que lo tienen (CO-31)."""
    import openpyxl

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    assert (
        cliente.post(f"/entrada-unica/procesos/{pid}/paquete/gi", json={"gi": GI}).status_code
        == 201
    )
    control, con_gi = openpyxl.Workbook(), openpyxl.Workbook()
    hc = control.active
    hc.append(["FACTURA", "ESTADO", "OBSERVACION"])
    hg = con_gi.active
    hg.title = "INICIAL"
    hg.append(paquete_coosalud.COLS_GI)
    for fac in ("HUS0000560001", "HUS0000560002", "HUS0000560003"):
        hc.append([fac, "CON EVIDENCIA" if fac in fechas else "SIN EVIDENCIA", None])
        fila = dict.fromkeys(paquete_coosalud.COLS_GI)
        fila.update(
            {
                "NUMERO DE FACTURA": fac,
                "CONSECUTIVO GI": GI,
                "FECHA NOTIFICACION ENTIDAD": fechas.get(fac),
            }
        )
        hg.append([fila[c] for c in paquete_coosalud.COLS_GI])
    archivos = {}
    for nombre, wb in (("control", control), ("excel", con_gi)):
        b = io.BytesIO()
        wb.save(b)
        archivos[nombre] = (f"{nombre}.xlsx", b.getvalue(), XLSX)
    r = cliente.post(
        f"/entrada-unica/agente/procesos/{pid}/gi",
        headers={"X-Agente-Token": TOKEN},
        files=archivos,
        data={"gi": GI, "carpeta": rf"D:\USUARIO CARTERA\Documents\{GI}", "pdf": ""},
    )
    assert r.status_code == 200, r.text


def test_con_el_gi_y_el_pantallazo_de_cierre_la_glosa_queda_radicada(
    cliente, base, tmp_path, monkeypatch
):
    from datetime import date

    from app.services import motor_vencimientos

    libros, _conceptos = _bandeja_coosalud(base)
    pid = _subir(cliente, tmp_path).json()["id"]
    _masivo(cliente, pid)
    assert cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja").status_code == 201
    # Llega el GI: la HUS560001 tiene pantallazo de cierre; la HUS560002 no.
    _gi_devuelto(cliente, pid, monkeypatch, {"HUS0000560001": datetime(2026, 12, 5)})
    plan = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/bandeja").json()
    assert plan["gi"] == GI and plan["a_escribir"] == 0
    assert plan["a_radicar"] == 1 and plan["sin_cierre"] == ["HUS0000560002"]
    r = cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja")
    assert r.status_code == 201, r.text
    assert r.json()["resultado"]["anotar_bandeja"]["hecho"]["radicadas"] == 1
    for libro in libros.values():
        base.refresh(libro)
    radicada = libros["HUS0000560001"]
    assert radicada.workflow_state == "RADICADA_EN_EPS" and radicada.numero_radicado == GI
    assert radicada.radicado_en.date() == date(2026, 12, 5)
    assert f"paquete {_proceso_codigo(base, pid)}" in radicada.radicado_observacion
    assert not motor_vencimientos.esta_en_juego(radicada)
    # Sin pantallazo de cierre no se inventa la fecha: sigue respondida, en el reloj.
    assert libros["HUS0000560002"].workflow_state != "RADICADA_EN_EPS"
    assert motor_vencimientos.esta_en_juego(libros["HUS0000560002"])
    assert libros["HUS0000560003"].workflow_state != "RADICADA_EN_EPS"
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    assert any(f"1 glosa(s) radicada(s) con el {GI}" in e["detalle"] for e in d["historial"])


def _proceso_codigo(base, pid):
    from app.models.db import ProcesoEntradaRecord

    return base.get(ProcesoEntradaRecord, pid).codigo


def test_una_glosa_ya_decidida_no_se_toca(cliente, base, tmp_path):
    libros, conceptos = _bandeja_coosalud(base)
    libros["HUS0000560001"].decision_eps = "LEVANTADA"
    base.commit()
    pid = _subir(cliente, tmp_path).json()["id"]
    _masivo(cliente, pid)
    plan = cliente.get(f"/entrada-unica/procesos/{pid}/paquete/bandeja").json()
    assert plan["cerradas"] == 2 and plan["a_escribir"] == 2
    cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja")
    base.refresh(conceptos["9001"])
    assert conceptos["9001"].dictamen_html is None


def test_si_anotar_la_bandeja_falla_no_se_borra_nada_del_paquete(
    cliente, base, tmp_path, monkeypatch
):
    """El trabajo de la bandeja no deja archivos: si falla, `_fallo` no borra nada (con la
    carpeta vacía se iría la del paquete entero, y con el prefijo vacío todos sus ZIP)."""
    from app.repositories import glosa_repository

    _bandeja_coosalud(base)
    pid = _subir(cliente, tmp_path).json()["id"]
    _masivo(cliente, pid)
    carpeta = paquete_coosalud.carpeta_del_proceso(_proceso_codigo(base, pid))
    antes = sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*") if p.is_file())
    assert "PAQUETE VCO.zip" in antes and any(a.startswith("MASIVO/") for a in antes)

    def revienta(*_a, **_k):
        raise RuntimeError("se cayó la base")

    monkeypatch.setattr(glosa_repository.GlosaRepository, "crear", revienta)
    assert cliente.post(f"/entrada-unica/procesos/{pid}/paquete/bandeja").status_code == 201
    despues = sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*") if p.is_file())
    assert despues == antes
    d = cliente.get(f"/entrada-unica/procesos/{pid}").json()
    hecho = d["resultado"]["anotar_bandeja"]["hecho"]
    assert hecho["estado"] == "ERROR" and "lo de la bandeja" in hecho["error"]
    assert any("No se anotó la bandeja" in e["detalle"] for e in d["historial"])


def test_si_el_motor_se_reinicia_mientras_anota_la_pagina_lo_dice(cliente, base, tmp_path):
    from app.models.db import ProcesoEntradaRecord

    pid = _subir(cliente, tmp_path).json()["id"]
    p = base.get(ProcesoEntradaRecord, pid)
    paquete_coosalud._cambiar_resumen(
        base, p, lambda x: x.__setitem__("bandeja_vco", {"estado": "ARMANDO", "paso": "…"})
    )
    hecho = cliente.get(f"/entrada-unica/procesos/{pid}").json()["resultado"]["anotar_bandeja"][
        "hecho"
    ]
    assert hecho["estado"] == "ERROR" and "Se cortó mientras se anotaba" in hecho["error"]
