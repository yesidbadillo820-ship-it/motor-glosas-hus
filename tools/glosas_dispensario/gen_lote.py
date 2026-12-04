"""Genera el Excel de respuestas para UN lote (un export DGH), todas las facturas
Dispensario, usando las plantillas endurecidas de glosa_motor.py.

Uso: py gen_lote.py fuente.xlsx salida.xlsx [dump.json] [--con-contrato]
                    [--todas-del-dispensario]

DS-09 (26-10-2026): por defecto las respuestas NO nombran el Contrato
440-DIGSA/DMBUG-2025, que rigió hasta el 30-07-2026. `--con-contrato` es solo
para un lote de servicios prestados hasta esa fecha.

30-11-2026: el export DETALLE del DGH trae solo 9 columnas, sin la entidad ni el
ValorObjecion de la objeción. El valor de cada concepto sí viene, y basta. La
entidad no se adivina (DS-01): si el export no la trae, el bot para, salvo que
quien lo corre diga con `--todas-del-dispensario` que todas son del Dispensario,
y el resumen lo deja escrito.

DS-10: las glosas de un dispositivo (FMO/FMQ) por falta de factura de compra,
cotización o lista de precios se contestan con el texto del 17-09
(`app/services/factura_de_compra.py`). DS-04: ninguna glosa sin contestar. Lo
que ese texto no puede dar por cierto —el módulo dice «confirme antes de
radicar»— sube igual y queda además en la hoja «PARA CONFIRMAR», para que el
auditor lo mire antes de correr el robot. Si el texto del 17-09 trae el espacio
para el acto de Costos de un insumo fuera del Anexo 9 (P-24), ese espacio no se
sube: va la plantilla del motor, y el texto del 17-09 queda en la hoja.

La salida es el formato exacto que consume tools/responder_glosas_simed.py:
hoja "Respuestas Glosa" con columnas Factura | # Objeción | Cód. | Servicio |
Valor Objetado | Valor Aceptado (0) | Cod Respuesta (RE9901) | Detalle Respuesta.
La numeración 1..N por factura sigue el orden del export, que es el orden de la
grilla del portal (verificado con el lote del 09-07-2026).

23-11-2026: el DGH junta a veces en un concepto varias glosas que el SIMED
tiene por separado; la observación trae entonces una copia por glosa, cada una
con su «$valor». Si esos valores suman exacto el del concepto, cada glosa va en
su propia fila, con su copia y su valor, y las siguientes se corren de número,
como en la grilla. Si no suman, o alguna copia no trae valor, el concepto va
entero y queda el aviso en CONTROL. El MASIVO del Ing. no cambia: va por
concepto del DGH.

Directriz 03-09-2026: las objeciones con causal CL de glosas Médica o Mixta NO
se responden con el bot — van a la hoja "PARA GESTION MEDICA" y las trabaja el
equipo médico a mano (si aceptan la glosa, la nota crédito debe poder cruzar;
una respuesta genérica ya cargada lo impide). Esas objeciones conservan su
número en la grilla, así el robot responde las demás sin correrse de fila.
"""

import json
import re
import sys
from collections import Counter, defaultdict

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from glosa_motor import (
    CIERRE_MESA,
    copias_que_no_se_reparten,
    disp,
    glosas_que_junto_el_dgh,
    lo_que_dice_la_entidad,
    money,
    norm,
    redactar,
)

# El espacio que el texto del 17-09 deja para un documento que falta (P-24):
# «[ANEXAR EL ACTO ADMINISTRATIVO…]». Otros corchetes son del nombre del
# servicio («FLEBOGRAFIA [VENOGRAFIA]») y no cuentan.
_ESPACIO_POR_LLENAR = re.compile(r"\[\s*ANEXAR\b[^\]]*\]", re.I)

from app.services import factura_de_compra  # noqa: E402  (glosa_motor ya puso la raíz en sys.path)

con_contrato = "--con-contrato" in sys.argv
todas_del_dispensario = "--todas-del-dispensario" in sys.argv
argv = [a for a in sys.argv if a not in ("--con-contrato", "--todas-del-dispensario")]
src, out = argv[1], argv[2]
jsonout = argv[3] if len(argv) > 3 else None

wb = load_workbook(src, data_only=True, read_only=True)
det = None
for ws in wb.worksheets:
    hdr = [ws.cell(1, cc).value for cc in range(1, ws.max_column + 1)]
    if "ListadoConceptos.ConceptoObjecion.Codigo" in hdr:
        det, H = ws, hdr
        break
