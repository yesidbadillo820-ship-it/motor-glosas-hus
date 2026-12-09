"""La revisión del FUR y del FUR de servicios, antes de subirlos al ADRES (09-12-2026).

POR QUÉ EXISTE. Yesid, 09-12-2026, cuando se le dijo que el Excel del robot del FUR de
servicios va al prevalidador del ADRES: «si hagalo porque no encontre esa pantalla de
prevalidador». El «Validador ADRES» del motor revisaba solo los planos FURIPS 1 y 2 en
texto (Circular 022 de 2023). El Excel del FUR de primera vez (`Plantilla_FUR_Primera_Vez`,
hoja «Prevalidador», 62 campos) y el de servicios (`Plantilla_SER`, hoja «Hoja», 13 campos,
el que arma `tools/adres/generar_fur_servicios.py`) no tenían dónde revisarse.

QUÉ REVISA, sin inventar reglas. Cada revisión sale de algo que se puede mostrar:
- la forma, contra las plantillas que subió Yesid el 07-12-2026: la hoja, los títulos en
  su orden (AD-28), un renglón por fila desde la 2, sin renglones vacíos en medio, y el
  número guardado como número (así se pierden los ceros de la izquierda: «01» → 1);
- las fechas y la hora: que lo sean de verdad y que no sean del futuro;
- que el FUR y el de servicios sean de la misma factura y del mismo NIT;
- la cuenta de cada servicio: cantidad × valor unitario = valor total, y lo reclamado no
  pasa de lo facturado;
- el código del servicio de consultas y procedimientos: el SOAT de la tabla oficial
  CUPS→SOAT del motor (AD-30, Yesid 09-12-2026);
- si el motor alcanza el servidor de facturación electrónica: que lo facturado en el de
  servicios sume lo mismo que el RIPS de la factura.

QUÉ NO REVISA, y lo dice en el resultado: los valores permitidos de cada campo del FUR
(tipo de documento, naturaleza del evento, condición de la víctima…) ni cuáles son
obligatorios. El motor no tiene el diccionario oficial del FUR, y una regla de memoria
sería inventada.

No guarda nada: lee lo subido y responde.
"""

from __future__ import annotations

import io
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

ERROR = "ERROR"
AVISO = "AVISO"

SIN_REPAROS = "SIN_REPAROS"
CON_ADVERTENCIAS = "CON_ADVERTENCIAS"
CON_ERRORES = "CON_ERRORES"
TITULOS_DEL_VEREDICTO = {
    SIN_REPAROS: "Sin reparos en lo que se pudo revisar",
    CON_ADVERTENCIAS: "Con avisos: revíselos antes de subirlo",
    CON_ERRORES: "Con errores: corríjalos antes de subirlo",
}

#: Lo que se acepta por archivo. El FUR y el de servicios de una factura pesan unos KB.
MAX_MB = 5

