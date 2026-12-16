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

- con una tarifa «SOAT −X %» sin la base SOAT 2026 comprobada. Desde el
  05-10-2026 (aprobado por Yesid) la base sale de la Circular 047 —un solo
  código SOAT con tarifa directa para el CUPS— y solo cuando el análisis
  comprueba que el servicio es de 2026 (`base_soat_comprobada`). Antes salía
  de lo facturado, y «lo pactado» daba lo mismo que lo facturado;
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

import re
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
    # La base SOAT 2026 comprobada (`base_soat_comprobada`), en las filas «SOAT
    # ± X %»; None en las de valor fijo.
    soat: dict | None = None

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
        if self.soat:
            return " ".join([self._la_cuenta_soat(mismo)] + list(self.comparaciones))
        donde = (
            "EN EL ANEXO TARIFARIO DE ESE CONTRATO"
            if mismo
            else f"EN EL CONTRATO {self.contrato.upper()}{self.vigencia}"
        )
        frases = [f"LA TARIFA {self.servicio} CONSTA {donde}: {_pesos(self.pactado)}."]
        return " ".join(frases + list(self.comparaciones))

    def _la_cuenta_soat(self, mismo: bool) -> str:
        """«SE PACTÓ COMO SOAT MENOS 15 %… CÓDIGO 19290, DE 1,81 UVB…» (05-10-2026)."""
        s = self.soat or {}
        factor = float(s.get("factor_pct") or 0.0)
        como = f"SOAT {'MENOS' if factor < 0 else 'MÁS'} {_porcentaje(abs(factor))} %"
        donde = (
            "EN ESE CONTRATO" if mismo else f"EN EL CONTRATO {self.contrato.upper()}{self.vigencia}"
        )
        ajuste = "EL DESCUENTO" if factor < 0 else "EL AJUSTE"
        if s.get("codigo_region"):
            # P-121 (09-12-2026): la radiografía comparativa es su región más el 21106,
            # que dice «al valor de la región agregar»; la cuenta va a la vista.
            codigo = (
                f"A LOS CÓDIGOS SOAT {s['codigo_region']} Y 21106, QUE SE SUMAN PORQUE EL "
                "21106 DICE «AL VALOR DE LA REGIÓN AGREGAR»: "
                f"{_uvb(s.get('uvb_region'))} + {_uvb(s.get('uvb_comparativa'))} = "
                f"{_uvb(s.get('uvb'))} UVB"
            )
        else:
            codigo = f"AL CÓDIGO SOAT {s.get('codigo_soat')}, DE {_uvb(s.get('uvb'))} UVB"
        return (
            f"LA TARIFA {self.servicio} SE PACTÓ {donde} COMO {como}. EN EL MANUAL "
            "TARIFARIO SOAT 2026 (CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD) "
            f"ESE SERVICIO CORRESPONDE {codigo}: CON LA UVB DE $ 12.110 SON "
            f"{_pesos(float(s.get('valor_pleno') or 0))}, AJUSTADO A LA CENTENA MÁS PRÓXIMA, "
            f"Y CON {ajuste} PACTADO, TAMBIÉN A LA CENTENA, {_pesos(self.pactado)}."
        )


def _pesos(valor: float) -> str:
    return "$ " + f"{int(round(valor)):,}".replace(",", ".")


def _porcentaje(valor: float) -> str:
    """15.0 → «15»; 12.5 → «12,5»."""
    return f"{valor:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _uvb(valor) -> str:
    """1.81 → «1,81»; 0.791 → «0,791»: la cifra oficial entera, con coma decimal.

    Ocho CUPS tienen la UVB con tres decimales; con dos, el escrito citaba mal
    la cifra de la Circular (revisión de la cuenta SOAT, 05-10-2026).
    """
    try:
        texto = f"{float(valor):.3f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(valor or "")
    if "." in texto and len(texto.split(".")[1]) == 1:
        texto += "0"
    return texto.replace(".", ",")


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
    # DOS CONTRATOS A LA VEZ (05-10-2026). COOSALUD tiene el subsidiado y el
    # contributivo vigentes al mismo tiempo, y `vigente` escoge uno: una fila
    # del otro no pasa, y su cuenta no sale. Se probó aceptar cualquiera de los
    # dos y la revisión mostró por qué no: el párrafo nombraba dos contratos
    # para el mismo servicio, y con «COOSALUD SUBSIDIADO» aceptaba una fila del
    # contributivo. Sin saber el régimen del paciente no se escoge: no hay
    # cuenta. Arreglarlo es que `vigente` use el régimen (pendiente).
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
    if not _fila_del_contrato_que_regia(info_tarifa, tarifa, eps, fecha_servicio):
        return False
    return _pactado(info_tarifa) > 0


