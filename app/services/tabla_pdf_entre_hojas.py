"""Tablas de PDF que siguen en la hoja siguiente sin quedar «montadas».

Lo usan el oficio de devolución de pre-auditoría (`oficio_devolucion_pdf.py`)
y el acta de conciliación (`acta_conciliacion_pdf.py`). Las dos tenían el
mismo defecto, porque las dos usaban la tabla de reportlab con
`splitInRow=1` y el orden por defecto (primero entre filas):

· 21-10-2026, oficio: la tabla repetía el encabezado azul a mitad de hoja y
  partía facturas cortas («EN SALUD» suelto arriba de la hoja siguiente).
· 22-10-2026, acta Nº 899 de una clínica, 68 glosas, reportado por Yesid con
  el PDF: «arreglar en el motor que cuando descargue un pdf no me salgan
  montados». En las hojas 1 y 2 el encabezado salía otra vez a mitad de hoja,
  y la glosa siguiente quedaba partida: una mitad al pie y la otra, sin
  número, arriba de la hoja siguiente.

Lo que pasaba: reportlab parte primero entre filas; el pedazo que sobra lo
vuelve a intentar en lo que queda de la MISMA hoja, con el encabezado
repetido, y como la fila siguiente no cabe, la parte por dentro ahí mismo.

Las reglas de esta tabla:

· Una fila que cabe en una hoja **no se parte**: si no cabe en lo que queda,
  pasa entera a la siguiente.
· Solo se parte la que es más alta que una hoja entera, o la primera de la
  primera hoja si no cabe (si no, la primera hoja quedaría solo con el
  título). Se parte DENTRO de la fila, al pie de la hoja, sin repetir el
  encabezado a mitad de hoja.
· A cada lado del corte quedan por lo menos `MINIMO_AL_PARTIR` puntos. Para
  el pedazo de arriba lo exige la librería (`splitInRow`); para el de abajo
  no, así que si la continuación sale más corta, se corta más arriba.

Usa métodos internos de reportlab (`_calc`, `_splitRows`,
`_getFirstPossibleSplitRowPosition`), revisados en la 4.2.5 que fija
requirements.txt. Las pruebas de tests/test_services/test_oficio_sale_completo.py
y test_acta_no_sale_montada.py los cubren: si una versión nueva los cambia,
fallan ahí.
"""

from __future__ import annotations

import functools
from typing import Any

# Lo mínimo que se deja de una fila partida a cada lado del corte, en puntos:
# unos tres renglones de la letra del oficio (9 puntos cada uno, más 6 de
# margen). Ni una frase suelta al pie de una hoja ni un renglón solo arriba de
# la siguiente.
MINIMO_AL_PARTIR = 30

# El marco de SimpleDocTemplate deja 6 puntos arriba y 6 abajo.
_MARGEN_DEL_MARCO = 12


def alto_de_la_hoja(alto_de_la_pagina: float, margen_arriba: float, margen_abajo: float) -> float:
    """Lo alto que se puede escribir en una hoja de SimpleDocTemplate."""
    return alto_de_la_pagina - margen_arriba - margen_abajo - _MARGEN_DEL_MARCO


