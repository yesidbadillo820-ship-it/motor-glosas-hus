"""El acta de conciliación que se trabaja a mano en Excel, leída y cuadrada.

EL TRABAJO QUE ESTO REEMPLAZA. En cada mesa de conciliación el área
diligencia un Excel (formato ACTA SINAC: una fila por glosa, con lo que
acepta la IPS, lo que levanta la entidad y lo que queda ratificado). Al
final alguien tiene que: cuadrar que lo repartido no supere lo glosado,
calcular el resultado de cada línea, refrescar los indicadores y armar el
PDF firmable. Todo eso era manual y por eso el acta de las 147 facturas
tardaba días en cerrarse.

Acá el mismo Excel entra tal cual (con sus macros, logos y hojas ocultas) y
sale: revisado (hallazgos concretos por fila), optimizado (resultado por
línea + hoja REVISION + indicadores recalculados) y el acta lista para
imprimir y firmar.

REGLA ARITMÉTICA DE CADA LÍNEA, que es lo que la mesa concilia:

    GLOSA INICIAL = ACEPTADO EN TRÁMITE + ACEPTA IPS + LEVANTA ENTIDAD
                    + RATIFICADO + PENDIENTE

Lo ACEPTADO EN TRÁMITE es lo que el hospital ya reconoció al responder la
glosa inicial: no vuelve a la mesa. Lo que sí entra es el PENDIENTE POR
CONCILIAR (glosa inicial − aceptado en trámite), que es la columna M del
modelo 2026. En las actas que no traen esa columna vale cero, y la regla
queda como siempre fue.

Si una fila reparte más de lo glosado, o dice conciliada sin texto de
conciliación, eso es un hallazgo — se informa, no se corrige en silencio.

Lo que escribió el auditor NO se toca: la optimización agrega (columna de
resultado, hoja REVISION, indicadores), nunca sobreescribe una decisión.
"""

from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional

from app.utils.moneda import parse_valor_cop

# Tolerancia de cuadre en pesos: las actas reales traen redondeos de $1.
_TOL = 1.0


@dataclass
class LineaActa:
    fila_excel: int
    item: str = ""
    radicado: str = ""
    factura: str = ""
    fecha_factura: str = ""
    tipo_glosa: str = ""
    tipificacion: str = ""
    cod_glosa: str = ""
    descripcion: str = ""
    valor_factura: float = 0.0
    glosa_inicial: float = 0.0
    pendiente: float = 0.0
    acepta_ips: float = 0.0
    levanta_entidad: float = 0.0
    ratificado: float = 0.0
    texto_conciliacion: str = ""
    # Las columnas del modelo 2026 que van llenas (pedido de Yesid,
    # 06-10-2026: «observación nota crédito, abogado asignado, valor aceptado
    # en trámite glosa inicial, centro de costo, cuenta contable, valor
    # refacturar… también deben ir llenos»).
    observacion_nc: str = ""
    abogado: str = ""
    valor_aceptado_tramite: float = 0.0
    centro_costo: str = ""
    cuenta_contable: str = ""
    valor_refacturar: float = 0.0
    # La nota crédito que la factura YA tiene, según la hoja de trabajo
    # («CONCEPTO DE NOTA CREDITO» y «VALOR NC»). Es de la factura, no de la
    # glosa: la hoja la repite en todos sus renglones. No va al acta; se
    # muestra en la mesa para que el gestor no acepte dos veces lo mismo
    # (pedido de Yesid, 13-10-2026).
    nota_credito_previa: str = ""
    valor_nc_previa: float = 0.0
    # Lo demás que trae la hoja de trabajo y no tiene casilla en el acta
    # ({título de la columna: valor}): ratificación, saldo, fechas, tipo de
    # notificación, nota débito… SOLO PARA CONSULTA de los gestores en la mesa;
    # no entra en ninguna cuenta ni va al acta (Yesid, 23-10-2026, MC-20/MC-21).
    datos_consulta: dict = field(default_factory=dict)

    @property
    def repartido(self) -> float:
        return self.acepta_ips + self.levanta_entidad + self.ratificado

    @property
    def por_conciliar(self) -> float:
        """Lo que entra a la mesa: la glosa menos lo ya aceptado en trámite."""
        return max(self.glosa_inicial - self.valor_aceptado_tramite, 0.0)

    @property
    def sin_decidir(self) -> bool:
        """La mesa no dijo nada de este renglón: nada aceptado, nada
        levantado y sin texto.

        En el modelo 2026 el ratificado se calcula solo (P = M − N − O), así
        que un renglón que nadie tocó sale «ratificado» por todo lo que entró
        a la mesa. Eso es la fórmula, no una decisión: sin esta regla, un
        acta a medio trabajar volvía a la mesa con los renglones sin tocar
        dados por ratificados.
        """
        texto = self.texto_conciliacion.strip()
        # La frase de solo refacturar no es una decisión: un acta bajada en
        # Excel y vuelta a subir no puede llegar como RATIFICADA TOTAL.
        if texto and _SOLO_REFACTURA.match(_norm(texto).replace("Ó", "O")):
            texto = ""
        return (
            self.acepta_ips <= _TOL
            and self.levanta_entidad <= _TOL
            and not texto
            and (self.ratificado <= _TOL or abs(self.ratificado - self.por_conciliar) <= _TOL)
        )

    @property
    def resultado(self) -> str:
        """El veredicto de la línea, derivado de los valores de la mesa."""
        if self.glosa_inicial <= 0:
            return "SIN GLOSA"
        base = self.por_conciliar
        if base <= _TOL:
            return "ACEPTADA EN TRÁMITE"
        if self.repartido <= _TOL or self.sin_decidir:
            return "PENDIENTE"
        if abs(self.levanta_entidad - base) <= _TOL:
            return "LEVANTADA TOTAL"
        if abs(self.ratificado - base) <= _TOL:
            return "RATIFICADA TOTAL"
        if abs(self.acepta_ips - base) <= _TOL:
            return "ACEPTADA POR LA IPS"
        if self.repartido < base - _TOL:
            return "PARCIAL (queda pendiente)"
        return "CONCILIADA"


