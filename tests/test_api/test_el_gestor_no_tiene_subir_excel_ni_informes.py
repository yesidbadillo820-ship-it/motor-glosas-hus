"""El gestor no tiene «Subir Excel» ni «Informes» (20-11-2026, PN-63).

Yesid, con capturas del menú de un gestor: «Opciones que deben ocultarse al
Gestor: Subir Excel. Informes.» y «No basta con ocultar botones visualmente.
Verifica que las rutas, acciones y funcionalidades también estén protegidas
cuando corresponda».

Lo que se cuida aquí:
- en el menú, el gestor no tiene esas dos entradas ni sus pestañas, y los demás
  roles las conservan como estaban;
- las rutas de esas pantallas le responden 403 al gestor, con un motivo claro,
  aunque las llame a mano; coordinación, administración y consulta siguen como
  antes;
- Salud Total ya no está en «En prueba» (PN-64).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import NO_ES_DEL_GESTOR
from app.database import get_db
from app.models.db import Base, UsuarioRecord

V2_BASE = (Path(__file__).resolve().parents[2] / "static" / "v2" / "v2-base.js").read_text(
    encoding="utf-8"
)
CLASICA = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
    encoding="utf-8"
)


def _renglones() -> dict[str, str]:
    """Los renglones de MENU (static/v2/v2-base.js), por pantalla."""
    menu = V2_BASE[V2_BASE.index("var MENU = [") : V2_BASE.index("V2.MENU = MENU")]
    return {m.group(1): m.group(0) for m in re.finditer(r"\{ id: '([\w-]+)'[^}]*\}", menu)}


def _ve(renglon: str, rol: str) -> bool:
    """La regla de `veLaHerramienta` (v2-base.js), leída del renglón."""
    coord = rol in ("SUPER_ADMIN", "COORDINADOR")
    if "quien: 'admin'" in renglon:
        return rol == "SUPER_ADMIN"
    if "quien: 'coord'" in renglon:
        return coord
    if "enExpediente: true" in renglon and coord:
        return False
    if rol == "AUDITOR":
        return "gestor: true" in renglon or "todos: true" in renglon
    if "sinConsulta: true" in renglon and rol == "VIEWER":
        return False
    return True


def _usuario(rol: str, email: str) -> UsuarioRecord:
    return UsuarioRecord(
        id=abs(hash(email)) % 10000 + 1, email=email, nombre=email, rol=rol, activo=1
    )


GESTOR = _usuario("AUDITOR", "gestor@hus.test")
COORD = _usuario("COORDINADOR", "coord@hus.test")
ADMIN = _usuario("SUPER_ADMIN", "admin@hus.test")
CONSULTA = _usuario("VIEWER", "consulta@hus.test")


@pytest.fixture
def como():
    from app.api.deps import get_usuario_actual
    from app.main import app

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()

    def _cliente(usuario):
        app.dependency_overrides[get_db] = lambda: sesion
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    yield _cliente
    app.dependency_overrides.clear()
    sesion.close()
    engine.dispose()


#: Las rutas de «Subir Excel» (el Libro de Cartera y la Importación masiva) y de
#: «Informes» que el gestor podía llamar antes.
RUTAS_QUE_YA_NO_SON_DEL_GESTOR = [
    ("GET", "/entrada-unica/procesos", None),
    ("GET", "/entrada-unica/procesos/1", None),
    ("GET", "/entrada-unica/procesos/1/reporte", None),
    ("GET", "/entrada-unica/procesos/1/envios", None),
    ("POST", "/glosas/importar-masiva/preview", {"texto_excel": "x"}),
    ("POST", "/glosas/importar-masiva", {"texto_excel": "x"}),
    ("POST", "/glosas/importar-masiva/dedupe-check", {"texto_excel": "x"}),
    ("GET", "/glosas/importar-masiva/lotes", None),
    ("GET", "/glosas/importar-masiva/lote/x/status", None),
    ("GET", "/informes/gestion", None),
    ("GET", "/informes/gestion.xlsx", None),
    ("GET", "/informes/ejecutivo-mensual?year=2026&month=9", None),
]


class TestLasRutas:
    @pytest.mark.parametrize("metodo,ruta,cuerpo", RUTAS_QUE_YA_NO_SON_DEL_GESTOR)
    def test_al_gestor_le_dicen_que_no_es_suya(self, como, metodo, ruta, cuerpo):
        r = como(GESTOR).request(metodo, ruta, json=cuerpo)
        assert r.status_code == 403, (ruta, r.text)
        assert r.json()["detail"] == NO_ES_DEL_GESTOR

    @pytest.mark.parametrize("quien", [COORD, ADMIN], ids=["coordinacion", "administracion"])
    @pytest.mark.parametrize("metodo,ruta,cuerpo", RUTAS_QUE_YA_NO_SON_DEL_GESTOR)
    def test_coordinacion_y_administracion_las_conservan(self, como, quien, metodo, ruta, cuerpo):
        """Lo que respondan depende de los datos (404 si no existe el proceso), pero
        nunca que no tienen permiso."""
        r = como(quien).request(metodo, ruta, json=cuerpo)
        assert r.status_code != 403, (ruta, r.text)

    def test_consulta_sigue_viendo_los_informes_como_antes(self, como):
        assert como(CONSULTA).get("/informes/gestion").status_code == 200
        assert como(CONSULTA).get("/glosas/importar-masiva/lotes").status_code == 200

    def test_lo_demas_del_gestor_sigue_abierto(self, como):
        """No se le tocan otras pantallas: la bandeja y la radicación le responden."""
        assert como(GESTOR).get("/radicacion/listas").status_code == 200
        assert como(GESTOR).get("/radicacion/cola").status_code == 200


class TestElMenu:
    @pytest.mark.parametrize("pantalla", ["entrada", "importacion-masiva", "informes"])
    def test_el_gestor_no_las_tiene(self, pantalla):
        renglon = _renglones()[pantalla]
        assert not _ve(renglon, "AUDITOR"), pantalla
        assert _ve(renglon, "COORDINADOR") and _ve(renglon, "SUPER_ADMIN"), pantalla

    def test_consulta_conserva_informes(self):
        assert _ve(_renglones()["informes"], "VIEWER")

    def test_el_gestor_conserva_sus_pantallas_de_trabajo(self):
        for pantalla in ("bandeja", "analizar", "radicar", "objeciones-dgh", "salud-total"):
            assert _ve(_renglones()[pantalla], "AUDITOR"), pantalla

    def test_salud_total_ya_no_esta_en_prueba(self):
        """PN-64: «Salud Total es una entidad que debe operar normalmente»."""
        renglon = _renglones()["salud-total"]
        assert "g: 'enviar'" in renglon
        assert "prueba: true" not in renglon and "experimental" not in renglon


def _funcion(nombre: str) -> str:
    """El cuerpo de una función de v2-base.js (las del módulo van con dos espacios)."""
    i = V2_BASE.index(f"  function {nombre}(")
    return V2_BASE[i : V2_BASE.index("\n  }\n", i)]


class TestLaDireccionTampocoSeLaAbre:
    """20-11-2026, en la prueba en vivo: la gestora escribió #/entrada en la
    dirección y la página le pintó «Subir Excel». El motor sí le negaba todo
    (403), pero «No basta con ocultar botones visualmente»: lo que el menú no le
    da al gestor tampoco se le abre a mano."""

    def test_el_enrutador_aplica_la_regla_del_menu_antes_de_pintar(self):
        f = _funcion("mostrarLaDeLaDireccion")
        guarda = f.index("sesion.rol === 'AUDITOR' && delMenu && !veLaHerramienta(delMenu)")
        assert guarda < f.index("def.mostrar(cont, d.params)")
        assert guarda < f.index("V2.contarUso(d.id)")
        assert "noEsDelGestor(cont, delMenu)" in f

    def test_solo_cambia_para_el_gestor(self):
        """Coordinación abre «Mi día» desde «Expediente» aunque no esté en su
        menú (`enExpediente`): la regla nueva no le toca nada."""
        f = _funcion("mostrarLaDeLaDireccion")
        assert f.count("veLaHerramienta(") == 1
        assert "sesion.rol === 'AUDITOR' &&" in f

    def test_le_dice_el_motivo_y_lo_lleva_al_inicio(self):
        f = _funcion("noEsDelGestor")
        assert "Esta función es de coordinación y administración" in f
        assert "Esta función es de administración" in f
        assert "El gestor no la tiene." in f
        assert 'href="#/inicio"' in f
        assert 'role="alert"' in f
        # La pantalla de siempre no se queda abierta al lado, en su marco.
        assert "V2.marcos.esconder()" in f

    @pytest.mark.parametrize(
        "pantalla", ["entrada", "importacion-masiva", "informes", "mando", "dashboard"]
    )
    def test_las_que_quedan_cerradas_por_la_direccion(self, pantalla):
        """Son las de «Subir Excel» e «Informes»: el gestor no las ve, así que
        la guarda del enrutador las cierra también por la dirección."""
        assert not _ve(_renglones()[pantalla], "AUDITOR"), pantalla

    def test_la_pagina_de_siempre_tampoco_le_abre_la_importacion_masiva(self):
        """La página de siempre se abre dentro de la nueva (?embebida=1) y lee
        su #… al cargar (irAPanel): sin esto, #importacion-masiva le abría el
        panel escondido."""
        i = CLASICA.index("function tab(btn,id){")
        cuerpo = CLASICA[i : CLASICA.index("\n}\n", i)]
        guarda = cuerpo.index(
            "id === 'importacion-masiva' && (USER_ROL || '').toUpperCase() === 'AUDITOR'"
        )
        assert guarda < cuerpo.index("panel.classList.add('active')")
        assert "el gestor no la tiene" in cuerpo[guarda : guarda + 400]
