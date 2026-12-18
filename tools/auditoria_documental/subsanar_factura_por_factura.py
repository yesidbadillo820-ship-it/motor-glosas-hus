"""Lo que se puede subsanar, factura por factura (auditoría Guane–Comparta, GC-14 y GC-15).

Yesid pidió el 18-12-2026: «quiero qur me saques un excel completo donde con numero se diga que
se puede subsanar y que no y de donde podemos sacar esa informacion para subsanar con el nombre de
su archivo, ejemplo se evidencia que en el archivo xxxx esta la evidencia para refutar lo que dice
la resolucion de la acredencia respecto a la factura xxxx algo asi». Después pidió «todas las
facturas no solo las que hablan de la glosa 18.1» (la 8.1), y, al ver el primero, «hazmo mas
complejo mas intuitivo mas facil de leer entender». Al final, «Meterlo al motor».

Lo arma `matrices_de_la_auditoria.py`, con el mismo cruce de las demás matrices:
`SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx`, en `10_INFORMES_POR_FACTURA`. No lee los orígenes.

De cada glosada con la 8.1 dice si hay con qué controvertir lo que dice la resolución de la
acreencia (RCG2964) y en qué archivo está la evidencia, con su nombre. Cada factura va en la
primera de ocho razones que le toque, de la más fuerte a la más débil:
1. los soportes de la atención están en el PDF de la acreencia;
2. están en el PDF del recurso;
3. el NAS de Comparta tiene su PDF con soportes;
4. están en el archivo de facturación de la Clínica, que es de 2026;
5. hay prueba de que Comparta recibió la factura: su radicación, un sello o su PDF en el NAS;
6. un documento o un archivo del NAS la nombra;
7. el PDF de la acreencia trae solo la factura o papeles administrativos;
8. no se encontró nada.

En las que no tienen la 8.1 la resolución no habla de soportes. Salen como «YA RECONOCIDA» (la
aceptó el recurso), «DEPENDE DE LOS PAGOS» (Comparta la da por pagada, o le queda un saldo menor
que lo reclamado) o «POR REVISAR SU GLOSA».

El Excel se lee así (GC-15):
- la hoja INICIO trae las cifras grandes y un semáforo de colores, con un enlace a cada hoja;
- cada factura va en una fila, con lo esencial primero: la respuesta con su color, el porqué en
  una línea y la prueba con el nombre del archivo;
- trae una marca por cada punto que la resolución dice que falta: ✓ se encontró, ✗ no, — no aplica.
  La letra dice dónde: A el PDF de la acreencia, C el archivo de la Clínica, N el NAS, R el recurso;
- cada factura lleva un enlace que abre su carpeta de evidencia;
- al final de cada fila va todo el detalle, con las rutas completas.

Lo que no dice (GC-06 y GC-07): la respuesta es preliminar y la decide la apoderada. La clase de
cada página sale de sus palabras. Que un soporte exista hoy no prueba que se haya enviado con la
acreencia, y que no se encuentre no prueba que no exista ni que el servicio no se prestó. No copia
frases de las páginas, que pueden traer el nombre de un paciente (GC-03): solo nombres de
archivo y páginas.
"""

from __future__ import annotations

import datetime as dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import ModuleType

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import reconocimiento as rc  # noqa: E402

rc.recordar_este_programa(__file__)

import leer_soportes as ls  # noqa: E402

VERSION = "2026-12-18"

AZUL, AZUL_CLARO, PESOS = "1F4E78", "D9E2F3", '"$"#,##0'
SIMBOLOS = "Segoe UI Symbol"

# Las razones, de la más fuerte a la más débil:
# (respuesta, qué quiere decir, fondo, letra, hoja, qué hacer).
RAZONES = {
    1: ("SÍ", "Los soportes de la atención están en el PDF que se envió con la acreencia",
        "C6EFCE", "006100", "1_SI",
        "Presentar ese PDF como prueba de lo enviado, y revisar a mano que cada soporte sea el que "
        "pide el Anexo Técnico 5."),
    2: ("SÍ", "Los soportes de la atención están en el PDF del recurso", "C6EFCE", "006100", "1_SI",
        "Presentar ese PDF. La apoderada dice qué valor tiene, porque es del recurso y no de lo "
        "enviado con la acreencia."),
    3: ("SÍ", "El NAS de Comparta tiene su PDF con soportes de la atención", "C6EFCE", "006100",
        "1_SI", "Aportarlo con su huella o pedir que Comparta certifique lo que tiene en su NAS."),
    4: ("SÍ, SI SE PUEDEN PRESENTAR AHORA", "Los soportes de la atención están en el archivo de "
        "facturación de la Clínica (de 2026)", "E2EFDA", "375623", "2_SI_CON_LA_CLINICA",
        "Revisarlos a mano. Si se pueden presentar ahora lo decide la apoderada: el archivo es de "
        "2026 y no prueba lo que se envió en 2021."),
    5: ("EN PARTE", "Hay prueba de que Comparta recibió la factura (radicación, sello o su PDF en "
        "el NAS), pero no de los soportes", "FFEB9C", "7F6000", "3_EN_PARTE_RECIBIDA",
        "Usar esa prueba de recibo. Los soportes siguen por buscar: el CD del 24-09-2021, la "
        "Clínica y la búsqueda por paciente."),
    6: ("POR REVISAR", "Un documento o un archivo del NAS de Comparta la nombra", "FCE4D6", "C65911",
        "5_POR_REVISAR", "Leer a mano ese documento o abrir ese archivo, para ver si prueba la "
        "entrega o trae un soporte."),
    7: ("EN PARTE", "El PDF de la acreencia trae solo la factura o papeles administrativos",
        "FFEB9C", "7F6000", "4_EN_PARTE_SOLO_FACTURA",
        "Controvierte solo lo que pide la resolución sobre la factura o los papeles. Los soportes "
        "de la atención siguen por buscar."),
    8: ("NO SE ENCONTRÓ", "No se encontró nada con qué controvertir en los cinco orígenes",
        "FFC7CE", "9C0006", "6_NO_SE_ENCONTRO",
        "Buscar en el CD del 24-09-2021 y por paciente, y pedir los soportes a la Clínica. Que no "
        "se haya encontrado no prueba que no exista."),
    9: ("YA RECONOCIDA", "Sin la 8.1: Comparta la aceptó en el recurso", "DDEBF7", "1F4E78",
        "7_YA_RECONOCIDA", "No es asunto de soportes. Ver si lo reconocido ya se pagó: no consta en "
        "los documentos revisados."),
    10: ("DEPENDE DE LOS PAGOS", "Sin la 8.1: Comparta la da por pagada, o le queda un saldo "
         "menor que lo reclamado", "EDEDED", "404040", "8_DEPENDE_DE_LOS_PAGOS",
         "No es asunto de soportes: cruzar con la cartera de la Clínica los pagos que registra "
         "Comparta, con sus comprobantes y fechas."),
    11: ("POR REVISAR SU GLOSA", "Sin la 8.1, sin aceptación ni diferencia de pagos que lo explique",
         "FCE4D6", "C65911", "9_REVISAR_SU_GLOSA", "Ver su glosa en la sábana del recurso."),
}  # fmt: skip

