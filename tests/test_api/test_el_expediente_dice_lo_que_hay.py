"""«Expediente» busca por factura, dice lo que hay y a cada quien le muestra lo suyo.

12-11-2026 (PN-36), de la prueba y error de «Expediente»
(`bitacora/2026-11-12_1417_prueba-y-error-de-expediente.md`). Yesid: «dale,
arregle todos y siga con el siguiente botón». Lo que se vio en la copia:

- con «700» la caja abría la glosa de número interno 700 y escondía las 19
  facturas que tienen «700»; traía diez sin decir que había más;
- una glosa eliminada salía como «no existe», estando en la papelera;
- «toda la factura» sumaba varias facturas como una con un pedazo del número;
- el gestor y el de consulta veían desde qué equipo se hizo cada cosa y lo que
  costó cada llamada a la IA;
- viajaba el nombre del paciente, y con cada expediente el motor buscaba hasta
  25 soportes para una lista que la pantalla no pinta;
- la línea de tiempo salía en clave y con el correo en vez del nombre;
- sin constancia, el contrato se afirmaba «vigente» sin decir con qué fecha.

Todo es ficticio: facturas, entidades y cuentas.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    AICallRecord,
    AuditLogRecord,
    ComentarioGlosaRecord,
    DictamenVersionRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import expediente, papelera


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    for u in (COORDINACION, ADMINISTRACION, GESTOR, CONSULTA):
        s.add(
            UsuarioRecord(
                id=u.id,
                email=u.email,
                nombre=u.nombre,
                rol=u.rol,
                activo=1,
                password_hash="x",
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        motor.dispose()


COORDINACION = UsuarioRecord(
    id=1, email="coordinacion@ejemplo.test", nombre="Coordinación", rol=ROL_COORDINADOR, activo=1
)
ADMINISTRACION = UsuarioRecord(
    id=2, email="admin@ejemplo.test", nombre="Administración", rol=ROL_SUPER_ADMIN, activo=1
)
GESTOR = UsuarioRecord(
    id=3, email="gestor@ejemplo.test", nombre="Gestor Uno", rol=ROL_AUDITOR, activo=1
)
CONSULTA = UsuarioRecord(
    id=4, email="consulta@ejemplo.test", nombre="Solo Consulta", rol=ROL_VIEWER, activo=1
)


@pytest.fixture
def entrar(db):
    """`entrar(usuario)` da un cliente con la sesión de esa cuenta."""
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(usuario: UsuarioRecord) -> TestClient:
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


def _glosa(db, factura: str, **mas) -> GlosaRecord:
    datos = {
        "eps": "ENTIDAD FICTICIA A",
        "paciente": "PACIENTE DE PRUEBA",
        "factura": factura,
        "codigo_glosa": "TA0201",
        "valor_objetado": 25_000,
        "estado": "PENDIENTE",
        "etapa": "RESPUESTA A GLOSA",
        "auditor_email": GESTOR.email,
    }
    datos.update(mas)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _buscar(cliente, texto: str) -> dict:
    r = cliente.get("/glosas/expediente/buscar", params={"q": texto})
    assert r.status_code == 200, r.text
    return r.json()


# ─── La caja de buscar ─────────────────────────────────────────────────────


class TestLaCajaBuscaPorFactura:
    def test_el_numero_interno_no_tapa_las_facturas(self, db, entrar):
        """Con «700» abría la glosa 700 y no mostraba las facturas con «700»."""
        _glosa(db, "HUS0000111111", id=700)
        for numero in ("HUS0009007001", "HUS0009007002", "HUS0000170099"):
            _glosa(db, numero)

        d = _buscar(entrar(COORDINACION), "700")

        assert {f["factura"] for f in d["facturas"]} == {
            "HUS0009007001",
            "HUS0009007002",
            "HUS0000170099",
        }
        assert d["total_facturas"] == 3
        # El número interno va aparte, y es de otra factura.
        assert d["por_numero_interno"]["glosa_id"] == 700
        assert d["por_numero_interno"]["factura"] == "HUS0000111111"

    def test_dice_cuantas_hay_aunque_muestre_las_primeras(self, db, entrar):
        """Traía diez y callaba el resto (con «7» había 2.581)."""
        for i in range(expediente.TOPE_DE_FACTURAS + 5):
            _glosa(db, f"HUS00088{i:05d}")

        d = _buscar(entrar(COORDINACION), "HUS00088")

        assert d["total_facturas"] == expediente.TOPE_DE_FACTURAS + 5
        assert len(d["facturas"]) == d["tope"] == expediente.TOPE_DE_FACTURAS
        # Las más recientes primero.
        assert d["facturas"][0]["factura"] == f"HUS00088{expediente.TOPE_DE_FACTURAS + 4:05d}"

    def test_un_renglon_por_factura_con_lo_que_suma(self, db, entrar):
        _glosa(db, "HUS0000600100", valor_objetado=100_000)
        _glosa(db, "HUS0000600100", codigo_glosa="SO3401", valor_objetado=17_000)
        _glosa(db, " hus0000600100 ", codigo_glosa="FA0101", valor_objetado=1_000)
        sola = _glosa(db, "HUS0000600200", valor_objetado=9_000)

        d = _buscar(entrar(COORDINACION), "HUS00006")

        por_factura = {f["factura"]: f for f in d["facturas"]}
        assert set(por_factura) == {"HUS0000600100", "HUS0000600200"}
        varias = por_factura["HUS0000600100"]
        assert varias["glosas"] == 3 and varias["valor_objetado"] == 118_000
        # Con varias se abre la factura; con una sola, esa glosa de una.
        assert varias["glosa_id"] is None
        assert por_factura["HUS0000600200"]["glosa_id"] == sola.id
        assert por_factura["HUS0000600200"]["entidad"] == "ENTIDAD FICTICIA A"

    @pytest.mark.parametrize("texto", ["%%", "__", "0%0", "HUS_0", "%7%"])
    def test_el_porcentaje_y_el_guion_bajo_son_letras(self, db, entrar, texto):
        """Un «%» en la caja traía cualquier cosa."""
        for numero in ("HUS0000700001", "HUS0000700002"):
            _glosa(db, numero)

        d = _buscar(entrar(COORDINACION), texto)

        assert d["facturas"] == [] and d["total_facturas"] == 0 and d["resultados"] == []

    def test_una_factura_que_si_tiene_guion_bajo_se_encuentra(self, db, entrar):
        _glosa(db, "FV_2026_15")
        _glosa(db, "FVX2026X15")

        d = _buscar(entrar(COORDINACION), "FV_2026")

        assert [f["factura"] for f in d["facturas"]] == ["FV_2026_15"]

    def test_con_una_sola_letra_no_trae_media_base(self, db, entrar):
        for numero in ("HUS0000700001", "HUS0000700002"):
            _glosa(db, numero)

        d = _buscar(entrar(COORDINACION), "H")

        assert d["facturas"] == [] and d["por_numero_interno"] is None

    def test_un_solo_numero_es_el_numero_interno_y_nada_mas(self, db, entrar):
        g = _glosa(db, "HUS0000700001", id=7)
        _glosa(db, "HUS0000700002")

        d = _buscar(entrar(COORDINACION), "7")

        assert d["facturas"] == []
        assert d["por_numero_interno"]["glosa_id"] == g.id
        assert [x["glosa_id"] for x in d["resultados"]] == [g.id]

    def test_sin_el_prefijo_ni_los_ceros_tambien_la_encuentra(self, db, entrar):
        _glosa(db, "HUS0000512345")

        for texto in ("HUS512345", "512345", "hus0000512345", "  HUS0000512345  "):
            d = _buscar(entrar(COORDINACION), texto)
            assert [f["factura"] for f in d["facturas"]] == ["HUS0000512345"], texto

    def test_no_manda_el_paciente(self, db, entrar):
        _glosa(db, "HUS0000512345", id=512)
        r = entrar(COORDINACION).get("/glosas/expediente/buscar", params={"q": "512"})

        assert "PACIENTE DE PRUEBA" not in r.text and "paciente" not in r.text

    def test_las_glosas_sin_factura_no_hacen_un_renglon_vacio(self, db, entrar):
        _glosa(db, "", id=90)
        _glosa(db, "   ", id=91)

        d = _buscar(entrar(COORDINACION), "90")

        assert d["facturas"] == [] and d["por_numero_interno"]["glosa_id"] == 90


# ─── La glosa eliminada ────────────────────────────────────────────────────


class TestLaGlosaEliminadaNoEsQueNoExista:
    def _eliminar(self, db, factura: str, motivo: str = "se cargó dos veces") -> int:
        g = _glosa(db, factura)
        numero = g.id
        papelera.borrar_glosa(db, g, COORDINACION, motivo)
        return numero

    def test_la_busqueda_dice_que_esta_en_la_papelera(self, db, entrar):
        """Decía «Nada con «7857»», y la glosa estaba en la papelera."""
        numero = self._eliminar(db, "HUS0010000149")

        for texto in ("HUS0010000149", "10000149", str(numero)):
            d = _buscar(entrar(COORDINACION), texto)
            assert d["facturas"] == [] and d["por_numero_interno"] is None, texto
            assert d["total_en_la_papelera"] == 1, texto
            copia = d["en_la_papelera"][0]
            assert copia["factura"] == "HUS0010000149"
            assert copia["eliminado_por_nombre"] == "Coordinación"
            assert copia["motivo"] == "se cargó dos veces"
            assert copia["cuando"] and copia["dias_restantes_restaurar"] == 30
            assert "paciente" not in copia

    def test_con_un_pedazo_corto_nombra_tres_y_dice_cuantas_hay(self, db, entrar):
        """Con «70» salían en fila todas las eliminadas que lo tuvieran."""
        for i in range(expediente.TOPE_DE_LA_PAPELERA + 4):
            self._eliminar(db, f"HUS00070{i:05d}")

        d = _buscar(entrar(COORDINACION), "HUS00070")

        assert len(d["en_la_papelera"]) == expediente.TOPE_DE_LA_PAPELERA
        assert d["total_en_la_papelera"] == expediente.TOPE_DE_LA_PAPELERA + 4

    def test_abrirla_por_su_numero_dice_quien_la_elimino_y_cuando(self, db, entrar):
        numero = self._eliminar(db, "HUS0010000149")

        r = entrar(COORDINACION).get(f"/glosas/{numero}/expediente")

        assert r.status_code == 404
        aviso = r.json()["detail"]
        assert "HUS0010000149 está en la papelera" in aviso["mensaje"]
        assert "la eliminó Coordinación el " in aviso["mensaje"]
        assert "Le quedan 30 día(s) para restaurarla." in aviso["mensaje"]
        assert aviso["en_la_papelera"]["factura"] == "HUS0010000149"
        assert "paciente" not in aviso["en_la_papelera"]

    def test_la_que_nunca_existio_sigue_sin_existir(self, db, entrar):
        r = entrar(COORDINACION).get("/glosas/99999/expediente")

        assert r.status_code == 404 and r.json()["detail"] == "Glosa no encontrada"

    def test_toda_la_factura_avisa_de_la_que_se_elimino(self, db, entrar):
        """Una factura con una glosa viva y otra eliminada: se ve la viva y se
        dice que hay otra en la papelera."""
        _glosa(db, "HUS0010000300")
        g = _glosa(db, "HUS0010000300", codigo_glosa="SO0801")
        papelera.borrar_glosa(db, g, COORDINACION, "duplicada")
        self._eliminar(db, "HUS0010000301")  # la de otra factura no se mezcla

        r = entrar(COORDINACION).get(
            "/glosas/expediente/factura", params={"numero": "HUS0010000300"}
        )

        assert r.status_code == 200, r.text
        d = r.json()
        assert d["totales"]["glosas"] == 1
        assert [c["codigo_glosa"] for c in d["en_la_papelera"]] == ["SO0801"]

    def test_pasados_los_treinta_dias_ya_no_se_anuncia(self, db, entrar):
        from app.models.db import GlosaEliminadaRecord

        numero = self._eliminar(db, "HUS0010000149")
        reg = db.query(GlosaEliminadaRecord).one()
        reg.eliminado_en = datetime.now(timezone.utc) - timedelta(
            days=papelera.DIAS_PARA_RESTAURAR + 1
        )
        db.commit()

        assert _buscar(entrar(COORDINACION), "HUS0010000149")["en_la_papelera"] == []
        r = entrar(COORDINACION).get(f"/glosas/{numero}/expediente")
        assert r.status_code == 404 and r.json()["detail"] == "Glosa no encontrada"


# ─── Toda la factura ───────────────────────────────────────────────────────


class TestTodaLaFacturaEsUnaSolaFactura:
    def test_con_un_pedazo_del_numero_no_suma_varias(self, db, entrar):
        """Buscaba «que contenga»: con un pedazo sumaba facturas distintas."""
        _glosa(db, "HUS0000600100", valor_objetado=100_000)
        _glosa(db, "HUS0000600101", valor_objetado=50_000)
        cliente = entrar(COORDINACION)

        entera = cliente.get("/glosas/expediente/factura", params={"numero": "HUS0000600100"})
        pedazo = cliente.get("/glosas/expediente/factura", params={"numero": "HUS00006001"})

        assert entera.status_code == 200
        assert entera.json()["totales"] == {
            "glosas": 1,
            "abiertas": 1,
            "valor_objetado": 100_000,
            "valor_aceptado": 0,
        }
        assert pedazo.status_code == 404
        assert "HUS00006001" in pedazo.json()["detail"]

    def test_no_importan_las_mayusculas_ni_los_espacios(self, db, entrar):
        _glosa(db, "HUS0000600100")
        _glosa(db, " hus0000600100", codigo_glosa="SO3401")

        r = entrar(COORDINACION).get(
            "/glosas/expediente/factura", params={"numero": "  hus0000600100 "}
        )

        assert r.status_code == 200 and r.json()["totales"]["glosas"] == 2

    def test_cada_glosa_dice_quien_la_lleva_por_su_nombre(self, db, entrar):
        _glosa(db, "HUS0000600100")
        _glosa(db, "HUS0000600100", codigo_glosa="SO3401", gestor_nombre="Gestora Dos")
        _glosa(db, "HUS0000600100", codigo_glosa="FA0101", auditor_email="otra@ejemplo.test")

        d = (
            entrar(COORDINACION)
            .get("/glosas/expediente/factura", params={"numero": "HUS0000600100"})
            .json()
        )

        assert [g["responsable"] for g in d["glosas"]] == [
            "Gestor Uno",  # el nombre de la cuenta, no su correo
            "Gestora Dos",  # el gestor escrito en la glosa manda
            "otra@ejemplo.test",  # sin cuenta, lo que haya
        ]


# ─── Qué ve cada quien ─────────────────────────────────────────────────────


def _con_historia(db) -> int:
    """Una glosa con un renglón de cada clase en su línea de tiempo."""
    g = _glosa(db, "HUS0000997020")
    ahora = datetime.now(timezone.utc)
    db.add_all(
        [
            AuditLogRecord(
                usuario_email=COORDINACION.email,
                usuario_rol=ROL_COORDINADOR,
                accion="ACTUALIZAR_ESTADO",
                tabla="historial",
                registro_id=g.id,
                campo="estado",
                valor_anterior="PENDIENTE",
                valor_nuevo="RESPONDIDA",
                detalle="Cambió el estado",
                ip="10.1.2.3",
                timestamp=ahora - timedelta(minutes=5),
            ),
            AuditLogRecord(
                usuario_email=GESTOR.email,
                usuario_rol=ROL_AUDITOR,
                accion="VER_SOPORTE_FACTURA",
                tabla="historial",
                registro_id=g.id,
                detalle="Abrió el soporte de la factura",
                ip="10.1.2.4",
                timestamp=ahora - timedelta(minutes=4),
            ),
            AICallRecord(
                proveedor="anthropic",
                modelo="modelo-de-prueba",
                latency_ms=2500,
                input_tokens=12_000,
                output_tokens=800,
                cost_usd=0.045,
                glosa_id=g.id,
                user_email=GESTOR.email,
                creado_en=ahora - timedelta(minutes=3),
            ),
            DictamenVersionRecord(
                glosa_id=g.id,
                dictamen_html="<p>escrito</p>",
                accion="CREAR",
                autor_email=GESTOR.email,
                creado_en=ahora - timedelta(minutes=2),
            ),
            ComentarioGlosaRecord(
                glosa_id=g.id,
                autor_email="sin-cuenta@ejemplo.test",
                texto="Revisar la tarifa",
                creado_en=ahora - timedelta(minutes=1),
            ),
        ]
    )
    db.commit()
    return g.id


class TestLoQueVeCadaQuien:
    @pytest.mark.parametrize("quien", [COORDINACION, ADMINISTRACION])
    def test_coordinacion_y_administracion_lo_ven_todo(self, db, entrar, quien):
        numero = _con_historia(db)

        d = entrar(quien).get(f"/glosas/{numero}/expediente").json()

        assert d["ve_todo"] is True
        datos = {x["nombre"]: x["valor"] for e in d["timeline"] for x in e["datos"]}
        assert datos["Equipo"] in ("10.1.2.3", "10.1.2.4")
        assert datos["Costo"] == "US$ 0,04500"
        assert datos["Tamaño"] == "12.000 de entrada y 800 de salida (tokens)"
        assert "Quién miró documentos" in [g["nombre"] for g in d["grupos"]]
        assert any(e["que_paso"] == "Abrió un soporte" for e in d["timeline"])

    @pytest.mark.parametrize("quien", [GESTOR, CONSULTA])
    def test_el_gestor_y_el_de_consulta_no_ven_equipos_ni_costos(self, db, entrar, quien):
        """Veían lo que «Auditoría» solo le muestra a coordinación."""
        numero = _con_historia(db)

        r = entrar(quien).get(f"/glosas/{numero}/expediente")

        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ve_todo"] is False
        assert "10.1.2." not in r.text and "0.045" not in r.text and "0,045" not in r.text
        for e in d["timeline"]:
            assert not {"ip", "cost_usd", "tokens_in", "tokens_out"} & set(e["metadata"]), e
            assert not {"Equipo", "Costo", "Tamaño"} & {x["nombre"] for x in e["datos"]}, e
        # Quién miró documentos es de «Auditoría»: ni el renglón ni su botón.
        assert all(e["grupo"] != "consultas" for e in d["timeline"])
        assert "Quién miró documentos" not in [g["nombre"] for g in d["grupos"]]
        assert d["total_eventos"] == len(d["timeline"]) == 5  # los 6 menos ese

    @pytest.mark.parametrize("quien", [GESTOR, CONSULTA])
    def test_por_la_ruta_de_la_linea_de_tiempo_tampoco(self, db, entrar, quien):
        """Las rutas le contestaban a cualquiera con sesión, completas."""
        numero = _con_historia(db)

        r = entrar(quien).get(f"/glosas/{numero}/timeline")

        assert r.status_code == 200
        assert "10.1.2." not in r.text and "cost_usd" not in r.text
        assert all(e["grupo"] != "consultas" for e in r.json()["eventos"])

    def test_por_esa_ruta_coordinacion_la_ve_completa_y_en_claro(self, db, entrar):
        numero = _con_historia(db)

        eventos = entrar(COORDINACION).get(f"/glosas/{numero}/timeline").json()["eventos"]

        assert len(eventos) == 6
        assert all(e["que_paso"] and e["quien"] and "grupo" in e for e in eventos)

    def test_por_dentro_va_completa(self, db):
        """El asistente y el paquete de evidencia la piden sin usuario: quien
        la arma decide cómo la entrega."""
        from app.api.routers.glosas import construir_expediente

        numero = _con_historia(db)

        completo = construir_expediente(numero, db)

        assert len(completo["timeline"]) == 6
        assert any((e["metadata"] or {}).get("ip") for e in completo["timeline"])


# ─── En claro ──────────────────────────────────────────────────────────────


class TestLaLineaDeTiempoEnClaro:
    def test_dice_que_paso_y_quien_por_su_nombre(self, db, entrar):
        """Decía «AI CALL», «ACTUALIZAR ESTADO» y el correo de quien lo hizo."""
        numero = _con_historia(db)

        d = entrar(COORDINACION).get(f"/glosas/{numero}/expediente").json()

        por_tipo = {e["tipo"]: e for e in d["timeline"]}
        assert por_tipo["CREAR_GLOSA"]["que_paso"] == "Entró la glosa al motor"
        assert por_tipo["AI_CALL"]["que_paso"] == "Llamada a la IA"
        assert por_tipo["VERSION_CREAR"]["que_paso"] == "Se guardó el escrito"
        assert por_tipo["COMENTARIO"]["que_paso"] == "Comentario"
        from app.services import registro_actividad

        assert por_tipo["AUDIT_ACTUALIZAR_ESTADO"][
            "que_paso"
        ] == registro_actividad.nombre_de_la_accion("ACTUALIZAR_ESTADO")
        assert por_tipo["AUDIT_ACTUALIZAR_ESTADO"]["quien"] == "Coordinación"
        assert por_tipo["AI_CALL"]["quien"] == "Gestor Uno"
        # Sin cuenta con ese correo, se deja lo que hay.
        assert por_tipo["COMENTARIO"]["quien"] == "sin-cuenta@ejemplo.test"

    def test_los_datos_van_en_renglones_y_no_en_crudo(self, db, entrar):
        """«detalle técnico» abría `{"campo": null, "ip": "127.0.0.1"}`."""
        numero = _con_historia(db)

        d = entrar(COORDINACION).get(f"/glosas/{numero}/expediente").json()

        cambio = next(e for e in d["timeline"] if e["tipo"] == "AUDIT_ACTUALIZAR_ESTADO")
        assert cambio["datos"] == [
            {"nombre": "Qué cambió", "valor": "el estado"},
            {"nombre": "Antes", "valor": "PENDIENTE"},
            {"nombre": "Después", "valor": "RESPONDIDA"},
            {"nombre": "Equipo", "valor": "10.1.2.3"},
        ]
        entro = next(e for e in d["timeline"] if e["tipo"] == "CREAR_GLOSA")
        assert {"nombre": "Valor objetado", "valor": "$ 25.000"} in entro["datos"]

    def test_la_llamada_a_la_ia_se_dice_en_palabras_y_sin_el_costo(self, db, entrar):
        """Decía «anthropic/modelo · 2500ms · $0.04500» para todo el mundo.

        P-208 (G-73): el proveedor y el modelo solo los ve administración (regla
        del 06-10); coordinación, el gestor y el de consulta leen cuánto tardó."""
        numero = _con_historia(db)

        d = entrar(ADMINISTRACION).get(f"/glosas/{numero}/expediente").json()
        llamada = next(e for e in d["timeline"] if e["tipo"] == "AI_CALL")
        assert llamada["detalle"] == "modelo-de-prueba (anthropic) · tardó 2,5 s"

        for quien in (COORDINACION, GESTOR, CONSULTA):
            r = entrar(quien).get(f"/glosas/{numero}/expediente")
            llamada = next(e for e in r.json()["timeline"] if e["tipo"] == "AI_CALL")
            assert llamada["detalle"] == "tardó 2,5 s", quien.rol
            assert "modelo" not in llamada["metadata"]
            assert "proveedor" not in llamada["metadata"]
            assert "modelo-de-prueba" not in r.text, quien.rol

    def test_cada_renglon_cae_en_su_boton(self, db, entrar):
        numero = _con_historia(db)

        d = entrar(COORDINACION).get(f"/glosas/{numero}/expediente").json()

        assert {e["tipo"]: e["grupo"] for e in d["timeline"]} == {
            "CREAR_GLOSA": "cambios",
            "AUDIT_ACTUALIZAR_ESTADO": "cambios",
            "AUDIT_VER_SOPORTE_FACTURA": "consultas",
            "AI_CALL": "ia",
            "VERSION_CREAR": "escrito",
            "COMENTARIO": "comentarios",
        }
        # Solo los botones que tienen algo, y en el orden de la pantalla.
        assert [g["id"] for g in d["grupos"]] == [
            "cambios",
            "escrito",
            "comentarios",
            "ia",
            "consultas",
        ]

    def test_un_tipo_que_nadie_nombro_no_sale_en_clave(self):
        assert expediente.que_paso("VERSION_REGENERAR") == "Escrito: regenerar"
        assert expediente.que_paso("ALGO_NUEVO_QUE_LLEGUE") == "Algo nuevo que llegue"
        assert expediente.que_paso(None) == "—"


# ─── La ficha ──────────────────────────────────────────────────────────────


class TestLaFicha:
    def test_no_viajan_el_paciente_ni_la_lista_de_soportes(self, db, entrar, monkeypatch):
        """El paciente viajaba sin mostrarse, y con cada expediente el motor
        buscaba hasta 25 soportes para una lista que la pantalla no pinta."""
        from app.services import soportes_autodiscovery_service as soportes

        def _no_se_busca():
            raise AssertionError("al abrir un expediente ya no se buscan los soportes")

        monkeypatch.setattr(soportes, "get_indexer", _no_se_busca)
        g = _glosa(db, "HUS0000997020")

        r = entrar(COORDINACION).get(f"/glosas/{g.id}/expediente")

        assert r.status_code == 200, r.text
        assert "PACIENTE DE PRUEBA" not in r.text
        assert "soportes" not in r.json() and "paciente" not in r.json()["ficha"]

    @pytest.mark.parametrize(
        ("de_la_glosa", "esperado"),
        [
            ({"gestor_nombre": "Gestora Dos"}, "Gestora Dos"),
            ({"responsable": "Equipo de tarifas"}, "Equipo de tarifas"),
            ({}, "Gestor Uno"),  # el nombre de la cuenta, no su correo
            ({"auditor_email": "sin-cuenta@ejemplo.test"}, "sin-cuenta@ejemplo.test"),
            ({"auditor_email": None}, ""),
        ],
    )
    def test_el_responsable_sale_por_su_nombre(self, db, entrar, de_la_glosa, esperado):
        """En «AUDITOR» salía un correo."""
        g = _glosa(db, "HUS0000997020", **de_la_glosa)

        ficha = entrar(COORDINACION).get(f"/glosas/{g.id}/expediente").json()["ficha"]

        assert ficha["responsable"] == esperado


# ─── El contrato, sin constancia ───────────────────────────────────────────


class _ContratoDePrueba:
    def como_dict(self) -> dict:
        return {"numero": "C-001-2025", "factor": 1.0, "pagador": "ENTIDAD FICTICIA A"}


class TestElContratoDiceConQueFechaSeMiro:
    """P-45 (Yesid, 28-10): la fecha de radicación no es la del servicio."""

    @pytest.fixture(autouse=True)
    def _malla(self, monkeypatch):
        from app.services import malla_contractual

        self.pedidas: list = []

        def _vigente(entidad, dia):
            self.pedidas.append(dia)
            return _ContratoDePrueba()

        monkeypatch.setattr(malla_contractual, "vigente", _vigente)

    def _contrato(self, db, entrar, **fechas) -> dict:
        g = _glosa(db, "HUS0000997020", **fechas)
        return entrar(COORDINACION).get(f"/glosas/{g.id}/expediente").json()["contrato"]

    def test_con_la_de_radicacion_lo_dice(self, db, entrar):
        c = self._contrato(
            db,
            entrar,
            fecha_radicacion_factura=datetime(2025, 9, 15, tzinfo=timezone.utc),
            fecha_recepcion=datetime(2025, 10, 1, tzinfo=timezone.utc),
        )

        assert c["fecha_es"] == "radicacion" and c["fecha_evaluada"] == "2025-09-15"

    def test_sin_ella_dice_que_es_la_de_recepcion(self, db, entrar):
        c = self._contrato(db, entrar, fecha_recepcion=datetime(2025, 10, 1, tzinfo=timezone.utc))

        assert c["fecha_es"] == "recepcion" and c["fecha_evaluada"] == "2025-10-01"

    def test_sin_ninguna_dice_que_es_la_de_hoy(self, db, entrar):
        c = self._contrato(db, entrar)

        assert c["fecha_es"] == "hoy" and c["fecha_evaluada"] == self.pedidas[-1].isoformat()
