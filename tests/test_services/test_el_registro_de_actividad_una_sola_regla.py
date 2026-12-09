"""El registro de actividad («Auditoría») filtra con una sola regla.

12-11-2026, prueba y error de «Auditoría» y lo que mostró el PC ese día (PN-34):

- con la lista de acciones de la pantalla se encontraban 62 de 5.553 renglones;
- «glosas» dejaba por fuera 3.915 renglones guardados como «historial»;
- el usuario había que escribirlo con el correo exacto;
- la descarga filtraba con otra regla y no traía lo mismo que la pantalla;
- 3.850 renglones eran la constancia del contrato y tapaban todo lo demás;
- la hora salía en la universal, cinco horas adelante.

Aquí se prueba el servicio (`app/services/registro_actividad.py`); las rutas, en
`tests/test_api/test_auditoria_la_lista_y_la_descarga_dicen_lo_mismo.py`.
"""

from __future__ import annotations

import io
from datetime import date, datetime, timezone

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import registro_actividad as ra

# Las 25 acciones que más salen en el registro del PC (12-11-2026).
LAS_DEL_PC = [
    "VERIFICACION_CONTRACTUAL",
    "UNIFICAR_EPS",
    "LISTAR_SOPORTES_FACTURA",
    "AUTO_ASIGNAR",
    "VER_RESPUESTA_GLOSA_ENVIADA",
    "VER_SOPORTE_FACTURA",
    "ACTUALIZAR",
    "CONFIRMAR_DOCUMENTO_SHARE",
    "VER_PACIENTE_FEV",
    "BOT_ERROR",
    "BOT_ENCOLADO",
    "MESA_ELIMINAR",
    "IMPORTAR_RECEPCION",
    "BUSCAR_SOPORTES",
    "BOT_REINTENTADO",
    "MESA_DE_PRUEBAS",
    "BOT_TERMINADO",
    "REINDEX_SOPORTES",
    "IMPORTAR_TARIFAS_EXCEL",
    "VER_DOCUMENTO_PACIENTE",
    "RESET_DATOS",
    "REANALIZAR_GLOSA",
    "MESA_DE_PRUEBAS_DESHACER",
    "ACTA_EXCEL_PDF",
    "UPLOAD_CONTRATO_PDF",
]


@pytest.fixture
def db():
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


def _utc(a, m, d, h=12, mi=0):
    return datetime(a, m, d, h, mi, tzinfo=timezone.utc)


def _anotar(db, **campos):
    base = dict(
        usuario_email="gestor.uno@ejemplo.test",
        usuario_rol="AUDITOR",
        accion="ACTUALIZAR",
        tabla="usuarios",
        registro_id=1,
        timestamp=_utc(2026, 11, 10),
    )
    base.update(campos)
    r = AuditLogRecord(**base)
    db.add(r)
    db.commit()
    return r


def _total(db, **filtros):
    return ra.consulta(db, ra.leer(**filtros)).count()


# ─── Las clases ────────────────────────────────────────────────────────────