@dataclass
class Acta:
    nit: str = ""
    razon_social: str = ""
    periodo: str = ""
    numero_acta: str = ""
    fecha_conciliacion: Optional[date] = None
    cantidad_facturas_declarada: Optional[int] = None
    #: Lo que dice «CANTIDAD FACTURAS» cuando no es un número (28-11-2026): así el
    #: cuadre contra las líneas lo dice, en vez de no correr callado.
    cantidad_facturas_ilegible: str = ""
    valor_a_conciliar_declarado: Optional[float] = None
    lineas: list[LineaActa] = field(default_factory=list)
    total_excel: dict[str, float] = field(default_factory=dict)
    observaciones: list[str] = field(default_factory=list)
    firmas: list[dict[str, str]] = field(default_factory=list)
    hoja: str = "ACTA"
    fila_encabezado: int = 0
    columnas: dict[str, int] = field(default_factory=dict)
    fila_total: Optional[int] = None


# Etiquetas del encabezado de la tabla → campo. Se compara por prefijo
# normalizado, porque el formato real trae variantes («VALRO», dobles
# espacios, saltos de línea).
_MAPA_COLUMNAS: tuple[tuple[str, str], ...] = (
    ("ITEM", "item"),
    ("RADICADO", "radicado"),
    ("NUMERO FACTURA", "factura"),
    ("FECHA FACTURA", "fecha_factura"),
    ("TIPO DE GLOSA", "tipo_glosa"),
    ("TIPIFICACION", "tipificacion"),
    ("COD GLOSA", "cod_glosa"),
    ("DESCRIPCION GLOSA", "descripcion"),
    ("VALOR FACTURA", "valor_factura"),
    ("VALOR GLOSA INICIAL", "glosa_inicial"),
    ("VALOR PENDIENTE", "pendiente"),
    ("VALOR ACEPTA IPS", "acepta_ips"),
    ("VALOR LEVANTA", "levanta_entidad"),
    ("VALOR RATIFICADO", "ratificado"),
    ("DESCRIPCION DE CONCILIACION", "texto_conciliacion"),
    ("OBSERVACION NOTA CREDITO", "observacion_nc"),
    ("ABOGADO", "abogado"),
    # «VALOR ACEPTADO EN GLOSA INICIAL» (modelo 2026) y «VALOR ACEPTADO EN
    # TRAMITE GLOSA INICIAL» (las actas de 2025) son la misma columna.
    ("VALOR ACEPTADO EN", "valor_aceptado_tramite"),
    ("CENTRO DE COSTO", "centro_costo"),
    ("CUENTA CONTABLE", "cuenta_contable"),
    ("VALOR REFACTURAR", "valor_refacturar"),
)

_CAMPOS_DINERO = {
    "valor_factura",
    "glosa_inicial",
    "pendiente",
    "acepta_ips",
    "levanta_entidad",
    "ratificado",
    "valor_aceptado_tramite",
    "valor_refacturar",
}


def _norm(texto: Any) -> str:
    return re.sub(r"\s+", " ", str(texto or "")).strip().upper()


def _dinero(valor: Any) -> float:
    if valor is None or valor == "":
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    try:
        return parse_valor_cop(str(valor))
    except Exception:
        return 0.0


def sin_retornos_de_excel(texto: str) -> str:
    """Quita el «_x000D_» que deja Excel donde había un retorno de carro.

    openpyxl lo lee literal, y Excel lo vuelve invisible al abrir; pero en
    MAYÚSCULAS («_X000D_») Excel ya no lo reconoce y lo muestra. Así salió en
    la descripción de la glosa del acta 899 de CHICAMOCHA (14-10-2026). El
    salto de línea que lo acompaña se conserva. Igual con los demás códigos
    de control: el salto («_x000A_»), el tabulador («_x0009_»), el salto que
    se pega desde Word («_x000B_», «_x000C_») y los otros, que Excel no deja
    guardar como letra y se cambian por un espacio."""
    texto = re.sub(r"_x000d_", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"_x000[abc]_", "\n", texto, flags=re.IGNORECASE)
    texto = re.sub(r"_x0009_", "\t", texto, flags=re.IGNORECASE)
    texto = re.sub(r"_x00[01][0-9a-f]_", " ", texto, flags=re.IGNORECASE)
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def en_mayuscula_para_excel(texto: str) -> str:
    """El texto en MAYÚSCULAS, sin romper los códigos «_xHHHH_» que Excel
    lee con la x en minúscula (en mayúscula los muestra tal cual)."""
    texto = sin_retornos_de_excel(texto).upper()
    return re.sub(r"_X([0-9A-F]{4})_", r"_x\1_", texto)


# Lo que se escribe delante del número del acta («N° 899», «# 899»). SINAC
# usa solo «Nº» y lo pone el motor: lo escrito sobra.
_PREFIJO_DEL_NUMERO = re.compile(r"^\s*(?:N\s*[º°ª.o]?|NO\.?|NUMERO|NÚMERO|#)\s*(?=\d)", re.I)


def numero_de_acta_limpio(numero: Any) -> str:
    """«N° 899» → «899». Lo demás queda como venía."""
    return _PREFIJO_DEL_NUMERO.sub("", str(numero or "").strip())


def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor == int(valor):
        return str(int(valor))
    s = sin_retornos_de_excel(str(valor)).strip()
    return "" if s in ("0", "-", "None") else s


