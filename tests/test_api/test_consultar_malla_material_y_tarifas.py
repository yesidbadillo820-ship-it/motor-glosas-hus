"""La malla, el material de osteosíntesis, las tarifas y los datos del contrato.

11-11-2026, prueba y error de «6 · Consultar» (puntos 3, 4, 7 y 10).

- LA MALLA es del 28-07-2026 y la pantalla la presentaba como de hoy
  («revisada el <hoy>»). Marcaba 15 de 25 contratos como vencidos, y ocho de
  ellos habían terminado después de esa fecha: la malla no sabe si se
  prorrogaron. Y las tarjetas de «Contratos vigentes» de la otra pestaña daban
  por vigentes a ocho pagadores que la malla daba por vencidos.
- EL BUSCADOR DE MATERIAL mostraba 20 de 24 sin decirlo, y su párrafo de
  defensa decía siempre «comunicada a su entidad por correo», también a las
  entidades que no recibieron ese correo.
- LAS TARIFAS: la tabla mostraba 500 de 22.002 sin decirlo y el CSV aceptaba
  una vigencia al revés.
- Los avisos nombraban los datos como se llaman por dentro («nit_eps»,
  «fecha ISO YYYY-MM-DD», «Revise «pct»»).

30-11-2026: la malla del motor pasó a la del 18-11-2026. Las pruebas de la malla
miran el 15-01-2027 (`HOY`), 58 días después, para que haya contratos que
terminaron después de la fecha de la malla.
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ContratoRecord, TarifaContratadaRecord, UsuarioRecord
from app.services import malla_contractual as malla
from app.services import maos

HOY = date(2027, 1, 15)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _como(db_session, rol: str):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="prueba@ejemplo.test", nombre="P", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app)


@pytest.fixture
def coordinacion(db_session):
    from app.main import app

    with _como(db_session, "COORDINADOR") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def gestor(db_session):
    from app.main import app

    with _como(db_session, "AUDITOR") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def consulta(db_session):
    from app.main import app

    with _como(db_session, "VIEWER") as c:
        yield c
    app.dependency_overrides.clear()


# ─── La malla dice de cuándo es ──────────────────────────────────────────────


class TestLaMallaDiceDeCuandoEs:
    def test_trae_cuantos_dias_tiene(self):
        d = malla.estado_vigencia(HOY)
        assert d["fecha_malla"] == "2026-11-18"
        assert d["dias_de_la_malla"] == 58
        # Lo de antes sigue igual: nadie que lea esta respuesta se rompe.
        for campo in (
            "vencidos",
            "por_vencer",
            "vigentes",
            "indeterminados",
            "total",
            "evaluado_en",
        ):
            assert campo in d

    def test_separa_los_que_vencieron_despues_de_la_malla(self):
        d = malla.estado_vigencia(HOY)
        despues = [c for c in d["vencidos"] if c["vencio_despues_de_la_malla"]]
        antes = [c for c in d["vencidos"] if not c["vencio_despues_de_la_malla"]]
        assert len(d["vencidos"]) == 12 and len(despues) == 3 and len(antes) == 9
        assert d["vencidos_despues_de_la_malla"] == 3
        assert all(c["hasta"] > "2026-11-18" for c in despues)
        assert all(c["hasta"] <= "2026-11-18" for c in antes)

    def test_el_dia_de_la_malla_ninguno_habia_vencido_despues(self):
        d = malla.estado_vigencia(malla.FECHA_MALLA)
        assert d["dias_de_la_malla"] == 0
        assert d["vencidos_despues_de_la_malla"] == 0

    def test_un_contrato_sin_fecha_de_terminacion_no_vencio(self):
        sin_fecha = next(c for c in malla.MALLA if c.hasta is None)
        assert malla.vencio_despues_de_la_malla(sin_fecha) is False

    def test_la_ruta_lo_entrega(self, consulta):
        d = consulta.get("/malla").json()
        assert d["fecha_malla"] == "2026-11-18"
        # La ruta cuenta hasta hoy; el 30-11-2026 eran 12.
        assert isinstance(d["dias_de_la_malla"], int) and d["dias_de_la_malla"] >= 12
        assert all("vencio_despues_de_la_malla" in c for c in d["vencidos"])


class TestLoQueDiceLaMallaDeCadaPagador:
    def test_vigente(self):
        d = malla.lo_que_dice_de("FAMISANAR", HOY)
        assert d["estado"] == "vigente"
        assert d["numero"] == "S13103104958"
        assert d["texto"] == "rige hasta el 14-04-2027"

    def test_vencido_despues_de_la_malla_pide_confirmar(self):
        """No se dice «vencido» a secas: la malla no sabe de prórrogas firmadas
        después de su fecha. (POSITIVA terminó el 11-12-2026 y EVOLUZION el
        31-12-2026, después de la malla del 18-11.)"""
        for pagador in ("POSITIVA", "EVOLUZION"):
            d = malla.lo_que_dice_de(pagador, HOY)
            assert d["estado"] == "por_confirmar", (pagador, d)
            assert "después de la fecha de la malla" in d["texto"]
            assert "confirme con Contratación si hubo prórroga" in d["texto"]

    def test_vencido_desde_antes_de_la_malla_si_se_dice(self):
        for pagador, dia in (
            ("DISPENSARIO MEDICO", "30-07-2026"),
            ("SUMIMEDICAL", "31-07-2026"),
            ("AURORA", "31-08-2026"),
        ):
            d = malla.lo_que_dice_de(pagador, HOY)
            assert d["estado"] == "vencido", (pagador, d)
            assert d["texto"] == f"venció el {dia}"

    def test_con_dos_contratos_manda_el_que_rige(self):
        """La Policía tiene dos contratos generales: el 068-5-200004-26 terminó el
        15-08-2026 y el 068-5-200226-26 rige desde el 13-11-2026. La tarjeta dice
        cuál, con su número."""
        d = malla.lo_que_dice_de("POLICIA NACIONAL", HOY)
        assert d["estado"] == "vigente" and d["numero"] == "068-5-200226-26"

    def test_el_que_no_esta_lo_dice(self):
        d = malla.lo_que_dice_de("EPS QUE NO EXISTE", HOY)
        assert d == {
            "estado": "no_esta",
            "numero": "",
            "hasta": None,
            "texto": "no aparece en la malla",
        }
        assert malla.lo_que_dice_de("", HOY)["estado"] == "no_esta"
        assert malla.lo_que_dice_de("OTRA / SIN DEFINIR", HOY)["estado"] == "no_esta"

    def test_antes_de_que_empiece(self):
        d = malla.lo_que_dice_de("FAMISANAR", date(2020, 1, 1))
        assert d["estado"] == "no_empieza" and d["texto"].startswith("empieza el ")

    def test_las_fechas_van_dia_mes_ano(self):
        for pagador in malla.pagadores():
            texto = malla.lo_que_dice_de(pagador, HOY)["texto"]
            assert "2026-" not in texto and "2027-" not in texto and "2025-" not in texto, texto

    def test_las_tarjetas_de_contratos_lo_traen(self, coordinacion, db_session):
        db_session.add_all(
            [
                ContratoRecord(eps="FAMISANAR", detalles="Contrato de prueba"),
                ContratoRecord(eps="NUEVA EPS", detalles="Contrato de prueba"),
                ContratoRecord(eps="AURORA", detalles="Contrato de prueba"),
                ContratoRecord(eps="EPS FICTICIA UNO", detalles="No está en la malla"),
            ]
        )
        db_session.commit()
        por_eps = {c["eps"]: c for c in coordinacion.get("/contratos/").json()}
        assert por_eps["FAMISANAR"]["malla"]["estado"] == "vigente"
        # Con la malla del 18-11-2026, NUEVA EPS va hasta el 31-03-2027 y AURORA
        # terminó el 31-08-2026, antes de la fecha de la malla.
        assert por_eps["NUEVA EPS"]["malla"]["estado"] == "vigente"
        assert por_eps["AURORA"]["malla"]["estado"] == "vencido"
        assert por_eps["EPS FICTICIA UNO"]["malla"]["estado"] == "no_esta"
        # Lo de antes sigue: quien solo lee eps y detalles no se entera.
        assert por_eps["FAMISANAR"]["detalles"] == "Contrato de prueba"


class TestQueContratoRegiaEseDia:
    def test_contesta_con_el_contrato_de_ese_dia(self, consulta):
        d = consulta.get(
            "/malla/vigente", params={"pagador": "FAMISANAR", "fecha": "2026-05-20"}
        ).json()
        assert d["hay_contrato"] is True and d["contrato"]["numero"] == "S13103104958"

    def test_si_ninguno_regia_lo_dice_con_la_fecha_bien_escrita(self, consulta):
        d = consulta.get(
            "/malla/vigente", params={"pagador": "FAMISANAR", "fecha": "2026-03-20"}
        ).json()
        assert d["hay_contrato"] is False
        assert d["mensaje"] == "Según la malla, ningún contrato de «FAMISANAR» regía el 20-03-2026."

    def test_un_pagador_que_no_esta(self, consulta):
        d = consulta.get(
            "/malla/vigente", params={"pagador": "EPS INVENTADA", "fecha": "2026-03-20"}
        ).json()
        assert d["hay_contrato"] is False and "no aparece en la malla" in d["mensaje"]

    def test_una_fecha_mal_escrita(self, consulta):
        r = consulta.get("/malla/vigente", params={"pagador": "FAMISANAR", "fecha": "20/03/2026"})
        assert r.status_code == 400


# ─── El material de osteosíntesis ────────────────────────────────────────────


class TestElBuscadorDeMaterialCuentaBien:
    def test_dice_cuantos_hay_aunque_muestre_veinte(self, gestor):
        d = gestor.get("/maos/buscar", params={"q": "tornillo cortical 3.5"}).json()
        assert d["encontrado"] is True and d["por"] == "descripcion"
        assert d["total"] == 24 and len(d["resultados"]) == 20

    def test_se_pueden_ver_todos(self, gestor):
        d = gestor.get("/maos/buscar", params={"q": "tornillo cortical 3.5", "limite": 2000}).json()
        assert d["total"] == len(d["resultados"]) == 24
        precios = [x["precio"] for x in d["resultados"]]
        assert precios == sorted(precios)

    def test_cada_resultado_trae_el_juego(self, gestor):
        """La misma descripción sale 16 veces, de $ 38.800 a $ 226.100: lo que
        cambia es el juego, y la tabla no lo mostraba."""
        d = gestor.get(
            "/maos/buscar", params={"q": "tornillo cortical autoperforante de 3.5", "limite": 2000}
        ).json()
        iguales = [
            x
            for x in d["resultados"]
            if x["descripcion"] == "TORNILLO CORTICAL AUTOPERFORANTE DE 3.5 MM"
        ]
        assert len(iguales) == 16
        assert (
            min(x["precio"] for x in iguales) == 38800
            and max(x["precio"] for x in iguales) == 226100
        )
        assert all(x["seccion"] and x["grupo"] for x in iguales)
        assert len({(x["seccion"], x["precio"]) for x in iguales}) > 1

    def test_el_servicio_viejo_sigue_cortando_en_veinte(self):
        assert len(maos.buscar_por_texto("tornillo cortical 3.5")) == 20
        assert len(maos.coincidencias_por_texto("tornillo cortical 3.5")) == 24
        assert maos.coincidencias_por_texto("") == [] and maos.coincidencias_por_texto("ab") == []

    def test_sin_coincidencias_lo_dice_de_usted(self, gestor):
        d = gestor.get("/maos/buscar", params={"q": "zzzz inexistente"}).json()
        assert d["encontrado"] is False and d["total"] == 0
        assert "Pruebe con menos palabras" in d["mensaje"] and "Probá" not in d["mensaje"]

    def test_una_sola_letra_no_es_sin_resultados(self, gestor):
        """La pantalla decía «Sin resultados.» cuando el motor contestaba un
        error: parecía que el material no estaba en el anexo."""
        r = gestor.get("/maos/buscar", params={"q": "a"})
        assert r.status_code == 422
        assert isinstance(r.json()["detail"], str) and "Lo que se busca" in r.json()["detail"]


class TestElParrafoDependeDeLaEntidad:
    FRASE = "FUERON COMUNICADOS A SU ENTIDAD"

    def test_a_una_destinataria_del_correo_se_le_dice(self, gestor):
        d = gestor.get("/maos/defensa/FMO00482", params={"eps": "NUEVA EPS"}).json()
        assert d["comunicada"] is True and d["por_que_no"] == ""
        assert self.FRASE in d["defensa"] and d["entidad"] == "NUEVA EPS"
        assert d["fecha_del_correo"] == "10 de marzo de 2026"

    def test_a_la_que_no_lo_recibio_no_se_le_dice(self, gestor):
        for entidad in ("COOSALUD", "PPL", "SALUD MIA", "MUTUAL SER"):
            d = gestor.get("/maos/defensa/FMO00482", params={"eps": entidad}).json()
            assert d["comunicada"] is False and d["por_que_no"] == "no_es_destinataria", entidad
            assert self.FRASE not in d["defensa"]
            assert "SE SOLICITA EL LEVANTAMIENTO TOTAL" in d["defensa"]

    def test_sin_entidad_no_se_afirma(self, gestor):
        d = gestor.get("/maos/defensa/FMO00482").json()
        assert d["comunicada"] is False and d["por_que_no"] == "sin_entidad"
        assert self.FRASE not in d["defensa"]

    def test_con_una_fecha_de_la_resolucion_anterior_tampoco(self, gestor):
        """El correo llevó la Res. 100 de 2026: no prueba nada de la 194."""
        d = gestor.get(
            "/maos/defensa/FMO01702", params={"eps": "NUEVA EPS", "fecha": "2026-01-15"}
        ).json()
        assert d["comunicada"] is False and d["por_que_no"] == "otra_resolucion"
        assert self.FRASE not in d["defensa"]

    def test_la_busqueda_por_codigo_usa_la_misma_regla(self, gestor):
        con = gestor.get("/maos/buscar", params={"q": "FMO00482", "eps": "COMPENSAR"}).json()
        sin = gestor.get("/maos/buscar", params={"q": "FMO00482", "eps": "COOSALUD"}).json()
        assert con["por"] == sin["por"] == "codigo" and con["total"] == 1
        assert self.FRASE in con["defensa"] and self.FRASE not in sin["defensa"]

    def test_el_escrito_de_la_glosa_no_cambio(self):
        """`defensa_para` sin entidad es lo que usan otros (no esta pantalla)."""
        assert self.FRASE in maos.defensa_para("FMO00482")
        assert self.FRASE not in maos.defensa_para("FMO00482", eps="COOSALUD")

    def test_un_codigo_que_no_esta_lo_dice_de_usted(self, gestor):
        r = gestor.get("/maos/defensa/FMO99999", params={"eps": "NUEVA EPS"})
        assert r.status_code == 404
        assert "Verifique el código" in r.json()["detail"] and "Verificá" not in r.json()["detail"]


# ─── Las tarifas a mano ──────────────────────────────────────────────────────


def _csv(cliente, texto: str, **params):
    return cliente.post(
        "/tarifas-contratadas/import-csv",
        params=params,
        files={"archivo": ("tarifas.csv", texto.encode("utf-8"), "text/csv")},
    )


class TestLaTablaDiceCuantasHay:
    def test_el_encabezado_lleva_el_total(self, coordinacion, db_session):
        db_session.add_all(
            [
                TarifaContratadaRecord(
                    eps="EPS FICTICIA", codigo_cups=f"9{i:05d}", valor_pactado=1000 + i, activa=1
                )
                for i in range(30)
            ]
            + [
                TarifaContratadaRecord(
                    eps="OTRA FICTICIA", codigo_cups="890201", valor_pactado=5, activa=1
                )
            ]
        )
        db_session.commit()
        r = coordinacion.get("/tarifas-contratadas", params={"limite": 10})
        assert len(r.json()) == 10
        assert r.headers["X-Total-Count"] == "31"
        r = coordinacion.get("/tarifas-contratadas", params={"limite": 10, "eps": "otra"})
        assert r.headers["X-Total-Count"] == "1" and len(r.json()) == 1

    def test_sin_tarifas_el_total_es_cero(self, consulta):
        r = consulta.get("/tarifas-contratadas")
        assert r.status_code == 200 and r.json() == [] and r.headers["X-Total-Count"] == "0"

    def test_las_archivadas_no_cuentan(self, coordinacion, db_session):
        db_session.add_all(
            [
                TarifaContratadaRecord(
                    eps="EPS FICTICIA", codigo_cups="890201", valor_pactado=1, activa=1
                ),
                TarifaContratadaRecord(
                    eps="EPS FICTICIA", codigo_cups="890202", valor_pactado=1, activa=0
                ),
            ]
        )
        db_session.commit()
        assert coordinacion.get("/tarifas-contratadas").headers["X-Total-Count"] == "1"


class TestElCsvRechazaLaVigenciaAlReves:
    CSV = (
        "eps,cups,descripcion,valor,vigencia_desde,vigencia_hasta\n"
        "EPS FICTICIA,890201,CONSULTA,50000,2026-12-31,2026-01-01\n"
        "EPS FICTICIA,890202,CONTROL,40000,2026-01-01,2026-12-31\n"
        "EPS FICTICIA,890203,SIN FECHAS,30000,,\n"
    )

    def test_esa_fila_no_entra_y_las_demas_si(self, coordinacion, db_session):
        d = _csv(coordinacion, self.CSV).json()
        assert d["creadas"] == 2 and d["total_errores"] == 1
        (aviso,) = d["errores"]
        assert aviso.startswith("Fila 2: la vigencia del CUPS 890201 está al revés")
        assert "31-12-2026" in aviso and "01-01-2026" in aviso and "No se cargó" in aviso
        cargadas = {t.codigo_cups for t in db_session.query(TarifaContratadaRecord).all()}
        assert cargadas == {"890202", "890203"}

    def test_el_mismo_dia_de_inicio_y_de_fin_si_vale(self, coordinacion):
        d = _csv(
            coordinacion,
            "eps,cups,valor,vigencia_desde,vigencia_hasta\nEPS X,890201,100,2026-05-01,2026-05-01\n",
        ).json()
        assert d["creadas"] == 1 and d["total_errores"] == 0

    def test_los_avisos_van_en_palabras(self, coordinacion):
        d = _csv(coordinacion, "cups,valor\n890201,cero\n890202,100\n", eps_default="EPS X").json()
        assert d["creadas"] == 1
        assert "no es una cifra mayor que cero" in d["errores"][0]
        r = _csv(coordinacion, "codigo,precio_raro\n1,2\n")
        assert r.status_code == 400
        assert "«cups» y «valor»" in r.json()["detail"] and "[" not in r.json()["detail"]
        r = _csv(coordinacion, "cups,valor\n890201,100\n")
        assert r.status_code == 400 and "eps_default" not in r.json()["detail"]

    def test_un_csv_vacio(self, coordinacion):
        r = _csv(coordinacion, "")
        assert r.status_code == 400 and "vacío" in r.json()["detail"]

    def test_el_gestor_no_importa(self, gestor):
        assert _csv(gestor, self.CSV).status_code == 403


class TestElExcelQueNoEsExcel:
    def test_no_dice_bad_zip_file(self, coordinacion):
        r = coordinacion.post(
            "/tarifas-contratadas/import-excel",
            files={"archivo": ("tarifas.xlsx", b"esto no es un excel", "application/octet-stream")},
        )
        assert r.status_code == 400
        detalle = r.json()["detail"]
        assert "no es un Excel" in detalle and "guárdelo de nuevo" in detalle
        assert "BadZipFile" not in detalle and "zip" not in detalle.lower()

    def test_otra_extension(self, coordinacion):
        r = coordinacion.post(
            "/tarifas-contratadas/import-excel",
            files={"archivo": ("tarifas.pdf", b"%PDF", "application/pdf")},
        )
        assert r.status_code == 400 and ".xlsx" in r.json()["detail"]


# ─── Los datos del contrato, por rol ─────────────────────────────────────────


class TestQuienVeYQuienGuardaLosDatosDelContrato:
    DATOS = {"numero_contrato": "CT-FICTICIO-001", "nit_eps": "900.111.222-3"}

    def test_el_de_solo_consulta_los_lee(self, coordinacion, db_session):
        from app.main import app

        assert (
            coordinacion.put("/contratos/EPS FICTICIA UNO/metadatos", json=self.DATOS).status_code
            == 200
        )
        app.dependency_overrides.clear()
        with _como(db_session, "VIEWER") as c:
            r = c.get("/contratos/EPS FICTICIA UNO/metadatos")
            assert r.status_code == 200 and r.json()["numero_contrato"] == "CT-FICTICIO-001"
            # Pero no los cambia.
            assert (
                c.put("/contratos/EPS FICTICIA UNO/metadatos", json=self.DATOS).status_code == 403
            )

    def test_el_gestor_los_lee_y_tampoco_los_guarda(self, gestor):
        assert gestor.get("/contratos/NO HAY/metadatos").status_code == 404
        assert (
            gestor.put("/contratos/EPS FICTICIA UNO/metadatos", json=self.DATOS).status_code == 403
        )

    def test_los_avisos_nombran_la_casilla(self, coordinacion):
        r = coordinacion.put("/contratos/EPS X/metadatos", json={"nit_eps": "NIT 900 ABC"})
        assert r.status_code == 400 and r.json()["detail"].startswith("El «NIT EPS»")
        r = coordinacion.put("/contratos/EPS X/metadatos", json={"fecha_fin": "31/12/2026"})
        assert r.status_code == 400 and "Fin de ejecución" in r.json()["detail"]
        r = coordinacion.put("/contratos/EPS X/metadatos", json={"secop_url": "ftp://secop"})
        assert r.status_code == 400 and "secop_url" not in r.json()["detail"]
        for respuesta in (r,):
            assert "ISO" not in respuesta.json()["detail"]


# ─── Los avisos de un dato fuera de rango ────────────────────────────────────


class TestUnDatoFueraDeRango:
    def test_dice_la_casilla_y_el_tope(self):
        from app.core.errores_para_el_auditor import texto_de_validacion

        alto = texto_de_validacion(
            [{"type": "less_than_equal", "loc": ("query", "pct"), "ctx": {"le": 300}}]
        )
        assert alto == "«% contractual» es muy alto: lo máximo es 300."
        bajo = texto_de_validacion(
            [{"type": "greater_than_equal", "loc": ("query", "pct"), "ctx": {"ge": -100}}]
        )
        assert bajo == "«% contractual» es muy bajo: lo mínimo es -100."
        assert "Revise" not in alto + bajo

    def test_lo_que_no_se_reconoce_sigue_saliendo_como_antes(self):
        from app.core.errores_para_el_auditor import texto_de_validacion

        assert (
            texto_de_validacion([{"type": "cosa_rara", "loc": ("body", "otro_dato")}])
            == "Revise «otro dato»."
        )
        assert "Falta el dato" in texto_de_validacion([{"type": "missing", "loc": ("body", "eps")}])

    def test_el_liquidador_ya_no_contesta_revise_pct(self, gestor):
        r = gestor.get("/tarifa-liquidador/buscar", params={"q": "890201", "pct": 5000})
        assert r.status_code == 422
        assert r.json()["detail"] == "«% contractual» es muy alto: lo máximo es 200."
        r = gestor.get("/tarifa-liquidador/buscar", params={"q": "890201", "pct": -500})
        assert "«% contractual» es muy bajo" in r.json()["detail"]
