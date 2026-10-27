"""Dónde está, en los PDF radicados de la factura, cada soporte que invoca la respuesta.

P-117 (docs/DECISIONES_DEL_AUDITOR.md). Yesid, 27-10-2026: «ya que tenemos en
indenixador trabajando y buscando los soportes se deberia traer ese soporte e
incluso la hoja y pagina de donde esta». Ese día escogió que el soporte se
NOMBRE en el texto con el archivo y la página del PDF (contada desde 1), y que,
si no se encuentra, vaya la frase de MG-02 y la glosa quede para revisar.

Cómo se busca:
- los PDF son los del índice que el bot de lotes ya arma al recorrer Y:
  (`bot_lote_dispensario.indexar_soportes`): no se vuelve a recorrer la red;
- cada PDF se lee una sola vez (`leer_pdfs`), y se busca el título de cada
  documento página por página (`app/services/ubicacion_soportes.py`);
- gana la página que además nombra el CUPS de la fila; en el SOPORTE genérico,
  una página que no lo nombra no cuenta;
- si ningún título está en una página con el CUPS, vale la página que lo nombra
  dentro del archivo de ese documento según la Res. 2284/2023 (DQX descripción
  quirúrgica, PDX resultado, HAM administración, OPF orden), siempre que no traiga
  el título de otro documento (`glosa_motor.PREFIJOS_DE_LOS_DOCUMENTOS`);
- un PDF escaneado sin capa de texto no da página: no se inventa una.

No guarda ni imprime el texto de las páginas (traen datos del paciente): solo el
nombre del archivo, la página y el término con que se halló.
"""

from __future__ import annotations

from pathlib import Path

from glosa_motor import (
    DOCUMENTOS_QUE_INVOCA,
    EXIGE_EL_SERVICIO,
    PREFIJOS_DE_LOS_DOCUMENTOS,
    TERMINOS_DE_LOS_DOCUMENTOS,
    no_hallados,
)

from app.services.ubicacion_soportes import _sin_tildes, paginas_planas, primera_pagina

# El encabezado de cada hoja del HUS dice «HISTORIA CLÍNICA»: no es el título de
# otro documento.
_TITULOS_DE_OTROS = {
    d: tuple(
        _sin_tildes(t)
        for otro, terminos in TERMINOS_DE_LOS_DOCUMENTOS.items()
        if otro not in (d, "LA HISTORIA CLÍNICA")
        for t in terminos
    )
    for d in PREFIJOS_DE_LOS_DOCUMENTOS
}


def leer_pdfs(rutas: list[Path]) -> list[tuple[str, list[str]]]:
    """[(nombre del archivo, páginas en mayúsculas sin tildes)] de los PDF que
    se puedan leer, en el orden en que vienen (el del índice: la factura
    electrónica primero)."""
    leidos = []
    for ruta in rutas:
        try:
            datos = Path(ruta).read_bytes()
        except OSError:
            continue
        planas = paginas_planas(datos)
        if planas:
            leidos.append((Path(ruta).name, planas))
    return leidos


def ubicar_pruebas(tipo: str, leidos: list[tuple[str, list[str]]], cups: str = "") -> dict:
    """{documento: {archivo, pagina, termino}} de lo que se halló.

    Entre varios archivos gana el primero cuya página trae el título y nombra
    el CUPS; después, la página que nombra el CUPS en el archivo de ese
    documento (`por_el_archivo`); si ninguna lo nombra, el primer título en el
    orden del índice (salvo en el SOPORTE genérico, que exige el CUPS).
    """
    if tipo not in DOCUMENTOS_QUE_INVOCA or not leidos:
        return {}
    documentos, _alternativos = DOCUMENTOS_QUE_INVOCA[tipo]
    exige = tipo in EXIGE_EL_SERVICIO
    if exige and not str(cups or "").strip():
        return {}
    hallazgos: dict = {}
    for documento in documentos:
        terminos = TERMINOS_DE_LOS_DOCUMENTOS[documento]
        mejor = None
        for nombre, planas in leidos:
            h = primera_pagina(planas, terminos, junto_a=cups or "", solo_junto_a=exige)
            if h is None:
                continue
            pagina, termino, con_el_servicio = h
            if mejor is None or (con_el_servicio and not mejor[3]):
                mejor = (nombre, pagina, termino, con_el_servicio)
            if con_el_servicio:
                break
        if mejor and mejor[3]:
            hallazgos[documento] = _hallazgo(mejor[0], mejor[1], mejor[2])
            continue
        por_archivo = _en_su_archivo(documento, leidos, cups)
        if por_archivo:
            hallazgos[documento] = por_archivo
        elif mejor:
            hallazgos[documento] = _hallazgo(mejor[0], mejor[1], mejor[2])
    return hallazgos


def _hallazgo(archivo: str, indice: int, termino: str) -> dict:
    return {"archivo": archivo, "pagina": indice + 1, "termino": termino}


def prefijo_del_archivo(nombre: str) -> str:
    """«PDX_900006037_HUS1.PDF» → «PDX»; vacío si el nombre no tiene «_»."""
    nombre = Path(str(nombre)).name
    return nombre.split("_", 1)[0].strip().upper() if "_" in nombre else ""


def _en_su_archivo(documento: str, leidos: list[tuple[str, list[str]]], cups: str) -> dict:
    """La primera página que nombra el CUPS en el archivo de ese documento según
    la Res. 2284/2023, sin el título de otro documento; vacío si no hay."""
    prefijos = PREFIJOS_DE_LOS_DOCUMENTOS.get(documento, ())
    junto = _sin_tildes(cups)
    if not prefijos or not junto:
        return {}
    otros = _TITULOS_DE_OTROS[documento]
    for nombre, planas in leidos:
        prefijo = prefijo_del_archivo(nombre)
        if prefijo not in prefijos:
            continue
        for i, pagina in enumerate(planas):
            if junto in pagina and not any(t in pagina for t in otros):
                return {**_hallazgo(nombre, i, prefijo), "por_el_archivo": True}
    return {}


def como_se_hallo(hallazgo: dict) -> str:
    """Cómo se halló, en claro, para la hoja SOPORTES CITADOS y el diagnóstico."""
    if hallazgo.get("por_el_archivo"):
        return f"Archivo {hallazgo['termino']} de la Res. 2284/2023 y la página nombra el CUPS"
    return f"Título «{hallazgo['termino']}» en esa página"


def aviso_de_lo_no_hallado(tipo: str, hallazgos: dict) -> str:
    """La línea para la columna Aviso de CONTROL cuando falta algún soporte."""
    faltan = no_hallados(tipo, hallazgos)
    if not faltan:
        return ""
    return "Revisar: no se halló en los PDF de la factura " + _y_minusculas(faltan) + "."


def _y_minusculas(nombres: list[str]) -> str:
    bajos = [n.lower() for n in nombres]
    return bajos[0] if len(bajos) == 1 else ", ".join(bajos[:-1]) + " y " + bajos[-1]