def _fila_del_contrato_que_regia(info_tarifa: dict, tarifa: dict, eps: str, fecha_servicio) -> bool:
    """Fila que no se contradice, que no es el catálogo, con número de contrato,
    del contrato de la malla que regía el día del servicio."""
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
    return _es_del_contrato_vigente(tarifa, eps, fecha_servicio)


def _el_contrato_que_no_regia(eps: str, fecha_servicio) -> dict | None:
    """El contrato de la entidad que el motor sabe que no regía ese día, o None.

    Lo mismo que decide el BLOQUE 1 del prompt (`glosa_ia_prompts`): con fecha, la
    malla conoce al pagador y ningún contrato suyo cubría ese día
    (`_contrato_que_no_regia`): el que terminó antes o el que empezó después.
    None si un contrato cubría el día, si la malla no conoce al pagador o si la
    malla no se puede leer: ahí todo sigue como estaba.

    Sin ninguna fecha tampoco se aparta nada. Ahí el Dispensario contesta con su
    texto fijo, que nombra el anexo del contrato 440 (`_dmbug_cubierto_por_el_
    contrato`: «sin fecha del servicio se deja pasar el texto»), y su protección
    «pide menos de lo que ya le pagaron» necesita la fila del anexo. Qué hacer
    sin ninguna fecha es la pregunta P-71, que decide Yesid.
    """
    dia = _una_fecha(fecha_servicio)
    if dia is None:
        return None
    try:
        from app.services.glosa_ia_prompts import _contrato_que_no_regia

        return _contrato_que_no_regia(eps, dia)
    except Exception:  # noqa: BLE001 — sin la malla no se aparta nada
        return None