class TestLasClases:
    CASOS = [
        ("ACTUALIZAR", "AUDITOR", ra.CLASE_CAMBIOS),
        ("ELIMINAR_GLOSA", "COORDINADOR", ra.CLASE_CAMBIOS),
        ("PURGAR_PAPELERA", "SISTEMA", ra.CLASE_CAMBIOS),
        ("UNIFICAR_EPS", "SUPER_ADMIN", ra.CLASE_CAMBIOS),
        ("ALGO_QUE_NADIE_CONOCE", "AUDITOR", ra.CLASE_CAMBIOS),
        (None, None, ra.CLASE_CAMBIOS),
        ("LISTAR_SOPORTES_FACTURA", "AUDITOR", ra.CLASE_CONSULTAS),
        ("VER_PACIENTE_FEV", "AUDITOR", ra.CLASE_CONSULTAS),
        ("VERIFICACION_CONTRACTUAL", "AUDITOR", ra.CLASE_CONSTANCIAS),
        ("BOT_ERROR", "SUPER_ADMIN", ra.CLASE_ROBOTS),
        ("ACTUALIZAR", "AGENTE_PC", ra.CLASE_ROBOTS),
        # Un robot que mira un documento sigue siendo «quién miró».
        ("VER_SOPORTE_FACTURA", "AGENTE_PC", ra.CLASE_CONSULTAS),
    ]

    @pytest.mark.parametrize("accion,rol,clase", CASOS)
    def test_cada_renglon_cae_en_su_clase(self, accion, rol, clase):
        assert ra.clase_de(accion, rol) == clase

    def test_la_consulta_y_el_renglon_dicen_lo_mismo(self, db):
        """`_de_la_clase` (en la base) y `clase_de` (renglón por renglón) son una
        sola regla: cada renglón sale en su clase y en ninguna otra."""
        for accion, rol, _ in self.CASOS:
            _anotar(db, accion=accion, usuario_rol=rol)
        for clase in (ra.CLASE_CAMBIOS, ra.CLASE_CONSULTAS, ra.CLASE_CONSTANCIAS, ra.CLASE_ROBOTS):
            filas = ra.consulta(db, ra.leer(clase=clase)).all()
            assert filas, clase
            assert {ra.clase_de(r.accion, r.usuario_rol) for r in filas} == {clase}
        todas = sum(
            _total(db, clase=c)
            for c in (ra.CLASE_CAMBIOS, ra.CLASE_CONSULTAS, ra.CLASE_CONSTANCIAS, ra.CLASE_ROBOTS)
        )
        assert todas == _total(db, clase=ra.CLASE_TODO) == len(self.CASOS)

    def test_la_constancia_del_contrato_no_tapa_los_cambios(self, db):
        """En el PC eran 3.850 de 5.553: la vista de entrada no los trae."""
        for _ in range(7):
            _anotar(db, accion="VERIFICACION_CONTRACTUAL", tabla="historial")
        for _ in range(3):
            _anotar(db, accion="DECISION_EPS", tabla="glosas")
        assert _total(db, clase="cambios") == 3
        assert _total(db, clase="constancias") == 7

    def test_una_clase_que_no_existe_es_todo(self, db):
        _anotar(db)
        assert ra.leer(clase="inventada").clase == ra.CLASE_TODO
        assert ra.leer().clase == ra.CLASE_TODO


# ─── Los filtros ───────────────────────────────────────────────────────────


class TestLosFiltros:
    def test_glosas_e_historial_son_lo_mismo(self, db):
        """12 sitios anotan «glosas» y 18 «historial»: con «glosas» salía «Sin registros»."""
        _anotar(db, tabla="glosas", accion="ASIGNAR")
        _anotar(db, tabla="historial", accion="REFINAR_IA")
        _anotar(db, tabla="usuarios")
        assert _total(db, tabla="glosas") == 2
        assert _total(db, tabla="historial") == 2
        assert _total(db, tabla="usuarios") == 1

    def test_quien_por_una_parte_del_correo(self, db):
        _anotar(db, usuario_email="gestor.uno@ejemplo.test")
        _anotar(db, usuario_email="gestor.dos@ejemplo.test")
        _anotar(db, usuario_email="coordinacion@ejemplo.test")
        assert _total(db, usuario="gestor") == 2
        assert _total(db, usuario="GESTOR.UNO@EJEMPLO.TEST") == 1
        assert _total(db, usuario="coordinacion@ejemplo.test") == 1

    def test_quien_por_el_nombre_de_la_cuenta(self, db):
        db.add(
            UsuarioRecord(email="g7@ejemplo.test", nombre="Rosa Ficticia", rol="AUDITOR", activo=1)
        )
        db.commit()
        _anotar(db, usuario_email="g7@ejemplo.test")
        _anotar(db, usuario_email="otra@ejemplo.test")
        assert _total(db, usuario="rosa") == 1
        assert _total(db, usuario="Ficticia") == 1

    @pytest.mark.parametrize("texto", ["%", "_", "g_stor", "100%"])
    def test_lo_que_se_escribe_se_busca_como_letras(self, db, texto):
        """«%» y «_» no son comodines para quien escribe."""
        _anotar(db, usuario_email="gestor.uno@ejemplo.test")
        assert _total(db, usuario=texto) == 0

    def test_por_factura_trae_lo_de_esa_glosa(self, db):
        g = GlosaRecord(eps="ENTIDAD FICTICIA A", factura="HUS0000991234", estado="RESPONDIDA")
        otra = GlosaRecord(eps="ENTIDAD FICTICIA B", factura="HUS0000995678", estado="RADICADA")
        db.add_all([g, otra])
        db.commit()
        _anotar(db, tabla="historial", registro_id=g.id, accion="REFINAR_IA")
        _anotar(db, tabla="glosas", registro_id=g.id, accion="ASIGNAR")
        _anotar(db, tabla="historial", registro_id=otra.id, accion="ASIGNAR")
        # Una cuenta con el mismo número interno no es esa glosa.
        _anotar(db, tabla="usuarios", registro_id=g.id)
        assert _total(db, factura="HUS0000991234") == 2
        assert _total(db, factura="991234") == 2

    def test_por_factura_encuentra_la_glosa_que_ya_se_borro(self, db):
        """La glosa borrada no está en la tabla: queda su renglón, con la factura escrita."""
        _anotar(
            db,
            tabla="historial",
            registro_id=555,
            accion="ELIMINAR_GLOSA",
            detalle="Factura HUS0000990001 · ENTIDAD FICTICIA A · $ 25.000 · papelera #3",
        )
        assert _total(db, factura="HUS0000990001") == 1
        assert _total(db, factura="HUS0000990002") == 0

    def test_la_accion_es_exacta(self, db):
        """«ASIGNAR» no trae «BULK_ASIGNAR»: la descarga de antes sí lo hacía."""
        _anotar(db, accion="ASIGNAR")
        _anotar(db, accion="BULK_ASIGNAR")
        assert _total(db, accion="asignar") == 1