if det is None:
    sys.exit("No encontré la hoja de detalle (ListadoConceptos.*)")

# DS-04: si la hoja de Cartera trae el médico de cada factura, las CL se
# reparten por profesional. De la misma hoja sale qué facturas marca Cartera
# como DEVOLUCIÓN (26-10-2026: el DGH tenía esas 5 como glosa de tarifas).
profesional_de: dict[str, str] = {}
devolucion: set[str] = set()
for ws in wb.worksheets:
    hdr = [norm(ws.cell(1, cc).value).upper() for cc in range(1, ws.max_column + 1)]
    if "FACTURA" in hdr and "PROFESIONAL(MEDICO)" in hdr:
        i_f, i_p = hdr.index("FACTURA"), hdr.index("PROFESIONAL(MEDICO)")
        i_d = next((i for i, h in enumerate(hdr) if h.startswith("DEVOLUCION")), None)
        for fila in ws.iter_rows(min_row=2, values_only=True):
            if fila[i_f] and fila[i_p]:
                profesional_de[str(fila[i_f]).strip()] = norm(fila[i_p])
            if fila[i_f] and i_d is not None and norm(fila[i_d]).upper() == "S":
                devolucion.add(str(fila[i_f]).strip())
        break
AVISO_DEVOLUCION = (
    "Cartera la marca como DEVOLUCIÓN (hoja INICIAL) y el DGH la tiene como glosa: "
    "se responde como glosa; si en el SIMED no aparece pendiente, el robot dirá NO_PENDIENTE."
)
COLUMNA_ENTIDAD = "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad"
c = {
    k: H.index(v)
    for k, v in dict(
        fac="FacturaCartera.Factura",
        gc="ListadoConceptos.ConceptoObjecion.Codigo",
        sc="ListadoConceptos.ServicioProductoFactura.Codigo",
        sd="ListadoConceptos.ServicioProductoFactura.Descripcion",
        vl="ListadoConceptos.ValorObjecion",
        ob="ListadoConceptos.Observaciones",
    ).items()
}
# 30-11-2026: el export DETALLE no trae estas dos. Sin la entidad no se adivina
# (DS-01): o el export la trae, o quien corre el bot dice que todas son del
# Dispensario. El ValorObjecion de la objeción solo se usa si el concepto viene
# sin valor.
c["ent"] = H.index(COLUMNA_ENTIDAD) if COLUMNA_ENTIDAD in H else None
c["vh"] = H.index("ValorObjecion") if "ValorObjecion" in H else None
if c["ent"] is None and not todas_del_dispensario:
    sys.exit(
        "El export no trae la columna de la entidad "
        f"({COLUMNA_ENTIDAD}), así que no sé cuáles glosas son del Dispensario. "
        "Si todas lo son, vuelva a correr con --todas-del-dispensario."
    )
ENTIDAD_DEL_AUDITOR = c["ent"] is None


def es_del_dispensario(r) -> bool:
    """DS-01: la columna de la entidad, o lo que dijo quien corre el bot."""
    return ENTIDAD_DEL_AUDITOR or disp(norm(r[c["ent"]]))


def valor_del_concepto(r) -> int:
    vh = r[c["vh"]] if c["vh"] is not None else None
    return int(r[c["vl"]] or vh or 0)


i_tt = H.index("TipoObjecionTramite") if "TipoObjecionTramite" in H else None
# El valor total de la factura no viene en todos los export; sin él, el
# cotejo simplemente se queda sin esa segunda fuente.
i_vf = H.index("FacturaCartera.Valor") if "FacturaCartera.Valor" in H else None


def es_cl_para_medicos(tipo_tramite: str, code: str) -> bool:
    """Directriz 03-09-2026: las glosas Médica o Mixta con causal CL no se
    responden con el bot — quedan a gestión manual del equipo médico, para que
    si ellos aceptan la glosa, la nota crédito pueda cruzar en el sistema (una
    respuesta genérica ya cargada impide ese cruce)."""
    t = norm(tipo_tramite).upper()
    return (t.startswith("MEDIC") or t == "MIXTA") and norm(code).upper().startswith("CL")


# `lo_que_dice_la_entidad` (lo que escribió la entidad, sin el encabezado del
# concepto que antepone el DGH) vive en glosa_motor.py desde el 23-11-2026:
# también lo usa `clasificar`.


def es_dispositivo(cups: str) -> bool:
    return cups.upper().startswith(("FMO", "FMQ"))