def sin_la_fila_de_un_contrato_que_no_regia(
    info_tarifa: dict | None, *, eps: str = "", fecha_servicio=None, fecha_cierta: bool = True
) -> tuple[dict | None, str]:
    """`info_tarifa` sin la fila del anexo de un contrato que no regía, y el aviso.

    11-11-2026 (batería masiva, tanda 3: M227, M269 y M300). La base de tarifas
    no filtra por vigencia (ver el encabezado de este módulo). Con el contrato
    440 del Dispensario terminado el 30-07-2026 y una glosa radicada el
    31-08-2026, el motor le decía a la IA «Contrato vigente: SIN CONTRATO
    PACTADO» y, tres renglones más abajo, «Valor pactado: $2.651.032» y «BLOQUE
    EXTRA: TARIFA ESPECÍFICA DEL CUPS (autoritativa)… Contrato: 440-DIGSA-DMBUG-
    2025… Cita SIEMPRE el contrato». El escrito salió LISTO con «EL VALOR PACTADO
    EN EL CONTRATO 440-DIGSA-DMBUG-2025 ES DE $2.651.032». En M269 y M300 el
    bloque «EXCEDENTE FACTURADO» sacó además la cuenta con esa tarifa y la IA
    escribió «EL EXCEDENTE RECONOCIDO ES $992.892, POR LO QUE SOLO ESE MONTO ES
    LEGÍTIMO», con la recomendación ACEPTAR_PARCIAL.

    Ya estaba decidido (MG-06: con el contrato vencido la tarifa nunca se llama
    «pactada», y lo que la IA recibe del contrato sigue las condiciones del
    BLOQUE 1; DS-09: el Dispensario desde el 31-07-2026). Faltaba aplicarlo a la
    fila de la base. Cuando el motor sabe que ningún contrato de la entidad
    regía ese día (`_el_contrato_que_no_regia`), la fila del anexo se cambia por la
    tarifa del catálogo oficial, que el motor ya trata como referencia y no como
    pactada; si el catálogo no tiene el CUPS, queda como «tarifa no encontrada».
    Es el mismo camino de cuando el anexo no tiene el CUPS.

    No es una red: no toca el escrito. Cambia el dato que recibe la IA.

    Devuelve `(info_tarifa, aviso)`. Si no hay nada que apartar, la misma
    `info_tarifa` y el aviso vacío. `fecha_cierta` es si la fecha salió del
    RIPS (P-45): con solo la de radicación, el aviso le dice al auditor cómo
    conseguir la tarifa del contrato si el servicio fue anterior. Lo que se
    apartó viaja en `fila_apartada`: con ello `excedente_con_el_contrato_
    apartado` le avisa al auditor si, de haber regido el contrato, se facturó
    de más (eso lo decide él, no el motor).
    """
    if not isinstance(info_tarifa, dict) or not info_tarifa.get("encontrada"):
        return info_tarifa, ""
    tarifa = info_tarifa.get("tarifa") or {}
    if not isinstance(tarifa, dict) or _es_del_catalogo_oficial(tarifa):
        return info_tarifa, ""
    fuera = _el_contrato_que_no_regia(eps, fecha_servicio)
    if not fuera:
        return info_tarifa, ""
    motivo = f"{fuera['vinculo']} {'terminó' if fuera['termino'] else 'empezó'} el {fuera['fecha']}"

    def _numero(clave: str) -> float:
        try:
            return float(info_tarifa.get(clave) or 0)
        except (TypeError, ValueError):
            return 0.0

    # Lo facturado supuesto (igual a lo objetado) no se lleva: no se leyó.
    facturado = 0.0 if info_tarifa.get("facturado_asumido") else _numero("valor_facturado")
    reconocido = _numero("valor_reconocido")
    de_referencia = None
    try:
        from app.services.tarifa_lookup_service import referencia_del_catalogo_oficial

        for codigo in (tarifa.get("codigo_cups"), tarifa.get("codigo_ips")):
            codigo = str(codigo or "").strip()
            if codigo:
                de_referencia = referencia_del_catalogo_oficial(
                    codigo, facturado=facturado, reconocido=reconocido
                )
            if de_referencia:
                break
    except Exception:  # noqa: BLE001 — sin el catálogo, «tarifa no encontrada»
        de_referencia = None
    nueva = de_referencia or {
        "encontrada": False,
        "tarifa": None,
        "valor_facturado": facturado,
        "valor_reconocido": reconocido,
        "valor_pactado_calc": 0.0,
        "recomendacion": None,
    }
    nueva["valor_objetado"] = info_tarifa.get("valor_objetado", 0.0)
    contrato = str(tarifa.get("contrato_numero") or "").strip()
    nueva["fila_apartada"] = {
        "contrato_numero": contrato,
        "valor_pactado": _pactado(info_tarifa),
        "motivo": motivo,
        # Para el aviso de plata (`excedente_con_el_contrato_apartado`).
        "termino": bool(fuera["termino"]),
        "fecha_cierta": bool(fecha_cierta),
    }

    del_anexo = f"del anexo del contrato {contrato}" if contrato else "del anexo cargado"
    cifra = f" ({_pesos(_pactado(info_tarifa))})" if _pactado(info_tarifa) > 0 else ""
    aviso = f"La tarifa {del_anexo}{cifra} no se usó como pactada: {motivo}"
    dia = _una_fecha(fecha_servicio)
    if fecha_cierta:
        aviso += f" y el servicio es del {dia.strftime('%d/%m/%Y')} (fecha del RIPS)."
    else:
        aviso += (
            f" y la única fecha que hay es la del formulario ({dia.strftime('%d/%m/%Y')}, "
            "radicación o recepción), que no es la del servicio. Si el servicio se prestó "
            "mientras el contrato regía, revise que el RIPS de la factura esté en el "
            "expediente de radicación y vuelva a analizar: con esa fecha el motor sí usa "
            "la tarifa del contrato."
        )
    if de_referencia:
        fuente = str((de_referencia.get("tarifa") or {}).get("fuente_archivo") or "").upper()
        cual = "la tarifa institucional del HUS" if "HUS" in fuente else "la tarifa SOAT 2026"
        aviso += f" El motor siguió con {cual}, como referencia y no como pactada."
    return nueva, aviso