#: Las plantillas que subió Yesid el 07-12-2026: la hoja y la fila 1, tal cual.
HOJA_FUR = "Prevalidador"
TITULOS_FUR = (
    "NIT_PRESTADOR",
    "NUM_FACTURA",
    "Tipo_documento_identidad_victima",
    "Numero_documento_identidad_victima",
    "Tipo_de_poblacion_especial",
    "Primer_nombre_victima",
    "Segundo_nombre_victima",
    "Primer_apellido_victima",
    "Segundo_apellido_victima",
    "Direccion_residencia_victima",
    "Codigo_municipio_residencia_victima",
    "Telefono_victima",
    "Naturaleza_del_evento",
    "Descripcion_del_otro_evento",
    "Condicion_victima",
    "Fecha_de_ocurrencia_evento",
    "Zona_de_ocurrencia_evento",
    "Codigo_municipio_ocurrencia_evento",
    "Direccion_de_ocurrencia_evento",
    "Descripcion_corta_de_lo_ocurrido_en_el_evento",
    "Estado_de_aseguramiento",
    "Placa_vehiculo",
    "Tipo_de_Vehiculo",
    "Codigo_de_la_aseguradora",
    "Numero_de_poliza_SOAT",
    "Fecha_de_inicio_de_vigencia_de_la_poliza",
    "Fecha_final_de_vigencia_de_la_poliza",
    "Numero_de_radicado_SIRAS",
    "Cobro_por_agotamiento_tope_Aseguradora",
    "Tipo_de_documento_de_identidad_del_propietario",
    "Numero_de_documento_de_identidad_del_propietario",
    "Primer_nombre_del_propietario_o_razon_social",
    "Segundo_nombre_del_propietario",
    "Primer_apellido_del_propietario",
    "Segundo_apellido_del_propietario",
    "Direccion_de_residencia_del_propietario",
    "Telefono_de_residencia_del_propietario",
    "Codigo_del_municipio_de_residencia_del_propietario",
    "Tipo_de_documento_de_identidad_del_conductor",
    "Numero_de_documento_de_identidad_del_conductor",
    "Primer_nombre_del_conductor",
    "Segundo_nombre_del_conductor",
    "Primer_apellido_del_conductor",
    "Segundo_apellido_del_conductor",
    "Codigo_del_municipio_de_residencia_del_conductor",
    "Direccion_de_residencia_del_conductor",
    "Telefono_de_residencia_del_conductor",
    "Uso_material_de_osteosintesis_en_la_atencion",
    "Es_atencion_inicial_paciente_remitido_o_control",
    "Placa_ambulancia_que_realiza_el_traslado_secundario",
    "Tipo_de_servicio_del_transporte_secundario",
    "Codigo_de_habilitacion_del_prestador_que_remite",
    "Codigo_de_habilitacion_del_prestador_que_recibe",
    "TIPO_de_documento_Profesional_que_recibe",
    "Numero_de_documento_Profesional_que_recibe",
    "Fecha_de_aceptacion",
    "Hora_aceptacion",
    "Tipo_de_servicio_del_transporte",
    "Placa_ambulancia_que_realiza_el_traslado",
    "Codigo_de_habilitacion_del_prestador_que_recibe_transporte_primario",
    "Transporte_de_la_victima_desde_el_sitio_del_evento_Direccion",
    "Transporte_de_la_victima_hasta_el_fin_del_recorrido_direccion_IPS",
)
HOJA_SER = "Hoja"
#: Los mismos del robot (`generar_fur_servicios.COLUMNAS`); una prueba los compara.
TITULOS_SER = (
    "NUM_FACTURA",
    "NIT_PRESTADOR",
    "Tipo_de_servicio",
    "Codigo_general_del_procedimiento_quirurgico",
    "Consecutivo_procedimiento_quirurgico",
    "Codigo_del_servicio",
    "Codificacion_CUPS",
    "Descripcion_del_servicio_o_elemento_reclamado",
    "Cantidad_de_servicios",
    "Valor_unitario_facturado",
    "Valor_unitario_reclamado",
    "Valor_total_facturado",
    "Valor_total_reclamado",
)
#: El tipo de servicio de consultas y procedimientos: su código es el SOAT (AD-30).
TIPO_CON_SOAT = "2"
#: Hasta cuántos meses atrás se busca la factura en el servidor de facturación.
MESES_ATRAS = 13

_TOL = 1.0  # un peso


class ArchivoMalo(ValueError):
    """Lo subido no se puede revisar: el porqué va escrito para la pantalla."""


@dataclass
class Hallazgo:
    donde: str
    que: str
    como: str = ""
    nivel: str = ERROR