# Lo que la resolución dice que falta, con las clases de página que lo contestan.
PUNTOS = [
    ("Factura y detalle de cargos", "Factura y detalle", ls.COBRO),
    ("Historia y registros clínicos", "Historia clínica", ls.CLINICAS),
    ("Órdenes, resultados y otros soportes de la atención", "Órdenes y resultados",
     ls.ATENCION - ls.CLINICAS),
    ("Autorización", "Autorización", frozenset({"autorización", "solicitud de autorización"})),
    ("RIPS", "RIPS", frozenset({"RIPS"})),
    ("Afiliación", "Afiliación", frozenset({"afiliación"})),
    ("Contrato", "Contrato", frozenset({"contrato"})),
]  # fmt: skip

ACREENCIA, RECURSO, NAS, CLINICA = (
    "la acreencia",
    "el recurso",
    "el NAS de Comparta",
    "el archivo de la Clínica",
)
LETRA = {ACREENCIA: "A", CLINICA: "C", NAS: "N", RECURSO: "R"}
DE_DONDE = {
    ACREENCIA: "de la descarga de la acreencia",
    RECURSO: "de la descarga del recurso",
    NAS: "del NAS de Comparta",
    CLINICA: "del archivo de facturación de la Clínica (de 2026)",
}
EN_DONDE = {
    ACREENCIA: "en la descarga de la acreencia",
    RECURSO: "en la descarga del recurso",
    NAS: "en el NAS de Comparta",
    CLINICA: "en el archivo de facturación de la Clínica",
}
CORTO = {
    ACREENCIA: "acreencia",
    RECURSO: "recurso",
    NAS: "NAS de Comparta",
    CLINICA: "archivo de la Clínica",
}
# Las clases que no son soportes de la atención: en la prueba van después de las demás.
NO_ATENCION = ls.COBRO | ls.ADMINISTRATIVAS

RESOLUCION = (
    "Lo que dice la resolución de la acreencia (RCG2964, causal 8.1, con el mismo texto en las "
    "1.741): «ANEXO TÉCNICO N5 DE LA RESOLUCIÓN 3047 DE 2008. NO SE LOGRA EVIDENCIAR SOPORTES QUE "
    "VALIDEN LA PRESTACIÓN DEL SERVICIO». En la misma causal dice además que no hay historia clínica "
    "ni RIPS, que no se identifica contrato, que no hay prueba de la afiliación, que faltan las "
    "autorizaciones y que falta la factura con el detalle de cargos. Las que no tienen la 8.1 no se "
    "discuten por soportes: Comparta las da por pagadas o ya las reconoció en el recurso."
)
NOTA = (
    "PRELIMINAR, para la apoderada. Lo que trae cada página sale de sus palabras, sin revisión a "
    "mano ni comparación con el Anexo Técnico 5. Que un soporte exista hoy no prueba que se haya "
    "enviado con la acreencia, y que no se encuentre no prueba que no exista ni que el servicio no se "
    "prestó. Este Excel no recomienda aceptar, desistir ni renunciar a ningún valor."
)


# ═══════════════════════════════════════════════════════════════════════
#  Lo que se dice de cada factura
# ═══════════════════════════════════════════════════════════════════════


def _texto(v) -> str:
    return "" if v is None else str(v).strip()


def _pesos(n: int | None) -> str:
    n = n or 0
    return ("-$" if n < 0 else "$") + rc._miles(abs(n))


def clases(que_trae) -> dict[str, str]:
    """«factura: pág. 1 · historia clínica: págs. 2-3» → {factura: «pág. 1», …}."""
    salida = {}
    for parte in _texto(que_trae).split(" · "):
        if ":" in parte:
            clase, paginas = parte.split(":", 1)
            salida[clase.strip()] = paginas.strip()
    return salida


def partes(donde) -> list[str]:
    """Las rutas de una celda que trae varias, separadas por « | » o « || »."""
    return [p.strip() for p in re.split(r"\s+\|\|?\s+", _texto(donde)) if p.strip()]


def nombre_del_archivo(ruta) -> str:
    """El nombre del archivo de una ruta, aunque esté dentro de un ZIP («a.zip → b/c.pdf»)."""
    r = re.sub(r"\s*\([^)]*\)\s*$", "", _texto(ruta))
    r = r.split("→")[-1].replace("\\", "/").split("!/")[-1]
    return r.split("/")[-1].strip()


def _lista(cosas: list[str]) -> str:
    cosas = [c for c in cosas if c]
    if len(cosas) <= 1:
        return "".join(cosas)
    return ", ".join(cosas[:-1]) + " y " + cosas[-1]


def _con_paginas(cl: dict[str, str]) -> str:
    return _lista([f"{c} ({p})" for c, p in cl.items()])


def _pdfs(x: dict, m: ModuleType, etiquetas: dict[int, str]) -> list[tuple[str, str, str, dict]]:
    """Los PDF de la factura con lo que trae cada uno: (origen, ruta, nombre, clases).

    El que leyó GLOSADAS_SOPORTES (el de la acreencia si está allí), el del archivo de la Clínica
    y el del NAS (de QUE_TRAE_EL_ORIGEN, para no contarlo dos veces)."""
    g, nas = x["g"], x["nas"]
    salida = []
    rutas = []
    for p in partes(g.get("dónde está el PDF")):
        n = re.match(r"origen (\d+):\s*(.*)$", p)
        if n:
            etiqueta = etiquetas.get(int(n.group(1)), f"ORIGEN_{n.group(1)}")
            rutas.append((m.ce._que_es(etiqueta), n.group(2)))
        else:
            rutas.append(("", p))
    if rutas:
        if _texto(g.get("¿el PDF está en la descarga de la acreencia?")) == "sí":
            origen, ruta = next(
                ((o, r) for o, r in rutas if o == ACREENCIA), (ACREENCIA, rutas[0][1])
            )
        else:
            origen, ruta = rutas[0]
            origen = origen or "otro origen"
        if origen != NAS:
            cl = clases(g.get("qué trae y en qué página del PDF (preliminar)"))
            salida.append((origen, ruta, nombre_del_archivo(ruta), cl))
    if _texto(g.get("¿PDF en el archivo de la Clínica?")) == "sí":
        ruta = _texto(g.get("dónde está el PDF de la Clínica"))
        cl = clases(g.get("qué trae el PDF de la Clínica (preliminar)"))
        salida.append((CLINICA, ruta, nombre_del_archivo(partes(ruta)[0]) if ruta else "", cl))
    if m.lo_del_nas(x).startswith("su PDF"):
        ruta = _texto(nas.get("dónde está su PDF"))
        cl = clases(nas.get("qué trae su PDF (preliminar)"))
        salida.append((NAS, ruta, nombre_del_archivo(partes(ruta)[0]) if ruta else "", cl))
    return salida


