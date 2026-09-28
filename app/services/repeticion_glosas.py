"""Repetir las glosas grabadas con el código de hoy, sin llamar a la IA.

POR QUÉ EXISTE (28-09-2026)
---------------------------
Para saber si un arreglo mejora los escritos, hasta hoy había que volver a
correr el lote con la IA de verdad y leer el PDF. Con la grabadora
(`grabadora_glosas.py`) cada glosa queda guardada con lo que la IA contestó.
Aquí se vuelve a pasar cada una por el motor de hoy, devolviéndole a cada
llamada la respuesta grabada: lo único que cambia es el código. Sale gratis,
se repite cuantas veces haga falta y no hay que pedirle nada al auditor.

QUÉ DICE DE CADA GLOSA
----------------------
  · IGUAL: el escrito salió idéntico.
  · CAMBIÓ: el escrito cambió, sin bloqueos ni avisos de citas nuevos.
  · MEJOR: se fue un bloqueo o un aviso del verificador de citas, y no llegó
    ninguno nuevo.
  · PEOR: apareció un bloqueo para radicar o un aviso del verificador que antes
    no estaba. Esto es lo primero que hay que mirar.
  · NO SE PUDO: el análisis reventó, o el código de hoy le pidió a la IA algo
    que la corrida grabada no le pidió (entonces la glosa hay que correrla de
    verdad para ver el resultado).

LO QUE NO PRUEBA
----------------
La respuesta de la IA es la de la primera vez. Si el arreglo cambia lo que se
le pide a la IA (el prompt), la repetición no dice qué contestaría ahora: eso
solo lo dice una corrida real. El informe cuenta en cuántas glosas el prompt de
hoy ya no es el que se grabó. Los contratos, las tarifas y los soportes del
share se leen como están hoy, no como estaban el día de la grabación.
"""

from __future__ import annotations

import asyncio
import contextlib
import difflib
import html
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Iterator, Optional

from app.services import grabadora_glosas as grab

# En la repetición nada sale del PC: ni la IA de verdad ni la analítica. El
# auditor pre-IA (MULTI_AGENT_HABILITADO) llama a Anthropic por su cuenta, por
# fuera de las tres funciones que se interceptan, así que va apagado.
_APAGADO_EN_LA_REPETICION = {
    "MULTI_AGENT_HABILITADO": "0",
    "POSTHOG_API_KEY": "",
    "GLOSA_GRABAR_GLOSAS": "0",
}
_BANDERAS_DEL_CAMINO = ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO")

IGUAL = "IGUAL"
CAMBIO = "CAMBIÓ"
MEJOR = "MEJOR"
PEOR = "PEOR"
NO_SE_PUDO = "NO SE PUDO"


class LlamadaBloqueada(RuntimeError):
    """Algo intentó llegar a la IA de verdad durante la repetición."""


@dataclass
class Repeticion:
    glosa_id: int
    factura: str
    codigo: str
    eps: str
    grabada_el: str
    version_grabada: str
    estado: str
    detalle: str = ""
    bloqueos_antes: list[str] = field(default_factory=list)
    bloqueos_ahora: list[str] = field(default_factory=list)
    avisos_antes: int = 0
    avisos_ahora: int = 0
    correcciones_nuevas: list[str] = field(default_factory=list)
    correcciones_que_ya_no: list[str] = field(default_factory=list)
    diferencias: list[str] = field(default_factory=list)
    faltaron: list[str] = field(default_factory=list)
    sobraron: list[str] = field(default_factory=list)
    prompts_distintos: int = 0
    segundos: float = 0.0


def bloquear_la_ia(servicio: Any, contador: Optional[list] = None) -> None:
    """Ningún proveedor responde en la repetición: si alguien llega, revienta.

    Las tres funciones que llaman a la IA ya devuelven lo grabado antes de
    tocar a un proveedor. Esto es la red de abajo: si algún camino nuevo llama
    a un proveedor directo, la repetición lo dice en vez de gastar plata.
    """

    def _bloqueada(nombre: str):
        async def _no(*_a, **_k):
            if contador is not None:
                contador.append(nombre)
            raise LlamadaBloqueada(f"{nombre}: en la repetición no se llama a la IA de verdad")

        return _no

    for nombre in ("_llamar_anthropic", "_llamar_groq_con_retry", "_llamar_gemini_con_retry"):
        setattr(servicio, nombre, _bloqueada(nombre))


@contextlib.contextmanager
def _entorno(valores: dict[str, str]) -> Iterator[None]:
    antes = {k: os.environ.get(k) for k in valores}
    try:
        for k, v in valores.items():
            os.environ[k] = v
        yield
    finally:
        for k, v in antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