@dataclass
class Revision:
    factura: str = ""
    nit: str = ""
    servicios: int = 0
    valor: float = 0.0
    fur: list[Hallazgo] = field(default_factory=list)
    ser: list[Hallazgo] = field(default_factory=list)
    cruce: list[Hallazgo] = field(default_factory=list)
    revisado: list[str] = field(default_factory=list)
    no_revisado: list[str] = field(default_factory=list)

    def _todos(self) -> list[Hallazgo]:
        return self.fur + self.ser + self.cruce

    @property
    def errores(self) -> int:
        return sum(1 for h in self._todos() if h.nivel == ERROR)

    @property
    def avisos(self) -> int:
        return sum(1 for h in self._todos() if h.nivel == AVISO)

    @property
    def veredicto(self) -> str:
        if self.errores:
            return CON_ERRORES
        return CON_ADVERTENCIAS if self.avisos else SIN_REPAROS

    def a_dict(self) -> dict:
        def lista(hs: list[Hallazgo]) -> list[dict]:
            return [h.__dict__.copy() for h in hs]

        return {
            "veredicto": self.veredicto,
            "titulo": TITULOS_DEL_VEREDICTO[self.veredicto],
            "factura": self.factura,
            "nit": self.nit,
            "servicios": self.servicios,
            "valor": round(self.valor, 2),
            "errores": self.errores,
            "avisos": self.avisos,
            "fur": lista(self.fur),
            "ser": lista(self.ser),
            "cruce": lista(self.cruce),
            "revisado": list(self.revisado),
            "no_revisado": list(self.no_revisado),
        }


# ─── Leer el Excel ─────────────────────────────────────────────────────────


def _abrir(contenido: bytes, nombre: str):
    """El libro de Excel, o `ArchivoMalo` con el porqué."""
    from openpyxl import load_workbook

    if not contenido:
        raise ArchivoMalo(f"«{nombre}» está vacío.")
    try:
        return load_workbook(io.BytesIO(contenido), data_only=True)
    except Exception as e:  # noqa: BLE001 — lo que no abre, se dice; no se cae la pantalla
        raise ArchivoMalo(
            f"«{nombre}» no se pudo abrir como Excel (.xlsx): {type(e).__name__}. "
            "Guárdelo de nuevo como «Libro de Excel» y vuelva a subirlo."
        ) from e


def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def _sin_tildes(texto: str) -> str:
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    ).lower()


def _letra(i: int) -> str:
    from openpyxl.utils import get_column_letter

    return get_column_letter(i)


def _filas(lista: list[int]) -> str:
    """«fila 2», «filas 2 a 21» o «filas 2, 5 y 9 (y 3 más)»."""
    if not lista:
        return ""
    lista = sorted(set(lista))
    if len(lista) == 1:
        return f"fila {lista[0]}"
    if lista == list(range(lista[0], lista[-1] + 1)):
        return f"filas {lista[0]} a {lista[-1]}"
    vistas = lista[:8]
    resto = f" (y {len(lista) - 8} más)" if len(lista) > 8 else ""
    return "filas " + ", ".join(map(str, vistas[:-1])) + f" y {vistas[-1]}{resto}"


@dataclass
class _Hoja:
    nombre: str
    titulos: list[str]
    #: [(número de fila en el Excel, {título: valor crudo})]
    filas: list[tuple[int, dict[str, Any]]]


def _leer_hoja(libro, hoja_esperada: str, titulos: tuple[str, ...], que: str, salida: list):
    """La hoja de la plantilla, con los hallazgos de su forma en `salida`."""
    hojas = libro.sheetnames
    nombre = hoja_esperada if hoja_esperada in hojas else hojas[0]
    if nombre != hoja_esperada:
        salida.append(
            Hallazgo(
                "Hoja",
                f"La hoja se llama «{nombre}»; en la plantilla del {que}, «{hoja_esperada}».",
                f"Cámbiele el nombre a «{hoja_esperada}», como en la plantilla.",
                AVISO,
            )
        )
    if len(hojas) > 1:
        salida.append(
            Hallazgo(
                "Libro",
                f"Trae {len(hojas)} hojas ({', '.join(hojas)}); la plantilla trae una sola. "
                f"Se revisó «{nombre}».",
                "Deje solo la hoja de la plantilla.",
                AVISO,
            )
        )
    h = libro[nombre]
    crudas = list(h.iter_rows(values_only=True))
    reales = [_texto(v) for v in (crudas[0] if crudas else ())]
    while reales and not reales[-1]:
        reales.pop()
    _revisar_titulos(reales, titulos, que, salida)

    filas: list[tuple[int, dict[str, Any]]] = []
    vacia_en_medio: list[int] = []
    pendientes_vacias: list[int] = []
    for n, valores in enumerate(crudas[1:], start=2):
        celdas = dict(zip(reales, valores, strict=False))
        if all(_texto(v) == "" for v in celdas.values()):
            pendientes_vacias.append(n)
            continue
        vacia_en_medio.extend(pendientes_vacias)
        pendientes_vacias = []
        filas.append((n, celdas))
    if vacia_en_medio:
        salida.append(
            Hallazgo(
                _filas(vacia_en_medio).capitalize(),
                "Hay renglones vacíos en medio de los datos.",
                "Bórrelos: el ADRES puede leer el renglón vacío como un registro.",
            )
        )
    if not filas:
        salida.append(
            Hallazgo(
                "Datos",
                "No trae ningún renglón de datos debajo de los títulos.",
                "Llene desde la fila 2, una fila por registro.",
            )
        )
    return _Hoja(nombre, reales, filas)