# Las etiquetas del encabezado del acta. Sirven para saber dónde PARAR al
# buscar el valor de una casilla: si lo primero que aparece a la derecha es
# otra etiqueta, la casilla está vacía.
_ETIQUETAS_ENCABEZADO = (
    "NIT",
    "RAZON SOCIAL",
    "FECHA CONCILIACION",
    "NUMERO ACTA",
    "PERIODO",
    "CANTIDAD FACTURAS",
    "VALOR A CONCILIAR",
    "VALOR ACEPTA IPS",
    "VALOR LEVANTA EPS",
    "VALOR A REFACTURAR",
    "VALOR REFACTURAR",
    # Las del pie, para las firmas: en el modelo 2026 «CORREO » viene sin
    # los dos puntos, y con la casilla vacía se leía «CORREO» como el correo
    # de la firma de al lado.
    "NOMBRE",
    "CARGO",
    "CORREO",
)


def _es_etiqueta(valor: Any) -> bool:
    if not isinstance(valor, str):
        return False
    texto = _norm(valor)
    if texto.endswith(":"):
        return True
    sin_tildes = texto.translate(str.maketrans("ÁÉÍÓÚ", "AEIOU"))
    return any(sin_tildes == e or sin_tildes.startswith(e + " ") for e in _ETIQUETAS_ENCABEZADO)


def _vecino_derecha(ws, fila: int, col: int, tope: int = 12) -> Any:
    """El valor no vacío más cercano a la derecha de una etiqueta.

    Si lo que aparece primero es OTRA etiqueta, la casilla está vacía y se
    devuelve None. Caso real (05-10-2026): con el NIT en blanco, el acta de
    FAMISANAR se leía con NIT «Razon Social :» y la de la mesa nueva con
    razón social «FECHA CONCILIACION», que son los datos que el PDF del acta
    pone en su encabezado.
    """
    for c in range(col + 1, min(col + tope, ws.max_column) + 1):
        v = ws.cell(row=fila, column=c).value
        if v is not None and str(v).strip() != "":
            return None if _es_etiqueta(v) else v
    return None


def _valor_de_la_celda(ws, fila: int, col: int) -> Any:
    """El valor de una celda, aunque sea parte de una combinada (en ese caso
    el valor vive en la de arriba a la izquierda del grupo)."""
    for rango in ws.merged_cells.ranges:
        if rango.min_row <= fila <= rango.max_row and rango.min_col <= col <= rango.max_col:
            return ws.cell(rango.min_row, rango.min_col).value
    return ws.cell(fila, col).value


def _fecha_de(valor: Any) -> Optional[date]:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, no hay fecha
    return None


# Una resta o suma de celdas, como el ratificado del modelo 2026
# («=M12-N12-O12»). Es lo único que se calcula acá: lo demás se lee.
_TERMINO = re.compile(r"([-+]?)\s*\$?([A-Z]{1,3})\$?(\d+)")
_CUENTA_SENCILLA = re.compile(r"\s*\$?[A-Z]{1,3}\$?\d+(?:\s*[-+]\s*\$?[A-Z]{1,3}\$?\d+)*\s*")


def _cuenta_sin_guardar(ws_valores, ws_formulas, coord: str, profundidad: int = 0) -> Any:
    """El valor de una celda con fórmula que Excel todavía no calculó.

    El acta que arma el motor lleva el ratificado como en el modelo 2026:
    «=M12-N12-O12». openpyxl escribe la fórmula pero no su resultado, y
    hasta que alguien abra el libro en Excel y lo guarde, la celda se lee
    vacía: el acta recién bajada se volvía a subir con todo el ratificado
    en cero. Solo se resuelven sumas y restas de celdas; cualquier otra
    fórmula se deja como venía (vacía), sin adivinar.
    """
    formula = ws_formulas[coord].value
    if not isinstance(formula, str) or not formula.startswith("=") or profundidad > 3:
        return None
    cuerpo = formula[1:]
    if not _CUENTA_SENCILLA.fullmatch(cuerpo):
        return None
    total = 0.0
    for signo, col, fila in _TERMINO.findall(cuerpo):
        ref = f"{col}{fila}"
        v = ws_valores[ref].value
        if v is None:
            v = _cuenta_sin_guardar(ws_valores, ws_formulas, ref, profundidad + 1)
        total += -_dinero(v) if signo == "-" else _dinero(v)
    return round(total, 2)


def _hoja_del_acta_sin_cargar(contenido: bytes) -> str:
    """La hoja donde está la tabla del acta, buscada SIN cargar el libro entero.

    23-10-2026, hoja de trabajo de Yesid (11 MB, 24 hojas, 22 de ellas ocultas
    y pesadas). Para saber si un archivo era un acta, el motor cargaba el libro
    COMPLETO —las 24 hojas, unos 2,2 millones de celdas y las tablas
    dinámicas— solo para buscar «ITEM» en la primera. Pasaba de 11 minutos y
    2 GB de memoria, y el túnel cortaba a los 100 s con «error 524».

    Ahora se mira primero en modo de solo lectura y SOLO las hojas visibles.
    Lo pidió Yesid ese día: «hay que quitar esa hojas que estan ocultas solo
    las que esta visible que es la que necesitamos». Se usa la hoja «ACTA» si
    está visible; si no, la primera visible. Si en sus primeras 60 filas no
    está «ITEM», no es un acta y se dice de una vez, sin cargar nada más.
    """
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    try:
        visibles = [
            ws for ws in wb.worksheets if getattr(ws, "sheet_state", "visible") == "visible"
        ]
        if not visibles:
            raise ValueError("El libro no tiene ninguna hoja visible.")
        ws = next((h for h in visibles if h.title == "ACTA"), visibles[0])
        for fila in ws.iter_rows(min_row=1, max_row=60, max_col=20, values_only=True):
            if any(_norm(v) == "ITEM" for v in fila):
                return ws.title
        raise ValueError(
            f"La hoja {ws.title} no trae la tabla del acta (no se encontró la columna ITEM)."
        )
    finally:
        wb.close()


