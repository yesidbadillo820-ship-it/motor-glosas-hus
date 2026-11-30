"""BOT RPA del lote de glosas del Dispensario — flujo completo por paquete GI.

Uso (en el equipo de cartera, desde C:\\motor-glosas\\repo):

    py tools\\glosas_dispensario\\bot_lote_dispensario.py --excel "D:\\...\\GLOSAS_X.xlsx"

Qué hace, en orden:
  1. Pide el código GI (o recíbelo con --gi) y crea la carpeta del paquete
     con su subcarpeta `soportes`: <base>\\<GI>\\soportes.
  2. Genera el Excel de respuestas con gen_lote.py — hereda la DIRECTRIZ CL:
     las objeciones CL de glosas Médica/Mixta NO se responden (van a la hoja
     "PARA GESTION MEDICA" y quedan intactas para la nota crédito del equipo
     médico).
  3. Recorre UNA vez las carpetas de soportes de radicación de la unidad Y:,
     arma el índice de PDF por factura y copia el de cada factura a `soportes`.
     Avisa qué carpetas de la lista no existen y deja en la carpeta GI
     `soportes_por_factura_<GI>.json` (qué PDF tiene cada factura), que es lo
     que lee `diagnosticar_soportes.py`.
  4. COTEJO DE COBRO (cotejo_tarifa.py): lee cada PDF con la cascada
     pdfplumber → PyPDF2 → OCR (extraer_factura_pdf.py), saca el valor por el
     que de verdad se facturó el servicio y lo compara con la tarifa pactada.
     Escribe al lado de cada respuesta si hay mayor valor cobrado, cuánto, y
     la RESPUESTA SUGERIDA. Si la misma diferencia porcentual se repite en el
     lote, es la actualización de tarifas del año y NO se sugiere aceptar. El
     Excel del cargue conserva el Valor Aceptado en 0: aceptar una glosa lo
     decide el auditor, no el bot.
  5. LA REDACCION, por escenario: el argumento de cada respuesta lo dicta el
     veredicto del cotejo, con las mismas cifras verificadas —
       · cobro a tarifa    → el valor facturado ES lo pactado: causal infundada;
       · vigencia 2026     → el mayor valor es el ajuste de los parágrafos 3
                             y 4 del contrato: el cobro es válido;
       · sobrecobro real   → se redacta la aceptación parcial (solo entra al
                             texto que se sube con --redactar-aceptacion).
     Fuera de esos tres manda la redacción prudente, que cita el PDF y el
     anexo pero no proclama cifras sin cotejo. Nada leido ni pactado = nada
     agregado (no se inventa).
  6. Si no se pasa --sin-cargue, corre el robot del portal
     (responder_glosas_simed.py) con el Excel del paquete.
  7. Convierte las evidencias de la corrida (los .png del robot) en el PDF
     del paquete <GI>.pdf y deja todo dentro de la carpeta GI. El PDF sale como
     el GI-33-5738-2026: carátula y, al pie de cada hoja, el GI, la factura y
     «Página N de M» (G-53).

Contrato 440 (DS-09): rigió hasta el 30-07-2026. Por defecto el bot NO lo
nombra: gen_lote.py redacta sin contrato y el paso 5 no agrega los párrafos que
lo citan (el tarifario y el de cada escenario del cotejo). Sí agrega lo leído
en el PDF, salvo en los escritos que defienden la tarifa, que van sin cifras
(DS-08). El cotejo queda en la hoja COTEJO DE COBRO solo como consulta.
`--con-contrato` es para lotes con servicios hasta el 30-07-2026 y vuelve a
citar el contrato.

Reglas: piloto antes de masivo (use --piloto HUS...), credenciales del portal
solo por variables de entorno (SIMED_USER / SIMED_PASSWORD), y español claro.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
sys.path.insert(0, str(AQUI))

import cotejo_tarifa  # noqa: E402  (el cotejo de lo facturado contra lo pactado)

RUTAS_SOPORTES_DEFECTO = [
    r"Y:\2. FEBRERO 2026 - SOPORTES RADICACION CARPETA 2",
    r"Y:\3. MARZO 2026 - SOPORTES RADICACION",
    r"Y:\4. ABRIL 2026 - SOPORTES RADICACION",
    r"Y:\5. MAYO 2026 - SOPORTES RADICACION",
    r"Y:\6. JUNIO 2026 - SOPORTES RADICACION",
    r"Y:\7. JULIO 2026 - SOPORTES RADICACION",
    r"Y:\8. AGOSTO 2026 - SOPORTES RADICACION",
    r"Y:\9.SEPTIEMBRE - SOPORTES RADICACION",
    # Listado del PC, 27-10-2026 (G-10): ahí estaba la HUS0000565194 del lote
    # del 26-10; sin ella, 70 de las 80 facturas salían «SIN SOPORTE EN Y:».
    r"Y:\10. OCTUBRE 2026 - SOPORTES RADICACION",
]
BASE_DEFECTO = r"D:\USUARIO CARTERA\Documents"


def asegurar_dependencias() -> None:
    """Autoinstala lo que falte (patrón de los bots del repo)."""
    for paquete, modulo in [
        ("openpyxl", "openpyxl"),
        ("pdfplumber", "pdfplumber"),
        ("PyPDF2", "PyPDF2"),
        ("pymupdf", "pymupdf"),
        ("pillow", "PIL"),
    ]:
        try:
            __import__(modulo)
        except ImportError:
            print(f"Instalando {paquete}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", paquete])


def factura_corta(fac: str) -> str:
    return str(fac).replace("HUS", "").lstrip("0") or "0"


RE_FACTURA_EN_NOMBRE = re.compile(r"HUS0*(\d{4,})", re.IGNORECASE)


def indexar_soportes(
    rutas: list[str],
    no_recorridas: list[str] | None = None,
    subcarpetas_sin_leer: dict[str, int] | None = None,
) -> dict[str, list[Path]]:
    """Recorre UNA sola vez las carpetas de radicación y arma el índice
    {número de factura → PDF que le corresponde}.

    Las carpetas de la unidad Y: vienen así:

        Y:\\9.SEPTIEMBRE - SOPORTES RADICACION\\DISPENSARIO\\LILIANA\\
            ENV-233972-OK\\HUS552002\\FEV_900006037_HUS552002.pdf

    o sea: la factura está en el nombre del archivo Y en el de su carpeta, y
    dentro de esa carpeta hay varios soportes (epicrisis, autorización...).
    Por eso el índice ordena los candidatos: primero la factura electrónica
    (los archivos `FEV_...`, que son los que traen el detalle del cobro),
    luego los que nombran la factura, y de último el resto de la carpeta.
    Entre meses manda el más reciente (el último de `rutas`).

    Recorrer una vez y no una por factura es lo que hace viable el lote: son
    ocho carpetas de red con decenas de miles de archivos.
    """
    indice: dict[str, list[tuple[tuple[int, int], Path]]] = {}
    for orden_raiz, raiz in enumerate(reversed(rutas)):  # el mes más reciente primero
        base = Path(raiz)
        if not base.is_dir():
            continue
        # 27-10-2026 (revisión en contra): desde Python 3.12, rglob se traga el
        # error de una subcarpeta que no se puede leer (la red se cae) y la
        # factura salía «sin soporte» sin ningún aviso. os.walk los reporta.
        errores: list[OSError] = []
        archivos = [
            Path(carpeta) / nombre
            for carpeta, _subcarpetas, nombres in os.walk(base, onerror=errores.append)
            for nombre in nombres
            if nombre.lower().endswith(".pdf")
        ]
        raiz_caida = [e for e in errores if Path(str(getattr(e, "filename", "") or "")) == base]
        if raiz_caida:
            print(f"    (no pude recorrer {raiz}: {raiz_caida[0]})")
            if no_recorridas is not None:
                no_recorridas.append(raiz)
            continue
        if errores:
            print(f"    ({raiz}: {len(errores)} subcarpeta(s) no se pudieron leer)")
            if subcarpetas_sin_leer is not None:
                subcarpetas_sin_leer[raiz] = len(errores)
        for pdf in archivos:
            en_nombre = {m.group(1).lstrip("0") for m in RE_FACTURA_EN_NOMBRE.finditer(pdf.name)}
            en_carpeta = {
                m.group(1).lstrip("0") for m in RE_FACTURA_EN_NOMBRE.finditer(pdf.parent.name)
            }
            for clave in en_nombre | en_carpeta:
                if clave in en_nombre:
                    prioridad = 0 if pdf.name.upper().startswith("FEV") else 1
                else:
                    prioridad = 2  # solo lo nombra la carpeta: es otro soporte
                indice.setdefault(clave, []).append(((orden_raiz, prioridad), pdf))
    return {
        clave: [ruta for _, ruta in sorted(cands, key=lambda c: c[0])]
        for clave, cands in indice.items()
    }


def rutas_que_no_existen(rutas: list[str]) -> list[str]:
    """Las carpetas de soportes de la lista que no están: `indexar_soportes`
    las salta sin decir nada."""
    return [r for r in rutas if not Path(r).is_dir()]


def _rutas_del_paso_3(rutas: list[str], extra: list[str] | None) -> list[str]:
    """La lista de carpetas a recorrer: la de --rutas-soportes más --rutas-extra.

    --rutas-soportes REEMPLAZA la lista; --rutas-extra le AGREGA (revisión del
    27-10: el aviso mandaba a la opción que reemplaza, y seguirlo dejaba por
    fuera las demás carpetas)."""
    return [*rutas, *[r for r in (extra or []) if r not in rutas]]


def carpetas_fuera_de_la_lista(rutas: list[str]) -> list[str]:
    """Las carpetas de radicación que hay en Y: y no están en la lista.

    27-10-2026: 70 de las 80 facturas del lote salieron «SIN SOPORTE EN Y:»
    porque la carpeta de octubre no estaba en la lista, y nada lo decía. Se
    mira un solo nivel (la carpeta madre de cada una de la lista), sin recorrer.
    """
    en_la_lista = {str(Path(r)).upper() for r in rutas}
    fuera = []
    for madre in sorted({Path(r).parent for r in rutas}, key=str):
        try:
            hijas = [c for c in madre.iterdir() if c.is_dir()]
        except OSError as e:
            # Se dice (28-11-2026): sin esto, «ninguna carpeta fuera de la lista» podía ser falso.
            print(f"    (no pude revisar {madre}: {e})")
            continue
        for c in sorted(hijas, key=lambda x: x.name):
            if "SOPORTES RADICACION" not in c.name.upper() or str(c).upper() in en_la_lista:
                continue
            # Una carpeta de la lista que la contiene (por ejemplo, Y:\ entero)
            # ya la recorre.
            if any(Path(r) in c.parents for r in rutas):
                continue
            fuera.append(str(c))
    return fuera


def soportes_por_factura(
    indice: dict[str, list[Path]],
    facturas: list[str],
    rutas: list[str],
    no_existen: list[str],
    no_recorridas: list[str] = (),
    fuera_de_la_lista: list[str] = (),
    subcarpetas_sin_leer: dict[str, int] | None = None,
) -> dict:
    """Lo que el índice tiene de cada factura del lote, para el diagnóstico.

    Los PDF van en el mismo orden en que los lee el paso 3b (la factura
    electrónica primero), para que `diagnosticar_soportes.py` mire exactamente
    lo mismo sin volver a recorrer Y:.
    """
    por_factura = {fac: [str(p) for p in indice.get(factura_corta(fac), [])] for fac in facturas}
    return {
        "rutas_recorridas": [r for r in rutas if r not in no_existen and r not in no_recorridas],
        "rutas_que_no_existen": list(no_existen),
        "rutas_que_no_se_pudieron_recorrer": list(no_recorridas),
        "carpetas_fuera_de_la_lista": list(fuera_de_la_lista),
        "subcarpetas_sin_leer": dict(subcarpetas_sin_leer or {}),
        "facturas": por_factura,
        "sin_soporte": [fac for fac, pdfs in por_factura.items() if not pdfs],
    }


def buscar_en_indice(indice: dict[str, list[Path]], fac: str) -> Path | None:
    """El PDF de la factura dentro del índice ya recorrido."""
    candidatos = indice.get(factura_corta(fac))
    return candidatos[0] if candidatos else None


def buscar_pdf_factura(fac: str, rutas: list[str]) -> Path | None:
    """Busca el PDF de UNA factura (recorre las carpetas). Para un lote entero
    use `indexar_soportes` una vez y luego `buscar_en_indice`."""
    return buscar_en_indice(indexar_soportes(rutas), fac)


def _tipo_de_la_plantilla(tipo: str) -> str:
    """La plantilla del motor de una línea del dump. «FACTURA DE COMPRA (X) ->
    MATERIALES» es la plantilla MATERIALES; el texto del 17-09 solo, ninguna."""
    t = str(tipo or "")
    return t.split("->")[-1].strip() if "->" in t else t


def poner_pruebas_en_excel(
    ruta_excel: Path, lineas: list[dict], indice: dict[str, list[Path]]
) -> tuple[int, int]:
    """Paso 3b (P-117): nombra cada soporte que invoca la respuesta con el archivo
    y la página del PDF donde está, y deja para revisar lo que no se halló.

    Yesid, 27-10-2026: el soporte se nombra, no se sube (el robot corre
    `--sin-soportes`); con la página del PDF; si no se halla, la frase de MG-02 y
    la glosa marcada. Cambia solo la oración de las pruebas que puso el motor;
    además escribe la hoja «SOPORTES CITADOS» para comprobarlo a ojo.
    Devuelve (soportes citados, glosas que quedaron para revisar).
    """
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    from glosa_motor import DOCUMENTOS_QUE_INVOCA, con_las_pruebas
    from ubicar_pruebas import aviso_de_lo_no_hallado, como_se_hallo, leer_pdfs, ubicar_pruebas

    con_pruebas = [
        d for d in lineas if _tipo_de_la_plantilla(d.get("tipo")) in DOCUMENTOS_QUE_INVOCA
    ]
    if not con_pruebas:
        return 0, 0
    facturas = sorted({d["factura"] for d in con_pruebas})
    print(
        f"      Buscando los soportes que se nombran, en los PDF de {len(facturas)} factura(s)..."
    )
    leidos_por_factura = {}
    for n, fac in enumerate(facturas, 1):
        rutas = indice.get(factura_corta(fac), [])
        leidos_por_factura[fac] = leer_pdfs(rutas)
        # 27-10-2026: decía «10 PDF con texto» contando también los escaneados.
        con_texto = sum(
            1 for _n, planas in leidos_por_factura[fac] if any(p.strip() for p in planas)
        )
        print(
            f"        {n}/{len(facturas)} {fac}: {len(rutas)} PDF en Y:, "
            f"{len(leidos_por_factura[fac])} PDF abiertos, {con_texto} con texto"
        )

    hallados: dict[tuple[str, int], tuple[str, dict]] = {}
    for d in con_pruebas:
        tipo = _tipo_de_la_plantilla(d["tipo"])
        hallados[(d["factura"], d["num"])] = (
            tipo,
            ubicar_pruebas(tipo, leidos_por_factura.get(d["factura"], []), d.get("cups", "")),
        )

    wb = load_workbook(ruta_excel)
    ws = wb["Respuestas Glosa"]
    for fila in ws.iter_rows(min_row=2):
        clave = (str(fila[0].value or "").strip(), int(fila[1].value or 0))
        if clave in hallados:
            tipo, h = hallados[clave]
            fila[7].value = con_las_pruebas(str(fila[7].value or ""), tipo, h)
    por_revisar = 0
    if "CONTROL" in wb.sheetnames:
        for fila in wb["CONTROL"].iter_rows(min_row=2):
            clave = (str(fila[0].value or "").strip(), int(fila[1].value or 0))
            if clave not in hallados or fila[5].value != "Respuestas Glosa":
                continue
            aviso = aviso_de_lo_no_hallado(*hallados[clave])
            if aviso:
                por_revisar += 1
                fila[6].value = " ".join(x for x in (fila[6].value, aviso) if x)

    if "SOPORTES CITADOS" in wb.sheetnames:
        del wb["SOPORTES CITADOS"]
    hoja = wb.create_sheet("SOPORTES CITADOS")
    hoja.append(
        ["Factura", "# Objeción", "Plantilla", "Documento", "Archivo", "Página", "Cómo se halló"]
    )
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E78")
    citados = 0
    for (fac, num), (tipo, h) in sorted(hallados.items()):
        documentos, _alt = DOCUMENTOS_QUE_INVOCA[tipo]
        for documento in documentos:
            if documento in h:
                citados += 1
                hoja.append(
                    [
                        fac,
                        num,
                        tipo,
                        documento,
                        h[documento]["archivo"],
                        h[documento]["pagina"],
                        como_se_hallo(h[documento]),
                    ]
                )
            else:
                hoja.append(
                    [fac, num, tipo, documento, None, None, "No se halló: va la frase de MG-02"]
                )
    for i, ancho in enumerate([16, 10, 20, 34, 48, 8, 44], 1):
        hoja.column_dimensions[get_column_letter(i)].width = ancho
    hoja.freeze_panes = "A2"
    wb.save(ruta_excel)
    return citados, por_revisar


def _plata(v) -> str:
    return f"${v:,.0f}".replace(",", ".")


def hallar_servicio_en_pdf(
    servicios: list[list], cups: str, descripcion: str
) -> tuple[str, int | None, list[int]] | None:
    """Ubica en las filas extraídas del PDF la del servicio glosado: primero
    por el código (con o sin sufijo), luego por palabras de la descripción.
    Devuelve (texto de la fila, último valor de la fila, todos sus importes)
    o None. Los importes van completos porque el cotejo necesita distinguir
    el valor unitario del total de la línea."""
    cod = re.sub(r"\s", "", str(cups or "")).upper()
    pelado = re.sub(r"[A-Z]+$", "", cod)
    palabras = [
        p
        for p in re.findall(r"[A-ZÑ]{4,}", str(descripcion or "").upper())
        if p not in ("PARA", "COMO")
    ]

    def importes_de(fila: list) -> list[int]:
        """Los valores en pesos de la fila, sin confundirlos con los códigos.

        El código del servicio (890275H, HUS0000542497) tiene letras y el
        centro de costo son dígitos sueltos: leerlos como plata fue el error
        que hacía ver un cobro de $890.275 donde había uno de $192.600. Por eso
        mandan los números escritos como dinero —con separador de miles o con
        $—, y solo si la fila no trae ninguno se miran los dígitos pelados.
        """
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from _dinero import a_entero  # noqa: PLC0415  (el UNICO lector de pesos)

        con_formato, pelados = [], []
        # Se mira token por token: pdfplumber a veces devuelve el renglón
        # entero en una sola celda ("890275H CONSULTA 1 192.600 192.600"), y
        # mirando la celda completa no se leía ningún valor.
        for celda in fila:
            for texto in str(celda or "").split():
                if not re.search(r"\d", texto):
                    continue
                limpio = re.sub(r"[\s$]", "", texto).upper().rstrip(".,")
                if re.search(r"[A-ZÑ]", limpio):  # 890275H, HUS0000542497, "12UND"
                    continue
                if limpio in (cod, pelado):  # el código del servicio, no un valor
                    continue
                n = a_entero(texto)
                if n < 100:  # cantidades y códigos cortos
                    continue
                (con_formato if re.search(r"[.,]", limpio) else pelados).append(n)
        return con_formato or pelados

    def resultado(fila: list) -> tuple[str, int | None, list[int]]:
        importes = importes_de(fila)
        texto = " ".join(" ".join(str(c) for c in fila).split())[:120]
        return texto, (importes[-1] if importes else None), importes

    for fila in servicios or []:
        fila_txt = " ".join(str(c) for c in fila).upper()
        if cod and (cod in fila_txt or (pelado and pelado in fila_txt)):
            return resultado(fila)
    for fila in servicios or []:
        fila_txt = " ".join(str(c) for c in fila).upper()
        if palabras and sum(1 for p in palabras if p in fila_txt) >= max(2, len(palabras) // 2):
            return resultado(fila)
    return None


def _quien(datos_pdf: dict | None) -> str:
    """«DEL USUARIO X» solo si el PDF trajo el nombre. Sin nombre, nada: el
    paciente no se inventa."""
    paciente = (datos_pdf or {}).get("paciente")
    return f" DEL USUARIO {paciente}" if paciente else ""


def _reparto(cotejo: dict) -> str:
    """La glosa, repartida: qué parte choca contra el anexo firmado.

    Es lo que vuelve concreta la respuesta. Si la EPS descuenta $113.500 de una
    factura de $192.600, está reconociendo $79.100 por un servicio que el
    propio anexo pacta en $180.000: esos $100.900 no admiten discusión, y se
    dicen con nombre propio en vez de pedir el levantamiento en abstracto.
    """
    reconocido = cotejo.get("reconocido")
    sin_sustento = cotejo.get("sin_sustento") or 0
    if reconocido is None or sin_sustento <= 0:
        return ""
    return (
        f" EL PAGADOR RECONOCE UNICAMENTE {_plata(reconocido)} Y DESCUENTA "
        f"{_plata(cotejo.get('objetado') or 0)}, DE MODO QUE {_plata(sin_sustento)} DEL "
        "DESCUENTO SE APARTAN DE LA TARIFA PACTADA EN EL ANEXO SUSCRITO POR LAS PARTES."
    )


def es_concepto_de_tarifas(codigo_glosa: str) -> bool:
    """Las causales TA**** del manual único de glosas son las de tarifas."""
    return str(codigo_glosa or "").strip().upper().startswith("TA")


def defiende_la_tarifa(detalle: str) -> bool:
    """¿El escrito de gen_lote.py defiende la tarifa? Entonces va sin cifras
    (DS-08), aunque el código de la glosa no sea TA: «… ADEMÁS MVC», o la
    entidad alega que no hay acuerdo."""
    t = str(detalle or "").upper()
    return "Y NO A UN MAYOR VALOR COBRADO" in t or "NO EXISTIRÍA UN ACUERDO DE VOLUNTADES" in t


def parrafo_tarifario(cups: str, servicio: str, tarifa: dict | None) -> str | None:
    """El argumento de una glosa de TARIFAS, SIN una sola cifra.

    Decisión del auditor (07-09-2026): en las glosas de tarifas la respuesta
    no lleva valores. Dar el valor facturado y el pactado le sirve al pagador
    para hacer la resta y ratificar por la diferencia; el hospital gana el
    punto por el título contractual —el código está pactado en el anexo que
    ambas partes firmaron—, no por la aritmética.

    Lo que sí se dice, porque consta en el anexo: bajo qué modalidad quedó
    pactado el código. Si el anexo lo trae como tarifa propia de la ESE, la
    referencia SOAT que el pagador aplica no es la pactada, y eso por sí solo
    tumba la causal.
    """
    if not tarifa:
        return None
    etiqueta = " ".join(f"{cups} {servicio}".split()).strip() or "EL SERVICIO GLOSADO"
    propia = "PROPIA" in (tarifa.get("modalidad") or "")
    pactado = (
        "SE ENCUENTRA PACTADO EN EL ANEXO TARIFARIO DEL CONTRATO "
        "440-DIGSA-DMBUG-2025 CON TARIFA PROPIA DE LA ESE HOSPITAL UNIVERSITARIO DE "
        "SANTANDER, Y NO POR REFERENCIA SOAT"
        if propia
        else "SE ENCUENTRA PACTADO EN EL ANEXO TARIFARIO DEL CONTRATO 440-DIGSA-DMBUG-2025"
    )
    cierre = (
        "EL DESCUENTO SE SUSTENTA EN UNA REFERENCIA TARIFARIA DISTINTA DE LA PACTADA, "
        "APLICADA DE MANERA UNILATERAL POR EL PAGADOR Y SIN ACUERDO QUE SUSTITUYA EL "
        "ANEXO, POR LO QUE LA CAUSAL CARECE DE SUSTENTO CONTRACTUAL."
        if propia
        else "EL DESCUENTO NO SE APOYA EN LA TARIFA PACTADA ENTRE LAS PARTES, POR LO QUE "
        "LA CAUSAL CARECE DE SUSTENTO CONTRACTUAL."
    )
    return (
        f"VERIFICADO EL SERVICIO {etiqueta} CONTRA EL ANEXO TARIFARIO DEL ACUERDO DE "
        f"VOLUNTADES SUSCRITO ENTRE LAS PARTES, EL CODIGO {pactado}. LA FACTURACION SE "
        "EFECTUO CONFORME A ESE ANEXO Y AL ACTO ADMINISTRATIVO TARIFARIO INSTITUCIONAL "
        "VIGENTE A LA FECHA DE LA PRESTACION, QUE EL CONTRATO RECONOCE ENTRE LAS PARTES. "
        f"{cierre}"
    )


def parrafo_por_escenario(
    cotejo: dict,
    datos_pdf: dict | None,
    servicio_pdf: tuple | None,
    cups: str = "",
    servicio: str = "",
    factura: str = "",
) -> str | None:
    """Redacta el argumento según el escenario matemático que dictó el cotejo.

    Tres caminos, uno por veredicto, todos con las mismas cifras que el
    cotejo verificó (nada se recalcula acá, para que el texto y las columnas
    del Excel no puedan contradecirse):

      1. COBRO A TARIFA  → el valor facturado ES la tarifa: causal infundada.
      2. MAYOR VALOR POR VIGENCIA → el mayor valor es la actualización 2026
         de los parágrafos 3 y 4: el cobro es contractualmente válido.
      3. MAYOR VALOR VERIFICADO → hay sobrecobro real: se plantea la
         aceptación parcial por la diferencia.

    Fuera de esos tres (sin cotejo posible, o cobro por debajo de lo pactado)
    devuelve None y manda la redacción prudente de `parrafo_evidencia`, que
    no proclama cifras sin cotejo.

    OJO con el escenario 3: este texto acepta una glosa. Quien decide subirlo
    al portal es el auditor (`--redactar-aceptacion`), nunca el bot solo.
    """
    archivo = str((datos_pdf or {}).get("archivo") or "").upper()
    fuente = f" {archivo}" if archivo else ""
    # De dónde salió el valor facturado, dicho con precisión: el soporte que
    # se leyó, o —cuando el PDF no estaba a la mano— la factura en el sistema
    # de cartera del hospital. Nunca se cita un documento que no se abrió.
    if archivo:
        visto = f"AL REVISAR EL SOPORTE{fuente}"
        verificado = f"VERIFICANDO LA FACTURA{fuente}"
        validado = f"VALIDADO EL SOPORTE{fuente}"
    else:
        visto = verificado = validado = (
            f"VERIFICADA LA FACTURA {factura} EN EL SISTEMA DE CARTERA DE LA ESE"
            if factura
            else "VERIFICADO EL VALOR FACTURADO EN EL SISTEMA DE CARTERA DE LA ESE"
        )
    # El servicio se nombra como lo conoce la EPS (código y descripción del
    # export), no con la fila cruda del PDF: esa lleva cantidades y valores
    # sueltos que dentro de la frase se leen como un error. La fila leída
    # queda en la columna FUENTE DEL COTEJO, que es donde sirve.
    etiqueta = " ".join(f"{cups} {servicio}".split()).strip() or (
        servicio_pdf[0] if servicio_pdf else "EL SERVICIO GLOSADO"
    )
    facturado = cotejo.get("valor_facturado")
    pactada = cotejo.get("tarifa")
    veredicto = cotejo.get("veredicto")

    if veredicto == cotejo_tarifa.A_TARIFA:
        return (
            f"{visto}{_quien(datos_pdf)}, EL SERVICIO {etiqueta} SE FACTURO POR "
            f"{_plata(facturado)}, QUE ES EXACTAMENTE LA TARIFA QUE EL ANEXO 6.2 DEL "
            "CONTRATO 440-DIGSA-DMBUG-2025 PACTA PARA ESE CODIGO. NO EXISTE MAYOR VALOR "
            "COBRADO: EL DESCUENTO CARECE DE SUSTENTO CONTRACTUAL." + _reparto(cotejo)
        )

    if veredicto == cotejo_tarifa.POR_VIGENCIA:
        # La tesis principal es el ANEXO, no el ajuste del año: lo que el
        # pagador reconoce está por debajo de la tarifa pactada, y esa parte
        # de la glosa cae sola. El ajuste se explica aparte, sin anunciar
        # ningún documento que no vaya efectivamente adjunto.
        return (
            f"{verificado}{_quien(datos_pdf)}, EL SERVICIO {etiqueta} SE FACTURO POR "
            f"{_plata(facturado)}. EL ANEXO 6.2 DEL CONTRATO 440-DIGSA-DMBUG-2025 PACTA "
            f"PARA ESE CODIGO UNA TARIFA PROPIA DE LA ESE DE {_plata(pactada)}, QUE ES LA "
            "QUE OBLIGA A LAS PARTES Y NO LA REFERENCIA SOAT QUE EL PAGADOR APLICA DE "
            "MANERA UNILATERAL." + _reparto(cotejo) + " LA DIFERENCIA RESTANTE CORRESPONDE "
            "AL AJUSTE DE LA VIGENCIA 2026 QUE EL PARAGRAFO 4 DEL MISMO CONTRATO PREVE "
            "PARA LAS TARIFAS PROPIAS DE LAS ESE, SOPORTADO EN EL ACTO ADMINISTRATIVO "
            "TARIFARIO DE LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER VIGENTE A LA FECHA "
            "DE LA PRESTACION."
        )

    if veredicto == cotejo_tarifa.SOBRECOBRO:
        return (
            f"{validado}{_quien(datos_pdf)}, LA TARIFA PACTADA EN EL ANEXO 6.2 PARA EL "
            f"CODIGO {cups} ES DE {_plata(pactada)} Y SE FACTURO {_plata(facturado)}. "
            f"SE ACEPTA LA GLOSA POR EL MAYOR VALOR COBRADO DE {_plata(cotejo['aceptar'])}"
            + (
                ", Y SE SOLICITA EL LEVANTAMIENTO DE LOS "
                f"{_plata(cotejo['resto'])} RESTANTES, POR CORRESPONDER A VALOR PACTADO."
                if cotejo.get("resto")
                else "."
            )
        )
    return None


def parrafo_evidencia(
    datos_pdf: dict | None,
    servicio_pdf: tuple[str, int | None] | None,
    tarifa: dict | None,
    valor_objetado: int,
    cups: str = "",
) -> str | None:
    """El constructor de la respuesta con TRAZABILIDAD: abre citando el PDF
    fuente, inyecta lo que de verdad se leyó (paciente, servicio, valor) y
    conecta con el cruce del contrato 440. Reglas duras:
      - sin datos leídos ni tarifa pactada → None (queda el texto del motor);
      - 'COINCIDE EXACTAMENTE' solo se afirma cuando los números coinciden."""
    frases = []
    leyo = bool(datos_pdf and (datos_pdf.get("paciente") or datos_pdf.get("total") or servicio_pdf))
    if leyo:
        frases.append(
            f"AL REVISAR EL DOCUMENTO DE SOPORTE {datos_pdf['archivo'].upper()}"
            + (
                f", SE EVIDENCIA LA ATENCION PRESTADA AL USUARIO {datos_pdf['paciente']}"
                if datos_pdf.get("paciente")
                else ", SE VERIFICA LA FACTURA Y SU RADICACION"
            )
            + "."
        )
        if servicio_pdf:
            texto_serv, valor_serv = servicio_pdf[0], servicio_pdf[1]
            frases.append(
                "EL DOCUMENTO DETALLA EL COBRO DEL SERVICIO "
                + texto_serv
                + (f" POR VALOR DE {_plata(valor_serv)}." if valor_serv else ".")
            )
        elif datos_pdf.get("total"):
            frases.append(
                f"EL DOCUMENTO REGISTRA UN VALOR TOTAL FACTURADO DE {_plata(datos_pdf['total'])}."
            )
    if tarifa:
        valor_leido = servicio_pdf[1] if servicio_pdf else None
        base = (
            "AL CRUZAR ESTA EVIDENCIA CON EL CONTRATO 440-DIGSA-DMBUG-2025, "
            if leyo
            else "AL VERIFICAR EL CONTRATO 440-DIGSA-DMBUG-2025, "
        )
        pactada = f"{_plata(tarifa['precio'])} ({tarifa['fuente'].upper()})"
        if valor_leido and valor_leido == tarifa["precio"]:
            frases.append(
                base + f"SE VERIFICA QUE EL VALOR FACTURADO CORRESPONDE EXACTAMENTE A LA "
                f"TARIFA PACTADA EN EL ANEXO 6.2 ({pactada}), POR LO QUE LA CAUSAL DE "
                "GLOSA ES INFUNDADA."
            )
        elif valor_objetado and valor_objetado == tarifa["precio"]:
            frases.append(
                base + f"SE VERIFICA QUE EL VALOR OBJETADO CORRESPONDE EXACTAMENTE A LA "
                f"TARIFA PACTADA PARA EL CODIGO {cups} ({pactada}), POR LO QUE LA CAUSAL "
                "DE GLOSA ES INFUNDADA."
            )
        else:
            # SIN COTEJO NO SE PROCLAMA CIFRA: citar un valor del anexo que no
            # coincide con lo facturado le sirve a la EPS para ratificar con
            # el propio soporte del hospital (caso HUS0000542497, 04-09-2026).
            frases.append(
                base + f"EL CODIGO {cups} ({tarifa['descripcion']}) SE ENCUENTRA PACTADO EN "
                "EL ANEXO TARIFARIO DEL CONTRATO, FILA QUE SE REMITE CON LA PRESENTE RESPUESTA."
            )
    return " ".join(frases) if frases else None


COLUMNAS_COTEJO = [
    "VALOR FACTURADO (PDF)",
    "TARIFA PACTADA (440)",
    "DIFERENCIA",
    "¿SOBRECOBRO?",
    "VALOR SUGERIDO A ACEPTAR",
    "RESPUESTA SUGERIDA",
    "FUENTE DEL COTEJO",
]
COLORES_VEREDICTO = {
    cotejo_tarifa.SOBRECOBRO: "FFC7CE",  # rojo claro: sí hay que aceptar algo
    cotejo_tarifa.POR_VIGENCIA: "FFEB9C",  # ámbar: revisar antes de aceptar
    cotejo_tarifa.A_TARIFA: "C6EFCE",  # verde: la glosa es infundada
    cotejo_tarifa.POR_DEBAJO: "C6EFCE",
    cotejo_tarifa.SIN_COTEJO: "D9D9D9",  # gris: falta información
}


def agregar_cotejo_excel(ruta_excel: Path, cotejos: dict[tuple[str, int], dict]) -> int:
    """Escribe al lado de cada respuesta el cotejo del cobro: qué se facturó de
    verdad (leído del PDF), qué se pactó en el contrato, la diferencia y la
    RESPUESTA SUGERIDA.

    Las columnas van al final de la hoja "Respuestas Glosa": el robot del
    portal busca sus columnas por nombre, así que no lo estorban. Y el
    "Valor Aceptado" del cargue NO se toca —sigue en 0—: la sugerencia es para
    que el auditor decida, porque aceptar una glosa es decisión del hospital,
    no del bot. Además deja la hoja "COTEJO DE COBRO" con lo que hay que
    revisar (sobrecobros y diferencias por vigencia), que es el paquete de
    trabajo del auditor."""
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = load_workbook(ruta_excel)
    ws = wb["Respuestas Glosa"]
    encabezados = [str(c.value or "") for c in ws[1]]
    if COLUMNAS_COTEJO[0] in encabezados:
        inicio = encabezados.index(COLUMNAS_COTEJO[0]) + 1
    else:
        inicio = ws.max_column + 1
        for i, nombre in enumerate(COLUMNAS_COTEJO):
            c = ws.cell(row=1, column=inicio + i, value=nombre)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for i, ancho in enumerate([18, 18, 14, 26, 16, 90, 46]):
            ws.column_dimensions[get_column_letter(inicio + i)].width = ancho

    escritas = 0
    for fila in ws.iter_rows(min_row=2):
        clave = (str(fila[0].value or "").strip(), int(fila[1].value or 0))
        cot = cotejos.get(clave)
        if not cot:
            continue
        valores = [
            cot.get("valor_facturado"),
            cot.get("tarifa"),
            cot.get("diferencia"),
            cot["veredicto"]
            + (f" (+{cot['porcentaje']}%)" if cot.get("porcentaje") and cot["diferencia"] else ""),
            cot.get("aceptar") or 0,
            cot["respuesta"],
            cot.get("fuente", ""),
        ]
        for i, v in enumerate(valores):
            c = ws.cell(row=fila[0].row, column=inicio + i, value=v)
            c.alignment = Alignment(wrap_text=i >= 3, vertical="top")
            if i < 3 or i == 4:
                c.number_format = '"$"#,##0'
            if i == 3:
                c.fill = PatternFill(
                    "solid", fgColor=COLORES_VEREDICTO.get(cot["veredicto"], "D9D9D9")
                )
        escritas += 1

    revisar = {
        k: v
        for k, v in cotejos.items()
        if v["veredicto"] in (cotejo_tarifa.SOBRECOBRO, cotejo_tarifa.POR_VIGENCIA)
    }
    if "COTEJO DE COBRO" in wb.sheetnames:
        del wb["COTEJO DE COBRO"]
    if revisar:
        hoja = wb.create_sheet("COTEJO DE COBRO")
        cols = ["Factura", "# Objeción", *COLUMNAS_COTEJO[:-1]]
        hoja.append(cols)
        for i, _ in enumerate(cols, 1):
            c = hoja.cell(row=1, column=i)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="9C0006")
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for (fac, num), v in sorted(revisar.items()):
            hoja.append(
                [
                    fac,
                    num,
                    v.get("valor_facturado"),
                    v.get("tarifa"),
                    v.get("diferencia"),
                    v["veredicto"],
                    v.get("aceptar") or 0,
                    v["respuesta"],
                ]
            )
        for i, ancho in enumerate([16, 11, 18, 18, 14, 26, 16, 110], 1):
            hoja.column_dimensions[get_column_letter(i)].width = ancho
        for rr in hoja.iter_rows(min_row=2):
            rr[7].alignment = Alignment(wrap_text=True, vertical="top")
            for c in rr[2:5] + (rr[6],):
                c.number_format = '"$"#,##0'
            rr[5].fill = PatternFill("solid", fgColor=COLORES_VEREDICTO.get(rr[5].value, "D9D9D9"))
        hoja.freeze_panes = "A2"
    wb.save(ruta_excel)
    return escritas


def enriquecer_excel(
    ruta_excel: Path,
    por_factura: dict[str, str] | None = None,
    por_linea: dict[tuple[str, int], str] | None = None,
    apertura_por_linea: dict[tuple[str, int], str] | None = None,
    sustituir_cuerpo: set[tuple[str, int]] | None = None,
    sin_cifras: set[tuple[str, int]] | None = None,
) -> int:
    """Arma la respuesta final de cada línea. `apertura_por_linea` es el
    párrafo de evidencia con trazabilidad: entra JUSTO DESPUES del encabezado
    ("... OBJETADO BAJO EL CONCEPTO XX:"), antes del argumento del motor.
    `por_linea`/`por_factura` se insertan antes del cierre institucional.
    No toca la hoja PARA GESTION MEDICA."""
    import re

    from openpyxl import load_workbook

    MARCA = "POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO"  # arranque del cierre del motor
    RE_IMPORTE_ENTRE_PARENTESIS = re.compile(r"\s*\(\s*\$[\d.,]+\s*\)")
    RE_ENCABEZADO = re.compile(r"OBJETADO\s+BAJO\s+EL\s+CONCEPTO\s+[A-Z0-9]+\s*:")
    por_factura = por_factura or {}
    por_linea = por_linea or {}
    apertura_por_linea = apertura_por_linea or {}
    wb = load_workbook(ruta_excel)
    ws = wb["Respuestas Glosa"]
    tocadas = 0
    for fila in ws.iter_rows(min_row=2):
        fac = str(fila[0].value or "").strip()
        num = int(fila[1].value or 0)
        detalle = str(fila[7].value or "")
        cambio = False

        apertura = apertura_por_linea.get((fac, num))
        if apertura and apertura not in detalle:
            m = RE_ENCABEZADO.search(detalle)
            k = detalle.find(MARCA)
            if m and k > m.end() and (fac, num) in (sustituir_cuerpo or set()):
                # El argumento del cotejo REEMPLAZA el cuerpo genérico del
                # motor, no se suma a él. Sumarlos dejaba dos tesis en la misma
                # respuesta —"el mayor valor es el ajuste del año" junto a "no
                # hay mayor valor"—, y a la EPS le basta con quedarse con la
                # primera para ratificar. El encabezado y el cierre
                # institucional (normas, mesa de conciliación, correos) se
                # conservan intactos.
                detalle = detalle[: m.end()] + " " + apertura + " " + detalle[k:]
            elif m:
                detalle = detalle[: m.end()] + " " + apertura + " " + detalle[m.end() :].lstrip()
            else:
                detalle = apertura + " " + detalle
            cambio = True

        if (fac, num) in (sin_cifras or set()):
            # El encabezado del motor nombra el cargo con su valor —"(...$113.500)"—.
            # En una glosa de tarifas eso también es dar una cifra, así que el
            # cargo queda identificado por código y descripción, que es lo que
            # la EPS necesita para saber de qué se habla.
            limpio = RE_IMPORTE_ENTRE_PARENTESIS.sub("", detalle)
            if limpio != detalle:
                detalle = limpio
                cambio = True

        frases = [
            f for f in (por_linea.get((fac, num)), por_factura.get(fac)) if f and f not in detalle
        ]
        if frases:
            agregado = " ".join(frases)
            k = detalle.find(MARCA)
            detalle = (
                detalle[:k].rstrip() + " " + agregado + " " + detalle[k:]
                if k > 0
                else detalle + " " + agregado
            )
            cambio = True

        if cambio:
            fila[7].value = " ".join(detalle.split())
            tocadas += 1
    wb.save(ruta_excel)
    return tocadas


def evidencias_a_pdf(gi: str, facturas: list[str], carpeta_gi: Path) -> Path | None:
    """Junta los pantallazos de la corrida de HOY (evidencias_glosa/) en el PDF del
    paquete, `<GI>.pdf`, y copia además los .png a la carpeta GI.

    Sale con el formato del GI-33-5738-2026 (G-53): la carátula y, al pie de cada
    hoja, el GI y la factura a la izquierda y «Página N de M» a la derecha. Lo arma
    `consolidar()` de `tools/evidencias_a_pdf.py`, el mismo que usa
    `armar_gi_notificacion.py`. Hasta el 23-11-2026 este PDF se llamaba
    `<GI>_EVIDENCIAS.pdf` y salía sin carátula ni pie (P-27, que ya decidió Yesid)."""
    sys.path.insert(0, str(AQUI.parent))
    from evidencias_a_pdf import consolidar

    origen = REPO / "evidencias_glosa"
    hoy = time.strftime("%Y%m%d")
    elegidos = []
    for fac in sorted(facturas):
        cands = sorted(origen.glob(f"HUS{factura_corta(fac)}_{hoy}_*.png"))
        if cands:
            destino = carpeta_gi / cands[-1].name
            shutil.copy2(cands[-1], destino)
            elegidos.append(destino)
    if not elegidos:
        return None
    pdf = carpeta_gi / f"{gi}.pdf"
    if pdf.exists():
        # Con el nombre nuevo, en la carpeta del GI ya puede haber un <GI>.pdf: el
        # de armar_gi_notificacion.py o el oficio que deja «Carpeta del GI o del GR».
        # No se pisa (PN-04): se aparta con la fecha y la hora, y se dice.
        aparte = carpeta_gi / f"{gi} (anterior {time.strftime('%Y%m%d %H%M%S')}).pdf"
        pdf.rename(aparte)
        print(f"    Ya había un {pdf.name} en la carpeta: quedó como «{aparte.name}».")
    consolidar(elegidos, pdf, gi)
    return pdf


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--excel", type=Path, required=True, help="Export DGH del lote (GLOSAS_X.xlsx)"
    )
    parser.add_argument(
        "--gi", type=str, default=None, help="Código GI (si se omite, se pide en pantalla)"
    )
    parser.add_argument(
        "--base", type=Path, default=Path(BASE_DEFECTO), help="Dónde crear la carpeta GI"
    )
    parser.add_argument(
        "--rutas-soportes",
        nargs="*",
        default=RUTAS_SOPORTES_DEFECTO,
        help="REEMPLAZA la lista de carpetas de soportes de Y:",
    )
    parser.add_argument(
        "--rutas-extra",
        nargs="*",
        default=None,
        help="Carpetas de soportes que se AGREGAN a la lista (por ejemplo, un mes nuevo de Y:)",
    )
    parser.add_argument(
        "--piloto", type=str, default=None, help="Cargar SOLO esta factura (piloto)"
    )
    parser.add_argument(
        "--sin-cargue", action="store_true", help="Preparar todo sin subir al portal"
    )
    parser.add_argument(
        "--redactar-aceptacion",
        action="store_true",
        help=(
            "En las líneas con sobrecobro verificado, escribir la aceptación en el texto "
            "que se sube al portal. Sin esta bandera la aceptación queda solo como "
            "sugerencia en el Excel, para que la decida el auditor."
        ),
    )
    parser.add_argument(
        "--con-cabeza", action="store_true", help="Mostrar el navegador en el cargue"
    )
    parser.add_argument(
        "--con-contrato",
        action="store_true",
        help=(
            "Solo para servicios hasta el 30-07-2026: los textos citan el contrato 440 "
            "(DS-09). Sin esta bandera ningún texto lo nombra."
        ),
    )
    parser.add_argument(
        "--tarifario-servicios",
        type=Path,
        default=Path(BASE_DEFECTO) / "TARIFARIO_440" / "6.2 PRECIOS DE REFERENCIA.xlsx",
        help="Anexo 6.2 del contrato 440 (CUPS/servicios)",
    )
    parser.add_argument(
        "--tarifario-medicamentos",
        type=Path,
        default=Path(BASE_DEFECTO) / "TARIFARIO_440" / "TARIFAS DEL CONTRATO.xlsx",
        help="Anexos de medicamentos y dispositivos del contrato 440 (CUM)",
    )
    args = parser.parse_args()
    if args.redactar_aceptacion and not args.con_contrato:
        print(
            "--redactar-aceptacion solo sirve con --con-contrato: la aceptación se calcula "
            "contra la tarifa del contrato 440, que no rige desde el 31-07-2026 (DS-09)."
        )
        return 1
    # gen_lote.py corre desde otra carpeta: las rutas relativas que escriba el
    # auditor deben quedar absolutas antes de pasárselas.
    args.excel = args.excel.expanduser().resolve()
    args.base = args.base.expanduser().resolve()
    args.rutas_soportes = _rutas_del_paso_3(args.rutas_soportes, args.rutas_extra)
    # 27-10-2026, en el PC: con una ruta que no existía, el bot creaba la carpeta
    # del paquete y gen_lote.py reventaba con un error de openpyxl en inglés.
    if not args.excel.is_file() or args.excel.suffix.lower() not in (".xlsx", ".xlsm"):
        print(
            f"No encuentro el export del lote (un .xlsx): {args.excel}\n"
            "Revise la ruta, póngala entre comillas, y si el archivo es .xls ábralo en "
            "Excel y guárdelo como .xlsx."
        )
        return 1

    asegurar_dependencias()
    from extraer_factura_pdf import extraer_datos_factura
    from tarifario_440 import cargar_tarifario, tarifa_de

    gi = (args.gi or input("Código GI del paquete (ej. GI-33-5400-2026): ")).strip()
    if not gi:
        print("Sin código GI no hay paquete.")
        return 1
    carpeta_gi = args.base / gi
    soportes = carpeta_gi / "soportes"
    soportes.mkdir(parents=True, exist_ok=True)
    print(f"[1/7] Carpeta del paquete: {carpeta_gi}")

    # 2. Generar respuestas (gen_lote hereda la exclusión CL médica/mixta)
    excel_resp = carpeta_gi / f"respuestas_glosa_{gi}.xlsx"
    dump = carpeta_gi / f"dump_{gi}.json"
    print("[2/7] Generando respuestas con gen_lote.py (directriz CL incluida)...")
    r = subprocess.run(
        [sys.executable, str(AQUI / "gen_lote.py"), str(args.excel), str(excel_resp), str(dump)]
        + (["--con-contrato"] if args.con_contrato else []),
        cwd=AQUI,
    )
    if r.returncode != 0 or not excel_resp.is_file():
        print("gen_lote.py falló — revise el export.")
        return 1
    lineas = json.load(open(dump, encoding="utf-8"))
    facturas = sorted({d["factura"] for d in lineas})
    print(f"      Facturas a responder: {len(facturas)}")

    # 2b. Tarifario del contrato 440: la tarifa de cada glosa de tarifas
    # (el párrafo de evidencia la citará; sin pacto no se cita nada)
    indice = cargar_tarifario(args.tarifario_servicios, args.tarifario_medicamentos)
    tarifa_por_linea: dict[tuple[str, int], dict] = {}  # la que se cita en la respuesta
    tarifa_de_cotejo: dict[tuple[str, int], dict] = {}  # la de TODAS las líneas, para el cotejo
    if indice:
        for d in lineas:
            t = tarifa_de(indice, d.get("cups"))
            if not t:
                continue
            tarifa_de_cotejo[(d["factura"], d["num"])] = t
            if str(d.get("tipo", "")).startswith(("TARIFA", "LISTA_PRECIOS")):
                tarifa_por_linea[(d["factura"], d["num"])] = t
        print(
            f"      Tarifario cargado ({len(indice)} códigos): "
            f"{len(tarifa_de_cotejo)} glosas con tarifa pactada hallada "
            f"({len(tarifa_por_linea)} de ellas se citan en la respuesta)"
        )
    else:
        print(
            "      Sin tarifario a mano (revise --tarifario-servicios/--tarifario-medicamentos): "
            "las respuestas van sin la fila tarifaria citada."
        )

    # 3. Soportes de radicación desde la unidad Y: + lectura en cascada
    print("[3/7] Recorriendo las carpetas de radicación (una sola pasada)...")
    print(
        f"      Carpetas: de «{Path(args.rutas_soportes[0]).name}» a «{Path(args.rutas_soportes[-1]).name}»"
        if args.rutas_soportes
        else "      Sin carpetas de soportes."
    )
    no_existen = rutas_que_no_existen(args.rutas_soportes)
    for ruta in no_existen:
        print(f"      (no existe: {ruta})")
    fuera = carpetas_fuera_de_la_lista(args.rutas_soportes)
    for ruta in fuera:
        print(f'      (en Y: hay y no se recorre: {ruta}; agréguela con --rutas-extra "{ruta}")')
    no_recorridas: list[str] = []
    sin_leer: dict[str, int] = {}
    indice_soportes = indexar_soportes(
        args.rutas_soportes, no_recorridas=no_recorridas, subcarpetas_sin_leer=sin_leer
    )
    print(f"      Soportes indexados: {len(indice_soportes)} facturas con PDF a la vista")
    # Para diagnosticar_soportes.py: qué PDF tiene cada factura del lote.
    (carpeta_gi / f"soportes_por_factura_{gi}.json").write_text(
        json.dumps(
            soportes_por_factura(
                indice_soportes,
                facturas,
                args.rutas_soportes,
                no_existen,
                no_recorridas,
                fuera,
                sin_leer,
            ),
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    extraidos, sin_pdf = {}, []
    for fac in facturas:
        pdf = buscar_en_indice(indice_soportes, fac)
        if pdf is None:
            sin_pdf.append(fac)
            continue
        destino = soportes / f"{fac}{pdf.suffix.lower()}"
        try:
            shutil.copy2(pdf, destino)
        except OSError as e:
            print(f"    {fac}: no pude copiar {pdf} ({e})")
            sin_pdf.append(fac)
            continue
        datos = extraer_datos_factura(destino)
        extraidos[fac] = datos
        print(f"    {fac}: soporte OK | lectura: {datos['metodo']}")
    json.dump(
        extraidos,
        open(carpeta_gi / f"lectura_facturas_{gi}.json", "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
    # 3b. P-117: cada soporte que nombra la respuesta, con su archivo y su página.
    citados, por_revisar = poner_pruebas_en_excel(excel_resp, lineas, indice_soportes)
    if citados or por_revisar:
        print(
            f"      Soportes nombrados con archivo y página: {citados}. Glosas con algún soporte "
            f"que no se halló (van con «el hospital pone a disposición…»): {por_revisar} — "
            "ver la columna Aviso de CONTROL y la hoja SOPORTES CITADOS."
        )

    # 4. COTEJO DE COBRO: ¿de verdad se está cobrando de más?
    # Va ANTES de redactar porque el texto de la respuesta depende del
    # escenario que dicte el cotejo. Primero se elige, de la línea leída en el
    # PDF, cuál es el valor unitario; con eso y la tarifa pactada se calculan
    # los factores que se repiten en el lote (esos son actualización de
    # tarifas del año, no sobrecobro) y recién entonces se dicta el veredicto.
    servicios_hallados: dict[tuple[str, int], tuple] = {}
    elegidos: dict[tuple[str, int], tuple[int | None, str]] = {}
    for d in lineas:
        clave = (d["factura"], d["num"])
        datos = extraidos.get(d["factura"])
        serv = (
            hallar_servicio_en_pdf(datos.get("servicios"), d.get("cups"), d.get("serv"))
            if datos
            else None
        )
        if serv:
            servicios_hallados[clave] = serv
        precio = (tarifa_de_cotejo.get(clave) or {}).get("precio")
        elegidos[clave] = cotejo_tarifa.elegir_valor_facturado(serv[2] if serv else [], precio)
    # Cuántas objeciones trae cada factura: el total del DGH solo sirve de
    # valor del servicio cuando la factura tiene una sola.
    objeciones_por_factura = Counter(d["factura"] for d in lineas)

    def _precio(clave):
        return (tarifa_de_cotejo.get(clave) or {}).get("precio")

    # Los factores del lote se calculan con lo mejor que haya de cada línea —el
    # PDF si se leyó, y si no el total del DGH—: son los que dejan ver que un
    # mismo porcentaje de más se repite y es la actualización del año.
    candidatos = []
    for d in lineas:
        clave = (d["factura"], d["num"])
        valor = elegidos[clave][0]
        if not valor and objeciones_por_factura[d["factura"]] == 1:
            valor = int(d.get("valor_factura") or 0) or None
        candidatos.append((valor, _precio(clave)))
    factores = cotejo_tarifa.factores_repetidos(candidatos)

    # Y ahora sí, con los factores conocidos, se decide si el total del DGH
    # puede usarse para cada línea que no tenga lectura del PDF.
    origen: dict[tuple[str, int], str] = {}
    for d in lineas:
        clave = (d["factura"], d["num"])
        if elegidos[clave][0]:
            origen[clave] = "PDF"
            continue
        valor, motivo = cotejo_tarifa.valor_desde_dgh(
            int(d.get("valor_factura") or 0),
            _precio(clave),
            objeciones_por_factura[d["factura"]],
            factores,
        )
        if valor:
            elegidos[clave] = (valor, "")
            origen[clave] = "DGH"
        elif motivo and not elegidos[clave][1]:
            elegidos[clave] = (None, motivo)
    cotejos: dict[tuple[str, int], dict] = {}
    for d in lineas:
        clave = (d["factura"], d["num"])
        valor, motivo = elegidos[clave]
        t = tarifa_de_cotejo.get(clave)
        cot = cotejo_tarifa.cotejar(
            valor, t, int(d.get("valor") or 0), d.get("cups", ""), factores, motivo
        )
        serv = servicios_hallados.get(clave)
        datos = extraidos.get(d["factura"]) or {}
        cot["fuente"] = " | ".join(
            x
            for x in (
                datos.get("archivo", ""),
                f"línea del PDF: {serv[0]}" if serv else "",
                (
                    f"valor total de la factura {d['factura']} según el sistema de cartera (DGH)"
                    if origen.get(clave) == "DGH"
                    else ""
                ),
                (t or {}).get("fuente", ""),
            )
            if x
        )
        cotejos[clave] = cot
    escritas = agregar_cotejo_excel(excel_resp, cotejos)
    json.dump(
        {f"{k[0]}#{k[1]}": v for k, v in cotejos.items()},
        open(carpeta_gi / f"cotejo_cobro_{gi}.json", "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
    resumen = Counter(c["veredicto"] for c in cotejos.values())
    sugerido = sum(c["aceptar"] for c in cotejos.values())
    print(
        f"[4/7] Cotejo de cobro en {escritas} líneas: "
        f"{resumen[cotejo_tarifa.SOBRECOBRO]} con mayor valor VERIFICADO, "
        f"{resumen[cotejo_tarifa.POR_VIGENCIA]} por actualización de vigencia (revisar), "
        f"{resumen[cotejo_tarifa.A_TARIFA] + resumen[cotejo_tarifa.POR_DEBAJO]} cobradas a tarifa "
        f"o por debajo, {resumen[cotejo_tarifa.SIN_COTEJO]} sin cotejo posible."
    )
    if sugerido:
        print(
            f"      Valor sugerido a aceptar en total: {_plata(sugerido)} — el Excel del cargue "
            "SIGUE CON VALOR ACEPTADO EN 0: la aceptación la decide usted en la hoja "
            "'COTEJO DE COBRO'."
        )
        if not args.con_contrato:
            print(
                "      OJO: esa sugerencia está calculada contra la tarifa del Anexo 6.2 del "
                "contrato 440, que no rige para servicios desde el 31-07-2026 (DS-09)."
            )

    # 5. LA REDACCIÓN, por escenario: el argumento de cada respuesta lo dicta
    # el veredicto del cotejo (a tarifa / vigencia 2026 / sobrecobro real), y
    # usa exactamente las mismas cifras verificadas. Fuera de esos tres casos
    # manda la redacción prudente, que no proclama cifras sin cotejo.
    aperturas: dict[tuple[str, int], str] = {}
    por_escenario = Counter()
    con_escenario: set[tuple[str, int]] = set()
    sin_cifras: set[tuple[str, int]] = set()
    con_pdf = 0
    for d in lineas:
        clave = (d["factura"], d["num"])
        if str(d.get("tipo", "")).startswith("FACTURA DE COMPRA"):
            # DS-10: el texto del 17-09 va tal cual. Además no trae el
            # encabezado «OBJETADO BAJO EL CONCEPTO X:» donde entra el párrafo.
            continue
        datos = extraidos.get(d["factura"])
        servicio_pdf = servicios_hallados.get(clave)
        cot = cotejos[clave]
        if not args.con_contrato:
            # DS-09: el párrafo tarifario y el de cada escenario citan el 440.
            # Queda lo leído en el PDF, sin la tarifa del anexo, y no en los
            # escritos que defienden la tarifa, que van sin cifras (DS-08).
            if es_concepto_de_tarifas(d.get("code", "")) or defiende_la_tarifa(
                d.get("detalle", "")
            ):
                continue
            parrafo = parrafo_evidencia(
                datos, servicio_pdf, None, int(d.get("valor") or 0), d.get("cups", "")
            )
            if parrafo:
                aperturas[clave] = parrafo
                con_pdf += 1 if datos else 0
            continue
        if es_concepto_de_tarifas(d.get("code", "")):
            # Directriz del auditor (07-09-2026): en las glosas de tarifas la
            # respuesta va SIN cifras. Ver `parrafo_tarifario`.
            parrafo = parrafo_tarifario(
                d.get("cups", ""), d.get("serv", ""), tarifa_por_linea.get(clave)
            )
            # La cifra sale del texto aunque el código no esté en el anexo: si
            # no hay con qué armar el argumento tarifario, queda el del motor,
            # que defiende la tarifa institucional, pero sin el valor.
            sin_cifras.add(clave)
            if parrafo:
                aperturas[clave] = parrafo
                con_escenario.add(clave)
                por_escenario["TARIFAS SIN CIFRAS"] += 1
            continue
        parrafo = parrafo_por_escenario(
            cot, datos, servicio_pdf, d.get("cups", ""), d.get("serv", ""), d["factura"]
        )
        if (
            parrafo
            and cot["veredicto"] == cotejo_tarifa.SOBRECOBRO
            and not args.redactar_aceptacion
        ):
            # El texto acepta una glosa: no se sube sin que el auditor lo pida.
            # Queda en la columna RESPUESTA SUGERIDA y en la hoja de trabajo.
            parrafo = None
        if parrafo:
            por_escenario[cot["veredicto"]] += 1
            con_escenario.add(clave)  # su argumento reemplaza el cuerpo genérico
        else:
            parrafo = parrafo_evidencia(
                datos,
                servicio_pdf,
                tarifa_por_linea.get(clave),
                int(d.get("valor") or 0),
                d.get("cups", ""),
            )
        if parrafo:
            aperturas[clave] = parrafo
            con_pdf += 1 if datos else 0
    if aperturas or sin_cifras:
        n = enriquecer_excel(
            excel_resp,
            apertura_por_linea=aperturas,
            sustituir_cuerpo=con_escenario,
            sin_cifras=sin_cifras,
        )
        print(
            f"[5/7] Respuestas redactadas: {n} líneas ({con_pdf} citan el PDF leído). "
            f"Por escenario: {por_escenario[cotejo_tarifa.A_TARIFA]} a tarifa exacta, "
            f"{por_escenario[cotejo_tarifa.POR_VIGENCIA]} defendidas por vigencia 2026, "
            f"{por_escenario[cotejo_tarifa.SOBRECOBRO]} con aceptación redactada."
        )
        if resumen[cotejo_tarifa.SOBRECOBRO] and not args.redactar_aceptacion:
            print(
                f"      {resumen[cotejo_tarifa.SOBRECOBRO]} línea(s) con sobrecobro NO llevan la "
                "aceptación en el texto que se sube: está en la columna RESPUESTA SUGERIDA. "
                "Para que el texto la lleve, corra con --redactar-aceptacion."
            )
    elif not args.con_contrato:
        print(
            "[5/7] Sin nombrar el contrato (DS-09): las respuestas van con el texto de "
            "gen_lote.py; el cotejo contra el 440 queda solo como consulta en la hoja."
        )
    else:
        print("[5/7] Sin datos de PDF ni tarifas: las respuestas van con el texto del motor.")
    if sin_pdf:
        print(
            f"      SIN SOPORTE EN Y: ({len(sin_pdf)}): {', '.join(sin_pdf[:12])}"
            + ("..." if len(sin_pdf) > 12 else "")
        )

    # 6. Cargue al portal
    if args.sin_cargue:
        print("[6/7] --sin-cargue: el Excel queda listo; corra el robot cuando quiera.")
    else:
        reporte = carpeta_gi / f"reporte_{gi}.csv"
        cmd = [
            sys.executable,
            str(REPO / "tools" / "responder_glosas_simed.py"),
            "--excel",
            str(excel_resp),
            "--sin-soportes",
            "--reporte",
            str(reporte),
        ]
        cmd += ["--solo", args.piloto] if args.piloto else ["--todas"]
        if args.con_cabeza:
            cmd.append("--con-cabeza")
        print(
            f"[6/7] Corriendo el robot del portal ({'piloto ' + args.piloto if args.piloto else 'todas'})..."
        )
        subprocess.run(cmd, cwd=REPO)

        # 7. Evidencias del paquete
        pdf_ev = evidencias_a_pdf(gi, [args.piloto] if args.piloto else facturas, carpeta_gi)
        print(
            f"[7/7] Evidencias del paquete: {pdf_ev if pdf_ev else 'sin pantallazos de hoy (¿corrió el robot?)'}"
        )

    print(f"\nPaquete {gi} listo en {carpeta_gi}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