def _revisar_titulos(reales: list[str], esperados: tuple[str, ...], que: str, salida: list):
    if reales == list(esperados):
        return
    for i in range(max(len(reales), len(esperados))):
        real = reales[i] if i < len(reales) else ""
        esperado = esperados[i] if i < len(esperados) else ""
        if real == esperado:
            continue
        donde = f"Título de la columna {_letra(i + 1)}"
        if not esperado:
            salida.append(
                Hallazgo(
                    donde,
                    f"Sobra la columna «{real}»: la plantilla del {que} tiene "
                    f"{len(esperados)} columnas.",
                    "Bórrela.",
                )
            )
        elif not real:
            salida.append(
                Hallazgo(donde, f"Falta «{esperado}».", "Copie los títulos de la plantilla.")
            )
        else:
            parecido = _sin_tildes(real) == _sin_tildes(esperado)
            salida.append(
                Hallazgo(
                    donde,
                    f"Dice «{real}» y la plantilla dice «{esperado}»"
                    + (" (cambian las tildes o las mayúsculas)." if parecido else "."),
                    "Escriba el título exactamente como en la plantilla.",
                )
            )


def _guardados_como_numero(hoja: _Hoja, salida: list) -> None:
    """La plantilla guarda todo como texto. Un código guardado como número pierde los
    ceros de la izquierda («01» → 1), y una fecha de Excel no es el texto AAAA-MM-DD."""
    por_columna: dict[str, list[int]] = defaultdict(list)
    for n, celdas in hoja.filas:
        for titulo, valor in celdas.items():
            if isinstance(valor, (int, float, datetime, date)) and not isinstance(valor, bool):
                por_columna[titulo].append(n)
    for titulo, filas in por_columna.items():
        salida.append(
            Hallazgo(
                f"{titulo} ({_filas(filas)})",
                "Está guardado como número o como fecha de Excel; en la plantilla todo va "
                "como texto.",
                "Póngale formato de texto a la columna y vuelva a escribir el dato: un código "
                "con ceros a la izquierda los pierde.",
                AVISO,
            )
        )


# ─── El FUR ────────────────────────────────────────────────────────────────

_FORMATOS_FECHA = (("%Y-%m-%d", True), ("%d/%m/%Y", False), ("%Y/%m/%d", False))


def _fecha(valor: Any) -> tuple[date | None, bool]:
    """(la fecha, si viene como en la plantilla: AAAA-MM-DD). (None, False) si no es."""
    if isinstance(valor, datetime):
        return valor.date(), False
    if isinstance(valor, date):
        return valor, False
    texto = _texto(valor)
    for formato, de_la_plantilla in _FORMATOS_FECHA:
        try:
            return datetime.strptime(texto, formato).date(), de_la_plantilla
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, no es fecha
    return None, False