def leer_acta(contenido: bytes) -> Acta:
    """Lee el libro tal cual lo trabaja el área. Busca por etiquetas, no por
    posiciones fijas: si contratación mueve una columna, esto la encuentra."""
    import openpyxl

    # Primero se mira, sin cargar el libro, si de verdad es un acta (ver
    # `_hoja_del_acta_sin_cargar`). Si no lo es, sale de una vez.
    nombre_hoja = _hoja_del_acta_sin_cargar(contenido)
    wb = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True, read_only=False)
    ws = wb[nombre_hoja]
    acta = Acta(hoja=nombre_hoja)
    # Las fórmulas, solo si hace falta (ver `_cuenta_sin_guardar`).
    formulas: list[Any] = []

    def formula_de(coord: str) -> Any:
        if not formulas:
            libro = openpyxl.load_workbook(io.BytesIO(contenido), data_only=False)
            formulas.append(libro[nombre_hoja])
        return _cuenta_sin_guardar(ws, formulas[0], coord)

    # ── La fila del encabezado de la tabla: la que dice ITEM ──
    fila_hdr = 0
    for r in range(1, min(60, ws.max_row) + 1):
        for c in range(1, min(20, ws.max_column) + 1):
            if _norm(ws.cell(row=r, column=c).value) == "ITEM":
                fila_hdr = r
                break
        if fila_hdr:
            break
    if not fila_hdr:
        raise ValueError(
            f"La hoja {nombre_hoja} no trae la tabla del acta (no se encontró la columna ITEM)."
        )
    acta.fila_encabezado = fila_hdr

    columnas: dict[str, int] = {}
    for c in range(1, ws.max_column + 1):
        etiqueta = _norm(ws.cell(row=fila_hdr, column=c).value)
        if not etiqueta:
            continue
        for prefijo, campo in _MAPA_COLUMNAS:
            if etiqueta.startswith(prefijo) and campo not in columnas:
                columnas[campo] = c
                break
    faltan = {"factura", "glosa_inicial"} - set(columnas)
    if faltan:
        raise ValueError(f"Al acta le faltan columnas esperadas: {', '.join(sorted(faltan))}.")
    acta.columnas = columnas

    # ── Datos del encabezado del acta (NIT, razón social, periodo…) ──
    for r in range(1, fila_hdr):
        for c in range(1, min(30, ws.max_column) + 1):
            et = _norm(ws.cell(row=r, column=c).value)
            if not et:
                continue
            if et.startswith("NIT") and not acta.nit:
                acta.nit = _texto(_vecino_derecha(ws, r, c))
            elif et.startswith("RAZON SOCIAL") and not acta.razon_social:
                acta.razon_social = _texto(_vecino_derecha(ws, r, c))
            elif et.startswith("PERIODO") and not acta.periodo:
                acta.periodo = _texto(_vecino_derecha(ws, r, c))
            elif et.startswith("NUMERO ACTA") and not acta.numero_acta:
                acta.numero_acta = _texto(_vecino_derecha(ws, r, c))
            elif et.startswith("FECHA CONCILIACION") and acta.fecha_conciliacion is None:
                acta.fecha_conciliacion = _fecha_de(_vecino_derecha(ws, r, c))
            elif et.startswith("CANTIDAD FACTURAS") and acta.cantidad_facturas_declarada is None:
                v = _vecino_derecha(ws, r, c)
                try:
                    acta.cantidad_facturas_declarada = int(_dinero(v))
                except Exception:  # noqa: BLE001
                    acta.cantidad_facturas_ilegible = _texto(v) or repr(v)
                # `_dinero` devuelve 0 con un texto sin cifras («CUARENTA»), y con 0 el
                # cuadre no corría: también se dice (28-11-2026).
                if not acta.cantidad_facturas_declarada and not re.search(r"\d", _texto(v)):
                    acta.cantidad_facturas_ilegible = _texto(v)
            elif et.startswith("VALOR A CONCILIAR") and acta.valor_a_conciliar_declarado is None:
                acta.valor_a_conciliar_declarado = _dinero(_vecino_derecha(ws, r, c))

    # ── Las líneas, hasta la fila TOTAL o hasta que se acaben ──
    col_item = columnas.get("item", 0)
    col_factura = columnas["factura"]
    # La marca TOTAL puede vivir en cualquier columna de la izquierda de la
    # tabla (en el acta real está en la de código de glosa).
    cols_marca = sorted(set(range(1, 13)) | set(columnas.values()))
    for r in range(fila_hdr + 1, ws.max_row + 1):
        marcas = {_norm(ws.cell(row=r, column=c).value) for c in cols_marca}
        factura = _texto(ws.cell(row=r, column=col_factura).value)
        # La fila TOTAL no trae factura. Un renglón de glosa cuyo motivo o
        # texto empieza por «TOTAL» («TOTAL FACTURADO NO CORRESPONDE…») sí la
        # trae, y no corta la lectura: antes, el PDF perdía lo que seguía.
        es_total = not factura or _norm(factura).startswith("TOTAL")
        if es_total and any(m.startswith("TOTAL") for m in marcas if m):
            acta.fila_total = r
            for campo in _CAMPOS_DINERO:
                if campo in columnas:
                    acta.total_excel[campo] = _dinero(ws.cell(row=r, column=columnas[campo]).value)
            break
        item = _texto(ws.cell(row=r, column=col_item).value) if col_item else ""
        # Una línea del acta tiene factura, o al menos un ITEM numérico;
        # los textos sueltos de cierre no son líneas de glosa.
        if not factura and not re.fullmatch(r"\d+", item or ""):
            continue
        linea = LineaActa(fila_excel=r)
        for campo, c in columnas.items():
            crudo = ws.cell(row=r, column=c).value
            if campo in _CAMPOS_DINERO:
                if crudo is None:
                    crudo = formula_de(ws.cell(row=r, column=c).coordinate)
                setattr(linea, campo, _dinero(crudo))
            else:
                setattr(linea, campo, _texto(crudo))
        # Celdas combinadas: cuando la factura agrupa varias glosas, el
        # número solo está en la primera fila del grupo. Se hereda.
        if not linea.factura and acta.lineas:
            linea.factura = acta.lineas[-1].factura
        acta.lineas.append(linea)

    # ── Observaciones y firmas al pie (haya o no fila TOTAL) ──
    fin_tabla = acta.fila_total or (acta.lineas[-1].fila_excel if acta.lineas else fila_hdr)
    # Las firmas van de a dos, lado a lado: el CARGO y el CORREO son de la
    # firma cuyo NOMBRE está en la MISMA columna, más arriba. Antes se
    # tomaba la última leída, y el cargo de la izquierda quedaba en la
    # firma de la derecha.
    firmas: list[tuple[int, int, dict[str, str]]] = []

    def firma_de(col: int) -> Optional[dict[str, str]]:
        return next((f for _, c, f in reversed(firmas) if c == col), None)

    for r in range(fin_tabla + 1, ws.max_row + 1):
        for c in range(1, min(30, ws.max_column) + 1):
            v = ws.cell(row=r, column=c).value
            if v is None or not str(v).strip():
                continue
            et = _norm(v)
            if et.startswith("NOMBRE"):
                firma = {"nombre": _texto(_vecino_derecha(ws, r, c))}
                # Encima de cada firma va la entidad por la que firma (el
                # hospital o la EPS): el PDF la pone bajo la línea.
                encima = _texto(_valor_de_la_celda(ws, r - 1, c)) if r > 1 else ""
                if encima and not _es_etiqueta(encima):
                    firma["entidad"] = encima
                firmas.append((r, c, firma))
            elif et.startswith(("CARGO", "CORREO")):
                firma = firma_de(c)
                if firma is not None:
                    clave = "cargo" if et.startswith("CARGO") else "correo"
                    firma[clave] = _texto(_vecino_derecha(ws, r, c))
            elif et.startswith(("ESTA ACTA", "EN CONCILIACION")):
                texto = _texto(v)
                if len(texto) > 20:
                    acta.observaciones.append(texto)
    acta.firmas = [f for _, _, f in firmas if f.get("nombre")]

    return acta


