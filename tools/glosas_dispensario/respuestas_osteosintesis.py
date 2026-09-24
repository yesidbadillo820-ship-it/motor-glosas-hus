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
import re
import sys

_RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _RAIZ)
sys.path.insert(0, os.path.join(_RAIZ, "tools"))

from _dinero import a_entero, a_texto  # noqa: E402

from app.services import maos  # noqa: E402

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

# ─── El sustento que se cita, verificado contra la fuente ─────────────────
# No se parafrasea: si el hospital lo pone entre comillas, la entidad lo
# compara contra el original.
SOPORTES_QUIRURGICOS = (
    "EL NUMERAL 2.8 DEL LISTADO DE SOPORTES DE COBRO DEL ANEXO TÉCNICO No. 1 "
    "DE LA RESOLUCIÓN 1885 DE 2024 —«SERVICIOS DE INTERNACIÓN O PROCEDIMIENTOS "
    "QUIRÚRGICOS»— ENUMERA DE MANERA TAXATIVA LOS SOPORTES DE COBRO EXIGIBLES, "
    "Y LA FACTURA DE COMPRA DEL PROVEEDOR NO FIGURA ENTRE ELLOS. EL ARTÍCULO 21 "
    "DEL DECRETO 4747 DE 2007 DISPONE QUE «LA ENTIDAD RESPONSABLE DEL PAGO NO "
    "PODRÁ EXIGIR SOPORTES ADICIONALES A LOS DEFINIDOS PARA EL EFECTO POR EL "
    "MINISTERIO DE LA PROTECCIÓN SOCIAL»"
)

SUSTENTO_TARIFARIO = (
    "LA TARIFA INSTITUCIONAL SE SUSTENTA EN EL ARTÍCULO 87 DEL DECRETO 2423 DE "
    "1996, QUE FACULTA A LA INSTITUCIÓN PRESTADORA PARA FIJAR EL VALOR DE LO NO "
    "PREVISTO EN EL MANUAL TARIFARIO, EN CONCORDANCIA CON EL ARTÍCULO 1 DEL "
    "DECRETO 887 DE 2001"
)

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


# ─── Lo que pide la causal cuando no es de tarifa ─────────────────────────
# Sólo las que están verificadas contra el Anexo Técnico No. 1 de la
# Resolución 1885 de 2024. Las demás no llevan pista: el auditor la busca.
OTRO_SOPORTE: dict[str, str] = {
    "SO08": (
        " Esta causal es de apoyo diagnóstico: el Anexo Técnico No. 1 exige que "
        "tanto el RESULTADO como la INTERPRETACIÓN queden consignados en la "
        "historia clínica (numeral 2.8.5 para internación y cirugía). Se contesta "
        "anexando el informe del estudio y señalando la evolución donde se "
        "interpretó. Si no existen, la glosa está bien puesta."
    ),
}


# ─── Lo que dice la observación ───────────────────────────────────────────

_RE_PCT = re.compile(r"\b(\d{1,3})\s*(?:%|PORCIENTO|POR\s*CIENTO)", re.I)
_RE_COMPRA = re.compile(r"FACTURA\s+DE\s+COMPRA|FRA\s+DE\s+COMPRA", re.I)
_RE_PRECIOS = re.compile(r"LISTA\s+DE\s+PRECIOS|SOBRECOSTO|PRECIO\s+EFECTIVO", re.I)


def porcentaje_objetado(observacion: str) -> int | None:
    """El porcentaje que la entidad dice estar objetando, si lo dice."""
    m = _RE_PCT.search(observacion or "")
    if not m:
        return None
    pct = int(m.group(1))
    return pct if 1 <= pct <= 100 else None


