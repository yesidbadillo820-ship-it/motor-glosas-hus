"""Las palabras del escrito que la IA escribió mal.

Es el paso 10 de la limpieza del escrito de la IA en `glosa_service`
(«Typos inventados por la IA»), que antes vivía allá como una lista fija de
cinco palabras. La lista sigue igual (`_TYPOS_IA`).

28-10-2026 (prueba a mano de Yesid, caso 1, NUEVA EPS SO0801). La IA escribió
«LOS ERRORES FORMLES EN LA PRESENTACIÓN DE SOPORTES SON SUBSANABLES» y el
escrito salió «LISTO». La lista fija no podía verlo: habría que agregar una
entrada por cada errata posible. Ahora este mismo paso también corrige, en las
palabras frecuentes del escrito (`_VOCABULARIO`), los tres errores de una letra
que no convierten una palabra en otra que exista:

  · la letra que falta:                   FORMLES  → FORMALES
  · la letra repetida de más:             SOPPORTES → SOPORTES
  · dos letras seguidas cambiadas de lugar: SOPROTES → SOPORTES

No corrige la letra CAMBIADA por otra (SOPORTA no es SOPORTE mal escrito, es
otra palabra), ni la letra que falta en una palabra de menos de siete letras
(a FORMAL le falta una letra y queda FORMA, que existe). Tampoco toca:

  · lo que va entre comillas: es una cita, y se revisa contra la norma tal cual;
  · lo que va dentro de una etiqueta (los estilos del papel);
  · las palabras con números o pegadas a ellos (los códigos: SO0801, 890302H);
  · las palabras con mayúscula inicial y lo demás en minúscula (los nombres
    propios: «Clinica Chicamocha»);
  · una palabra que podría venir de dos palabras del vocabulario: no se adivina;
  · las palabras que existen y quedan a una letra de una del vocabulario
    (`_VALIDAS_CERCANAS`).

La comparación es sin tildes («RESOLUCION» es «RESOLUCIÓN»); lo que se pone es
la palabra del vocabulario, con sus tildes, en la misma caja (mayúscula o
minúscula) que traía. Lo propuso Claude el 28-10; Yesid no lo ha revisado.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# El paso 10 de antes, tal cual: palabras que la IA inventó y su arreglo.
_TYPOS_IA = {
    r"\bSERJURAR\b": "ESTAR SUJETA A",
    r"\bSERJUROS\b": "SUJETOS",
    r"\bREINTEGRAMENTE\b": "ÍNTEGRAMENTE",
    r"\bDISPUSIO\b": "DISPONE",
    r"\bCONFIGURANDO\s+UN\s+INCUMPLIMIENTO\b": "CONFIGURA UN INCUMPLIMIENTO",
}

# Las palabras frecuentes del escrito de una glosa, con sus formas (singular y
# plural, masculino y femenino) para que una forma bien escrita nunca se tome por
# la otra mal escrita. Salen de los papeles reales del juego dorado y de los
# textos fijos del motor.
_VOCABULARIO = """
GLOSA GLOSAS GLOSADO GLOSADA GLOSADOS GLOSADAS
SOPORTE SOPORTES FORMAL FORMALES ERRORES
FACTURA FACTURAS FACTURADO FACTURADA FACTURADOS FACTURADAS FACTURACIÓN
SERVICIO SERVICIOS ENTIDAD ENTIDADES
CONTRATO CONTRATOS CONTRACTUAL TARIFA TARIFAS TARIFARIO TARIFARIA
RESOLUCIÓN ARTÍCULO ARTÍCULOS DECRETO CIRCULAR
LEVANTAMIENTO CONFORMIDAD HOSPITAL HOSPITALARIO HOSPITALARIA
PACIENTE PACIENTES PROCEDIMIENTO PROCEDIMIENTOS HISTORIA CLÍNICA CLÍNICAS CLÍNICO
DOCUMENTO DOCUMENTOS DOCUMENTAL DISPOSICIÓN PRESENTACIÓN SUBSANABLE SUBSANABLES
OBJETADO OBJETADA OBJETADOS OBJECIÓN VALOR
ATENCIÓN AUTORIZACIÓN PERTINENCIA COBERTURA MINISTERIO NORMAS NORMATIVA NORMATIVO
SOLICITA RESPUESTA CONCEPTO EXPUESTO PRESTADO PRESTADOS PRESTACIÓN PRESTADOR
MÉDICO MÉDICA MÉDICOS MÉDICAS RESULTADO RESULTADOS DIAGNÓSTICO DIAGNÓSTICA
CONSULTA ESPECIALISTA CONCILIACIÓN RATIFICACIÓN EXTEMPORÁNEA
INSTITUCIÓN INSTITUCIONAL MANUAL PACTADA PACTADO VIGENTE VIGENCIA
APLICACIÓN EXPEDIENTE REGISTRO EVIDENCIA EVIDENCIAN PROCEDENTE IMPROCEDENTE
RECONOCIMIENTO ADMINISTRATIVA ADMINISTRATIVO CORRESPONDE CORRESPONDIENTE
CORRESPONDIENTES ESTABLECE DISPONE MEDICAMENTO MEDICAMENTOS INSUMO INSUMOS
URGENCIA URGENCIAS EVOLUCIÓN OPORTUNA OPORTUNIDAD INCONSISTENCIA AUSENCIA
PRÁCTICA FUNDAMENTO PRUEBA PRUEBAS SALUD SISTEMA SEGURIDAD SOCIAL
DEVOLUCIÓN DEVOLUCIONES OBLIGATORIO RECLAMACIÓN SUPERINTENDENCIA NACIONAL
EXIGIBLE EXIGIBLES ANEXO ANEXOS LABORATORIO REQUISITO REQUISITOS TRÁMITE
RESOLUCIONES OBJECIONES ATENCIONES AUTORIZACIONES PRESTACIONES PRESENTACIONES
DISPOSICIONES RECLAMACIONES CONCILIACIONES RATIFICACIONES INSTITUCIONES
APLICACIONES EVOLUCIONES TRÁMITES REGISTROS FUNDAMENTOS EVIDENCIAS
""".split()

# Palabras que existen y quedan a una letra de una del vocabulario: «CÍNICA» es
# CLÍNICA sin la L, «CIRCULA» es CIRCULAR sin la R, «REPUESTA» es RESPUESTA sin la
# S, «PATADA» es PACTADA sin la C, «MEDIAS» y «MEDIOS» son MÉDICAS y MÉDICOS sin
# la C, «DOCUMENTA» es DOCUMENTAL sin la L. Van sin tildes. Las de «MEDIAS»,
# «MEDIOS» y «DOCUMENTA» salieron al pasar el corrector por los 17 millones de
# caracteres en español del repositorio (la bitácora, docs/, los comentarios del
# código, la batería y el juego dorado): fue lo único que cambiaba sin ser errata.
_VALIDAS_CERCANAS = frozenset(
    "CINICA CINICAS CINICO CINICOS CIRCULA REPUESTA PATADA PATADO MEDIAS MEDIOS DOCUMENTA".split()
)

# Desde qué largo una palabra del vocabulario se corrige por la letra que falta:
# a una palabra corta le falta una letra y suele quedar otra que existe.
_LARGO_PARA_LA_LETRA_QUE_FALTA = 7
# Desde qué largo se mira una palabra del escrito.
_LARGO_MINIMO = 5

_LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
_RE_PALABRA = re.compile(rf"(?<![\w.@/&#-])[{_LETRAS}]+(?![\w@/-])")
# Lo que no se toca: las etiquetas y lo que va entre comillas.
_RE_INTOCABLE = re.compile(r"<[^>]*>|«[^»]*»|“[^”]*”|\"[^\"\n]*\"")


def _sin_tildes(palabra: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", palabra.upper())
        if unicodedata.category(c) != "Mn" or c == "̃"  # la Ñ se queda
    ).replace("Ñ", "Ñ")


@lru_cache(maxsize=1)
def _variantes() -> tuple[frozenset[str], dict[str, str | None]]:
    """Las palabras del vocabulario (sin tildes) y cada errata de una letra con su
    arreglo. Si una errata puede venir de dos palabras, va None: no se adivina."""
    bien = frozenset(_sin_tildes(p) for p in _VOCABULARIO)
    erratas: dict[str, str | None] = {}

    def _anotar(errata: str, palabra: str) -> None:
        if errata in bien or errata in _VALIDAS_CERCANAS or len(errata) < _LARGO_MINIMO:
            return
        if errata in erratas and erratas[errata] != palabra:
            erratas[errata] = None
        else:
            erratas.setdefault(errata, palabra)

    for palabra in _VOCABULARIO:
        p = _sin_tildes(palabra)
        n = len(p)
        if n >= _LARGO_PARA_LA_LETRA_QUE_FALTA:
            for i in range(n):  # la letra que falta
                _anotar(p[:i] + p[i + 1 :], palabra)
        for i in range(n):  # la letra repetida de más
            _anotar(p[: i + 1] + p[i] + p[i + 1 :], palabra)
        for i in range(n - 1):  # dos letras seguidas cambiadas de lugar
            if p[i] != p[i + 1]:
                _anotar(p[:i] + p[i + 1] + p[i] + p[i + 2 :], palabra)
    return bien, erratas


def _en_su_caja(palabra: str, como_venia: str) -> str | None:
    if como_venia.isupper():
        return palabra.upper()
    if como_venia.islower():
        return palabra.lower()
    return None  # Mayúscula inicial o mezclada: puede ser un nombre propio.


def _corregir_tramo(tramo: str, cambios: list[tuple[str, str]]) -> str:
    _, erratas = _variantes()

    def _sub(m: re.Match[str]) -> str:
        palabra = m.group(0)
        arreglo = erratas.get(_sin_tildes(palabra))
        nueva = _en_su_caja(arreglo, palabra) if arreglo else None
        if not nueva:
            return palabra
        cambios.append((palabra, nueva))
        return nueva

    return _RE_PALABRA.sub(_sub, tramo)


def corregir_palabras_mal_escritas(texto: str) -> tuple[str, list[tuple[str, str]]]:
    """El texto con las palabras mal escritas corregidas, y lo que se cambió.

    `cambios` es la lista de pares (como venía, como quedó), para que el auditor
    lo vea en «lo que el motor corrigió».
    """
    if not texto:
        return texto, []
    cambios: list[tuple[str, str]] = []
    for patron, arreglo in _TYPOS_IA.items():
        texto, n = re.subn(patron, arreglo, texto, flags=re.IGNORECASE)
        if n:
            cambios.append((patron.replace(r"\b", "").replace(r"\s+", " "), arreglo))
    partes: list[str] = []
    ultimo = 0
    for m in _RE_INTOCABLE.finditer(texto):
        partes.append(_corregir_tramo(texto[ultimo : m.start()], cambios))
        partes.append(m.group(0))
        ultimo = m.end()
    partes.append(_corregir_tramo(texto[ultimo:], cambios))
    return "".join(partes), cambios
