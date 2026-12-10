"""La malla de contratación del HUS, como dato — y qué contrato regía cuándo.

DE DÓNDE SALE. Del documento oficial que mantiene el área de contratación: hoy,
`MALLA CONTRATACIÓN 18-11-2026` (lo mandó Yesid el 30-11-2026; antes regía la del
28-07-2026, `MALLA_CONTRATACIÓN_28072026.pdf`). Es la fuente de verdad sobre qué
contrato tiene cada pagador y hasta cuándo. La malla del 18-11 no trae la columna de
tarifas: la tarifa de cada contrato que ya estaba sigue siendo la de la malla del 28-07,
y la de uno nuevo sale de su contrato o queda «TARIFAS PACTADAS», sin factor, hasta que
se conozca (no se supone).

LOS DOS PROBLEMAS QUE RESUELVE

1. EL CONTRATO SE ELEGÍA POR NOMBRE, NO POR FECHA. `CONTRATOS_HUS` guardaba
   la vigencia como texto libre —`'2025'`, `'15/04/2026 — 14/04/2027'`— y
   nadie la leía. Así, una atención de marzo de 2026 se defendía citando el
   contrato de FAMISANAR que empezó el 15 de abril: un contrato que **no
   regía el día del hecho**. La EPS ratifica la glosa y tiene razón.

2. UN PAGADOR PUEDE TENER VARIOS CONTRATOS A LA VEZ. COOSALUD tiene dos
   —subsidiado y contributivo— con fechas distintas, y el PPL tiene el
   contrato original más un otrosí que lo extiende. Un diccionario con una
   entrada por nombre no puede representar eso.

LA REGLA. Se resuelve por **la fecha del hecho**: qué contrato estaba vigente
el día en que se prestó el servicio, no el que esté cargado hoy. Es la misma
regla que rige la extemporaneidad y la tarifa.

CÓMO SE ACTUALIZA. Cuando contratación publique una malla nueva, se
actualizan las fichas de `MALLA` y las pruebas de vigencia lo confirman. Los
números de contrato van tal cual aparecen en el documento: un dígito cambiado
hace que el dictamen cite un contrato que no existe.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.services.pagador_normalizer import nombra_otra_unidad

# Fecha del documento del que salieron estos datos. Sirve para que la pantalla
# pueda decir "malla al 18-nov-2026" y para saber cuándo toca actualizarla.
FECHA_MALLA = date(2026, 11, 18)

# A partir de cuántos días de anticipación se avisa que un contrato se acaba.
# Renegociar un contrato hospitalario toma semanas; 60 días es lo que el área
# necesita para no quedar sin marco contractual.
DIAS_AVISO_VENCIMIENTO = 60


@dataclass(frozen=True)
class Contrato:
    """Un contrato del HUS con un pagador, tal como está en la malla."""

    pagador: str  # nombre canónico, en mayúsculas
    nombre_malla: str  # cómo aparece en el documento oficial
    numero: str  # exacto, con guiones; "" si la malla no lo trae
    desde: date
    hasta: date | None  # None = indeterminado / hasta agotar recurso
    tarifa_texto: str  # literal de la columna TARIFAS
    factor: float | None  # multiplicador sobre la base; None si no aplica
    base: str  # SOAT | SOAT_UVB | SOAT_SMLV | PROPIA | PACTADA | MIXTA
    tecnologias: str = ""
    exclusiones: tuple[str, ...] = ()
    observacion: str = ""
    # Algunos contratos terminan "o hasta agotar recurso, lo que primero
    # ocurra". La fecha es el techo, pero el dinero puede acabarse antes: si
    # el área no lo vigila, se factura contra un contrato ya agotado.
    hasta_agotar_recurso: bool = False
    alias: tuple[str, ...] = field(default=())

    def vigente_en(self, dia: date) -> bool:
        if dia < self.desde:
            return False
        return self.hasta is None or dia <= self.hasta

    def dias_para_vencer(self, hoy: date) -> int | None:
        """Negativo si ya venció. None si es indeterminado."""
        return None if self.hasta is None else (self.hasta - hoy).days

    def como_dict(self) -> dict[str, Any]:
        return {
            "pagador": self.pagador,
            "nombre_malla": self.nombre_malla,
            "numero": self.numero,
            "desde": self.desde.isoformat(),
            "hasta": self.hasta.isoformat() if self.hasta else None,
            "hasta_agotar_recurso": self.hasta_agotar_recurso,
            "tarifa_texto": self.tarifa_texto,
            "factor": self.factor,
            "base": self.base,
            "tecnologias": self.tecnologias,
            "exclusiones": list(self.exclusiones),
            "observacion": self.observacion,
        }


_D = date

# ─── La malla, al 18-nov-2026 ─────────────────────────────────────────────
#
# 30-11-2026 (Yesid mandó la malla del 18-11: «tener presente esta informacion»;
# MG-13: «Manda la malla … Cuando la malla se actualice, entra lo nuevo»). Lo que
# cambió frente a la del 28-07:
#   - prorrogados hasta 2027: COOSALUD subsidiado, COMPENSAR, NUEVA EPS, SALUD MIA
#     (los dos) y el otrosí del PPL (y el contrato del PPL, hasta el 30-11-2026);
#   - nuevos: los dos de la Policía (068-5-200171-26, oncología, y 068-5-200226-26,
#     con su carta de inicio del 13-11-2026), el de COLMENA (CW2366389), el de
#     hemoderivados de EVOLUZION y el de referencia de CLÍNICA REVIVIR (con su
#     contrato del 04-11-2026). Los de antes se quedan: cubren las fechas en que
#     regían.

MALLA: tuple[Contrato, ...] = (
    Contrato(
        pagador="COOSALUD",
        nombre_malla="COOSALUD (Subsidiado)",
        numero="68001S00060339-24",
        desde=_D(2024, 5, 1),
        hasta=_D(2027, 4, 30),
        tarifa_texto="SOAT -15%, TARIFAS INSTITUCIONALES",
        factor=0.85,
        base="MIXTA",
        tecnologias="Los demás servicios no excluidos en el cuadro anexo",
        exclusiones=(
            "Medicamentos oncológicos: los suministra COOSALUD",
            "Material de osteosíntesis: cotización remitida a la EPS",
        ),
        observacion=(
            "Medicamentos y dispositivos proporcionados por la ESE HUS se reconocen "
            "a tarifas de las Resoluciones HUS y anexo tarifario. Prórroga automática."
        ),
        alias=("COOSALUD SUBSIDIADO",),
    ),
    Contrato(
        pagador="COOSALUD",
        nombre_malla="COOSALUD (Contributivo)",
        numero="68001C00060340-24",
        desde=_D(2024, 5, 1),
        hasta=_D(2027, 4, 30),
        tarifa_texto="SOAT -15%, TARIFAS INSTITUCIONALES",
        factor=0.85,
        base="MIXTA",
        tecnologias="Los demás servicios no excluidos en el cuadro anexo",
        exclusiones=(
            "Medicamentos oncológicos: los suministra COOSALUD",
            "Material de osteosíntesis: cotización remitida a la EPS",
        ),
        alias=("COOSALUD CONTRIBUTIVO",),
    ),
    Contrato(
        pagador="COMPENSAR",
        nombre_malla="COMPENSAR EPS",
        numero="CSS009-2024",
        desde=_D(2025, 4, 4),
        hasta=_D(2027, 4, 3),
        tarifa_texto="SOAT -15% Y TARIFAS PROPIAS",
        factor=0.85,
        base="MIXTA",
        tecnologias="Todos los servicios que presta la ESE HUS (mediana y alta complejidad)",
        exclusiones=(
            "Medicamentos oncológicos",
            "Medicamentos ambulatorios",
            "MAOS: lo entrega la EPS",
        ),
        observacion="Prórroga automática.",
    ),
    Contrato(
        pagador="FAMISANAR",
        nombre_malla="FAMISANAR EPS",
        numero="S13103104958",
        desde=_D(2026, 4, 15),
        hasta=_D(2027, 4, 14),
        tarifa_texto=(
            "SOAT UVB -5%, TARIFAS INSTITUCIONALES BAJO RESOLUCIÓN "
            "Y TARIFAS ESPECIALES AMBULATORIOS"
        ),
        factor=0.95,
        base="SOAT_UVB",
        tecnologias="Todos los servicios prestados por la ESE HUS",
        observacion=(
            "El material de osteosíntesis debe reportarse a la EPS para enlace con el "
            "operador logístico: autorizacioneshospitalarias2@famisanar.com.co"
        ),
    ),
    Contrato(
        pagador="FOMAG",
        nombre_malla="PREVISORA FOMAG",
        numero="",
        desde=_D(2025, 8, 1),
        hasta=None,
        tarifa_texto=("SOAT -15%, TARIFAS INSTITUCIONALES, TARIFAS ESPECIALES AMBULATORIOS"),
        factor=0.85,
        base="MIXTA",
        tecnologias="Todos los servicios prestados por la ESE HUS",
        observacion=(
            "Continúan las condiciones iniciales hasta formalizar el contrato (carta de intención)."
        ),
        alias=("PREVISORA", "LA PREVISORA"),
    ),
    Contrato(
        pagador="DISPENSARIO MEDICO",
        nombre_malla="DIRECCIÓN DE SANIDAD EJÉRCITO — DISPENSARIO MÉDICO DE BUCARAMANGA",
        numero="440-DIGSA/DMBUG-2025",
        desde=_D(2025, 12, 30),
        hasta=_D(2026, 7, 30),
        hasta_agotar_recurso=True,
        tarifa_texto="SOAT SMLV -20%, TARIFAS INSTITUCIONALES",
        factor=0.80,
        base="SOAT_SMLV",
        tecnologias="Todos los servicios que presta la ESE HUS",
        observacion="$50.000 (2025) y $3.235.000.000 (2026). Acta de reconocimiento: 14 de marzo de 2026.",
        alias=("DISPENSARIO", "DSE EJERCITO", "EJERCITO", "DMBUG"),
    ),
    Contrato(
        pagador="POLICIA NACIONAL ONCOLOGIA",
        nombre_malla="REGIONAL DE ASEGURAMIENTO EN SALUD No. 5 — POLICÍA (oncología)",
        numero="068-5-200006-26",
        desde=_D(2026, 3, 4),
        hasta=_D(2026, 7, 31),
        hasta_agotar_recurso=True,
        tarifa_texto="SOAT UVB -8%, TARIFAS INSTITUCIONALES",
        factor=0.92,
        base="SOAT_UVB",
        tecnologias=(
            "Servicios en el marco del servicio de oncología, incluidos los "
            "medicamentos requeridos para el tratamiento"
        ),
        observacion="$1.440.000.000 para 2026.",
    ),
    Contrato(
        pagador="POLICIA NACIONAL",
        nombre_malla="REGIONAL DE ASEGURAMIENTO EN SALUD No. 5 — POLICÍA",
        numero="068-5-200004-26",
        desde=_D(2026, 2, 21),
        hasta=_D(2026, 8, 15),
        hasta_agotar_recurso=True,
        tarifa_texto="SOAT UVB -8%, TARIFAS INSTITUCIONALES",
        factor=0.92,
        base="SOAT_UVB",
        tecnologias="Servicios prestados por la ESE HUS",
    ),
    Contrato(
        pagador="POLICIA NACIONAL ONCOLOGIA",
        nombre_malla="REGIONAL DE ASEGURAMIENTO EN SALUD No. 5 — POLICÍA (oncología)",
        numero="068-5-200171-26",
        desde=_D(2026, 9, 9),
        hasta=_D(2026, 11, 15),
        hasta_agotar_recurso=True,
        # La malla del 18-11 no trae la tarifa, y este contrato no está en el motor:
        # no se supone la del anterior (SOAT UVB -8 %).
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias=(
            "Servicios en el marco del servicio de oncología, incluidos los "
            "medicamentos requeridos para el tratamiento"
        ),
        observacion="$1.200.000.000 para 2026.",
    ),
    Contrato(
        pagador="POLICIA NACIONAL",
        nombre_malla="REGIONAL DE ASEGURAMIENTO EN SALUD No. 5 — POLICÍA",
        numero="068-5-200226-26",
        desde=_D(2026, 11, 13),
        hasta=_D(2027, 3, 31),
        hasta_agotar_recurso=True,
        # Ni la malla del 18-11 ni la carta de inicio traen la tarifa: no se supone.
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias=(
            "Servicios de salud de mediana y alta complejidad: atención ambulatoria, "
            "hospitalaria y de urgencias, con medicamentos, insumos y materiales "
            "médico-quirúrgicos"
        ),
        observacion=(
            "$6.281.000.000 con IVA: $1.981.000.000 de 2026 y $4.300.000.000 de 2027. "
            "Carta de inicio GS-2026-023891 del 13-11-2026."
        ),
    ),
    Contrato(
        pagador="NUEVA EPS",
        nombre_malla="NUEVA EPS (Subsidiado/Contributivo)",
        numero="02-01-06-00077-2017",
        desde=_D(2017, 3, 31),
        hasta=_D(2027, 3, 31),
        tarifa_texto="SOAT -20%",
        factor=0.80,
        base="SOAT",
        tecnologias="Todos los servicios que presta la ESE HUS",
        exclusiones=(
            "Material de osteosíntesis: previa solicitud a la EPS puede entregarlo el HUS",
        ),
        observacion=(
            "Medicamentos de hematología y oncología los suministra el HUS. Radiología "
            "intervencionista y angiografía requieren autorización previa."
        ),
    ),
    Contrato(
        pagador="PPL",
        nombre_malla="CONSORCIO PPL FIDUCIARIA CENTRAL S.A.",
        numero="IPS-001B-2022",
        desde=_D(2022, 1, 1),
        hasta=_D(2026, 11, 30),
        tarifa_texto="SOAT -15%, TARIFAS INSTITUCIONALES",
        factor=0.85,
        base="MIXTA",
        tecnologias="Todos los servicios que presta la ESE HUS",
        observacion="Adición $730.095.000 sobre $8.801.799.646.",
        alias=("CONSORCIO PPL", "FIDUCIARIA CENTRAL"),
    ),
    Contrato(
        pagador="PPL",
        nombre_malla="CONSORCIO PPL FIDUCIARIA CENTRAL S.A. — Otrosí N° 26",
        numero="IPS-001B-2022 Otrosí N° 26",
        desde=_D(2026, 1, 1),
        hasta=_D(2027, 7, 31),
        tarifa_texto="SOAT -15%, TARIFAS INSTITUCIONALES",
        factor=0.85,
        base="MIXTA",
        tecnologias="Todos los servicios que presta la ESE HUS",
        observacion="Adición $654.472.000 sobre $10.735.855.646.",
        alias=("CONSORCIO PPL", "FIDUCIARIA CENTRAL"),
    ),
    Contrato(
        pagador="POSITIVA",
        nombre_malla="POSITIVA",
        numero="525 - OTROSÍ",
        desde=_D(2025, 12, 12),
        hasta=_D(2026, 12, 11),
        tarifa_texto="SOAT SMLV -15%, TARIFAS PROPIAS",
        factor=0.85,
        base="SOAT_SMLV",
        tecnologias="Todos los servicios que presta la ESE HUS",
        observacion=(
            "ARL: accidente de trabajo, enfermedad profesional y accidentes personales. "
            "Excluye lo que no contribuya al diagnóstico, tratamiento o rehabilitación "
            "de la patología del evento calificado."
        ),
    ),
    Contrato(
        pagador="SUMIMEDICAL",
        nombre_malla="SUMIMEDICAL S.A.S",
        numero="FPS23-050",
        desde=_D(2023, 7, 27),
        hasta=_D(2026, 7, 31),
        tarifa_texto="SOAT -15%",
        factor=0.85,
        base="SOAT",
        tecnologias="Todos los servicios que presta la ESE HUS",
        exclusiones=(
            "Material de osteosíntesis: lo suministra la EPS",
            "Medicamentos de hematología y oncología: los suministra la EPS",
        ),
        observacion="Fondo de Pasivo Social de Ferrocarriles Nacionales de Colombia.",
        alias=("FERROCARRILES", "FPS"),
    ),
    Contrato(
        pagador="SALUD MIA",
        nombre_malla="SALUD MIA (subsidiado)",
        numero="SSA2025EVE3A005",
        desde=_D(2025, 6, 1),
        hasta=_D(2027, 5, 31),
        tarifa_texto="SOAT -15% Y TARIFAS PROPIAS",
        factor=0.85,
        base="MIXTA",
        tecnologias="Plan canguro, IVE y demás servicios de portafolio, previa autorización",
        exclusiones=("Medicamentos ambulatorios", "Medicamentos oncológicos"),
        observacion=(
            "Los procedimientos de alto costo requieren autorización de la ERP, salvo lo "
            "establecido en la Circular 019 de 2023 del Ministerio de Salud."
        ),
    ),
    Contrato(
        pagador="SALUD MIA",
        nombre_malla="SALUD MIA (contributivo)",
        numero="CSA2025EVE3A005",
        desde=_D(2025, 6, 1),
        hasta=_D(2027, 5, 31),
        tarifa_texto="SOAT -15% Y TARIFAS PROPIAS",
        factor=0.85,
        base="MIXTA",
        tecnologias="Plan canguro, IVE y demás servicios de portafolio, previa autorización",
        exclusiones=("Medicamentos ambulatorios", "Medicamentos oncológicos"),
    ),
    Contrato(
        pagador="AURORA",
        nombre_malla="SEGUROS AURORA / ARL",
        numero="GID ARL 0090",
        desde=_D(2025, 9, 1),
        hasta=_D(2026, 8, 31),
        tarifa_texto="SOAT -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="MIXTA",
        tecnologias="Servicios prestados por la ESE HUS, previa autorización",
        exclusiones=("Medicamentos ambulatorios",),
        observacion=(
            "El MAOS puede entregarlo el HUS si se autoriza, o si habiéndolo solicitado "
            "la ARL no lo entrega en un plazo máximo de 12 horas."
        ),
        alias=("SEGUROS AURORA",),
    ),
    Contrato(
        pagador="AURORA",
        nombre_malla="SEGUROS AURORA / AP",
        numero="GID AP 0090",
        desde=_D(2025, 9, 1),
        hasta=_D(2026, 8, 31),
        tarifa_texto="SOAT -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="MIXTA",
        tecnologias="Accidentes personales",
        alias=("SEGUROS AURORA",),
    ),
    Contrato(
        pagador="HDI SEGUROS",
        nombre_malla="HDI SEGUROS ARL",
        numero="",
        desde=_D(2026, 4, 15),
        hasta=_D(2027, 4, 14),
        tarifa_texto="SOAT UVB -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="SOAT_UVB",
        tecnologias="Servicios prestados por la ESE HUS, previa autorización",
        exclusiones=("Medicamentos ambulatorios",),
        alias=("HDI",),
    ),
    Contrato(
        pagador="SEGUROS MUNDIAL",
        nombre_malla="SEGUROS MUNDIAL ARL",
        numero="",
        desde=_D(2026, 5, 15),
        hasta=_D(2027, 5, 14),
        tarifa_texto="SOAT UVB -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="SOAT_UVB",
        tecnologias="Servicios prestados por la ESE HUS, previa autorización",
        exclusiones=("Medicamentos ambulatorios",),
        alias=("MUNDIAL",),
    ),
    Contrato(
        pagador="COLMENA",
        nombre_malla="COLMENA SEGUROS ARL",
        numero="",
        desde=_D(2026, 4, 15),
        hasta=_D(2027, 4, 14),
        tarifa_texto="SOAT UVB -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="SOAT_UVB",
        tecnologias="Servicios prestados por la ESE HUS, previa autorización",
        exclusiones=("Medicamentos ambulatorios",),
        alias=("COLMENA SEGUROS",),
    ),
    Contrato(
        pagador="COLMENA",
        nombre_malla="COLMENA SEGUROS ARL",
        numero="CW2366389",
        desde=_D(2026, 8, 31),
        hasta=_D(2027, 9, 1),
        # La malla del 18-11 no trae la tarifa: no se supone la de antes.
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias="Servicios prestados por la ESE HUS, previa autorización",
        exclusiones=("Medicamentos ambulatorios",),
        observacion="$100.000.000.",
        alias=("COLMENA SEGUROS",),
    ),
    Contrato(
        pagador="VITALQ",
        nombre_malla="VITALQ S.A.S. - BIC",
        numero="",
        desde=_D(2023, 5, 17),
        hasta=_D(2028, 5, 17),
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias="Solo suministro de hemoderivados (plasma)",
    ),
    Contrato(
        pagador="EVOLUZION",
        nombre_malla="EVOLUZION (referencia y contrarreferencia)",
        numero="",
        desde=_D(2025, 11, 26),
        hasta=_D(2026, 5, 26),
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias="Servicios de referencia y contrarreferencia",
    ),
    Contrato(
        pagador="EVOLUZION",
        nombre_malla="EVOLUZION (hemoderivados)",
        numero="",
        desde=_D(2025, 8, 13),
        hasta=_D(2026, 12, 31),
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias="Solo servicio de suministro de hemoderivados",
    ),
    Contrato(
        pagador="MESSER COLOMBIA",
        nombre_malla="MESSER COLOMBIA S.A.",
        numero="",
        desde=_D(2022, 11, 1),
        hasta=_D(2026, 11, 1),
        tarifa_texto="TARIFAS PACTADAS",
        factor=None,
        base="PACTADA",
        tecnologias="Suministro de sangre y hemocomponentes",
        alias=("MESSER",),
    ),
    Contrato(
        pagador="CLINICA REVIVIR",
        nombre_malla="CLÍNICA REVIVIR",
        numero="",
        desde=_D(2026, 2, 10),
        hasta=_D(2027, 2, 9),
        tarifa_texto="TARIFAS PROPIAS",
        factor=None,
        base="PROPIA",
        tecnologias="Solo servicio de suministro de hemoderivados",
        alias=("REVIVIR",),
    ),
    Contrato(
        pagador="CLINICA REVIVIR",
        nombre_malla="CLÍNICA REVIVIR S.A. (referencia y contrarreferencia)",
        numero="",
        # La malla dice del 03-11-2026 al 04-11-2027; el contrato se firmó el
        # 04-11-2026 por doce meses (cláusula sexta). Manda la malla (MG-13).
        desde=_D(2026, 11, 3),
        hasta=_D(2027, 11, 4),
        tarifa_texto="SOAT UVB -3%, TARIFAS INSTITUCIONALES",
        factor=0.97,
        base="SOAT_UVB",
        tecnologias="Servicios de referencia y contrarreferencia, por evento",
        exclusiones=(
            "Medicamentos de oncología y hematooncología: los suministra CLÍNICA REVIVIR",
            "Radiología intervencionista y angiografía ambulatorias: solo con pago anticipado",
        ),
        observacion=(
            "Contrato del 04-11-2026, cláusula octava: SOAT UVB -3 % y tarifas "
            "institucionales del HUS; en la Unidad de Quemados, SOAT UVB +15 %; "
            "medicamentos y dispositivos por las resoluciones del HUS."
        ),
        alias=("REVIVIR", "CLINICA REVIVIR S.A."),
    ),
    Contrato(
        pagador="FCV",
        nombre_malla="FCV",
        numero="LABC - HIC - 2025 - 427",
        desde=_D(2026, 4, 22),
        hasta=_D(2027, 4, 21),
        tarifa_texto="TARIFAS PROPIAS",
        factor=None,
        base="PROPIA",
        tecnologias="Necropsias, irradiación de hemocomponentes, GeneXpert BK y cultivo",
    ),
)


def _normalizar(texto: str) -> str:
    """Deja el nombre del pagador comparable con el de la malla.

    31-08-2026 — LOS PUNTOS ROMPÍAN EL MATCH, Y CON EL PAGADOR MÁS FRECUENTE.
    En la base del hospital NUEVA EPS aparece escrita «NUEVA E.P.S. S.A. -
    SUBSIDIADO». Como la comparación es por PALABRA COMPLETA, «E.P.S.» nunca
    era «EPS» y esa entidad se quedaba sin ningún contrato: el motor la trataba
    como si nunca hubiera existido relación contractual y liquidaba a SOAT
    pleno, sin avisar siquiera que había un contrato.

    Es el mismo daño que el contrato vencido pero peor, porque ni se nota.

    Se quitan los puntos DENTRO de las siglas (E.P.S. → EPS, S.A. → SA) y se
    normaliza la puntuación de separación a espacios. No se toca nada más: los
    nombres siguen comparándose por palabra completa, que es lo que impide
    darle a una glosa el contrato de otra entidad.
    """
    t = (texto or "").strip().upper()
    t = t.translate(str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN"))
    # E.P.S. → EPS  ·  S.A.S → SAS  (punto entre dos letras sueltas)
    t = re.sub(r"(?<=\b[A-Z])\.(?=[A-Z]\b|[A-Z]\.)", "", t)
    # Lo que queda de puntuación separa palabras, no las pega.
    t = re.sub(r"[.,;:/\\|]+", " ", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def contratos_de(pagador: str) -> list[Contrato]:
    """Todos los contratos de un pagador, sin filtrar por fecha.

    El match es por nombre canónico o por alias, y tolera que el pagador venga
    escrito como lo escribe la EPS —"SEGUROS AURORA / ARL", "DSE EJERCITO"—.
    """
    p = _normalizar(pagador)
    if not p:
        return []
    palabras = set(p.split())

    # 31-08-2026 — LA ASEGURADORA SOAT NO ES EL MAGISTERIO.
    #
    # «LA PREVISORA» es alias de FOMAG en esta malla, y con razón: La Previsora
    # administra el Fondo del Magisterio. Pero LA MISMA COMPAÑÍA es también una
    # aseguradora SOAT, y ahí es otro pagador y otro régimen.
    #
    # Resultado: «LA PREVISORA S A COMPAÑIA DE SEGUROS SOAT UVB» recibía el
    # contrato de FOMAG (factor 0.85, SOAT −15 %) cuando una reclamación SOAT
    # se liquida a tarifa plena. Es darle a una glosa el contrato de otra
    # entidad — justo lo que los guardianes de abajo existen para impedir— y
    # pega donde más duele: en el export real de la base, ese pagador es el que
    # más glosas tiene.
    #
    # La regla es de régimen, no de nombre propio: si el pagador se identifica
    # a sí mismo como SOAT, ningún alias puede llevarlo a un contrato que no
    # sea de SOAT. Vale para cualquier aseguradora, no solo para esta.
    _es_soat = bool(re.search(r"(?<![A-Z0-9])SOAT(?![A-Z0-9])", p))

    def _como_palabra(aguja: str, pajar: str) -> bool:
        """`aguja` dentro de `pajar`, pero como palabra completa.

        Sin esto, "AURORA" encontraba el contrato ARL dentro de "CLINICA
        LAURORA IPS", y "SA" lo encontraba dentro de "FAMISANAR" y
        "DISPENSARIO". Son dos formas de darle a una glosa el contrato de
        otra entidad.
        """
        return bool(re.search(rf"(?<![A-Z0-9]){re.escape(aguja)}(?![A-Z0-9])", pajar))

    def _encaja(nombre: str) -> bool:
        n = _normalizar(nombre)
        if not n:
            return False
        # Un pagador SOAT no puede caer en un contrato que no lo sea. El
        # nombre canónico exacto sí manda: si alguien se llama literalmente
        # así, es ese.
        if _es_soat and n != p and not re.search(r"(?<![A-Z0-9])SOAT(?![A-Z0-9])", n):
            return False
        if n == p:
            return True
        # Una consulta de menos de 4 caracteres no alcanza para identificar a
        # nadie: "EPS", "SA", "IPS" están dentro de media docena de nombres.
        if len(p) >= 4 and _como_palabra(p, n):
            return True
        if _como_palabra(n, p):
            return True
        # Por PALABRAS, no solo por subcadena: la EPS escribe "DIRECCIÓN DE
        # SANIDAD POLICÍA NACIONAL - SERVICIO ONCOLOGÍA" y "POLICIA NACIONAL
        # ONCOLOGIA" no aparece ahí de corrido, aunque sea exactamente ese
        # contrato. Sin esto, esa glosa caía en el contrato general —otro
        # objeto y otro presupuesto—.
        return all(t in palabras for t in n.split())

    encontrados = [c for c in MALLA if _encaja(c.pagador) or any(_encaja(a) for a in c.alias)]
    # 01-12-2026 (GL-8041, «COMPAÑIA MUNDIAL DE SEGUROS S.A. ACCIDENTES PERSONALES»).
    # La misma regla del SOAT de arriba, para la ARL y los accidentes personales: el
    # alias «MUNDIAL» la llevaba al contrato «SEGUROS MUNDIAL ARL» (SOAT UVB −3 %), y el
    # escrito que decía, con razón, que no hay contrato quedó NO LISTO por
    # «contradecir el contrato cargado». Si el pagador dice su línea, no cae en un
    # contrato que dice ser solo de la otra. Un contrato que no dice su línea, o que
    # dice cubrir las dos (POSITIVA: «ARL: accidente de trabajo, enfermedad
    # profesional y accidentes personales»), sigue valiendo.
    linea = _linea(pagador)
    if linea:
        encontrados = [
            c
            for c in encontrados
            if not _lineas_del_contrato(c) or linea in _lineas_del_contrato(c)
        ]
    # P-116 (27-10-2026). Yesid: «tambien hay dispensario naval y aero». Un
    # dispensario de otra unidad (Nivel II Bogotá, Bahía Málaga, naval, aéreo),
    # con NIT propio, entraba por el alias «DISPENSARIO» y recibía el contrato
    # del de Bucaramanga.
    if nombra_otra_unidad(pagador):
        encontrados = [c for c in encontrados if c.pagador != "DISPENSARIO MEDICO"]

    # El orden importa y no es "el nombre más largo primero". La Policía tiene
    # DOS contratos: uno de oncología y otro de mediana y alta complejidad.
    # Ordenar por longitud hacía que "POLICIA NACIONAL" devolviera siempre el
    # de oncología —el nombre más largo—, que cubre otro objeto y otro
    # presupuesto. Gana el que coincide EXACTO; entre parciales, el que
    # menos palabras agrega a lo que se preguntó.
    def _puntaje(c: Contrato) -> tuple[int, int, int]:
        nombre = _normalizar(c.pagador)
        if nombre == p:
            return (0, 0, 0)
        palabras_consulta = set(p.split())
        sobran = len([t for t in nombre.split() if t not in palabras_consulta])
        # Y entre dos que no sobran nada, gana el que reconoce MÁS palabras de
        # lo que se preguntó: "DIRECCION DE SANIDAD POLICIA NACIONAL -
        # SERVICIO ONCOLOGIA" tiene que caer en el contrato de oncología, no
        # en el general, aunque los dos encajen sin sobrar.
        reconoce = len([t for t in nombre.split() if t in palabras_consulta])
        return (1, sobran, -reconoce)

    encontrados.sort(key=_puntaje)
    return encontrados


def vigente(pagador: str, dia: date) -> Contrato | None:
    """El contrato que regía ese día. None si ninguno lo cubría.

    Devolver None es una respuesta útil, no un fallo: significa que ese día no
    había marco contractual, y eso cambia por completo la defensa de la glosa.
    """
    todos = contratos_de(pagador)
    if not todos:
        return None

    # `contratos_de` ya los devolvió del más específico al más general, y ese
    # orden NO se puede perder: la Policía tiene un contrato de oncología y
    # otro general, y ordenar por fecha hacía ganar al de oncología —empezó
    # después— para cualquier glosa de la Policía. Otro objeto, otro
    # presupuesto, y el dictamen citando el contrato equivocado.
    #
    # 30-11-2026 (malla del 18-11). El pagador es el MÁS ESPECÍFICO de todos, no
    # el más específico de los que estaban vigentes ese día: con la malla nueva,
    # la Policía general no tiene contrato entre el 16-08 y el 12-11-2026 y la de
    # oncología sí (068-5-200171-26, del 09-09). Una glosa de la Policía general
    # de septiembre salía con el contrato de oncología. Ese día no había contrato
    # suyo, y eso es lo que se dice (`premisa_contractual` ya lo hacía así).
    #
    # La fecha solo desempata entre contratos del MISMO pagador: ahí sí manda
    # el que empezó después, porque es el que renovó o modificó al anterior
    # (el PPL y su otrosí, COOSALUD subsidiado y contributivo).
    mas_especifico = todos[0].pagador
    del_mismo = [c for c in todos if c.pagador == mas_especifico and c.vigente_en(dia)]
    if not del_mismo:
        return None
    # 30-11-2026. EL RÉGIMEN, CUANDO EL NOMBRE LO DICE. Con la malla del 18-11
    # los dos contratos de COOSALUD (subsidiado y contributivo) rigen todo 2026;
    # con la del 28-07 el subsidiado había terminado el 30-04 y solo quedaba el
    # contributivo, así que una glosa de un paciente del subsidiado salía con el
    # número del contributivo. Si el pagador dice su régimen («COOSALUD EPS-S»,
    # «… SUBSIDIADO», «… CONTRIBUTIVO»), gana el contrato de ese régimen. Si no
    # lo dice, queda como estaba: el primero de la malla (el subsidiado), y la
    # cuenta de tarifa no se hace con una fila del otro
    # (`generador.tarifas._es_del_contrato_vigente`).
    regimen = _regimen(pagador)
    if regimen:
        del_regimen = [c for c in del_mismo if _regimen_del_contrato(c) == regimen]
        if del_regimen:
            del_mismo = del_regimen
    del_mismo.sort(key=lambda c: c.desde, reverse=True)
    return del_mismo[0]


def _regimen(texto: str) -> str:
    """«SUBSIDIADO», «CONTRIBUTIVO» o «» según lo que diga el nombre."""
    n = _normalizar(texto)
    sub = bool(re.search(r"(?<![A-Z0-9])(SUBSIDIADO|EPS[ -]?S)(?![A-Z0-9])", n))
    con = bool(re.search(r"(?<![A-Z0-9])CONTRIBUTIVO(?![A-Z0-9])", n))
    if sub == con:
        return ""
    return "SUBSIDIADO" if sub else "CONTRIBUTIVO"


def _regimen_del_contrato(c: "Contrato") -> str:
    return _regimen(" ".join((c.nombre_malla, *c.alias)))


# La línea de una aseguradora que vende las dos: riesgos laborales (ARL) y accidentes
# personales (AP). En el nombre del pagador solo cuenta la frase completa; «AP» suelto,
# solo en el nombre que trae la malla («SEGUROS AURORA / AP»).
_LINEA_ARL = re.compile(r"(?<![A-Z0-9])(?:ARL|RIESGOS\s+(?:LABORALES|PROFESIONALES))(?![A-Z0-9])")
_LINEA_AP = re.compile(r"(?<![A-Z0-9])ACCIDENTES?\s+PERSONAL(?:ES)?(?![A-Z0-9])")
_AP_EN_LA_MALLA = re.compile(r"(?<![A-Z0-9])AP(?![A-Z0-9])")


def _linea(pagador: str) -> str:
    """«ARL», «AP» o «» según lo que diga el nombre del pagador."""
    n = _normalizar(pagador)
    arl, ap = bool(_LINEA_ARL.search(n)), bool(_LINEA_AP.search(n))
    if arl == ap:
        return ""
    return "ARL" if arl else "AP"


def _lineas_del_contrato(c: "Contrato") -> set[str]:
    """Las líneas que el contrato dice cubrir, por su nombre, alias y observaciones.
    Vacío si no dice ninguna."""
    texto = _normalizar(" ".join((c.nombre_malla, *c.alias, c.tecnologias, c.observacion)))
    lineas: set[str] = set()
    if _LINEA_ARL.search(texto):
        lineas.add("ARL")
    if _LINEA_AP.search(texto) or _AP_EN_LA_MALLA.search(_normalizar(c.nombre_malla)):
        lineas.add("AP")
    return lineas


def _como_se_llama_el_vinculo(c: "Contrato") -> str:
    """«EL CONTRATO 440-DIGSA/…» o, sin número, «EL VÍNCULO CONTRACTUAL».

    16-09-2026. No todos los vínculos de la malla tienen número: el de PREVISORA
    FOMAG es una carta de intención y la columna viene vacía. Sin esta función
    el escrito salía diciendo «EL CONTRATO , SUSCRITO CON…», con el hueco a la
    vista, que es de las cosas que la entidad usa para no tomarse en serio el
    resto del documento.
    """
    return f"EL CONTRATO {c.numero}" if (c.numero or "").strip() else "EL VÍNCULO CONTRACTUAL"


# 09-12-2026 — P-71 (G-73; Yesid: «R: de acuerdo con las 54»). Quedó: «Sin la fecha del
# servicio, el párrafo no dice que el contrato no regía: dice que falta la fecha. Con el
# RIPS del servidor de facturación, el caso baja». Con la fecha del formulario (la
# radicación), la premisa decía «…CUYO PLAZO CORRIÓ HASTA EL…; A LA FECHA DE PRESTACIÓN DEL
# SERVICIO FACTURADO NO OBRABA ADICIÓN VIGENTE…» (M128, M136, M144, M154 y M196 de la tanda 2
# de la batería masiva; M239, M253, M258, M295 y M300 de la tanda 3): si el servicio fue
# antes del vencimiento, eso es falso y va en contra del hospital.
def _premisa_sin_la_fecha(c: Contrato) -> str:
    return (
        f"ENTRE LAS PARTES EXISTE {_como_se_llama_el_vinculo(c)}, SUSCRITO CON "
        f"{c.nombre_malla}. SIN LA FECHA DE PRESTACIÓN DEL SERVICIO NO SE SABE SI SU PLAZO "
        "LA CUBRÍA NI QUÉ TARIFA REGÍA. "
    )


def premisa_contractual(pagador: str, fecha_hecho: date | None, fecha_cierta: bool = True) -> str:
    """Qué decirle a la entidad sobre el contrato, sin negar lo que existe.

    16-09-2026. En el cargue del 16-09 al Dispensario le salieron 22 renglones
    diciendo que el contrato 440-DIGSA/DMBUG-2025 está vigente y 11 diciendo que
    NO EXISTE CONTRATO. Al mismo pagador, en el mismo archivo. El que sea falso
    tumba al otro.

    El auditor explicó cómo funciona de verdad, y ninguna de las dos versiones lo
    describe: «tenemos un contrato que ya se venció, pero a ese contrato, para
    que el hospital no le cierre sus servicios, lo que le hacen es un incremento
    de dinero, y cada vez que llega a cero el presupuesto vuelven y le hacen un
    incremento de presupuesto. Por el momento no se ha hecho ningún otro».

    O sea: el contrato EXISTE y opera hasta agotar el recurso; lo que se venció
    es el plazo, y la adición que lo revive todavía no se ha suscrito. Negar el
    contrato es falso —y además regala el argumento, porque el contrato es el
    que fija las tarifas del hospital—.

    Devuelve la frase que corresponde al caso, o cadena vacía si el pagador no
    tiene ningún contrato en la malla (ahí sí es cierto que no hay contrato y el
    texto de siempre aplica).

    `fecha_cierta` (09-12-2026, P-71): False cuando `fecha_hecho` no es la del RIPS
    sino la del formulario. Entonces, si con esa fecha el plazo ya había corrido o
    todavía no empezaba, no se dice que el contrato no regía: se dice que falta la
    fecha (`_premisa_sin_la_fecha`). El texto del Dispensario (DS-09) no dice que no
    regía, y se queda.
    """
    contratos = contratos_de(pagador)
    if not contratos:
        return ""
    if fecha_hecho is not None:
        vig = vigente(pagador, fecha_hecho)
        if vig is not None:
            return (
                f"ENTRE LAS PARTES SE ENCUENTRA VIGENTE "
                f"{_como_se_llama_el_vinculo(vig)} A LA FECHA DE PRESTACIÓN DEL "
                f"SERVICIO, QUE FIJA LA TARIFA APLICABLE ({vig.tarifa_texto}). "
            )
    # 13-10-2026 (batería 9c39ebc3, informe del bloque 1). Fuera del plazo se
    # habla de los contratos del pagador MÁS ESPECÍFICO, como hace `vigente`:
    # entre todos, «POLICIA NACIONAL ONCOLOGIA» terminaba nombrando el contrato
    # general de la Policía (068-5-200004-26, el de cierre más tardío o inicio
    # más temprano) en vez del suyo de oncología (068-5-200006-26), y el BLOQUE 1
    # del prompt nombraba el de oncología (`glosa_ia_prompts._contrato_que_no_regia`).
    contratos = [x for x in contratos if x.pagador == contratos[0].pagador]
    # El contrato existe pero el servicio quedó fuera del plazo: se dice así,
    # que es lo cierto, y la tarifa se resuelve por el manual supletorio.
    c = max(contratos, key=lambda x: x.hasta or date.min)
    # P-71: sin la fecha cierta se nombra el mismo contrato que sin ninguna fecha.
    c_sin_la_fecha = c
    if fecha_hecho is not None:
        # 30-09-2026 (revisión de la batería): si el servicio es ANTERIOR al
        # plazo —FAMISANAR el 01-03-2026, con un contrato que empieza el
        # 15-04-2026—, decir «cuyo plazo corrió hasta el 14/04/2027… no obraba
        # adición vigente» es falso: el plazo todavía no empezaba. Con un
        # contrato ya terminado antes del servicio, la frase de siempre es la
        # cierta y se dice de ese contrato.
        terminados = [x for x in contratos if x.hasta and x.hasta < fecha_hecho]
        por_empezar = [x for x in contratos if x.desde and x.desde > fecha_hecho]
        if terminados:
            c = max(terminados, key=lambda x: x.hasta)
            if c.pagador == "DISPENSARIO MEDICO":
                # DS-09 (aprobado por Yesid el 05-10): desde el 31-07-2026 el
                # escrito no nombra el contrato del Dispensario ni dice que
                # venció, porque eso le da el argumento a la entidad. El eje es
                # que el pagador se contradice, con la frase que ya aprobó el
                # área (`acuerdo_de_voluntades.TEXTO`). Revisión en contra del
                # 13-10: el BLOQUE 1 ya se lo prohibía a la IA, pero este párrafo,
                # que lo pega el motor, seguía nombrando el 440 y su vencimiento.
                return (
                    "NO SE NIEGA EL VÍNCULO CONTRACTUAL ENTRE LAS PARTES. SI LA PAGADORA "
                    "AFIRMA QUE NO HAY TARIFA CONVENIDA, NO EXISTE ENTONCES TÍTULO QUE LA "
                    "HABILITE PARA FIJAR UNILATERALMENTE EL VALOR DEL SERVICIO NI PARA "
                    "DESCONTAR DIFERENCIA ALGUNA SOBRE LO FACTURADO. "
                )
        elif por_empezar:
            p = min(por_empezar, key=lambda x: x.desde)
            if not fecha_cierta:
                return _premisa_sin_la_fecha(c_sin_la_fecha)
            return (
                f"ENTRE LAS PARTES EXISTE {_como_se_llama_el_vinculo(p)}, SUSCRITO CON "
                f"{p.nombre_malla}, CUYO PLAZO INICIÓ EL {p.desde.strftime('%d/%m/%Y')}, "
                "DESPUÉS DE LA FECHA DE PRESTACIÓN DEL SERVICIO FACTURADO. NO SE NIEGA EL "
                "VÍNCULO CONTRACTUAL: LO QUE SE ADVIERTE ES QUE, A ESA FECHA, NO EXISTÍA "
                "TARIFA PACTADA APLICABLE Y RIGE SUPLETORIAMENTE EL MANUAL TARIFARIO. "
            )
    if fecha_hecho is None:
        # Sin fecha del servicio no se sabe si el plazo lo cubría. Se dice lo
        # único cierto —que el contrato existe y con quién— y no se afirma
        # vigencia ni vencimiento: las dos serían a ciegas.
        return (
            f"ENTRE LAS PARTES EXISTE {_como_se_llama_el_vinculo(c)}, SUSCRITO "
            f"CON {c.nombre_malla}, QUE FIJA LA TARIFA APLICABLE "
            f"({c.tarifa_texto}). "
        )
    if not fecha_cierta:
        return _premisa_sin_la_fecha(c_sin_la_fecha)
    hasta = c.hasta.strftime("%d/%m/%Y") if c.hasta else "SIN FECHA DE CIERRE REGISTRADA"
    agotar = " Y QUE OPERA HASTA AGOTAR EL RECURSO ASIGNADO" if c.hasta_agotar_recurso else ""
    return (
        f"ENTRE LAS PARTES EXISTE {_como_se_llama_el_vinculo(c)}, SUSCRITO CON "
        f"{c.nombre_malla}{agotar}, CUYO PLAZO CORRIÓ HASTA EL {hasta}. NO SE "
        f"NIEGA EL VÍNCULO CONTRACTUAL: LO QUE SE ADVIERTE ES QUE, A LA FECHA DE "
        f"PRESTACIÓN DEL SERVICIO FACTURADO, NO OBRABA ADICIÓN VIGENTE QUE "
        f"EXTENDIERA EL PLAZO, POR LO QUE NO EXISTE TARIFA PACTADA APLICABLE AL "
        f"PERÍODO Y RIGE SUPLETORIAMENTE EL MANUAL TARIFARIO. "
    )


def vencio_despues_de_la_malla(c: Contrato) -> bool:
    """El contrato terminó después de la fecha del documento.

    La malla no sabe de prórrogas ni de otrosíes firmados después de ella. De
    un contrato así solo se puede decir «venció según la malla»: si hubo
    prórroga lo sabe Contratación, no el motor.
    """
    return c.hasta is not None and c.hasta > FECHA_MALLA


def _dia(d: date) -> str:
    return f"{d:%d-%m-%Y}"


def lo_que_dice_de(pagador: str, hoy: date) -> dict[str, Any]:
    """Qué dice la malla de un pagador, hoy, en una línea para la pantalla.

    11-11-2026. Las tarjetas de «Contratos vigentes» traían como vigentes a
    ocho pagadores que la malla, en la pestaña de al lado, daba por vencidos.
    Con esto cada tarjeta dice lo que la malla sabe de ella.

    `estado`: «vigente», «vencido», «por_confirmar» (venció después de la
    fecha de la malla), «no_empieza» o «no_esta».
    """
    todos = contratos_de(pagador)
    if not todos:
        return {
            "estado": "no_esta",
            "numero": "",
            "hasta": None,
            "texto": "no aparece en la malla",
        }
    c = vigente(pagador, hoy)
    if c is not None:
        if c.hasta is None:
            texto = "rige, sin fecha de terminación"
        else:
            texto = f"rige hasta el {_dia(c.hasta)}"
            if c.hasta_agotar_recurso:
                texto += ", o hasta agotar el recurso"
        estado = "vigente"
    else:
        # Los del pagador más específico (la Policía tiene dos contratos); de
        # esos, el que terminó de último.
        del_mismo = [x for x in todos if x.pagador == todos[0].pagador]
        futuros = [x for x in del_mismo if x.desde > hoy]
        pasados = [x for x in del_mismo if x.hasta is not None and x.hasta < hoy]
        if pasados:
            c = max(pasados, key=lambda x: x.hasta)
            if vencio_despues_de_la_malla(c):
                estado = "por_confirmar"
                texto = (
                    f"venció el {_dia(c.hasta)}, después de la fecha de la malla: "
                    "confirme con Contratación si hubo prórroga"
                )
            else:
                estado = "vencido"
                texto = f"venció el {_dia(c.hasta)}"
        else:
            c = min(futuros, key=lambda x: x.desde)
            estado = "no_empieza"
            texto = f"empieza el {_dia(c.desde)}"
    return {
        "estado": estado,
        "numero": c.numero,
        "hasta": c.hasta.isoformat() if c.hasta else None,
        "texto": texto,
    }


def estado_vigencia(hoy: date, dias_aviso: int = DIAS_AVISO_VENCIMIENTO) -> dict[str, Any]:
    """Qué está vencido, qué se acaba pronto y qué sigue vigente.

    Facturar contra un contrato vencido es una glosa segura, y renegociar toma
    semanas: el aviso tiene que llegar antes, no el día que se acaba.
    """
    vencidos, por_vencer, vigentes, indeterminados = [], [], [], []
    for c in MALLA:
        dias = c.dias_para_vencer(hoy)
        if dias is None:
            indeterminados.append(c)
        elif dias < 0:
            vencidos.append((c, dias))
        elif dias <= dias_aviso:
            por_vencer.append((c, dias))
        else:
            vigentes.append(c)
    vencidos.sort(key=lambda x: x[1])
    por_vencer.sort(key=lambda x: x[1])
    # 11-11-2026 (prueba y error de la Malla). La pantalla decía «revisada el
    # <hoy>» y daba por vencidos, sin más, 15 de 25 contratos. Ocho habían
    # vencido DESPUÉS del 28-07: la malla no tiene cómo saber si se prorrogaron.
    # Se marca cada uno, y se dice cuántos días tiene la malla.
    despues = [c for c, _d in vencidos if vencio_despues_de_la_malla(c)]
    return {
        "fecha_malla": FECHA_MALLA.isoformat(),
        "dias_de_la_malla": (hoy - FECHA_MALLA).days,
        "evaluado_en": hoy.isoformat(),
        "dias_aviso": dias_aviso,
        "vencidos_despues_de_la_malla": len(despues),
        "vencidos": [
            {
                **c.como_dict(),
                "dias": d,
                "vencio_despues_de_la_malla": vencio_despues_de_la_malla(c),
            }
            for c, d in vencidos
        ],
        "por_vencer": [{**c.como_dict(), "dias": d} for c, d in por_vencer],
        "vigentes": [c.como_dict() for c in vigentes],
        "indeterminados": [c.como_dict() for c in indeterminados],
        "total": len(MALLA),
    }


def pagadores() -> list[str]:
    return sorted({c.pagador for c in MALLA})


def _clave_numero(numero: str) -> str:
    """El número de contrato sin puntuación, para poder compararlos.

    En la malla el contrato de FAMISANAR está escrito «S13103104958» y la
    ficha lo muestra como «S-13-1-03-1-04958». Es el mismo contrato. Sin
    normalizar, cualquier comparación diría que no coinciden.
    """
    return re.sub(r"[^A-Z0-9]", "", (numero or "").upper())


def contrato_por_numero(numero: str) -> Contrato | None:
    """El contrato de la malla con ese mismo número, o None si la malla no lo tiene.

    26-11-2026 (TA0201 de la HUS0000577566): el escrito de la tarifa decía
    «CON VIGENCIA DEL 15-04-2026 AL 15-04-2027», las fechas del anexo cargado en
    la base del PC, y el contrato firmado y la malla dicen 14-04-2027. Con dos
    fuentes que no coinciden, «Manda la malla» (Yesid, 26-10-2026). Aquí el
    número tiene que ser el mismo, sin puntuación: un fragmento no basta para
    poner unas fechas en el papel.
    """
    clave = _clave_numero(numero)
    if len(clave) < 6:
        return None
    for c in MALLA:
        if _clave_numero(c.numero) == clave:
            return c
    return None


def titular_del_contrato(numero: str) -> str:
    """Con quién está firmado ese contrato, según la malla. "" si no aparece.

    01-09-2026, prueba 3 de estrés (AU0201, factura HUS0000602233). FAMISANAR
    glosó invocando «la cláusula décima segunda del CONTRATO 440-DIGSA». Ese
    contrato existe —es real— pero está firmado con la Dirección de Sanidad
    del Ejército, Dispensario Médico de Bucaramanga. No con FAMISANAR.

    Poder NOMBRAR al verdadero titular es lo que convierte la refutación en
    algo verificable: la entidad puede comprobarlo, y no le queda margen.

    Se acepta la coincidencia parcial porque las entidades citan el contrato
    a medias: la glosa decía «440-DIGSA» y en la malla es
    «440-DIGSA/DMBUG-2025». Se exige un mínimo de 6 caracteres útiles para
    que un fragmento corto no empareje con cualquier cosa.
    """
    clave = _clave_numero(numero)
    if len(clave) < 6:
        return ""
    for c in MALLA:
        propio = _clave_numero(c.numero)
        if not propio:
            continue
        if clave == propio or clave in propio or propio in clave:
            return c.nombre_malla or c.pagador
    return ""
