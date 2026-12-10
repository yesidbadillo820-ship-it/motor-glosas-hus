"""Motor de Vencimientos — capacidad del núcleo (SINAC OS).

Responde una sola pregunta, y la responde igual para todos los que la hagan:
**¿qué glosas están por vencerse, con qué urgencia, y de quién es cada una?**

Por qué existe
──────────────
El reloj del vencimiento no era del sistema: llegaba escrito en la columna
VENCE de un Excel y, si faltaba, la fila se descartaba. El semáforo tenía un
estado NEGRO para lo ya vencido y **no disparaba nada**. Eso costó tres
facturas de junio con 38 objeciones por $20.054.751, descubiertas el 22 de
julio revisando a mano — 45 días después del vencimiento.

El sistema ya tenía construido el envío de correos (`alerta_service.py`):
calcula, ordena por urgencia y arma el HTML. Estaba terminado y desconectado.
Este módulo es la pieza que faltaba en el medio.

Arquitectura
────────────
    Motor de vencimientos   ← este módulo: lógica pura, sin correo ni base
            ↓
    Clasificación por urgencia (umbrales configurables)
            ↓
    Resolución de responsables (por nivel de urgencia)
            ↓
    Canales: correo · tablero · (futuro: bot de mensajería)

Reglas de negocio como CONFIGURACIÓN, no como código
────────────────────────────────────────────────────
El auditor define quién recibe, con cuántos días y desde qué cuenta **sin
esperar un despliegue**. Los umbrales por defecto salen de la tabla que
definió el área:

    10 días → aviso preventivo
     5 días → alerta alta
     3 días → alerta crítica (era 2 hasta el 04-11-2026, PN-24)
    vencida → escalamiento

El reloj de los cinco hitos (F1 del plan único, 02-12-2026)
────────────────────────────────────────────────────────────
Al final del módulo. Mide, por factura, los cinco plazos del trámite:
radicar (22 días hábiles), formular (20), responder (15), decidir (10) y
pagar (5). Da una línea de tiempo y UN estado: el del plazo del HUS más
urgente que siga abierto. Va detrás de la bandera RELOJ_CINCO_HITOS, que
arranca apagada, y no cambia `evaluar()` ni los correos.

Falla cerrado: sin destinatarios configurados NO se envía nada, pero el
tablero sigue funcionando. Es preferible que el área vea el listado en
pantalla a que el sistema crea que avisó y no haya avisado a nadie.
"""

from __future__ import annotations

import logging
import os
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Iterable, Optional

from app.core.logging_utils import logger

# Estados en los que la glosa ya no compite contra el reloj.
ESTADOS_CERRADOS = {
    # V3 Pilar 1 (03-09-2026): radicada en el portal de la EPS. El reloj
    # INTERNO del hospital se detiene aquí — la glosa sale de las barras
    # rojas y ámbar y pasa a «En espera de EPS», donde corre un reloj
    # PASIVO que mide al pagador, no a nosotros.
    "RADICADA_EN_EPS",
    "LEVANTADA",
    "ACEPTADA",
    "CONCILIADA",
    "ARCHIVADA",
    "RESUELTA",
    "PARCIALMENTE_ACEPTADA",
    # 10-11-2026 (prueba en vivo de «Radicación y plazos»): una glosa anulada
    # no compite contra el reloj. «Mi día» y el informe de gestión ya la daban
    # por cerrada; aquí faltaba, y habría salido como vencida para siempre en
    # Vencimientos, en el Inicio y en los correos de aviso.
    "ANULADA",
}


class Urgencia(str, Enum):
    """Niveles de urgencia, de menor a mayor. El orden importa: se compara."""

    SIN_RIESGO = "SIN_RIESGO"
    PREVENTIVO = "PREVENTIVO"
    ALTA = "ALTA"
    CRITICA = "CRITICA"
    VENCIDA = "VENCIDA"


#: Orden de severidad para comparar y ordenar.
_ORDEN = {
    Urgencia.SIN_RIESGO: 0,
    Urgencia.PREVENTIVO: 1,
    Urgencia.ALTA: 2,
    Urgencia.CRITICA: 3,
    Urgencia.VENCIDA: 4,
}


def severidad(u: Urgencia) -> int:
    return _ORDEN[u]


@dataclass(frozen=True)
class Umbrales:
    """Días restantes a partir de los cuales aplica cada nivel.

    Se leen de variables de entorno para poder ajustarlos sin desplegar:
      VENCIMIENTOS_DIAS_PREVENTIVO (10) · _ALTA (5) · _CRITICA (3)

    04-11-2026, PN-24: la crítica pasa de 2 a 3 días en todas las pantallas.
    Yesid: «Todo a 3 días para tener un mejor margen de maniobra».
    """

    preventivo: int = 10
    alta: int = 5
    critica: int = 3

    @classmethod
    def desde_entorno(cls) -> "Umbrales":
        def _leer(nombre: str, defecto: int) -> int:
            try:
                v = int(str(os.getenv(nombre, "")).strip())
                return v if v >= 0 else defecto
            except (TypeError, ValueError):
                return defecto

        u = cls(
            preventivo=_leer("VENCIMIENTOS_DIAS_PREVENTIVO", 10),
            alta=_leer("VENCIMIENTOS_DIAS_ALTA", 5),
            critica=_leer("VENCIMIENTOS_DIAS_CRITICA", 3),
        )
        # Un orden invertido (crítica > alta) dejaría niveles inalcanzables y
        # el área creería estar avisada cuando no lo está.
        if not (u.critica <= u.alta <= u.preventivo):
            logger.warning(
                "[VENCIMIENTOS] umbrales incoherentes (crítica=%s alta=%s preventivo=%s): "
                "se usan los valores por defecto 3/5/10.",
                u.critica,
                u.alta,
                u.preventivo,
            )
            return cls()
        return u