async def repetir_una(
    servicio: Any,
    grabada: grab.GlosaGrabada,
    *,
    ruta=None,
    limite_segundos: float = 180.0,
) -> Repeticion:
    """Pasa una glosa grabada por el motor de hoy y la compara con la grabada."""
    inicio = time.monotonic()
    base = Repeticion(
        glosa_id=grabada.id,
        factura=grabada.factura,
        codigo=grabada.codigo_glosa,
        eps=grabada.eps,
        grabada_el=grabada.creado_en,
        version_grabada=grabada.version_motor,
        estado=NO_SE_PUDO,
    )
    try:
        pdfs_meta = grabada.entradas.get("pdfs") or []
        pdfs = grab.pdfs_de(grabada.id, ruta) if any(p.get("guardado") for p in pdfs_meta) else []
        if len(pdfs) < len(pdfs_meta):
            base.detalle = "Faltó un PDF que por su tamaño no se guardó. "
        argumentos = grab.argumentos_para_repetir(grabada, pdfs)
        banderas = grabada.entradas.get("banderas") or {}
        entorno = {b: str(banderas.get(b) or "") for b in _BANDERAS_DEL_CAMINO}
        entorno.update(_APAGADO_EN_LA_REPETICION)
        with _entorno(entorno), grab.repitiendo(grabada.llamadas) as sesion:
            nuevo = await asyncio.wait_for(servicio.analizar(**argumentos), limite_segundos)
    except Exception as e:  # noqa: BLE001 - cada glosa se informa, ninguna tumba la corrida
        base.detalle += f"{type(e).__name__}: {e}"[:500]
        base.segundos = round(time.monotonic() - inicio, 1)
        return base
    base.faltaron = [rol for rol, _tipo in sesion.faltaron]
    base.sobraron = [ll.rol for ll in sesion.sobrantes()]
    base.prompts_distintos = sesion.prompts_distintos
    base.segundos = round(time.monotonic() - inicio, 1)
    nuevo_dict = nuevo.model_dump(mode="json") if hasattr(nuevo, "model_dump") else dict(nuevo)
    return comparar(grabada.resultado, nuevo_dict, base)


def comparar(viejo: dict, nuevo: dict, r: Repeticion) -> Repeticion:
    """Lo que cambió entre el escrito grabado y el de hoy."""
    from app.services.glosa_service import _bloqueos_para_radicar

    r.bloqueos_antes = _bloqueos_para_radicar(
        viejo.get("dictamen") or "", viejo.get("verificacion_citas")
    )
    r.bloqueos_ahora = _bloqueos_para_radicar(
        nuevo.get("dictamen") or "", nuevo.get("verificacion_citas")
    )
    r.avisos_antes = _avisos(viejo.get("verificacion_citas"))
    r.avisos_ahora = _avisos(nuevo.get("verificacion_citas"))
    corr_antes = [str(c) for c in (viejo.get("correcciones") or [])]
    corr_ahora = [str(c) for c in (nuevo.get("correcciones") or [])]
    r.correcciones_nuevas = [c for c in corr_ahora if c not in corr_antes]
    r.correcciones_que_ya_no = [c for c in corr_antes if c not in corr_ahora]
    paciente = [viejo.get("paciente"), nuevo.get("paciente")]
    frases_antes = _frases(viejo.get("dictamen") or "")
    frases_ahora = _frases(nuevo.get("dictamen") or "")
    r.diferencias = [
        sin_paciente(linea, paciente)
        for linea in difflib.unified_diff(frases_antes, frases_ahora, lineterm="", n=0)
        if linea[:1] in "+-" and not linea.startswith(("+++", "---"))
    ]
    r.correcciones_nuevas = [sin_paciente(c, paciente) for c in r.correcciones_nuevas]
    r.correcciones_que_ya_no = [sin_paciente(c, paciente) for c in r.correcciones_que_ya_no]

    nuevos_bloqueos = [b for b in r.bloqueos_ahora if b not in r.bloqueos_antes]
    se_fueron = [b for b in r.bloqueos_antes if b not in r.bloqueos_ahora]
    if r.faltaron:
        r.estado = NO_SE_PUDO
        r.detalle += (
            "El código de hoy le pidió a la IA algo que la corrida grabada no le pidió "
            f"({', '.join(r.faltaron)}): esta glosa hay que correrla de verdad."
        )
    elif nuevos_bloqueos or r.avisos_ahora > r.avisos_antes:
        r.estado = PEOR
    elif se_fueron or r.avisos_ahora < r.avisos_antes:
        r.estado = MEJOR
    elif frases_antes != frases_ahora or r.correcciones_nuevas or r.correcciones_que_ya_no:
        r.estado = CAMBIO
    else:
        r.estado = IGUAL
    return r