def excedente_con_el_contrato_apartado(info_tarifa: dict | None) -> str:
    """El aviso de plata cuando la tarifa del contrato apartado daría un excedente.

    11-11-2026 (tanda 3, M269 y M300). Con la fila del contrato vencido el motor
    recomendaba ACEPTAR_PARCIAL: lo facturado ($ 10.925.600) supera lo que
    pactaba ese contrato ($ 9.932.708). Al apartar la fila esa recomendación
    desaparece, y con solo la fecha de radicación no se sabe si el servicio se
    prestó mientras el contrato regía. Callarlo sería decidir por el auditor que
    se defiende el 100 %.

    Devuelve el texto del aviso, o vacío si no hay nada que decidir:
    - sin fila apartada, o con la fecha del servicio cierta (la del RIPS): si el
      servicio es posterior al contrato, su tarifa no aplica;
    - si el contrato empezó después de la fecha del formulario: el servicio, que
      es anterior a la radicación, tampoco pudo caer en él;
    - sin lo facturado leído de la glosa o del PDF (lo supuesto no llega aquí:
      `sin_la_fila_de_un_contrato_que_no_regia` lo deja en cero);
    - con varias unidades y sin saber si lo facturado es de una: no se compara
      el total del renglón con la tarifa de una unidad;
    - si lo facturado no supera lo que pactaba el contrato.
    """
    if not isinstance(info_tarifa, dict):
        return ""
    apartada = info_tarifa.get("fila_apartada")
    if not isinstance(apartada, dict):
        return ""
    if apartada.get("fecha_cierta") or not apartada.get("termino"):
        return ""
    try:
        pactado = float(apartada.get("valor_pactado") or 0)
        facturado = float(info_tarifa.get("valor_facturado") or 0)
        unidades = int(info_tarifa.get("unidades") or 0)
    except (TypeError, ValueError):
        return ""
    if pactado <= 0 or facturado <= pactado:
        return ""
    if unidades > 1 and not info_tarifa.get("facturado_es_unitario"):
        return ""
    return (
        f"El escrito no usa la tarifa del anexo porque {apartada.get('motivo')}, antes de "
        "la fecha del formulario. Pero esa fecha es la de radicación o recepción, no la del "
        "servicio. Si el servicio se prestó mientras ese contrato regía, lo pactado era "
        f"{_pesos(pactado)} y se facturaron {_pesos(facturado)}: la diferencia, "
        f"{_pesos(facturado - pactado)}, le daría la razón a la entidad. Revise que el RIPS "
        "de la factura esté en el expediente de radicación y vuelva a analizar."
    )


def revision_del_contrato_soat(info_tarifa: dict, *, eps: str = "", fecha_servicio=None) -> str:
    """Por qué la fila «SOAT ± X %» no sirve para la cuenta, o vacío si sirve.

    05-10-2026 (revisión de la cuenta SOAT). Antes de publicar la cifra:
    - la fila es del contrato de la malla que regía el día del servicio (lo
      mismo que se le exige a la de valor fijo);
    - el contrato pacta el SOAT en UVB: el «SOAT SMLV» (Dispensario 440,
      Positiva 525) es otra tabla, en salarios mínimos, que no está cargada;
    - el porcentaje de la fila es el de la malla: un «–5 %» escrito con guion
      largo se lee como 0, y un «15 %» sin signo como +15 %. Si no coinciden,
      no se sabe cuál rige.
    """
    tarifa = info_tarifa.get("tarifa") or {}
    dia = _una_fecha(fecha_servicio)
    if not isinstance(tarifa, dict) or dia is None:
        return "no hay fecha del servicio para revisar el contrato"
    if not _fila_del_contrato_que_regia(info_tarifa, tarifa, eps, dia):
        return (
            "la fila del anexo no es del contrato de la malla que regía el "
            f"{_fecha(dia.isoformat())}"
        )
    try:
        from app.services.malla_contractual import vigente

        contrato = vigente(eps, dia)
    except Exception:  # noqa: BLE001 — sin la malla no se afirma nada
        contrato = None
    if contrato is None:
        return "la malla no tiene el contrato de ese día"
    texto = f"{contrato.base} {contrato.tarifa_texto} {tarifa.get('modalidad') or ''}".upper()
    if "SMLV" in texto or "SMDLV" in texto or "SALARIO" in texto:
        return (
            "el contrato pacta el SOAT en salarios mínimos (SMLV), y la tabla cargada es la de UVB"
        )
    try:
        factor = float(tarifa.get("factor_ajuste") or 0.0)
    except (TypeError, ValueError):
        factor = 0.0
    if factor == 0:
        return "el anexo trae el porcentaje del contrato en cero"
    if not contrato.factor:
        return "la malla no trae el porcentaje del contrato para comprobar el del anexo"
    if abs((100 + factor) / 100 - float(contrato.factor)) > 0.0005:
        de_la_malla = (float(contrato.factor) - 1) * 100
        return (
            f"el anexo dice SOAT {'+' if factor > 0 else '−'}{_porcentaje(abs(factor))} % "
            f"y la malla dice SOAT {'+' if de_la_malla > 0 else '−'}"
            f"{_porcentaje(abs(de_la_malla))} %: no se sabe cuál rige"
        )
    return ""