def clasificar(dias_restantes: Optional[int], umbrales: Optional[Umbrales] = None) -> Urgencia:
    """Nivel de urgencia según los días que faltan.

    `None` (la glosa no trae plazo) se trata como SIN_RIESGO: no se puede
    afirmar que esté por vencerse. Que una glosa llegue sin plazo es un
    problema distinto — lo reporta `resumen()` aparte, para que no se
    esconda.
    """
    if dias_restantes is None:
        return Urgencia.SIN_RIESGO
    u = umbrales or Umbrales.desde_entorno()
    if dias_restantes < 0:
        return Urgencia.VENCIDA
    if dias_restantes <= u.critica:
        return Urgencia.CRITICA
    if dias_restantes <= u.alta:
        return Urgencia.ALTA
    if dias_restantes <= u.preventivo:
        return Urgencia.PREVENTIVO
    return Urgencia.SIN_RIESGO


def esta_en_juego(glosa: Any) -> bool:
    """¿Esta glosa todavía compite contra el reloj?

    Una glosa ya levantada, aceptada o conciliada no vence: alertar sobre
    ella es ruido, y el ruido es lo que hace que se ignoren las alertas que
    sí importan.
    """
    estado = (getattr(glosa, "estado", "") or "").strip().upper()
    if estado in ESTADOS_CERRADOS:
        return False
    wf = (getattr(glosa, "workflow_state", "") or "").strip().upper()
    return wf not in ESTADOS_CERRADOS


@dataclass
class GlosaEnRiesgo:
    """Una glosa que compite contra el reloj, con su urgencia y su dueño."""

    glosa: Any
    urgencia: Urgencia
    dias_restantes: Optional[int]

    @property
    def id(self) -> Optional[int]:
        return getattr(self.glosa, "id", None)

    @property
    def responsable(self) -> str:
        """Correo del gestor asignado, o cadena vacía si no tiene dueño."""
        return (getattr(self.glosa, "auditor_email", "") or "").strip().lower()

    def como_dict(self) -> dict:
        g = self.glosa
        # El VENCE que guardó la recepción (el del libro de Cartera): se sigue
        # mostrando como dato (PN-23), pero la fecha de la tabla es la del
        # plazo que cuenta el motor, la misma de `dias_restantes`. La regla vive
        # en `vence_para_mostrar` (02-12-2026: la usa también la Bandeja).
        from app.services.vencimiento_dinamico import desde_donde_se_conto, vence_para_mostrar

        vence, vence_cartera = vence_para_mostrar(g)
        return {
            "id": self.id,
            "factura": getattr(g, "factura", None),
            "eps": getattr(g, "eps", None),
            "codigo_glosa": getattr(g, "codigo_glosa", None),
            "valor_objetado": getattr(g, "valor_objetado", None),
            "dias_restantes": self.dias_restantes,
            "urgencia": self.urgencia.value,
            "responsable": self.responsable or None,
            "gestor": (getattr(g, "gestor_nombre", "") or "").strip() or None,
            "estado": (getattr(g, "estado", "") or "").strip() or None,
            # Hasta cuándo hay plazo. Sin fecha de recepción ni de radicación,
            # el plazo se cuenta con lo guardado, y la fecha es la de Cartera.
            "fecha_vencimiento": vence,
            "vence_cartera": vence_cartera,
            # P-95 (G-73): de qué fecha salió el plazo. Sin la de recepción se cuenta
            # desde la radicación de la factura, y la pantalla le pone el rótulo
            # «sin fecha de recepción» para que se complete.
            "plazo_contado_desde": desde_donde_se_conto(g),
            # El nombre del paciente NO viaja acá: este mismo diccionario
            # alimenta los correos, que se reenvían (Ley 1581/2012).
        }


_VALORES_RAROS: set = set()


def _avisar_valor_raro(glosa) -> None:
    """Un valor objetado que no es un número no suma, y se dice una vez por glosa.

    28-11-2026: antes se saltaba callado, y el «valor en riesgo» salía más bajo sin que
    nadie supiera por qué."""
    gid = getattr(glosa, "id", None)
    if gid in _VALORES_RAROS:
        return
    _VALORES_RAROS.add(gid)
    logging.getLogger("motor_glosas.motor_vencimientos").warning(
        f"[VENCIMIENTOS] Glosa {gid}: el valor objetado «{getattr(glosa, 'valor_objetado', None)}» "
        "no es un número; no suma en el valor en riesgo."
    )


