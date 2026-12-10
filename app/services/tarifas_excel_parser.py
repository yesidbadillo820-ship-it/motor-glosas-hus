"""Parser de Excel de tarifas contratadas.

Soporta múltiples formatos:
  - Famisanar 3 hojas (Anexo 3 / 3.1 / 3.2)
  - Dispensario (hoja plana con CUPS + PRECIO DE REFERENCIA)
  - Otros formatos genéricos con CUPS + valor fijo

Usa openpyxl en modo ``read_only`` + ``iter_rows()`` para manejar archivos
grandes sin timeouts ni OOM (Famisanar real ~5k–15k filas).

Exporta:
  parsear_excel_tarifas(bytes, filename) -> dict con:
    - eps, contrato, vigencia_desde, vigencia_hasta
    - filas: list[dict] {codigo_cups, descripcion, valor_pactado, modalidad,
      tipo_tarifa, factor_ajuste, observacion}
    - hojas_detectadas: list[str]
    - errores: list[str]
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta
from io import BytesIO
from typing import Any

from openpyxl import load_workbook

from app.core.logging_utils import logger
from app.utils.moneda import parse_valor_cop


# ─── Normalización ──────────────────────────────────────────────────────────


def _normalizar_texto(s: Any) -> str:
    """Quita tildes, pasa a mayúsculas, colapsa espacios."""
    if s is None:
        return ""
    t = str(s).strip()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).upper()


def _normalizar_valor(v: Any) -> float:
    """Parsea valores COP desde celda Excel (puede venir número o string).

    E01 — Principio N.º 1 (SINAC CORE primero): delega en el parser único del
    núcleo (`app.utils.moneda.parse_valor_cop`) en vez de mantener una copia.
    Esta función tenía la misma lógica escrita a mano y leía como CERO dos
    formatos que el auditor teclea a diario: el separador de miles con apóstrofo
    (`1'500.000`) y las cifras en palabras (`850 millones`). Una tarifa leída
    como cero se propaga a todo el dictamen.
    """
    return parse_valor_cop(v)


def _parsear_fecha(v: Any) -> datetime | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v
    s = str(v).strip()
    # Fix typo común "14//04/2027"
    s = re.sub(r"/+", "/", s)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except (
            ValueError
        ):  # adorno: se prueba el formato de fecha siguiente; si ninguno sirve, devuelve None
            continue
    return None


def _parsear_porcentaje(v: Any) -> float:
    """Parsea '-5%', '-15%', '+10%', 0.05 → -5.0, -15.0, 10.0, 5.0."""
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        f = float(v)
        if -1 < f < 1 and f != 0:
            return f * 100
        return f
    s = str(v).strip().replace("%", "").replace(" ", "").replace(",", ".")
    if not s:
        return 0.0
    try:
        f = float(s)
        if -1 < f < 1 and f != 0:
            return f * 100
        return f
    except ValueError:
        return 0.0


# ─── Helpers que operan sobre rows (lista de tuplas) ────────────────────────


def _celda(fila: tuple, idx: int | None) -> Any:
    if idx is None or idx < 0 or idx >= len(fila):
        return None
    return fila[idx]


def _indice_columna(headers: list[str], *candidatos: str) -> int | None:
    """Busca el índice del primer header que coincida con algún candidato.

    Tres pasadas:
      1. Match exacto normalizado (ej. header "CUPS" == candidato "CUPS").
      2. Candidato aparece como palabra/frase completa dentro del header
         (ej. header "APLICA IVA (SI-NO)" contiene candidato "APLICA IVA").
         Solo aplica para candidatos de ≥6 caracteres, para evitar que
         "CUPS" (4 chars) coincida con "DESCRIPCION CUPS".
      3. Ronda 46: match por prefijo de palabra clave — si el candidato es
         uno de los típicos ('VALOR', 'TARIFA', 'PRECIO', 'CUPS'), aceptar
         cualquier header que **empiece** con esa palabra + espacio + algo
         (ej. candidato 'VALOR' matchea header 'VALOR 2025', 'VALOR PACTADO').
    """
    cands_norm = [_normalizar_texto(c) for c in candidatos if c]
    # Pasada 1: match exacto
    for i, h in enumerate(headers):
        if h and h in cands_norm:
            return i
    # Pasada 2: candidato como subcadena con frontera (solo candidatos largos)
    for cand in cands_norm:
        if len(cand) < 6:
            continue
        pat = re.compile(r"(?:^|\s|/|-)" + re.escape(cand) + r"(?:$|\s|/|-|\()")
        for i, h in enumerate(headers):
            if h and pat.search(h):
                return i
    # Pasada 3 (Ronda 46): match por prefijo para palabras típicas cortas.
    # Solo para candidatos cortos específicos que pueden venir con sufijos
    # como año, modalidad, etc. Ej: candidato 'VALOR' → matchea 'VALOR 2025'.
    PREFIJOS_ACEPTABLES = {"VALOR", "TARIFA", "PRECIO", "CUPS"}
    for cand in cands_norm:
        if cand not in PREFIJOS_ACEPTABLES:
            continue
        pat = re.compile(r"^" + re.escape(cand) + r"\s+\S")
        for i, h in enumerate(headers):
            if h and pat.match(h):
                return i
    return None


# ─── Detección de hojas ─────────────────────────────────────────────────────


def _tipo_hoja(headers_normalizados: list[str]) -> str | None:
    """Devuelve 'ANEXO3' | 'ANEXO31' | 'ANEXO32' | 'FOMAG_TARIFARIO' |
    'FOMAG_PAQUETES' | 'SIMPLE_FIJO'.

    Los formatos específicos se evalúan primero para evitar que un Excel
    tipo Famisanar caiga en el fallback SIMPLE_FIJO.
    """
    hset = {h for h in headers_normalizados if h}
    hunion = " ".join(hset)
    cups_like = any("CUPS" in h for h in hset)
    # 24-08-2026 — los anexos de medicamentos e insumos del Dispensario
    # (contrato 440) titulan el código «CODIGO CUM» o «CODIGO» a secas
    # (CUM, FMQ, QX…): sin esto, las 8 hojas se saltaban en silencio.
    # Va DESPUÉS de los formatos específicos: solo alcanza el fallback.
    codigo_like = "CODIGO CUM" in hset or "CODIGO" in hset

    # FOMAG (tarifario y excluidos comparten estructura) — distintivo:
    # "PROPUESTA IPS" + "OBSERVACION FOMAG" + "CUPS RESOL 2641"
    if "PROPUESTA IPS" in hset and "OBSERVACION FOMAG" in hset:
        return "FOMAG_TARIFARIO"
    # FOMAG paquetes — "VALOR PROPUESTO" + "CODIGO" institucional + "CUPS"
    if "VALOR PROPUESTO" in hset and "CODIGO" in hset and cups_like:
        return "FOMAG_PAQUETES"

    # 3.1 medicamentos — CODIGO DCI + CUM/IUM (muy distintivo)
    if {"CODIGO DCI", "DESCRIPCION DCI"} & hset and "CUM/IUM" in hset:
        return "ANEXO31"
    # 3.2 suministros — TARIFA FINAL + MAPIISS, o CODIGO DEL PRESTADOR + DESCRIPCION DEL PRESTADOR
    if "TARIFA FINAL" in hunion and "MAPIISS" in hset:
        return "ANEXO32"
    if "CODIGO DEL PRESTADOR" in hset and "DESCRIPCION DEL PRESTADOR" in hset:
        return "ANEXO32"
    # Anexo 3 servicios — CUPS + TIPO TARIFA + HOSPITALARIO/AMBULATORIO/URGENCIA
    if cups_like and "TIPO TARIFA" in hset and ("HOSPITALARIO" in hset or "AMBULATORIO" in hset):
        return "ANEXO3"
    # Fallback plano: hoja simple con CUPS + algún campo de valor fijo.
    # Cubre Dispensario (PRECIO DE REFERENCIA), Nueva EPS, Sanitas simple,
    # Compensar, y cualquier catálogo plano genérico.
    value_keywords = (
        "PRECIO DE REFERENCIA",
        "TARIFA UNITARIA",
        "VALOR PACTADO",
        "VALOR UNITARIO",
        "PRECIO UNITARIO",
        # 06-08-2026 — hoja UVB de la propuesta 2026 de FAMISANAR: el valor
        # que se pacta viene en "PROPUESTA FINAL" (el UVB del año menos el
        # 5% del contrato). Sin esta palabra la hoja no se reconocía.
        "PROPUESTA FINAL",
        # 24-08-2026 — anexos de medicamentos del Dispensario y la hoja
        # TARIFAS PROPIAS de su propuesta (el valor viene en OFERTA).
        "PRECIO DE VENTA",
        "OFERTA",
        # 09-12-2026 (P-211): las hojas de 2022 a 2025 de «RESOLUCIONES CONSOLIDADAS
        # HUS» titulan el valor «VALOR RESOLUCIÓN»; sin esto se perdían 1.249 renglones.
        "VALOR RESOLUCION",
    )
    has_value = any(k in hunion for k in value_keywords)
    if not has_value:
        # Match exacto simple
        has_value = any(h in {"VALOR", "PRECIO", "TARIFA"} for h in hset)
    if not has_value:
        # Match por prefijo — "VALOR 2025", "TARIFA 2025", "VALOR 2026", etc.
        # (Ronda 46: soporte para tarifarios DMBUG y similares con año en header)
        _AGNOS_PATRON = re.compile(r"^(VALOR|TARIFA|PRECIO)\s*(\d{4})?\s*$")
        has_value = any(_AGNOS_PATRON.match(h) for h in hset if h)
    if (cups_like or codigo_like) and has_value:
        return "SIMPLE_FIJO"
    return None


# Columna de plata: "TARIFA 2026", "VALOR UVB 2026", "PROPUESTA FINAL",
# "PRECIO UNITARIO". Sirve para reconocer una tabla de tarifas cuando el
# encabezado no usa ninguna de las palabras clave conocidas.
_COLUMNA_DE_VALOR = re.compile(
    r"(?:^|\|\s*)(?:VALOR|TARIFA|PRECIO|PROPUESTA)\b[^|]*(?:$|\s*\|)", re.IGNORECASE
)
# Columna de código: "CUPS", "CUPS 2341/25", "CODIGO IPS", o el encabezado
# que nombra la resolución que define esos códigos ("Res 2706/25"), que es
# como viene la hoja AMBULATORIO de la propuesta 2026 de FAMISANAR.
_COLUMNA_DE_CODIGO = re.compile(
    r"^(?:CUPS|CODIGO|C[ÓO]DIGO|RES\.?\s*\d|RESOLUCION\s*\d)", re.IGNORECASE
)


def _buscar_fila_encabezado(rows: list[tuple]) -> tuple[int, list[str]] | tuple[None, None]:
    """Escanea las primeras 200 filas buscando la fila de encabezados.

    Famisanar Anexo 3 tiene ~50 filas de metadata (directorio, sedes,
    agrupadores RIAS, agrupadores servicios) antes del encabezado real
    de la tabla CUPS. Además, la fila de encabezados tiene que contener
    palabras clave SUFICIENTES (≥2) para evitar falsos positivos de
    tablas auxiliares como AGRUPADORES (que tiene COD + DESCRIPCION).
    """
    keywords_fuertes = [
        "CUPS",
        "MAPIISS",
        "TIPO TARIFA",
        "CODIGO DEL PRESTADOR",
        "CODIGO DCI",
        "CUM/IUM",
        "DESCRIPCION DEL PRESTADOR",
        "PRECIO DE REFERENCIA",
        "TARIFA UNITARIA",
        "TARIFA FINAL",
        # FOMAG: cabecera de ANEXO TARIFARIO / EXCLUIDOS / *_AMBULATORIOS
        "PROPUESTA IPS",
        "OBSERVACION FOMAG",
        # FOMAG paquetes
        "VALOR PROPUESTO",
        # 06-08-2026: propuesta 2026 de FAMISANAR. La hoja UVB trae el valor
        # que de verdad se pacta en "PROPUESTA FINAL"; sin esta palabra la
        # hoja no se reconocía y se perdían 4.586 tarifas.
        "PROPUESTA FINAL",
        # 24-08-2026: anexos de medicamentos e insumos del Dispensario
        # (contrato 440) y la hoja TARIFAS PROPIAS de su propuesta.
        "PRECIO DE VENTA",
        "CODIGO CUM",
        "OFERTA",
    ]
    limite = min(200, len(rows))
    for idx, fila in enumerate(rows[:limite]):
        no_vacios = [c for c in fila if c is not None and str(c).strip()]
        # 24-08-2026 — era < 4, y los anexos 05/06 del Dispensario traen
        # encabezados de TRES columnas (CODIGO | NOMBRE | PRECIO DE VENTA):
        # 2.000 dispositivos médicos se saltaban en silencio. Tres celdas
        # con dos palabras fuertes siguen siendo una tabla de tarifas.
        if len(no_vacios) < 3:
            continue
        fila_norm = [_normalizar_texto(c) for c in fila]
        matches = sum(1 for celda in fila_norm if any(kw in celda for kw in keywords_fuertes))
        # 06-08-2026 — hojas ORTESIS Y PROTESIS y AMBULATORIO de la propuesta
        # 2026 de FAMISANAR: encabezados cortos ("CUPS | DESCRIPCIÓN | CÓDIGO
        # | DESCRIPCIÓN | TARIFA 2026") con UNA sola palabra fuerte, así que
        # no llegaban a dos y la hoja entera se descartaba en silencio —452
        # tarifas—. Un encabezado con columna de código Y columna de valor es
        # una tabla de tarifas, aunque solo tenga una palabra de la lista.
        if matches < 2 and _COLUMNA_DE_VALOR.search(" | ".join(fila_norm)):
            if any(_COLUMNA_DE_CODIGO.match(c) for c in fila_norm if c):
                matches += 1
        if matches >= 2:
            return idx, fila_norm
    return None, None


def _extraer_metadata(rows: list[tuple]) -> dict:
    """Extrae eps, contrato, vigencia desde las primeras 50 filas."""
    meta = {"eps": None, "contrato": None, "vigencia_desde": None, "vigencia_hasta": None}
    labels_ruido = {
        "CORREO:",
        "CEDULA:",
        "CEDULA",
        "TELEFONO:",
        "TELEFONO",
        "CORREO",
        "HORARIO DE ATENCION",
        "CORREO ELECTRONICO",
    }
    for fila in rows[:50]:
        for col_idx, celda in enumerate(fila):
            if not celda:
                continue
            etiqueta = _normalizar_texto(celda)

            def valor_derecha(offset_min: int = 1) -> Any:
                fin = min(len(fila), col_idx + offset_min + 14)
                for c in range(col_idx + offset_min, fin):
                    v = fila[c]
                    if (
                        v is not None
                        and str(v).strip()
                        and _normalizar_texto(v) not in labels_ruido
                    ):
                        return v
                return None

            if not meta["eps"] and "NOMBRE DE LA EPS" in etiqueta:
                v = valor_derecha()
                if v:
                    meta["eps"] = str(v).strip()
            elif not meta["contrato"] and (
                "NUMERO DE CONTRATO" in etiqueta or "NÚMERO DE CONTRATO" in etiqueta
            ):
                v = valor_derecha()
                if v and _normalizar_texto(v) not in ("N/A", "NA", "-"):
                    meta["contrato"] = str(v).strip()
            elif "INICIO DE CONTRATO" in etiqueta or (
                "VIGENCIA" in etiqueta and "INICIO" in etiqueta
            ):
                v = valor_derecha()
                f = _parsear_fecha(v)
                if f and not meta["vigencia_desde"]:
                    meta["vigencia_desde"] = f
            elif "FINAL" in etiqueta and ("VIGENCIA" in etiqueta or "CONTRATO" in etiqueta):
                v = valor_derecha()
                f = _parsear_fecha(v)
                if f and not meta["vigencia_hasta"]:
                    meta["vigencia_hasta"] = f
    return meta


# ─── Parsers por tipo de hoja ───────────────────────────────────────────────


def _parsear_anexo3(rows: list[tuple], hdr_idx: int, headers: list[str]) -> list[dict]:
    """Anexo 3 — Servicios CUPS con fórmula SOAT ± %."""
    idx_cups = _indice_columna(headers, "CUPS / CUMS / MIPRES", "CUPS/CUMS/MIPRES", "CUPS")
    idx_desc_cups = _indice_columna(headers, "DESCRIPCION CUPS / CUMS / MIPRES", "DESCRIPCION CUPS")
    idx_desc_propio = _indice_columna(headers, "DESCRIPCION CODIGO PROPIO")
    idx_desc_reps = _indice_columna(headers, "DESCRIPCION REPS")
    idx_desc = _indice_columna(headers, "DESCRIPCION", "DESCRIPCIÓN")
    idx_tipo = _indice_columna(headers, "TIPO TARIFA")
    idx_hosp = _indice_columna(headers, "HOSPITALARIO")
    idx_amb = _indice_columna(headers, "AMBULATORIO")
    idx_urg = _indice_columna(headers, "URGENCIA")
    idx_obs = _indice_columna(headers, "OBSERVACION", "OBSERVACIÓN")

    if idx_cups is None:
        return []

    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cups_raw = _celda(fila, idx_cups)
        if not cups_raw:
            continue
        cups = str(cups_raw).strip()
        # Filtro estricto: CUPS reales tienen letras/dígitos y ≤30 chars.
        # Filas de cierre como "SE SUSCRIBE EL PRESENTE ANEXO..." caen acá.
        if not _es_codigo_cups_valido(cups):
            continue
        desc = _primera_desc_no_vacia(fila, idx_desc_cups, idx_desc_propio, idx_desc_reps, idx_desc)
        tipo = _limpiar_descripcion(str(_celda(fila, idx_tipo) or ""))
        tipo_norm = _normalizar_texto(tipo)
        # Distinguir contrato SOAT (porcentajes) vs PROPIAS (valores absolutos).
        # Familia SOAT: "SOAT UVB VIGENTE", "SOAT UVB", "SOAT ISS", "SOAT"
        # Familia absoluta: "PROPIAS", "PROPIA", "MANUAL HUS", "NEGOCIADA", "TARIFA PLENA"
        es_soat = "SOAT" in tipo_norm or "UVB" in tipo_norm or "ISS" in tipo_norm
        if es_soat:
            # Los cols HOSP/AMB/URG son PORCENTAJES (-5%, +10%, 0%)
            factor = 0.0
            for idx in (idx_hosp, idx_amb, idx_urg):
                if idx is None:
                    continue
                f = _parsear_porcentaje(_celda(fila, idx))
                if f != 0:
                    factor = f
                    break
            tipo_tarifa = "SOAT_PORCENTAJE"
            valor_pactado = 0.0
            factor_ajuste = factor
        else:
            # Los cols HOSP/AMB/URG son VALORES ABSOLUTOS en COP
            valor = 0.0
            for idx in (idx_hosp, idx_amb, idx_urg):
                if idx is None:
                    continue
                v = _normalizar_valor(_celda(fila, idx))
                if v > 0:
                    valor = v
                    break
            if valor <= 0:
                continue  # sin valor, fila inválida
            tipo_tarifa = "VALOR_FIJO"
            valor_pactado = round(valor, 2)
            factor_ajuste = 0.0
        obs = _limpiar_descripcion(str(_celda(fila, idx_obs) or ""))
        filas.append(
            {
                "codigo_cups": cups[:30],
                "codigo_ips": None,  # formato Famisanar no trae codigo_ips propio
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": valor_pactado,
                "modalidad": (tipo or "SOAT UVB VIGENTE")[:80],
                "tipo_tarifa": tipo_tarifa,
                "factor_ajuste": factor_ajuste,
                "observacion": obs[:300] if obs else None,
            }
        )
    return filas


_PALABRAS_DE_CIERRE = frozenset(
    {
        "TOTAL",
        "TOTALES",
        "SUBTOTAL",
        "SUBTOTALES",
        "SUMA",
        "GRANTOTAL",
        "TOTALGENERAL",
        "PROMEDIO",
        "OBSERVACIONES",
        "OBSERVACION",
        "NOTA",
        "NOTAS",
    }
)


def _es_codigo_cups_valido(cups: str) -> bool:
    """True si el string parece un código CUPS/CUM/MAPIISS/MIPRES real.

    Reglas:
      - No vacío
      - ≤30 chars (límite BD, ya no cabe en VARCHAR(30))
      - Sin espacios internos (los reales son tokens como '890202', 'FMQ6296',
        '19914262-04'). Excluye filas de cierre tipo 'SE SUSCRIBE...'.
      - Tiene al menos 1 letra o dígito
    """
    if not cups or len(cups) > 30:
        return False
    if " " in cups.strip():
        return False
    if not re.search(r"[A-Za-z0-9]", cups):
        return False
    # 06-08-2026 — un renglón de cierre entraba como si fuera un CUPS y su
    # total quedaba cargado como tarifa. Lista cerrada y sin dígitos: ningún
    # código real del catálogo (890202, FMQ6296, AGMO102T) cae acá.
    if cups.strip().upper() in _PALABRAS_DE_CIERRE:
        return False
    return True


def _limpiar_descripcion(s: str) -> str:
    """Normaliza una descripción: vacía si es 'N/A', '-', 'NINGUNO' o similar."""
    if not s:
        return ""
    t = s.strip()
    if t.upper() in ("N/A", "NA", "-", "NINGUNO", "NONE", "#N/A"):
        return ""
    return t


def _primera_desc_no_vacia(fila: tuple, *indices: int | None) -> str:
    """Devuelve la primera descripción no-vacía entre los índices dados."""
    for idx in indices:
        if idx is None:
            continue
        v = _celda(fila, idx)
        d = _limpiar_descripcion(str(v) if v is not None else "")
        if d:
            return d
    return ""


def _parsear_anexo31(rows: list[tuple], hdr_idx: int, headers: list[str]) -> list[dict]:
    """Anexo 3.1 — Medicamentos, valor fijo."""
    idx_cod_prest = _indice_columna(headers, "CODIGO DEL PRESTADOR")
    idx_cum = _indice_columna(headers, "CUM/IUM", "CUM", "IUM")
    idx_mapiiss = _indice_columna(headers, "MAPIISS")
    idx_desc_dci = _indice_columna(headers, "DESCRIPCION DCI")
    idx_desc = _indice_columna(headers, "DESCRIPCION", "DESCRIPCIÓN")
    idx_desc_reps = _indice_columna(headers, "DESCRIPCION REPS")
    idx_agrup = _indice_columna(headers, "AGRUPADOR")
    idx_tarifa = _indice_columna(headers, "TARIFA UNITARIA")
    idx_iva = _indice_columna(headers, "APLICA IVA")

    idx_codigo = (
        idx_cod_prest
        if idx_cod_prest is not None
        else (idx_cum if idx_cum is not None else idx_mapiiss)
    )
    if idx_codigo is None or idx_tarifa is None:
        return []

    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cod_raw = _celda(fila, idx_codigo)
        if not cod_raw:
            continue
        codigo = str(cod_raw).strip()
        if not _es_codigo_cups_valido(codigo):
            continue
        # Fallback: DCI → DESCRIPCION → DESCRIPCION REPS
        desc = _primera_desc_no_vacia(fila, idx_desc_dci, idx_desc, idx_desc_reps)
        tarifa = _normalizar_valor(_celda(fila, idx_tarifa))
        if tarifa <= 0:
            continue
        iva_si = False
        if idx_iva is not None:
            iva_val = str(_celda(fila, idx_iva) or "").strip().upper()
            iva_si = iva_val in ("SI", "SÍ", "S", "YES", "Y", "1")
        valor_final = tarifa * 1.19 if iva_si else tarifa
        agrup = _limpiar_descripcion(str(_celda(fila, idx_agrup) or ""))
        filas.append(
            {
                "codigo_cups": codigo[:30],
                "codigo_ips": None,
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": round(valor_final, 2),
                "modalidad": (agrup or "MEDICAMENTOS")[:80],
                "tipo_tarifa": "VALOR_FIJO",
                "factor_ajuste": 0.0,
                "observacion": None,
            }
        )
    return filas


def _parsear_anexo32(rows: list[tuple], hdr_idx: int, headers: list[str]) -> list[dict]:
    """Anexo 3.2 — Suministros, valor fijo (TARIFA FINAL si trae IVA)."""
    idx_cod_prest = _indice_columna(headers, "CODIGO DEL PRESTADOR")
    idx_mapiiss = _indice_columna(headers, "MAPIISS")
    idx_desc_prest = _indice_columna(headers, "DESCRIPCION DEL PRESTADOR")
    idx_desc = _indice_columna(headers, "DESCRIPCION", "DESCRIPCIÓN")
    idx_desc_reps = _indice_columna(headers, "DESCRIPCION REPS")
    idx_agrup = _indice_columna(headers, "AGRUPADOR")
    idx_unitaria = _indice_columna(headers, "TARIFA UNITARIA")
    idx_final = _indice_columna(headers, "TARIFA FINAL")
    idx_iva = _indice_columna(headers, "APLICA IVA")

    idx_codigo = idx_cod_prest if idx_cod_prest is not None else idx_mapiiss
    if idx_codigo is None:
        return []

    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cod_raw = _celda(fila, idx_codigo)
        if not cod_raw:
            continue
        codigo = str(cod_raw).strip()
        if not _es_codigo_cups_valido(codigo):
            continue
        desc = _primera_desc_no_vacia(fila, idx_desc_prest, idx_desc, idx_desc_reps)
        iva_si = False
        if idx_iva is not None:
            iva_val = str(_celda(fila, idx_iva) or "").strip().upper()
            iva_si = iva_val in ("SI", "SÍ", "S", "YES", "Y", "1")

        valor = 0.0
        if iva_si and idx_final is not None:
            valor = _normalizar_valor(_celda(fila, idx_final))
        if valor <= 0 and idx_unitaria is not None:
            valor_unit = _normalizar_valor(_celda(fila, idx_unitaria))
            valor = valor_unit * (1.19 if iva_si else 1.0)
        if valor <= 0:
            continue

        agrup = _limpiar_descripcion(str(_celda(fila, idx_agrup) or ""))
        filas.append(
            {
                "codigo_cups": codigo[:30],
                "codigo_ips": None,
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": round(valor, 2),
                "modalidad": (agrup or "SUMINISTROS")[:80],
                "tipo_tarifa": "VALOR_FIJO",
                "factor_ajuste": 0.0,
                "observacion": None,
            }
        )
    return filas


def _modalidad_de_hoja(nombre_hoja: str) -> str:
    """De qué manera quedó pactada la tarifa, según la hoja de donde salió.

    13-08-2026. Antes, cualquier fila sin columna de modalidad se cargaba
    como «TARIFA PROPIA». En la propuesta 2026 de FAMISANAR eso alcanzaba a
    las 4.586 tarifas de la hoja UVB, que NO son tarifas propias: son la UVB
    por grupos con el descuento del contrato. El dictamen citaba entonces una
    forma de pactar que no era la del contrato, y eso lo lee la entidad.

    Solo aplica cuando la fila no dice nada: si la hoja trae su propia
    columna (ESPECIALIDAD, MODALIDAD…), manda esa.
    """
    h = (nombre_hoja or "").strip().upper()
    if not h:
        return "TARIFA PROPIA"
    if "UVB" in h:
        return "UVB POR GRUPOS"
    if "PROPIA" in h:
        return "TARIFA PROPIA"
    if "PAQUETE" in h:
        return "PAQUETE"
    if "ORTESIS" in h or "PROTESIS" in h or "PRÓTESIS" in h:
        return "ORTESIS Y PROTESIS"
    if "AMBULATORIO" in h:
        return "AMBULATORIO"
    return nombre_hoja.strip()[:80]


def _parsear_simple_fijo(
    rows: list[tuple], hdr_idx: int, headers: list[str], nombre_hoja: str = ""
) -> list[dict]:
    """Formato plano genérico: una sola hoja con CUPS + valor fijo.

    Cubre Dispensario (PRECIO DE REFERENCIA), Nueva EPS, Sanitas simple,
    Compensar, etc. La EPS y contrato normalmente se pasan por eps_override.

    `nombre_hoja` se usa para decir de qué manera quedó pactada la tarifa
    cuando la fila no trae una columna que lo diga. Ver `_modalidad_de_hoja`.
    """
    # 24-08-2026 — el anexo de medicamentos e insumos del Dispensario
    # (contrato 440) titula el código «CODIGO CUM» o «CODIGO» a secas
    # (CUM, FMQ, QX…), y el lector se saltaba las 8 hojas enteras sin
    # decir nada. «CODIGO» va de último a propósito: solo aplica cuando
    # no hay nada mejor, y las filas basura las frenan el validador de
    # códigos y el valor > 0.
    # …y la prioridad también acá es POR CANDIDATO: en el tarifario de
    # SALUD MÍA conviven «CODIGO IPS» (columna 1, códigos con letra) y
    # «CUPS 2341/25» (columna 3, el CUPS oficial). Con la llamada única,
    # CODIGO alcanzaba la pasada de subcadenas y agarraba «CODIGO IPS»
    # antes de que CUPS llegara a su pasada de prefijos: 4.124 tarifas
    # quedaban guardadas por el código interno y las glosas —que llegan
    # con el CUPS oficial— no las encontraban.
    # El orden es sagrado, y el CI lo demostró el mismo día (24-08): el
    # candidato CODIGO, puesto antes que el respaldo de la resolución,
    # secuestró la hoja AMBULATORIO de FAMISANAR 2026 —allí el CUPS
    # oficial va titulado «Res 2706/25» y convive con una columna CODIGO
    # de códigos propios (902210AMB)—. El CUPS oficial se busca por TODAS
    # sus formas antes de conformarse con un CODIGO a secas.
    idx_cups = _indice_columna(headers, "CUPS")
    if idx_cups is None:
        # 06-08-2026 — hoja AMBULATORIO de la propuesta 2026 de FAMISANAR:
        # la columna del CUPS se titula con la resolución que los define
        # ("Res 2706/25"), no con la palabra CUPS. Se acepta ese encabezado
        # SOLO si no hay una columna CUPS de verdad, para no pisarla.
        for i, h in enumerate(headers):
            if h and _COLUMNA_DE_CODIGO.match(h) and h.upper().startswith(("RES", "RESOLUCION")):
                idx_cups = i
                break
    if idx_cups is None:
        idx_cups = _indice_columna(headers, "CODIGO CUM")
    if idx_cups is None:
        idx_cups = _indice_columna(headers, "CODIGO")
    idx_desc = _indice_columna(
        headers, "DESCRIPCION CUPS", "DESCRIPCION IPS", "DESCRIPCION", "DESCRIPCIÓN", "NOMBRE"
    )
    # 24-08-2026 — LA COLUMNA DEL DESCUENTO PACTADO GANA SIEMPRE.
    # El caso POSITIVA: la hoja SOAT trae «VALOR 2025» (el SOAT pleno) y
    # «SOAT -15%» (lo pactado en el Otrosí 03). La lista de alias conocía
    # VALOR 2025 y no conocía SOAT -15%, así que el motor cargó 4.742
    # tarifas con el SOAT pleno: $915.051 donde lo pactado era $777.793.
    # Con eso, cada dictamen de tarifas defendería un valor 15% más alto
    # que el contrato — la glosa se ratifica y el dictamen es falso.
    # Es la misma trampa ya documentada abajo con la hoja UVB de FAMISANAR,
    # solo que aquella tenía alias y esta no: un encabezado «BASE ± N%» es
    # SIEMPRE el pactado cuando convive con la base sola.
    idx_valor = None
    patron_descuento = re.compile(
        r"(?:^|\s)(SOAT|ISS|UVR|UVB|UVT)\s*[-+\u2212\u2013]\s*\d{1,3}\s*%"
    )
    # El encabezado que dio el valor, cuando fue una columna de descuento.
    # Sirve abajo para que la modalidad salga de LA MISMA CELDA que el número.
    hdr_descuento = ""
    for i_desc, h_desc in enumerate(headers):
        if h_desc and patron_descuento.search(h_desc):
            idx_valor = i_desc
            hdr_descuento = h_desc
            break
    if idx_valor is None:
        # 24-08-2026 — LA PRIORIDAD SE RESPETA DE VERDAD: un candidato a la
        # vez. La llamada única con todos los candidatos parecía priorizar,
        # pero su primera pasada recorre LOS ENCABEZADOS en orden y devuelve
        # el primero que sea cualquier candidato: en la PROPUESTA del
        # Dispensario encontraba TARIFA (columna con el TEXTO «PROPIA»)
        # antes de llegar a OFERTA (el valor real), y la hoja entera se
        # leía como ceros y se descartaba en silencio.
        for candidato in (
            # 06-08-2026 — va de PRIMERA: en la hoja UVB de FAMISANAR conviven
            # "VALOR UVB 2026" (el de referencia) y "PROPUESTA FINAL" (ese mismo
            # menos el 5% del contrato, que es el que se pacta). Si gana el de
            # referencia, el motor defiende con una tarifa 5% más alta que la
            # pactada y la glosa se ratifica.
            "PROPUESTA FINAL",
            # 24-08-2026 — la PROPUESTA del Dispensario: TARIFA trae el TEXTO
            # «PROPIA» y el valor de verdad está en OFERTA. Y sus anexos de
            # medicamentos titulan el precio «PRECIO DE VENTA».
            "OFERTA",
            "PRECIO DE VENTA",
            "PRECIO DE REFERENCIA",
            "TARIFA UNITARIA",
            "VALOR PACTADO",
            "VALOR UNITARIO",
            "PRECIO UNITARIO",
            # Ronda 46: soporte para tarifarios con año en el header (DMBUG, HUS)
            "TARIFA 2025",
            "TARIFA 2026",
            "VALOR 2025",
            "VALOR 2026",
            "TARIFA 2024",
            "VALOR 2024",
            # 09-12-2026 (P-211): las resoluciones del HUS de 2022 a 2025.
            "VALOR RESOLUCION",
            "VALOR",
            "PRECIO",
            "TARIFA",
        ):
            idx_valor = _indice_columna(headers, candidato)
            if idx_valor is not None:
                break
    idx_modalidad = _indice_columna(
        headers,
        "TARIFA A LA QUE CORRESPONDE EL PRECIO DE REFERENCIA",
        "TARIFA A LA QUE CORRESPONDE",
        "MODALIDAD",
        "TIPO TARIFA",
        "SERVICIO",
        "ESPECIALIDAD",  # Ronda 46: hojas AMBULATORIO/PAQUETES del HUS
    )
    # 16-09-2026 — el anexo tarifario de COOSALUD titula esa columna «COD.
    # PROPIO» (con punto y abreviada) y el lector la botaba entera: 0 de 2.964
    # filas quedaban con código institucional. Ahí viven los códigos con letra
    # del HUS, que son con los que la EPS glosa — incluido 129A02H
    # (internación adultos alta complejidad), el de más plata objetada del
    # cargue del 16-09: 59 renglones, $34.195.200. Se agregan las formas en que
    # las EPS titulan de verdad esa columna.
    idx_cod_ips = _indice_columna(
        headers,
        "CODIGO IPS",
        "CODIGO PROPIO",
        "COD. PROPIO",
        "COD PROPIO",
        "COD. IPS",
        "COD IPS",
        "CODIGO INSTITUCIONAL",
        "COD. INSTITUCIONAL",
        "CODIGO INTERNO",
    )

    if idx_cups is None or idx_valor is None:
        return []

    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cups_raw = _celda(fila, idx_cups)
        if not cups_raw:
            continue
        cups = str(cups_raw).strip()
        if cups.endswith(".0"):
            cups = cups[:-2]
        # 24-08-2026 — Excel guarda el CUPS como número y se come el cero de
        # adelante: 010101 queda 10101. El sistema guarda y busca los CUPS a
        # 6 dígitos (comparación exacta de texto), así que un CUPS de 5 se
        # vuelve invisible para el lookup. Solo 5 dígitos: los capítulos
        # reales del CUPS van del 01 al 09; a un código de 4 no le falta UN
        # cero, y rellenarlo inventaría un código.
        if cups.isdigit() and len(cups) == 5:
            cups = cups.zfill(6)
        if not _es_codigo_cups_valido(cups):
            continue
        valor = _normalizar_valor(_celda(fila, idx_valor))
        if valor <= 0:
            continue
        desc = (
            _limpiar_descripcion(str(_celda(fila, idx_desc) or "")) if idx_desc is not None else ""
        )
        # LA MODALIDAD SALE DE LA MISMA CELDA QUE EL NÚMERO (24-08-2026).
        #
        # La auditoría encontró el mismo contrato (0525/2017 de POSITIVA) y el
        # mismo CUPS leídos de dos maneras dentro del mismo lote: uno decía
        # "$915.051, modalidad SOAT" y otros dos "SOAT -15 %". El 85 % de
        # $915.051 es $777.793, así que una de las dos lecturas estaba mal.
        #
        # Pasaba porque el número salía de una columna y las palabras de OTRA,
        # y nadie las cruzaba. Cuando el valor se tomó de una columna cuyo
        # encabezado YA dice el descuento ("SOAT -15%"), ese encabezado ES la
        # modalidad: usarlo evita que el número y las palabras se contradigan.
        # Es lo que ya hace bien el lector del Anexo 3 en este mismo archivo.
        if hdr_descuento:
            modalidad = _limpiar_descripcion(hdr_descuento)
        else:
            modalidad = _limpiar_descripcion(str(_celda(fila, idx_modalidad) or ""))
            if not modalidad:
                modalidad = _modalidad_de_hoja(nombre_hoja)
        # Si hay código IPS propio, guardarlo en observación (útil para trazabilidad)
        cod_ips = str(_celda(fila, idx_cod_ips) or "").strip() if idx_cod_ips is not None else ""
        obs = f"Código IPS: {cod_ips}" if cod_ips and cod_ips != cups else None

        filas.append(
            {
                "codigo_cups": cups[:30],
                # Ronda 45: guardar el código IPS propio en campo indexado para
                # que el lookup pueda encontrar la tarifa cuando la EPS glose con
                # el código viejo (ej. '39147B-18' en vez de '890348').
                "codigo_ips": cod_ips[:30] if cod_ips and cod_ips != cups else None,
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": round(valor, 2),
                "modalidad": (modalidad or "TARIFA PROPIA")[:80],
                "tipo_tarifa": "VALOR_FIJO",
                "factor_ajuste": 0.0,
                "observacion": obs[:300] if obs else None,
            }
        )
    return filas


# ─── Parsers FOMAG ──────────────────────────────────────────────────────────
#
# Estructura del Excel FOMAG (Acta No. 012, FIDUPREVISORA):
#   • ANEXO TARIFARIO       — servicios hospitalarios SOAT-20% / propios
#   • EXCLUIDOS             — servicios cuya propuesta IPS quedó por encima
#                             del techo FOMAG (no pactados en bloque, FOMAG
#                             paga hasta el techo)
#   • PAQUETES              — bundles (gastroenterología, columna, IVE,
#                             rehabilitación, domiciliaria, urología) con
#                             CODIGO institucional + CUPS + VALOR PROPUESTO
#   • ANEXO TARIFARIO AMBULATORIOS — laboratorios + imagenología con CODIGO
#                             INSTITUCIONAL adicional (ej. "902210AMB")
#   • EXCLUIDOS AMBULATORIOS — equivalente excluido para ambulatorios
#
# Estrategia de carga:
#   - ANEXO TARIFARIO + ANEXO AMBULATORIO → valor_pactado = PROPUESTA IPS,
#     modalidad = "SOAT -20% FOMAG" o "TARIFA PROPIA FOMAG"
#   - EXCLUIDOS + EXCLUIDOS AMBULATORIOS → valor_pactado = TECHO FOMAG (lo
#     que efectivamente paga), modalidad = "EXCLUIDO POR TECHO FOMAG"; se
#     guardan activos para que el lookup los encuentre y la IA pueda
#     argumentar con el dato real.
#   - PAQUETES → tipo_tarifa=VALOR_FIJO, modalidad="PAQUETE FOMAG",
#     codigo_ips = CODIGO institucional (ej. "423301H").


def _parsear_fomag_tarifario(rows: list[tuple], hdr_idx: int, headers: list[str]) -> list[dict]:
    """Parser para hojas ANEXO TARIFARIO / EXCLUIDOS / *_AMBULATORIOS de FOMAG.

    Distingue pactadas vs excluidas leyendo OBSERVACION FOMAG:
      "SE ACEPTA TARIFA PROPUESTA POR LA IPS" → pactada (valor=PROPUESTA IPS)
      "TARIFA POR ENCIMA DEL TECHO"            → excluida (valor=TECHO)
    """
    idx_cups = _indice_columna(headers, "CUPS RESOL 2641", "CUPS")
    idx_desc = _indice_columna(headers, "DESCRIPCION", "DESCRIPCIÓN")
    idx_cod_inst = _indice_columna(headers, "CODIGO INSTITUCIONAL")
    idx_propuesta = _indice_columna(headers, "PROPUESTA IPS")
    idx_techo = _indice_columna(headers, "TECHO")
    idx_obs_fomag = _indice_columna(headers, "OBSERVACION FOMAG", "OBSERVACIÓN FOMAG")
    idx_atencion = _indice_columna(headers, "ATENCION", "ATENCIÓN")
    idx_servicio = _indice_columna(headers, "NOMBRE SERVICIO REPS")
    idx_comparacion = _indice_columna(headers, "COMPARACION TECHO", "COMPARACIÓN TECHO")

    if idx_cups is None or idx_propuesta is None:
        return []

    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cups_raw = _celda(fila, idx_cups)
        if not cups_raw:
            continue
        cups = str(cups_raw).strip()
        if not _es_codigo_cups_valido(cups):
            continue
        propuesta = _normalizar_valor(_celda(fila, idx_propuesta))
        techo = _normalizar_valor(_celda(fila, idx_techo)) if idx_techo is not None else 0.0
        obs_fomag = (
            _normalizar_texto(_celda(fila, idx_obs_fomag)) if idx_obs_fomag is not None else ""
        )
        es_excluida = "POR ENCIMA DEL TECHO" in obs_fomag or "ENCIMA DEL TECHO" in obs_fomag

        if es_excluida:
            valor = techo if techo > 0 else propuesta
            modalidad = "EXCLUIDO POR TECHO FOMAG"
        else:
            valor = propuesta
            tipo_compa = (
                _normalizar_texto(_celda(fila, idx_comparacion))
                if idx_comparacion is not None
                else ""
            )
            if "PROPIA" in tipo_compa or "TARIFA PROPIA" in tipo_compa:
                modalidad = "TARIFA PROPIA FOMAG"
            else:
                modalidad = "SOAT -20% FOMAG"
        if valor <= 0:
            continue

        desc = (
            _limpiar_descripcion(str(_celda(fila, idx_desc) or "")) if idx_desc is not None else ""
        )
        cod_inst = ""
        if idx_cod_inst is not None:
            cod_inst = str(_celda(fila, idx_cod_inst) or "").strip()
        atencion = ""
        if idx_atencion is not None:
            atencion = _limpiar_descripcion(str(_celda(fila, idx_atencion) or ""))
        servicio = ""
        if idx_servicio is not None:
            servicio = _limpiar_descripcion(str(_celda(fila, idx_servicio) or ""))

        partes_obs = []
        if obs_fomag:
            partes_obs.append(obs_fomag.title())
        if atencion:
            partes_obs.append(f"Atención: {atencion}")
        if servicio:
            partes_obs.append(f"Servicio: {servicio}")
        if es_excluida and propuesta > 0 and techo > 0:
            partes_obs.append(f"Propuesta IPS ${propuesta:,.0f} excede techo FOMAG ${techo:,.0f}")
        observacion = " · ".join(partes_obs)[:500] or None

        filas.append(
            {
                "codigo_cups": cups[:30],
                "codigo_ips": cod_inst[:30] if cod_inst and cod_inst != cups else None,
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": round(valor, 2),
                "modalidad": modalidad[:80],
                "tipo_tarifa": "VALOR_FIJO",
                "factor_ajuste": 0.0,
                "observacion": observacion,
            }
        )
    return filas


def _parsear_fomag_paquetes(rows: list[tuple], hdr_idx: int, headers: list[str]) -> list[dict]:
    """Parser para la hoja PAQUETES de FOMAG.

    Esta hoja tiene sub-secciones (Gastroenterología, Columna, IVE,
    Rehabilitación, Domiciliaria, Urología) separadas por filas con un
    título de categoría. La columna CODIGO trae el código institucional
    (ej. "423301H") y CUPS el código oficial.
    """
    idx_cups = _indice_columna(headers, "CUPS")
    idx_codigo = _indice_columna(headers, "CODIGO")
    idx_desc = _indice_columna(headers, "DESCRIPCION DEL CUPS", "DESCRIPCION")
    idx_valor = _indice_columna(headers, "VALOR PROPUESTO", "VALOR")
    idx_obs = _indice_columna(headers, "OBSERVACIONES", "OBSERVACION")
    if idx_cups is None or idx_valor is None:
        return []

    # La categoría aparece como header del bloque; la inferimos viendo la
    # columna que NO está mapeada en cada fila de subtítulo (ej. "PAQUETES
    # DE GASTROENTEROLOGIA" / "DE COLUMNA" / "INTERRUPCION VOLUNTARIA DEL
    # EMBARAZO (IVE)" / "REHABILITACION" / "ATENCION VISITA DOMICILIARIA").
    # Asumimos que esa celda está entre las primeras 8 columnas.
    categoria_actual = "PAQUETE FOMAG"
    filas: list[dict] = []
    for fila in rows[hdr_idx + 1 :]:
        cups_raw = _celda(fila, idx_cups)
        cups = str(cups_raw or "").strip()
        # Filas de subtítulo: tienen un texto largo en alguna celda pero ni
        # CUPS ni VALOR. Capturamos la categoría desde ahí.
        if not _es_codigo_cups_valido(cups):
            for c in fila[:8]:
                if c is None:
                    continue
                t = str(c).strip()
                if len(t) > 6 and t.upper() == t and not t.replace(" ", "").isdigit():
                    if any(
                        k in t.upper()
                        for k in (
                            "GASTRO",
                            "COLUMNA",
                            "IVE",
                            "EMBARAZO",
                            "REHABILITACION",
                            "REHABILITACIÓN",
                            "DOMICILIARIA",
                            "UROLOG",
                            "PAQUETE",
                            "ENDOSCOP",
                        )
                    ):
                        categoria_actual = ("PAQUETE FOMAG · " + t)[:80]
                        break
            continue

        valor = _normalizar_valor(_celda(fila, idx_valor))
        if valor <= 0:
            continue
        codigo_inst = ""
        if idx_codigo is not None:
            codigo_inst = str(_celda(fila, idx_codigo) or "").strip()
        desc = ""
        if idx_desc is not None:
            desc = _limpiar_descripcion(str(_celda(fila, idx_desc) or ""))
        obs = ""
        if idx_obs is not None:
            obs = _limpiar_descripcion(str(_celda(fila, idx_obs) or ""))

        filas.append(
            {
                "codigo_cups": cups[:30],
                "codigo_ips": codigo_inst[:30] if codigo_inst and codigo_inst != cups else None,
                "descripcion": desc[:500] if desc else None,
                "valor_pactado": round(valor, 2),
                "modalidad": categoria_actual[:80],
                "tipo_tarifa": "VALOR_FIJO",
                "factor_ajuste": 0.0,
                "observacion": obs[:500] if obs else None,
            }
        )
    return filas


# ─── API pública ────────────────────────────────────────────────────────────


def parsear_excel_tarifas(contenido: bytes, filename: str = "") -> dict:
    """Parsea un Excel de tarifas contratadas.

    Soporta Famisanar 3 hojas, Dispensario plano, y formatos genéricos con
    columnas CUPS + valor. Modo ``read_only`` para evitar OOM con archivos
    de 10k+ filas.
    """
    errores: list[str] = []
    try:
        wb = load_workbook(BytesIO(contenido), data_only=True, read_only=True)
    except Exception as e:
        # 11-11-2026. Decía «BadZipFile: File is not a zip file»: un .xlsx es
        # un ZIP por dentro, y eso el auditor no tiene por qué saberlo.
        logger.warning(f"[TARIFAS] No abrió el Excel '{filename}': {type(e).__name__}: {e}")
        return {
            "eps": None,
            "contrato": None,
            "vigencia_desde": None,
            "vigencia_hasta": None,
            "filas": [],
            "hojas_detectadas": [],
            "errores": [
                "No se pudo abrir el archivo: no es un Excel (.xlsx) de verdad o está dañado. "
                "Ábralo en Excel, guárdelo de nuevo como .xlsx y vuelva a importarlo."
            ],
        }

    meta_global = {
        "eps": None,
        "contrato": None,
        "vigencia_desde": None,
        "vigencia_hasta": None,
    }
    filas_total: list[dict] = []
    hojas_detectadas: list[str] = []
    # De qué hoja salió cada fila (por su id): la regla de P-211 la necesita.
    hoja_de: dict[int, str] = {}

    try:
        sheet_names = wb.sheetnames
        for sheet_name in sheet_names:
            try:
                ws = wb[sheet_name]
                # Stream rows → list una sola vez. iter_rows(values_only=True)
                # retorna tuplas de valores (no celdas), es la forma más rápida.
                rows: list[tuple] = list(ws.iter_rows(values_only=True))
                if len(rows) < 2:
                    continue

                meta = _extraer_metadata(rows)
                for k in meta_global:
                    if meta.get(k) and not meta_global[k]:
                        meta_global[k] = meta[k]

                hdr_idx, headers = _buscar_fila_encabezado(rows)
                if hdr_idx is None:
                    continue
                tipo = _tipo_hoja(headers)
                if tipo is None:
                    continue
                # Auto-detección de EPS=FOMAG cuando aparece la firma del Acta.
                if tipo in ("FOMAG_TARIFARIO", "FOMAG_PAQUETES") and not meta_global["eps"]:
                    meta_global["eps"] = "FOMAG"
                hojas_detectadas.append(f"{tipo}:{sheet_name}")
                if tipo == "ANEXO3":
                    nuevas = _parsear_anexo3(rows, hdr_idx, headers)
                elif tipo == "ANEXO31":
                    nuevas = _parsear_anexo31(rows, hdr_idx, headers)
                elif tipo == "ANEXO32":
                    nuevas = _parsear_anexo32(rows, hdr_idx, headers)
                elif tipo == "FOMAG_TARIFARIO":
                    nuevas = _parsear_fomag_tarifario(rows, hdr_idx, headers)
                elif tipo == "FOMAG_PAQUETES":
                    nuevas = _parsear_fomag_paquetes(rows, hdr_idx, headers)
                elif tipo == "SIMPLE_FIJO":
                    nuevas = _parsear_simple_fijo(rows, hdr_idx, headers, sheet_name)
                else:
                    nuevas = []
                for fila in nuevas:
                    hoja_de[id(fila)] = sheet_name
                filas_total.extend(nuevas)
            except Exception as e:
                logger.warning(
                    f"[TARIFAS] Excel '{filename}', hoja '{sheet_name}': {type(e).__name__}: {e}"
                )
                errores.append(f"La hoja «{sheet_name}» no se pudo leer y se dejó por fuera.")
                continue
    finally:
        try:
            wb.close()
        except Exception:  # adorno: cerrar el libro de Excel es limpieza; las hojas ya se leyeron
            pass

    filas_total = _resolver_repetidos(
        filas_total,
        errores,
        meta_global.get("eps") or "",
        hoja_de=hoja_de,
        anio_de=_anio_de_cada_fila(filas_total, hoja_de),
    )

    return {
        "eps": meta_global["eps"],
        "contrato": meta_global["contrato"],
        "vigencia_desde": meta_global["vigencia_desde"],
        "vigencia_hasta": meta_global["vigencia_hasta"],
        "filas": filas_total,
        "hojas_detectadas": hojas_detectadas,
        "errores": errores,
    }


def _el_que_cuadra_con_lo_pactado(
    codigo: str, grupo: list[dict], eps: str
) -> tuple[dict | None, str]:
    """Entre varios valores para el mismo código, el que cuadra con el contrato.

    26-08-2026, decisión del área. Antes, un código con dos valores no se
    cargaba: el parser no sabía cuál regía y omitirlo era lo honesto. Yesid
    decidió la regla: «¿cuál queda? el que mejor se ajuste a las tarifas
    pactadas».

    Y eso SÍ se puede probar, porque el contrato tiene fórmula. Se toma el
    valor SOAT oficial del código (Circular 047/2025), se le aplica el factor
    del contrato de esa entidad —Compensar SOAT UVB −5 %, Positiva SOAT −15 %,
    Dispensario SOAT/SMLV −20 %— y se escoge el candidato que caiga sobre ese
    número.

    NO es «el más parecido»: se exige que quede a menos del 2 % del valor
    esperado y que ningún otro candidato quede igual de cerca. Si nada cuadra,
    o cuadran dos, devuelve None y el código se sigue omitiendo — que es lo
    que hacía antes. La regla resuelve lo que puede probar, no adivina el resto.
    """
    if not codigo or not eps:
        return None, ""
    try:
        from app.services.glosa_ia_prompts import CONTRATOS_HUS
        from app.services.tarifas_oficiales import buscar_tarifa_soat_2026

        eps_up = str(eps).upper().strip()
        factor = None
        mejor = ""
        for clave, ficha in CONTRATOS_HUS.items():
            if clave in eps_up or eps_up in clave:
                if len(clave) > len(mejor):
                    mejor, factor = clave, ficha.get("factor")
        if not factor or float(factor) >= 1.0:
            # Sin descuento pactado no hay contra qué comparar: SOAT pleno es
            # el valor de tabla, y cualquiera de los candidatos podría serlo.
            return None, ""
        soat = buscar_tarifa_soat_2026(str(codigo))
        if not soat or not soat.get("valor_pesos_2026"):
            return None, ""
        esperado = float(soat["valor_pesos_2026"]) * float(factor)
        if esperado <= 0:
            return None, ""
        TOLERANCIA = 0.02
        cerca = [
            f for f in grupo if abs(float(f["valor_pactado"]) - esperado) / esperado <= TOLERANCIA
        ]
        # Un solo candidato pegado al valor esperado: ese es. Si hay dos igual
        # de cerca, el archivo sigue sin decir cuál rige.
        valores_cerca = {f["valor_pactado"] for f in cerca}
        if len(valores_cerca) != 1:
            return None, ""
        elegido = cerca[0]
        pct = int(round((1 - float(factor)) * 100))
        return (
            elegido,
            f"${float(elegido['valor_pactado']):,.0f}".replace(",", ".")
            + f" (SOAT ${float(soat['valor_pesos_2026']):,.0f}".replace(",", ".")
            + f" −{pct} %)",
        )
    except Exception:  # ante cualquier duda, no se elige nada
        return None, ""


def _el_institucional(grupo: list[dict], hoja_de: dict[int, str]) -> dict | None:
    """El precio de la hoja INSTITUCIONALES, si el otro sale de la hoja SOAT.

    13-11-2026, P-211. Yesid escogió «El institucional del HUS»: cuando un
    tarifario trae para el mismo CUPS un precio en la hoja SOAT y otro en la
    de INSTITUCIONALES, rige el institucional. En el de COOSALUD eran 359 CUPS
    que no se cargaban.

    Solo resuelve ese choque. Si la hoja de INSTITUCIONALES trae varios precios
    para el CUPS, o el otro precio sale de una hoja que no es la SOAT, no hay
    regla que diga cuál rige y el código se sigue dejando por fuera.
    """
    hojas = [_normalizar_texto(hoja_de.get(id(f), "")) for f in grupo]
    institucionales = [f for f, h in zip(grupo, hojas) if "INSTITUCIONAL" in h]
    otras = [h for h in hojas if "INSTITUCIONAL" not in h]
    if not institucionales or not otras or not all("SOAT" in h for h in otras):
        return None
    if len({f["valor_pactado"] for f in institucionales}) != 1:
        return None
    return institucionales[0]


# ─── P-211: un precio por resolución, con la vigencia de su resolución ─────
# 09-12-2026 (G-73). Yesid: «R: de acuerdo con las 54»; lo propuesto era «Leer esa
# columna, y que rija la resolución vigente a la fecha del servicio (no solo la más
# nueva)». «RESOLUCIONES CONSOLIDADAS HUS» trae una hoja por año (2018 a 2025), y 102
# CUPS salen en resoluciones de años distintos con precios distintos: antes no se
# cargaba ninguno («lo decide el auditor»). Ahora cada uno entra con la vigencia de su
# resolución: desde el 1.° de enero del año de su hoja hasta el día antes de la
# siguiente resolución que trae ese código (la última, sin fin). El análisis escoge la
# que regía el día del servicio (`tarifa_lookup_service.la_de_la_fecha_del_servicio`).
# Supuesto, sin el archivo real a la mano: la resolución rige desde el 1.° de enero
# del año de su hoja. Si la hoja trae la fecha de la resolución, falta leerla.
_ANIO_EN_EL_NOMBRE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


def _anio_de_la_hoja(nombre: str) -> int | None:
    """El año del nombre de la hoja («2022», «RES 2023»), si trae uno solo."""
    anios = set(_ANIO_EN_EL_NOMBRE.findall(nombre or ""))
    return int(anios.pop()) if len(anios) == 1 else None


def _anio_de_cada_fila(filas: list[dict], hoja_de: dict[int, str]) -> dict[int, int]:
    """El año de la hoja de cada fila (por su id), solo si el libro trae hojas de al
    menos dos años distintos: un libro con una sola hoja de año no es por resoluciones."""
    anio_de = {}
    for f in filas:
        anio = _anio_de_la_hoja(hoja_de.get(id(f), ""))
        if anio is not None:
            anio_de[id(f)] = anio
    return anio_de if len(set(anio_de.values())) >= 2 else {}


def _con_la_vigencia_de_su_resolucion(por_anio: list[tuple[int, dict]]) -> list[dict]:
    """Las filas de un código, una por año, con la vigencia de su resolución. Dos
    resoluciones seguidas con el mismo precio quedan en un solo renglón."""
    seguidas: list[tuple[int, dict]] = []
    for anio, fila in sorted(por_anio, key=lambda p: p[0]):
        if not seguidas or seguidas[-1][1]["valor_pactado"] != fila["valor_pactado"]:
            seguidas.append((anio, fila))
    por_anio = seguidas
    salida = []
    for i, (anio, fila) in enumerate(por_anio):
        siguiente = por_anio[i + 1][0] if i + 1 < len(por_anio) else None
        salida.append(
            {
                **fila,
                "vigencia_desde": datetime(anio, 1, 1),
                "vigencia_hasta": (
                    datetime(siguiente, 1, 1) - timedelta(days=1) if siguiente else None
                ),
            }
        )
    return salida


def _resolver_repetidos(
    filas: list[dict],
    errores: list[str],
    eps: str = "",
    hoja_de: dict[int, str] | None = None,
    anio_de: dict[int, int] | None = None,
) -> list[dict]:
    """Un mismo código con DOS valores distintos no se carga: se omite y se avisa.

    POR QUÉ (24-08-2026, el Excel de POSITIVA). El mismo CUPS aparecía varias
    veces —dentro de la hoja SOAT con homólogos distintos, y también repetido
    entre la hoja SOAT y la INSTITUCIONALES— con valores que no coinciden
    (103204 traía CINCO valores, de $94.399 a $1.926.567). Antes se cargaban
    TODAS las filas y el lookup se quedaba con la más reciente: un valor
    elegido por orden de llegada, no por el contrato. Un dictamen que cita una
    tarifa elegida al azar es un dictamen falso.

    La regla del proyecto es no inventar: si el archivo trae dos valores para
    el mismo código, este parser no sabe cuál rige — lo decide el auditor.
    Se omite el código, se deja UNA línea por código en `errores` con sus
    valores, y el motor dirá «sin tarifa pactada» para ese CUPS, que es la
    verdad. Los repetidos con el MISMO valor sí se cargan (una sola vez):
    repetir no es contradecirse.
    """
    from collections import OrderedDict

    por_codigo: "OrderedDict[str, list[dict]]" = OrderedDict()
    for f in filas:
        por_codigo.setdefault(f.get("codigo_cups") or "", []).append(f)

    limpias: list[dict] = []
    conflictos: list[str] = []
    resueltos: list[str] = []
    por_institucional = 0
    por_resolucion = 0
    anio_de = anio_de or {}
    if anio_de:
        # P-211: las filas de las hojas por año se resuelven año por año, y cada año
        # queda con la vigencia de su resolución.
        sin_anio: "OrderedDict[str, list[dict]]" = OrderedDict()
        for codigo, grupo in por_codigo.items():
            con_anio = [f for f in grupo if id(f) in anio_de]
            otras = [f for f in grupo if id(f) not in anio_de]
            if otras:
                sin_anio[codigo] = otras
            if not con_anio:
                continue
            anios: "OrderedDict[int, list[dict]]" = OrderedDict()
            for f in con_anio:
                anios.setdefault(anio_de[id(f)], []).append(f)
            elegidas = []
            for anio, del_anio in anios.items():
                if len({f["valor_pactado"] for f in del_anio}) == 1:
                    elegidas.append((anio, del_anio[0]))
                    continue
                # Dos precios en el mismo año: la regla de siempre (la fórmula del
                # contrato); si no cuadra, ese año del código no se carga.
                elegido, motivo = _el_que_cuadra_con_lo_pactado(codigo, del_anio, eps)
                if elegido is not None:
                    elegidas.append((anio, elegido))
                    resueltos.append(f"{codigo} ({anio}): {motivo}")
                    continue
                pintados = " / ".join(
                    f"${v:,.0f}".replace(",", ".")
                    for v in sorted({f["valor_pactado"] for f in del_anio})
                )
                conflictos.append(f"{codigo} ({anio}): {pintados}")
            if len({f["valor_pactado"] for _, f in elegidas}) > 1:
                por_resolucion += 1
            limpias.extend(_con_la_vigencia_de_su_resolucion(elegidas))
        por_codigo = sin_anio
    for codigo, grupo in por_codigo.items():
        valores = sorted({f["valor_pactado"] for f in grupo})
        if len(valores) == 1:
            limpias.append(grupo[0])
            continue
        # 13-11-2026, P-211: la hoja SOAT dice un precio y la de
        # INSTITUCIONALES otro → rige el institucional (decisión de Yesid).
        institucional = _el_institucional(grupo, hoja_de or {})
        if institucional is not None:
            limpias.append(institucional)
            por_institucional += 1
            continue
        # 26-08-2026, decisión del área: «¿cuál queda? el que mejor se ajuste a
        # las tarifas pactadas». Se intenta resolverlo con la fórmula del
        # contrato; si no se puede probar, se sigue omitiendo como antes.
        elegido, motivo = _el_que_cuadra_con_lo_pactado(codigo, grupo, eps)
        if elegido is not None:
            limpias.append(elegido)
            resueltos.append(f"{codigo}: {motivo}")
            continue
        pintados = " / ".join(f"${v:,.0f}".replace(",", ".") for v in valores)
        conflictos.append(f"{codigo}: {pintados}")

    if por_resolucion:
        uno = por_resolucion == 1
        errores.append(
            f"{por_resolucion} {'código trae' if uno else 'códigos traen'} precios distintos en "
            f"resoluciones de años distintos: se cargó cada precio con la vigencia de su "
            f"resolución (desde el 1.° de enero del año de su hoja hasta la siguiente "
            f"resolución del código), y rige la que estaba vigente el día del servicio "
            f"(regla del 09-12-2026, P-211)."
        )
    if por_institucional:
        uno = por_institucional == 1
        errores.append(
            f"{por_institucional} {'código traía' if uno else 'códigos traían'} un precio en "
            f"la hoja SOAT y otro en la de INSTITUCIONALES: se cargó el institucional (regla "
            f"del 13-11-2026: cuando las dos hojas no coinciden, rige la tarifa institucional "
            f"del HUS)."
        )
    if resueltos:
        MOSTRAR = 25
        errores.append(
            f"{len(resueltos)} códigos venían con VALORES DISTINTOS y se resolvieron "
            f"aplicando la fórmula del contrato (se cargó el que cuadra con lo "
            f"pactado; los demás se descartaron): "
            + " · ".join(resueltos[:MOSTRAR])
            + (f" · … y {len(resueltos) - MOSTRAR} más" if len(resueltos) > MOSTRAR else "")
        )
    if conflictos:
        MOSTRAR = 40
        errores.append(
            f"{len(conflictos)} códigos vienen con VALORES DISTINTOS en el "
            f"archivo y NO se cargaron: ninguno cuadra con la fórmula del contrato, "
            f"así que el motor no sabe cuál rige y cargarlo al azar produce "
            f"dictámenes falsos. Lo decide el auditor: "
            + " · ".join(conflictos[:MOSTRAR])
            + (f" · … y {len(conflictos) - MOSTRAR} más" if len(conflictos) > MOSTRAR else "")
        )
    return limpias
