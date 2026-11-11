"""La revisión del RIPS de una factura, para la pestaña «RIPS» de Validadores.

11-11-2026 — prueba y error de Validadores. Yesid: «dale, arregle los diez y
siga con Consultar».

Hasta hoy la pestaña mandaba el RIPS a la pre-auditoría antes de facturar
(`/pre-auditoria/evaluar`) y pintaba su dictamen como «Se puede radicar». Esa
pre-auditoría revisa la CUENTA —sumas, fechas, repetidos, sexo, edad—, no la
estructura del RIPS, y se hizo para que el sistema de facturación pregunte
antes de timbrar. En la prueba, un RIPS con nueve errores de estructura salió
«Se puede radicar · Sin alertas»; también una factura en $ 0, una negativa y
una fechada en el año entrante.

Aquí se juntan las tres revisiones que el motor sí sabe hacer con un RIPS, y
se dice en claro lo que NO se revisó:

  1. **La estructura**, con el validador que ya existía y solo se usaba por
     consola (`tools/validar_json_rips.py`, de agosto): campos obligatorios,
     formato de las fechas y códigos de las tablas del anexo técnico de la
     Res. 2275 de 2023. A esa resolución la derogó la Res. 948 del 14-05-2026
     (`normativa_completa.py`, verificado el 24-08-2026), y el motor no tiene
     los documentos técnicos de la nueva: por eso la pantalla no la nombra en
     el título y cada resultado dice que eso no se comparó. Con el RIPS real
     que entregó el sistema de facturación (HUS558039, del 24-08-2026, ya con
     la 948 rigiendo) no encuentra nada, que es lo que debe pasar con un RIPS
     ya validado.
  2. **Lo que no puede ser**: la factura que suma $ 0, los valores negativos,
     la atención con fecha posterior a hoy y el paciente que nace después de
     que lo atienden.
  3. **La cuenta**, con las reglas de la pre-auditoría, hablándole a quien va
     a radicar y no a quien va a timbrar.

Lo que revisa una persona desde esta pantalla queda en el libro con su
correo, y el tablero lo cuenta aparte (`preauditoria_concurrente.es_a_mano`).

Lo que esta pantalla todavía NO hace, y por eso lo dice en cada resultado: el
cruce con el XML de la factura y con el CUV, y la tarifa y el contrato (el
RIPS no dice a qué entidad se le cobra). Está en P-187 del registro.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.tz import ahora_bogota
from app.services import preauditoria_concurrente as motor
from app.services.preauditoria_contrato import Alerta
from app.services.preauditoria_reglas_duras import texto_del_item
from app.services.preauditoria_rips import MAX_POR_FAMILIA, MAX_USUARIOS, RipsFactura, traducir

# El RIPS más grande que se ha visto pesa medio megabyte (HUS559077, unos 700
# servicios). Treinta megas ya no es el RIPS de una factura.
MAX_MB = 30
MOMENTO = "antes de radicar"
# Cuántos hallazgos de estructura viajan a la pantalla. El total se dice
# siempre; un RIPS con miles de campos vacíos no necesita los miles en pantalla.
TOPE_HALLAZGOS = 200

# 11-11-2026. La pantalla titulaba «RIPS de una factura (Res. 2275 de 2023)», y
# el resto del motor ya dice «Res. 948/2026 (Res. 2275/2023 antes del
# 14-05-2026)». Las tablas del validador salieron de los anexos de la 2275, y
# nadie las ha comparado con los documentos técnicos de la 948: se dice así,
# sin afirmar que son iguales ni que cambiaron.
NO_SE_COMPARO_CON_LA_948 = (
    "Lo que haya cambiado la Res. 948 de 2026, que rige desde el 14-05-2026 y derogó "
    "la 2275 de 2023: el motor no tiene cargados sus documentos técnicos."
)

# Lo que trae el CUV (la respuesta del Ministerio) y no trae un RIPS. Los dos
# son .json y están en la misma carpeta: es el error más fácil de cometer.
CLAVES_DEL_CUV = ("CodigoUnicoValidacion", "ResultState", "ProcesoId", "ResultadosValidacion")

# Cómo se le dice a cada familia de servicios, en singular y en plural.
FAMILIAS = {
    "consultas": ("consulta", "consultas"),
    "procedimientos": ("procedimiento", "procedimientos"),
    "urgencias": ("urgencia", "urgencias"),
    "hospitalizacion": ("hospitalización", "hospitalizaciones"),
    "recienNacidos": ("recién nacido", "recién nacidos"),
    "medicamentos": ("medicamento", "medicamentos"),
    "otrosServicios": ("otro servicio", "otros servicios"),
}
# Las fechas de cada servicio que no pueden ser posteriores a hoy.
FECHAS_DEL_SERVICIO = (
    "fechaInicioAtencion",
    "fechaEgreso",
    "fechaDispensAdmon",
    "fechaSuministroTecnologia",
)

VEREDICTOS = {
    "SIN_REPAROS": "Sin reparos en lo que se pudo revisar",
    "CON_ADVERTENCIAS": "Con advertencias",
    "CON_ERRORES": "Hay que corregir antes de radicar",
}


class ArchivoNoSirve(ValueError):
    """Lo que se subió no es un RIPS que se pueda revisar. El mensaje es para
    el auditor: dice qué es el archivo y qué hacer."""


class HallazgoRips(BaseModel):
    """Un problema del RIPS: dónde está, qué pasa y cómo se arregla."""

    nivel: Literal["ERROR", "AVISO"] = "ERROR"
    donde: str = ""
    que: str = ""
    como: str = ""


class CuentaRips(BaseModel):
    """Lo que dijo la pre-auditoría de la cuenta."""

    status: Literal["APROBADO", "ADVERTENCIA", "BLOQUEO"] = "APROBADO"
    alertas: list[Alerta] = Field(default_factory=list)
    valor_en_riesgo: float = 0.0


class RevisionRips(BaseModel):
    """Lo que la pantalla muestra de un RIPS."""

    archivo: str = ""
    factura: str = ""
    usuarios: int = 0
    servicios: int = 0
    valor: float = 0.0
    veredicto: Literal["SIN_REPAROS", "CON_ADVERTENCIAS", "CON_ERRORES"] = "SIN_REPAROS"
    titulo: str = ""
    # Estructura (anexo técnico de la Res. 2275 de 2023; ver arriba lo de la 948).
    estructura: list[HallazgoRips] = Field(default_factory=list)
    estructura_errores: int = 0
    estructura_avisos: int = 0
    # Lo que no puede ser: en cero, negativo, fechas imposibles.
    coherencia: list[HallazgoRips] = Field(default_factory=list)
    # La cuenta (pre-auditoría).
    cuenta: CuentaRips = Field(default_factory=CuentaRips)
    # Qué se miró y qué no, en claro.
    revisado: list[str] = Field(default_factory=list)
    no_revisado: list[str] = Field(default_factory=list)
    con_ia: bool = False
    nota_ia: str = ""
    evento_id: Optional[int] = None


def _miles(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def _n(cuantos: int, uno: str, varios: str) -> str:
    """«1 servicio» / «3 servicios»: sin el «servicio(s)»."""
    return f"{_miles(cuantos)} {uno if cuantos == 1 else varios}"


def parece_cuv(datos: Any) -> bool:
    return isinstance(datos, dict) and any(c in datos for c in CLAVES_DEL_CUV)


def leer(crudo: bytes, nombre: str = "") -> dict:
    """De los bytes del archivo al RIPS. Si no sirve, dice por qué, en claro.

    Los archivos del sistema de facturación llegan en UTF-8 (a veces con la
    marca del inicio) y los de otros programas, en la codificación vieja de
    Windows: se intentan las dos.
    """
    como = f"«{nombre}»" if nombre else "El archivo"
    if not crudo or not crudo.strip():
        raise ArchivoNoSirve(f"{como} está vacío.")
    try:
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = crudo.decode("latin-1")
        datos = json.loads(texto)
    except ValueError:
        raise ArchivoNoSirve(
            f"{como} no es un JSON, o está dañado. El RIPS es el archivo .json "
            "que genera el sistema de facturación."
        ) from None
    if parece_cuv(datos) and "usuarios" not in datos:
        raise ArchivoNoSirve(
            f"{como} no es el RIPS: parece el CUV (la respuesta del Ministerio). "
            "Escoja el JSON del RIPS."
        )
    if not isinstance(datos, dict):
        raise ArchivoNoSirve(f"{como} no tiene la forma de un RIPS.")
    if "usuarios" not in datos:
        raise ArchivoNoSirve(f"{como} no tiene la forma de un RIPS: le falta la lista de usuarios.")
    usuarios = datos.get("usuarios")
    if not isinstance(usuarios, list) or not usuarios:
        raise ArchivoNoSirve("El RIPS no trae ningún usuario.")
    if not str(datos.get("numFactura") or "").strip():
        raise ArchivoNoSirve("Al RIPS le falta el número de la factura (numFactura).")
    if len(usuarios) > MAX_USUARIOS:
        raise ArchivoNoSirve(
            f"El RIPS trae {_miles(len(usuarios))} usuarios y el tope es "
            f"{_miles(MAX_USUARIOS)}: no parece el RIPS de una sola factura."
        )
    for u in usuarios:
        servicios = (u or {}).get("servicios") if isinstance(u, dict) else None
        if not isinstance(servicios, dict):
            continue
        for familia, registros in servicios.items():
            if isinstance(registros, list) and len(registros) > MAX_POR_FAMILIA:
                plural = FAMILIAS.get(familia, (familia, familia))[1]
                raise ArchivoNoSirve(
                    f"El RIPS trae {_miles(len(registros))} {plural} de un mismo usuario "
                    f"y el tope es {_miles(MAX_POR_FAMILIA)}: no parece el RIPS de una "
                    "sola factura."
                )
    return datos


# ── 1. La estructura ────────────────────────────────────────────────────

_RE_USUARIO = re.compile(r"^usuarios\[(\d+)\]\.?")
_RE_SERVICIO = re.compile(r"^servicios\.(\w+)\[(\d+)\]\.?")


def donde_esta(campo: str) -> str:
    """De `usuarios[0].servicios.consultas[2].codPrestador` a «Usuario 1 ·
    consulta 3 · codPrestador». El nombre del campo se deja como lo llama la
    norma: es lo que busca quien lo va a corregir."""
    resto = campo or ""
    partes: list[str] = []
    m = _RE_USUARIO.match(resto)
    if m:
        partes.append(f"Usuario {int(m.group(1)) + 1}")
        resto = resto[m.end() :]
    m = _RE_SERVICIO.match(resto)
    if m:
        singular = FAMILIAS.get(m.group(1), (m.group(1), m.group(1)))[0]
        partes.append(f"{singular} {int(m.group(2)) + 1}")
        resto = resto[m.end() :]
    if resto:
        partes.append(resto)
    return " · ".join(partes)


def revisar_estructura(datos: dict) -> list[HallazgoRips]:
    """Lo que encuentra el validador de estructura, con palabras de pantalla."""
    from tools import validar_json_rips as validador

    return [
        HallazgoRips(
            nivel="ERROR" if h.nivel == "ERROR" else "AVISO",
            donde=donde_esta(h.campo),
            que=h.detalle,
            como=h.solucion or "",
        )
        for h in validador.revisar_estructura(datos)
    ]


# ── 2. Lo que no puede ser ──────────────────────────────────────────────


def _dia(valor: Any) -> Optional[date]:
    """La fecha de un campo del RIPS (`AAAA-MM-DD` o `AAAA-MM-DD HH:MM`)."""
    if not isinstance(valor, str) or len(valor) < 10:
        return None
    try:
        return datetime.strptime(valor[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _numero(valor: Any) -> Optional[float]:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return float(valor)


def revisar_coherencia(datos: dict, hoy: Optional[date] = None) -> list[HallazgoRips]:
    """Lo que no puede ser, mírese como se mire.

    En la prueba salieron «Se puede radicar» una factura en $ 0, una con valor
    negativo y una con la atención fechada en el año entrante. La fecha
    imposible es un error; el cero y el negativo se avisan, porque en una nota
    pueden ser a propósito.
    """
    hoy = hoy or ahora_bogota().date()
    hallazgos: list[HallazgoRips] = []
    total = 0.0
    con_valor = 0
    negativos: list[str] = []
    futuras: list[str] = []
    antes_de_nacer: list[str] = []

    for iu, usuario in enumerate(datos.get("usuarios") or []):
        if not isinstance(usuario, dict):
            continue
        nace = _dia(usuario.get("fechaNacimiento"))
        if nace and nace > hoy:
            futuras.append(f"Usuario {iu + 1} · fechaNacimiento ({usuario.get('fechaNacimiento')})")
        servicios = usuario.get("servicios")
        if not isinstance(servicios, dict):
            continue
        for familia, registros in servicios.items():
            if not isinstance(registros, list):
                continue
            singular = FAMILIAS.get(familia, (familia, familia))[0]
            for js, servicio in enumerate(registros):
                if not isinstance(servicio, dict):
                    continue
                sitio = f"Usuario {iu + 1} · {singular} {js + 1}"
                valor = _numero(servicio.get("vrServicio"))
                if valor is not None:
                    con_valor += 1
                    total += valor
                    if valor < 0:
                        negativos.append(sitio)
                for campo in FECHAS_DEL_SERVICIO:
                    dia = _dia(servicio.get(campo))
                    if dia is None:
                        continue
                    if dia > hoy:
                        futuras.append(f"{sitio} · {campo} ({servicio.get(campo)})")
                    elif nace and dia < nace and familia != "recienNacidos":
                        antes_de_nacer.append(f"{sitio} · {campo} ({servicio.get(campo)})")

    def _muestra(sitios: list[str]) -> str:
        return "; ".join(sitios[:3]) + (f"; y {len(sitios) - 3} más" if len(sitios) > 3 else "")

    if futuras:
        hallazgos.append(
            HallazgoRips(
                nivel="ERROR",
                donde=_muestra(futuras),
                que=(
                    f"Hay {_n(len(futuras), 'fecha posterior', 'fechas posteriores')} a hoy "
                    f"({hoy.strftime('%d/%m/%Y')}): en un RIPS ninguna fecha puede ser futura."
                ),
                como="Revise el año y el mes con los que quedó.",
            )
        )
    if antes_de_nacer:
        hallazgos.append(
            HallazgoRips(
                nivel="ERROR",
                donde=_muestra(antes_de_nacer),
                que=(
                    f"Hay {_n(len(antes_de_nacer), 'servicio', 'servicios')} con fecha "
                    "anterior al nacimiento del paciente."
                ),
                como="O la fecha de nacimiento está mal, o la del servicio.",
            )
        )
    if negativos:
        hallazgos.append(
            HallazgoRips(
                nivel="AVISO",
                donde=_muestra(negativos),
                que=f"Hay {_n(len(negativos), 'servicio', 'servicios')} con valor negativo.",
                como="En una factura de venta los valores van en positivo; confirme que sea así.",
            )
        )
    if con_valor and total == 0:
        hallazgos.append(
            HallazgoRips(
                nivel="AVISO",
                donde="Toda la factura",
                que="Los servicios suman $ 0.",
                como="Confirme que la factura sí va en cero antes de radicarla.",
            )
        )
    return hallazgos


# ── 3. Todo junto ───────────────────────────────────────────────────────


def _lo_que_falla(e: ValidationError) -> str:
    """Un error del lector del RIPS, sin el volcado del archivo.

    Antes la pantalla mostraba el texto crudo —`[{'type': 'too_long', 'loc':
    …, 'input': [todo el archivo]`—: con un RIPS de 15 MB eran 13 millones de
    letras en pantalla.
    """
    errores = e.errors(include_input=False, include_url=False)
    primero = errores[0] if errores else {}
    campo = ""
    for tramo in primero.get("loc", ()):
        campo += f"[{tramo}]" if isinstance(tramo, int) else (f".{tramo}" if campo else str(tramo))
    donde = donde_esta(campo) or "el archivo"
    if primero.get("type") == "too_long":
        return f"El RIPS trae más servicios de los que se pueden revisar de una vez ({donde})."
    return f"El RIPS no se pudo leer: «{donde}» trae un valor que no corresponde."


def _no_revisado(rips: RipsFactura, sin_nombre: int, servicios: int, nota_ia: str) -> list[str]:
    faltan: list[str] = []
    if not rips.eps:
        faltan.append("La tarifa y el contrato: el RIPS no dice a qué entidad se le cobra.")
    if len(rips.usuarios) > 1:
        faltan.append(
            f"El sexo y la edad: la factura trae {len(rips.usuarios)} pacientes y esas "
            "reglas solo se aplican cuando hay uno."
        )
    if sin_nombre:
        faltan.append(
            (
                "El sexo, la edad y la vía: el motor no tiene el nombre del código de "
                "ningún servicio, y sin el nombre esas reglas no opinan."
                if sin_nombre == servicios
                else f"El sexo, la edad y la vía en {_miles(sin_nombre)} de los "
                f"{_miles(servicios)} servicios: el motor no tiene el nombre de esos "
                "códigos, y sin el nombre esas reglas no opinan."
            )
        )
    faltan.append(nota_ia)
    faltan.append(
        "El cruce con el XML de la factura y con el CUV: esta pantalla todavía no los recibe."
    )
    faltan.append(NO_SE_COMPARO_CON_LA_948)
    return faltan


async def revisar(
    db: Session,
    datos: dict,
    actor: str,
    archivo: str = "",
    hoy: Optional[date] = None,
) -> RevisionRips:
    """Revisa un RIPS ya leído (`leer`) y arma lo que muestra la pantalla."""
    estructura = revisar_estructura(datos)
    coherencia = revisar_coherencia(datos, hoy)

    try:
        rips = RipsFactura.model_validate(datos)
        payload, _omisiones = traducir(rips)
    except ValidationError as e:
        raise ArchivoNoSirve(_lo_que_falla(e)) from e

    respuesta = await motor.evaluar(db, payload, actor=actor, omisiones=[], momento=MOMENTO)

    servicios = len(payload.items)
    sin_nombre = sum(1 for i in payload.items if not texto_del_item(i))
    con_ia = respuesta.cruce_clinico.estado == "OK"
    if con_ia:
        nota_ia = ""
    elif respuesta.cruce_clinico.estado == "OMITIDO_SIN_NOTAS":
        nota_ia = "El cruce con la historia clínica: el RIPS no trae notas. No se usó la IA."
    else:
        nota_ia = (
            "El cruce con la historia clínica: no corrió "
            f"({respuesta.cruce_clinico.detalle or respuesta.cruce_clinico.estado}). "
            "No se usó la IA."
        )

    errores = sum(1 for h in estructura if h.nivel == "ERROR")
    avisos = len(estructura) - errores
    hay_error = bool(errores) or any(h.nivel == "ERROR" for h in coherencia)
    hay_aviso = bool(avisos) or any(h.nivel == "AVISO" for h in coherencia)
    if hay_error or respuesta.status == "BLOQUEO":
        veredicto = "CON_ERRORES"
    elif hay_aviso or respuesta.status == "ADVERTENCIA":
        veredicto = "CON_ADVERTENCIAS"
    else:
        veredicto = "SIN_REPAROS"

    revisado = [
        "La estructura del RIPS: campos obligatorios, formato de las fechas y códigos "
        "de las tablas, con las reglas del anexo técnico de la Res. 2275 de 2023.",
        "Lo que no puede ser: factura en $ 0, valores negativos y fechas imposibles.",
        "La cuenta: sumas, fechas del episodio y servicios repetidos por paciente"
        + (
            "."
            if sin_nombre == servicios or len(rips.usuarios) > 1
            else ", y el sexo, la edad y la vía donde el motor conoce el servicio."
        ),
    ]
    if con_ia:
        revisado.append(
            "El cruce de los servicios con las notas clínicas, con IA "
            f"({respuesta.cruce_clinico.modelo_utilizado or 'modelo sin nombre'})."
        )

    return RevisionRips(
        archivo=archivo,
        factura=rips.numFactura,
        usuarios=len(rips.usuarios),
        servicios=servicios,
        valor=respuesta.valor_factura,
        veredicto=veredicto,  # type: ignore[arg-type]
        titulo=VEREDICTOS[veredicto],
        estructura=estructura[:TOPE_HALLAZGOS],
        estructura_errores=errores,
        estructura_avisos=avisos,
        coherencia=coherencia,
        cuenta=CuentaRips(
            status=respuesta.status,
            alertas=respuesta.alertas,
            valor_en_riesgo=respuesta.valor_en_riesgo,
        ),
        revisado=revisado,
        no_revisado=[x for x in _no_revisado(rips, sin_nombre, servicios, nota_ia) if x],
        con_ia=con_ia,
        nota_ia=nota_ia,
        evento_id=respuesta.evento_id,
    )
