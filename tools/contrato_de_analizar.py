"""El contrato de «analizar»: lo que entra y lo que sale, congelado.

**Qué es.** La Fase 1.2 del plan de la auditoría del motor que hizo Yesid el 07-12-2026
(`docs/AUDITORIA_DEL_MOTOR_07122026.md`): «Congelar lo que entra y lo que sale de
analizar en una estructura explícita. Cualquier cambio de contrato rompe una prueba, no
producción».

«analizar» es el corazón del motor: de ahí sale el escrito que se radica. La pantalla, el
agente de lotes y las herramientas le mandan unos campos y leen otros de lo que devuelve.
Si alguien le cambia el nombre a un campo, nada da error: el campo que manda la pantalla
se pierde sin aviso, o el recuadro que lee lo devuelto se queda en blanco. Este archivo
saca el contrato del código, `tests/golden/contrato_de_analizar.json` lo guarda, y la
prueba `tests/test_api/test_el_contrato_de_analizar.py` compara los dos en cada batería.

**Las dos partes del contrato.**

- *Lo declarado* (`contrato_declarado`): lo que el código dice que entra y sale.
  - Los campos del formulario de `POST /analizar` y de `POST /analizar/async`.
  - `GlosaInput`, que es lo que recibe el servicio, y la firma de `GlosaService.analizar`.
  - `GlosaResult`, que es lo que devuelve, con los modelos que lleva adentro.

  De cada campo se guarda el tipo, si es obligatorio, el valor por defecto, los límites
  (como el largo máximo del texto de la glosa) y las reglas que lo limpian al entrar.
- *Lo que de verdad sale* (`forma`): la forma de la respuesta real de unos análisis de
  ensayo, con la IA reemplazada por un texto fijo. Ahí se ven las llaves de lo que el
  código declara como un diccionario suelto (`confianza`, `auto_pilot`,
  `evidencia_soportes`…), que lo declarado no alcanza a ver. Se guarda solo la forma: qué
  llaves hay y de qué clase es cada una («texto», «número»…), nunca los valores. Los
  valores del escrito los cuida el juego dorado (`tests/golden/casos_glosas.json`).

**Cuando el cambio es a propósito**, se vuelve a grabar, y en el mismo PR se revisa que la
pantalla (`static/`) y las herramientas (`tools/`) lean lo nuevo, o dejen de leer lo que
se quitó:

    python tools/contrato_de_analizar.py --grabar

**Uso:**

    python tools/contrato_de_analizar.py            compara (corre la prueba)
    python tools/contrato_de_analizar.py --grabar   lo vuelve a grabar

Se graba en el contenedor o en una copia de trabajo, nunca en `C:\\motor-glosas\\repo`: el
autodespliegue deja esa carpeta igual a GitHub.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import subprocess
import sys
import types
import typing
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVO = RAIZ / "tests" / "golden" / "contrato_de_analizar.json"
PRUEBA = "tests/test_api/test_el_contrato_de_analizar.py"
VARIABLE_PARA_GRABAR = "GRABAR_CONTRATO_DE_ANALIZAR"
COMO_SE_REGRABA = "python tools/contrato_de_analizar.py --grabar"

QUE_ES = (
    "El contrato de «analizar»: lo que entra y lo que sale. Fase 1.2 de la auditoría del "
    "motor de Yesid (07-12-2026). «declarado» sale del código: los campos del formulario, "
    "GlosaInput, la firma del servicio y GlosaResult. «respuestas» es la forma de la "
    "respuesta real de unos análisis de ensayo, con la IA reemplazada por un texto fijo: "
    "solo las llaves y su clase, nunca los valores. Lo compara "
    "tests/test_api/test_el_contrato_de_analizar.py en cada batería. Explicación completa "
    "en tools/contrato_de_analizar.py."
)

# Los límites de un campo que se guardan (los de `annotated_types` y Pydantic).
_LIMITES = ("min_length", "max_length", "ge", "gt", "le", "lt", "multiple_of", "pattern")

# Las clases de un valor en la forma de una respuesta. Ninguna lleva « o »: así se juntan
# dos clases distintas («texto o nulo») sin confundirse.
TEXTO, NUMERO, SI_O_NO, NULO, LISTA_VACIA = "texto", "número", "sí/no", "nulo", "lista vacía"
CADA_UNO = "[cada uno]"


# ── Lo declarado ─────────────────────────────────────────────────────────────


def tipo(anotacion: Any) -> str:
    """El tipo como se escribe en el código: «Optional[str]», «list[int]», «GlosaInput».

    Se arma a mano y no con `repr`, para que salga igual en cualquier versión de Python
    (la del contenedor y la del PC no son la misma)."""
    if isinstance(anotacion, str):
        return " ".join(anotacion.split())
    if anotacion is type(None):
        return "None"
    if anotacion is inspect.Parameter.empty:
        return "(sin tipo)"
    origen = typing.get_origin(anotacion)
    argumentos = typing.get_args(anotacion)
    if origen in (typing.Union, types.UnionType):
        sin_none = [a for a in argumentos if a is not type(None)]
        texto = " | ".join(tipo(a) for a in sin_none)
        return f"Optional[{texto}]" if len(sin_none) < len(argumentos) else texto
    if origen is not None:
        nombre = getattr(origen, "__name__", None) or str(origen).replace("typing.", "")
        if argumentos:
            return f"{nombre}[{', '.join(tipo(a) for a in argumentos)}]"
        return nombre
    return getattr(anotacion, "__name__", None) or repr(anotacion)


def _valor(v: Any) -> Any:
    """Un valor por defecto, escrito para el archivo."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, (list, tuple)):
        return [_valor(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _valor(x) for k, x in v.items()}
    return repr(v)


def _sin_valor(v: Any) -> bool:
    """Si el campo no trae valor por defecto (es obligatorio)."""
    return v is ... or type(v).__name__ == "PydanticUndefinedType"


def _modelos_que_nombra(anotacion: Any) -> list[type]:
    """Los modelos de Pydantic que nombra un tipo, también dentro de Optional y list."""
    from pydantic import BaseModel

    hallados: list[type] = []
    pendientes = [anotacion]
    while pendientes:
        a = pendientes.pop()
        if isinstance(a, type) and issubclass(a, BaseModel):
            hallados.append(a)
        pendientes.extend(typing.get_args(a))
    return hallados


def modelo(cls: type) -> dict[str, Any]:
    """Los campos de un modelo de Pydantic, con su tipo, si son obligatorios, el valor por
    defecto y los límites; y las reglas que los limpian al entrar."""
    campos: dict[str, Any] = {}
    for nombre, campo in cls.model_fields.items():
        d: dict[str, Any] = {"tipo": tipo(campo.annotation), "obligatorio": campo.is_required()}
        if not campo.is_required():
            if campo.default_factory is not None:
                fabrica = getattr(campo.default_factory, "__name__", "una función")
                d["por_defecto"] = f"(lo arma {fabrica})"
            else:
                d["por_defecto"] = _valor(campo.default)
        limites = {}
        for m in campo.metadata:
            for atributo in _LIMITES:
                v = getattr(m, atributo, None)
                if v is not None:
                    limites[atributo] = _valor(v)
        if limites:
            d["limites"] = limites
        campos[nombre] = d
    salida: dict[str, Any] = {"campos": campos}
    salida["campos_que_no_conoce"] = cls.model_config.get("extra") or "ignore"
    decoradores = cls.__pydantic_decorators__
    reglas = sorted(
        f"{nombre}: {', '.join(d.info.fields)} ({d.info.mode})"
        for nombre, d in decoradores.field_validators.items()
    ) + sorted(
        f"{nombre}: el modelo entero ({d.info.mode})"
        for nombre, d in decoradores.model_validators.items()
    )
    if reglas:
        salida["reglas"] = reglas
    return salida


def modelos_con_sus_partes(*clases: type) -> dict[str, Any]:
    """Cada modelo y los que lleva adentro (los de `GlosaResult`: `SoportesCitados`…)."""
    vistos: dict[str, Any] = {}
    pendientes = list(clases)
    while pendientes:
        cls = pendientes.pop(0)
        if cls.__name__ in vistos:
            continue
        vistos[cls.__name__] = modelo(cls)
        for campo in cls.model_fields.values():
            pendientes.extend(_modelos_que_nombra(campo.annotation))
    return vistos


def formulario(funcion: Any) -> dict[str, Any]:
    """Los campos del formulario de una ruta: los `Form(...)` y los `File(...)`."""
    from fastapi import params as fp

    campos: dict[str, Any] = {}
    for nombre, p in inspect.signature(funcion).parameters.items():
        d = p.default
        if isinstance(d, fp.File):
            clase = "archivo"
        elif isinstance(d, fp.Form):
            clase = "campo"
        else:
            continue  # `request`, la base de datos, el usuario: no los manda la pantalla
        e: dict[str, Any] = {"clase": clase, "tipo": tipo(p.annotation)}
        e["obligatorio"] = _sin_valor(d.default)
        if not e["obligatorio"]:
            e["por_defecto"] = _valor(d.default)
        campos[nombre] = e
    return campos


def ruta(app: Any, camino: str, metodo: str = "POST") -> dict[str, Any]:
    """Una ruta de la aplicación: qué función la atiende, qué código devuelve si sale bien,
    qué modelo declara y los campos de su formulario."""
    for r in app.routes:
        if getattr(r, "path", None) == camino and metodo in (getattr(r, "methods", None) or ()):
            declarado = getattr(r, "response_model", None)
            return {
                "funcion": r.endpoint.__name__,
                "codigo_si_sale_bien": getattr(r, "status_code", None) or 200,
                "devuelve": tipo(declarado) if declarado is not None else "(sin declarar)",
                "formulario": formulario(r.endpoint),
            }
    raise LookupError(f"no existe la ruta {metodo} {camino}")


def firma(funcion: Any) -> dict[str, Any]:
    """Lo que recibe una función (sin `self`) y lo que devuelve."""
    sig = inspect.signature(funcion)
    recibe: dict[str, Any] = {}
    for nombre, p in sig.parameters.items():
        if nombre == "self":
            continue
        e: dict[str, Any] = {"tipo": tipo(p.annotation)}
        e["obligatorio"] = p.default is inspect.Parameter.empty
        if not e["obligatorio"]:
            e["por_defecto"] = _valor(p.default)
        recibe[nombre] = e
    return {"recibe": recibe, "devuelve": tipo(sig.return_annotation)}


def contrato_declarado() -> dict[str, Any]:
    """Lo que el código declara que entra a «analizar» y lo que sale."""
    from app.main import app
    from app.models.schemas import GlosaInput, GlosaResult
    from app.services.glosa_service import GlosaService

    return {
        "rutas": {
            "POST /analizar": ruta(app, "/analizar"),
            "POST /analizar/async": ruta(app, "/analizar/async"),
        },
        "servicio": {"GlosaService.analizar": firma(GlosaService.analizar)},
        "modelos": modelos_con_sus_partes(GlosaInput, GlosaResult),
    }


# ── Lo que de verdad sale ────────────────────────────────────────────────────


def forma(valor: Any) -> Any:
    """La forma de una respuesta: las llaves y la clase de cada valor, sin los valores.

    Una lista se describe por la forma de sus elementos (`[cada uno]`); si viene vacía,
    no se sabe qué lleva y se anota «lista vacía»."""
    if valor is None:
        return NULO
    if isinstance(valor, bool):
        return SI_O_NO
    if isinstance(valor, (int, float)):
        return NUMERO
    if isinstance(valor, str):
        return TEXTO
    if isinstance(valor, dict):
        return {str(k): forma(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        if not valor:
            return LISTA_VACIA
        return {CADA_UNO: _juntar([forma(v) for v in valor])}
    return type(valor).__name__


def _juntar(formas: list[Any]) -> Any:
    """Una sola forma para los elementos de una lista: la unión de sus llaves."""
    unicas: list[Any] = []
    for f in formas:
        if f not in unicas:
            unicas.append(f)
    if len(unicas) == 1:
        return unicas[0]
    if all(isinstance(f, dict) and CADA_UNO not in f for f in unicas):
        llaves = sorted({k for f in unicas for k in f})
        return {k: _juntar([f[k] for f in unicas if k in f]) for k in llaves}
    return " o ".join(
        sorted(f if isinstance(f, str) else json.dumps(f, ensure_ascii=False) for f in unicas)
    )


def _es_lista(f: Any) -> bool:
    return f == LISTA_VACIA or (isinstance(f, dict) and CADA_UNO in f)


# ── Comparar y explicar ──────────────────────────────────────────────────────


def _lugar(donde: str, llave: str) -> str:
    if llave == CADA_UNO:
        return f"{donde}[…]"
    return f"{donde}.{llave}" if donde else llave


def _corto(x: Any) -> str:
    if isinstance(x, str):
        return f"«{x}»"
    texto = json.dumps(x, ensure_ascii=False, sort_keys=True)
    return texto if len(texto) <= 90 else texto[:87] + "…"


def diferencias(antes: Any, ahora: Any, donde: str = "") -> list[str]:
    """Lo que cambió entre el contrato guardado y el de ahora, un renglón por cambio.

    Una lista vacía no cuenta como cambio frente a una con elementos: vacía no dice qué
    lleva. Lo demás se compara exacto."""
    if antes == ahora:
        return []
    if _es_lista(antes) and _es_lista(ahora) and LISTA_VACIA in (antes, ahora):
        return []
    if isinstance(antes, dict) and isinstance(ahora, dict):
        salida: list[str] = []
        for k in antes:
            if k not in ahora:
                salida.append(f"{_lugar(donde, k)}: ya no está (era {_corto(antes[k])})")
        for k in ahora:
            if k not in antes:
                salida.append(f"{_lugar(donde, k)}: es nuevo ({_corto(ahora[k])})")
        for k in antes:
            if k in ahora:
                salida += diferencias(antes[k], ahora[k], _lugar(donde, k))
        return salida
    return [f"{donde or '(todo)'}: era {_corto(antes)}, ahora es {_corto(ahora)}"]


def explicar(cambios: list[str], parte: str) -> str:
    """El mensaje de la prueba cuando el contrato cambió."""
    tope = 40
    renglones = "\n  - ".join(cambios[:tope])
    if len(cambios) > tope:
        renglones += f"\n  … y {len(cambios) - tope} más"
    return (
        f"Cambió el contrato de «analizar» ({parte}):\n  - {renglones}\n\n"
        "Si el cambio NO era a propósito, es un defecto: la pantalla, el agente de lotes y "
        "las herramientas mandan y leen estos campos, y un nombre distinto no da error, se "
        "pierde en silencio.\n"
        "Si era a propósito, revise que static/ y tools/ lean lo nuevo (o dejen de leer lo "
        "que se quitó), y vuelva a grabar el contrato con:\n"
        f"    {COMO_SE_REGRABA}"
    )


# ── El archivo ───────────────────────────────────────────────────────────────


def leer(archivo: Path = ARCHIVO) -> dict[str, Any]:
    return json.loads(archivo.read_text(encoding="utf-8"))


def escribir(
    declarado: dict[str, Any], respuestas: dict[str, Any], archivo: Path = ARCHIVO
) -> None:
    contenido = {
        "_que_es": QUE_ES,
        "_como_se_regraba": COMO_SE_REGRABA,
        "declarado": declarado,
        "respuestas": respuestas,
    }
    archivo.write_text(
        json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="El contrato de «analizar»: compara el de ahora con el guardado, o lo graba."
    )
    parser.add_argument(
        "--grabar",
        action="store_true",
        help="vuelve a grabar tests/golden/contrato_de_analizar.json (solo si el cambio "
        "es a propósito)",
    )
    args = parser.parse_args(argv)
    entorno = dict(os.environ)
    if args.grabar:
        entorno[VARIABLE_PARA_GRABAR] = "1"
    else:
        entorno.pop(VARIABLE_PARA_GRABAR, None)
    # Un solo proceso: al grabar, el archivo lo escribe una sola prueba al final.
    orden = [sys.executable, "-m", "pytest", PRUEBA, "-q", "--no-header", "-p", "no:cacheprovider"]
    orden += ["-p", "no:xdist"]
    return subprocess.call(orden, cwd=RAIZ, env=entorno)


if __name__ == "__main__":
    raise SystemExit(main())