def respuesta_factura_de_compra(fac, code, cups, serv, valor, obs, fecha):
    """(texto, aviso) con el texto del 17-09, o None si este renglón no es de ese caso."""
    # El caso se reconoce con la observación entera, como la lee el bot del
    # 17-09 (`respuestas_osteosintesis.py`): el DGH antepone el concepto
    # «SOPORTES-LISTA DE PRECIOS». Se clasifica con lo que escribió la entidad,
    # si con eso solo se reconoce: si no, el módulo toma el encabezado y el
    # «$valor» por cosas que la entidad «dice además», y todo va a revisar.
    completa = norm(obs)
    if not es_dispositivo(cups) or not factura_de_compra.es_de_este_lote(completa):
        return None
    dice = lo_que_dice_la_entidad(obs)
    leida = dice if factura_de_compra.es_de_este_lote(dice) else completa
    caso = factura_de_compra.clasificar_renglon(
        codigo=cups,
        descripcion=serv,
        observacion=leida,
        causal=code,
        fecha=fecha,
        objetado=valor,
    )
    if caso["tipo"] == "OTRA CAUSAL":
        return None
    cuerpo = factura_de_compra.redactar(caso)
    aviso = str(caso.get("verificar") or "").strip()
    if caso["tipo"] == "FUERA DEL ANEXO" and not aviso:
        aviso = "Fuera del Anexo 9: falta el acto de Costos que fija el precio (P-24)."
    texto = (
        f"ESE HUS no acepta la glosa aplicada a la factura {fac} por la Dirección de Sanidad del Ejército – "
        f"Dispensario Médico de Bucaramanga, objetada bajo el concepto {code}. {cuerpo} {CIERRE_MESA}"
    )
    return " ".join(texto.split()).upper(), aviso, caso["tipo"]


# P-117 (27-10-2026): «SE ANEXA», «SE APORTAN», «SE REMITE»… el robot corre sin
# subir soportes, y el texto nombra el soporte con su archivo y su página.
_AFIRMA_QUE_SE_ADJUNTA = re.compile(r"\bSE\s+(?:ANEXAN?|APORTAN?|REMITEN?)\b")

i_fecha = H.index("FacturaCartera.Fecha") if "FacturaCartera.Fecha" in H else None

# 23-11-2026: el DGH junta en un concepto varias glosas que el SIMED tiene por
# separado (`glosas_que_junto_el_dgh`). Cada una va en su propia fila, con su
# copia de la observación y su valor, y las que siguen se corren de número,
# como en la grilla. Lo que no se puede repartir sin adivinar queda entero.
repartidos, sin_repartir = [], []


def glosas_del_export():
    """Cada glosa del export, ya repartida: (fila, factura, concepto, obs, valor, aviso)."""
    concepto = defaultdict(int)
    for r in det.iter_rows(min_row=2, values_only=True):
        if not r[c["fac"]] or not es_del_dispensario(r):
            continue
        fac = str(r[c["fac"]]).strip()
        concepto[fac] += 1
        valor_concepto = valor_del_concepto(r)
        partes = glosas_que_junto_el_dgh(r[c["ob"]], valor_concepto)
        if len(partes) > 1:
            repartidos.append((fac, concepto[fac], len(partes), valor_concepto))
        for i, (obs, valor) in enumerate(partes, 1):
            if len(partes) > 1:
                aviso = (
                    f"Parte {i} de {len(partes)} del concepto #{concepto[fac]} del DGH "
                    f"({norm(r[c['gc']])}, {money(valor_concepto)}): el DGH juntó {len(partes)} "
                    "glosas que el SIMED tiene por separado; el valor es el de su copia de la "
                    "observación."
                )
            else:
                aviso = copias_que_no_se_reparten(r[c["ob"]], valor_concepto)
                if aviso:
                    sin_repartir.append((fac, concepto[fac]))
            yield r, fac, concepto[fac], obs, valor, aviso