# ─── Revisión: los hallazgos que hoy se buscan a ojo ─────────────────────


# Quien acepta en la frase de la mesa es «ESE HUS» (MC-01). El 19-10-2026 se
# cambió a «EPS» o «ASEGURADORA» y Yesid lo corrigió ese mismo día («DEBE SER
# FIJO»): las actas que salieron en ese rato se siguen revisando igual.
_FRASE_ACEPTA = (
    "EN CONCILIACION ESE HUS ACEPTA",
    "EN CONCILIACION EPS ACEPTA",
    "EN CONCILIACION ASEGURADORA ACEPTA",
)
_FRASE_NO_ACEPTA = (
    "EN CONCILIACION SE RATIFICA GLOSA",
    "EN CONCILIACION EPS LEVANTA GLOSA",
    "EN CONCILIACION ASEGURADORA LEVANTA GLOSA",
    "EN CONCILIACION SE REFACTURA",
)
# Solo refacturar no es decidir el renglón (19-10-2026, MC-13).
_SOLO_REFACTURA = re.compile(r"^EN CONCILIACION SE REFACTURA POR (?:EL )?VALOR DE \$ ?[\d.,]+\.?$")


def _acepta_sin_concepto(texto: str) -> bool:
    """La frase que arma la mesa («EN CONCILIACION EPS ACEPTA GLOSA…»)
    sin la parte «POR CONCEPTO DE»."""
    plano = _norm(texto).replace("Ó", "O")
    return plano.startswith(_FRASE_ACEPTA) and "POR CONCEPTO DE" not in plano


def _frase_contradice(texto: str, acepta: float) -> bool:
    """La frase de la mesa dice que el hospital no acepta nada («SE RATIFICA»,
    «EPS LEVANTA GLOSA», «ASEGURADORA LEVANTA GLOSA») y el renglón acepta
    algo, o al revés."""
    plano = _norm(texto).replace("Ó", "O")
    no_acepta = plano.startswith(_FRASE_NO_ACEPTA)
    si_acepta = plano.startswith(_FRASE_ACEPTA)
    return (no_acepta and acepta > _TOL) or (si_acepta and acepta <= _TOL)