@dataclass
class ResumenVencimientos:
    """Fotografía del riesgo por vencimiento en un momento dado."""

    en_riesgo: list[GlosaEnRiesgo] = field(default_factory=list)
    sin_plazo: int = 0
    total_evaluadas: int = 0

    def por_urgencia(self, nivel: Urgencia) -> list[GlosaEnRiesgo]:
        return [g for g in self.en_riesgo if g.urgencia is nivel]

    def desde(self, nivel: Urgencia) -> list[GlosaEnRiesgo]:
        """Las de ese nivel y todas las más urgentes."""
        piso = severidad(nivel)
        return [g for g in self.en_riesgo if severidad(g.urgencia) >= piso]

    @property
    def conteos(self) -> dict[str, int]:
        return {
            n.value: len(self.por_urgencia(n)) for n in Urgencia if n is not Urgencia.SIN_RIESGO
        }

    @property
    def valor_en_riesgo(self) -> float:
        total = 0.0
        for g in self.en_riesgo:
            try:
                total += float(getattr(g.glosa, "valor_objetado", 0) or 0)
            except (TypeError, ValueError):
                _avisar_valor_raro(g.glosa)
                continue
        return total

    @property
    def por_estado(self) -> dict[str, int]:
        """Cuántas de las que están en riesgo hay en cada estado, de más a
        menos. Para que la pantalla diga qué cuenta: aquí corren también las
        respondidas sin radicar y las ratificadas, que el Inicio no cuenta
        como «abiertas» (prueba en vivo del 10-11-2026: 6.070 contra 5.497)."""
        cuenta = Counter(
            (str(getattr(g.glosa, "estado", "") or "").strip().upper() or "SIN ESTADO")
            for g in self.en_riesgo
        )
        return dict(cuenta.most_common())

    @property
    def valor_por_urgencia(self) -> dict[str, float]:
        """Cuánta plata hay en cada nivel. Con esto la tarjeta «Glosas contra
        el reloj» no tiene que bajar la lista entera para sumar (11-11-2026)."""
        valores = {n.value: 0.0 for n in Urgencia if n is not Urgencia.SIN_RIESGO}
        for g in self.en_riesgo:
            try:
                valores[g.urgencia.value] += float(getattr(g.glosa, "valor_objetado", 0) or 0)
            except KeyError:  # adorno: lo «sin riesgo» no tiene casilla en la suma por urgencia
                continue
            except (TypeError, ValueError):
                _avisar_valor_raro(g.glosa)
                continue
        return {nivel: round(valor) for nivel, valor in valores.items()}

    def como_dict(self, con_glosas: bool = True) -> dict:
        """`con_glosas` en falso: solo las cifras, sin la lista."""
        return {
            "conteos": self.conteos,
            "valor_por_urgencia": self.valor_por_urgencia,
            "por_estado": self.por_estado,
            "total_en_riesgo": len(self.en_riesgo),
            "valor_en_riesgo": round(self.valor_en_riesgo),
            "sin_plazo": self.sin_plazo,
            "total_evaluadas": self.total_evaluadas,
            "glosas": [g.como_dict() for g in self.en_riesgo] if con_glosas else [],
        }


def evaluar(glosas: Iterable[Any], umbrales: Optional[Umbrales] = None) -> ResumenVencimientos:
    """Clasifica un conjunto de glosas y devuelve la fotografía del riesgo.

    Función PURA: no toca la base ni envía nada. Recibe objetos con
    `dias_restantes`, `estado` y `auditor_email`, y devuelve el resumen
    ordenado de la más urgente a la menos urgente.
    """
    u = umbrales or Umbrales.desde_entorno()
    resumen = ResumenVencimientos()
    for g in glosas:
        resumen.total_evaluadas += 1
        if not esta_en_juego(g):
            continue
        # 03-09-2026 (V2, Pilar 4) — el plazo se calcula EN CALIENTE contra la
        # fecha de hoy (hábiles sin festivos), no se lee de la columna: esa se
        # escribió el día del análisis y quedó congelada. La columna guardada
        # queda solo como respaldo para glosas sin fechas.
        try:
            from app.services.vencimiento_dinamico import dias_restantes_de

            dias = dias_restantes_de(g)
        except Exception:  # noqa: BLE001 — sin cálculo vivo, manda el respaldo
            dias = None
        if dias is None:
            dias = getattr(g, "dias_restantes", None)
        if dias is None:
            resumen.sin_plazo += 1
            continue
        nivel = clasificar(dias, u)
        if nivel is Urgencia.SIN_RIESGO:
            continue
        resumen.en_riesgo.append(GlosaEnRiesgo(glosa=g, urgencia=nivel, dias_restantes=dias))
    resumen.en_riesgo.sort(key=lambda x: (-severidad(x.urgencia), x.dias_restantes or 0))
    return resumen


# ─── Quién recibe qué ────────────────────────────────────────────────────