seq = defaultdict(int)
out_rows, tally, dump, excluidas = [], Counter(), [], []
confirmar, control, confrontar = [], [], []
# 23-11-2026 (DS-04 y DS-05): la glosa que cuestiona el código facturado frente a
# lo que registra la historia clínica sube defendida, sin negar la historia, y
# queda aparte para que el auditor la mire antes de correr el robot.
MIRAR_EN_LA_HC = (
    "La entidad cuestiona el código facturado frente a lo que registra la historia clínica. Mírela "
    "antes de correr el robot: si el código está errado, aceptar y corregir con nota crédito lo decide "
    "usted (DS-05). Mientras tanto sube defendida (DS-03 y DS-04), sin negar lo que dice la historia."
)
for r, fac, concepto_dgh, obs, valor, de_donde in glosas_del_export():
    code = norm(r[c["gc"]])
    cups = norm(r[c["sc"]])
    serv = norm(r[c["sd"]])
    # El valor TOTAL de la factura, como lo tiene el sistema de cartera del
    # hospital. Sirve de segunda fuente para el cotejo cuando el PDF no está
    # a la mano: si la factura es de un solo servicio, ese total ES el valor
    # facturado del servicio glosado.
    valor_factura = int(r[i_vf] or 0) if i_vf is not None else 0
    # La numeración es POSICIONAL (el orden de la grilla del portal): las
    # excluidas también cuentan, para que el robot responda cada objeción
    # restante con su número real y jamás toque la CL omitida.
    seq[fac] += 1
    if i_tt is not None and es_cl_para_medicos(r[i_tt], code):
        excluidas.append(
            [fac, seq[fac], code, f"{cups} - {serv}", valor, norm(obs), profesional_de.get(fac, "")]
        )
        control.append([fac, seq[fac], code, valor, "CL MÉDICA", "PARA GESTION MEDICA", de_donde])
        continue
    fecha = r[i_fecha] if i_fecha is not None else None
    compra = respuesta_factura_de_compra(fac, code, cups, serv, valor, obs, fecha)
    aviso = " ".join(x for x in (de_donde, AVISO_DEVOLUCION if fac in devolucion else "") if x)
    if compra is not None:
        det_txt, aviso_1709, t = compra
        t = f"FACTURA DE COMPRA ({t})"
        if aviso_1709:
            # DS-04: sube con lo que hay y queda marcada aparte.
            texto_1709 = det_txt
            if _ESPACIO_POR_LLENAR.search(texto_1709):
                det_txt, t_motor = redactar(
                    fac, code, cups, serv, valor, obs, con_contrato=con_contrato
                )
                t = f"{t} -> {t_motor}"
                sube = (
                    f"La plantilla {t_motor} del motor: el texto del 17-09 trae el espacio "
                    "para el acto de Costos (P-24), y ese espacio no se sube."
                )
            else:
                texto_1709, sube = "", "El texto del 17-09."
            confirmar.append(
                [
                    fac,
                    seq[fac],
                    code,
                    f"{cups} - {serv}",
                    valor,
                    aviso_1709,
                    sube,
                    texto_1709,
                    norm(obs),
                ]
            )
            aviso = " ".join(x for x in (aviso, "Confirmar: ver la hoja PARA CONFIRMAR.") if x)
    else:
        det_txt, t = redactar(fac, code, cups, serv, valor, obs, con_contrato=con_contrato)
    if t.split("->")[-1].strip() == "ACLARACION_CODIGO":
        confrontar.append(
            [fac, seq[fac], code, f"{cups} - {serv}", valor, MIRAR_EN_LA_HC, norm(obs)]
        )
        aviso = " ".join(
            x for x in (aviso, "Confrontar con la HC: ver la hoja CONFRONTAR CON LA HC.") if x
        )
    tally[t] += 1
    control.append([fac, seq[fac], code, valor, t, "Respuestas Glosa", aviso])
    out_rows.append([fac, seq[fac], code, f"{cups} - {serv}", valor, 0, "RE9901", det_txt])
    dump.append(
        dict(
            factura=fac,
            num=seq[fac],
            concepto_dgh=concepto_dgh,
            code=code,
            cups=cups,
            serv=serv,
            valor=valor,
            valor_factura=valor_factura,
            obs=norm(obs),
            tipo=t,
            detalle=det_txt,
        )
    )

owb = Workbook()
osh = owb.active
osh.title = "Respuestas Glosa"
cols = [
    "Factura",
    "# Objeción",
    "Cód.",
    "Servicio",
    "Valor Objetado",
    "Valor Aceptado",
    "Cod Respuesta",
    "Detalle Respuesta",
]
osh.append(cols)
fill = PatternFill("solid", fgColor="1F4E78")
for i, _ in enumerate(cols, 1):
    x = osh.cell(row=1, column=i)
    x.font = Font(bold=True, color="FFFFFF")
    x.fill = fill
    x.alignment = Alignment(vertical="center")
for row in out_rows:
    osh.append(row)