def revisar(acta: Acta) -> dict[str, Any]:
    """Cuadra el acta y devuelve el resumen con hallazgos concretos.

    Un hallazgo señala fila y factura: «la fila 87 reparte $200.000 más de
    lo glosado» se corrige en un minuto; «el acta no cuadra» se corrige en
    una tarde.
    """
    hallazgos: list[dict[str, Any]] = []

    def h(linea: Optional[LineaActa], problema: str, detalle: str = "") -> None:
        hallazgos.append(
            {
                "fila_excel": linea.fila_excel if linea else None,
                "factura": linea.factura if linea else "",
                "problema": problema,
                "detalle": detalle,
            }
        )

    tot = {c: 0.0 for c in _CAMPOS_DINERO}
    por_conciliar = 0.0
    # Lo que la fórmula del modelo 2026 muestra ratificado en renglones que
    # nadie decidió: en el resumen va como pendiente, no como ratificado.
    ratificado_sin_decidir = 0.0
    # Los renglones que nadie decidió, con lo que entró a la mesa. La pantalla
    # los dice aparte: el acta los firma como ratificados (prueba del 10-11-2026,
    # el acta 999 decía «lista para firmar» con $ 48.000 sin decidir).
    sin_decidir: list[dict[str, Any]] = []
    facturas: dict[str, float] = {}
    valor_por_factura: dict[str, float] = {}
    conciliadas = pendientes = 0

    for ln in acta.lineas:
        for campo in _CAMPOS_DINERO:
            tot[campo] += getattr(ln, campo)
        por_conciliar += ln.por_conciliar
        facturas.setdefault(ln.factura, 0.0)
        facturas[ln.factura] += ln.glosa_inicial
        # El valor de la factura viene repetido en cada una de sus glosas:
        # para el total se cuenta UNA vez por factura, como hace el acta.
        valor_por_factura[ln.factura] = max(
            valor_por_factura.get(ln.factura, 0.0), ln.valor_factura
        )

        if min(ln.acepta_ips, ln.levanta_entidad, ln.ratificado, ln.glosa_inicial) < 0:
            h(ln, "valor negativo", "ningún valor del acta puede ser negativo")
        # Lo que entra a la mesa: la glosa menos lo aceptado en trámite. En
        # las actas sin esa columna, es la glosa entera.
        base = ln.por_conciliar
        en_tramite = (
            f" (la glosa de ${ln.glosa_inicial:,.0f} menos ${ln.valor_aceptado_tramite:,.0f} "
            "aceptados en trámite)"
            if ln.valor_aceptado_tramite > _TOL
            else ""
        )
        if ln.repartido > base + _TOL:
            h(
                ln,
                "reparte más de lo glosado",
                f"acepta+levanta+ratifica=${ln.repartido:,.0f} y "
                + (
                    f"lo que entró a la mesa es ${base:,.0f}{en_tramite}"
                    if en_tramite
                    else f"la glosa inicial es ${ln.glosa_inicial:,.0f}"
                ),
            )
        # El área usa dos convenciones válidas para la columna de pendiente:
        # lo que ENTRÓ a mesa (= glosa − aceptado en trámite) o lo que QUEDÓ
        # después (= eso − repartido). Solo es hallazgo si no es ninguna.
        pendiente_calc = max(base - ln.repartido, 0.0)
        if abs(ln.pendiente - pendiente_calc) > _TOL and abs(ln.pendiente - base) > _TOL:
            h(
                ln,
                "el pendiente no cuadra",
                f"dice ${ln.pendiente:,.0f}; lo que entró a la mesa fue ${base:,.0f}"
                f"{en_tramite} y tras la mesa quedaría ${pendiente_calc:,.0f}",
            )
        if ln.sin_decidir:
            pendientes += 1
            ratificado_sin_decidir += ln.ratificado
            if ln.por_conciliar > _TOL:
                sin_decidir.append(
                    {
                        "fila_excel": ln.fila_excel,
                        "factura": ln.factura,
                        "cod_glosa": ln.cod_glosa,
                        "valor": round(ln.por_conciliar, 2),
                        "sale_ratificado": round(ln.ratificado, 2),
                    }
                )
            continue
        if ln.repartido > _TOL and not ln.texto_conciliacion.strip():
            h(ln, "conciliada sin texto", "tiene valores de mesa pero no dice qué se acordó")
        elif _frase_contradice(ln.texto_conciliacion, ln.acepta_ips):
            # Un acta que se cambió en Excel: la frase de la mesa quedó con
            # los valores de antes (13-10-2026).
            h(
                ln,
                "la frase no cuadra con los valores",
                f"la frase dice otra cosa de lo que acepta la IPS (${ln.acepta_ips:,.0f})",
            )
        elif ln.acepta_ips > _TOL and _acepta_sin_concepto(ln.texto_conciliacion):
            # Desde el 13-10-2026 la mesa arma la frase sola: un renglón
            # aceptado sin concepto ya no queda vacío, pero tampoco dice por qué.
            h(ln, "aceptada sin concepto", "la frase dice cuánto se acepta pero no por qué")
        if ln.repartido > _TOL:
            conciliadas += 1
        else:
            pendientes += 1

    # El valor de la factura se cuenta una vez por factura, como hace el acta.
    tot["valor_factura"] = sum(valor_por_factura.values())

    # Cuadre contra lo que el acta declara de sí misma
    if acta.cantidad_facturas_ilegible:
        h(
            None,
            "la cantidad de facturas no se dejó leer",
            f"el encabezado dice «{acta.cantidad_facturas_ilegible}», que no es un número: no se "
            f"pudo comparar con las {len(facturas)} facturas distintas de las líneas",
        )
    if acta.cantidad_facturas_declarada and acta.cantidad_facturas_declarada != len(facturas):
        h(
            None,
            "la cantidad de facturas no cuadra",
            f"el encabezado declara {acta.cantidad_facturas_declarada} y las líneas "
            f"suman {len(facturas)} facturas distintas",
        )
    # «VALOR A CONCILIAR» es lo que entra a la mesa: en el modelo 2026, la
    # suma de la columna PENDIENTE POR CONCILIAR (M9 = M13).
    if (
        acta.valor_a_conciliar_declarado
        and abs(acta.valor_a_conciliar_declarado - por_conciliar) > _TOL
    ):
        h(
            None,
            "el valor a conciliar no cuadra",
            f"el encabezado declara ${acta.valor_a_conciliar_declarado:,.0f} y las líneas "
            f"suman ${por_conciliar:,.0f}",
        )
    for campo, declarado in acta.total_excel.items():
        if declarado and abs(declarado - tot[campo]) > _TOL:
            h(
                None,
                f"la fila TOTAL no cuadra en {campo}",
                f"dice ${declarado:,.0f} y las líneas suman ${tot[campo]:,.0f}",
            )

    return {
        "facturas": len(facturas),
        "lineas": len(acta.lineas),
        "lineas_conciliadas": conciliadas,
        "lineas_pendientes": pendientes,
        "glosado": tot["glosa_inicial"],
        "acepta_ips": tot["acepta_ips"],
        "levanta_entidad": tot["levanta_entidad"],
        "ratificado": tot["ratificado"] - ratificado_sin_decidir,
        "ratificado_sin_decidir": ratificado_sin_decidir,
        "aceptado_en_tramite": tot["valor_aceptado_tramite"],
        "por_conciliar": round(por_conciliar, 2),
        "valor_refacturar": tot["valor_refacturar"],
        "pendiente_calculado": max(
            por_conciliar
            - tot["acepta_ips"]
            - tot["levanta_entidad"]
            - (tot["ratificado"] - ratificado_sin_decidir),
            0.0,
        ),
        "hallazgos": hallazgos,
        # «Lista para firmar» quiere decir que el acta CUADRA. Lo que sigue
        # sin decidir se dice aparte, con lo que el acta muestra de verdad.
        "lista_para_firmar": not hallazgos,
        "lineas_sin_decidir": len(sin_decidir),
        "valor_sin_decidir": round(sum(x["valor"] for x in sin_decidir), 2),
        "ratificado_en_el_acta": round(tot["ratificado"], 2),
        "sin_decidir": sin_decidir,
    }


