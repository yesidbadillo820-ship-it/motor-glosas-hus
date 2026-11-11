"""Lo que salió en la prueba en vivo de Pre-auditoría (10-11-2026).

Yesid: «dale, arregle los nueve». En la copia de prueba, con los dos reportes
del DGH ficticios y después con volumen
(`bitacora/2026-11-10_1724_prueba-y-error-de-pre-auditoria.md`):

1. La caja 2 («Formato Facturación Electrónica») recibía el reporte de
   Radicación de Cuentas: todas sus facturas quedaban «con factura
   electrónica» y se apagaba la regla de que sin ella solo se devuelve.
4. Un oficio que se quedó sin facturas salía COMPLETADO en la pestaña y
   VENCIDO en las estadísticas y en las tarjetas de arriba.
5. El semáforo de los 3 días hábiles no contaba los festivos (PA-02).
6. Para mostrar 20 oficios el motor armaba la ficha de todos.
9. Menores: la fecha de recibido futura, el aviso de «no se puede revertir»
   que no decía cómo, el «(id 1)».

Lo de la pantalla (2, 3, 6, 7 y 8) está en
tests/test_frontend/test_lo_que_salio_en_la_prueba_de_preauditoria.py, y lo
del Excel y el PDF, en
tests/test_services/test_lo_que_salio_en_la_prueba_de_preauditoria_excel.py.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import event

from app.core.tz import TZ_BOGOTA
from app.models.db import (
    DgReportRecord,
    FacturaPreauditoriaRecord,
    OficioRecepcionRecord,
    UsuarioRecord,
)
from app.services import preauditoria_service as svc
from tests.test_api import test_preauditoria as _base
from tests.test_api.test_preauditoria import (
    DG_HEADERS,
    ENV,
    F1,
    F2,
    F3,
    RAD_HEADERS,
    _actuar_como_admin,
    _crear_oficio,
    _devolver,
    _escribir,
    _excel,
    _factura_id,
    _rad_fila,
    _radicar,
    _subir_dgreport,
    _subir_radicacion,
)

# Los fixtures del arnés de Pre-auditoría (la base en memoria, el gestor y el cliente).
db_session = _base.db_session
usuario = _base.usuario
client = _base.client


def _subir_en_la_caja_2(client, encabezados, filas, nombre="DGReport (3).xlsx"):
    return client.post(
        "/preauditoria/fuentes/dgreport",
        files={"archivo": (nombre, _excel(encabezados, filas), "application/xlsx")},
    )


def _correo_fe(client) -> dict:
    items = client.get("/preauditoria/consolidado").json()["items"]
    return {i["factura"]: i["correo_fe"] for i in items}


# ------------------------------------------------------------------
# 1 · La caja 2 solo recibe el Formato Facturación Electrónica
# ------------------------------------------------------------------


class TestLaCaja2SoloRecibeElFormatoFE:
    def _con_un_oficio(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 99000)])
        _subir_dgreport(client, [F1])  # solo F1 tiene factura electrónica
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        assert _correo_fe(client) == {F1: "SI", F2: "NO"}

    def test_el_reporte_de_radicacion_no_entra_y_dice_cual_es(self, client, db_session):
        self._con_un_oficio(client)
        r = _subir_en_la_caja_2(
            client, RAD_HEADERS, [_rad_fila(ENV, F1, 250700), _rad_fila(ENV, F2, 99000)]
        )
        assert r.status_code == 422, r.text
        aviso = r.json()["detail"]
        assert "Ese archivo es el reporte de Radicación de Cuentas: va en la caja 1" in aviso
        assert "No se cambió nada" in aviso
        # Y de verdad no cambió nada: la que no tenía factura electrónica sigue sin ella.
        assert _correo_fe(client) == {F1: "SI", F2: "NO"}
        assert db_session.query(DgReportRecord).count() == 1

    def test_por_eso_la_que_no_tiene_factura_electronica_sigue_sin_poder_radicarse(self, client):
        self._con_un_oficio(client)
        _subir_en_la_caja_2(client, RAD_HEADERS, [_rad_fila(ENV, F2, 99000)])
        r = _radicar(client, _factura_id(client, F2))
        assert r.status_code == 409
        assert "solo puede devolverse" in r.json()["detail"]

    def test_un_excel_que_solo_trae_la_columna_de_la_factura_tampoco(self, client, db_session):
        r = _subir_en_la_caja_2(client, ["FACTURA", "OBSERVACION"], [[F1, "x"], [F2, "y"]])
        assert r.status_code == 422, r.text
        aviso = r.json()["detail"]
        assert "no es el Formato Facturación Electrónica" in aviso
        assert "FECHA DE ENVIO CORREO" in aviso and "CUFE" in aviso
        assert "Encabezados que trae: FACTURA, OBSERVACION" in aviso
        assert db_session.query(DgReportRecord).count() == 0

    @pytest.mark.parametrize(
        "encabezados, fila",
        [
            (DG_HEADERS, ["2026-07-10 09:00:00", F1, "CUFE1"]),
            (["FACTURA", "FECHA CORREO"], [F1, "2026-07-10"]),
            (["NUMERO DE FACTURA", "CUFE"], [F1, "CUFE1"]),
            (["NO FACTURA", "FECHA DE ENVIO FACTURA DIAN", "NUMERO FE"], [F1, "2026-07-10", "1"]),
        ],
    )
    def test_el_formato_fe_sigue_entrando_con_sus_variantes(self, client, encabezados, fila):
        r = _subir_en_la_caja_2(client, encabezados, [fila])
        assert r.status_code == 200, r.text
        assert r.json()["nuevas"] == 1

    def test_el_encabezado_puede_no_estar_en_el_primer_renglon(self):
        """Una celda suelta que diga «FACTURA» arriba no confunde al lector."""
        from io import BytesIO

        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["FACTURA"])
        ws.append(["Reporte de facturación electrónica"])
        ws.append(["NUMERO DE FACTURA", "FECHA DE ENVIO CORREO", "CUFE"])
        ws.append(["544942", "2026-07-10", "CUFE1"])
        buf = BytesIO()
        wb.save(buf)
        r = svc.parsear_excel_dgreport(buf.getvalue())
        assert [f["factura"] for f in r["facturas"]] == ["HUS0000544942"]
        assert r["facturas"][0]["numero_fe"] == "CUFE1"

    def test_la_caja_1_tampoco_recibe_el_formato_fe(self, client):
        r = client.post(
            "/preauditoria/fuentes/radicacion",
            files={
                "archivo": (
                    "DGReport.xlsx",
                    _excel(DG_HEADERS, [["2026-07-10", F1, "CUFE1"]]),
                    "application/xlsx",
                )
            },
        )
        assert r.status_code == 422
        assert "Radicación de Cuentas" in r.json()["detail"]

    def test_un_excel_cualquiera_dice_que_columnas_espera(self, client):
        r = _subir_en_la_caja_2(client, ["COLUMNA A", "COLUMNA B"], [["uno", "dos"]])
        assert r.status_code == 422
        assert "Formato Facturación Electrónica" in r.json()["detail"]
        assert "DGReport" not in r.json()["detail"], "la pantalla no la llama así"


class TestElAvisoDeLasQueFiguranSinSoporte:
    """Si el archivo equivocado ya había entrado antes del arreglo, la pestaña
    Fuentes se lo dice a coordinación: quedan sin CUFE y sin fecha de correo."""

    def _filas(self, db_session):
        ahora = datetime(2026, 11, 10, 22, 0)
        db_session.add_all(
            [
                # Entraron con un archivo que no traía ni CUFE ni fecha de correo.
                DgReportRecord(factura=F1, correo_fe="SI", fuente_archivo="DGReport (3).xlsx",
                               importado_por="KAREN", importado_en=ahora, actualizado_en=ahora),
                DgReportRecord(factura=F2, correo_fe="SI", fuente_archivo="DGReport (3).xlsx",
                               importado_por="KAREN", importado_en=ahora, actualizado_en=ahora),
                # Del Formato F.E. de verdad: con CUFE, o por lo menos con la fecha.
                DgReportRecord(factura=F3, correo_fe="SI", numero_fe="CUFE3",
                               fuente_archivo="DGReport.xlsx", importado_por="KAREN"),
                DgReportRecord(factura="HUS0000000004", correo_fe="SI",
                               fecha_correo=datetime(2026, 7, 10), fuente_archivo="DGReport.xlsx",
                               importado_por="KAREN"),
                # Del consolidado histórico: entró así a propósito.
                DgReportRecord(factura="HUS0000000005", correo_fe="SI",
                               fuente_archivo="CONSOLIDADO_PRE_AUDITORIA_2026.xlsx",
                               importado_por=svc.MARCA_IMPORTACION_HISTORICA),
            ]
        )  # fmt: skip
        db_session.commit()

    def test_cuenta_solo_las_que_entraron_sin_cufe_y_sin_fecha(self, db_session):
        self._filas(db_session)
        d = svc.fe_sin_soporte(db_session)
        assert d["total"] == 2
        assert len(d["archivos"]) == 1
        a = d["archivos"][0]
        assert (a["archivo"], a["quien"], a["facturas"]) == ("DGReport (3).xlsx", "KAREN", 2)
        assert a["cuando"] is not None

    def test_sin_ninguna_no_dice_nada(self, db_session):
        assert svc.fe_sin_soporte(db_session) == {"total": 0, "archivos": []}

    def test_la_marca_es_la_del_importador_del_consolidado_historico(self):
        import importlib.util
        from pathlib import Path

        ruta = (
            Path(__file__).resolve().parents[2] / "tools" / "preauditoria_importar_consolidado.py"
        )
        spec = importlib.util.spec_from_file_location("importador_historico", ruta)
        importador = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(importador)
        assert importador.MARCA_IMPORT == svc.MARCA_IMPORTACION_HISTORICA

    def test_a_coordinacion_le_llega_y_al_gestor_no(self, client, db_session):
        self._filas(db_session)
        gestor = client.get("/preauditoria/fuentes/resumen").json()
        assert gestor["dgreport_sin_soporte"] == 0
        assert gestor["dgreport_sin_soporte_archivos"] == []
        _actuar_como_admin(db_session)
        admin = client.get("/preauditoria/fuentes/resumen").json()
        assert admin["dgreport_sin_soporte"] == 2
        archivo = admin["dgreport_sin_soporte_archivos"][0]
        assert archivo["archivo"] == "DGReport (3).xlsx" and archivo["facturas"] == 2
        # La hora sale en la de Colombia: las 10:00 p. m. UTC son las 5:00 p. m.
        assert archivo["cuando"].startswith("2026-11-10T17:00:00")


# ------------------------------------------------------------------
# 5 · El semáforo cuenta los festivos (PA-02)
# ------------------------------------------------------------------


class TestElSemaforoCuentaLosFestivos:
    def test_el_caso_de_la_prueba_el_festivo_del_2_de_noviembre(self):
        viernes = datetime(2026, 10, 30, 8, 0, tzinfo=TZ_BOGOTA)
        # Martes 3, miércoles 4 y jueves 5: el lunes 2 es festivo.
        s = svc.calcular_semaforo(viernes, hoy=date(2026, 11, 5))
        assert s["fecha_limite"] == "2026-11-05"
        assert s["estado"] == "ROJO", "el jueves 5 es su tercer día hábil, no está vencido"
        assert svc.calcular_semaforo(viernes, hoy=date(2026, 11, 6))["estado"] == "VENCIDO"

    def test_el_que_viene_el_festivo_del_16_de_noviembre(self):
        jueves = datetime(2026, 11, 12, 9, 0, tzinfo=TZ_BOGOTA)
        assert svc.calcular_semaforo(jueves, hoy=date(2026, 11, 12))["fecha_limite"] == "2026-11-18"

    def test_la_semana_santa(self):
        miercoles = datetime(2026, 4, 1, 9, 0, tzinfo=TZ_BOGOTA)
        # Jueves 2 y viernes 3 son santos: lunes 6, martes 7 y miércoles 8.
        assert (
            svc.calcular_semaforo(miercoles, hoy=date(2026, 4, 1))["fecha_limite"] == "2026-04-08"
        )

    def test_los_dias_que_quedan_tampoco_cuentan_el_festivo(self):
        jueves = datetime(2026, 11, 12, 9, 0, tzinfo=TZ_BOGOTA)
        # El viernes 13 quedan: viernes 13, martes 17 y miércoles 18.
        s = svc.calcular_semaforo(jueves, hoy=date(2026, 11, 13))
        assert s["dias_habiles_restantes"] == 3 and s["estado"] == "VERDE"
        # El lunes 16 (festivo) quedan martes y miércoles.
        s = svc.calcular_semaforo(jueves, hoy=date(2026, 11, 16))
        assert s["dias_habiles_restantes"] == 2 and s["estado"] == "AMARILLO"

    @pytest.mark.parametrize("anio", [1900, 1983, 2201])
    def test_un_anio_mal_digitado_no_tumba_la_lista(self, anio):
        """El calendario de festivos solo aplica de 1984 a 2200."""
        s = svc.calcular_semaforo(datetime(anio, 3, 2, 8, 0), hoy=date(2026, 11, 10))
        assert s["estado"] in {"VENCIDO", "VERDE"}


# ------------------------------------------------------------------
# 4 · Una sola regla de COMPLETADO   ·   6 · la lista lee solo su página
# ------------------------------------------------------------------


def _hoy_bogota() -> date:
    return datetime.now(TZ_BOGOTA).date()


def _todos_los_oficios(client, **filtro) -> list[dict]:
    salida, pagina = [], 1
    while True:
        d = client.get(
            "/preauditoria/oficios", params={"page": pagina, "per_page": 100, **filtro}
        ).json()
        salida += d["items"]
        if len(salida) >= d["total"] or not d["items"]:
            return salida
        pagina += 1


@pytest.fixture
def cinco_oficios(client):
    """Uno de cada clase:

    - A: se quedó sin facturas, porque las dos se devolvieron y volvieron a
      entrar en B. Ya cumplió;
    - B: recibió esas dos y las tiene pendientes;
    - C: recién registrado hoy, sin envíos;
    - D: viejo y sin envíos: está vencido;
    - E: todo auditado.
    """
    _subir_radicacion(
        client,
        [
            _rad_fila(ENV, F1, 250700),
            _rad_fila(ENV, F2, 99000),
            _rad_fila("300001", F3, 5000),
        ],
    )
    _subir_dgreport(client, [F1, F2, F3])
    a = _crear_oficio(client, radicado="FHUS-A", fecha="2026-07-20T08:30")
    _escribir(client, a["id"], ENV)
    for f in (F1, F2):
        assert _devolver(client, _factura_id(client, f)).status_code == 200
    assert client.post(f"/preauditoria/oficios/{a['id']}/oficio-devolucion").status_code == 200
    b = _crear_oficio(client, radicado="FHUS-B", fecha="2026-07-27T08:30")
    assert _escribir(client, b["id"], ENV).json()["reingresos"] == 2
    hoy = _hoy_bogota().isoformat()
    c = _crear_oficio(client, radicado="FHUS-C", fecha=f"{hoy}T08:30")
    d = _crear_oficio(client, radicado="FHUS-D", fecha="2026-07-21T08:30")
    e = _crear_oficio(client, radicado="FHUS-E", fecha="2026-07-22T08:30")
    _escribir(client, e["id"], "300001")
    assert _radicar(client, _factura_id(client, F3)).status_code == 200
    return {"A": a, "B": b, "C": c, "D": d, "E": e}


class TestUnaSolaReglaDeCompletado:
    ESPERADO = {
        "FHUS-A": "COMPLETADO",
        "FHUS-B": "VENCIDO",
        "FHUS-C": "VERDE",
        "FHUS-D": "VENCIDO",
        "FHUS-E": "COMPLETADO",
    }

    def test_la_lista_dice_lo_esperado(self, client, cinco_oficios):
        lista = {o["numero_radicado"]: o["semaforo"]["estado"] for o in _todos_los_oficios(client)}
        assert lista == self.ESPERADO

    def test_las_estadisticas_cuentan_lo_mismo_que_la_lista(self, client, cinco_oficios):
        """En la prueba, el oficio que se quedó sin facturas salía COMPLETADO en
        la pestaña y VENCIDO en las estadísticas y en las tarjetas de arriba."""
        semaforo = client.get("/preauditoria/estadisticas").json()["semaforo_oficios"]
        assert semaforo == {"VERDE": 1, "AMARILLO": 0, "ROJO": 0, "VENCIDO": 2, "COMPLETADO": 2}

    @pytest.mark.parametrize("estado", ["VERDE", "AMARILLO", "ROJO", "VENCIDO", "COMPLETADO"])
    def test_el_filtro_trae_los_mismos_que_la_lista_marca_asi(self, client, cinco_oficios, estado):
        del_filtro = {o["numero_radicado"] for o in _todos_los_oficios(client, estado=estado)}
        assert del_filtro == {r for r, e in self.ESPERADO.items() if e == estado}
        for o in _todos_los_oficios(client, estado=estado):
            assert o["semaforo"]["estado"] == estado

    def test_la_ficha_del_oficio_dice_lo_mismo(self, client, cinco_oficios):
        for letra, o in cinco_oficios.items():
            ficha = client.get(f"/preauditoria/oficios/{o['id']}").json()
            assert ficha["semaforo"]["estado"] == self.ESPERADO[f"FHUS-{letra}"]

    def test_la_regla_sola(self):
        assert svc.oficio_completado(total=3, pendientes=0, tuvo=False)
        assert not svc.oficio_completado(total=3, pendientes=1, tuvo=False)
        assert svc.oficio_completado(total=0, pendientes=0, tuvo=True), "ya cumplió con todas"
        assert not svc.oficio_completado(total=0, pendientes=0, tuvo=False), "recién registrado"


class _Contador:
    """Cuenta las consultas que el motor le hace a la base."""

    def __init__(self, db_session):
        self.motor = db_session.get_bind()
        self.n = 0

    def _una_mas(self, *_):
        self.n += 1

    def __enter__(self):
        event.listen(self.motor, "before_cursor_execute", self._una_mas)
        return self

    def __exit__(self, *_):
        event.remove(self.motor, "before_cursor_execute", self._una_mas)


def _sembrar_oficios(db_session, cuantos: int, desde: int = 0) -> None:
    for k in range(desde, desde + cuantos):
        o = OficioRecepcionRecord(
            numero_radicado=f"FHUS-V{k:04d}",
            fecha_recibido=datetime(2026, 7, 1, 13, 0) + timedelta(days=k % 20),
            creado_por="GESTOR",
        )
        db_session.add(o)
        db_session.flush()
        db_session.add(
            FacturaPreauditoriaRecord(
                factura=f"HUS{9000000 + k:010d}",
                envio_actual=f"7{k:05d}",
                oficio_actual_id=o.id,
                oficio_fhus=o.numero_radicado,
                estado="RADICADA" if k % 3 else "NUEVA",
                resultado_actual="RADICAR" if k % 3 else "PENDIENTE",
                ronda_actual=1,
                num_subsanacion=0,
                num_devoluciones=0,
                pendiente_subsanacion=0,
            )
        )
    db_session.commit()


class TestLaListaDeOficiosLeeSoloSuPagina:
    """Con 1.500 oficios la lista tardaba 1,7 s: para mostrar 20 armaba la
    ficha de todos, y la pantalla la pide después de cada factura auditada."""

    def _consultas(self, client, db_session, **params) -> int:
        with _Contador(db_session) as c:
            r = client.get("/preauditoria/oficios", params={"per_page": 5, **params})
            assert r.status_code == 200, r.text
        return c.n

    def test_las_consultas_no_crecen_con_el_numero_de_oficios(self, client, db_session):
        _sembrar_oficios(db_session, 12)
        con_12 = self._consultas(client, db_session)
        con_12_filtrando = self._consultas(client, db_session, estado="COMPLETADO")
        _sembrar_oficios(db_session, 48, desde=12)
        assert self._consultas(client, db_session) == con_12
        assert self._consultas(client, db_session, estado="COMPLETADO") == con_12_filtrando

    def test_las_estadisticas_tampoco(self, client, db_session):
        _sembrar_oficios(db_session, 12)
        with _Contador(db_session) as antes:
            client.get("/preauditoria/estadisticas")
        _sembrar_oficios(db_session, 48, desde=12)
        with _Contador(db_session) as despues:
            client.get("/preauditoria/estadisticas")
        assert despues.n == antes.n
        assert despues.n <= 6

    def test_pagina_igual_que_antes_el_mas_reciente_primero(self, client, db_session):
        _sembrar_oficios(db_session, 23)
        todos = _todos_los_oficios(client)
        assert len(todos) == 23
        fechas = [o["fecha_recibido"] for o in todos]
        assert fechas == sorted(fechas, reverse=True)
        # Con la misma fecha, el último que se registró va primero.
        misma_fecha = [o["id"] for o in todos if o["fecha_recibido"] == fechas[0]]
        assert misma_fecha == sorted(misma_fecha, reverse=True)
        # Las páginas no repiten ni se saltan ninguno.
        de_a_cinco = []
        for pagina in range(1, 6):
            d = client.get("/preauditoria/oficios", params={"page": pagina, "per_page": 5}).json()
            assert d["total"] == 23 and d["page"] == pagina and d["per_page"] == 5
            de_a_cinco += [o["id"] for o in d["items"]]
        assert de_a_cinco == [o["id"] for o in todos]

    def test_el_filtro_por_semaforo_tambien_pagina(self, client, db_session):
        _sembrar_oficios(db_session, 23)
        completos = _todos_los_oficios(client, estado="COMPLETADO")
        assert len(completos) == 15  # los que no son múltiplo de 3
        d = client.get(
            "/preauditoria/oficios", params={"estado": "completado", "page": 2, "per_page": 10}
        ).json()
        assert d["total"] == 15 and len(d["items"]) == 5
        assert [o["id"] for o in d["items"]] == [o["id"] for o in completos[10:]]

    def test_buscar_por_radicado_sigue_igual(self, client, db_session):
        _sembrar_oficios(db_session, 23)
        d = client.get("/preauditoria/oficios", params={"q": "v0007"}).json()
        assert [o["numero_radicado"] for o in d["items"]] == ["FHUS-V0007"]
        assert client.get("/preauditoria/oficios", params={"q": "no existe"}).json()["total"] == 0


class TestLasEstadisticasDanLasMismasCifras:
    def test_el_recorrido_completo(self, client, cinco_oficios):
        d = client.get("/preauditoria/estadisticas").json()
        assert (d["total_facturas"], d["auditadas"], d["pendientes"]) == (3, 1, 2)
        assert (d["radicar"], d["devueltas"], d["subsanadas"]) == (1, 0, 0)
        assert d["valor_total"] == 250700 + 99000 + 5000
        assert d["tasa_devolucion"] == 0
        assert d["por_auditor"] == [
            {"auditor": "CLAUDIA", "auditadas": 1, "radicar": 1, "devueltas": 0, "valor": 5000.0}
        ]
        assert d["por_entidad"] == [
            {
                "entidad": "AXA COLPATRIA",
                "facturas": 3,
                "radicar": 1,
                "devueltas": 0,
                "pendientes": 2,
                "valor": 354700.0,
            }
        ]
        assert d["reincidentes"] == [] and d["en_limite_devoluciones"] == []
        assert d["max_devoluciones"] == 3

    def test_sin_nada(self, client):
        d = client.get("/preauditoria/estadisticas").json()
        assert d["total_facturas"] == 0 and d["valor_total"] == 0 and d["tasa_devolucion"] == 0
        assert d["semaforo_oficios"] == {
            "VERDE": 0,
            "AMARILLO": 0,
            "ROJO": 0,
            "VENCIDO": 0,
            "COMPLETADO": 0,
        }

    def test_las_que_van_devueltas_dos_veces_salen_como_reincidentes(self, client, db_session):
        _sembrar_oficios(db_session, 4)
        f = db_session.query(FacturaPreauditoriaRecord).order_by(FacturaPreauditoriaRecord.id).all()
        f[0].num_devoluciones, f[0].resultado_actual = 2, "DEVUELTA"
        f[1].num_devoluciones, f[1].resultado_actual = 3, "DEVUELTA"
        db_session.commit()
        d = client.get("/preauditoria/estadisticas").json()
        assert d["reincidentes"] == [
            {"factura": f[1].factura, "veces_devuelta": 3},
            {"factura": f[0].factura, "veces_devuelta": 2},
        ]
        assert d["en_limite_devoluciones"] == [{"factura": f[1].factura, "veces_devuelta": 3}]
        assert d["devueltas"] == 2


# ------------------------------------------------------------------
# 9 · Menores
# ------------------------------------------------------------------


class TestElOficioNoSeRegistraConFechaFutura:
    def test_manana_no(self, client, db_session):
        manana = _hoy_bogota() + timedelta(days=1)
        r = client.post(
            "/preauditoria/oficios",
            json={
                "numero_radicado": "FHUS-FUTURO",
                "fecha_recibido": f"{manana.isoformat()}T09:00",
            },
        )
        assert r.status_code == 400, r.text
        assert (
            f"La fecha de recibido ({manana.strftime('%d/%m/%Y')}) es futura" in r.json()["detail"]
        )
        assert db_session.query(OficioRecepcionRecord).count() == 0

    def test_hoy_a_cualquier_hora_si(self, client):
        hoy = _hoy_bogota().isoformat()
        o = _crear_oficio(client, radicado="FHUS-HOY", fecha=f"{hoy}T23:59")
        assert o["semaforo"]["estado"] == "VERDE"

    def test_el_repetido_no_muestra_el_numero_interno(self, client):
        _crear_oficio(client, radicado="FHUS-AS-I00877-26")
        r = client.post(
            "/preauditoria/oficios",
            json={"numero_radicado": "fhus-as-i00877-26", "fecha_recibido": "2026-07-20T08:30"},
        )
        assert r.status_code == 409
        assert "El oficio FHUS-AS-I00877-26 ya está registrado" in r.json()["detail"]
        assert "(id" not in r.json()["detail"]


class TestDeshacerLaQueYaSalioEnUnOficioDeDevolucion:
    def _devuelta_con_oficio(self, client):
        _subir_radicacion(client, [_rad_fila(ENV, F1, 250700)])
        _subir_dgreport(client, [F1])
        o = _crear_oficio(client)
        _escribir(client, o["id"], ENV)
        fid = _factura_id(client, F1)
        assert _devolver(client, fid).status_code == 200
        dev = client.post(
            f"/preauditoria/oficios/{o['id']}/oficio-devolucion", json={"consecutivo": "89"}
        ).json()
        return fid, dev

    def test_al_gestor_le_dice_a_quien_pedirselo(self, client):
        fid, _dev = self._devuelta_con_oficio(client)
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 403
        assert (
            "coordinación o administración debe eliminar primero ese oficio" in r.json()["detail"]
        )

    def test_a_coordinacion_le_dice_en_cual_salio_y_como_se_deshace(self, client, db_session):
        fid, dev = self._devuelta_con_oficio(client)
        _actuar_como_admin(db_session)
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 409
        aviso = r.json()["detail"]
        assert f"ya salió en el oficio de devolución {dev['consecutivo']}" in aviso
        assert "no se puede revertir" in aviso
        assert "elimina primero ese oficio en la pestaña «Oficios de devolución»" in aviso

    def test_y_ese_camino_si_funciona(self, client, db_session):
        fid, dev = self._devuelta_con_oficio(client)
        _actuar_como_admin(db_session)
        assert client.delete(f"/preauditoria/oficios-devolucion/{dev['id']}").status_code == 200
        r = client.patch(f"/preauditoria/facturas/{fid}/auditar", json={"resultado": "PENDIENTE"})
        assert r.status_code == 200, r.text
        assert r.json()["resultado"] == "PENDIENTE"


class TestElRolQueUsanLasPruebas:
    def test_el_cliente_base_es_un_gestor(self, usuario):
        """Las pruebas de arriba cuentan con eso (lo que ve el gestor y lo que no)."""
        assert isinstance(usuario, UsuarioRecord) and usuario.rol == "AUDITOR"