def _avisos(verificacion: Any) -> int:
    """Hallazgos ALTA y MEDIA del verificador de citas (los BAJA no bloquean)."""
    if not isinstance(verificacion, dict):
        return 0
    return sum(
        1
        for i in verificacion.get("issues") or []
        if isinstance(i, dict) and str(i.get("severidad", "")).upper() in ("ALTA", "MEDIA")
    )


_ETIQUETA = re.compile(r"<[^>]+>")
_BLOQUE = re.compile(r"</?(?:p|div|li|br|h\d|tr|td|table|ul|ol)\b[^>]*>", re.IGNORECASE)
_FIN_DE_FRASE = re.compile(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ«\"(0-9])")


def _frases(dictamen_html: str) -> list[str]:
    """El escrito en frases, para que la diferencia se lea frase por frase."""
    texto = _BLOQUE.sub("\n", dictamen_html or "")
    texto = html.unescape(_ETIQUETA.sub(" ", texto))
    frases: list[str] = []
    for bloque in texto.split("\n"):
        bloque = re.sub(r"\s+", " ", bloque).strip()
        if bloque:
            frases.extend(f.strip() for f in _FIN_DE_FRASE.split(bloque) if f.strip())
    return frases


_DEFENSA_TECNICA = re.compile(r"(DEFENSA\s+T[ÉE]CNICA:\s*)([^$\n]+)", re.IGNORECASE)


def sin_paciente(texto: str, nombres: list[Any]) -> str:
    """El informe se puede pegar en el chat: sin el nombre del paciente."""
    salida = _DEFENSA_TECNICA.sub(r"\1<PACIENTE>", texto or "")
    for nombre in nombres:
        nombre = str(nombre or "").strip()
        if len(nombre) >= 5 and nombre.upper() not in ("N/A", "NO REGISTRA", "DESCONOCIDO"):
            salida = re.sub(re.escape(nombre), "<PACIENTE>", salida, flags=re.IGNORECASE)
    return salida


def resumen(repeticiones: list[Repeticion], version_hoy: str) -> str:
    """El informe en español llano, sin nombres de pacientes."""
    cuenta = {e: 0 for e in (IGUAL, CAMBIO, MEJOR, PEOR, NO_SE_PUDO)}
    for r in repeticiones:
        cuenta[r.estado] = cuenta.get(r.estado, 0) + 1
    prompts = sum(1 for r in repeticiones if r.prompts_distintos)
    renglones = [
        f"Repetí {len(repeticiones)} glosa(s) grabada(s) con el código de hoy "
        f"({version_hoy or 'versión desconocida'}), sin llamar a la IA.",
        f"  · Iguales: {cuenta[IGUAL]}",
        f"  · Cambiaron sin bloqueos ni avisos nuevos: {cuenta[CAMBIO]}",
        f"  · Mejores (se fue un bloqueo o un aviso): {cuenta[MEJOR]}",
        f"  · PEORES (bloqueo o aviso nuevo): {cuenta[PEOR]}",
        f"  · No se pudieron repetir: {cuenta[NO_SE_PUDO]}",
    ]
    if prompts:
        renglones.append(
            f"  En {prompts} el prompt de hoy ya no es el grabado: esas usan la respuesta vieja "
            "de la IA, y lo que contestaría hoy solo lo dice una corrida real."
        )
    for estado in (PEOR, NO_SE_PUDO, MEJOR, CAMBIO):
        grupo = [r for r in repeticiones if r.estado == estado]
        if not grupo:
            continue
        renglones += ["", f"── {estado} ──"]
        for r in grupo:
            renglones.append(
                f"#{r.glosa_id} · factura {r.factura or 's/n'} · {r.codigo or 's/código'} · "
                f"{r.eps or 's/EPS'} · grabada {r.grabada_el[:10]}"
            )
            if r.detalle:
                renglones.append(f"    {r.detalle}")
            for b in r.bloqueos_ahora:
                if b not in r.bloqueos_antes:
                    renglones.append(f"    + bloqueo nuevo: {b}")
            for b in r.bloqueos_antes:
                if b not in r.bloqueos_ahora:
                    renglones.append(f"    - se fue el bloqueo: {b}")
            if r.avisos_antes != r.avisos_ahora:
                renglones.append(
                    f"    avisos del verificador de citas: {r.avisos_antes} → {r.avisos_ahora}"
                )
            for c in r.correcciones_nuevas:
                renglones.append(f"    + aviso nuevo en pantalla: {c}")
            for c in r.correcciones_que_ya_no:
                renglones.append(f"    - ya no sale el aviso: {c}")
            for linea in r.diferencias[:12]:
                renglones.append(f"    {linea[:300]}")
            if len(r.diferencias) > 12:
                renglones.append(f"    … y {len(r.diferencias) - 12} diferencia(s) más")
    return "\n".join(renglones)