for i, w in enumerate([16, 10, 9, 44, 14, 14, 13, 130], 1):
    osh.column_dimensions[get_column_letter(i)].width = w
for rr in osh.iter_rows(min_row=2):
    rr[7].alignment = Alignment(wrap_text=True, vertical="top")
osh.freeze_panes = "A2"

# Las CL médicas/mixtas quedan aisladas en su propia hoja: es el paquete de
# trabajo del equipo médico, y NO lo lee el robot (solo lee "Respuestas Glosa").
if excluidas:
    med = owb.create_sheet("PARA GESTION MEDICA")
    med.append(
        [
            "Factura",
            "# Objeción (grilla portal)",
            "Cód.",
            "Servicio",
            "Valor Objetado",
            "Observación de la EPS",
            "Profesional",
        ]
    )
    for i, _ in enumerate(med[1], 1):
        x = med.cell(row=1, column=i)
        x.font = Font(bold=True, color="FFFFFF")
        x.fill = PatternFill("solid", fgColor="9C0006")
    for row in excluidas:
        med.append(row)
    for i, w in enumerate([16, 12, 9, 44, 14, 120, 18], 1):
        med.column_dimensions[get_column_letter(i)].width = w
    for rr in med.iter_rows(min_row=2):
        rr[5].alignment = Alignment(wrap_text=True, vertical="top")
    med.freeze_panes = "A2"

# Lo que sube con un aviso del texto del 17-09 (DS-04 y DS-10): el auditor lo
# mira antes de correr el robot. El robot no lee esta hoja.
if confirmar:
    rv = owb.create_sheet("PARA CONFIRMAR")
    rv.append(
        [
            "Factura",
            "# Objeción (grilla portal)",
            "Cód.",
            "Servicio",
            "Valor Objetado",
            "Qué hay que confirmar",
            "Qué texto sube el robot",
            "Texto del 17-09 (si no es el que sube)",
            "Observación de la EPS",
        ]
    )
    for i, _ in enumerate(rv[1], 1):
        x = rv.cell(row=1, column=i)
        x.font = Font(bold=True, color="FFFFFF")
        x.fill = PatternFill("solid", fgColor="C65911")
    for row in confirmar:
        rv.append(row)
    for i, w in enumerate([16, 12, 9, 40, 14, 60, 40, 100, 80], 1):
        rv.column_dimensions[get_column_letter(i)].width = w
    for rr in rv.iter_rows(min_row=2):
        for k in (5, 6, 7, 8):
            rr[k].alignment = Alignment(wrap_text=True, vertical="top")
    rv.freeze_panes = "A2"

# Lo que hay que confrontar con la historia clínica (DS-04): ya va en
# «Respuestas Glosa», defendido. El robot no lee esta hoja.
if confrontar:
    hc = owb.create_sheet("CONFRONTAR CON LA HC")
    hc.append(
        [
            "Factura",
            "# Objeción (grilla portal)",
            "Cód.",
            "Servicio",
            "Valor Objetado",
            "Qué hay que mirar",
            "Observación de la EPS",
        ]
    )
    for i, _ in enumerate(hc[1], 1):
        x = hc.cell(row=1, column=i)
        x.font = Font(bold=True, color="FFFFFF")
        x.fill = PatternFill("solid", fgColor="9C0006")
    for row in confrontar:
        hc.append(row)
    for i, w in enumerate([16, 12, 9, 40, 14, 70, 90], 1):
        hc.column_dimensions[get_column_letter(i)].width = w
    for rr in hc.iter_rows(min_row=2):
        for k in (5, 6):
            rr[k].alignment = Alignment(wrap_text=True, vertical="top")
    hc.freeze_panes = "A2"

# Cada objeción del lote, en qué hoja quedó y con qué plantilla: para rastrearla.
ct = owb.create_sheet("CONTROL")
ct.append(["Factura", "# Objeción", "Cód.", "Valor Objetado", "Plantilla", "Hoja", "Aviso"])
for i, _ in enumerate(ct[1], 1):
    x = ct.cell(row=1, column=i)
    x.font = Font(bold=True, color="FFFFFF")
    x.fill = PatternFill("solid", fgColor="1F4E78")
for row in control:
    ct.append(row)
for i, w in enumerate([16, 10, 9, 14, 34, 24, 80], 1):
    ct.column_dimensions[get_column_letter(i)].width = w