def revisar_fur(hoja: _Hoja, hoy: date, salida: list) -> None:
    for n, celdas in hoja.filas:
        for clave in ("NIT_PRESTADOR", "NUM_FACTURA"):
            if clave in hoja.titulos and not _texto(celdas.get(clave)):
                salida.append(
                    Hallazgo(
                        f"{clave} (fila {n})",
                        "Está vacío: es lo que dice de qué factura es la reclamación.",
                        "Escríbalo.",
                    )
                )
        fechas: dict[str, date] = {}
        for titulo in hoja.titulos:
            if not titulo.startswith("Fecha"):
                continue
            valor = celdas.get(titulo)
            if not _texto(valor):
                continue
            f, como_plantilla = _fecha(valor)
            donde = f"{titulo} (fila {n})"
            if f is None:
                salida.append(
                    Hallazgo(
                        donde,
                        f"«{_texto(valor)}» no es una fecha.",
                        "Escríbala como en la plantilla: AAAA-MM-DD.",
                    )
                )
                continue
            fechas[titulo] = f
            if f > hoy and titulo != "Fecha_final_de_vigencia_de_la_poliza":
                salida.append(
                    Hallazgo(
                        donde, f"La fecha {f:%d/%m/%Y} es del futuro.", "Revise el año y el mes."
                    )
                )
            if not como_plantilla:
                salida.append(
                    Hallazgo(
                        donde,
                        f"«{_texto(valor)}» es una fecha, pero no va como en la plantilla "
                        "(AAAA-MM-DD).",
                        f"Escríbala {f:%Y-%m-%d}.",
                        AVISO,
                    )
                )
        inicio = fechas.get("Fecha_de_inicio_de_vigencia_de_la_poliza")
        fin = fechas.get("Fecha_final_de_vigencia_de_la_poliza")
        evento = fechas.get("Fecha_de_ocurrencia_evento")
        if inicio and fin and inicio > fin:
            salida.append(
                Hallazgo(
                    f"Vigencia de la póliza (fila {n})",
                    f"Empieza el {inicio:%d/%m/%Y} y termina antes, el {fin:%d/%m/%Y}.",
                    "Revise las dos fechas de la póliza.",
                )
            )
        elif inicio and fin and evento and not (inicio <= evento <= fin):
            salida.append(
                Hallazgo(
                    f"Fecha_de_ocurrencia_evento (fila {n})",
                    f"El evento ({evento:%d/%m/%Y}) cae fuera de la vigencia de la póliza "
                    f"({inicio:%d/%m/%Y} a {fin:%d/%m/%Y}).",
                    "Revise las fechas o la póliza.",
                    AVISO,
                )
            )
        hora = _texto(celdas.get("Hora_aceptacion"))
        if hora and not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d(:[0-5]\d)?", hora):
            salida.append(
                Hallazgo(
                    f"Hora_aceptacion (fila {n})",
                    f"«{hora}» no es una hora.",
                    "Escríbala en 24 horas: HH:MM.",
                )
            )


# ─── El de servicios ───────────────────────────────────────────────────────


def _numero(valor: Any) -> float | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = _texto(valor).replace(" ", "")
    if not texto:
        return None
    # «35100», «35100.00» o «35.100,00»: el punto de miles solo si hay coma decimal.
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def _soat_de(cups: str) -> list[str]:
    from app.services.cups_soat_service import homologar_cups_a_soat

    vistos: list[str] = []
    for m in homologar_cups_a_soat(cups):
        s = str(m.get("soat") or "").strip()
        if s and s not in vistos:
            vistos.append(s)
    return vistos


