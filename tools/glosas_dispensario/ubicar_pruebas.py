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
- un PDF escaneado sin capa de texto no da página: no se inventa una.

No guarda ni imprime el texto de las páginas (traen datos del paciente): solo el
nombre del archivo, la página y el término con que se halló.
"""

from __future__ import annotations

from pathlib import Path

from glosa_motor import (
    DOCUMENTOS_QUE_INVOCA,
    EXIGE_EL_SERVICIO,
    TERMINOS_DE_LOS_DOCUMENTOS,
    no_hallados,
)

from app.services.ubicacion_soportes import paginas_planas, primera_pagina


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

    Entre varios archivos gana el primero cuya página nombra el CUPS; si
    ninguno lo nombra, el primero en el orden del índice (salvo en el SOPORTE
    genérico, que exige el CUPS).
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
        if mejor:
            hallazgos[documento] = {
                "archivo": mejor[0],
                "pagina": mejor[1] + 1,
                "termino": mejor[2],
            }
    return hallazgos


def aviso_de_lo_no_hallado(tipo: str, hallazgos: dict) -> str:
    """La línea para la columna Aviso de CONTROL cuando falta algún soporte."""
    faltan = no_hallados(tipo, hallazgos)
    if not faltan:
        return ""
    return "Revisar: no se halló en los PDF de la factura " + _y_minusculas(faltan) + "."


def _y_minusculas(nombres: list[str]) -> str:
    bajos = [n.lower() for n in nombres]
    return bajos[0] if len(bajos) == 1 else ", ".join(bajos[:-1]) + " y " + bajos[-1]