def porcentaje_soat_claro(eps: str, fecha_servicio, ficha: dict | None) -> int | None:
    """El «SOAT −X %» del contrato que regía ese día, con signo (−5), o None.

    20-10-2026 (décima revisión, frente «soat-pct»). El bloque «LA CUENTA YA ESTÁ
    HECHA» le pide a la IA aplicar el −X % del contrato sobre el total SOAT, y el
    motor no le daba esa cifra. Con este porcentaje el motor hace la misma cuenta
    (`uvb.aplicar_porcentaje`, la regla de Yesid del 05-10) para saber que la
    cifra de la IA no es inventada. Solo cuando el porcentaje es claro y único:

    - hay fecha del servicio y la ficha (`glosa_ia_prompts.get_contrato`) no es
      la de «vigencia terminada» ni la de «tarifa no determinada»;
    - la malla tiene un contrato que regía ese día, y ningún otro del mismo
      pagador al mismo tiempo (COOSALUD tiene el subsidiado y el contributivo, y
      sin el régimen del paciente no se sabe cuál rige: P-06 y P-44);
    - el contrato pacta el SOAT en UVB, que es la tabla del bloque; no en
      salarios mínimos (Dispensario 440, Positiva 525);
    - el porcentaje es el mismo en la malla, en la ficha y en el catálogo
      interno. En FOMAG la malla dice −15 % y el catálogo −20 % (P-44, lo
      confirma Contratación): no se escoge.

    None en cualquier otro caso: el motor no agrega ninguna cifra.
    """
    dia = _una_fecha(fecha_servicio)
    if dia is None or not eps or not isinstance(ficha, dict):
        return None
    if ficha.get("_vigencia_vencida") or ficha.get("_tarifa_indeterminada"):
        return None
    try:
        from app.services.glosa_ia_prompts import CONTRATOS_HUS, _clave_curada
        from app.services.malla_contractual import contratos_de, vigente

        contrato = vigente(eps, dia)
        if contrato is None:
            return None
        lejos = date.max

        def _se_cruzan(otro) -> bool:
            return otro.desde <= (contrato.hasta or lejos) and contrato.desde <= (
                otro.hasta or lejos
            )

        if any(
            c is not contrato and c.pagador == contrato.pagador and _se_cruzan(c)
            for c in contratos_de(eps)
        ):
            return None
        curado = CONTRATOS_HUS.get(_clave_curada(eps) or "") or {}
    except Exception:  # noqa: BLE001 — sin la malla no se afirma nada
        return None
    texto = f"{contrato.base} {contrato.tarifa_texto}".upper()
    if "SOAT" not in texto or "SMLV" in texto or "SMDLV" in texto or "SALARIO" in texto:
        return None
    try:
        factor = float(contrato.factor or 0)
    except (TypeError, ValueError):
        return None
    if not 0 < factor < 1:
        return None
    puntos = (1 - factor) * 100
    if abs(puntos - round(puntos)) > 0.001:
        return None
    puntos = int(round(puntos))

    def _mismo_factor(otro) -> bool:
        try:
            return otro is None or abs(float(otro) - factor) < 0.0005
        except (TypeError, ValueError):
            return False

    if not _mismo_factor(ficha.get("factor")) or not _mismo_factor(curado.get("factor")):
        return None
    for escrito in (contrato.tarifa_texto, ficha.get("tarifa"), curado.get("tarifa")):
        for leido in re.findall(r"-\s*(\d{1,2}(?:[.,]\d+)?)\s*%", str(escrito or "")):
            if float(leido.replace(",", ".")) != puntos:
                return None
    return -puntos