def razon(x: dict, m: ModuleType, pdfs: list[tuple[str, str, str, dict]]) -> int:
    """La primera de las razones que le toca a la factura (ver RAZONES)."""
    if not x["con_81"]:
        if x["aceptado"]:
            return 9
        if (x["reclamado"] or 0) > (x["en_juego"] or 0):
            return 10
        return 11
    con_soportes = {origen for origen, _r, _n, cl in pdfs if set(cl) & ls.ATENCION}
    for origen, cual in ((ACREENCIA, 1), (RECURSO, 2), (NAS, 3), (CLINICA, 4)):
        if origen in con_soportes:
            return cual
    lo_nas = m.lo_del_nas(x)
    if (
        m.estado_rad(x) == m.RADICADA
        or _texto(x["sello"].get("sello")) in m.SELLOS
        or lo_nas.startswith("su PDF")
    ):
        return 5
    if lo_nas.startswith("la nombra") or partes(
        x["nas"].get("otros archivos con su número en el nombre")
    ):
        return 6
    if any(origen == ACREENCIA for origen, *_ in pdfs):
        return 7
    return 8


def _prueba_del_pdf(pdf: tuple[str, str, str, dict]) -> str:
    origen, _ruta, nombre, cl = pdf
    primero = [c for c in cl if c not in NO_ATENCION] + [c for c in cl if c in NO_ATENCION]
    mas = f" y {len(primero) - 4} más" if len(primero) > 4 else ""
    lo = ", ".join(primero[:4]) + mas if primero else "páginas que no se reconocen"
    return f"«{nombre}» ({CORTO.get(origen, origen)}): {lo}"