@dataclass(frozen=True)
class Destinatarios:
    """A quién le llega cada nivel de urgencia.

    Modelo de gobierno definido por el área (28-jul-2026):

      ┌─────────────┬──────────────────────────────────────────────────────┐
      │ Preventivo  │ gestor de la glosa · analista responsable            │
      │ (10 días)   │                                                      │
      ├─────────────┼──────────────────────────────────────────────────────┤
      │ Alta        │ gestor · coordinador de cartera/glosas               │
      │ (5 días)    │                                                      │
      ├─────────────┼──────────────────────────────────────────────────────┤
      │ Crítica     │ gestor · coordinador · líder financiero              │
      │ (3 días)    │                                                      │
      ├─────────────┼──────────────────────────────────────────────────────┤
      │ Vencida     │ gestor · coordinador · dirección financiera ·        │
      │             │ auditoría interna                                    │
      └─────────────┴──────────────────────────────────────────────────────┘

    Dos reglas de gobierno, no de programación:

    1. **El gestor recibe SIEMPRE sus casos**, en todos los niveles. Es quien
       puede actuar; enterarlo tarde no tiene defensa.
    2. **El escalamiento entra al superar el umbral, y no se repite.** Los
       niveles son acumulativos hacia arriba: a quien se declara en ALTA le
       llegan ALTA, CRÍTICA y VENCIDA sin necesidad de repetir su correo en
       las tres variables. Por eso el coordinador se declara UNA vez.

    Configuración (listas separadas por coma; el orden de las variables sigue
    la tabla de arriba):

      VENCIMIENTOS_CORREO_GESTOR      ¿se le avisa al gestor asignado? (1/0)
      VENCIMIENTOS_CORREO_PREVENTIVO  analista responsable
      VENCIMIENTOS_CORREO_ALTA        coordinador de cartera/glosas
      VENCIMIENTOS_CORREO_CRITICA     líder financiero
      VENCIMIENTOS_CORREO_VENCIDA     dirección financiera · auditoría interna

    La cuenta emisora (SMTP_FROM) debe ser institucional —del estilo
    `sinac.alertas@hus.gov.co`— y nunca personal: el aviso tiene que
    sobrevivir a los cambios de personas.
    """

    avisar_al_gestor: bool = True
    preventivo: tuple[str, ...] = ()
    alta: tuple[str, ...] = ()
    critica: tuple[str, ...] = ()
    vencida: tuple[str, ...] = ()

    @staticmethod
    def _lista(nombre: str) -> tuple[str, ...]:
        crudo = os.getenv(nombre, "") or ""
        return tuple(
            c.strip().lower() for c in crudo.replace(";", ",").split(",") if "@" in c.strip()
        )

    @classmethod
    def desde_entorno(cls) -> "Destinatarios":
        flag = (os.getenv("VENCIMIENTOS_CORREO_GESTOR", "1") or "").strip().lower()
        return cls(
            avisar_al_gestor=flag not in ("0", "false", "no", ""),
            preventivo=cls._lista("VENCIMIENTOS_CORREO_PREVENTIVO"),
            alta=cls._lista("VENCIMIENTOS_CORREO_ALTA"),
            critica=cls._lista("VENCIMIENTOS_CORREO_CRITICA"),
            vencida=cls._lista("VENCIMIENTOS_CORREO_VENCIDA"),
        )

    def para(self, item: GlosaEnRiesgo) -> list[str]:
        """Correos que deben enterarse de ESTA glosa, sin repetidos."""
        destinos: list[str] = []
        if self.avisar_al_gestor and item.responsable:
            destinos.append(item.responsable)
        sev = severidad(item.urgencia)
        if sev >= severidad(Urgencia.PREVENTIVO):
            destinos.extend(self.preventivo)
        if sev >= severidad(Urgencia.ALTA):
            destinos.extend(self.alta)
        if sev >= severidad(Urgencia.CRITICA):
            destinos.extend(self.critica)
        if sev >= severidad(Urgencia.VENCIDA):
            destinos.extend(self.vencida)
        vistos: set[str] = set()
        unicos: list[str] = []
        for d in destinos:
            if d and d not in vistos:
                vistos.add(d)
                unicos.append(d)
        return unicos

    @property
    def hay_alguno(self) -> bool:
        return bool(
            self.preventivo or self.alta or self.critica or self.vencida or self.avisar_al_gestor
        )

    @property
    def hay_escalamiento(self) -> bool:
        """¿Hay alguien por encima del gestor?

        Si solo se avisa al gestor, una glosa vencida le llega únicamente a
        quien la dejó vencer — que es exactamente lo que falló con las tres
        facturas de junio. El tablero lo reporta para que se vea.
        """
        return bool(self.preventivo or self.alta or self.critica or self.vencida)


def agrupar_por_destinatario(
    resumen: ResumenVencimientos, destinatarios: Optional[Destinatarios] = None
) -> dict[str, list[GlosaEnRiesgo]]:
    """Un correo por persona con TODO lo suyo, no un correo por glosa.

    Cien glosas críticas no pueden ser cien correos: eso garantiza que nadie
    los lea.
    """
    d = destinatarios or Destinatarios.desde_entorno()
    bandejas: dict[str, list[GlosaEnRiesgo]] = {}
    for item in resumen.en_riesgo:
        for correo in d.para(item):
            bandejas.setdefault(correo, []).append(item)
    return bandejas


