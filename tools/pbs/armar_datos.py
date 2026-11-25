"""Arma los dos archivos de datos del motor para la cobertura del plan de beneficios
(24-11-2026, G-60; los usa `app/services/cobertura_pbs.py`):

1) `app/data/pbs_res2765_2025_anexo1.json` — el Anexo 1 de la Res. 2765 de 2025,
   con las correcciones vistas en la imagen de la página (cada una dice cuál).
2) `app/data/atc_cum_invima.json.gz` — el código ATC y el principio activo de cada
   expediente del Código Único de Medicamentos (INVIMA).

PARA REHACERLO: primero `tools/pbs/leer_anexo1.py` (da `anexo1_limpio.json`).
Luego, el CUM del INVIMA en datos.gov.co, una carpeta con un archivo por conjunto:

    for id in i7cb-raxc vwwf-4ftk vgr4-gemg spzp-dfuc; do
      curl -G "https://www.datos.gov.co/resource/$id.json" \\
        --data-urlencode '$select=expediente,atc,descripcionatc,principioactivo' \\
        --data-urlencode '$group=expediente,atc,descripcionatc,principioactivo' \\
        --data-urlencode '$limit=300000' -o "invima/pa_$id.json"
    done
    python -I tools/pbs/armar_datos.py anexo1_limpio.json invima app/data

(i7cb-raxc: vigentes; vwwf-4ftk: vencidos; vgr4-gemg: en trámite de renovación;
spzp-dfuc: otros estados.) Las correcciones de abajo son de la resolución de 2025:
con otra, se vuelven a mirar las páginas.
"""

from __future__ import annotations

import gzip
import json
import re
import sys

# Lo que el escaneo leyó mal y se corrigió mirando la imagen de la página (24-11-2026).
CORRECCIONES_VISTAS = {
    657: ("principio_activo", "LIDOCAÍNA", 55),
    658: ("principio_activo", "LIDOCAÍNA + ANTIPIRINA", 55),
    659: ("principio_activo", "LIDOCAÍNA + CETRIMONIO", 55),
    660: ("principio_activo", "LIDOCAÍNA + DEXTROSA (PESADA)", 55),
    661: ("principio_activo", "LIDOCAÍNA + ZINC ÓXIDO + HIDROCORTISONA + ALUMINIO ACETATO", 55),
    662: ("principio_activo", "LIDOCAÍNA CON EPINEFRINA", 55),
    663: ("principio_activo", "LIMECICLINA", 55),
    665: ("principio_activo", "LINEZOLID", 55),
}

GENERAL = "INCLUYE TODAS LAS CONCENTRACIONES Y FORMAS FARMACÉUTICAS"

# La sección A2 (79 filas, páginas 70 a 74) se revisó entera contra la imagen de
# las páginas el 24-11-2026: la financiación es la general en todas, salvo estas dos.
A2_FINANCIACION_VISTA = {
    1148: GENERAL + " UTILIZADAS EN HEMODIÁLISIS",
    1184: (
        GENERAL + ". ERLOTINIB SE ENCUENTRA EXCLUIDO DE LA FINANCIACIÓN CON RECURSOS PÚBLICOS "
        "DE SALUD EN LAS ENFERMEDADES O CONDICIONES ASOCIADAS SEÑALADAS EN LA RESOLUCIÓN 641 "
        "DE 2024 O LA NORMA QUE LA ADICIONE, MODIFIQUE O SUSTITUYA."
    ),
}
# Nombres de subgrupo que el escaneo leyó mal, tal como se ven en la página.
A2_NOMBRE_VISTO = {
    1142: "ANÁLOGOS DEL PÉPTIDO SIMILAR AL GLUCAGÓN TIPO 1 PARA EL TRATAMIENTO DE DIABETES MELLITUS TIPO 2",
    1144: "ZINC",
    1159: "ANTAGONISTAS DE ANGIOTENSINA II",
    1164: "INHIBIDORES DE LA TESTOSTERONA 5-ALFA REDUCTASA PARA EL TRATAMIENTO DE HIPERPLASIA PROSTÁTICA BENIGNA",
    1167: "PENICILINAS SENSIBLES A LA BETALACTAMASA",
    1187: "INHIBIDORES DE LA TIROSINA QUINASA DEL RECEPTOR 2 DEL FACTOR DE CRECIMIENTO EPIDÉRMICO HUMANO (HER2)",
}


def _codigo_atc(fila: dict) -> str:
    def arreglar(c: str) -> str:
        c = c.upper().replace(" ", "")
        if len(c) < 4:
            return c
        c = (
            c[0].replace("0", "O")
            + c[1:3].replace("O", "0").replace("Ó", "0").replace("I", "1").replace("L", "1")
            + c[3:]
        )
        return c

    m = re.search(r"ATC\s*[-–]?\s*([A-ZÓ0-9][A-Z0-9ÓIl ]{2,6}?)\s*[-+•■]", fila.get("subgrupo", ""))
    en_texto = arreglar(m.group(1)) if m else ""
    en_columna = arreglar(fila.get("atc", "").split()[0]) if fila.get("atc", "").strip() else ""
    for c in (en_texto, en_columna):
        if re.fullmatch(r"[A-Z]\d\d[A-Z]{1,2}", c):
            return c
    raise ValueError(
        f"fila {fila['n']}: ATC ilegible ({fila.get('atc')!r}, {fila.get('subgrupo')!r})"
    )


