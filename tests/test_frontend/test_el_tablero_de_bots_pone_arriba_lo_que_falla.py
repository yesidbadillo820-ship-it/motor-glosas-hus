"""El Centro de Automatización pone arriba lo que necesita atención.

06-11-2026. Los 39 bots salían como tarjetas grandes e idénticas, una debajo
de otra: el que falló se veía igual que el que nunca se ha usado, y la única
pista del error era un renglón perdido en la mitad de la tarjeta. Yesid, con
la pantalla en la mano: «es mucho ruido visual».

Ahora manda el estado. Lo que falla y lo que corre sale arriba, con el motivo
en español; el resto va en filas de una línea que se abren al hacer clic; y lo
que nunca se ha usado queda plegado al final.

Estas pruebas corren las funciones REALES de la página en node, no buscan
frases en el HTML: lo que importa es lo que la pantalla PINTA. (La lección es
de `test_el_javascript_de_la_pagina_compila.py`: comprobar que un texto está
no es comprobar que algo sirve.)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TEXTO = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

# Lo mínimo de la página que usan las funciones probadas.
_STUBS = r"""
function escHtml(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function fmtFecha(x){ return 'FECHA'; }
function botsHace(s){ return 'hace ' + s + ' s'; }
function botsLetreroAgente(e){ return '<div class="agente">' + escHtml(e && e.equipo) + '</div>'; }
function botsFormulario(b){ return b && b.campos && b.campos.length ? '<form class="bot-form"></form>' : ''; }
function botsFormulariosAbiertos(){ return {}; }
function botsRestaurarFormularios(){}
function radicarIrAlExcel(){}
var _pintado = '';
var document = { getElementById: function(){ return { set innerHTML(v){ _pintado = v; }, style:{} }; } };
var BOTS = {datos:null, reloj:null, filtro:'todos', busca:'', abiertas:{}, verNunca:false, relojBusca:null};
function setTimeout(){ return 0; }
function clearTimeout(){}
"""

_FUNCIONES = (
    "botsColorEstado",
    "botsSeg",
    "botsEsNunca",
    "botsTodos",
    "botsCuentas",
    "botsPasaFiltro",
    "botsPasaBusqueda",
    "botsFiltrar",
    "botsEscribir",
    "botsAbierta",
    "botsAbrirFila",
    "botsVerNuncaUsados",
    "botsChip",
    "botsBarra",
    "botsUrgentes",
    "botsAtencion",
    "botsPiloto",
    "botsBotones",
    "botsFila",
    "botsPintar",
)


def _fuente_de(nombre: str) -> str:
    m = re.search(r"\nfunction " + nombre + r"\([^)]*\)\s*\{", TEXTO)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", TEXTO[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return TEXTO[m.start() : m.end() + fin.end()]


def _pintar(datos: dict, antes: str = "") -> str:
    """Devuelve el HTML que la pantalla pinta de verdad con esos datos."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = "\n".join(
        [_STUBS]
        + [_fuente_de(f) for f in _FUNCIONES]
        + [
            f"BOTS.datos = {json.dumps(datos)};",
            antes,
            "botsPintar();",
            "console.log(JSON.stringify(_pintado));",
        ]
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la pantalla no pintó:\n{r.stderr[:800]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


def _bot(id_: str, nombre: str, estado: str = "DISPONIBLE", **extra) -> dict:
    base = {
        "id": id_,
        "nombre": nombre,
        "que_hace": "Lo que hace este bot.",
        "estado": estado,
        "pendientes": 0,
        "disparo": "cola",
        "campos": [],
        "donde_corre": "pc",
        "total_corridas": 3,
        "ejecutadas_hoy": 0,
        "ultima_ejecucion": {"terminado_en": "2026-11-06T10:00:00Z", "estado": "TERMINADO"},
    }
    base.update(extra)
    return base


def _datos(*bots: dict) -> dict:
    return {
        "total_bots": len(bots),
        "trabajos_abiertos": 0,
        "agente": {"equipo": "PCSINAC07", "segundos_desde": 6},
        "grupos": [{"nombre": "Portales", "bots": list(bots)}],
    }


# ─── Lo que falla va arriba, con el motivo en español ────────────────────────


def test_el_bot_que_fallo_sale_arriba_con_la_causa():
    html = _pintar(
        _datos(
            _bot("ok", "Bot que anda bien"),
            _bot(
                "malo",
                "Bot que falló",
                "ERROR",
                ultimo_error={"error": "El portal cerró la sesión por captcha no reconocido."},
            ),
        )
    )
    assert "Necesitan su atención ahora" in html
    atencion = html[: html.index("Portales")]
    assert "Bot que falló" in atencion, "el que falló no quedó arriba"
    assert "captcha no reconocido" in atencion, "no se ve POR QUÉ falló"
    assert "Bot que anda bien" not in atencion, "el que anda bien no estorba arriba"


def test_el_que_esta_corriendo_tambien_sale_arriba_con_su_avance():
    html = _pintar(
        _datos(
            _bot(
                "corre",
                "Bot corriendo",
                "CORRIENDO",
                trabajo_corriendo={
                    "progreso": "Procesando factura 42 de 68",
                    "equipo": "PCSINAC07",
                },
            ),
            _bot("quieto", "Bot quieto"),
        )
    )
    atencion = html[: html.index("Portales")]
    assert "Procesando factura 42 de 68" in atencion
    assert "PCSINAC07" in atencion
    assert "Bot quieto" not in atencion, "lo que está quieto no estorba arriba"


def test_un_error_sin_detalle_no_deja_la_tarjeta_muda():
    """Mandamiento 3: si no se sabe el motivo, se dice que no se sabe."""
    html = _pintar(_datos(_bot("malo", "Bot que falló", "ERROR")))
    assert "no dejó detalle" in html


def test_lo_que_ya_salio_arriba_no_se_repite_abajo():
    """Yesid, 06-11-2026: «quítalo de la lista cuando ya está arriba»."""
    html = _pintar(
        _datos(
            _bot("malo", "Bot que falló", "ERROR", ultimo_error={"error": "se cayó el portal"}),
            _bot("ok", "Bot que anda bien"),
        )
    )
    assert html.count("Bot que falló") == 1, "sale dos veces: arriba y en la lista"
    assert "Bot que anda bien" in html


def test_si_todos_estan_arriba_la_lista_no_queda_con_un_titulo_huerfano():
    html = _pintar(_datos(_bot("malo", "El único", "ERROR", ultimo_error={"error": "x"})))
    assert "El único" in html
    assert "Portales" not in html, "el título del grupo quedó sin nada debajo"
    assert "Ningún bot coincide" not in html, "sí hay un bot, está arriba"


def test_filtrando_si_sale_completo_en_la_lista():
    """Si el auditor filtró por «con error», el bloque de arriba no sale:
    entonces el bot tiene que salir en la lista, no desaparecer."""
    html = _pintar(
        _datos(_bot("malo", "Bot que falló", "ERROR", ultimo_error={"error": "x"})),
        antes="BOTS.filtro = 'error';",
    )
    assert "Necesitan su atención ahora" not in html
    assert html.count("Bot que falló") == 1


def test_buscandolo_tambien_sale_en_la_lista():
    html = _pintar(
        _datos(_bot("malo", "Bot que falló", "ERROR", ultimo_error={"error": "x"})),
        antes="BOTS.busca = 'falló';",
    )
    assert "Bot que falló" in html


def test_sin_nada_que_atender_no_sale_el_bloque():
    html = _pintar(_datos(_bot("ok", "Bot que anda bien")))
    assert "Necesitan su atención ahora" not in html


# ─── Los filtros y el buscador ───────────────────────────────────────────────


def test_los_filtros_traen_su_cuenta():
    html = _pintar(
        _datos(
            _bot("a", "Uno", "ERROR"),
            _bot("b", "Dos", "CORRIENDO"),
            _bot("c", "Tres", "EN COLA", pendientes=6),
            _bot("d", "Cuatro"),
        )
    )
    assert "Todos <b>4</b>" in html
    assert "Con error <b>1</b>" in html
    assert "Corriendo <b>1</b>" in html
    assert "En cola <b>1</b>" in html


def test_un_filtro_sin_bots_no_se_muestra():
    """Un chip «Con error 0» es ruido: si no hay errores, no aparece."""
    html = _pintar(_datos(_bot("a", "Uno")))
    assert "Con error" not in html
    assert "Corriendo" not in html


def test_el_filtro_de_error_deja_solo_los_que_fallaron():
    html = _pintar(
        _datos(_bot("a", "El que falló", "ERROR"), _bot("b", "El que anda bien")),
        antes="BOTS.filtro = 'error';",
    )
    assert "El que falló" in html
    assert "El que anda bien" not in html


def test_el_buscador_filtra_por_nombre_y_por_lo_que_hace():
    datos = _datos(
        _bot("a", "Responder glosas COOSALUD"),
        _bot("b", "Otro bot", que_hace="Sube notas al Dispensario"),
    )
    assert "Otro bot" not in _pintar(datos, antes="BOTS.busca = 'coosalud';")
    assert "Otro bot" in _pintar(datos, antes="BOTS.busca = 'dispensario';")


def test_si_no_hay_coincidencias_lo_dice():
    html = _pintar(_datos(_bot("a", "Uno")), antes="BOTS.busca = 'zzzzz';")
    assert "Ningún bot coincide" in html


def test_buscando_o_filtrando_no_se_repite_el_bloque_de_arriba():
    """Si ya filtró por «con error», el bloque de atención sobra."""
    html = _pintar(
        _datos(_bot("a", "El que falló", "ERROR", ultimo_error={"error": "x"})),
        antes="BOTS.filtro = 'error';",
    )
    assert "Necesitan su atención ahora" not in html


# ─── Las filas, que ya no son tarjetas gigantes ──────────────────────────────


def test_la_fila_cerrada_no_trae_el_detalle():
    html = _pintar(_datos(_bot("a", "Un bot", pedido_por="alguien")))
    assert "Un bot" in html
    assert "bots-det" not in html, "la fila cerrada no debe traer el detalle"


def test_al_abrirla_sale_el_detalle_y_los_botones():
    html = _pintar(_datos(_bot("a", "Un bot")), antes="BOTS.abiertas = {a: true};")
    assert "bots-det" in html
    assert "Historial" in html
    assert "botEjecutar" in html or "botConfigurar" in html


def test_lo_que_el_auditor_abrio_no_se_cierra_al_refrescar():
    """La pantalla se repinta sola cada 5 s: no puede cerrarle la fila."""
    html = _pintar(_datos(_bot("a", "Un bot")), antes="BOTS.abiertas = {a: true}; botsPintar();")
    assert "bots-det" in html


# ─── La regla del piloto, que no puede pasar desapercibida ───────────────────


PILOTO = "PILOTO OBLIGATORIO: radica 1 factura y se detiene. Revísela en el portal."


def test_la_regla_del_piloto_se_ve_al_abrir_la_fila():
    html = _pintar(
        _datos(_bot("a", "Bot con piloto", riesgo=PILOTO)), antes="BOTS.abiertas = {a: true};"
    )
    assert "bots-piloto fuerte" in html, "el aviso del piloto no quedó destacado"
    assert "piloto obligatorio" in html
    assert "radica 1 factura y se detiene" in html


def test_el_aviso_no_dice_piloto_obligatorio_dos_veces():
    html = _pintar(
        _datos(_bot("a", "Bot con piloto", riesgo=PILOTO)), antes="BOTS.abiertas = {a: true};"
    )
    assert html.lower().count("piloto obligatorio") == 1


def test_el_aviso_no_se_inventa_una_norma():
    """Stitch había puesto «NORMA HOSPITALARIA HSR-2025», que no existe.

    Lo del piloto es una regla de Cartera del HUS, no una resolución: si la
    pantalla dice «norma», cualquiera creerá que hay una detrás.
    """
    html = _pintar(
        _datos(_bot("a", "Bot con piloto", riesgo=PILOTO)), antes="BOTS.abiertas = {a: true};"
    )
    assert "Regla de Cartera HUS" in html
    assert "NORMA" not in html.upper().replace("NORMATIV", "")


def test_un_riesgo_que_no_es_del_piloto_sale_sin_el_titulo_del_piloto():
    html = _pintar(
        _datos(_bot("a", "Otro bot", riesgo="Ojo: borra la carpeta al terminar.")),
        antes="BOTS.abiertas = {a: true};",
    )
    assert "borra la carpeta" in html
    assert "bots-piloto fuerte" not in html, "no es el aviso fuerte del piloto"
    # «piloto» sí aparece en el nombre de la clase CSS; lo que no puede
    # aparecer es en el TÍTULO que el auditor lee.
    assert "⚠ Ojo" in html
    assert "piloto obligatorio" not in html.lower()


# ─── Lo que nunca se ha usado, al final y plegado ────────────────────────────


def test_los_nunca_usados_quedan_plegados_al_final():
    html = _pintar(
        _datos(
            _bot("usado", "Bot de siempre"),
            _bot("nuevo", "Bot nunca usado", total_corridas=0, ultima_ejecucion=None),
        )
    )
    assert "nunca ha usado desde la plataforma (1)" in html
    assert "Bot nunca usado" not in html, "no debe pintarse hasta que lo desplieguen"
    assert "Bot de siempre" in html


def test_al_desplegarlos_si_se_ven():
    html = _pintar(
        _datos(_bot("nuevo", "Bot nunca usado", total_corridas=0, ultima_ejecucion=None)),
        antes="BOTS.verNunca = true;",
    )
    assert "Bot nunca usado" in html


def test_buscando_tambien_encuentra_uno_que_nunca_se_ha_usado():
    """Plegado no es escondido: si lo busca por nombre, aparece."""
    html = _pintar(
        _datos(_bot("nuevo", "Bot nunca usado", total_corridas=0, ultima_ejecucion=None)),
        antes="BOTS.busca = 'nunca usado';",
    )
    assert "Bot nunca usado" in html


def test_los_que_uso_son_los_que_de_verdad_han_corrido():
    html = _pintar(
        _datos(
            _bot("a", "Bot de siempre"),
            _bot("b", "Bot nunca usado", total_corridas=0, ultima_ejecucion=None),
        ),
        antes="BOTS.filtro = 'usados';",
    )
    assert "Bot de siempre" in html
    assert "Bot nunca usado" not in html


# ─── Lo que no se perdió del tablero viejo ───────────────────────────────────


def test_siguen_los_dos_numeros_de_arriba_y_el_letrero_del_agente():
    html = _pintar(_datos(_bot("a", "Uno")))
    assert "bots administrados" in html
    assert "trabajos en cola o corriendo" in html
    assert "PCSINAC07" in html


def test_el_bot_de_lotes_sigue_mandando_al_excel():
    html = _pintar(
        _datos(_bot("a", "Bot de lotes", disparo="lotes")), antes="BOTS.abiertas = {a: true};"
    )
    assert "radicarIrAlExcel()" in html
    assert "Subir Excel" in html


def test_el_ultimo_lote_sigue_visible_con_su_error():
    html = _pintar(
        _datos(
            _bot(
                "a",
                "Bot de lotes",
                disparo="lotes",
                lotes=[
                    {
                        "id": 7,
                        "archivo": "lote.xlsx",
                        "total_facturas": 22,
                        "estado": "COMPLETADO_CON_PENDIENTES",
                        "tarea_error": "se cayó el portal",
                    }
                ],
            )
        ),
        antes="BOTS.abiertas = {a: true};",
    )
    assert "lote.xlsx" in html
    assert "22 facturas" in html
    assert "COMPLETADO CON PENDIENTES" in html
    assert "se cayó el portal" in html


def test_el_formulario_del_bot_sigue_saliendo():
    html = _pintar(
        _datos(_bot("a", "Bot con campos", campos=[{"nombre": "x"}])),
        antes="BOTS.abiertas = {a: true};",
    )
    assert "bot-form" in html


def test_cancelar_solo_cuando_hay_algo_que_cancelar():
    sin = _pintar(_datos(_bot("a", "Quieto")), antes="BOTS.abiertas = {a: true};")
    con = _pintar(
        _datos(_bot("a", "En cola", "EN COLA", pendientes=4)), antes="BOTS.abiertas = {a: true};"
    )
    assert "botCancelar" not in sin
    assert "botCancelar" in con


# ─── Nada de lo que se pinta puede inyectar HTML ─────────────────────────────


def test_el_nombre_de_un_bot_no_puede_meter_html():
    html = _pintar(
        _datos(_bot("a", "<img src=x onerror=alert(1)>", riesgo="<b>hola</b>")),
        antes="BOTS.abiertas = {a: true};",
    )
    assert "<img src=x" not in html
    assert "&lt;img src=x" in html
    assert "<b>hola</b>" not in html