class TestLasFechasSonDiasDeBogota:
    def test_lo_de_la_noche_cuenta_en_su_dia(self, db):
        """Las 11:30 p. m. del 10 en Bogotá son las 4:30 a. m. del 11 en hora universal."""
        _anotar(db, timestamp=_utc(2026, 11, 11, 4, 30), accion="DE_NOCHE")
        _anotar(db, timestamp=_utc(2026, 11, 11, 5, 10), accion="DE_MADRUGADA")
        assert [
            r.accion for r in ra.consulta(db, ra.leer(desde="2026-11-10", hasta="2026-11-10"))
        ] == ["DE_NOCHE"]
        assert [
            r.accion for r in ra.consulta(db, ra.leer(desde="2026-11-11", hasta="2026-11-11"))
        ] == ["DE_MADRUGADA"]

    def test_hasta_incluye_ese_dia(self, db):
        _anotar(db, timestamp=_utc(2026, 11, 10, 20, 0))
        assert _total(db, hasta="2026-11-10") == 1
        assert _total(db, hasta="2026-11-09") == 0

    def test_desde_despues_de_hasta_se_rechaza(self):
        with pytest.raises(ra.FiltroQueNoCuadra) as e:
            ra.leer(desde="2026-11-12", hasta="2026-11-10")
        assert "desde" in str(e.value) and "hasta" in str(e.value)

    @pytest.mark.parametrize("mala", ["no-es-fecha", "2026-13-45", "", None, "12/11/2026"])
    def test_una_fecha_mal_escrita_no_filtra(self, db, mala):
        _anotar(db)
        assert ra.leer(desde=mala).desde is None
        assert _total(db, desde=mala) == 1

    def test_acepta_una_fecha_ya_hecha(self):
        assert ra.leer(desde=date(2026, 11, 1)).desde == date(2026, 11, 1)


# ─── La página ─────────────────────────────────────────────────────────────


class TestLaPagina:
    def test_lo_mas_nuevo_va_primero(self, db):
        _anotar(db, accion="VIEJO", timestamp=_utc(2026, 11, 1))
        _anotar(db, accion="NUEVO", timestamp=_utc(2026, 11, 12))
        assert [r["accion"] for r in ra.pagina(db, ra.leer())["items"]] == ["NUEVO", "VIEJO"]

    def test_una_pagina_que_ya_no_existe_es_la_ultima(self, db):
        for i in range(5):
            _anotar(db, accion=f"A{i}")
        d = ra.pagina(db, ra.leer(), page=99, per_page=2)
        assert (d["page"], d["pages"], d["total"]) == (3, 3, 5)
        assert len(d["items"]) == 1

    def test_sin_nada_sigue_siendo_una_pagina(self, db):
        d = ra.pagina(db, ra.leer())
        assert (d["items"], d["total"], d["page"], d["pages"]) == ([], 0, 1, 1)

    def test_si_no_hay_en_la_clase_dice_cuantos_hay_en_todo(self, db):
        _anotar(db, accion="LISTAR_SOPORTES_FACTURA", tabla="soportes_share")
        d = ra.pagina(db, ra.leer(clase="cambios"))
        assert d["total"] == 0 and d["total_en_todo"] == 1
        assert ra.pagina(db, ra.leer(clase="consultas"))["total_en_todo"] is None

    def test_el_tope_por_pagina(self, db):
        _anotar(db)
        assert ra.pagina(db, ra.leer(), per_page=5000)["per_page"] == ra.POR_PAGINA_MAXIMO


