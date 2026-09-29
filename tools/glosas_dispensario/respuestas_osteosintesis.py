"""Contesta las glosas del Dispensario por «dispositivo sin factura de compra».

QUÉ GLOSA CONTESTA (17-09-2026). El Dispensario Médico de Bucaramanga objeta
el 25 % o el 30 % del valor de los dispositivos médicos y del material de
osteosíntesis con dos textos:

    «SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO NO SOPORTADO CON FACTURA
     DE COMPRA»                                                    (SO0601)

    «SE OBJETA INSUMO MEDICOQUIRURGICO SIN SOPORTE DE FACTURA DE COMPRA NO
     RECONOCIBLE CON SOBRECOSTO … SE OBJETA EL 30% DE SU PRECIO FACTURADO»
                                                                   (SO4201)

POR QUÉ NO SE CONTESTAN TODAS IGUAL. Porque no todas se pueden ganar con el
mismo papel, y decirle a la entidad que un insumo está en un anexo donde no
está es regalarle la glosa —ellos tienen el anexo, se lo enviamos por correo
el 10 de marzo de 2026—. Este bot separa cuatro casos y sólo escribe la
plantilla completa cuando el soporte existe de verdad:

  1. TARIFA LISTADA — el código FMO está en el Anexo 09 de la resolución que
     regía el día del servicio, y el valor facturado coincide con él. Se
     responde con todo: precio, acto administrativo, fecha de notificación y
     el argumento de que la factura de compra no es soporte exigible.
  2. TARIFA POR VALOR — el renglón viene rotulado con el CUPS del
     procedimiento, pero su valor es el de un único material del anexo. Se
     responde, y se marca VERIFICAR: hay que confirmarlo contra la
     descripción quirúrgica antes de radicar.
  3. FUERA DEL ANEXO — insumo médico-quirúrgico que no es osteosíntesis (los
     códigos FMQ). La Resolución 100 **no** lo cubre. Se responde sólo con lo
     que sí es cierto —que la factura de compra no es exigible— y se deja
     dicho qué documento tiene que aportar el área de Costos.
  4. OTRA CAUSAL — la observación no habla de factura de compra ni de lista
     de precios (p. ej. un estudio de patología sin interpretación en la
     evolución). Se saca del lote y se dice por qué.

CON QUÉ PERMISOS SE CORRE. Con la sesión normal de Windows, sin elevación.

    py tools\\glosas_dispensario\\respuestas_osteosintesis.py <export> [salida]

`<export>` es el listado de objeciones del DGH: el .xlsx exportado o el mismo
texto pegado en un .txt/.tsv separado por tabuladores. Salen dos archivos
hermanos, `.csv` y `.md`, con una fila por renglón glosado.

OJO CON LA COLUMNA «DOCUMENTO DEL PACIENTE». El export del DGH no la trae. Lo
que trae es `FacturaCartera.Tercero.Documento`, que es el **NIT del pagador**
—901541137 es el Dispensario, no un paciente—. Se copia tal cual porque es lo
que hay, y se avisa acá para que nadie lo confunda: el documento del paciente
se saca de la factura, no de este listado.
"""

from __future__ import annotations

import csv
import os
import sys

_RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _RAIZ)
sys.path.insert(0, os.path.join(_RAIZ, "tools"))

from _dinero import a_entero, a_texto  # noqa: E402

# El texto y la clasificación viven en el motor desde el 29-09-2026: la
# pantalla contesta la misma glosa con el mismo texto que este bot, sin dos
# copias que se puedan separar.
from app.services.factura_de_compra import (  # noqa: E402,F401
    OTRO_SOPORTE,
    SOPORTES_QUIRURGICOS,
    SUSTENTO_TARIFARIO,
    clasificar_renglon,
    es_de_este_lote,
    porcentaje_objetado,
    redactar,
)

# ─── Las columnas del export del DGH ──────────────────────────────────────
# Se buscan por nombre porque el DGH cambia el orden entre exportaciones.
COLUMNAS = {
    "factura": "FacturaCartera.Factura",
    "tercero": "FacturaCartera.Tercero.Documento",
    "fecha": "FacturaCartera.Fecha",
    "causal": "ListadoConceptos.ConceptoObjecion.Codigo",
    "codigo": "ListadoConceptos.ServicioProductoFactura.Codigo",
    "descripcion": "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "valor": "ListadoConceptos.ValorObjecion",
    "observacion": "ListadoConceptos.Observaciones",
}

# ─── Lectura del export ───────────────────────────────────────────────────


def _filas_de_texto(ruta: str) -> list[dict[str, str]]:
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        lector = csv.DictReader(fh, delimiter="\t")
        return [{(k or "").strip(): (v or "") for k, v in fila.items()} for fila in lector]


def _filas_de_excel(ruta: str) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    hoja = load_workbook(ruta, read_only=True, data_only=True).active
    filas = hoja.iter_rows(values_only=True)
    encabezado = [str(c or "").strip() for c in next(filas)]
    return [
        {
            encabezado[i]: ("" if v is None else str(v))
            for i, v in enumerate(fila)
            if i < len(encabezado)
        }
        for fila in filas
    ]


def leer_export(ruta: str) -> list[dict[str, str]]:
    if ruta.lower().endswith((".xlsx", ".xlsm")):
        return _filas_de_excel(ruta)
    return _filas_de_texto(ruta)


def _pesos(valor: float | int | None) -> str:
    """Se muestra con el único formateador del repo, no con uno propio."""
    return "" if valor is None else a_texto(valor)


def _numero(texto: object) -> int | None:
    """Se lee con el único lector del repo (`tools/_dinero.py`).

    Nada de una regla propia: el repo ya tuvo diez copias de ésta y cuatro
    estaban mal. Lo que no se entiende vale 0, y acá 0 es «no hay valor».
    """
    v = a_entero(texto)
    return v or None