def lista_para_firmar_en_palabras(resumen: dict[str, Any]) -> str:
    """«¿Lista para firmar?» en la hoja REVISION. Con renglones sin decidir
    no dice «SÍ» a secas: las cifras cuadran, pero el acta los firma como
    ratificados (prueba del 10-11-2026)."""
    if not resumen["lista_para_firmar"]:
        return "NO: tiene hallazgos"
    n = resumen["lineas_sin_decidir"]
    if not n:
        return "SÍ"
    lineas = "1 LÍNEA SIN DECIDIR" if n == 1 else f"{n} LÍNEAS SIN DECIDIR"
    if resumen["ratificado_sin_decidir"] > _TOL:
        sale = "SALE COMO RATIFICADA" if n == 1 else "SALEN COMO RATIFICADAS"
        return f"LAS CIFRAS CUADRAN, PERO HAY {lineas}: EN EL ACTA {sale}"
    return f"LAS CIFRAS CUADRAN, PERO HAY {lineas}"


def cabecera_sin_decidir(resumen: dict[str, Any]) -> str:
    """Lo que sigue sin decidir, para la cabecera `X-Sin-Decidir` de las
    descargas: la pantalla lo avisa igual que en «Revisar cuadre»."""
    return json.dumps(
        {
            "lineas_sin_decidir": resumen["lineas_sin_decidir"],
            "valor_sin_decidir": resumen["valor_sin_decidir"],
            "ratificado_sin_decidir": round(resumen["ratificado_sin_decidir"], 2),
            "ratificado_en_el_acta": resumen["ratificado_en_el_acta"],
        }
    )


# ─── Que Excel no tenga nada que «reparar» ───────────────────────────────


def sin_selecciones_huerfanas(wb) -> None:
    """Quita las selecciones que apuntan a un panel que ya no existe.

    CASO REAL (06-10-2026). Yesid, con ACTA_SINAC_10_OPTIMIZADA.xlsx:
    «siempre que descargo me sale eso de arreglar». Excel decía «Hemos
    encontrado un problema con contenido… ¿Desea que intentemos recuperar
    el máximo de contenido posible?». La causa: el acta quitaba los paneles
    inmovilizados del modelo con `ws.freeze_panes = None`, y openpyxl borra
    el panel pero deja la selección diciendo `pane="bottomLeft"`: una
    selección en un panel que no existe, que Excel no acepta sin reparar.
    Pasaba en TODA acta descargada desde el 06-10 (#874).

    Se revisan todas las hojas del libro, también las que vienen de un
    Excel subido por el auditor.
    """
    from openpyxl.worksheet.views import Selection

    for ws in wb.worksheets:
        vista = ws.sheet_view
        panel = vista.pane
        validos: set[str] = set()
        if panel is not None:
            if panel.xSplit and panel.ySplit:
                validos = {"topRight", "bottomLeft", "bottomRight"}
            elif panel.ySplit:
                validos = {"bottomLeft"}
            elif panel.xSplit:
                validos = {"topRight"}
        quedan = [s for s in vista.selection if s.pane in (None, "topLeft") or s.pane in validos]
        vista.selection = quedan or [Selection(activeCell="A1", sqref="A1")]


# ─── Optimización: lo que se agrega al libro, sin tocar lo escrito ───────


def _columna_libre_junto_a_la_tabla(ws, acta: Acta) -> int:
    """La primera columna libre a la derecha de la tabla, encabezado y
    renglones vacíos, para que el resultado se vea y salga al imprimir.

    Antes iba al final de la hoja: en el acta que arma el motor —que tiene
    columnas de apoyo hasta la AL— quedaba en la BQ, 45 columnas a la
    derecha de la tabla (visto el 06-10-2026 con la mesa de S.O.S.).
    """
    filas = [ln.fila_excel for ln in acta.lineas]
    desde = max(acta.columnas.values()) + 1 if acta.columnas else 1
    for col in range(desde, ws.max_column + 1):
        if ws.cell(row=acta.fila_encabezado, column=col).value in (None, "") and all(
            ws.cell(row=f, column=col).value in (None, "") for f in filas
        ):
            return col
    return ws.max_column + 1