# ─── En claro ──────────────────────────────────────────────────────────────


class TestEnClaro:
    def test_el_renglon_dice_quien_que_y_sobre_que_factura(self, db):
        db.add(
            UsuarioRecord(email="g7@ejemplo.test", nombre="Rosa Ficticia", rol="AUDITOR", activo=1)
        )
        g = GlosaRecord(eps="ENTIDAD FICTICIA A", factura="HUS0000991234", estado="RESPONDIDA")
        db.add(g)
        db.commit()
        _anotar(
            db,
            usuario_email="G7@ejemplo.test",
            accion="REFINAR_IA",
            tabla="historial",
            registro_id=g.id,
            timestamp=_utc(2026, 11, 12, 14, 31),
        )
        (r,) = ra.pagina(db, ra.leer())["items"]
        assert r["cuando"] == "12/11/2026 09:31:00"
        assert r["timestamp"].endswith("+00:00")
        assert r["usuario_nombre"] == "Rosa Ficticia"
        assert r["rol"] == "Gestor"
        assert r["que_hizo"] == "Refinó el escrito con IA"
        assert r["sobre_que"] == "Glosa"
        assert (r["factura"], r["entidad"]) == ("HUS0000991234", "ENTIDAD FICTICIA A")

    def test_el_numero_de_una_cuenta_no_se_toma_por_una_glosa(self, db):
        g = GlosaRecord(eps="ENTIDAD FICTICIA A", factura="HUS0000991234")
        db.add(g)
        db.commit()
        _anotar(db, tabla="usuarios", registro_id=g.id)
        (r,) = ra.pagina(db, ra.leer())["items"]
        assert r["factura"] == "" and r["sobre_que"] == "Cuenta"

    def test_la_constancia_se_lee_en_palabras(self, db):
        _anotar(
            db,
            accion="VERIFICACION_CONTRACTUAL",
            tabla="historial",
            detalle='{"veredicto": "VIGENTE", "resumen": "Contrato 440 vigente el 2026-11-05"}',
        )
        (r,) = ra.pagina(db, ra.leer())["items"]
        assert r["detalle_en_claro"] == "Contrato 440 vigente el 2026-11-05"
        assert r["detalle"].startswith("{")

    @pytest.mark.parametrize("accion", LAS_DEL_PC)
    def test_las_que_mas_salen_en_el_pc_tienen_nombre(self, accion):
        assert accion in ra.NOMBRE_DE_LA_ACCION
        assert "_" not in ra.nombre_de_la_accion(accion)

    def test_lo_que_no_tiene_nombre_sale_legible(self):
        assert ra.nombre_de_la_accion("ALGO_NUEVO_QUE_LLEGO") == "Algo nuevo que llego"
        assert ra.nombre_de_la_tabla("tabla_nueva") == "Tabla nueva"
        assert ra.nombre_de_la_accion(None) == "—"

    @pytest.mark.parametrize(
        "rol,nombre",
        [
            ("AUDITOR", "Gestor"),
            ("COORDINADOR", "Coordinación"),
            ("SUPER_ADMIN", "Administración"),
            ("VIEWER", "Consulta"),
            ("AGENTE_PC", "Robot del PC"),
            ("SISTEMA", "El motor"),
        ],
    )
    def test_los_roles_como_los_llama_el_menu(self, rol, nombre):
        assert ra.nombre_del_rol(rol) == nombre