@functools.lru_cache(maxsize=8)
def clase_tabla_entre_hojas(alto_hoja: float, larga: bool = False):
    """La clase de tabla para una hoja de `alto_hoja` puntos.

    `alto_hoja` va en la clase y no en cada tabla porque reportlab arma los
    pedazos de una tabla partida con la misma clase, sin copiarles nada más.
    `larga`: hereda de LongTable, que deja de medir los renglones cuando la
    hoja se llena (el acta de 11.239 renglones del 23-10-2026 no terminaba).
    """
    from reportlab.platypus import LongTable, Table

    Base = LongTable if larga else Table

    class TablaEntreHojas(Base):
        es_la_original = False  # solo la tabla que se arma, no sus pedazos

        def split(self, availWidth, availHeight):
            self._calc(availWidth, availHeight)
            n = self._getFirstPossibleSplitRowPosition(availHeight, ignoreSpans=1)
            altos = self._rowHeights
            # 2 puntos de margen: si «cabe» por un pelo y no cabía, la fila
            # nunca entraría en ninguna hoja y el PDF no se podría armar.
            # Como LongTable, la librería puede no haber medido los renglones
            # que no caben en esta hoja (quedan en None): sin medida, no se
            # supone que quepa.
            cabe_en_una_hoja = (
                0 < n < len(altos) and altos[n] is not None and altos[0] + altos[n] <= alto_hoja - 2
            )
            if cabe_en_una_hoja and not (n == 1 and self.es_la_original):
                # Solo entre filas. Si no cabe ni una fila, [] y la tabla
                # sigue entera en la hoja siguiente.
                return self._splitRows(availHeight, doInRowSplit=0)
            return self._partir_dentro(availWidth, availHeight)

        def _continuacion(self, partes):
            """Lo alto del pedazo de abajo de la fila partida, o None si la
            tabla no se partió dentro de una fila."""
            if len(partes) != 2:
                return None
            arriba, abajo = partes
            if len(arriba._cellvalues) + len(abajo._cellvalues) - 1 != len(self._cellvalues) + 1:
                return None
            alto = abajo._argH[1] if len(abajo._argH) > 1 else None
            return alto if isinstance(alto, (int, float)) else None

        def _partir_dentro(self, availWidth, availHeight):
            # La fila que se va a partir se alinea arriba. Centrada en vertical
            # (el acta usa MIDDLE), la librería rellena la continuación con
            # espacio en blanco para seguir centrando: quedaba un pedazo de 805
            # puntos con 4 de texto, que ya no se podía partir, y el PDF se caía.
            # Una fila que ocupa más de una hoja no tiene «centro» que respetar.
            n = self._getFirstPossibleSplitRowPosition(availHeight, ignoreSpans=1)
            if 0 < n < len(self._cellStyles):
                for estilo in self._cellStyles[n]:
                    if getattr(estilo, "valign", None) == "MIDDLE":
                        estilo.valign = "TOP"
            partes = Base.split(self, availWidth, availHeight)
            if not partes and availHeight >= alto_hoja - 2:
                # Red de seguridad: en una hoja nueva la fila tiene que salir.
                # Si con el mínimo de renglones no se puede, se parte como lo
                # hace la librería sola, antes que dejar al auditor sin PDF.
                minimo, self.splitInRow = self.splitInRow, 1
                try:
                    return Base.split(self, availWidth, availHeight)
                finally:
                    self.splitInRow = minimo
            resto = self._continuacion(partes)
            alto = availHeight
            for _ in range(8):
                if resto is None or resto >= MINIMO_AL_PARTIR:
                    break
                # La continuación salió de uno o dos renglones: se corta más
                # arriba. Si así ya no se puede, se queda el primer corte, que
                # no pierde texto.
                alto -= MINIMO_AL_PARTIR - resto
                self._calc(availWidth, alto)
                otra = self._splitRows(alto, doInRowSplit=1)
                resto_otra = self._continuacion(otra)
                if resto_otra is None:
                    break
                partes, resto = otra, resto_otra
            return partes

    return TablaEntreHojas


def tabla_entre_hojas(
    filas: list[list[Any]], alto_hoja: float, larga: bool = False, **opciones: Any
):
    """Una tabla con el encabezado en la primera fila (se repite arriba de cada
    hoja) que sigue en la hoja siguiente sin quedar montada. `larga=True` para
    tablas de miles de renglones (ver `clase_tabla_entre_hojas`)."""
    Tabla = clase_tabla_entre_hojas(alto_hoja, larga)
    tabla = Tabla(filas, repeatRows=1, splitByRow=0, splitInRow=MINIMO_AL_PARTIR, **opciones)
    tabla.es_la_original = True
    return tabla