def analizar(x: dict, m: ModuleType, etiquetas: dict[int, str], carpetas: Path | None) -> dict:
    """Todo lo que se dice de una factura reclamada en el Excel."""
    rad, sello, nas = x["rad"], x["sello"], x["nas"]
    factura = _texto(x["factura"])
    reclamado, en_juego, aceptado = x["reclamado"] or 0, x["en_juego"] or 0, x["aceptado"] or 0
    pdfs = _pdfs(x, m, etiquetas) if x["con_81"] else []
    cual = razon(x, m, pdfs)
    frases, archivos = [], []

    if x["con_81"]:
        for origen, ruta, nombre, cl in pdfs:
            archivos.append(f"{origen}: {ruta}")
            de = DE_DONDE.get(origen, f"de {origen}")
            if cl:
                f = f"Se evidencia que el archivo «{nombre}», {de}, trae: {_con_paginas(cl)}."
            else:
                f = f"El archivo «{nombre}», {de}, no trae páginas que se reconozcan: hay que mirarlo."
            if set(cl) & ls.ATENCION:
                if origen == ACREENCIA:
                    f += (
                        " Con eso se puede controvertir lo que dice la resolución de la acreencia"
                        f" sobre la factura {factura}: que no se logró evidenciar soportes que"
                        " validen la prestación del servicio."
                    )
                elif origen == CLINICA:
                    f += (
                        " Existe hoy, pero no prueba que se haya enviado con la acreencia: si se"
                        " puede presentar ahora lo decide la apoderada."
                    )
                else:
                    f += f" Son soportes de la atención de la factura {factura}."
            frases.append(f)
    else:
        dice = []
        if _texto(x["dijo"]):
            dice.append(f"lo que dijo Comparta: «{_texto(x['dijo'])}»")
        if _texto(x["codigos"]):
            dice.append(f"códigos de glosa: {_texto(x['codigos'])}")
        dice.append(f"reclamado: {_pesos(reclamado)}")
        if x["pagos_acreencia"] is not None or x["pagos_recurso"] is not None:
            dice.append(
                f"pagos y retenciones: {_pesos(x['pagos_acreencia'])} en la sábana de la acreencia y"
                f" {_pesos(x['pagos_recurso'])} en la del recurso"
            )
        dice.append(f"aceptado en el recurso: {_pesos(aceptado)}")
        frases.append(
            "Lo que dice la resolución de esta factura, según las sábanas de la acreencia y del"
            f" recurso: {'; '.join(dice)}."
        )
        if cual == 9:
            frases.append(
                f"En el recurso, Comparta reconoció {_pesos(aceptado)} de la factura {factura}"
                + (f", de {_pesos(reclamado)} reclamados" if aceptado < reclamado else "")
                + ". Si ya se pagó no consta en los documentos revisados."
            )
        elif cual == 10:
            frases.append(
                "Comparta no la aceptó porque la da por pagada o le queda un saldo menor: lo que"
                f" está en juego es {_pesos(en_juego)} de {_pesos(reclamado)}. No es asunto de"
                " soportes: se controvierte con los pagos."
            )
        else:
            frases.append(
                "Comparta no la aceptó y no hay diferencia de pagos que lo explique: hay que ver su"
                " glosa en la sábana del recurso."
            )
        for n, cuantos in sorted((x["pdf"] or {}).items()):
            ruta = _texto((x["donde_pdf"] or {}).get(n))
            if cuantos and ruta:
                origen = m.ce._que_es(etiquetas.get(n, f"ORIGEN_{n}"))
                donde = EN_DONDE.get(origen, f"en el {origen}")
                frases.append(f"Su PDF está {donde}: «{nombre_del_archivo(ruta)}».")
                archivos.append(f"{origen}: {ruta}")

    # Lo de toda factura: la radicación, el sello, el NAS y el registro de la Clínica.
    estado = m.estado_rad(x)
    radicada = estado == m.RADICADA
    donde_rad = partes(rad.get("dónde (hasta 3)"))
    fecha_rad = _texto(rad.get("radicación de Comparta (la primera)"))
    if radicada:
        consecutivo = _texto(rad.get("consecutivo de radicación"))
        frases.append(
            f"En las hojas de radicación de Comparta, que están en su NAS ({' · '.join(donde_rad)}),"
            f" la factura {factura} aparece radicada el {fecha_rad}"
            + (f", con el consecutivo {consecutivo}" if consecutivo else "")
            + ", con el NIT de la Clínica. Prueba que Comparta recibió la factura; no dice qué"
            " soportes iban con ella."
        )
        archivos.append(f"radicación de Comparta: {' · '.join(donde_rad)}")
    elif estado:
        frases.append(
            f"En las hojas de Comparta la factura solo sale así: {estado}"
            + (f" ({' · '.join(donde_rad)})" if donde_rad else "")
            + ". No se puede presentar como radicación de la Clínica sin revisarla a mano."
        )
    hay_sello = _texto(sello.get("sello")) in m.SELLOS
    ruta_sello = _texto(sello.get("dónde está ese PDF"))
    fecha_sello = _texto(sello.get("fecha del sello"))
    que_sello = (
        "un sello de Comparta"
        if _texto(sello.get("sello")) == m.ss.SELLO
        else "un posible sello de recibido"
    )
    if hay_sello:
        frases.append(
            f"El PDF «{nombre_del_archivo(ruta_sello)}» ({_texto(sello.get('en qué PDF'))}) trae"
            f" {que_sello}" + (f" del {fecha_sello}." if fecha_sello else ", sin fecha legible.")
        )
        if ruta_sello:
            archivos.append(f"sello: {ruta_sello}")
    lo_nas = m.lo_del_nas(x)
    if not x["con_81"] and lo_nas.startswith("su PDF"):
        ruta_n = _texto(nas.get("dónde está su PDF"))
        frases.append(
            f"En el NAS de Comparta está su PDF «{nombre_del_archivo(partes(ruta_n)[0]) if ruta_n else ''}»: {lo_nas}."
        )
        if ruta_n:
            archivos.append(f"{NAS}: {ruta_n}")
    nombran = partes(nas.get("dónde la nombran"))[:2] if lo_nas.startswith("la nombra") else []
    if nombran:
        frases.append(
            f"En el NAS de Comparta la nombra un documento que no es una lista: {' · '.join(nombran)}."
            " Hay que leerlo a mano."
        )
        archivos.append(f"NAS, documento que la nombra: {' · '.join(nombran)}")
    otros = partes(nas.get("otros archivos con su número en el nombre"))[:3]
    if otros:
        frases.append(
            "En el NAS de Comparta hay otros archivos con su número en el nombre: "
            f"{' · '.join(otros)}. Hay que abrirlos a mano."
        )
        archivos.append(f"NAS, otros archivos con su número: {' · '.join(otros)}")
    escaner = _texto(rad.get("fecha de la hoja ESCANER (Clínica)"))
    frente = m.frente_al_escaner(x)
    escaner_corto = f"{escaner} ({frente})" if escaner and frente else escaner or frente
    if escaner_corto:
        frases.append(
            f"En el registro de radicación de la propia Clínica (hoja ESCANER): {escaner_corto}."
        )
    if cual == 8:
        frases.append(
            f"No se encontró en los cinco orígenes revisados ningún documento con qué controvertir"
            f" la glosa de la factura {factura}. No prueba que no exista: faltan el CD del"
            " 24-09-2021, la búsqueda por paciente y la revisión a mano."
        )
    carpeta = ""
    relativa = _texto(x["indice"].get("carpeta"))
    if relativa and carpetas is not None:
        carpeta = str(carpetas / relativa)
        archivos.append(f"carpeta de evidencia: {carpeta}")

    # En pocas palabras, y la prueba principal.
    por_origen = {origen: pdf for pdf in pdfs for origen in [pdf[0]]}
    if cual in (1, 2, 3, 4):
        breve = {
            1: "Soportes de la atención en el PDF que se envió con la acreencia",
            2: "Soportes de la atención en el PDF del recurso",
            3: "Comparta tiene en su NAS el PDF con los soportes",
            4: "Los soportes están en el archivo de la Clínica (de 2026)",
        }[cual]
        prueba = _prueba_del_pdf(por_origen[{1: ACREENCIA, 2: RECURSO, 3: NAS, 4: CLINICA}[cual]])
    elif cual == 5:
        if radicada:
            breve = f"Comparta la radicó el {fecha_rad}, con el NIT de la Clínica"
            prueba = (donde_rad[0] if donde_rad else "") + (
                f" (y {len(donde_rad) - 1} más)" if len(donde_rad) > 1 else ""
            )
        elif hay_sello:
            breve = f"Tiene {que_sello}" + (f" del {fecha_sello}" if fecha_sello else "")
            prueba = f"«{nombre_del_archivo(ruta_sello)}» ({_texto(sello.get('en qué PDF'))})"
        else:
            breve = "Comparta tiene su PDF en el NAS"
            prueba = _prueba_del_pdf(por_origen[NAS]) if NAS in por_origen else lo_nas
    elif cual == 6:
        breve = "Un documento o un archivo del NAS de Comparta la nombra: hay que mirarlo"
        prueba = " · ".join(nombran or otros)
    elif cual == 7:
        cl = por_origen[ACREENCIA][3] if ACREENCIA in por_origen else {}
        breve = "La acreencia trae solo: " + (_lista(list(cl)) or "papeles administrativos")
        prueba = _prueba_del_pdf(por_origen[ACREENCIA])
    elif cual == 8:
        breve, prueba = "No se encontró nada en los cinco orígenes", "—"
    elif cual == 9:
        breve = f"Comparta la reconoció en el recurso: {_pesos(aceptado)}" + (
            f" de {_pesos(reclamado)}" if aceptado < reclamado else ""
        )
        prueba = "Sábana del recurso (RRR0827)"
    elif cual == 10:
        breve = (
            f"Comparta la da por pagada ({_pesos(x['pagos_recurso'])} en pagos)"
            if en_juego == 0
            else f"Le queda un saldo de {_pesos(en_juego)} de {_pesos(reclamado)}"
        )
        prueba = "Sábanas de la acreencia (RCG2964) y del recurso (RRR0827)"
    else:
        breve, prueba = "Ver su glosa en la sábana del recurso", "Sábana del recurso (RRR0827)"

    marcas = {}
    for nombre_p, _corto, conjunto in PUNTOS:
        if not x["con_81"]:
            marcas[nombre_p] = "—"
            continue
        letras = []
        for origen, _r, _n, cl in pdfs:
            letra = LETRA.get(origen, "O")
            if set(cl) & conjunto and letra not in letras:
                letras.append(letra)
        marcas[nombre_p] = ("✓ " + "·".join(letras)) if letras else "✗"
    anio = re.search(r"(\d{4})", _texto(x["fecha"]))
    grupo = m.grupo(x) if x["con_81"] else ""
    return {
        "id": x["id"], "factura": factura, "fecha": _texto(x["fecha"]),
        "anio": anio.group(1) if anio else "", "glosa": "8.1" if x["con_81"] else "sin la 8.1",
        "reclamado": reclamado, "en_juego": en_juego, "aceptado": aceptado, "razon": cual,
        "respuesta": RAZONES[cual][0], "breve": breve, "prueba": prueba, "marcas": marcas,
        "radicacion": f"radicada el {fecha_rad}" if radicada else estado,
        "escaner": escaner_corto, "dijo": _texto(x["dijo"]), "que_hacer": RAZONES[cual][5],
        "carpeta": carpeta, "grupo": grupo[:1], "grupo_txt": grupo,
        "evidencia": "\n".join(frases), "archivos": "\n".join(archivos),
    }  # fmt: skip


