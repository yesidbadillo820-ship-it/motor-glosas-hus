"""La cuenta de una glosa de tarifa, escrita por el motor (30-09-2026).

Aprobado por Yesid después de la batería de prueba de la IA («Tarifas: el
motor pone la cuenta»). En los escritos de tarifa de la batería (B16, B25, B29,
B31) la IA nunca escribió la cuenta: copiaba una plantilla que negaba el
contrato o decía «SOAT PLENO», y el motor los frenaba con «el motor liquidó el
CUPS y el escrito no exhibe ninguna de esas cifras». Aquí la cuenta la pone el
motor, con sus datos, y la IA no la toca.

SOLO CON CIFRAS COMPROBADAS (mandamientos 3 y 10). La cuenta sale de
`info_tarifa` —lo mismo que muestra el recuadro de tarifa— y únicamente cuando
el valor pactado se lee directo del anexo del contrato cargado en la base:
tarifa de VALOR FIJO, renglón que no se contradice a sí mismo y con número de
contrato. No se escribe nunca:

- con una tarifa «SOAT −X %» sin la base SOAT del servicio: ahí
  `evaluar_glosa_tarifa` saca la base de lo facturado, y «lo pactado» sale
  igual a lo facturado por construcción;
- con el catálogo oficial cuando no hay contrato (tarifa propia del HUS o
  SOAT): eso no es un valor pactado;
- con un facturado supuesto: lo facturado y lo reconocido entran solo si la
  glosa (o el PDF) los trae escritos.

LO QUE DECIDE EL AUDITOR (mandamiento 9). Si la cuenta le da la razón a la
entidad —se facturó más de lo pactado, o la entidad ya reconoció lo pactado—, el
motor no escribe esas cifras en un escrito que pide el levantamiento: le avisa
al auditor con la diferencia y deja la decisión en él.

LA FECHA Y EL CONTRATO (revisión del 30-09). La fila del anexo sola no basta:
la base no filtra por vigencia, y un anexo vencido o el de otro contrato del
mismo pagador contradecían la premisa del mismo párrafo («NO EXISTE TARIFA
PACTADA APLICABLE AL PERÍODO… CONSTA EN EL ANEXO DE ESE CONTRATO: $ 45.000»).
Se exige la fecha del servicio, un contrato de la malla vigente a esa fecha con
el mismo número que la fila, y que la fecha caiga en la vigencia de la fila.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


def _normalizado(numero: str) -> str:
    return "".join(c for c in str(numero or "").upper() if c.isalnum())


@dataclass(frozen=True)
class CuentaDeTarifa:
    """Lo que el motor sabe de la plata de una glosa de tarifa."""

    aviso: str  # lo que se le dice al auditor; vacío si nada
    decide_el_auditor: bool  # la cuenta favorece a la entidad: el motor no concluye
    contrato: str = ""  # el número, tal como lo trae el anexo cargado
    servicio: str = ""  # «DEL SERVICIO … (CÓDIGO …)»
    vigencia: str = ""  # «, CON VIGENCIA DEL … AL …» o vacío
    pactado: float = 0.0
    comparaciones: tuple[str, ...] = ()  # lo facturado y lo reconocido, si se leyeron

    @property
    def parrafo(self) -> str:
        """Lo que va en el escrito; vacío si no va nada."""
        return self.texto()

    def texto(self, contrato_ya_nombrado: str = "") -> str:
        """La cuenta, sin repetir el contrato si la frase anterior ya lo nombró.

        La premisa de la malla escribe «S13103104958» y el anexo de la base
        «S-13-1-03-1-04958»: el mismo contrato escrito de dos maneras en el
        mismo párrafo. Si es el mismo, se dice «ese contrato».
        """
        if self.decide_el_auditor or self.pactado <= 0:
            return ""
        mismo = bool(self.contrato) and _normalizado(self.contrato) in _normalizado(
            contrato_ya_nombrado
        )
        donde = (
            "EN EL ANEXO TARIFARIO DE ESE CONTRATO"
            if mismo
            else f"EN EL CONTRATO {self.contrato.upper()}{self.vigencia}"
        )
        frases = [f"LA TARIFA {self.servicio} CONSTA {donde}: {_pesos(self.pactado)}."]
        return " ".join(frases + list(self.comparaciones))


def _pesos(valor: float) -> str:
    return "$ " + f"{int(round(valor)):,}".replace(",", ".")


def _fecha(iso) -> str:
    """«2026-04-15» o «2026-04-15T00:00:00» → «15-04-2026». Vacío si no se lee."""
    texto = str(iso or "")[:10]
    partes = texto.split("-")
    if len(partes) == 3 and all(p.isdigit() for p in partes):
        return f"{partes[2]}-{partes[1]}-{partes[0]}"
    return ""


def _es_del_catalogo_oficial(tarifa: dict) -> bool:
    """El respaldo de `tarifas_oficiales.tarifa_a_banner_dict`: no es un contrato."""
    fuente = str(tarifa.get("fuente_archivo") or "").strip().upper()
    return fuente.startswith("CATÁLOGO OFICIAL") or fuente.startswith("CATALOGO OFICIAL")


def _una_fecha(valor) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "")[:10]
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def _es_del_contrato_vigente(tarifa: dict, eps: str, fecha_servicio) -> bool:
    """¿La fila del anexo es del contrato de la malla que regía el día del servicio?"""
    dia = _una_fecha(fecha_servicio)
    if dia is None or not eps:
        return False
    try:
        from app.services.malla_contractual import _clave_numero, vigente

        contrato = vigente(eps, dia)
    except Exception:  # noqa: BLE001 — sin la malla no se afirma nada
        return False
    if contrato is None:
        return False
    de_la_fila = _clave_numero(str(tarifa.get("contrato_numero") or ""))
    de_la_malla = _clave_numero(contrato.numero or "")
    if len(de_la_fila) < 6 or not de_la_malla:
        return False
    if de_la_fila not in de_la_malla and de_la_malla not in de_la_fila:
        return False
    desde, hasta = (
        _una_fecha(tarifa.get("vigencia_desde")),
        _una_fecha(tarifa.get("vigencia_hasta")),
    )
    return not ((desde and dia < desde) or (hasta and dia > hasta))


def _pactado(info_tarifa: dict) -> float:
    tarifa = info_tarifa.get("tarifa") or {}
    try:
        return float(info_tarifa.get("valor_pactado_calc") or tarifa.get("valor_pactado") or 0)
    except (TypeError, ValueError):
        return 0.0


def tarifa_pactada_comprobada(
    info_tarifa: dict | None, *, eps: str = "", fecha_servicio=None
) -> bool:
    """¿El valor pactado se leyó del anexo del contrato que regía ese día?

    Lo que hace falta para escribir en un escrito «la tarifa pactada es $ X»:
    tarifa de VALOR FIJO (con «SOAT −X %» sin la base del servicio, lo pactado
    sale de lo facturado), renglón que no se contradice, que no sea el
    catálogo oficial, con número de contrato, y que ese contrato sea el de la
    malla vigente el día del servicio, con la fecha dentro de la vigencia del
    renglón. Lo usan la cuenta de abajo y el texto fijo «COINCIDE EXACTAMENTE
    CON LA TARIFA PACTADA» (aprobado por Yesid el 01-10-2026).
    """
    if not isinstance(info_tarifa, dict) or not info_tarifa.get("encontrada"):
        return False
    tarifa = info_tarifa.get("tarifa") or {}
    if not isinstance(tarifa, dict):
        return False
    if str(tarifa.get("tipo_tarifa") or "VALOR_FIJO").upper() != "VALOR_FIJO":
        return False
    if info_tarifa.get("tarifa_verificada") is False or _es_del_catalogo_oficial(tarifa):
        return False
    contrato_up = str(tarifa.get("contrato_numero") or "").strip().upper()
    if (
        not contrato_up
        or "SIN CONTRATO" in contrato_up
        or "VIGENCIA TERMINADA" in contrato_up
        or "SIN NÚMERO" in contrato_up
        or "NO CITAR" in contrato_up
    ):
        return False
    if not _es_del_contrato_vigente(tarifa, eps, fecha_servicio):
        return False
    return _pactado(info_tarifa) > 0


def cuenta_de_tarifa(
    info_tarifa: dict | None,
    codigo_glosa: str,
    *,
    eps: str = "",
    fecha_servicio=None,
    valor_objetado=None,
) -> CuentaDeTarifa | None:
    """La cuenta de la glosa, o None si el motor no tiene cifras comprobadas."""
    if not str(codigo_glosa or "").strip().upper().startswith("TA"):
        return None
    if not tarifa_pactada_comprobada(info_tarifa, eps=eps, fecha_servicio=fecha_servicio):
        return None
    tarifa = info_tarifa.get("tarifa") or {}
    contrato = str(tarifa.get("contrato_numero") or "").strip()
    contrato_up = contrato.upper()
    pactado = _pactado(info_tarifa)

    def _leido(clave: str) -> float:
        try:
            return float(info_tarifa.get(clave) or 0)
        except (TypeError, ValueError):
            return 0.0

    facturado = 0.0 if info_tarifa.get("facturado_asumido") else _leido("valor_facturado")
    reconocido = _leido("valor_reconocido")
    try:
        from app.utils.moneda import parse_valor_cop

        objetado = float(parse_valor_cop(valor_objetado) or 0) if valor_objetado else 0.0
    except Exception:  # noqa: BLE001
        objetado = 0.0
    # Un peso, como `tarifa_lookup_service._recomendacion`: con el 0,5 % una
    # factura de $17.080 contra $17.000 salía «ES EL PACTADO» (revisión 30-09).
    tolerancia = 1.0
    # Lo facturado que el texto trae puede ser el total del renglón (3 × $17.000
    # = $51.000) y no el valor unitario pactado: esa diferencia no es de tarifa.
    if facturado > pactado + tolerancia:
        veces = facturado / pactado
        if (objetado > 0 and facturado - pactado > objetado + tolerancia) or (
            veces >= 2 and abs(veces - round(veces)) < 0.005
        ):
            facturado = 0.0

    codigo = str(tarifa.get("codigo_cups") or "").strip()
    descripcion = str(tarifa.get("descripcion") or "").strip().upper()
    servicio = f"DEL SERVICIO {descripcion}" if descripcion else "DEL SERVICIO"
    if codigo:
        servicio += f" (CÓDIGO {codigo})"
    desde, hasta = _fecha(tarifa.get("vigencia_desde")), _fecha(tarifa.get("vigencia_hasta"))
    vigencia = f", CON VIGENCIA DEL {desde} AL {hasta}" if desde and hasta else ""
    # La ficha a veces trae la palabra dentro del número («CONTRATO S-13-…»).
    if contrato_up.startswith("CONTRATO "):
        contrato = contrato[len("CONTRATO ") :].strip()

    comparaciones: list[str] = []
    a_favor_de_la_entidad: list[str] = []
    if facturado > 0:
        if facturado > pactado + tolerancia:
            a_favor_de_la_entidad.append(
                f"se facturaron {_pesos(facturado)} y lo pactado es {_pesos(pactado)}: "
                f"la diferencia, {_pesos(facturado - pactado)}, favorece a la entidad"
            )
        elif facturado < pactado - tolerancia:
            comparaciones.append(
                f"EL VALOR FACTURADO, {_pesos(facturado)}, ES INFERIOR AL PACTADO."
            )
        else:
            comparaciones.append(f"EL VALOR FACTURADO, {_pesos(facturado)}, ES EL PACTADO.")
    if reconocido > 0:
        if reconocido < pactado - tolerancia:
            comparaciones.append(
                f"LA ENTIDAD RECONOCIÓ {_pesos(reconocido)}, "
                f"{_pesos(pactado - reconocido)} POR DEBAJO DE LO PACTADO."
            )
        else:
            a_favor_de_la_entidad.append(
                f"la entidad ya reconoció {_pesos(reconocido)} y lo pactado es {_pesos(pactado)}"
            )
        # Sin lo facturado a la vista, lo reconocido más lo objetado dice cuánto
        # se cobró. Solo para avisar: esa suma no se escribe en el escrito.
        if (
            facturado <= 0
            and objetado > 0
            and reconocido < pactado - tolerancia
            and reconocido + objetado > pactado + tolerancia
        ):
            a_favor_de_la_entidad.append(
                f"la entidad reconoció {_pesos(reconocido)} y objetó {_pesos(objetado)}: lo "
                f"cobrado pasa lo pactado ({_pesos(pactado)}) en "
                f"{_pesos(reconocido + objetado - pactado)}"
            )

    if a_favor_de_la_entidad:
        return CuentaDeTarifa(
            aviso=(
                "La cuenta del motor con el contrato "
                f"{contrato}: " + "; ".join(a_favor_de_la_entidad) + ". El escrito no lleva "
                "esas cifras. Decida si se acepta esa parte o si hay cómo sustentar el mayor "
                "valor, antes de radicar."
            ),
            decide_el_auditor=True,
        )
    return CuentaDeTarifa(
        aviso="",
        decide_el_auditor=False,
        contrato=contrato,
        servicio=servicio,
        vigencia=vigencia,
        pactado=pactado,
        comparaciones=tuple(comparaciones),
    )