def revisar_ser(hoja: _Hoja, salida: list) -> tuple[set[str], set[str], float]:
    """Revisa el de servicios. Devuelve (facturas, NIT y total facturado), para los cruces."""
    agrupados: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    facturas: set[str] = set()
    nits: set[str] = set()
    total = 0.0

    def nota(donde: str, que: str, como: str, n: int, nivel: str = ERROR) -> None:
        agrupados[(donde, que, como, nivel)].append(n)

    for n, c in hoja.filas:
        factura = _texto(c.get("NUM_FACTURA"))
        nit = _texto(c.get("NIT_PRESTADOR"))
        if factura:
            facturas.add(factura)
        if nit:
            nits.add(nit)
        for clave, valor in (("NUM_FACTURA", factura), ("NIT_PRESTADOR", nit)):
            if not valor:
                nota(clave, "Está vacío.", "Escríbalo en cada fila.", n)

        cantidad = _numero(c.get("Cantidad_de_servicios"))
        if cantidad is None or cantidad <= 0:
            nota(
                "Cantidad_de_servicios",
                "No es una cantidad mayor que cero.",
                "Escriba cuántos servicios son.",
                n,
            )
        valores = {}
        for clave in (
            "Valor_unitario_facturado",
            "Valor_unitario_reclamado",
            "Valor_total_facturado",
            "Valor_total_reclamado",
        ):
            v = _numero(c.get(clave))
            if v is None or v < 0:
                nota(clave, "No es un valor en pesos.", "Escriba el valor, sin puntos ni $.", n)
            valores[clave] = v
        if valores["Valor_total_facturado"] is not None:
            total += valores["Valor_total_facturado"]
        if cantidad and cantidad > 0:
            for unitario, total_col in (
                ("Valor_unitario_facturado", "Valor_total_facturado"),
                ("Valor_unitario_reclamado", "Valor_total_reclamado"),
            ):
                u, t = valores[unitario], valores[total_col]
                if u is not None and t is not None and abs(u * cantidad - t) > _TOL:
                    nota(
                        total_col,
                        f"No da la cuenta: la cantidad por el {unitario} no es el total.",
                        "Revise la cantidad, el valor unitario y el total.",
                        n,
                    )
        for unitario, facturado in (
            ("Valor_unitario_reclamado", "Valor_unitario_facturado"),
            ("Valor_total_reclamado", "Valor_total_facturado"),
        ):
            r, f = valores[unitario], valores[facturado]
            if r is not None and f is not None and r - f > _TOL:
                nota(
                    unitario,
                    f"Es mayor que el {facturado}.",
                    "Lo reclamado no puede pasar de lo facturado.",
                    n,
                )

        if not _texto(c.get("Descripcion_del_servicio_o_elemento_reclamado")):
            nota(
                "Descripcion_del_servicio_o_elemento_reclamado",
                "Está vacía.",
                "Póngale la descripción de la factura.",
                n,
                AVISO,
            )
        tipo = _texto(c.get("Tipo_de_servicio"))
        if not tipo:
            nota("Tipo_de_servicio", "Está vacío.", "Escriba el tipo de servicio.", n, AVISO)
        cups = _texto(c.get("Codificacion_CUPS"))
        codigo = _texto(c.get("Codigo_del_servicio"))
        if tipo == TIPO_CON_SOAT and cups:
            soats = _soat_de(cups)
            if not soats:
                nota(
                    "Codigo_del_servicio",
                    f"El CUPS {cups} no está en la tabla oficial CUPS→SOAT del motor: el "
                    "código SOAT no se pudo comprobar.",
                    "Confírmelo a mano.",
                    n,
                    AVISO,
                )
            elif codigo not in soats:
                esperado = soats[0] if len(soats) == 1 else " o ".join(soats)
                que = (
                    f"Está vacío; para el CUPS {cups} la tabla oficial CUPS→SOAT da {esperado}."
                    if not codigo
                    else f"Dice {codigo}; para el CUPS {cups} la tabla oficial CUPS→SOAT da "
                    f"{esperado} (AD-30)."
                )
                nota("Codigo_del_servicio", que, f"Ponga {esperado}.", n)
        elif not codigo:
            nota(
                "Codigo_del_servicio",
                "Está vacío.",
                "Escriba el código del servicio o del medicamento.",
                n,
                AVISO,
            )

    for (donde, que, como, nivel), filas in agrupados.items():
        salida.append(Hallazgo(f"{donde} ({_filas(filas)})", que, como, nivel))
    if len(facturas) > 1:
        salida.append(
            Hallazgo(
                "NUM_FACTURA",
                f"Trae {len(facturas)} facturas distintas: {', '.join(sorted(facturas))}.",
                "Un archivo de servicios es de una sola factura.",
            )
        )
    if len(nits) > 1:
        salida.append(
            Hallazgo(
                "NIT_PRESTADOR",
                f"Trae {len(nits)} NIT distintos: {', '.join(sorted(nits))}.",
                "Todas las filas son del mismo prestador.",
            )
        )
    return facturas, nits, total