# ─── El reloj de los cinco hitos (F1 del plan único, 02-12-2026) ─────────
#
# El plan (docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md, punto 4): «extender
# motor_vencimientos.py (hoy solo vigila la respuesta, 10/5/3) a los cinco
# plazos: radicar soportes 22 días hábiles (Res. 948/2026 art. 15, causal DE56),
# formular 20, responder 15, decidir el pagador 10, pagar 5 (Ley 1438/2011 art.
# 57). Reutiliza festivos_colombia.py. Una línea de tiempo por factura y UN
# estado tomando el hito más urgente. Bandera RELOJ_CINCO_HITOS. No cambies los
# umbrales de los correos.»
#
# Las cinco respuestas de Yesid (PU-30, 02-12-2026: «sí a las cinco»):
#   1. la fecha de la factura sale de la radicación de cuentas (CxC.Fecha); sin
#      ella, «sin fecha de la factura», sin estimar;
#   2. la respuesta cuenta con `radicado_en`, el día que se radicó ante la
#      entidad; `dictamen_generado_en` es un paso interno;
#   3. el estado único toma el plazo del HUS más urgente que siga abierto
#      (radicar o responder). Los de la entidad se ven, pero no prenden la
#      alarma del HUS;
#   4. sin fecha de pago, «sin fecha de pago», sin estimar;
#   5. la bandera arranca apagada, y los correos no cambian.
#
# Fechas entran, estados salen: nada de esto toca la base ni manda correos.
# Los días hábiles los cuenta `festivos_colombia` (el día de inicio no
# cuenta), y el último día del plazo da 0, como en `vencimiento_dinamico`.

#: La variable del .env que enciende el reloj (PU-30.5: arranca apagado).
RELOJ_CINCO_HITOS = "RELOJ_CINCO_HITOS"

#: La Res. 948 de 2026 rige desde su expedición. Lo facturado antes se radicaba
#: con la Res. 2275 de 2023, que el motor no tiene en texto.
RES_948_RIGE_DESDE = date(2026, 5, 14)

#: Días hábiles de la entidad para formular la glosa desde la radicación de la
#: factura (Ley 1438 de 2011, art. 57). Es el mismo número de la
#: extemporaneidad (`glosa_service.DIAS_HABILES_LIMITE_EXTEMPORANEA`): una prueba
#: los amarra, para no importar aquí el servicio de glosas entero.
DIAS_PARA_FORMULAR = 20
#: Días hábiles de la entidad para decidir sobre la respuesta (Ley 1438, art. 57).
DIAS_PARA_DECIDIR = 10
#: Días hábiles de la entidad para pagar lo levantado (el plan: Ley 1438, art.
#: 57). El texto del art. 57 que tiene el catálogo del motor corta esa frase con
#: «(…)»; el número sale del plan de Yesid.
DIAS_PARA_PAGAR = 5

#: Lo que puede decir cada hito.
CORRIENDO = "corriendo"  # el plazo sigue abierto
VENCIDO = "vencido"  # se acabó el plazo y no se cumplió
A_TIEMPO = "a_tiempo"  # se cumplió dentro del plazo
TARDE = "tarde"  # se cumplió, pero después del plazo
SIN_DATO = "sin_dato"  # falta la fecha con que empieza
NO_APLICA = "no_aplica"  # no hay nada que medir (p. ej., nada que pagar)
CERRADO_SIN_FECHA = "cerrado_sin_fecha"  # la glosa se cerró, pero sin la fecha
SIN_FECHA_DE_PAGO = "sin_fecha_de_pago"  # PU-30.4: el motor no guarda el pago

#: Qué estado manda cuando una factura tiene varias glosas en el mismo hito:
#: lo más grave primero.
_PESO_DEL_ESTADO = {
    VENCIDO: 0,
    CORRIENDO: 1,
    TARDE: 2,
    CERRADO_SIN_FECHA: 3,
    SIN_FECHA_DE_PAGO: 4,
    A_TIEMPO: 5,
    SIN_DATO: 6,
    NO_APLICA: 7,
}


def reloj_cinco_hitos_encendido() -> bool:
    """¿Está encendido el reloj? Solo si el .env dice 1, true, si o sí (PU-30.5)."""
    valor = (os.getenv(RELOJ_CINCO_HITOS, "") or "").strip().lower()
    return valor in ("1", "true", "si", "sí")


@dataclass(frozen=True)
class Hito:
    """Uno de los cinco plazos del trámite de una factura glosada."""

    numero: int
    clave: str
    nombre: str
    de_quien: str  # "HUS" o "ENTIDAD"
    dias_habiles: int
    desde: str  # con qué fecha empieza a correr
    hasta: str  # qué lo cumple
    fuente: str

    @property
    def es_del_hus(self) -> bool:
        return self.de_quien == "HUS"


