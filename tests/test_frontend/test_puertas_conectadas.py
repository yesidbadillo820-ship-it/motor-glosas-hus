"""Las puertas del motor están conectadas: lo que llama el navegador existe, y lo que
cambia datos pide quién es.

POR QUÉ EXISTE (B1 del plan del fin de semana, 27-11-2026). El diagnóstico del 27-11
contó las «puertas» del motor: las llamadas del navegador y las rutas del servidor.
Dos de sus tres revisiones ya tenían prueba, cada una en su sitio:

- `test_el_portal_no_llama_rutas_que_no_existen.py`: cada llamada (`api(...)`,
  `fetch(...)`, con `${var}` y `'/x/' + id`) encuentra su ruta. Pero solo miraba una
  lista fija de páginas, y siete archivos que llaman al servidor no estaban en ella
  (`v2-entrada.js`, `healthtech.js`, `v2-validadores.js`, `v2-radicacion.js`,
  `v2-radicar-tareas.js`, `sinac-asistente.js` y `glosin.js`).
- `test_ninguna_ruta_pisa_a_otra.py`: ninguna ruta repite camino y método.

Aquí van las dos que faltaban:

1. Todos los archivos del navegador, sin lista: el que se agregue mañana entra solo.
   Usa las mismas piezas de la prueba de las páginas (no hay otra forma de leer).
2. Toda ruta que cambia datos (POST, PUT, PATCH, DELETE) pide un usuario
   (`get_usuario_actual`) o la llave del agente de los robots
   (`verificar_token_agente`, que la compara con `compare_digest`). La lista de las
   que no piden ninguna de las dos tiene, como mucho, cuatro, y cada una dice por qué.
   (Eran tres. La cuarta, el 08-12-2026, es el buzón de la CSP: el navegador manda sus
   avisos sin sesión, y así funciona la CSP en todos los navegadores.)
   *Lo propuso Claude:* contar la llave del agente como «pide quién es». El plan nombra
   tres excepciones (/token, /auth/token-integracion y /pre-auditoria/evaluar); las 15
   rutas de los robots usan la llave del agente, que es una identificación, no una
   puerta abierta. /auth/token-integracion pedía usuario, y desde el 09-12-2026 ya no
   existe (P-199, punto 4; G-73).
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.routing import APIRoute

from tests.test_frontend.test_el_portal_no_llama_rutas_que_no_existen import (
    PAGINAS,
    _existe,
    _llamadas_de,
    _rutas_registradas,
)

RAIZ = Path(__file__).resolve().parents[2]

#: Lo que no es del motor: librerías de terceros, ya minificadas.
_FUERA = ("static/vendor/",)

#: Las rutas que cambian datos y no piden ni usuario ni la llave del agente.
#: Como mucho tres, cada una con su razón.
SIN_USUARIO = {
    ("POST", "/token"): "Es la entrada: se pide usuario y clave para dar el permiso.",
    ("POST", "/pre-auditoria/evaluar"): (
        "La pide la máquina de SINAC con la llave del agente, o una persona con su sesión; "
        "`quien_pregunta` revisa las dos y rechaza lo demás."
    ),
    # 01-12-2026 (PN-96).
    ("POST", "/auth/olvide-mi-clave"): (
        "«¿Olvidó su clave?»: es para quien no puede entrar. Solo anota el pedido de una cuenta "
        "activa para administración, contesta lo mismo exista o no el correo y tiene límite de "
        "intentos (app/services/clave_olvidada.py)."
    ),
    # 08-12-2026 (Fase 3.2 de la auditoría).
    ("POST", "/csp-reporte"): (
        "El buzón de la CSP en modo «solo avisar»: el navegador manda sus avisos sin sesión, "
        "así funciona la CSP. Solo cuenta cuando la CSP está encendida (CSP_SOLO_AVISAR=1), "
        "no guarda direcciones completas, tiene tope por minuto, de tamaño y de avisos "
        "distintos, y vive en la memoria del proceso (app/services/csp_reportes.py)."
    ),
}

_PIDEN_QUIEN_ES = {"get_usuario_actual", "verificar_token_agente"}


def _archivos_del_navegador() -> list[str]:
    salida = []
    for patron in ("static/*.html", "static/*.js", "static/v2/*.js", "static/v2/*.html"):
        for p in sorted(RAIZ.glob(patron)):
            rel = p.relative_to(RAIZ).as_posix()
            if not rel.startswith(_FUERA):
                salida.append(rel)
    return salida


def _dependencias(dep, vistas: set[str]) -> set[str]:
    for d in dep.dependencies:
        if d.call is not None:
            vistas.add(getattr(d.call, "__name__", type(d.call).__name__))
        _dependencias(d, vistas)
    return vistas


def _rutas_que_cambian():
    from app.main import app

    for r in app.routes:
        if isinstance(r, APIRoute):
            for metodo in sorted((r.methods or set()) & {"POST", "PUT", "PATCH", "DELETE"}):
                yield metodo, r


def _los_que_faltaban() -> list[str]:
    """Los archivos que la prueba de las páginas no mira. Esa ya revisa los suyos (entre
    ellos `index.html`, el más pesado): aquí no se repite, y lo nuevo entra solo."""
    return [a for a in _archivos_del_navegador() if a not in PAGINAS]


def test_todo_lo_que_llama_el_navegador_existe():
    # Cargar el motor (las rutas) no cuenta en el tiempo: es lo mismo para todas las
    # pruebas, y con la batería entera corriendo al lado tarda más de un minuto.
    rutas = _rutas_registradas()
    inicio = time.perf_counter()
    rotas = {}
    for archivo in _los_que_faltaban():
        malas = [(m, u) for m, u in _llamadas_de(archivo) if not _existe(m, u, rutas)]
        if malas:
            rotas[archivo] = malas
    assert not rotas, (
        f"El navegador llama a rutas que el servidor no atiende: {rotas}. El botón va a "
        "fallar en silencio, como «Salud Total» los tres meses que estuvo en Not Found."
    )
    assert time.perf_counter() - inicio < 20


def test_se_miran_los_archivos_que_la_lista_vieja_no_tenia():
    faltaban = _los_que_faltaban()
    for nuevo in ("static/v2/v2-entrada.js", "static/healthtech.js", "static/glosin.js"):
        assert nuevo in faltaban
    # Entre las dos pruebas se mira todo: lo de la lista vieja allá, el resto aquí.
    assert set(PAGINAS) | set(faltaban) >= set(_archivos_del_navegador())


def test_lo_que_cambia_datos_pide_quien_es():
    sin_nadie = []
    for metodo, ruta in _rutas_que_cambian():
        if (metodo, ruta.path) in SIN_USUARIO:
            continue
        if not (_dependencias(ruta.dependant, set()) & _PIDEN_QUIEN_ES):
            sin_nadie.append(f"{metodo} {ruta.path}")
    assert not sin_nadie, (
        "Estas rutas cambian datos y no piden ni usuario ni la llave del agente: "
        f"{sin_nadie}. Póngales `Depends(get_usuario_actual)`."
    )


def test_la_lista_de_excepciones_es_corta_y_cada_una_dice_por_que():
    assert len(SIN_USUARIO) <= 4
    assert all(len(razon) > 20 for razon in SIN_USUARIO.values())
    existentes = {(m, r.path) for m, r in _rutas_que_cambian()}
    assert set(SIN_USUARIO) <= existentes, "una excepción nombra una ruta que ya no existe"