# ═══════════════════════════════════════════════════════════════════════
#  El Excel
# ═══════════════════════════════════════════════════════════════════════

COLUMNAS = [
    # (título, clave, ancho, tipo)
    ("N.º", "#", 6, "n"), ("Factura", "factura", 13, "t"), ("Fecha", "fecha", 11, "t"),
    ("Año", "anio", 6, "t"), ("Glosa", "glosa", 9, "t"), ("Reclamado", "reclamado", 13, "$"),
    ("En juego", "en_juego", 13, "$"), ("Aceptado en el recurso", "aceptado", 12, "$"),
    ("¿Se puede subsanar?", "respuesta", 16, "resp"), ("En pocas palabras", "breve", 40, "w"),
    ("La prueba: archivo y lo que trae", "prueba", 50, "w"),
    *[(corto, f"m:{nombre}", 11, "marca") for nombre, corto, _c in PUNTOS],
    ("Radicación de Comparta", "radicacion", 18, "w"),
    ("Registro de la Clínica (ESCANER)", "escaner", 18, "w"),
    ("Lo que dijo Comparta en el recurso", "dijo", 22, "w"), ("Qué hacer", "que_hacer", 40, "w"),
    ("Carpeta de evidencia", "carpeta", 15, "link"), ("Grupo", "grupo", 7, "t"),
    ("Detalle: todo lo que se evidencia", "evidencia", 70, "largo"),
    ("Detalle: rutas completas de los archivos", "archivos", 70, "largo"),
    ("ID interno", "id", 9, "t"),
]  # fmt: skip


def _estilos():
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    fino = Side(style="thin", color="BFBFBF")
    return Alignment, Border(left=fino, right=fino, top=fino, bottom=fino), Font, PatternFill


def _titulo(ws, titulo: str, subtitulo: str, ancho: int) -> None:
    Alignment, _b, Font, PatternFill = _estilos()
    ws.cell(1, 1, titulo).font = Font(bold=True, size=15, color="FFFFFF")
    ws.cell(1, 1).alignment = Alignment(vertical="center")
    for c in range(1, ancho + 1):
        ws.cell(1, c).fill = PatternFill("solid", fgColor=AZUL)
    ws.row_dimensions[1].height = 30
    ws.cell(2, 1, subtitulo).font = Font(italic=True, size=9, color="595959")


def _encabezado(ws, fila: int, titulos: list[str]) -> None:
    Alignment, borde, Font, PatternFill = _estilos()
    for k, t in enumerate(titulos, 1):
        c = ws.cell(fila, k, t)
        c.font = Font(bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor=AZUL)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = borde


def _pintar_respuesta(celda, cual: int) -> None:
    Alignment, _b, Font, PatternFill = _estilos()
    r = RAZONES[cual]
    celda.fill = PatternFill("solid", fgColor=r[2])
    celda.font = Font(bold=True, color=r[3], size=10)
    celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _pintar_marca(celda, marca: str) -> None:
    Alignment, _b, Font, PatternFill = _estilos()
    si = marca.startswith("✓")
    color = "006100" if si else ("9C0006" if marca == "✗" else "A6A6A6")
    celda.font = Font(name=SIMBOLOS, size=10, bold=si, color=color)
    if si:
        celda.fill = PatternFill("solid", fgColor="E2EFDA")
    elif marca == "✗":
        celda.fill = PatternFill("solid", fgColor="FDE9E7")
    celda.alignment = Alignment(horizontal="center", vertical="center")


def _limpio(v):
    return rc._para_excel([v])[0]


def _hoja_de_facturas(wb, nombre: str, titulo: str, subtitulo: str, filas: list[dict]) -> None:
    from openpyxl.utils import get_column_letter

    Alignment, borde, Font, _p = _estilos()
    ws = wb.create_sheet(nombre)
    _titulo(ws, titulo, subtitulo, len(COLUMNAS))
    _encabezado(ws, 3, [c[0] for c in COLUMNAS])
    ws.row_dimensions[3].height = 42
    for i, f in enumerate(filas, 4):
        for k, (_t, clave, _a, tipo) in enumerate(COLUMNAS, 1):
            c = ws.cell(i, k)
            c.border = borde
            if clave == "#":
                c.value = i - 3
            elif tipo == "marca":
                c.value = f["marcas"][clave[2:]]
                _pintar_marca(c, c.value)
                continue
            elif tipo == "link":
                if f["carpeta"]:
                    c.value = "Abrir carpeta"
                    c.hyperlink = f["carpeta"]
                    c.font = Font(color="0563C1", underline="single", size=9)
                c.alignment = Alignment(vertical="top")
                continue
            else:
                c.value = _limpio(f[clave]) if f[clave] != "" else None
            if tipo == "$":
                c.number_format = PESOS
                c.alignment = Alignment(vertical="top")
            elif tipo == "resp":
                _pintar_respuesta(c, f["razon"])
            elif tipo == "w":
                c.alignment = Alignment(wrap_text=True, vertical="top")
                c.font = Font(size=9)
            elif tipo == "largo":
                c.alignment = Alignment(vertical="top")
                c.font = Font(size=8, color="595959")
            else:
                c.alignment = Alignment(vertical="top", horizontal="center")
        ws.row_dimensions[i].height = 38
    for k, (_t, _c, ancho, _ti) in enumerate(COLUMNAS, 1):
        ws.column_dimensions[get_column_letter(k)].width = ancho
    ws.freeze_panes = "C4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(COLUMNAS))}{max(3 + len(filas), 4)}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "3:3"