# ─── La clasificación ─────────────────────────────────────────────────────


def clasificar(fila: dict[str, str]) -> dict[str, object]:
    """Decide con qué se contesta este renglón, o si no se contesta acá."""
    caso = clasificar_renglon(
        codigo=fila.get(COLUMNAS["codigo"]) or "",
        descripcion=fila.get(COLUMNAS["descripcion"]) or "",
        observacion=fila.get(COLUMNAS["observacion"]) or "",
        causal=fila.get(COLUMNAS["causal"]) or "",
        fecha=(fila.get(COLUMNAS["fecha"]) or "").strip(),
        objetado=_numero(fila.get(COLUMNAS["valor"])),
    )
    return {
        "factura": (fila.get(COLUMNAS["factura"]) or "").strip(),
        "tercero": (fila.get(COLUMNAS["tercero"]) or "").strip(),
        **caso,
    }


# ─── Los entregables ──────────────────────────────────────────────────────

ENCABEZADOS = [
    "Número de Factura",
    "Documento del Paciente",
    "Código del Insumo Glosado",
    "Descripción del Insumo",
    "Valor de la Glosa",
    "Respuesta Generada",
    "Clasificación",
    "Verificar antes de radicar",
]


def a_filas(casos: list[dict[str, object]]) -> list[list[str]]:
    return [
        [
            str(c["factura"]),
            str(c["tercero"]),
            str(c["codigo"]),
            str(c["descripcion"]),
            _pesos(c["valor_objetado"]),
            redactar(c),
            str(c["tipo"]),
            str(c["verificar"]),
        ]
        for c in casos
    ]


def escribir_csv(filas: list[list[str]], ruta: str) -> None:
    with open(ruta, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";", quoting=csv.QUOTE_ALL)
        w.writerow(ENCABEZADOS)
        w.writerows(filas)


def escribir_legible(casos: list[dict[str, object]], ruta: str) -> None:
    """La misma respuesta, pero para leerla y pegarla renglón por renglón.

    La tabla sirve para el archivo; para trabajar no: una celda con veinte
    líneas de texto no se lee. Acá va un bloque por renglón, agrupado por lo
    que se puede probar, y lo marcado sale primero en cada bloque.
    """
    orden = ["TARIFA LISTADA", "TARIFA POR VALOR", "FUERA DEL ANEXO", "OTRA CAUSAL"]
    titulo = {
        "TARIFA LISTADA": "Osteosíntesis del Anexo 09 — listo para radicar",
        "TARIFA POR VALOR": "Renglón con el CUPS del procedimiento — confirmar y radicar",
        "FUERA DEL ANEXO": "No es osteosíntesis — falta el acto de Costos",
        "OTRA CAUSAL": "Fuera de este lote — se contesta con otro soporte",
    }
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write("# Respuestas a las glosas del Dispensario Médico\n\n")
        total = sum(int(c["valor_objetado"] or 0) for c in casos)
        fh.write(f"{len(casos)} renglones · {_pesos(total)} objetados\n\n")
        for tipo in orden:
            grupo = [c for c in casos if c["tipo"] == tipo]
            if not grupo:
                continue
            plata = sum(int(c["valor_objetado"] or 0) for c in grupo)
            fh.write(f"\n## {titulo[tipo]} — {len(grupo)} renglones, {_pesos(plata)}\n")
            for c in grupo:
                fh.write(f"\n### {c['codigo']} · {c['descripcion']}\n\n")
                fh.write(f"- **Factura:** {c['factura']} · **Causal:** {c['causal']}\n")
                fh.write(f"- **Objetado:** {_pesos(c['valor_objetado'])}")
                if c["facturado"]:
                    fh.write(f" de {_pesos(c['facturado'])} facturados")
                fh.write("\n")
                if c["verificar"]:
                    fh.write(f"- ⚠ **Verificar antes de radicar:** {c['verificar']}\n")
                fh.write(f"\n> {redactar(c)}\n")


def escribir_markdown(filas: list[list[str]], ruta: str) -> None:
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write("| " + " | ".join(ENCABEZADOS) + " |\n")
        fh.write("|" + "---|" * len(ENCABEZADOS) + "\n")
        for f in filas:
            fh.write(
                "| " + " | ".join(x.replace("|", "\\|").replace("\n", " ") for x in f) + " |\n"
            )


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    entrada = argv[1]
    salida = argv[2] if len(argv) > 2 else os.path.splitext(entrada)[0] + "_RESPUESTAS"
    salida = os.path.splitext(salida)[0]

    casos = [clasificar(f) for f in leer_export(entrada)]
    filas = a_filas(casos)
    escribir_csv(filas, salida + ".csv")
    escribir_markdown(filas, salida + ".md")
    escribir_legible(casos, salida + "_LEGIBLE.md")

    conteo: dict[str, int] = {}
    plata: dict[str, int] = {}
    for c in casos:
        t = str(c["tipo"])
        conteo[t] = conteo.get(t, 0) + 1
        plata[t] = plata.get(t, 0) + int(c["valor_objetado"] or 0)
    print(f"{len(casos)} renglones leídos de {entrada}")
    for t in sorted(conteo):
        print(f"  · {t:<18} {conteo[t]:>3} renglones   {_pesos(plata[t])}")
    marcados = sum(1 for c in casos if c["verificar"])
    if marcados:
        print(f"  ⚠ {marcados} renglones quedan marcados para verificar antes de radicar.")
    print(f"\nEscritos:\n  {salida}.csv\n  {salida}.md\n  {salida}_LEGIBLE.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
