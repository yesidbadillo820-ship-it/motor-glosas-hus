"""`app/main.py` partido en `app/arranque/` (F1, 28-11-2026): el motor monta lo mismo.

POR QUÉ EXISTE. El plan del fin de semana (27-11-2026) pedía «separar el arranque, las
semillas, el middleware y los routers en archivos, sin cambiar una línea de
comportamiento». `app/main.py` tenía 2.438 renglones y era el archivo que más tocaban
las sesiones a la vez. El código se movió tal cual:

- antes de fusionar se comparó el árbol de cada función movida con el de antes, y el
  motor de antes con el de ahora: las mismas 1.005 rutas en el mismo orden, las mismas
  8 capas en el mismo orden, los 5 manejadores de errores y el mismo arranque;
- esta prueba deja fijo lo que se puede romper sin que nadie lo note: el orden de las
  capas y los nombres que otros archivos importan de `app.main`.
"""

from __future__ import annotations


def test_los_nombres_de_siempre_se_siguen_importando_de_app_main():
    """Doce archivos de `tools/` hacen `from app.main import CONTRATOS_DEFAULT`, y dos
    medidores corren `app.main.lifespan`."""
    from app import main
    from app.arranque import ciclo, indices, semillas

    assert main.lifespan is ciclo.lifespan
    assert main.CONTRATOS_DEFAULT is semillas.CONTRATOS_DEFAULT
    assert main._sembrar_contratos_default is semillas._sembrar_contratos_default
    assert main._MARCAS_NORMA_VIGENTE is semillas._MARCAS_NORMA_VIGENTE
    assert main._INDICES_HISTORIAL is indices._INDICES_HISTORIAL
    assert main.SQL_INDICE_ORDEN_BANDEJA is indices.SQL_INDICE_ORDEN_BANDEJA
    assert main.SQL_INDICE_FACTURA_NORMALIZADA is indices.SQL_INDICE_FACTURA_NORMALIZADA
    # Los del lector de glosas (Ronda 50) también siguen saliendo de aquí.
    from app.main import _extraer_cups_servicio, _extraer_motivo_glosa, _extraer_valores_glosa

    assert callable(_extraer_cups_servicio) and callable(_extraer_motivo_glosa)
    assert callable(_extraer_valores_glosa)


def test_las_capas_van_en_el_orden_de_siempre():
    """De afuera hacia adentro. Starlette las monta al revés de como se declaran: el
    cronómetro, que se declara de último, envuelve a todas y mide lo que de verdad esperó
    el auditor. «Por detrás» va pegado a las rutas, sin la compresión encima."""
    from app.main import app

    capas = [
        m.kwargs["dispatch"].__name__ if m.kwargs.get("dispatch") else m.cls.__name__
        for m in app.user_middleware
    ]
    assert capas == [
        "_cronometro_middleware",
        "_tenant_middleware",
        "_actividad_middleware",
        "CabecerasDeSeguridad",
        "CorrelationIdMiddleware",
        "GZipMiddleware",
        "CORSMiddleware",
        "PorDetras",
    ]


def test_los_manejadores_de_errores_siguen_puestos():
    from fastapi.exceptions import RequestValidationError
    from slowapi.errors import RateLimitExceeded

    from app.main import app

    assert app.exception_handlers[RequestValidationError].__name__ == "_dato_rechazado"
    assert app.exception_handlers[Exception].__name__ == "_error_inesperado"
    assert RateLimitExceeded in app.exception_handlers


def test_las_semillas_se_buscan_en_la_carpeta_data_de_siempre():
    """28-11-2026: al mover el arranque a `app/arranque/ciclo.py`, la cuenta
    `Path(__file__).resolve().parent.parent` dejó de dar la raíz del repositorio y daba
    `app/`. En una base nueva no se sembraban ni las cláusulas ni el banco HUS. Lo vio
    `test_seed_clausulas_al_arranque` (0 cláusulas en vez de 29), no la comparación del
    código, porque el renglón era idéntico."""
    from pathlib import Path

    from app.arranque import ciclo

    assert ciclo._RAIZ_DEL_MOTOR == Path(__file__).resolve().parents[2]
    assert (ciclo._RAIZ_DEL_MOTOR / "data" / "clausulas_contrato_base.json").is_file()
    assert (ciclo._RAIZ_DEL_MOTOR / "data" / "plantillas_hus_base.json").is_file()


def test_nada_mas_del_arranque_depende_de_donde_esta_su_archivo():
    """Si una pieza vuelve a calcular rutas desde su propio archivo, al moverla otra vez se
    rompe sin aviso. La única cuenta así es `_RAIZ_DEL_MOTOR`."""
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    usos = [
        (p.name, n)
        for p in sorted((raiz / "app" / "arranque").glob("*.py"))
        for n, renglon in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if "__file__" in renglon and not renglon.lstrip().startswith("#")
    ]
    assert [u[0] for u in usos] == ["ciclo.py"], usos


def test_static_se_monta_antes_que_las_rutas():
    """Como antes: /static/ primero, y después cada router en su orden."""
    from fastapi.routing import APIRoute

    from app.main import app

    rutas = list(app.routes)
    estatico = next(i for i, r in enumerate(rutas) if getattr(r, "name", "") == "static")
    primera_api = next(i for i, r in enumerate(rutas) if isinstance(r, APIRoute))
    assert estatico < primera_api
