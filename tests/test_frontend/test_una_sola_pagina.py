"""Una sola página: las pantallas de siempre se abren dentro de la nueva (30-10-2026).

Yesid, con la página nueva abierta: «no quiero que si le doy analizar glosa se
salga y me lleve a otro lado quiero una fusion, union todo en una sola pagina
la unica que van a otras paginas son PREAUDITORIA Y IMPORTAR RECEPCION ESTA
ULTIMA ME GUSTARIA FUSIONARLA, UNIFICARLA Y QUE SE VEA MEJOR TODO EN UNA SOLA
PAGINA» (PN-18 en `docs/DECISIONES_DEL_AUDITOR.md`).

Cómo quedó:
- `static/v2/v2-embebidas.js` muestra la página de siempre (y la de la
  recepción) en un marco DENTRO de la nueva, con la dirección de la nueva
  (#/analizar, #/conciliacion…);
- `static/embebida.js` es el puente: dentro del marco, cada página esconde su
  cabecera y su menú y habla con la nueva solo con mensajes del mismo origen;
- solo `/clasica` y `/importar-recepcion` se dejan meter en un marco, y solo del
  mismo motor (SAMEORIGIN); lo demás sigue con DENY.

PN-20 (30-10-2026), Yesid: «AUN SALEN LAS DOS PAGINAS Y LA IDEA ES QUE SALGA
SOLO UNA, UNA Y NO MAS». Desde ese día esas dos solo se abren dentro de la
principal (con `?embebida=1`): solas, el motor lleva a `/` y a esa pantalla. Y
con la foto de dos botones, «ME GUSTARIA QUE ESTOS BOTONES ESTEN EN» el menú:
Glosas ADRES y Normatividad (Res. 2284) subieron.

Aquí se prueba eso por el texto, y en un navegador de verdad: el menú abre
cada pantalla sin salir de `/`, cambiar de pantalla no recarga el marco, un
enlace viejo (/#vencimientos) se abre dentro, la recepción tiene su marco, el
modo oscuro llega adentro y, si la sesión se cae adentro, la clave se pide
afuera.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from test_la_pagina_se_recarga_sola import _guion_en_el_navegador, motor_de_prueba  # noqa: F401
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
CLASICA = (STATIC / "index.html").read_text(encoding="utf-8")
RECEPCION = (STATIC / "importar-recepcion.html").read_text(encoding="utf-8")
PUENTE = (STATIC / "embebida.js").read_text(encoding="utf-8")
FESTIVOS = (STATIC / "temas-festivos.js").read_text(encoding="utf-8")
V2_HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
V2_BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
MARCOS = (STATIC / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")


# ── Las cabeceras ────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def cliente():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("ruta", ["/clasica?embebida=1", "/importar-recepcion?embebida=1"])
def test_solo_el_motor_puede_meter_estas_dos_en_un_marco(cliente, ruta):
    r = cliente.get(ruta)
    assert r.status_code == 200
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert r.headers["Content-Security-Policy"] == "frame-ancestors 'self'"


@pytest.mark.parametrize("ruta", ["/", "/v2", "/preauditoria", "/health"])
def test_lo_demas_sigue_sin_poderse_meter_en_un_marco(cliente, ruta):
    """El riesgo que tapa el DENY (un sitio ajeno que mete el portal en su
    marco y le roba un clic al auditor) sigue tapado en todo lo demás."""
    assert cliente.get(ruta).headers["X-Frame-Options"] == "DENY"


def test_importar_masiva_se_abre_dentro_de_la_principal(cliente):
    r = cliente.get("/importar-masiva", follow_redirects=False)
    assert r.headers["location"] == "/#/importacion-masiva"


@pytest.mark.parametrize(
    "ruta, destino",
    [
        ("/clasica", "/"),
        # La principal lleva /?tab=… y /?responder=… a su pantalla (v2-base.js);
        # el #… de /clasica#vencimientos lo conserva el navegador.
        ("/clasica?tab=analizar", "/?tab=analizar"),
        ("/clasica?responder=12", "/?responder=12"),
        ("/importar-recepcion", "/#/importar-recepcion"),
    ],
)
def test_solas_ya_no_se_abren_llevan_a_la_principal(cliente, ruta, destino):
    """PN-20: «AUN SALEN LAS DOS PAGINAS Y LA IDEA ES QUE SALGA SOLO UNA»."""
    r = cliente.get(ruta, follow_redirects=False)
    assert r.status_code == 302, ruta
    assert r.headers["location"] == destino


def test_la_principal_ya_no_ofrece_la_pagina_de_siempre():
    assert "Página de siempre" not in V2_HTML
    assert 'href="/clasica"' not in V2_HTML
    manifiesto = (STATIC / "manifest.webmanifest").read_text(encoding="utf-8")
    assert "/clasica" not in manifiesto and '"url": "/#/analizar"' in manifiesto


def test_los_botones_de_adentro_que_llevan_a_otra_pagina_pasan_por_afuera():
    """Un onclick con location.href, adentro, cargaba la otra página en el
    marco: ahora /importar-recepcion sola lleva a /, que no se deja meter en
    un marco. EMBEBIDA.ir se la pasa a la de afuera."""
    assert "ir: function (url) {" in PUENTE
    assert "if (activa) api.avisar('abrir', { url: url });" in PUENTE
    for llamada in (
        "EMBEBIDA.ir('/importar-recepcion')",
        "EMBEBIDA.ir('/importar-masiva')",
        "EMBEBIDA.ir('/preauditoria')",
        "EMBEBIDA.ir(\\'/importar-recepcion\\')",
    ):
        assert llamada in CLASICA, llamada
    # Solo quedan los dos del menú lateral, que adentro no se ve. Desde el
    # 16-12-2026 (#1538) aplicarRestriccionesRol() ya no los reconoce por ese
    # texto: lee la pantalla de cada botón con snPantallaDe(), que a estos dos
    # no les encuentra ninguna, y los deja como están.
    sueltos = re.findall(r"location\.href\s*=\s*\\?'/(?:importar|preauditoria)", CLASICA)
    assert len(sueltos) == 2, sueltos
    restricciones = CLASICA[CLASICA.index("function aplicarRestriccionesRol(") :]
    restricciones = restricciones[: restricciones.index("\n}\n")]
    assert "var tab = snPantallaDe(btn);" in restricciones
    assert "if(!tab) return;" in restricciones


# ── El menú de la nueva ya no sale ───────────────────────────────────────


def _menu_v2() -> str:
    """El menú de la nueva. Desde el 09-11-2026 (PN-26) va por etapas y lo pinta
    v2-base.js (pintarMenu) con la lista MENU: en v2.html queda solo su lugar."""
    bloque = V2_BASE[V2_BASE.index("var MENU = [") :]
    return bloque[: bloque.index("];")]


def _de_siempre() -> set[str]:
    bloque = MARCOS[MARCOS.index("var DE_SIEMPRE = {") :]
    bloque = bloque[: bloque.index("};")]
    return set(re.findall(r"^\s+'?([\w-]+)'?:", bloque, re.M))


def _del_menu() -> set[str]:
    return set(re.findall(r"\{ id: '([\w-]+)'", _menu_v2()))


def _renglones() -> dict[str, str]:
    return {m.group(1): m.group(0) for m in re.finditer(r"\{ id: '([\w-]+)'[^}]*\}", _menu_v2())}


def test_el_menu_no_lleva_a_la_pagina_de_siempre():
    menu = _menu_v2()
    assert "/clasica" not in menu
    # La única que sale es la pre-auditoría, que va en su página (PN-13).
    afuera = re.findall(r"href: '([^']+)'", menu)
    assert afuera == ["/preauditoria"], afuera
    item = V2_BASE[V2_BASE.index("function itemDelMenu") :][:1400]
    assert item.count("↗") == 1 and "if (h.href)" in item
    assert "CLASICA" not in item and "/clasica" not in item
    assert "data-icono=" not in V2_HTML[V2_HTML.index('<nav class="sn-lista"') :][:900]


def test_cada_pantalla_del_menu_tiene_quien_la_muestre():
    """Una pantalla del menú que nadie registra cae en Inicio sin avisar."""
    registradas = set()
    for archivo in (STATIC / "v2").glob("*.js"):
        texto = archivo.read_text(encoding="utf-8")
        registradas |= set(re.findall(r"V2\.pantalla\('([\w-]+)'", texto))
    for pantalla, renglon in _renglones().items():
        if "href: '" in renglon:
            continue  # se abre en su página: la pre-auditoría (PN-13)
        if "propia: true" in renglon:
            assert pantalla in registradas, pantalla
        else:
            assert pantalla in _de_siempre() or pantalla in _del_menu(), pantalla
    # Las de siempre del menú las registra v2-embebidas.js, cada una en su marco.
    assert "if (!h.propia) DE_SIEMPRE[h.id] = h.t;" in MARCOS
    assert "(V2.MENU || []).forEach(function (h) {" in MARCOS
    assert "V2.pantalla('importar-recepcion'" in MARCOS


def test_el_menu_va_por_etapas():
    """PN-26 (09-11-2026). Yesid, con el menú en la mano: «siento que es muchas
    rutas muchas cosas y avaces llegan a confundir». Vio la maqueta del menú por
    etapas y dijo: «dale, arranca con la fase 1, me gusta y sigue con todas las
    demas implementaciones». El menú sigue el camino del trabajo, y abajo van
    plegados «Administración» y «En prueba». Reemplaza el orden de PN-19 y
    PN-20: las pantallas son las mismas."""
    etapas = V2_BASE[V2_BASE.index("var ETAPAS = [") :]
    etapas = etapas[: etapas.index("];")]
    assert re.findall(r"\{ id: '(\w+)'", etapas) == [
        "inicio",
        "recibir",
        "responder",
        "enviar",
        "cerrar",
        "facturas",
        "consultar",
        "informes",
        "admin",
        "prueba",
    ]
    assert re.findall(r"n: '(\d)', t: '([^']+)'", etapas) == [
        ("1", "Recibir"),
        ("2", "Responder"),
        ("3", "Enviar"),
        ("4", "Cerrar"),
        ("5", "Facturas nuevas"),
        ("6", "Consultar"),
        ("7", "Informes"),
    ]
    assert "t: 'Administración', ico: 'ajustes', plegable: true" in etapas
    assert "t: 'En prueba', ico: 'matraz', plegable: true" in etapas
    por_etapa: dict[str, list[str]] = {}
    for pantalla, etapa in re.findall(r"\{ id: '([\w-]+)', g: '(\w+)'", _menu_v2()):
        por_etapa.setdefault(etapa, []).append(pantalla)
    assert por_etapa == {
        "inicio": ["inicio", "mi-dia", "mi-desempeno"],
        "recibir": ["entrada", "importar-recepcion", "importacion-masiva", "buzon"],
        # «agente» desde el 17-12-2026 (G-80, Fase 5 del agente de IA): su pantalla.
        "responder": ["bandeja", "mis-glosas", "vencimientos", "historial", "analizar", "agente"],
        "enviar": [
            "objeciones-dgh",
            # 20-11-2026 (PN-66): «Qué hacer», la primera de «Radicar respuestas».
            "radicar-tareas",
            "radicar-entidades",
            "radicar",
            "automatizacion",
            "glosas-adres",
            # 20-11-2026 (PN-64): Salud Total opera como las demás entidades.
            "salud-total",
        ],
        "cerrar": ["conciliacion", "plazos"],
        "facturas": ["preauditoria", "radicar-facturas", "validador", "validador-adres"],
        # «normas» desde el 11-11-2026: la biblioteca salió del liquidador y es
        # la segunda pestaña de «Tarifas y normas» (P-188).
        "consultar": ["consulta-normativa", "normas", "contratos", "malla", "soportes"],
        "informes": ["informes", "mando", "dashboard"],
        # «mi-cuenta» desde el 12-11-2026 (PN-33): lo personal salió de
        # «Usuarios» y es la primera pestaña de «Configuración».
        "admin": [
            "mi-cuenta",
            "usuarios",
            "audit",
            "papelera",
            "expediente",
            "admin-sugerencias",
            "diagnostico",
        ],
        "prueba": ["pre-auditoria"],
    }, por_etapa
    # Los nombres que ya no se confunden: radicar facturas nuevas no es lo mismo
    # que radicar las respuestas a las glosas.
    for renglon in (
        "{ id: 'radicar-facturas', g: 'facturas', t: 'Radicar facturas nuevas',",
        "{ id: 'radicar-entidades', g: 'enviar', t: 'Radicar respuestas por entidad',",
        "{ id: 'radicar', g: 'enviar', t: 'Radicar respuestas en portales',",
        "{ id: 'pre-auditoria', g: 'prueba', t: 'Pre-auditoría antes de facturar',",
    ):
        assert renglon in _menu_v2(), renglon
    assert "MAS_HERRAMIENTAS" not in V2_BASE and "MAS_HERRAMIENTAS" not in MARCOS


def _ve(renglon: str, rol: str) -> bool:
    """La regla de veLaHerramienta (v2-base.js), leída del renglón de MENU."""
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


def test_cada_quien_ve_las_mismas_pantallas_que_antes():
    """Antes del 09-11-2026 eran 12 arriba (11 sin «Importar recepción», que es de
    coordinación) y en «Más herramientas» 24 para administración, 22 para
    coordinación, 17 para el gestor y 20 para consulta. Por etapas son las
    mismas: ni una más ni una menos para nadie.

    11-11-2026 (RF-14, Yesid: «Sigue con todos los arreglos»): consulta tiene
    una menos, «Radicar facturas nuevas». Es una pantalla de trabajo: le salía
    en el menú y adentro, «No se pudo cargar. Se requiere rol AUDITOR o
    superior».

    11-11-2026 (PN-28, Yesid: «dale, arregle los diez y siga con Consultar»):
    y dos menos, las dos pestañas de «Validadores». Le pasaba lo mismo después
    de escoger los archivos.

    11-11-2026 (PN-29, Yesid: «dale, arregle los diez y siga con Informes»):
    todos tienen una más, «Normas». No es una pantalla nueva: es la biblioteca
    que estaba al fondo de «Normatividad (Res. 2284)», ahora como pestaña de
    «Tarifas y normas».

    12-11-2026 (PN-33, Yesid: «dale, arregle todos y siga con el siguiente
    botón»): consulta tiene una menos, «Analizar glosa». La pantalla le abría
    completa, con un aviso rojo de permiso, y el motor le negaba el análisis.

    Ese mismo día todos ganan una, «Mi cuenta»: el tema, los atajos, las
    vacaciones y la doble clave, que son de cada persona y estaban dentro de
    «Usuarios», pantalla que el gestor y consulta no tienen.

    Y consulta pierde otra, «Auditoría» (PN-34): el motor nunca le dejó leer
    el registro, así que el botón le abría una tabla vacía y dos avisos de
    error.

    Y otra más, «Papelera» (PN-35, la tarde del 12-11): el motor tampoco se
    la deja mirar, y adentro solo le salía «no tiene permiso». El gestor la
    conserva (31-08, Yesid: «que los gestores tengan permisos para mirar»).

    Y «Salud Total» (PN-37, 13-11): es una pantalla de trabajo, y a consulta el
    motor no le deja ni la vista previa.

    Y el gestor pierde tres (PN-63, 20-11): «Subir Excel» con su Importación
    masiva, e «Informes». Yesid: «Opciones que deben ocultarse al Gestor: Subir
    Excel. Informes.»

    Y el mismo día gestor, coordinación y administración ganan una (PN-66):
    «Qué hacer», la pestaña de tareas de «Radicar respuestas a glosas». Consulta
    no, porque no radica.

    Y el 17-12-2026 (G-80, Fase 5 del agente de IA) gestor, coordinación y
    administración ganan otra: «Agente de IA», la pantalla para lanzar el agente y
    aprobar lo que deja. Consulta no, porque no lanza ni aprueba nada."""
    renglones = list(_renglones().values())
    cuantas = {
        rol: sum(_ve(r, rol) for r in renglones)
        for rol in ("AUDITOR", "COORDINADOR", "SUPER_ADMIN", "VIEWER")
    }
    assert cuantas == {"AUDITOR": 29, "COORDINADOR": 38, "SUPER_ADMIN": 40, "VIEWER": 26}, cuantas
    regla = V2_BASE[V2_BASE.index("function veLaHerramienta") :][:500]
    assert "return !!(h.gestor || h.todos);" in regla
    assert "if (h.sinConsulta && sesion.rol === 'VIEWER') return false;" in regla
    # El orden es el del menú: desde el 20-11-2026 Salud Total está en «3 ·
    # Enviar» (PN-64), antes de «Facturas nuevas», con «Qué hacer» (PN-66).
    assert [p for p, r in _renglones().items() if "sinConsulta: true" in r] == [
        "analizar",
        "agente",
        "radicar-tareas",
        "salud-total",
        "radicar-facturas",
        "validador",
        "validador-adres",
        "papelera",
    ]
    # Las que todos ven son las del menú de arriba de antes (PN-19, PN-20).
    todos = {p for p, r in _renglones().items() if "todos: true" in r}
    assert todos == {
        "inicio",
        "bandeja",
        "plazos",
        "radicar-facturas",
        "analizar",
        "glosas-adres",
        "conciliacion",
        "objeciones-dgh",
        "preauditoria",
        "consulta-normativa",
        "normas",
        "mi-cuenta",
    }, todos
    # Glosas ADRES y Normatividad las ve el gestor (AUDITOR_TABS_PERMITIDAS, PN-20).
    permitidas = CLASICA[CLASICA.index("var AUDITOR_TABS_PERMITIDAS = {") :]
    permitidas = permitidas[: permitidas.index("};")]
    for subio in ("glosas-adres", "consulta-normativa"):
        assert re.search(rf"'{subio}':\s*true", permitidas), subio
    # «Importar recepción» es de coordinación, como en la de siempre.
    assert "quien: 'coord', propia: true" in _renglones()["importar-recepcion"]
    assert "if (id === 'importar-recepcion') return V2.esCoordinacion();" in MARCOS
    # Los dos validadores son de esta página: no van al marco de la de siempre
    # (el del ADRES, desde el 11-11-2026; static/v2/v2-validadores.js).
    for validador in ("validador", "validador-adres"):
        assert "gestor: true, sinConsulta: true, propia: true" in _renglones()[validador]


def _familias() -> list[tuple[list[str], list[str], str]]:
    """(pantallas, pestañas, nombre en el menú) de cada familia de FAMILIAS."""
    bloque = V2_BASE[V2_BASE.index("var FAMILIAS = [") :]
    bloque = bloque[: bloque.index("\n  ];")]
    salida = []
    for m in re.finditer(
        r"\{\s*(?:t: '([^']+)',\s*)?ids: \[([^\]]+)\],\s*pestanas: \[([^\]]+)\],?\s*\}", bloque
    ):
        ids = re.findall(r"'([\w-]+)'", m.group(2))
        pestanas = re.findall(r"'([^']+)'", m.group(3))
        salida.append((ids, pestanas, m.group(1) or ""))
    return salida


def test_las_repetidas_van_juntas_en_pestanas():
    """PN-26, fase 2 (09-11-2026): «sigue con todas las demas implementaciones».
    Lo que es lo mismo con otro filtro va junto: el menú muestra una entrada por
    familia y arriba de la pantalla salen las pestañas. Las direcciones no
    cambian y nadie pierde una pantalla."""
    assert "var MENU_CON_PESTANAS = true;" in V2_BASE
    familias = _familias()
    assert [f[0] for f in familias] == [
        ["inicio", "mi-dia", "mi-desempeno"],
        ["entrada", "importar-recepcion", "importacion-masiva"],
        ["bandeja", "mis-glosas", "vencimientos", "historial"],
        # 20-11-2026 (PN-66): «Qué hacer» va primero; consulta no la tiene y
        # entra, como antes, por «Robots en portales».
        ["radicar-tareas", "radicar", "radicar-entidades", "automatizacion"],
        ["validador", "validador-adres"],
        ["consulta-normativa", "normas"],
        ["contratos", "malla"],
        ["informes", "mando", "dashboard"],
        # 12-11-2026 (PN-33): «Configuración» = «Mi cuenta» + «Usuarios».
        ["mi-cuenta", "usuarios"],
    ]
    assert {f[2] for f in familias} == {
        "",
        "Radicar respuestas a glosas",
        "Validadores",
        "Tarifas y normas",
        "Configuración",
    }
    renglones = _renglones()
    vistas: set[str] = set()
    for ids, pestanas, _ in familias:
        assert len(ids) == len(pestanas), ids
        # Toda la familia vive en la misma etapa del menú, y ninguna pantalla
        # está en dos familias.
        etapas = {re.search(r"g: '(\w+)'", renglones[i]).group(1) for i in ids}
        assert len(etapas) == 1, (ids, etapas)
        assert not vistas & set(ids), ids
        vistas |= set(ids)
    # La fila de pestañas y el menú usan la misma regla de quién ve qué.
    pestanas = V2_BASE[V2_BASE.index("function pintarPestanas") :][:1400]
    assert "visiblesDe(f)" in pestanas and "if (visibles.length < 2" in pestanas
    marcar = V2_BASE[V2_BASE.index("function marcarEnElMenu") :][:700]
    assert "var enElMenu = cabezaDe(id);" in marcar
    # 12-11-2026 (PN-36): «Mi día», «Mi desempeño» e «Inteligencia», cuando
    # coordinación las abre desde «Expediente», llevan las pestañas de
    # «Expediente» (ninguna) y no las de «Inicio». Las demás, las suyas.
    assert "pintarPestanas(desdeExpediente ? 'expediente' : id);" in marcar
    assert 'id="v2-pestanas"' in V2_HTML


def test_con_pestanas_el_menu_es_mas_corto_para_cada_rol():
    """En la maqueta aprobada: el gestor ve 16 entradas a la vista y 2 plegadas;
    administración 17 y 8. Las pantallas siguen siendo las mismas: las demás
    están en las pestañas."""
    renglones = _renglones()
    plegadas = {"admin", "prueba"}
    cabezas_por_rol = {}
    for rol in ("AUDITOR", "COORDINADOR", "SUPER_ADMIN", "VIEWER"):
        ve = {p for p, r in renglones.items() if _ve(r, rol)}
        fuera_del_menu = set()
        for ids, _, _ in _familias():
            visibles = [i for i in ids if i in ve]
            fuera_del_menu |= set(visibles[1:])
        en_el_menu = ve - fuera_del_menu
        abajo = {
            p for p in en_el_menu if re.search(r"g: '(\w+)'", renglones[p]).group(1) in plegadas
        }
        cabezas_por_rol[rol] = (len(en_el_menu) - len(abajo), len(abajo))
    # 12-11-2026 (PN-33): el gestor y consulta ganan «Configuración» (su «Mi
    # cuenta») entre las plegadas. Coordinación y administración ya la tenían.
    # 20-11-2026: Salud Total pasa de las plegadas a «3 · Enviar» (PN-64), y el
    # gestor pierde «Subir Excel» e «Informes» (PN-63). «Qué hacer» (PN-66) no
    # suma una entrada: es la primera pestaña de una familia que ya estaba.
    # 17-12-2026 (G-80): «Agente de IA» sí suma una, en «2 · Responder», para todos
    # menos consulta.
    assert cabezas_por_rol == {
        "AUDITOR": (16, 2),
        "COORDINADOR": (19, 5),
        "SUPER_ADMIN": (19, 7),
        # Sin «Radicar facturas nuevas» (RF-14), sin «Validadores» (PN-28) y,
        # desde el 12-11-2026, sin «Analizar glosa» (PN-33), ni «Auditoría»
        # (PN-34) ni «Papelera» (PN-35), que estaban entre las plegadas. Y
        # desde el 13-11-2026 sin «Salud Total» (PN-37), otra de las plegadas.
        "VIEWER": (13, 2),
    }, cabezas_por_rol


def test_ninguna_pantalla_del_menu_de_siempre_queda_por_fuera():
    nav = CLASICA[CLASICA.index('id="sidebar-nav"') :]
    nav = nav[: nav.index("</aside>")]
    ids = set(re.findall(r"sidebarTab\(this,'([\w-]+)'\)", nav))
    faltan = sorted(ids - _de_siempre() - _del_menu())
    assert not faltan, f"Estas pantallas de siempre no se abren dentro de la nueva: {faltan}"


def test_el_menu_se_abre_aqui_mismo():
    item = V2_BASE[V2_BASE.index("function itemDelMenu") :][:1400]
    assert "href=\"#/' + V2.esc(h.id)" in item
    assert "CLASICA" not in item
    assert "href: '/importar-recepcion'" not in V2_BASE


def test_los_enlaces_viejos_se_abren_dentro():
    bloque = V2_BASE[V2_BASE.index("var CLASICA = '/clasica';") :][:1400]
    assert "'#/analizar?responder=' + responder[1]" in bloque
    assert "history.replaceState(null, '', location.pathname + destino)" in bloque
    assert "location.replace(CLASICA" not in V2_BASE
    for archivo in (STATIC / "v2").glob("*.js"):
        texto = archivo.read_text(encoding="utf-8")
        assert not re.search(r"['\"]/[#?]", texto), archivo.name
        assert "CLASICA + '" not in texto, archivo.name


# ── El puente ────────────────────────────────────────────────────────────


def test_el_puente_solo_habla_con_la_pagina_de_afuera_y_del_mismo_origen():
    # Adentro: solo se activa en un marco, y solo se escucha al padre.
    assert "params.get('embebida') === '1' && enMarco" in PUENTE
    assert "e.origin !== window.location.origin || e.source !== window.parent" in PUENTE
    assert (
        "postMessage({ motor: 'embebida', tipo: tipo, datos: datos || null }, window.location.origin)"
        in PUENTE
    )
    assert "'*'" not in PUENTE
    # Afuera: solo del mismo origen y de uno de sus marcos.
    assert "if (ev.origin !== location.origin) return;" in MARCOS
    assert "estado[k].el.contentWindow === ev.source" in MARCOS
    assert "location.origin);" in MARCOS and "'*'" not in MARCOS


def test_la_de_siempre_carga_el_puente_antes_que_todo():
    cabeza = CLASICA[: CLASICA.index("</head>")]
    assert cabeza.index('<script src="/static/embebida.js"></script>') < cabeza.index(
        '<script src="/static/temas-festivos.js"></script>'
    )
    assert '<script src="/static/embebida.js"></script>' in RECEPCION[: RECEPCION.index("</head>")]


def test_adentro_no_se_pierden_las_herramientas_de_la_barra():
    """PN-04: lo que se esconde es lo repetido (la marca, el usuario, el modo
    oscuro, «Salir», el menú); las herramientas de la barra se quedan."""
    css = CLASICA[CLASICA.index("/* ═══ DENTRO DE LA PÁGINA NUEVA") :]
    css = css[: css.index("</style>") if "</style>" in css[:4000] else 4000]
    escondido = css[: css.index("{display:none!important}")]
    for herramienta in (
        "hdr-notif-btn",
        # 18-12-2026 (G-81): donde estaba el robot de «Lo urgente de hoy».
        "hdr-lote-entidad-btn",
        "asist-fab",
        "td-fab",
        "fb-fab",
        "nota-fab",
        "hdr-progreso-btn",
        "search-trigger",
    ):
        assert herramienta not in escondido, herramienta
    # 07-12-2026 (Fase 3.3): el botón «Salir» llama a cerrarSesion(), que anula la sesión.
    for repetido in (".hdr-left", "#hdr-user", 'onclick="cerrarSesion()"', ".sidebar-nav"):
        assert repetido in escondido, repetido


def test_adentro_va_el_mismo_tema_de_temporada_y_no_se_guarda_nada():
    """30-10-2026, Yesid: «en analizar glosa se quita el tema de halloween».
    Adentro va el mismo tema que afuera, decidido con lo guardado y la fecha,
    sin mirar la dirección del marco y sin guardar nada (?festivo=off lo
    apagaría para siempre en el navegador del auditor)."""
    bloque = FESTIVOS[FESTIVOS.index("function _temaFestivoDeLaPagina") :][:900]
    adentro = "if(window.EMBEBIDA && window.EMBEBIDA.activa) return _elegirTemaFestivo('', guardado).tema;"
    assert adentro in bloque
    assert bloque.index(adentro) < bloque.index("localStorage.setItem")
    assert bloque.index(adentro) < bloque.index("window.location.search")
    # Adentro no van el aviso de arriba ni la lluvia: los lleva la de afuera.
    mostrar = CLASICA[CLASICA.index("function _mostrarTemaFestivo(tema){") :][:700]
    assert mostrar.index("EMBEBIDA.activa") < mostrar.index("_mostrarBannerFestivoGlobal(tema)")
    # La luna, los murciélagos y las telarañas ya están en la cabecera de afuera.
    assert "html.embebida[data-skin] #app > header::before" in CLASICA
    assert (
        "html.embebida .disfraz-adornos,html.embebida .disfraz-menu{display:none!important}"
        in CLASICA
    )


def test_el_tema_de_adentro_sigue_al_de_afuera():
    """Si afuera se quita el tema (o se cambia), adentro también."""
    assert "api.alCambiarTemporada(d.festivo)" in PUENTE
    assert "EMBEBIDA.alCambiarTemporada = function(clave){" in CLASICA
    assert "return { oscuro: document.body.classList.contains('dark'), festivo: clave };" in MARCOS
    assert "if (V2.marcos && V2.marcos.avisarAspecto) V2.marcos.avisarAspecto();" in V2_BASE


def test_responder_no_le_quita_a_la_de_siempre_que_esta_adentro():
    bloque = CLASICA[CLASICA.index("responder=(\\d+)") :][:700]
    assert "replace(/[?&]responder=\\d+/, '')" in bloque
    assert "window.location.pathname + resto + window.location.hash" in bloque


def test_la_recepcion_pide_la_clave_afuera():
    """Dentro del marco, ir a «/» metería la página principal dentro de sí misma."""
    assert "function irAlIngreso(" in RECEPCION
    assert "EMBEBIDA.avisar('sin-sesion')" in RECEPCION
    assert (
        "window.location.href = '/';" in RECEPCION[RECEPCION.index("function irAlIngreso(") :][:300]
    )
    assert RECEPCION.count("window.location.href = '/'") == 1
    assert "EMBEBIDA.avisar('lista')" in RECEPCION


# ── En el navegador ──────────────────────────────────────────────────────

_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
(async () => {
  const nav = await chromium.launch();
  const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'coordinador@prueba.local', password: clave }) });
  const s = await r.json();
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => salida.errores.push(String(e.message)));
  const caminos = [];
  page.on('framenavigated', (f) => { if (f === page.mainFrame()) caminos.push(new URL(f.url()).pathname); });
  await page.goto(BASE + '/?festivo=off');
  await page.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  await page.goto(BASE + '/?festivo=off&p=1#/inicio');
  await page.waitForSelector('.v2-hoy-lista, .v2-hoy-nada', { timeout: 30000 });

  // Analizar glosa: dentro de la página, en su marco.
  await page.click('#sidebar-nav a[data-pantalla="analizar"]');
  await page.waitForSelector('#v2-marcos iframe[data-marco="clasica"]', { timeout: 15000 });
  const marco = page.frameLocator('#v2-marcos iframe[data-marco="clasica"]');
  await marco.locator('#p-analizar').waitFor({ state: 'visible', timeout: 60000 });
  const f = page.frames().find((x) => x.url().includes('/clasica?embebida=1'));
  salida.analizar = await f.evaluate(() => ({
    embebida: document.documentElement.classList.contains('embebida'),
    marca: getComputedStyle(document.querySelector('.hdr-left')).display,
    menu: getComputedStyle(document.querySelector('.sidebar-nav')).display,
    campana: getComputedStyle(document.getElementById('hdr-notif-btn')).display,
    tema: document.documentElement.dataset.skin || '',
  }));
  salida.hashAnalizar = new URL(page.url()).hash;
  salida.contenidoOculto = await page.$eval('#v2-pantalla', (e) => e.classList.contains('oculto'));
  await f.evaluate(() => { window.__sigueSiendoLaMisma = 1; });

  // Conciliaciones: el mismo marco, sin recargar.
  await page.click('#sidebar-nav a[data-pantalla="conciliacion"]');
  await marco.locator('#p-conciliacion').waitFor({ state: 'visible', timeout: 15000 });
  salida.sinRecargar = await f.evaluate(() => window.__sigueSiendoLaMisma === 1);
  salida.hashConciliacion = new URL(page.url()).hash;
  salida.activa = await page.$eval('#sidebar-nav .sn-item.active', (e) => e.getAttribute('data-pantalla'));

  // Por dentro (un «Responder», un atajo): la dirección de afuera la sigue.
  await f.evaluate(() => sidebarTab(null, 'mis-glosas'));
  await page.waitForFunction(() => location.hash === '#/mis-glosas', null, { timeout: 10000 });
  salida.porDentro = new URL(page.url()).hash;
  // PN-26, fase 2: «Mis glosas» es pestaña de la bandeja. El menú marca la
  // bandeja y arriba salen sus cuatro pestañas, con «Mis glosas» elegida.
  salida.pestanas = await page.evaluate(() => {
    const activa = document.querySelector('#sidebar-nav .sn-item.active');
    return {
      activa: activa ? activa.getAttribute('data-pantalla') : null,
      pestanas: Array.from(document.querySelectorAll('#v2-pestanas a')).map(
        (a) => a.textContent.trim() + (a.getAttribute('aria-current') === 'page' ? '*' : '')),
    };
  });

  // El modo oscuro llega adentro.
  await page.click('#v2-oscuro');
  await f.waitForFunction(() => document.body.classList.contains('dark'), null, { timeout: 5000 });
  salida.oscuroAdentro = true;
  await page.click('#v2-oscuro');

  // Los dos que subieron al menú (PN-20) abren adentro, en el mismo marco.
  await page.click('#sidebar-nav a[data-pantalla="glosas-adres"]');
  await marco.locator('#p-glosas-adres').waitFor({ state: 'visible', timeout: 15000 });
  await page.click('#sidebar-nav a[data-pantalla="consulta-normativa"]');
  await marco.locator('#p-consulta-normativa').waitFor({ state: 'visible', timeout: 15000 });
  salida.subieron = { hash: new URL(page.url()).hash, mismo: await f.evaluate(() => window.__sigueSiendoLaMisma === 1) };

  // Inicio: el marco se esconde y vuelve el contenido.
  await page.click('#sidebar-nav a[data-pantalla="inicio"]');
  await page.waitForSelector('.v2-hoy-lista, .v2-hoy-nada');
  salida.inicio = await page.evaluate(() => ({
    marcos: document.getElementById('v2-marcos').classList.contains('oculto'),
    contenido: document.getElementById('v2-pantalla').classList.contains('oculto'),
  }));

  // La recepción, en su marco.
  await page.goto(BASE + '/?festivo=off&p=2#/importar-recepcion');
  const rec = page.frameLocator('#v2-marcos iframe[data-marco="recepcion"]');
  await rec.locator('#btn').waitFor({ state: 'visible', timeout: 30000 });
  salida.recepcion = await rec.locator('body').evaluate(() => ({
    franja: getComputedStyle(document.querySelector('.sinac-band')).display,
    volver: getComputedStyle(document.querySelector('.back')).display,
    titulo: document.querySelector('h1').textContent,
  }));

  // PN-20: las dos solas ya no se abren; llevan a la principal, a esa pantalla.
  await page.goto(BASE + '/clasica#vencimientos');
  await page.waitForFunction(() => location.hash === '#/vencimientos', null, { timeout: 15000 });
  salida.clasicaSola = new URL(page.url()).pathname + new URL(page.url()).hash;
  await page.goto(BASE + '/importar-recepcion');
  await page.frameLocator('#v2-marcos iframe[data-marco="recepcion"]').locator('#btn').waitFor({ state: 'visible', timeout: 30000 });
  salida.recepcionSola = new URL(page.url()).pathname + new URL(page.url()).hash;
  // Cada .css y .js de la página lleva su huella (app/core/estaticos.py).
  salida.sinHuella = await page.evaluate(() =>
    Array.from(document.querySelectorAll('script[src^="/static/"], link[rel="stylesheet"][href^="/static/"]'))
      .map((e) => e.getAttribute('src') || e.getAttribute('href'))
      .filter((u) => !/\?v=[0-9a-f]{10}$/.test(u)));

  // Un marcador viejo de la de siempre se abre dentro.
  await page.goto(BASE + '/?festivo=off#vencimientos');
  const m2 = page.frameLocator('#v2-marcos iframe[data-marco="clasica"]');
  await m2.locator('#p-vencimientos').waitFor({ state: 'visible', timeout: 60000 });
  salida.marcador = { camino: new URL(page.url()).pathname, hash: new URL(page.url()).hash };

  // Si la sesión se cae adentro, la clave se pide afuera.
  const f2 = page.frames().find((x) => x.url().includes('/clasica?embebida=1'));
  await f2.evaluate(() => logout());
  await page.waitForSelector('#login-screen:not(.oculto)', { timeout: 10000 });
  salida.marcosTrasSalir = await page.$$eval('#v2-marcos iframe', (xs) => xs.length);

  salida.caminos = Array.from(new Set(caminos));

  // EL TEMA DE TEMPORADA ADENTRO (30-10). Con Halloween puesto afuera,
  // Analizar lo lleva adentro, sin la luna repetida y sin guardar nada.
  const c0 = await nav.newContext({ viewport: { width: 1280, height: 800 } });
  const p0 = await c0.newPage();
  await p0.goto(BASE + '/?festivo=halloween');
  await p0.evaluate(([t, n, rol]) => {
    localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
    localStorage.setItem('hus_onboarding_visto', '1');
  }, [s.access_token, s.nombre, s.rol]);
  await p0.goto(BASE + '/?p=tema#/analizar');
  const m0 = p0.frameLocator('#v2-marcos iframe[data-marco="clasica"]');
  await m0.locator('#p-analizar').waitFor({ state: 'visible', timeout: 60000 });
  const f0 = p0.frames().find((x) => x.url().includes('/clasica?embebida=1'));
  await f0.waitForFunction(() => document.documentElement.dataset.skin === 'halloween', null, { timeout: 10000 });
  salida.temaAdentro = await f0.evaluate(() => ({
    skin: document.documentElement.dataset.skin || '',
    luna: getComputedStyle(document.querySelector('#app > header'), '::before').display,
    aviso: !!document.querySelector('#banner-festivo-global:not([style*="none"])') && getComputedStyle(document.getElementById('banner-festivo-global')).display !== 'none',
    guardado: localStorage.getItem('_festivo_override'),
  }));
  // Afuera se quita el tema: adentro sigue a la de afuera. (El 30-10 se va;
  // otro día era una vista previa y vuelve el de la fecha, como afuera.)
  await p0.click('#banner-festivo-global .bf-boton');
  const afuera = await p0.evaluate(() => document.documentElement.dataset.skin || '');
  await f0.waitForFunction((x) => (document.documentElement.dataset.skin || '') === x, afuera, { timeout: 10000 });
  salida.temaQuitado = { afuera, adentro: await f0.evaluate(() => document.documentElement.dataset.skin || '') };
  await c0.close();

  // EL «CARGANDO…» DEL 30-10. Un HTML al que le falta lo que el JavaScript
  // busca (la mezcla de versiones): la página abre igual, con todo el menú.
  const sesionDe = async (c) => {
    const p = await c.newPage();
    await p.goto(BASE + '/?festivo=off');
    await p.evaluate(([t, n, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', n); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
    }, [s.access_token, s.nombre, s.rol]);
    return p;
  };
  const c1 = await nav.newContext({ viewport: { width: 1280, height: 800 } });
  const p1 = await sesionDe(c1);
  await c1.route((u) => u.pathname === '/' && u.searchParams.get('p') === 'mezcla', async (r) => {
    const resp = await r.fetch();
    // 09-11-2026 (PN-26): el menú por etapas lo pinta v2-base.js entero; a este
    // HTML le falta el lugar de los grupos plegados, y el menú sale igual.
    const html = (await resp.text()).replace('id="sn-mas"', 'id="sn-mas-de-otra-version"');
    return r.fulfill({ response: resp, body: html });
  });
  await p1.goto(BASE + '/?festivo=off&p=mezcla#/inicio');
  await p1.waitForSelector('.v2-hoy-lista, .v2-hoy-nada', { timeout: 30000 });
  salida.mezcla = await p1.evaluate(() => ({
    cargando: !!document.querySelector('#v2-pantalla .v2-cargando'),
    mas: !!document.getElementById('sn-grupo-admin-btn'),
  }));

  // Un JavaScript que no llega (el motor reiniciándose): avisa y se recarga sola.
  const c2 = await nav.newContext({ viewport: { width: 1280, height: 800 } });
  const p2 = await sesionDe(c2);
  let tumbar = true;
  await c2.route(/\/static\/v2\/v2-pantallas\.js/, (r) => (tumbar ? r.abort() : r.continue()));
  await p2.goto(BASE + '/?festivo=off&p=incompleta#/inicio');
  await p2.waitForFunction(() => /actualizando/.test((document.querySelector('.v2-cargando') || {}).textContent || ''), null, { timeout: 15000 });
  salida.incompleta = await p2.$eval('.v2-cargando', (e) => e.textContent);
  tumbar = false;
  await p2.waitForSelector('.v2-hoy-lista, .v2-hoy-nada', { timeout: 30000 });
  salida.seRecargo = true;
  await nav.close();
  console.log(JSON.stringify(salida));
})()
  .catch((e) => { console.log(JSON.stringify({ fallo: String(e && e.stack || e) })); })
  // Sin esto, una falla deja el navegador abierto y la prueba esperando 15 minutos.
  .finally(() => process.exit(0));
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def en_el_navegador(motor_de_prueba):  # noqa: F811
    return _guion_en_el_navegador(motor_de_prueba, _GUION, "una_sola_pagina.js")


def test_en_el_navegador_nunca_se_sale_de_la_pagina(en_el_navegador):
    s = en_el_navegador
    assert s["caminos"] == ["/"], s["caminos"]
    assert not s["errores"], s["errores"]


def test_en_el_navegador_analizar_se_abre_adentro_sin_lo_repetido(en_el_navegador):
    s = en_el_navegador
    assert s["hashAnalizar"] == "#/analizar"
    assert s["contenidoOculto"] is True
    a = s["analizar"]
    assert a["embebida"] is True
    assert a["marca"] == "none" and a["menu"] == "none"
    assert a["campana"] != "none", "las herramientas de la barra se quedan (PN-04)"
    assert a["tema"] == "", "el tema de temporada lo lleva la página de afuera"


def test_en_el_navegador_cambiar_de_pantalla_no_recarga(en_el_navegador):
    s = en_el_navegador
    assert s["sinRecargar"] is True
    assert s["hashConciliacion"] == "#/conciliacion" and s["activa"] == "conciliacion"
    assert s["porDentro"] == "#/mis-glosas"
    assert s["pestanas"] == {
        "activa": "bandeja",
        "pestanas": ["Bandeja", "Mis glosas*", "Vencimientos", "Historial"],
    }, s["pestanas"]
    assert s["oscuroAdentro"] is True
    assert s["inicio"] == {"marcos": True, "contenido": False}


def test_en_el_navegador_la_recepcion_y_los_marcadores_viejos(en_el_navegador):
    s = en_el_navegador
    assert s["recepcion"]["franja"] == "none" and s["recepcion"]["volver"] == "none"
    assert s["recepcion"]["titulo"] == "Importar recepción"
    assert s["marcador"] == {"camino": "/", "hash": "#/vencimientos"}
    assert s["marcosTrasSalir"] == 0


def test_en_el_navegador_glosas_adres_y_normatividad_abren_desde_el_menu(en_el_navegador):
    """PN-20: los dos botones de la foto, en el menú, y adentro, sin recargar."""
    assert en_el_navegador["subieron"] == {"hash": "#/consulta-normativa", "mismo": True}


def test_en_el_navegador_las_dos_solas_llevan_a_la_principal(en_el_navegador):
    """PN-20: «SALGA SOLO UNA, UNA Y NO MAS»."""
    s = en_el_navegador
    assert s["clasicaSola"] == "/#/vencimientos"
    assert s["recepcionSola"] == "/#/importar-recepcion"
    assert s["sinHuella"] == [], "cada .css y .js lleva su huella"


def test_en_el_navegador_el_tema_de_temporada_llega_adentro(en_el_navegador):
    """30-10-2026: «en analizar glosa se quita el tema de halloween»."""
    t = en_el_navegador["temaAdentro"]
    assert t["skin"] == "halloween"
    assert t["luna"] == "none", "la luna ya está en la cabecera de afuera"
    assert t["aviso"] is False, "el aviso de arriba lo lleva la de afuera"
    assert t["guardado"] == "halloween", "adentro no se guarda nada distinto"
    q = en_el_navegador["temaQuitado"]
    assert q["adentro"] == q["afuera"] != "halloween", q


def test_en_el_navegador_no_se_queda_en_cargando(en_el_navegador):
    """30-10-2026: la página se quedaba en «Cargando…», con medio menú, hasta F5."""
    s = en_el_navegador
    assert s["mezcla"] == {"cargando": False, "mas": True}
    assert "actualizando" in s["incompleta"]
    assert s["seRecargo"] is True