class TestLoQueHay:
    def test_las_listas_salen_de_lo_anotado(self, db):
        _anotar(db, accion="ASIGNAR", tabla="glosas")
        _anotar(db, accion="REFINAR_IA", tabla="historial")
        _anotar(db, accion="LISTAR_SOPORTES_FACTURA", tabla="soportes_share")
        _anotar(db, accion="VERIFICACION_CONTRACTUAL", tabla="historial")
        d = ra.lo_que_hay(db)
        assert {c["valor"]: c["renglones"] for c in d["clases"]} == {
            "cambios": 2,
            "consultas": 1,
            "entradas": 0,
            "constancias": 1,
            "robots": 0,
            "todo": 4,
        }
        assert {t["valor"]: t["renglones"] for t in d["tablas"]} == {
            "glosas": 3,
            "soportes_share": 1,
        }
        assert {(a["valor"], a["clase"]) for a in d["acciones"]} == {
            ("ASIGNAR", "cambios"),
            ("REFINAR_IA", "cambios"),
            ("LISTAR_SOPORTES_FACTURA", "consultas"),
            ("VERIFICACION_CONTRACTUAL", "constancias"),
        }
        assert all(a["nombre"] and "_" not in a["nombre"] for a in d["acciones"])
        assert d["total"] == 4 and d["tope_de_descarga"] == ra.TOPE_DE_DESCARGA

    def test_vacio(self, db):
        d = ra.lo_que_hay(db)
        assert d["total"] == 0 and d["acciones"] == [] and d["desde"] is None


# ─── El Excel ──────────────────────────────────────────────────────────────


def _hoja(contenido: bytes):
    return load_workbook(io.BytesIO(contenido)).active


class TestElExcel:
    def test_se_explica_solo(self, db):
        _anotar(db, accion="DECISION_EPS", tabla="glosas")
        contenido, van, total = ra.a_excel(db, ra.leer(clase="cambios"), quien="admin@ejemplo.test")
        assert (van, total) == (1, 1)
        filas = [f for f in _hoja(contenido).iter_rows(values_only=True)]
        cabeza = " ".join(str(f[0]) for f in filas[:5])
        assert "Registro de actividad" in cabeza
        assert "hora de Bogotá" in cabeza and "admin@ejemplo.test" in cabeza
        assert "Cambios y acciones" in cabeza
        titulos = filas[6]
        assert (
            titulos[0] == "Fecha y hora (Bogotá)" and "Qué hizo" in titulos and "Factura" in titulos
        )
        dato = filas[7]
        assert dato[0] == "10/11/2026 07:00:00"
        assert dato[4] == "Anotó la decisión de la entidad"

    def test_si_se_corta_lo_dice(self, db, monkeypatch):
        """Antes el archivo se cortaba en 50.000 y decía «Descargado»."""
        monkeypatch.setattr(ra, "TOPE_DE_DESCARGA", 3)
        for i in range(5):
            _anotar(db, accion=f"A{i}", timestamp=_utc(2026, 11, 1 + i))
        contenido, van, total = ra.a_excel(db, ra.leer())
        assert (van, total) == (3, 5)
        filas = [f for f in _hoja(contenido).iter_rows(values_only=True)]
        assert "3 de 5" in str(filas[4][0]) and "por fechas" in str(filas[4][0])
        # Lleva los más nuevos.
        assert [f[13] for f in filas[7:]] == ["A4", "A3", "A2"]

    @pytest.mark.parametrize(
        "texto", ["=1+1", "+573001112233", "-5", "@quien", '=HYPERLINK("http://x")']
    )
    def test_un_texto_no_se_vuelve_formula(self, db, texto):
        _anotar(db, valor_nuevo=texto, detalle=texto)
        contenido, _, _ = ra.a_excel(db, ra.leer())
        hoja = _hoja(contenido)
        celdas = [c for c in hoja[8] if c.value == texto]
        assert len(celdas) == 2
        assert {c.data_type for c in celdas} == {"s"}

    def test_el_nombre_lleva_la_fecha_de_bogota(self, monkeypatch):
        monkeypatch.setattr(ra, "ahora_bogota", lambda: datetime(2026, 11, 12, 19, 30))
        assert ra.nombre_del_archivo("xlsx") == "registro-de-actividad-20261112-1930.xlsx"

    def test_los_filtros_en_palabras(self):
        f = ra.leer(
            clase="cambios", usuario="rosa", factura="HUS1", desde="2026-11-01", tabla="glosas"
        )
        texto = f.en_palabras()
        for parte in (
            "Cambios y acciones",
            "quién: rosa",
            "factura: HUS1",
            "desde el 01/11/2026",
            "sobre: Glosa",
        ):
            assert parte in texto
        assert ra.leer().en_palabras() == "sin filtros (todo el registro)"