# ─── El cruce con el RIPS ──────────────────────────────────────────────────


def _meses_atras(hoy: date, cuantos: int) -> list[str]:
    anio, mes, salida = hoy.year, hoy.month, []
    for _ in range(cuantos):
        salida.append(f"{anio:04d}{mes:02d}")
        anio, mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
    return salida


def _rips(ruta: Path) -> dict:
    for codificacion in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return json.loads(ruta.read_text(encoding=codificacion))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, se dice
    raise ValueError("el RIPS no se pudo leer como JSON")


def _servicios_del_rips(datos: dict) -> list[tuple[str, float]]:
    """(CUPS o código, valor) de cada servicio del RIPS."""
    salida = []
    for usuario in datos.get("usuarios") or []:
        for lista in (usuario.get("servicios") or {}).values():
            for s in lista or []:
                codigo = str(
                    s.get("codProcedimiento")
                    or s.get("codConsulta")
                    or s.get("codTecnologiaSalud")
                    or ""
                ).strip()
                salida.append((codigo, _numero(s.get("vrServicio")) or 0.0))
    return salida


def cruzar_con_el_rips(
    factura: str,
    total_ser: float,
    servicios_ser: int,
    cups_ser: set[str],
    hoy: date,
    raiz: str | None,
    salida: list,
) -> str:
    """Compara lo facturado en el de servicios con el RIPS de la factura en el servidor de
    facturación electrónica (`rips_localizador`, el buscador del motor: va directo a la
    carpeta, mes por mes). Devuelve "" si cruzó, o por qué no se pudo."""
    from app.services import rips_localizador as rl

    ubicado = rl.localizar_en(factura, _meses_atras(hoy, MESES_ATRAS), raiz)
    if not ubicado.encontrado:
        return ubicado.problema or "no se encontró el RIPS de la factura en el servidor"
    try:
        servicios = _servicios_del_rips(_rips(Path(ubicado.ruta)))
    except (OSError, ValueError) as e:
        return f"el RIPS de {factura} no se pudo leer ({e})"
    total_rips = sum(v for _c, v in servicios)
    if abs(total_rips - total_ser) > _TOL:
        salida.append(
            Hallazgo(
                "Valor_total_facturado (todas las filas)",
                f"El de servicios suma ${total_ser:,.0f} y el RIPS de {factura} suma "
                f"${total_rips:,.0f}.".replace(",", "."),
                "Revise que estén todos los servicios del RIPS, una sola vez.",
            )
        )
    if len(servicios) != servicios_ser:
        salida.append(
            Hallazgo(
                "Servicios",
                f"El de servicios trae {servicios_ser} filas y el RIPS, {len(servicios)} "
                "servicios.",
                "Puede ser correcto si juntó servicios iguales en una fila; si no, revise "
                "cuál falta o sobra.",
                AVISO,
            )
        )
    cups_rips = {c for c, _v in servicios if c}
    sobran = sorted(cups_ser - cups_rips)
    if sobran:
        salida.append(
            Hallazgo(
                "Codificacion_CUPS",
                f"No están en el RIPS de la factura: {', '.join(sobran)}.",
                "Revise el código.",
                AVISO,
            )
        )
    return ""


# ─── Todo junto ────────────────────────────────────────────────────────────