def _tabla(ws, fila: int, titulo: str, titulos: list[str], renglones: list[list], *, plata=(),
           total=(), razones=None, col_respuesta=None, hojas=None, pct=()) -> int:  # fmt: skip
    """Una tabla con su título y, si se pide, el total en fórmulas. Devuelve la fila que sigue."""
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.hyperlink import Hyperlink

    Alignment, borde, Font, PatternFill = _estilos()
    if titulo:
        ws.cell(fila, 1, titulo).font = Font(bold=True, size=12, color=AZUL)
    _encabezado(ws, fila + 1, titulos)
    ws.row_dimensions[fila + 1].height = 32
    primera = fila + 2
    for k, r in enumerate(renglones):
        for j, v in enumerate(r, 1):
            c = ws.cell(primera + k, j, _limpio(v))
            c.border = borde
            c.alignment = Alignment(wrap_text=True, vertical="center")
            if j in plata:
                c.number_format = PESOS
            elif j in pct:
                c.number_format = "0.0%"
            elif isinstance(v, int):
                c.number_format = "#,##0"
        if razones and col_respuesta:
            _pintar_respuesta(ws.cell(primera + k, col_respuesta), razones[k])
        if hojas and hojas[k]:
            c = ws.cell(primera + k, len(r))
            c.hyperlink = Hyperlink(ref=c.coordinate, location=f"'{hojas[k]}'!A1")
            c.font = Font(color="0563C1", underline="single")
        ws.row_dimensions[primera + k].height = 44 if max(len(str(v)) for v in r) > 70 else 30
    ultima = primera + len(renglones) - 1
    if total:
        t = ultima + 1
        ws.cell(t, 1, "Total").font = Font(bold=True)
        for j in range(1, len(titulos) + 1):
            c = ws.cell(t, j)
            c.border = borde
            c.fill = PatternFill("solid", fgColor=AZUL_CLARO)
            if j in total:
                col = get_column_letter(j)
                c.value = f"=SUM({col}{primera}:{col}{ultima})"
                c.font = Font(bold=True)
                c.number_format = PESOS if j in plata else "#,##0"
        ultima = t
    return ultima + 2