ct.freeze_panes = "A2"
owb.save(out)
if jsonout:
    json.dump(dump, open(jsonout, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("OK ->", out)
if excluidas:
    print(
        f"EXCLUIDAS PARA GESTION MEDICA (CL medica/mixta): {len(excluidas)} objeciones "
        f"de {len({e[0] for e in excluidas})} facturas por {money(sum(e[4] for e in excluidas))} "
        f"— ver hoja 'PARA GESTION MEDICA'; el bot NO las responde."
    )
if confirmar:
    print(
        f"PARA CONFIRMAR: {len(confirmar)} objeciones de {len({e[0] for e in confirmar})} facturas "
        f"por {money(sum(e[4] for e in confirmar))} — ya van en 'Respuestas Glosa' (DS-04); "
        "mírelas antes de correr el robot."
    )
if confrontar:
    print(
        f"CONFRONTAR CON LA HC: {len(confrontar)} objeciones de {len({e[0] for e in confrontar})} "
        f"facturas por {money(sum(e[4] for e in confrontar))} — ya van en 'Respuestas Glosa', "
        "defendidas; mírelas en la historia clínica antes de correr el robot."
    )
if repartidos:
    print(
        f"REPARTIDAS: {len(repartidos)} conceptos del DGH en {sum(p[2] for p in repartidos)} "
        f"objeciones de {len({p[0] for p in repartidos})} facturas — el DGH juntó glosas que el "
        "SIMED tiene por separado; cada una va con su copia de la observación y su valor "
        "(columna Aviso de CONTROL)."
    )
if sin_repartir:
    print(
        f"OJO: {len(sin_repartir)} conceptos traen varias copias de la observación que no se "
        "pueden repartir sin adivinar ("
        + ", ".join(f"{f} concepto #{k} del DGH" for f, k in sin_repartir)
        + "): van enteros; si en el SIMED son varias objeciones, el robot frenará esa factura "
        "con OBJECION_NO_CUADRA."
    )
dev_en_lote = sorted({r[0] for r in out_rows} & devolucion)
if dev_en_lote:
    print(
        f"MARCADAS COMO DEVOLUCIÓN en la hoja de Cartera y como glosa en el DGH: "
        f"{len(dev_en_lote)} facturas ({', '.join(dev_en_lote)}) — van como glosa; "
        "ver la columna Aviso de la hoja CONTROL."
    )
print(
    "Con el contrato 440 (servicios hasta el 30-07-2026)"
    if con_contrato
    else "Sin nombrar el contrato (DS-09)"
)
if ENTIDAD_DEL_AUDITOR:
    print(
        "El export no trae la entidad: se tomaron todas como del Dispensario porque así se "
        "pidió (--todas-del-dispensario)."
    )
print(
    f"Ítems: {len(out_rows)} | Facturas: {len({r[0] for r in out_rows})} "
    f"| Valor obj: {money(sum(r[4] for r in out_rows))}"
)
print("Por tipo:", dict(tally))
prob = []
for r in out_rows:
    d = r[7]
    if (
        d != d.upper()
        or "\n" in d
        or not d.startswith("ESE HUS NO ACEPTA LA GLOSA APLICADA A LA FACTURA")
        or r[2].upper() not in d
        or "CARTERA@HUS.GOV.CO" not in d
        # DS-09: sin el contrato, salvo que el lote sea de servicios hasta el 30-07-2026.
        or (not con_contrato and "440" in d)
        # P-24: el espacio para un documento que falta no se sube.
        or _ESPACIO_POR_LLENAR.search(d)
        # P-117: el robot no sube archivos; el texto no dice que se adjuntan
        # (lo que se cita de la entidad entre comillas no cuenta).
        or _AFIRMA_QUE_SE_ADJUNTA.search(re.sub(r"'[^']*'", " ", d))
        # DS-08: una glosa de tarifas sin una sola cifra (salvo el texto del 17-09),
        # ni un escrito que contesta un mayor valor aunque el código no sea TA.
        or (
            "$" in d
            and "FACTURA DE COMPRA" not in d
            and (
                r[2].upper().startswith("TA")
                or "Y NO A UN MAYOR VALOR COBRADO" in d
                or "NO EXISTIRÍA UN ACUERDO DE VOLUNTADES" in d
            )
        )
    ):
        prob.append((r[0], r[1]))
print("Problemas de formato:", prob if prob else "NINGUNO")
if out_rows:
    print("Largo detalle:", min(len(r[7]) for r in out_rows), "-", max(len(r[7]) for r in out_rows))