def revisar(
    fur: bytes | None = None,
    ser: bytes | None = None,
    *,
    nombre_fur: str = "FUR",
    nombre_ser: str = "FUR de servicios",
    hoy: date | None = None,
    cruzar_rips: bool = True,
    raiz_net22: str | None = None,
) -> Revision:
    """La revisión de lo que se suba: el FUR, el de servicios o los dos.

    `ArchivoMalo` si un archivo no se puede abrir. `raiz_net22`: otra raíz del servidor de
    facturación (las pruebas); sin ella, la del motor (`config/facturacion_electronica_root.txt`)."""
    if fur is None and ser is None:
        raise ArchivoMalo("Suba el FUR, el FUR de servicios o los dos.")
    hoy = hoy or date.today()
    r = Revision()
    facturas_fur: set[str] = set()
    nits_fur: set[str] = set()

    if fur is not None:
        hoja = _leer_hoja(_abrir(fur, nombre_fur), HOJA_FUR, TITULOS_FUR, "FUR", r.fur)
        _guardados_como_numero(hoja, r.fur)
        revisar_fur(hoja, hoy, r.fur)
        facturas_fur = {_texto(c.get("NUM_FACTURA")) for _n, c in hoja.filas} - {""}
        nits_fur = {_texto(c.get("NIT_PRESTADOR")) for _n, c in hoja.filas} - {""}
        r.revisado += [
            f"FUR: la hoja «{HOJA_FUR}» y sus {len(TITULOS_FUR)} títulos, en el orden de la "
            "plantilla.",
            "FUR: renglones vacíos en medio y datos guardados como número.",
            "FUR: las fechas (que lo sean, que no sean del futuro y la vigencia de la póliza) "
            "y la hora.",
        ]
        r.no_revisado.append(
            "FUR: los valores permitidos de cada campo (tipo de documento, naturaleza del "
            "evento, condición de la víctima…) y cuáles son obligatorios. El motor no tiene el "
            "diccionario oficial del FUR; con él se agregan."
        )
        if facturas_fur:
            r.factura = sorted(facturas_fur)[0]
        if nits_fur:
            r.nit = sorted(nits_fur)[0]

    if ser is not None:
        hoja = _leer_hoja(_abrir(ser, nombre_ser), HOJA_SER, TITULOS_SER, "FUR de servicios", r.ser)
        _guardados_como_numero(hoja, r.ser)
        facturas, nits, total = revisar_ser(hoja, r.ser)
        r.servicios = len(hoja.filas)
        r.valor = total
        r.revisado += [
            f"FUR de servicios: la hoja «{HOJA_SER}» y sus {len(TITULOS_SER)} títulos (AD-28).",
            "FUR de servicios: cantidad por valor unitario igual al total, y lo reclamado sin "
            "pasar de lo facturado.",
            "FUR de servicios: el código SOAT de consultas y procedimientos, con la tabla "
            "oficial CUPS→SOAT del motor (AD-30).",
        ]
        if len(facturas) == 1:
            r.factura = next(iter(facturas))
        if len(nits) == 1 and not r.nit:
            r.nit = next(iter(nits))

        if fur is not None:
            r.revisado.append("Que el FUR y el de servicios sean de la misma factura y NIT.")
            if facturas and facturas_fur and not facturas & facturas_fur:
                r.cruce.append(
                    Hallazgo(
                        "NUM_FACTURA",
                        f"El FUR es de {', '.join(sorted(facturas_fur))} y el de servicios, de "
                        f"{', '.join(sorted(facturas))}.",
                        "Suba los dos de la misma factura.",
                    )
                )
            if nits and nits_fur and not nits & nits_fur:
                r.cruce.append(
                    Hallazgo(
                        "NIT_PRESTADOR",
                        f"El FUR dice {', '.join(sorted(nits_fur))} y el de servicios, "
                        f"{', '.join(sorted(nits))}.",
                        "Es el mismo prestador en los dos.",
                    )
                )

        if not cruzar_rips:
            r.no_revisado.append("El cruce con el RIPS: no se pidió.")
        elif len(facturas) != 1:
            r.no_revisado.append("El cruce con el RIPS: el de servicios no trae una sola factura.")
        else:
            cups = {_texto(c.get("Codificacion_CUPS")) for _n, c in hoja.filas} - {""}
            porque = cruzar_con_el_rips(
                r.factura, total, len(hoja.filas), cups, hoy, raiz_net22, r.cruce
            )
            if porque:
                r.no_revisado.append(f"El cruce con el RIPS: {porque}")
            else:
                r.revisado.append(
                    f"Que lo facturado sume lo mismo que el RIPS de {r.factura}, en el servidor "
                    "de facturación electrónica."
                )
    return r