def es_de_este_lote(observacion: str) -> bool:
    """¿La observación habla de factura de compra o de lista de precios?"""
    t = observacion or ""
    return bool(_RE_COMPRA.search(t) or _RE_PRECIOS.search(t))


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
    codigo = (fila.get(COLUMNAS["codigo"]) or "").strip()
    descripcion = re.sub(r"\s+", " ", (fila.get(COLUMNAS["descripcion"]) or "")).strip()
    observacion = re.sub(r"\s+", " ", (fila.get(COLUMNAS["observacion"]) or "")).strip()
    causal = (fila.get(COLUMNAS["causal"]) or "").strip().upper()
    fecha = (fila.get(COLUMNAS["fecha"]) or "").strip()
    objetado = _numero(fila.get(COLUMNAS["valor"]))
    pct = porcentaje_objetado(observacion)

    base: dict[str, object] = {
        "factura": (fila.get(COLUMNAS["factura"]) or "").strip(),
        "tercero": (fila.get(COLUMNAS["tercero"]) or "").strip(),
        "fecha": fecha,
        "causal": causal,
        "codigo": codigo,
        "descripcion": descripcion,
        "observacion": observacion,
        "valor_objetado": objetado,
        "porcentaje": pct,
        "facturado": None,
        "ficha": None,
        "verificar": "",
    }

    if not es_de_este_lote(observacion):
        base["tipo"] = "OTRA CAUSAL"
        base["verificar"] = (
            "La observación no habla de factura de compra ni de lista de precios, "
            "así que esta glosa NO se contesta con el tarifario institucional ni se "
            "radica con la plantilla de este lote."
            + OTRO_SOPORTE.get(causal[:4], OTRO_SOPORTE.get(causal[:2], ""))
        )
        return base

    # 1) El código FMO, tal cual, en el anexo que regía ese día.
    ficha = maos.buscar(codigo, fecha) if codigo.upper().startswith("FMO") else None
    if ficha:
        base["tipo"] = "TARIFA LISTADA"
        base["ficha"] = ficha
        base["facturado"] = ficha["precio"]
        if pct and objetado and round(ficha["precio"] * pct / 100) != objetado:
            base["verificar"] = (
                f"El {pct} % de la tarifa del anexo ({_pesos(ficha['precio'])}) no da "
                f"{_pesos(objetado)}. Puede ser más de una unidad: confirmá la cantidad "
                "facturada antes de radicar."
            )
        if ficha.get("advertencia"):
            base["verificar"] = (base["verificar"] + " " + str(ficha["advertencia"])).strip()
        return base

    # 2) El renglón vino con el CUPS del procedimiento: se busca por valor.
    #
    # Ojo con la aritmética: el 30 % de un valor entero tiene que dar un valor
    # entero. Si no cuadra, el porcentaje que escribió la entidad no es el que
    # aplicó, o la factura trae más de una unidad — y en ese caso NO se deduce
    # el valor facturado, se avisa. Caso real: FMQ5118, $494.155 objetados
    # bajo un texto que dice 30 %.
    if pct and objetado and objetado * 100 % pct != 0:
        base["verificar"] = (
            f"La entidad escribió que objeta el {pct} %, pero {_pesos(objetado)} no es "
            f"el {pct} % de ningún valor entero. Revisá en la factura el valor y la "
            "cantidad de este renglón: el porcentaje que aplicaron no es el que dicen."
        )
    if pct and objetado and objetado * 100 % pct == 0:
        facturado = objetado * 100 // pct
        candidatos = maos.precio_por_valor(facturado, fecha)
        if len(candidatos) == 1:
            base["tipo"] = "TARIFA POR VALOR"
            base["ficha"] = maos.buscar(candidatos[0]["codigo"], fecha)
            base["facturado"] = facturado
            base["verificar"] = (
                f"El renglón llegó rotulado «{descripcion}» pero su valor es, una sola "
                f"vez en todo el anexo, el de {candidatos[0]['codigo']} — "
                f"{candidatos[0]['descripcion']}. CONFIRMÁ contra la descripción "
                "quirúrgica si lo facturado fue el insumo antes de radicar."
            )
            return base
        base["facturado"] = facturado
        if len(candidatos) > 1:
            base["verificar"] = (
                f"{len(candidatos)} materiales del anexo valen {_pesos(facturado)}: "
                "el motor no elige. Desempatá con la descripción quirúrgica."
            )

    # 3) No es osteosíntesis del anexo. Se responde sólo lo que es cierto.
    base["tipo"] = "FUERA DEL ANEXO"
    cuanto = (
        f" Según el {pct} % objetado, el renglón se facturó en {_pesos(base['facturado'])}."
        if base["facturado"]
        else ""
    )
    base["verificar"] = (
        str(base["verificar"])
        + (" " if base["verificar"] else "")
        + "No es material del Anexo 09 (la Resolución 100 cubre osteosíntesis). "
        "El numeral 2.8.8 de la Resolución 1885 de 2024 SÍ hace exigible la lista "
        "de precios: pedile a Costos el acto administrativo que fija el precio de "
        "este insumo y anexalo. Sin él, la respuesta va incompleta." + cuanto
    ).strip()
    return base