def optimizar(contenido: bytes, es_xlsm: bool = True) -> tuple[bytes, dict[str, Any]]:
    """Devuelve el mismo libro con tres agregados y el resumen de revisión.

    1. Columna «RESULTADO DE LA MESA (auto)» al final de la tabla.
    2. Hoja REVISION con los hallazgos, para corregir antes de firmar.
    3. Indicadores del DASHBOARD recalculados (si la hoja existe).

    Los valores y textos del auditor quedan intactos.
    """
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    acta = leer_acta(contenido)
    resumen = revisar(acta)

    wb = openpyxl.load_workbook(io.BytesIO(contenido), keep_vba=es_xlsm)
    ws = wb[acta.hoja]

    # 1) Columna de resultado por línea (se reutiliza si ya existe)
    titulo = "RESULTADO DE LA MESA (auto)"
    col_res = None
    for c in range(1, ws.max_column + 1):
        if _norm(ws.cell(row=acta.fila_encabezado, column=c).value) == _norm(titulo):
            col_res = c
            break
    if col_res is None:
        col_res = _columna_libre_junto_a_la_tabla(ws, acta)
    celda_hdr = ws.cell(row=acta.fila_encabezado, column=col_res, value=titulo)
    celda_hdr.font = Font(bold=True, size=9)
    celda_hdr.alignment = Alignment(wrap_text=True, vertical="center")
    colores = {
        "LEVANTADA TOTAL": "C6EFCE",
        "ACEPTADA POR LA IPS": "FFEB9C",
        "RATIFICADA TOTAL": "FFC7CE",
        "PARCIAL (queda pendiente)": "FFEB9C",
        "CONCILIADA": "C6EFCE",
        "PENDIENTE": "D9D9D9",
    }
    for ln in acta.lineas:
        celda = ws.cell(row=ln.fila_excel, column=col_res, value=ln.resultado)
        celda.alignment = Alignment(wrap_text=True, vertical="center")
        color = colores.get(ln.resultado)
        if color:
            celda.fill = PatternFill("solid", fgColor=color)
    # En los modelos del acta, la primera columna libre es la del margen
    # (X, de ancho 4): el resultado no se leía.
    from openpyxl.utils import get_column_letter

    letra_res = get_column_letter(col_res)
    if (ws.column_dimensions[letra_res].width or 0) < 26:
        ws.column_dimensions[letra_res].width = 26

    # 2) Hoja REVISION (se rehace en cada corrida)
    if "REVISION" in wb.sheetnames:
        del wb["REVISION"]
    rev = wb.create_sheet("REVISION")
    rev["A1"] = "REVISIÓN AUTOMÁTICA DEL ACTA"
    rev["A1"].font = Font(bold=True, size=12)
    filas_resumen = [
        ("Facturas en el acta", resumen["facturas"]),
        ("Líneas de glosa", resumen["lineas"]),
        ("Líneas con resultado de mesa", resumen["lineas_conciliadas"]),
        ("Líneas pendientes", resumen["lineas_pendientes"]),
        ("Valor glosado", resumen["glosado"]),
        ("Acepta la IPS", resumen["acepta_ips"]),
        ("Levanta la entidad", resumen["levanta_entidad"]),
        ("Ratificado", resumen["ratificado"]),
        ("Pendiente por conciliar", resumen["pendiente_calculado"]),
        (
            "De lo pendiente, lo que el acta muestra como ratificado "
            "(renglones sin decidir: la fórmula del modelo los da por ratificados)",
            resumen["ratificado_sin_decidir"],
        ),
        ("Líneas sin decidir", resumen["lineas_sin_decidir"]),
        ("Ratificado que muestra el acta", resumen["ratificado_en_el_acta"]),
        ("¿Lista para firmar?", lista_para_firmar_en_palabras(resumen)),
    ]
    for i, (et, v) in enumerate(filas_resumen, start=3):
        rev.cell(row=i, column=1, value=et).font = Font(bold=True)
        rev.cell(row=i, column=2, value=v)
    base = len(filas_resumen) + 4
    rev.cell(row=base, column=1, value="HALLAZGOS (corregir antes de firmar)").font = Font(
        bold=True
    )
    encabezados = ("Fila en la hoja ACTA", "Factura", "Problema", "Detalle")
    for j, et in enumerate(encabezados, start=1):
        c = rev.cell(row=base + 1, column=j, value=et)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="FDE9D9")
    if resumen["hallazgos"]:
        for i, hz in enumerate(resumen["hallazgos"], start=base + 2):
            rev.cell(row=i, column=1, value=hz["fila_excel"])
            rev.cell(row=i, column=2, value=hz["factura"])
            rev.cell(row=i, column=3, value=hz["problema"])
            rev.cell(row=i, column=4, value=hz["detalle"])
    else:
        rev.cell(
            row=base + 2,
            column=1,
            value="Ninguno: las cifras cuadran."
            if resumen["sin_decidir"]
            else "Ninguno: el acta cuadra completa.",
        )
    # Lo que nadie decidió, renglón por renglón: el acta lo firma ratificado.
    if resumen["sin_decidir"]:
        fila = base + 3 + max(len(resumen["hallazgos"]), 1)
        rev.cell(
            row=fila,
            column=1,
            value="LÍNEAS SIN DECIDIR (en el acta salen como ratificadas: decídalas antes de firmar)",
        ).font = Font(bold=True)
        for j, et in enumerate(
            ("Fila en la hoja ACTA", "Factura", "Código de glosa", "Por conciliar"), start=1
        ):
            c = rev.cell(row=fila + 1, column=j, value=et)
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="FFF2CC")
        for i, x in enumerate(resumen["sin_decidir"], start=fila + 2):
            rev.cell(row=i, column=1, value=x["fila_excel"])
            rev.cell(row=i, column=2, value=x["factura"])
            rev.cell(row=i, column=3, value=x["cod_glosa"])
            rev.cell(row=i, column=4, value=x["valor"])
    rev.column_dimensions["A"].width = 24
    rev.column_dimensions["B"].width = 18
    rev.column_dimensions["C"].width = 34
    rev.column_dimensions["D"].width = 70

    # 3) DASHBOARD: solo los indicadores que sabemos recalcular
    if "DASHBOARD" in wb.sheetnames:
        dash = wb["DASHBOARD"]
        actualizables = {
            "LEVANTADO": resumen["levanta_entidad"],
            "RATIFICADO": resumen["ratificado"],
            "PENDIENTE POR CONCILIAR": resumen["pendiente_calculado"],
        }
        for r in range(1, min(60, dash.max_row) + 1):
            for c in range(1, min(8, dash.max_column) + 1):
                et = _norm(dash.cell(row=r, column=c).value)
                if not et:
                    continue
                for clave, valor in actualizables.items():
                    if clave in et:
                        vecino_col = None
                        for c2 in range(c + 1, min(c + 8, dash.max_column) + 1):
                            if dash.cell(row=r, column=c2).value is not None:
                                vecino_col = c2
                                break
                        if vecino_col:
                            dash.cell(row=r, column=vecino_col, value=valor)
                        break

    sin_selecciones_huerfanas(wb)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue(), resumen


# El acta para firmar sale en PDF, con la cara del acta N° 868: ver
# `app/services/acta_conciliacion_pdf.py` (06-10-2026). Hasta ese día era
# una página web que se imprimía con Ctrl+P (`html_acta`).