def _nombre_del_subgrupo(fila: dict, atc: str) -> str:
    s = fila.get("subgrupo", "")
    m = re.search(r"ATC\s*[-–]?\s*[A-ZÓ0-9][A-Z0-9ÓIl ]{2,6}?\s*[-+•■]\s*(.+)$", s)
    nombre = m.group(1) if m else s
    nombre = re.sub(r"\s+A3\.\s+FINANCIACIÓN.*$", "", nombre)  # el título de la sección siguiente
    nombre = re.sub(r"\s+CON RECURSOS DE LA UPC PARA MEDICAMENTOS.*$", "", nombre)
    return nombre.strip(" .")


def anexo(limpio: list[dict]) -> dict:
    a1, a2, a3, b = [], [], [], []
    for f in limpio:
        n = f["n"]
        if f["seccion"] == "A1":
            fila = {
                "n": n,
                "principio_activo": f["principio_activo"].lstrip("| ").strip(),
                "financiacion": f["financiacion"],
                "aclaracion": f.get("aclaracion", ""),
                "pagina": f["pagina"],
            }
            if n in CORRECCIONES_VISTAS:
                campo, valor, pag = CORRECCIONES_VISTAS[n]
                fila["leido_en_el_escaneo"] = fila[campo]
                fila[campo] = valor
                fila["corregido_mirando_la_pagina"] = pag
            a1.append(fila)
        elif f["seccion"] == "A2":
            atc = _codigo_atc(f)
            a2.append(
                {
                    "n": n,
                    "atc": atc,
                    "subgrupo": A2_NOMBRE_VISTO.get(n) or _nombre_del_subgrupo(f, atc),
                    "financiacion": A2_FINANCIACION_VISTA.get(n, GENERAL),
                    "pagina": f["pagina"],
                    "revisada_en_la_imagen": True,
                }
            )
        elif f["seccion"] == "A3":
            a3.append(
                {k: f.get(k, "") for k in ("n", "grupo", "financiacion", "criterio", "pagina")}
            )
        else:
            b.append(
                {
                    k: f.get(k, "")
                    for k in (
                        "n",
                        "codigo",
                        "principio_activo",
                        "financiacion",
                        "aclaracion",
                        "pagina",
                    )
                }
            )
    assert [x["n"] for x in a1] == list(range(1, 1133)), "A1 incompleta"
    assert [x["n"] for x in a2] == list(range(1133, 1212)), "A2 incompleta"
    assert [x["n"] for x in a3] == list(range(1212, 1222)), "A3 incompleta"
    assert [x["n"] for x in b] == list(range(1222, 1226)), "B incompleta"
    return {
        "norma": "Resolución 2765 del 30 de diciembre de 2025 (Ministerio de Salud y Protección Social)",
        "anexo": "Anexo 1 «Medicamentos y productos nutricionales financiados con recursos de la UPC»",
        "rige": "2026-01-01",
        "fuente": (
            "Copia escaneada y firmada de la resolución, con sus cuatro anexos (151 páginas), "
            "publicada en https://normograma.com/documentospdf/PDF/R_MSPS_2765_2025.pdf. "
            "El texto se leyó con el reconocimiento de caracteres del escaneo (páginas 35 a 75)."
        ),
        "leido": "2026-11-24",
        "advertencia": (
            "Leído de un escaneo: un nombre puede traer un error de lectura. El motor solo afirma "
            "la cobertura cuando el nombre coincide letra por letra, y la fila lleva su número y su "
            "página para que se compruebe en el PDF."
        ),
        "financiacion_general": GENERAL,
        "a1": a1,
        "a2": a2,
        "a3": a3,
        "b": b,
    }


def invima(carpeta: str) -> dict:
    conjuntos = {
        "i7cb-raxc": "vigentes",
        "vwwf-4ftk": "vencidos",
        "vgr4-gemg": "en trámite de renovación",
        "spzp-dfuc": "otros estados",
    }
    por_exp: dict[str, dict] = {}
    for ident in conjuntos:
        for r in json.load(open(f"{carpeta}/pa_{ident}.json", encoding="utf-8")):
            exp = (r.get("expediente") or "").strip()
            atc = (r.get("atc") or "").strip().upper()
            if not exp or not atc:
                continue
            d = por_exp.setdefault(exp, {"atc": {}, "pa": []})
            d["atc"].setdefault(atc, (r.get("descripcionatc") or "").strip().upper())
            pa = re.sub(r"\s+", " ", (r.get("principioactivo") or "").strip().upper())
            if pa and pa not in d["pa"]:
                d["pa"].append(pa)
    exp = {
        e: [[[a, desc] for a, desc in sorted(d["atc"].items())], d["pa"]]
        for e, d in sorted(por_exp.items())
    }
    return {
        "fuente": (
            "INVIMA, Código Único de Medicamentos, en datos.gov.co: «CÓDIGO ÚNICO DE MEDICAMENTOS "
            "VIGENTES» (i7cb-raxc), «VENCIDOS» (vwwf-4ftk), «EN TRÁMITE DE RENOVACIÓN» (vgr4-gemg) y "
            "«OTROS ESTADOS» (spzp-dfuc), actualizados por el INVIMA el 16-11-2026."
        ),
        "descargado": "2026-11-24",
        "formato": "expediente → [[ [atc, descripción ATC], … ], [principio activo registrado, …]]",
        "expedientes": exp,
    }


def main() -> None:
    limpio = json.load(open(sys.argv[1], encoding="utf-8"))
    datos = anexo(limpio)
    destino = sys.argv[3]
    with open(f"{destino}/pbs_res2765_2025_anexo1.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    inv = invima(sys.argv[2])
    with gzip.open(f"{destino}/atc_cum_invima.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(inv, fh, ensure_ascii=False, separators=(",", ":"))
    print(
        len(datos["a1"]),
        len(datos["a2"]),
        len(datos["a3"]),
        len(datos["b"]),
        len(inv["expedientes"]),
    )


if __name__ == "__main__":
    main()