# ─── La redacción ─────────────────────────────────────────────────────────


def _encabezado(caso: dict[str, object]) -> str:
    pct = caso["porcentaje"]
    cuanto = f"EL {pct} % DEL VALOR" if pct else "EL VALOR"
    que = f"{caso['descripcion']} ({caso['codigo']})" if caso["codigo"] else caso["descripcion"]
    return (
        f"SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA. SU ENTIDAD OBJETA {cuanto} "
        f"DE {que} POR NO ENCONTRARLO SOPORTADO CON LA FACTURA DE COMPRA DEL PROVEEDOR."
    )


def redactar(caso: dict[str, object]) -> str:
    """El párrafo que se radica, según lo que de verdad se puede probar."""
    tipo = caso["tipo"]
    objetado = _pesos(caso["valor_objetado"]) if caso["valor_objetado"] else "EL VALOR RETENIDO"
    cierre = f" SE SOLICITA LA CONCILIACIÓN Y EL PAGO DE {objetado} RETENIDOS."

    if tipo == "OTRA CAUSAL":
        return "SIN RESPUESTA AUTOMÁTICA — " + str(caso["verificar"])

    if tipo in ("TARIFA LISTADA", "TARIFA POR VALOR"):
        ficha = caso["ficha"]
        res = ficha["resolucion"]
        precio = _pesos(ficha["precio"])
        origen = (
            "ES EXACTAMENTE EL PRECIO DE VENTA UNITARIO QUE PARA ESE MISMO CÓDIGO FIJA"
            if tipo == "TARIFA LISTADA"
            else (
                f"CORRESPONDE, PESO POR PESO, AL PRECIO DE VENTA UNITARIO DEL CÓDIGO "
                f"INSTITUCIONAL {ficha['codigo']} — {ficha['descripcion']}, FIJADO EN"
            )
        )
        return (
            _encabezado(caso)
            + f" EL VALOR FACTURADO, {precio}, {origen} EL ANEXO No. 9 DE LA "
            + f"{maos.cita(res)} "
            + f"(GRUPO {ficha['grupo'].upper()}), ACTO ADMINISTRATIVO EN FIRME EXPEDIDO "
            + "POR LA GERENCIA DE LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER. "
            + "NO SE TRATA DE UNA COTIZACIÓN UNILATERAL NI DE UN SOBRECOSTO: ES LA "
            + "TARIFA INSTITUCIONAL, Y ESE ACTO CON SU ANEXO TARIFARIO LE FUE "
            + "COMUNICADO A SU ENTIDAD POR CORREO ELECTRÓNICO EL "
            + f"{maos.NOTIFICACION['fecha_texto'].upper()}, CON LO CUAL SE CUMPLIÓ EL "
            + "PRINCIPIO DE PUBLICIDAD. EN CONSECUENCIA NO ES PROCEDENTE NI OBLIGATORIA "
            + "LA EXIGENCIA DE FACTURAS DE COMPRA POR PACIENTE O POR EVENTO PARA EL "
            + f"RECONOCIMIENTO DEL PAGO: {SOPORTES_QUIRURGICOS}. {SUSTENTO_TARIFARIO}."
            + cierre
        )

    # FUERA DEL ANEXO: nada de Anexo 09. Sólo lo que se sostiene.
    return (
        _encabezado(caso)
        + f" {SOPORTES_QUIRURGICOS}. EL DISPOSITIVO SE ENCUENTRA SOPORTADO EN LA "
        + "DESCRIPCIÓN QUIRÚRGICA Y EN LA EPICRISIS APORTADAS CON LA FACTURA, QUE SON "
        + "LOS SOPORTES QUE ACREDITAN SU EMPLEO EN EL PROCEDIMIENTO. EL PRECIO "
        + "FACTURADO CORRESPONDE A LA TARIFA INSTITUCIONAL VIGENTE DE LA E.S.E. "
        + "HOSPITAL UNIVERSITARIO DE SANTANDER, QUE SE APORTA CON ESTA RESPUESTA "
        + "[ANEXAR EL ACTO ADMINISTRATIVO DEL ÁREA DE COSTOS QUE FIJA EL PRECIO DE "
        + "ESTE INSUMO]."
        + cierre
    )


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