def base_soat_comprobada(
    info_tarifa: dict | None, *, eps: str = "", fecha_servicio=None
) -> dict | None:
    """La base SOAT 2026 de una fila «SOAT ± X %», si el análisis la comprobó.

    05-10-2026 (aprobado por Yesid). La pone `glosa_service._con_la_base_soat`
    cuando el CUPS tiene una sola tarifa SOAT 2026 directa y el servicio es de
    2026. Además, lo mismo que se le exige a la de valor fijo: fila que no se
    contradice, con contrato, del contrato de la malla que regía ese día.
    El texto fijo «COINCIDE EXACTAMENTE» no la usa: sigue solo con valor fijo
    (decisión de Yesid del 01-10).
    """
    if not isinstance(info_tarifa, dict) or not info_tarifa.get("encontrada"):
        return None
    base = info_tarifa.get("base_soat_comprobada")
    tarifa = info_tarifa.get("tarifa") or {}
    if not isinstance(base, dict) or not isinstance(tarifa, dict):
        return None
    if str(tarifa.get("tipo_tarifa") or "").upper() != "SOAT_PORCENTAJE":
        return None
    # La fecha con la que se comprobó: la primera de la atención (RIPS).
    dia = _una_fecha(base.get("fecha_del_servicio")) or _una_fecha(fecha_servicio)
    if revision_del_contrato_soat(info_tarifa, eps=eps, fecha_servicio=dia):
        return None
    return base if _pactado(info_tarifa) > 0 else None


