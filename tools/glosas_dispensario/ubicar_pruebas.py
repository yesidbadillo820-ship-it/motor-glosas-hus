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
  documento página por página (`app/services/ubicacion_soportes.py`, donde
  vive la búsqueda desde el 27-10: la usa también «Analizar glosa», MP-13);
- gana la página que además nombra el CUPS de la fila; en el SOPORTE genérico,
  una página que no lo nombra no cuenta;
- lo que así no se halla (lo que antes iba con «pone a disposición»; en el
  SOPORTE genérico, solo si no se halló ninguno) se busca en el archivo de ese
  documento según la Res. 2284/2023 (DQX descripción quirúrgica, PDX resultado,
  HAM administración, OPF orden): vale la página que nombra el CUPS, sin el
  título de otro documento y sin estar dentro de una hoja de gasto
  (`ubicacion_soportes.PREFIJOS_DE_LOS_DOCUMENTOS`);
- un PDF escaneado sin capa de texto no da página: no se inventa una.

No guarda ni imprime el texto de las páginas (traen datos del paciente): solo el
nombre del archivo, la página y el término con que se halló.
"""

from __future__ import annotations

from glosa_motor import DOCUMENTOS_QUE_INVOCA, EXIGE_EL_SERVICIO, no_hallados

# 27-10-2026 (MP-13): la búsqueda vive en `app/services/ubicacion_soportes.py`,
# con el mismo texto y la misma lógica, para que «Analizar glosa» busque con el
# mismo código. Aquí queda lo que es de las plantillas del bot. Los nombres se
# siguen importando desde este módulo (diagnosticar_soportes, el bot de lotes y
# sus pruebas).
from app.services.ubicacion_soportes import (  # noqa: F401 — se reexportan
    como_se_hallo,
    leer_pdfs,
    prefijo_del_archivo,
    ubicar_en_los_pdf,
    vale_por_el_archivo,
)


def ubicar_pruebas(tipo: str, leidos: list[tuple[str, list[str]]], cups: str = "") -> dict:
    """{documento: {archivo, pagina, termino}} de lo que se halló para la
    plantilla `tipo`, con el catálogo del bot (`ubicacion_soportes.ubicar_en_los_pdf`).

    Entre varios archivos gana el primero cuya página trae el título y nombra
    el CUPS; si ninguna lo nombra, el primer título en el orden del índice
    (salvo en el SOPORTE genérico, que exige el CUPS). Lo que así no se halla se
    busca en el archivo de ese documento.
    """
    if tipo not in DOCUMENTOS_QUE_INVOCA:
        return {}
    documentos, alternativos = DOCUMENTOS_QUE_INVOCA[tipo]
    return ubicar_en_los_pdf(
        documentos, leidos, cups, alternativos=alternativos, exige=tipo in EXIGE_EL_SERVICIO
    )


def aviso_de_lo_no_hallado(tipo: str, hallazgos: dict) -> str:
    """La línea para la columna Aviso de CONTROL cuando falta algún soporte."""
    faltan = no_hallados(tipo, hallazgos)
    if not faltan:
        return ""
    return "Revisar: no se halló en los PDF de la factura " + _y_minusculas(faltan) + "."


def _y_minusculas(nombres: list[str]) -> str:
    bajos = [n.lower() for n in nombres]
    return bajos[0] if len(bajos) == 1 else ", ".join(bajos[:-1]) + " y " + bajos[-1]