def hitos() -> tuple[Hito, ...]:
    """Los cinco hitos, en orden. Los días de radicar y de responder salen de
    los servicios que ya los tienen (`plazo_radicacion` y `vencimiento_dinamico`),
    para que no haya dos números."""
    from app.services.plazo_radicacion import PLAZO_DIAS_HABILES
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    return (
        Hito(
            1,
            "radicar",
            "Radicar la factura con sus soportes",
            "HUS",
            PLAZO_DIAS_HABILES,
            "la expedición de la factura",
            "la radicación ante la entidad",
            "Res. 948 de 2026, art. 15",
        ),
        Hito(
            2,
            "formular",
            "La entidad formula la glosa",
            "ENTIDAD",
            DIAS_PARA_FORMULAR,
            "la radicación de la factura",
            "la recepción de la glosa",
            "Ley 1438 de 2011, art. 57",
        ),
        Hito(
            3,
            "responder",
            "El HUS responde la glosa",
            "HUS",
            DIAS_HABILES_PARA_CONTESTAR,
            "la recepción de la glosa",
            "la radicación de la respuesta ante la entidad",
            "Ley 1438 de 2011, art. 57",
        ),
        Hito(
            4,
            "decidir",
            "La entidad decide sobre la respuesta",
            "ENTIDAD",
            DIAS_PARA_DECIDIR,
            "la radicación de la respuesta",
            "la decisión de la entidad",
            "Ley 1438 de 2011, art. 57",
        ),
        Hito(
            5,
            "pagar",
            "La entidad paga lo levantado",
            "ENTIDAD",
            DIAS_PARA_PAGAR,
            "el levantamiento de la glosa",
            "el pago",
            "Ley 1438 de 2011, art. 57",
        ),
    )