def _tarjeta(ws, fila: int, col: int, ancho: int, etiqueta: str, grande: str, pequeno: str,
             color: str) -> None:  # fmt: skip
    Alignment, _b, Font, PatternFill = _estilos()
    for r in range(fila, fila + 3):
        for c in range(col, col + ancho):
            ws.cell(r, c).fill = PatternFill("solid", fgColor=color)
        if ancho > 1:
            ws.merge_cells(start_row=r, start_column=col, end_row=r, end_column=col + ancho - 1)
    for r, texto, letra in ((fila, etiqueta, 10), (fila + 1, grande, 22), (fila + 2, pequeno, 11)):
        c = ws.cell(r, col, texto)
        c.font = Font(bold=r < fila + 2, size=letra, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _clave_por_grupo(f: dict) -> str:
    return RAZONES[f["razon"]][0] + {5: ": recibida", 7: ": solo factura"}.get(f["razon"], "")


def escribir(
    ruta: Path, facturas: list[dict], m: ModuleType, etiquetas: dict[int, str],
    fuentes: tuple[list, list], carpetas: Path | None,
) -> tuple[Path, list[str]]:  # fmt: skip
    """Escribe el Excel (nunca sobrescribe) y devuelve su ruta y las cifras para el resumen."""
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter

    Alignment, borde, Font, PatternFill = _estilos()
    filas = [analizar(x, m, etiquetas, carpetas) for x in facturas]
    filas.sort(key=lambda f: (f["razon"], -f["en_juego"], -f["reclamado"]))
    con = [f for f in filas if f["glosa"] == "8.1"]
    sin = [f for f in filas if f["glosa"] != "8.1"]
    juego = sum(f["en_juego"] for f in con)
    reclamado = sum(f["reclamado"] for f in filas)

    wb = Workbook()
    ws = wb.active
    ws.title = "INICIO"
    ws.sheet_view.showGridLines = False
    for c, a in zip("ABCDEFG", (46, 17, 12, 15, 12, 46, 34)):
        ws.column_dimensions[c].width = a
    _titulo(
        ws,
        "¿QUÉ SE PUEDE SUBSANAR? · Clínica Guane frente a Comparta (acreencia D07-000086)",
        f"Factura por factura, las {rc._miles(len(filas))} reclamadas · {dt.date.today():%d-%m-%Y}"
        f" · versión {VERSION} · PRELIMINAR: lo decide la apoderada",
        7,
    )
    _tarjeta(ws, 4, 1, 1, "FACTURAS RECLAMADAS", rc._miles(len(filas)), _pesos(reclamado), AZUL)
    _tarjeta(ws, 4, 2, 3, "CON LA GLOSA 8.1 (FALTA DE SOPORTES)", rc._miles(len(con)),
             f"{_pesos(juego)} en juego", "2E75B6")  # fmt: skip
    _tarjeta(ws, 4, 6, 2, "SIN LA 8.1 (ASUNTO DE PAGOS)", rc._miles(len(sin)),
             f"{_pesos(sum(f['reclamado'] for f in sin))} reclamados", "7F7F7F")  # fmt: skip
    ws.row_dimensions[4].height = 30
    ws.row_dimensions[5].height = 34
    ws.merge_cells("A8:G8")
    ws["A8"] = RESOLUCION
    ws["A8"].alignment = Alignment(wrap_text=True, vertical="top")
    ws["A8"].fill = PatternFill("solid", fgColor="F2F2F2")
    ws.row_dimensions[8].height = 78

    renglones, razones, hojas = [], [], []
    for cual in range(1, 9):
        xs = [f for f in con if f["razon"] == cual]
        if xs:
            r = RAZONES[cual]
            plata = sum(f["en_juego"] for f in xs)
            renglones.append([r[1], r[0], len(xs), plata, plata / juego if juego else 0.0, r[5],
                              f"ver hoja {r[4]}"])  # fmt: skip
            razones.append(cual)
            hojas.append(r[4])
    fila = _tabla(
        ws, 10, f"LAS {rc._miles(len(con))} CON LA GLOSA 8.1: ¿SE PUEDE SUBSANAR?",
        ["Qué se encontró", "¿Se puede subsanar?", "Facturas", "En juego", "% de lo en juego",
         "Qué hacer", "Detalle"],
        renglones, plata=(4,), total=(3, 4), razones=razones, col_respuesta=2, hojas=hojas, pct=(5,),
    )  # fmt: skip
    renglones, razones, hojas = [], [], []
    for cual in (9, 10, 11):
        xs = [f for f in sin if f["razon"] == cual]
        if xs:
            r = RAZONES[cual]
            r_, a_ = sum(f["reclamado"] for f in xs), sum(f["aceptado"] for f in xs)
            renglones.append([r[1], r[0], len(xs), r_, a_, r_ - a_, f"ver hoja {r[4]}"])
            razones.append(cual)
            hojas.append(r[4])
    if renglones:
        fila = _tabla(
            ws, fila, f"LAS {rc._miles(len(sin))} SIN LA 8.1: NO SE DISCUTEN POR SOPORTES",
            ["Qué pasa", "Respuesta", "Facturas", "Reclamado", "Aceptado en el recurso",
             "No aceptado", "Detalle"],
            renglones, plata=(4, 5, 6), total=(3, 4, 5, 6), razones=razones, col_respuesta=2,
            hojas=hojas,
        )  # fmt: skip
    ws.cell(fila, 1, "CÓMO SE LEE CADA FACTURA").font = Font(bold=True, size=12, color=AZUL)
    ayuda = [
        "Hoja 0_TODAS: las facturas en orden, de la que tiene la mejor prueba a la que no tiene "
        "nada. Las hojas 1 a 9 traen cada respuesta por separado, de la de más plata a la de menos.",
        "«En pocas palabras» y «La prueba» dicen qué se encontró y en qué archivo, con su nombre.",
        "Las 7 columnas de la resolución dicen si se encontró ese punto: ✓ sí, ✗ no, — no aplica. "
        "La letra dice dónde: A el PDF de la acreencia, C el archivo de la Clínica, N el NAS de "
        "Comparta, R el recurso.",
        "«Abrir carpeta» abre la carpeta de evidencia de esa factura (el disco tiene que estar "
        "conectado).",
        "Al final de cada fila está todo el detalle, con las rutas completas, para comprobarlo.",
        NOTA,
    ]
    for k, t in enumerate(ayuda, fila + 1):
        ws.merge_cells(start_row=k, start_column=1, end_row=k, end_column=7)
        c = ws.cell(k, 1, "• " + t)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = Font(size=10, italic=t == NOTA, color="C00000" if t == NOTA else "000000")
        ws.row_dimensions[k].height = 30 if len(t) < 170 else 44

    # Punto por punto.
    wp = wb.create_sheet("PUNTO_POR_PUNTO")
    wp.sheet_view.showGridLines = False
    _titulo(
        wp, "LO QUE LA RESOLUCIÓN DICE QUE FALTA, PUNTO POR PUNTO",
        f"En las {rc._miles(len(con))} glosadas con la 8.1: en cuántas se encontró cada punto y en"
        " qué origen. Una factura puede tenerlo en varios orígenes: por eso los orígenes no se"
        " suman.", 8,
    )  # fmt: skip
    renglones = []
    for nombre, _c, _cl in PUNTOS:
        con_punto = [f for f in con if f["marcas"][nombre].startswith("✓")]
        por = Counter(le for f in con_punto for le in f["marcas"][nombre][2:].split("·") if le)
        renglones.append([nombre, len(con_punto), len(con_punto) / len(con) if con else 0.0,
                          por.get("A", 0), por.get("C", 0), por.get("N", 0), por.get("R", 0),
                          len(con) - len(con_punto)])  # fmt: skip
    _tabla(
        wp, 4, "¿SE ENCONTRÓ?",
        ["Lo que la resolución dice que falta", "Se encontró en (facturas)", "% de las glosadas",
         "En el PDF de la acreencia", "En el archivo de la Clínica", "En el NAS de Comparta",
         "En el recurso", "No se encontró"],
        renglones, pct=(3,),
    )  # fmt: skip
    for c, a in zip("ABCDEFGH", (46, 14, 12, 15, 15, 15, 12, 14)):
        wp.column_dimensions[c].width = a

    # Por grupo y por año.
    wg = wb.create_sheet("POR_GRUPO_Y_AÑO")
    wg.sheet_view.showGridLines = False
    _titulo(
        wg, "CÓMO SE REPARTEN LAS GLOSADAS: POR GRUPO Y POR AÑO",
        "Cada celda: facturas. La última columna: lo que está en juego. Solo las que tienen la 8.1.",
        9,
    )  # fmt: skip
    respuestas = []
    for f in sorted(con, key=lambda f: f["razon"]):
        if _clave_por_grupo(f) not in respuestas:
            respuestas.append(_clave_por_grupo(f))
    fila = 4
    for titulo, clave in (
        ("POR GRUPO DEL PDF DE LA ACREENCIA", "grupo"),
        ("POR AÑO DE LA FACTURA", "anio"),
    ):
        renglones = []
        for valor in sorted({f[clave] for f in con}):
            xs = [f for f in con if f[clave] == valor]
            nombre = (
                next((f["grupo_txt"] for f in xs if f["grupo_txt"]), valor)
                if clave == "grupo"
                else valor
            )
            cuenta = Counter(_clave_por_grupo(f) for f in xs)
            renglones.append([nombre or "sin dato", *[cuenta.get(r, 0) for r in respuestas], len(xs),
                              sum(f["en_juego"] for f in xs)])  # fmt: skip
        if renglones:
            fila = _tabla(wg, fila, titulo, ["", *respuestas, "Facturas", "En juego"], renglones,
                          plata=(len(respuestas) + 3,), total=tuple(range(2, len(respuestas) + 4)))  # fmt: skip
    wg.column_dimensions["A"].width = 34
    for k in range(2, len(respuestas) + 4):
        wg.column_dimensions[get_column_letter(k)].width = 15

    # Dónde está la plata.
    wl = wb.create_sheet("DONDE_ESTA_LA_PLATA")
    wl.sheet_view.showGridLines = False
    cuantas = min(40, len(con))
    _titulo(wl, f"DÓNDE ESTÁ LA PLATA: LAS {cuantas} GLOSADAS CON MÁS EN JUEGO",
            "Para empezar por las que más pesan. El detalle de cada una está en la hoja 0_TODAS.", 5)  # fmt: skip
    top = sorted(con, key=lambda f: -f["en_juego"])[:cuantas]
    _tabla(wl, 4, "", ["Factura", "En juego", "¿Se puede subsanar?", "En pocas palabras", "La prueba"],
           [[f["factura"], f["en_juego"], f["respuesta"], f["breve"], f["prueba"]] for f in top],
           plata=(2,), razones=[f["razon"] for f in top], col_respuesta=3)  # fmt: skip
    suma = sum(f["en_juego"] for f in top)
    wl.cell(4, 1, f"Estas {cuantas} suman {_pesos(suma)}: el {suma / juego if juego else 0:.0%} de lo que"
                  " está en juego con la 8.1.").font = Font(bold=True, size=11, color=AZUL)  # fmt: skip
    for c, a in zip("ABCDE", (14, 15, 18, 50, 60)):
        wl.column_dimensions[c].width = a

    # Las facturas: todas y una hoja por respuesta.
    _hoja_de_facturas(
        wb, "0_TODAS", f"LAS {rc._miles(len(filas))} FACTURAS RECLAMADAS, UNA POR FILA",
        "De la que tiene la mejor prueba a la que no tiene nada. ✓ se encontró · ✗ no · — no aplica"
        " · A acreencia · C Clínica · N NAS · R recurso. Preliminar: lo decide la apoderada.", filas,
    )  # fmt: skip
    por_hoja = defaultdict(list)
    for f in filas:
        por_hoja[RAZONES[f["razon"]][4]].append(f)
    for hoja in sorted(por_hoja):
        xs = sorted(por_hoja[hoja], key=lambda f: (-f["en_juego"], -f["reclamado"]))
        r = RAZONES[xs[0]["razon"]]
        _hoja_de_facturas(
            wb, hoja, f"{r[0]}: {r[1].upper()}",
            f"{rc._miles(len(xs))} facturas · {_pesos(sum(f['en_juego'] for f in xs))} en juego ·"
            f" {_pesos(sum(f['reclamado'] for f in xs))} reclamados · de la de más plata a la de"
            f" menos. Qué hacer: {r[5]}", xs,
        )  # fmt: skip

    # Cómo leer y de dónde sale.
    wc = wb.create_sheet("COMO_LEER")
    wc.sheet_view.showGridLines = False
    _titulo(wc, "CÓMO LEER ESTE EXCEL", "Qué dice cada columna de las hojas de facturas.", 2)
    dicc = [
        ("¿Se puede subsanar?", "La respuesta, con su color. Verde: sí. Amarillo: en parte. Naranja: "
         "por revisar. Rojo: no se encontró. Azul: ya reconocida. Gris: depende de los pagos. Es "
         "preliminar: lo decide la apoderada."),
        ("En pocas palabras", "Por qué tiene esa respuesta, en una línea."),
        ("La prueba", "El archivo, con su nombre, donde está la evidencia, y lo que trae (preliminar)."),
        ("Factura … Contrato", "Las 7 cosas que la resolución dice que faltan: ✓ se encontró, ✗ no se "
         "encontró, — no aplica (sin la 8.1). La letra dice dónde: A el PDF de la acreencia, C el "
         "archivo de la Clínica, N el NAS de Comparta, R el recurso."),
        ("En juego", "El menor entre lo reclamado y el saldo que registra Comparta: la regla con que "
         "Comparta aceptó en el recurso."),
        ("Radicación de Comparta", "Lo que dicen sus hojas de radicación, que están en su NAS. La "
         "radicación prueba que recibió la factura, no qué soportes iban con ella."),
        ("Registro de la Clínica (ESCANER)", "La fecha que anotó la propia Clínica en su hoja ESCANER, "
         "y cómo se compara con la de Comparta."),
        ("Carpeta de evidencia", "Enlace a la carpeta de esa factura, con las copias de sus PDF "
         "comprobadas por su huella. El archivo de la Clínica no está copiado ahí: su ruta va en el "
         "detalle."),
        ("Detalle", "Todo lo que se evidencia, en palabras, y las rutas completas de cada archivo."),
        ("Lo que no dice", NOTA),
    ]  # fmt: skip
    _encabezado(wc, 3, ["Columna", "Qué dice"])
    for k, (a, b) in enumerate(dicc, 4):
        wc.cell(k, 1, a).font = Font(bold=True)
        wc.cell(k, 1).alignment = Alignment(vertical="top")
        wc.cell(k, 2, b).alignment = Alignment(wrap_text=True, vertical="top")
        wc.row_dimensions[k].height = 48
        for c in (1, 2):
            wc.cell(k, c).border = borde
    wc.column_dimensions["A"].width = 30
    wc.column_dimensions["B"].width = 110

    wf = wb.create_sheet("FUENTES")
    _titulo(wf, "DE DÓNDE SALE", f"Lo armó subsanar_factura_por_factura.py, versión {VERSION}, con el"
            " cruce de las matrices de la auditoría. Cada fuente, con su archivo y su huella.", 8)  # fmt: skip
    titulos, renglones = fuentes
    _encabezado(wf, 3, list(titulos))
    for k, r in enumerate(renglones, 4):
        for j, v in enumerate(r, 1):
            wf.cell(k, j, _limpio(v)).alignment = Alignment(wrap_text=True, vertical="top")
    for k in range(1, len(titulos) + 1):
        wf.column_dimensions[get_column_letter(k)].width = 30

    orden = ["INICIO", "0_TODAS", *sorted(por_hoja), "PUNTO_POR_PUNTO", "POR_GRUPO_Y_AÑO",
             "DONDE_ESTA_LA_PLATA", "COMO_LEER", "FUENTES"]  # fmt: skip
    wb._sheets = [wb[n] for n in orden]
    wb.active = 0
    destino = rc._sin_pisar(ruta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)

    lineas = [f"LO QUE SE PUEDE SUBSANAR (preliminar), en {destino.name}:"]
    for cual in RAZONES:
        xs = [f for f in filas if f["razon"] == cual]
        if xs:
            plata = sum(f["en_juego"] if cual <= 8 else f["reclamado"] for f in xs)
            que = "en juego" if cual <= 8 else "reclamado"
            lineas.append(
                f"  {RAZONES[cual][0]:<32}{rc._miles(len(xs)):>7}  {_pesos(plata):>16} {que}"
                f"  ({cual}. {RAZONES[cual][1]})"
            )
    return destino, lineas