def aviso_de_la_cuenta_soat(info_tarifa: dict | None, *, eps: str = "", fecha_servicio=None) -> str:
    """Lo que el auditor tiene que saber de la cuenta SOAT, o vacío si no aplica.

    05-10-2026 (aprobado por Yesid: «si no se cumple, no calcula y lo dice»).
    Con la cuenta hecha pero la fila de un contrato que no regía ese día, la
    cuenta no va al escrito, y el recuadro lo dice.
    """
    if not isinstance(info_tarifa, dict) or not info_tarifa.get("encontrada"):
        return ""
    tarifa = info_tarifa.get("tarifa") or {}
    if str(tarifa.get("tipo_tarifa") or "").upper() != "SOAT_PORCENTAJE":
        return ""
    factor = float(tarifa.get("factor_ajuste") or 0.0)
    contrato = str(tarifa.get("contrato_numero") or "sin número").strip()
    pacto = (
        f"El contrato {contrato} pacta SOAT {'menos' if factor < 0 else 'más'} "
        f"{_porcentaje(abs(factor))} %"
        if factor
        else f"El anexo del contrato {contrato} trae la fila como «SOAT» con el porcentaje en cero"
    )
    base = info_tarifa.get("base_soat_comprobada")
    if isinstance(base, dict):
        return (
            f"{pacto}. Código SOAT {base.get('codigo_soat')} (Circular 047 de 2025): "
            f"{_uvb(base.get('uvb'))} UVB × $ 12.110 = {_pesos(float(base.get('valor_pleno') or 0))}, "
            f"a la centena. Con el {_porcentaje(abs(factor))} % "
            f"{'de descuento' if factor < 0 else 'de ajuste'}, otra vez a la centena: "
            f"{_pesos(float(base.get('pactado') or 0))}. Que el servicio es de 2026 lo dice "
            f"{base.get('origen_del_anio') or 'la fecha del servicio'}."
            + (
                ""
                if base_soat_comprobada(info_tarifa, eps=eps, fecha_servicio=fecha_servicio)
                else " Esta cuenta NO va en el escrito: la fila del anexo no es de un contrato "
                "de la malla que regía el día del servicio. Revise el contrato antes de usarla."
            )
        )
    # 28-10-2026 (P-123, segunda revisión en contra): un CUPS cuya equivalencia SOAT
    # descartó el auditor (877831 → 21403) no se manda a hacer «a mano»: eso invita a
    # liquidarlo con el código descartado. Se dice la razón del dato y nada más.
    from app.services.tarifas_oficiales import equivalencias_descartadas_de_un_cups

    descartadas = (
        []
        if info_tarifa.get("soat_2026")
        else [info_tarifa["soat_descartado"]]
        if info_tarifa.get("soat_descartado")
        else equivalencias_descartadas_de_un_cups(tarifa.get("codigo_cups"))
    )
    if descartadas:
        return f"{pacto}, y el motor no hizo la cuenta. {descartadas[0]}"
    motivo = info_tarifa.get("base_soat_motivo") or (
        ""
        if info_tarifa.get("soat_2026")
        else "el CUPS no tiene un solo código SOAT con tarifa directa en la Circular 047"
    )
    if not motivo:
        return ""
    return f"{pacto}, y el motor no hizo la cuenta: {motivo}. Hágala a mano antes de radicar."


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
    soat = base_soat_comprobada(info_tarifa, eps=eps, fecha_servicio=fecha_servicio)
    if soat is None and not tarifa_pactada_comprobada(
        info_tarifa, eps=eps, fecha_servicio=fecha_servicio
    ):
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
    # 05-10-2026: en la cuenta SOAT, menos de $ 100 es el redondeo. La cuenta
    # del motor va a la centena (regla de Yesid), y la entidad puede redondear
    # de otra manera: el escrito no reclama una diferencia de redondeo.
    if soat is not None:
        tolerancia = 100.0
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
    # 26-11-2026 (TA0201 de la HUS0000577566, FAMISANAR): las fechas del contrato
    # salen de la malla cuando la malla tiene ese contrato («Manda la malla», Yesid,
    # 26-10-2026). El anexo cargado en el PC decía hasta el 15-04-2027 y el
    # contrato firmado, hasta el 14-04-2027. Sin el contrato en la malla, las del
    # anexo, como antes.
    try:
        from app.services.malla_contractual import contrato_por_numero

        _de_la_malla = contrato_por_numero(re.sub(r"^CONTRATO\s+", "", contrato_up))
    except Exception:  # noqa: BLE001 — sin la malla, las fechas del anexo
        _de_la_malla = None
    if _de_la_malla is not None and _de_la_malla.hasta is not None:
        desde = _fecha(_de_la_malla.desde.isoformat())
        hasta = _fecha(_de_la_malla.hasta.isoformat())
    vigencia = f", CON VIGENCIA DEL {desde} AL {hasta}" if desde and hasta else ""
    # La ficha a veces trae la palabra dentro del número («CONTRATO S-13-…»).
    if contrato_up.startswith("CONTRATO "):
        contrato = contrato[len("CONTRATO ") :].strip()

    comparaciones: list[str] = []
    a_favor_de_la_entidad: list[str] = []
    # 14-10-2026 (batería b5dd0fd1, N06-C; regla de Yesid del 05-10, GL-4919): si
    # la glosa dice que lo facturado y lo reconocido son de una unidad, la cuenta
    # lo dice, y dice de cuántas unidades es lo objetado cuando la cuenta cierra
    # exacta (`glosa_service._con_las_unidades`). La incubadora de N06 decía «EL
    # VALOR FACTURADO, $ 500.000», y eran tres días. Los totales no se escriben.
    _fact_txt = (
        "EL VALOR UNITARIO FACTURADO"
        if info_tarifa.get("facturado_es_unitario")
        else "EL VALOR FACTURADO"
    )
    _rec_txt = "UN VALOR UNITARIO DE " if info_tarifa.get("reconocido_es_unitario") else ""
    try:
        _unidades = int(info_tarifa.get("unidades") or 0)
    except (TypeError, ValueError):
        _unidades = 0
    if facturado > 0:
        if facturado > pactado + tolerancia:
            a_favor_de_la_entidad.append(
                f"se facturaron {_pesos(facturado)} y lo pactado es {_pesos(pactado)}: "
                f"la diferencia, {_pesos(facturado - pactado)}, favorece a la entidad"
            )
        elif facturado < pactado - tolerancia:
            comparaciones.append(f"{_fact_txt}, {_pesos(facturado)}, ES INFERIOR AL PACTADO.")
        else:
            comparaciones.append(f"{_fact_txt}, {_pesos(facturado)}, ES EL PACTADO.")
    if reconocido > 0:
        if reconocido < pactado - tolerancia:
            comparaciones.append(
                f"LA ENTIDAD RECONOCIÓ {_rec_txt}{_pesos(reconocido)}, "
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
    if comparaciones and _unidades > 1:
        comparaciones.append(f"LO OBJETADO CORRESPONDE A {_unidades} UNIDADES.")

    if a_favor_de_la_entidad:
        return CuentaDeTarifa(
            aviso=(
                "La cuenta del motor con el contrato "
                f"{contrato}: " + "; ".join(a_favor_de_la_entidad) + ". El escrito no lleva "
                "esas cifras. Antes de radicar, revise cómo sustentar el mayor valor."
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
        soat=soat,
    )