def _dia(valor: Any, *, es_momento: bool = False) -> Optional[date]:
    """El día de una fecha guardada.

    Las fechas de calendario (la de la factura, la de radicación y la de
    recepción) se leen tal cual, como el informe de Gestión (PU-24). Los
    momentos que el motor guarda en hora universal (`radicado_en`,
    `fecha_decision_eps`) se pasan a Bogotá: una radicación a las 8 p. m. es de
    ese día, no del siguiente."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        if es_momento:
            from app.core.tz import TZ_BOGOTA, a_utc

            return a_utc(valor).astimezone(TZ_BOGOTA).date()
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _fecha_texto(d: Optional[date]) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def sumar_dias_habiles(inicio: date, dias: int) -> date:
    """El día hábil número `dias` después de `inicio` (el de inicio no cuenta):
    el último día del plazo."""
    from app.services.festivos_colombia import es_habil

    d, faltan = inicio, dias
    while faltan > 0:
        d += timedelta(days=1)
        if es_habil(d):
            faltan -= 1
    return d


@dataclass
class EstadoHito:
    """Cómo va un hito: su fecha de inicio, su límite y qué pasó."""

    hito: Hito
    estado: str
    inicio: Optional[date] = None
    limite: Optional[date] = None
    cumplido_en: Optional[date] = None
    #: Corriendo o vencido: lo que queda (0 = hoy es el último día; −3 = se
    #: venció hace 3 días hábiles).
    dias_restantes: Optional[int] = None
    #: Cumplido: los días hábiles que tomó.
    dias_usados: Optional[int] = None
    #: Solo para los plazos del HUS que siguen abiertos (PU-30.3).
    urgencia: Urgencia = Urgencia.SIN_RIESGO
    texto: str = ""
    #: Con varias glosas en el hito, cuántas hay en cada estado.
    cuantas: dict[str, int] = field(default_factory=dict)

    def como_dict(self) -> dict:
        h = self.hito
        return {
            "numero": h.numero,
            "clave": h.clave,
            "nombre": h.nombre,
            "de_quien": h.de_quien,
            "dias_habiles": h.dias_habiles,
            "desde": h.desde,
            "hasta": h.hasta,
            "fuente": h.fuente,
            "estado": self.estado,
            "inicio": self.inicio.isoformat() if self.inicio else None,
            "limite": self.limite.isoformat() if self.limite else None,
            "cumplido_en": self.cumplido_en.isoformat() if self.cumplido_en else None,
            "dias_restantes": self.dias_restantes,
            "dias_usados": self.dias_usados,
            "urgencia": self.urgencia.value,
            "texto": self.texto,
            "cuantas": dict(self.cuantas),
        }


def medir_hito(
    hito: Hito,
    inicio: Optional[date],
    cumplido_en: Optional[date] = None,
    *,
    hoy: Optional[date] = None,
    umbrales: Optional[Umbrales] = None,
    falta: str = "",
    cerrado: bool = False,
) -> EstadoHito:
    """Mide un hito con sus dos fechas: con la que empieza y con la que se
    cumple. Sin la de inicio no hay plazo que contar (`falta` dice cuál falta)."""
    from app.services.festivos_colombia import dias_habiles_entre

    if inicio is None:
        return EstadoHito(hito, SIN_DATO, texto=f"Sin {falta or hito.desde}.")
    limite = sumar_dias_habiles(inicio, hito.dias_habiles)
    if cumplido_en is not None:
        usados = dias_habiles_entre(inicio, cumplido_en)
        a_tiempo = usados <= hito.dias_habiles
        if a_tiempo:
            texto = f"A tiempo: {usados} de {hito.dias_habiles} días hábiles."
        elif hito.es_del_hus:
            texto = f"Tarde: {usados} días hábiles; el plazo era de {hito.dias_habiles}."
        else:
            texto = (
                f"La entidad se pasó del plazo: {usados} días hábiles; "
                f"tenía {hito.dias_habiles}, hasta el {_fecha_texto(limite)}."
            )
        return EstadoHito(
            hito,
            A_TIEMPO if a_tiempo else TARDE,
            inicio=inicio,
            limite=limite,
            cumplido_en=cumplido_en,
            dias_usados=usados,
            texto=texto,
        )
    if cerrado:
        return EstadoHito(
            hito,
            CERRADO_SIN_FECHA,
            inicio=inicio,
            limite=limite,
            texto=f"Se cerró sin la fecha de {hito.hasta}.",
        )
    hoy = hoy or date.today()
    restantes = hito.dias_habiles - dias_habiles_entre(inicio, hoy)
    vencido = restantes < 0
    if hito.es_del_hus:
        urgencia = clasificar(restantes, umbrales)
        if vencido:
            texto = f"Vencido hace {-restantes} días hábiles: era hasta el {_fecha_texto(limite)}."
        elif restantes == 0:
            texto = f"Hoy es el último día: {_fecha_texto(limite)}."
        else:
            texto = f"Quedan {restantes} días hábiles, hasta el {_fecha_texto(limite)}."
    else:
        urgencia = Urgencia.SIN_RIESGO
        if vencido:
            texto = (
                f"La entidad se pasó del plazo: tenía hasta el {_fecha_texto(limite)} "
                f"({-restantes} días hábiles de más)."
            )
        else:
            texto = f"Corre el plazo de la entidad: hasta el {_fecha_texto(limite)}."
    return EstadoHito(
        hito,
        VENCIDO if vencido else CORRIENDO,
        inicio=inicio,
        limite=limite,
        dias_restantes=restantes,
        urgencia=urgencia,
        texto=texto,
    )


def _peor(estados: list[EstadoHito], hito: Hito) -> EstadoHito:
    """El estado que manda en la factura cuando el hito va glosa por glosa: lo
    más grave y, entre los que corren, el que vence primero. Lleva la cuenta de
    cuántas glosas hay en cada estado."""
    if not estados:
        return EstadoHito(hito, SIN_DATO, texto="La factura no tiene glosas.")
    elegido = min(
        estados,
        key=lambda e: (
            _PESO_DEL_ESTADO.get(e.estado, 99),
            e.dias_restantes if e.dias_restantes is not None else 10**6,
        ),
    )
    cuenta = Counter(e.estado for e in estados)
    salida = EstadoHito(
        hito,
        elegido.estado,
        inicio=elegido.inicio,
        limite=elegido.limite,
        cumplido_en=elegido.cumplido_en,
        dias_restantes=elegido.dias_restantes,
        dias_usados=elegido.dias_usados,
        urgencia=elegido.urgencia,
        texto=elegido.texto,
        cuantas=dict(cuenta),
    )
    if len(estados) > 1:
        salida.texto = f"{elegido.texto} ({len(estados)} glosas: {_resumen_de_cuantas(cuenta)})"
    return salida


_NOMBRE_DEL_ESTADO = {
    VENCIDO: "vencidas",
    CORRIENDO: "corriendo",
    TARDE: "tarde",
    CERRADO_SIN_FECHA: "cerradas sin fecha",
    SIN_FECHA_DE_PAGO: "sin fecha de pago",
    A_TIEMPO: "a tiempo",
    SIN_DATO: "sin dato",
    NO_APLICA: "no aplica",
}


def _resumen_de_cuantas(cuenta: Counter) -> str:
    partes = sorted(cuenta.items(), key=lambda par: _PESO_DEL_ESTADO.get(par[0], 99))
    return ", ".join(f"{n} {_NOMBRE_DEL_ESTADO.get(estado, estado)}" for estado, n in partes)


def _levantada(glosa: Any) -> bool:
    """¿La entidad levantó la glosa, del todo o en parte? Solo entonces hay algo
    que pagar."""
    decision = (getattr(glosa, "decision_eps", "") or "").strip().upper()
    return "LEVANT" in decision


def _hay_decision(glosa: Any) -> bool:
    return bool((getattr(glosa, "decision_eps", "") or "").strip())


@dataclass
class LineaDeTiempo:
    """Los cinco hitos de una factura y su estado único."""

    factura: str
    hitos: list[EstadoHito]
    #: El plazo del HUS más urgente que sigue abierto (PU-30.3), o ninguno.
    manda: Optional[EstadoHito]
    glosas: int = 0

    @property
    def urgencia(self) -> Urgencia:
        return self.manda.urgencia if self.manda else Urgencia.SIN_RIESGO

    @property
    def texto(self) -> str:
        if self.manda is None:
            return "Ningún plazo del HUS está corriendo."
        return f"{self.manda.hito.nombre}: {self.manda.texto}"

    def como_dict(self) -> dict:
        return {
            "factura": self.factura,
            "glosas": self.glosas,
            "urgencia": self.urgencia.value,
            "texto": self.texto,
            "manda": self.manda.hito.clave if self.manda else None,
            "hitos": [e.como_dict() for e in self.hitos],
        }


def linea_de_tiempo(
    glosas: Iterable[Any],
    *,
    factura: str = "",
    fecha_factura: Any = None,
    hoy: Optional[date] = None,
    umbrales: Optional[Umbrales] = None,
) -> LineaDeTiempo:
    """Los cinco hitos de una factura, con las glosas que tiene en el motor.

    `fecha_factura` es la de expedición, que las glosas no guardan: viene de la
    radicación de cuentas (CxC.Fecha, PU-30.1). Los hitos 1 y 2 son de la
    factura; del 3 al 5 van glosa por glosa, y manda lo más grave."""
    glosas = list(glosas)
    hoy = hoy or date.today()
    u = umbrales or Umbrales.desde_entorno()
    h_radicar, h_formular, h_responder, h_decidir, h_pagar = hitos()

    # La factura se radicó una vez: la primera fecha que traiga alguna glosa.
    radicaciones = [
        d for d in (_dia(getattr(g, "fecha_radicacion_factura", None)) for g in glosas) if d
    ]
    radicada = min(radicaciones) if radicaciones else None
    recepciones = [d for d in (_dia(getattr(g, "fecha_recepcion", None)) for g in glosas) if d]
    primera_glosa = min(recepciones) if recepciones else None

    # 1 · Radicar: desde la expedición de la factura hasta su radicación.
    dia_factura = _dia(fecha_factura)
    radicar = medir_hito(
        h_radicar,
        dia_factura,
        radicada,
        hoy=hoy,
        umbrales=u,
        falta="fecha de la factura",
    )
    if dia_factura is not None and dia_factura < RES_948_RIGE_DESDE:
        radicar.texto += (
            " La factura es de antes del 14-05-2026: la Res. 948 de 2026 todavía no regía,"
            " y la de entonces (Res. 2275 de 2023) el motor no la tiene en texto."
        )

    # 2 · Formular (la entidad): desde la radicación hasta la primera glosa.
    formular = medir_hito(
        h_formular,
        radicada,
        primera_glosa,
        hoy=hoy,
        umbrales=u,
        falta="fecha de radicación de la factura",
    )

    # 3 · Responder (el HUS): glosa por glosa, desde su recepción (o, sin ella,
    # la radicación de la factura, como `vencimiento_dinamico`) hasta que la
    # respuesta se radicó ante la entidad (PU-30.2).
    respuestas = [
        medir_hito(
            h_responder,
            _dia(getattr(g, "fecha_recepcion", None))
            or _dia(getattr(g, "fecha_radicacion_factura", None)),
            _dia(getattr(g, "radicado_en", None), es_momento=True),
            hoy=hoy,
            umbrales=u,
            falta="fecha de recepción de la glosa",
            cerrado=not esta_en_juego(g),
        )
        for g in glosas
    ]
    responder = _peor(respuestas, h_responder)

    # 4 · Decidir (la entidad): desde que se radicó la respuesta hasta su decisión.
    decisiones = []
    for g in glosas:
        radicado = _dia(getattr(g, "radicado_en", None), es_momento=True)
        decidida = _dia(getattr(g, "fecha_decision_eps", None), es_momento=True)
        if radicado is None and decidida is None:
            decisiones.append(
                EstadoHito(h_decidir, SIN_DATO, texto="La respuesta todavía no se ha radicado.")
            )
            continue
        decisiones.append(
            medir_hito(
                h_decidir,
                radicado,
                decidida,
                hoy=hoy,
                umbrales=u,
                falta="fecha de radicación de la respuesta",
            )
        )
    decidir = _peor(decisiones, h_decidir)

    # 5 · Pagar (la entidad): desde el levantamiento. El motor no guarda la
    # fecha de pago (PU-30.4): se dice, no se estima.
    pagos = []
    for g in glosas:
        if not _hay_decision(g):
            pagos.append(EstadoHito(h_pagar, SIN_DATO, texto="La entidad todavía no ha decidido."))
            continue
        if not _levantada(g):
            pagos.append(EstadoHito(h_pagar, NO_APLICA, texto="No hay nada levantado que pagar."))
            continue
        levantada = _dia(getattr(g, "fecha_decision_eps", None), es_momento=True)
        if levantada is None:
            pagos.append(EstadoHito(h_pagar, SIN_DATO, texto="Sin la fecha del levantamiento."))
            continue
        limite = sumar_dias_habiles(levantada, h_pagar.dias_habiles)
        pagos.append(
            EstadoHito(
                h_pagar,
                SIN_FECHA_DE_PAGO,
                inicio=levantada,
                limite=limite,
                texto=(
                    f"Sin fecha de pago: el motor no la guarda. "
                    f"La entidad tenía hasta el {_fecha_texto(limite)}."
                ),
            )
        )
    pagar = _peor(pagos, h_pagar)

    linea = [radicar, formular, responder, decidir, pagar]
    abiertos_del_hus = [e for e in linea if e.hito.es_del_hus and e.estado in (CORRIENDO, VENCIDO)]
    manda = (
        min(
            abiertos_del_hus,
            key=lambda e: (-severidad(e.urgencia), e.dias_restantes or 0),
        )
        if abiertos_del_hus
        else None
    )
    return LineaDeTiempo(factura=factura, hitos=linea, manda=manda, glosas=len(glosas))
