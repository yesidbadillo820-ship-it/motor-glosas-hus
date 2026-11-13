"""«Sugerencias» después de la prueba y error.

13-11-2026 (PN-37). Yesid: «arregla todo lo de sugerencias». Lo que mostró la
prueba del 12-11 (5 de 10), y aquí se vigila que no vuelva:

- la pantalla vieja dejaba cerrar un reporte sin nota, cosa que el Buzón no
  deja, y también un aviso de un bot (son las mismas filas);
- la hora salía 5 horas corrida, porque la fecha viajaba sin su zona;
- quien reportaba no volvía a saber nada: ninguna pantalla le mostraba sus
  reportes ni lo que le contestaron;
- un título de solo espacios pasaba, y una descripción de 300.000 letras también;
- la lista traía 200 y no decía si había más;
- las tarjetas contaban los avisos de los bots como reportes del equipo;
- un reporte resuelto no se podía volver a abrir.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import SugerenciaRecord, UsuarioRecord
from app.services import buzon

SIN_NOTA = "Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué."


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _persona(n: int, correo: str, nombre: str, rol: str) -> UsuarioRecord:
    return UsuarioRecord(id=n, email=correo, nombre=nombre, rol=rol, activo=1)


@pytest.fixture
def gestor():
    return _persona(1, "gestora@ejemplo.test", "Gestora de Prueba", "AUDITOR")


@pytest.fixture
def otro_gestor():
    return _persona(3, "otro@ejemplo.test", "Otro Gestor", "AUDITOR")


@pytest.fixture
def admin():
    return _persona(2, "administra@ejemplo.test", "Administración de Prueba", "SUPER_ADMIN")


@pytest.fixture
def coordinacion():
    return _persona(4, "coordina@ejemplo.test", "Coordinación de Prueba", "COORDINADOR")


@pytest.fixture
def entrar(db_session):
    """Devuelve un cliente con la sesión de quien se le pase."""
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(usuario: UsuarioRecord) -> TestClient:
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    yield _como
    app.dependency_overrides.clear()


def _reportar(cliente: TestClient, **cambios) -> dict:
    cuerpo = {
        "tipo": "BUG",
        "titulo": "El botón Guardar no responde",
        "descripcion": "Al tocarlo en Mis glosas no pasa nada.",
        "pagina": "/clasica#mis-glosas",
    }
    cuerpo.update(cambios)
    r = cliente.post("/sugerencias", json=cuerpo)
    assert r.status_code == 201, r.text
    return r.json()


def _aviso_de_bot(db, quien_corrio: str, estado: str = "ABIERTA") -> SugerenciaRecord:
    fila = SugerenciaRecord(
        autor_email=quien_corrio,
        autor_nombre="Quien corrió el proceso",
        tipo=buzon.TIPO_INCIDENCIA,
        origen=buzon.ORIGEN_BOT,
        titulo="Facturas sin fecha de radicación",
        descripcion="La regla R-07 encontró 3 facturas sin fecha.",
        categoria="ARCHIVO",
        gravedad="MEDIA",
        bot="Libro de Cartera",
        regla="R-07",
        estado=estado,
    )
    db.add(fila)
    db.commit()
    db.refresh(fila)
    return fila


# ─── 1 y 2. La pantalla vieja cierra con la MISMA regla del Buzón ──────────


@pytest.mark.parametrize("estado", ["RESUELTA", "DESCARTADA", "VERIFICADA"])
@pytest.mark.parametrize("nota", [None, "", "   ", "ok"])
def test_sin_nota_no_se_cierra_un_reporte(entrar, gestor, admin, db_session, estado, nota):
    """Desde «Sugerencias» se resolvía o descartaba sin escribir nada."""
    sid = _reportar(entrar(gestor))["id"]
    r = entrar(admin).put(f"/admin/sugerencias/{sid}", json={"estado": estado, "nota_admin": nota})
    assert r.status_code == 400
    assert r.json()["detail"] == SIN_NOTA
    fila = db_session.get(SugerenciaRecord, sid)
    assert fila.estado == "ABIERTA"
    assert not (fila.nota_admin or "").strip(), "no se cambió nada, tampoco el seguimiento"


def test_un_aviso_de_un_bot_tampoco_se_cierra_sin_nota(entrar, admin, db_session):
    """Son las mismas filas del Buzón: se descartó uno sin nota desde aquí."""
    aviso = _aviso_de_bot(db_session, admin.email)
    r = entrar(admin).put(f"/admin/sugerencias/{aviso.id}", json={"estado": "DESCARTADA"})
    assert r.status_code == 400
    assert r.json()["detail"] == SIN_NOTA
    db_session.refresh(aviso)
    assert aviso.estado == "ABIERTA"


def test_con_la_nota_se_resuelve_y_queda_quien_y_cuando(entrar, gestor, admin, db_session):
    sid = _reportar(entrar(gestor))["id"]
    r = entrar(admin).put(
        f"/admin/sugerencias/{sid}",
        json={"estado": "RESUELTA", "nota_admin": "Se corrigió el botón."},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["estado"] == "RESUELTA"
    assert d["resuelto_por"] == admin.email
    assert d["resuelto_en"]
    assert d["nota_admin"].endswith(f"{admin.email} → RESUELTA: Se corrigió el botón.")


def test_en_revision_no_pide_nota_y_deja_rastro(entrar, gestor, admin):
    sid = _reportar(entrar(gestor))["id"]
    r = entrar(admin).put(f"/admin/sugerencias/{sid}", json={"estado": "EN_REVISION"})
    assert r.status_code == 200
    assert r.json()["estado"] == "EN_REVISION"
    assert "→ EN_REVISION" in r.json()["nota_admin"]


def test_el_estado_que_no_existe_se_dice_en_claro(entrar, gestor, admin):
    sid = _reportar(entrar(gestor))["id"]
    r = entrar(admin).put(f"/admin/sugerencias/{sid}", json={"estado": "CERRADISIMA"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Ese estado no existe en el buzón."


def test_el_reporte_que_no_existe_se_dice_en_claro(entrar, admin):
    r = entrar(admin).put("/admin/sugerencias/99999", json={"estado": "EN_REVISION"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Ese reporte no existe."


def test_la_lista_de_administracion_sigue_siendo_solo_de_administracion(
    entrar, gestor, coordinacion
):
    for quien in (gestor, coordinacion):
        c = entrar(quien)
        assert c.get("/admin/sugerencias").status_code == 403
        assert c.put("/admin/sugerencias/1", json={"estado": "EN_REVISION"}).status_code == 403


# ─── 9. Un reporte resuelto se puede volver a abrir ────────────────────────


@pytest.mark.parametrize("ruta", ["/admin/sugerencias/{id}", "/buzon/{id}"])
def test_volver_a_abrir_quita_la_marca_de_resuelto_y_no_borra_el_seguimiento(
    entrar, gestor, admin, db_session, ruta
):
    sid = _reportar(entrar(gestor))["id"]
    c = entrar(admin)
    nota = "nota_admin" if "admin" in ruta else "nota"
    donde = ruta.format(id=sid)
    assert c.put(donde, json={"estado": "RESUELTA", nota: "Ya quedó."}).status_code == 200
    fila = db_session.get(SugerenciaRecord, sid)
    db_session.refresh(fila)
    assert fila.resuelto_en is not None and fila.resuelto_por == admin.email

    assert c.put(donde, json={"estado": "ABIERTA", nota: ""}).status_code == 200
    db_session.refresh(fila)
    assert fila.estado == "ABIERTA"
    assert fila.resuelto_en is None and fila.resuelto_por is None
    renglones = fila.nota_admin.splitlines()
    assert len(renglones) == 2, "el seguimiento se suma, no se reemplaza"
    assert "→ RESUELTA: Ya quedó." in renglones[0]
    assert renglones[1].endswith("→ ABIERTA")


# ─── 3. La hora ────────────────────────────────────────────────────────────


def test_las_fechas_viajan_con_su_zona(entrar, gestor, admin):
    """Sin zona, el navegador las tomaba por hora local: 5:41 p. m. salía como
    «10:41 p. m.»."""
    creado = _reportar(entrar(gestor))
    assert creado["creado_en"].endswith("+00:00")
    c = entrar(admin)
    c.put(
        f"/admin/sugerencias/{creado['id']}",
        json={"estado": "RESUELTA", "nota_admin": "Corregido."},
    )
    fila = c.get("/admin/sugerencias").json()["items"][0]
    assert fila["creado_en"].endswith("+00:00")
    assert fila["resuelto_en"].endswith("+00:00")
    mio = entrar(gestor).get("/sugerencias/yo").json()["items"][0]
    assert mio["creado_en"].endswith("+00:00")


def test_un_reporte_sin_fecha_no_revienta(entrar, admin):
    assert buzon.para_la_pantalla(None) is None


# ─── 4. «Mis reportes» ─────────────────────────────────────────────────────


def test_mis_reportes_trae_el_estado_en_claro_y_lo_que_le_contestaron(
    entrar, gestor, admin, db_session
):
    db_session.add(_persona(2, admin.email, admin.nombre, admin.rol))
    db_session.commit()
    sid = _reportar(entrar(gestor), titulo="No deja guardar la glosa")["id"]
    c = entrar(admin)
    c.put(f"/admin/sugerencias/{sid}", json={"estado": "EN_REVISION"})
    c.put(
        f"/admin/sugerencias/{sid}",
        json={"estado": "RESUELTA", "nota_admin": "Se corrigió en la versión de hoy."},
    )

    r = entrar(gestor).get("/sugerencias/yo")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == 1
    mio = d["items"][0]
    assert mio["titulo"] == "No deja guardar la glosa"
    assert mio["estado"] == "RESUELTA"
    assert mio["estado_en_claro"] == "Resuelta"
    pasos = mio["seguimiento"]
    assert [p["que_paso"] for p in pasos] == ["En revisión", "Resuelta"]
    assert all(p["quien"] == "Administración de Prueba" for p in pasos)
    assert pasos[0]["nota"] == ""
    assert pasos[1]["nota"] == "Se corrigió en la versión de hoy."
    assert all(p["cuando"] for p in pasos)


def test_mis_reportes_no_muestra_correos_ni_lo_de_administracion(entrar, gestor, admin):
    """A quien reportó no le viaja el correo de quien le contestó (RF-02). Si la
    cuenta ya no está en el motor, dice «el equipo»."""
    sid = _reportar(entrar(gestor))["id"]
    entrar(admin).put(
        f"/admin/sugerencias/{sid}",
        json={"estado": "DESCARTADA", "nota_admin": "Ya funciona así a propósito."},
    )
    r = entrar(gestor).get("/sugerencias/yo")
    crudo = r.text
    assert "@" not in crudo, "no debe viajar ningún correo"
    mio = r.json()["items"][0]
    assert set(mio) == {
        "id",
        "creado_en",
        "tipo",
        "titulo",
        "descripcion",
        "estado",
        "estado_en_claro",
        "seguimiento",
    }
    assert mio["seguimiento"] == [
        {
            "cuando": mio["seguimiento"][0]["cuando"],
            "que_paso": "Descartada",
            "quien": "el equipo",
            "nota": "Ya funciona así a propósito.",
        }
    ]


def test_mis_reportes_son_solo_los_mios(entrar, gestor, otro_gestor):
    _reportar(entrar(gestor), titulo="Reporte de la gestora")
    _reportar(entrar(otro_gestor), titulo="Reporte del otro gestor")
    d = entrar(gestor).get("/sugerencias/yo").json()
    assert d["total"] == 1
    assert [i["titulo"] for i in d["items"]] == ["Reporte de la gestora"]


def test_mis_reportes_no_trae_los_avisos_de_los_bots_que_quedaron_a_mi_nombre(
    entrar, admin, db_session
):
    """El aviso de un bot queda a nombre de quien corrió el proceso. No es un
    reporte suyo."""
    _aviso_de_bot(db_session, admin.email)
    _reportar(entrar(admin), titulo="Este sí lo reporté yo")
    d = entrar(admin).get("/sugerencias/yo").json()
    assert d["total"] == 1
    assert [i["titulo"] for i in d["items"]] == ["Este sí lo reporté yo"]


def test_mis_reportes_dice_cuantos_hay_aunque_traiga_menos(entrar, gestor):
    c = entrar(gestor)
    for n in range(3):
        _reportar(c, titulo=f"Reporte número {n}")
    d = c.get("/sugerencias/yo", params={"limit": 2}).json()
    assert d["total"] == 3
    assert len(d["items"]) == 2
    assert d["items"][0]["titulo"] == "Reporte número 2", "primero el más reciente"


def test_mis_reportes_sin_reportes(entrar, gestor):
    assert entrar(gestor).get("/sugerencias/yo").json() == {"total": 0, "items": []}


def test_mis_reportes_aguanta_un_tope_absurdo(entrar, gestor):
    c = entrar(gestor)
    _reportar(c)
    for limite in (0, -5, 100000):
        r = c.get("/sugerencias/yo", params={"limit": limite})
        assert r.status_code == 200
        assert len(r.json()["items"]) == 1


# ─── El seguimiento, renglón por renglón ───────────────────────────────────


def test_el_seguimiento_pone_el_nombre_y_nunca_el_correo():
    nota = (
        "[13/11/2026 09:10] ana@ejemplo.test → EN_REVISION\n"
        "[13/11/2026 09:40] ANA@ejemplo.test → RESUELTA: Listo, ya quedó.\n"
        "\n"
        "[13/11/2026 10:00] Volvió a aparecer en el proceso EU-0007: se reabrió.\n"
        "[13/11/2026 10:05] beto@ejemplo.test la volvió tarea de mejora: para la otra semana\n"
        "Un renglón viejo sin fecha, de ana@ejemplo.test"
    )
    assert buzon.correos_del_seguimiento(nota) == {"ana@ejemplo.test", "beto@ejemplo.test"}
    pasos = buzon.seguimiento(nota, {"ana@ejemplo.test": "Ana"})
    assert pasos == [
        {"cuando": "13/11/2026 09:10", "que_paso": "En revisión", "quien": "Ana", "nota": ""},
        {
            "cuando": "13/11/2026 09:40",
            "que_paso": "Resuelta",
            "quien": "Ana",
            "nota": "Listo, ya quedó.",
        },
        {
            "cuando": "13/11/2026 10:00",
            "que_paso": "",
            "quien": "",
            "nota": "Volvió a aparecer en el proceso EU-0007: se reabrió.",
        },
        {
            "cuando": "13/11/2026 10:05",
            "que_paso": "",
            "quien": "",
            "nota": "el equipo la volvió tarea de mejora: para la otra semana",
        },
        {
            "cuando": "",
            "que_paso": "",
            "quien": "",
            "nota": "Un renglón viejo sin fecha, de Ana",
        },
    ]
    assert "@" not in json.dumps(pasos)


def test_el_seguimiento_vacio():
    assert buzon.seguimiento(None) == []
    assert buzon.seguimiento("   \n  ") == []
    assert buzon.correos_del_seguimiento(None) == set()


def test_el_seguimiento_con_un_estado_que_no_conoce_no_revienta():
    pasos = buzon.seguimiento("[01/01/2026 08:00] x@ejemplo.test → EN_ESPERA: algo")
    assert pasos == [
        {
            "cuando": "01/01/2026 08:00",
            "que_paso": "En espera",
            "quien": "el equipo",
            "nota": "algo",
        }
    ]


# ─── 7. Reportes vacíos o enormes ──────────────────────────────────────────


@pytest.mark.parametrize(
    "cambios",
    [
        {"titulo": "        "},
        {"titulo": "  ab  "},
        {"descripcion": "              "},
        {"descripcion": "   corta   "},
    ],
)
def test_los_espacios_no_cuentan_como_letras(entrar, gestor, db_session, cambios):
    """Un título de solo espacios pasaba, y el reporte quedaba sin título."""
    cuerpo = {
        "tipo": "BUG",
        "titulo": "El botón Guardar no responde",
        "descripcion": "Al tocarlo en Mis glosas no pasa nada.",
    }
    cuerpo.update(cambios)
    r = entrar(gestor).post("/sugerencias", json=cuerpo)
    assert r.status_code == 422
    assert db_session.query(SugerenciaRecord).count() == 0


def test_la_descripcion_tiene_tope(entrar, gestor, db_session):
    """Pasó una de 300.000 letras, y la pantalla la pintaba entera."""
    from app.api.routers.sugerencias import LARGO_DE_LA_DESCRIPCION

    c = entrar(gestor)
    justa = _reportar(c, descripcion="a" * LARGO_DE_LA_DESCRIPCION)
    assert len(justa["descripcion"]) == LARGO_DE_LA_DESCRIPCION
    r = c.post(
        "/sugerencias",
        json={
            "tipo": "BUG",
            "titulo": "Una descripción enorme",
            "descripcion": "a" * (LARGO_DE_LA_DESCRIPCION + 1),
        },
    )
    assert r.status_code == 422
    assert db_session.query(SugerenciaRecord).count() == 1


def test_el_reporte_se_guarda_sin_los_espacios_de_los_bordes(entrar, gestor):
    d = _reportar(
        entrar(gestor), titulo="   Con espacios   ", descripcion="\n  Diez letras o más.  \n"
    )
    assert d["titulo"] == "Con espacios"
    assert d["descripcion"] == "Diez letras o más."


def test_la_pantalla_desde_la_que_se_reporta_tiene_tope(entrar, gestor):
    """La columna guarda 120 letras."""
    c = entrar(gestor)
    assert _reportar(c, pagina="/" + "a" * 119)["pagina"] == "/" + "a" * 119
    r = c.post(
        "/sugerencias",
        json={
            "tipo": "BUG",
            "titulo": "Dirección larguísima",
            "descripcion": "La dirección no cabe en la columna.",
            "pagina": "/" + "a" * 120,
        },
    )
    assert r.status_code == 422


def test_el_reporte_guarda_la_glosa_que_tenia_abierta_y_el_buzon_la_muestra(
    entrar, gestor, coordinacion
):
    """El enlace a la glosa nunca salía: la ventana no la mandaba."""
    creado = _reportar(entrar(gestor), glosa_id=7913)
    assert creado["glosa_id"] == 7913
    fila = entrar(coordinacion).get("/buzon", params={"origen": "HUMANO"}).json()["items"][0]
    assert fila["glosa_id"] == 7913
    assert fila["pagina"] == "/clasica#mis-glosas"


# ─── 2 y 8. El Buzón con lo del equipo: cuenta aparte y dice si hay más ────


def test_el_resumen_cuenta_aparte_lo_que_reporto_la_gente(entrar, gestor, admin, db_session):
    """«Abiertas» sumaba los avisos de los bots, y «Top reportador» decía
    «admin · 6 reportes» con 1 reporte suyo y 5 avisos."""
    for _ in range(5):
        _aviso_de_bot(db_session, admin.email)
    _aviso_de_bot(db_session, admin.email, estado="RESUELTA")
    c = entrar(gestor)
    ids = [_reportar(c, titulo=f"Reporte {n} del equipo")["id"] for n in range(4)]
    a = entrar(admin)
    a.put(f"/buzon/{ids[0]}", json={"estado": "EN_REVISION", "nota": ""})
    a.put(f"/buzon/{ids[1]}", json={"estado": "RESUELTA", "nota": "Corregido."})
    a.put(f"/buzon/{ids[2]}", json={"estado": "DESCARTADA", "nota": "No aplica."})

    r = a.get("/buzon", params={"origen": "HUMANO", "estado": ""}).json()
    assert r["resumen"]["total"] == 10, "el resumen general sigue contando todo"
    assert r["resumen"]["de_personas"] == {
        "total": 4,
        "ABIERTA": 1,
        "EN_REVISION": 1,
        "RESUELTA": 1,
        "DESCARTADA": 1,
        "VERIFICADA": 0,
    }
    assert r["total"] == 4
    assert all(i["origen"] != "BOT" for i in r["items"])
    assert len(r["items"]) == 4


def test_el_buzon_dice_cuantas_hay_aunque_la_lista_traiga_el_tope(
    entrar, coordinacion, db_session, monkeypatch
):
    """La lista traía 200 y callaba si había más."""
    monkeypatch.setattr(buzon, "TOPE_DE_LA_LISTA", 3)
    db_session.add_all(
        [
            SugerenciaRecord(
                autor_email="gestora@ejemplo.test",
                autor_nombre="Gestora de Prueba",
                tipo="IDEA",
                titulo=f"Idea número {n}",
                descripcion="Una idea para mejorar el motor.",
                estado="ABIERTA",
            )
            for n in range(5)
        ]
    )
    db_session.commit()
    _aviso_de_bot(db_session, "administra@ejemplo.test")
    c = entrar(coordinacion)

    del_equipo = c.get("/buzon", params={"origen": "HUMANO", "estado": "ABIERTOS"}).json()
    assert del_equipo["total"] == 5
    assert del_equipo["tope"] == 3

    todo = c.get("/buzon", params={"estado": "ABIERTOS"}).json()
    assert todo["total"] == 6, "sin el filtro cuenta también el aviso del bot"

    de_bots = c.get("/buzon", params={"origen": "BOT", "estado": "ABIERTOS"}).json()
    assert de_bots["total"] == 1 and len(de_bots["items"]) == 1


def test_la_cuenta_y_la_lista_usan_los_mismos_filtros(db_session):
    _aviso_de_bot(db_session, "administra@ejemplo.test")
    _aviso_de_bot(db_session, "administra@ejemplo.test", estado="DESCARTADA")
    db_session.add(
        SugerenciaRecord(
            autor_email="gestora@ejemplo.test",
            tipo="BUG",
            titulo="Un fallo del equipo",
            descripcion="Algo no funciona en la pantalla.",
            estado="RESUELTA",
        )
    )
    db_session.commit()
    for filtros in (
        {},
        {"estado": "ABIERTOS"},
        {"estado": "DESCARTADA"},
        {"origen": "HUMANO"},
        {"origen": "BOT", "estado": "ABIERTOS"},
        {"categoria": "ARCHIVO"},
        {"gravedad": "ALTA"},
        {"solo_tareas": True},
    ):
        assert buzon.cuantas(db_session, **filtros) == len(buzon.listar(db_session, **filtros)), (
            filtros
        )
