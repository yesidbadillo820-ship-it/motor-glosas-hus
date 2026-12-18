"""El menú de la página nueva: un dibujo por botón, y nieve en Navidad (06-11-2026).

Yesid, con las fotos del menú: «tambien me gustaria que los botones tuvieran
algo asi como nieve de navida y que no salgan repetidos veo que se ven algunos
repetidos». En la foto había dos aviones de papel iguales («Radicar facturas» y
«Radicación ante entidades»), y el mismo dibujo se repetía en otros 13 botones
(tres gráficas de barras, tres lápices, dos bandejas…).

Estas pruebas cuidan dos cosas:
- ningún botón del menú lleva el mismo nombre de dibujo, ni dos nombres
  distintos con el mismo trazo. Desde el 09-11-2026 (PN-26) el menú va por
  etapas y sus botones salen de una sola lista (MENU de v2-base.js), con los
  dos grupos plegados de abajo;
- con el tema de Navidad, cada botón lleva su capita de nieve, que crece al
  pasar el mouse y se queda en el elegido, sin animarse si el equipo pide
  menos movimiento.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
NAVIDAD = (RAIZ / "static" / "tema-navidad.css").read_text(encoding="utf-8")


def _trazos() -> dict[str, str]:
    cuerpo = BASE[BASE.index("var TRAZOS = {") : BASE.index("};", BASE.index("var TRAZOS = {"))]
    return dict(re.findall(r"^\s{4}([a-z_]+): '([^']*)',?\s*$", cuerpo, flags=re.M))


def _bloque_de(nombre: str) -> str:
    i = BASE.index(f"var {nombre} = [")
    return BASE[i : BASE.index("];", i)]


def _botones() -> list[tuple[str, str]]:
    """(texto, dibujo) de cada botón del menú. Desde el 09-11-2026 (PN-26) el
    menú va por etapas y sale entero de la lista MENU de v2-base.js; los dos
    grupos plegados («Administración» y «En prueba») salen de ETAPAS."""
    pantallas = re.findall(
        r"\{ id: '[^']+', g: '\w+', t: '([^']+)', ico: '([a-z_]+)'", _bloque_de("MENU")
    )
    grupos = re.findall(r"t: '([^']+)', ico: '([a-z_]+)', plegable: true", _bloque_de("ETAPAS"))
    return pantallas + grupos


def test_se_leen_todos_los_botones():
    botones = _botones()
    textos = [t for t, _ in botones]
    assert "Radicar facturas nuevas" in textos and "Radicar respuestas por entidad" in textos
    assert "Subir Excel" in textos and "Buzón" in textos
    assert "Administración" in textos and "En prueba" in textos
    # 39 pantallas y los dos grupos plegados. La 39 es «Normas» (11-11-2026):
    # la biblioteca salió del liquidador y es pestaña de «Tarifas y normas».
    # 12-11-2026 (PN-33): 40 con «Mi cuenta», que salió de «Usuarios».
    # 20-11-2026 (PN-66): 43 con «Qué hacer», la primera pestaña de «Radicar
    # respuestas a glosas», con su dibujo propio (`tareas`).
    # 17-12-2026 (Fase 5 del agente de IA, G-80): 44 con «Agente de IA», con su robot.
    assert len(botones) == 44, len(botones)
    assert ("Radicar respuestas a glosas", "tareas") in botones
    assert ("Agente de IA", "agente") in botones
    assert "Mi cuenta" in textos and "Usuarios" in textos
    assert "Normas" in textos and "Liquidador de tarifas" in textos
    assert 'data-icono="' not in HTML[HTML.index('<nav class="sn-lista"') :][:900], (
        "el menú ya no va escrito a mano en v2.html"
    )


def test_ningun_boton_repite_el_nombre_del_dibujo():
    vistos: dict[str, str] = {}
    repetidos = []
    for texto, ico in _botones():
        if ico in vistos:
            repetidos.append(f"«{texto}» y «{vistos[ico]}» usan «{ico}»")
        vistos.setdefault(ico, texto)
    assert not repetidos, repetidos


def test_ningun_boton_repite_el_trazo_con_otro_nombre():
    trazos = _trazos()
    por_trazo: dict[str, str] = {}
    repetidos = []
    for texto, ico in _botones():
        assert ico in trazos, f"«{texto}» usa «{ico}», que no está dibujado"
        trazo = trazos[ico]
        if trazo in por_trazo and por_trazo[trazo] != texto:
            repetidos.append(f"«{texto}» ({ico}) se ve igual que «{por_trazo[trazo]}»")
        por_trazo.setdefault(trazo, texto)
    assert not repetidos, repetidos


def _bloque(selector: str) -> str:
    i = NAVIDAD.index(selector)
    return NAVIDAD[i : NAVIDAD.index("}", i)]


def test_en_navidad_cada_boton_lleva_su_capita_de_nieve():
    capa = _bloque('html[data-skin="navidad"] .pagina-v2 .sidebar-nav .sn-item::after {')
    assert 'content: ""' in capa and "pointer-events: none" in capa
    assert "fill='%23FFFFFF'" in capa  # la nieve es blanca
    assert re.search(r"opacity: 0\.\d+;", capa)  # fina mientras no se usa


def test_la_nieve_crece_al_pasar_el_mouse_y_se_queda_en_el_elegido():
    for estado in (":hover::after", ":focus-visible::after", ".active::after"):
        assert f'html[data-skin="navidad"] .pagina-v2 .sidebar-nav .sn-item{estado}' in NAVIDAD
    gruesa = NAVIDAD[NAVIDAD.index(".sn-item.active::after {") :]
    gruesa = gruesa[: gruesa.index("}")]
    assert "opacity: 0.95" in gruesa and "height: 10px" in gruesa


def test_la_nieve_no_se_anima_si_el_equipo_pide_menos_movimiento():
    i = NAVIDAD.index(
        '@media (prefers-reduced-motion: reduce) {\n    html[data-skin="navidad"] .pagina-v2 .sidebar-nav .sn-item::after'
    )
    assert "transition: none" in NAVIDAD[i : i + 200]


def test_la_nieve_no_tapa_la_letra_del_boton():
    """La capa va en el borde de arriba (top negativo y poca altura), donde el
    botón solo tiene relleno: 8 px arriba según `.sn-item` de v2.css."""
    capa = _bloque('html[data-skin="navidad"] .pagina-v2 .sidebar-nav .sn-item::after {')
    top = int(re.search(r"top: (-?\d+)px", capa).group(1))
    alto = int(re.search(r"height: (\d+)px", capa).group(1))
    assert top < 0 and top + alto <= 8
    gruesa = NAVIDAD[NAVIDAD.index(".sn-item.active::after {") :]
    gruesa = gruesa[: gruesa.index("}")]
    assert (
        int(re.search(r"top: (-?\d+)px", gruesa).group(1))
        + int(re.search(r"height: (\d+)px", gruesa).group(1))
        <= 8
    )
