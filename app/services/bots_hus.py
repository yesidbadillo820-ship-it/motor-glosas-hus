"""Todos los bots del hospital, administrados desde la plataforma.

Hasta hoy convivían tres mundos: los conversores que corren en la nube
(Centro de Automatización), los bots de portal que corren en el PC del HUS
por la cola de Lotes (COOSALUD, SIMED), y una veintena de robots de doble
clic que cada auditor corría a mano sin que el sistema se enterara.

Este registro los declara TODOS. Cada bot dice dónde corre y cómo se
dispara:

  - "nube"   → es una ficha del Centro de Automatización (archivo entra,
               archivo sale, corre en el servidor).
  - "lotes"  → usa la cola de Lotes existente (COOSALUD / SIMED).
  - "cola"   → se encola como TrabajoBot y el agente del PC del HUS lo
               reclama, lo corre y reporta el resultado.
  - "manual" → todavía es de doble clic en el PC; la plataforma lo muestra
               con su instrucción exacta mientras pasa a la cola.

Agregar un bot es agregar una ficha acá: la pantalla, la API y el agente
del PC lo recogen solos.

LOS DATOS DE CADA BOT (07-10-2026). Hasta hoy la pantalla tenía un solo
cuadro de texto libre, y lo escrito viajaba como variables BOT_PARAM_* que
ningún bot leía: los 31 bots del PC arrancaban sin los datos que exigen y
morían en el primer renglón, o se quedaban esperando teclado. Ahora cada
ficha declara sus `campos` —los mismos que pide la línea de órdenes del
bot— y `armar_argumentos()` los valida y los convierte en la lista exacta
de argumentos que el agente le pasa al bot. Una prueba compara cada bandera
declarada acá contra el `argparse` del bot, para que no se desalineen.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

# Tipos de dato que sabe pintar la pantalla.
TIPOS_CAMPO = ("texto", "numero", "carpeta", "archivo", "casilla", "opcion", "fecha")

# La versión del agente que entiende los argumentos del formulario. Es la
# misma constante VERSION de tools/agente_bots_hus.py (una prueba lo exige):
# un agente con otra versión —o sin ninguna— se abrió antes de la última
# actualización y la pantalla pide cerrarlo y abrirlo de nuevo.
VERSION_AGENTE = "2026-10-07.3"


@dataclass(frozen=True)
class CampoBot:
    """Un dato que el bot necesita, tal como lo pide la pantalla.

    `bandera` es la del bot («--salida»). Vacía quiere decir que el dato va
    por posición, en el orden en que se declara. En un campo «opcion» sin
    bandera, la opción elegida ES la bandera («--listar», «--responder»).
    """

    nombre: str
    etiqueta: str
    tipo: str = "texto"
    bandera: str = ""
    obligatorio: bool = False
    ayuda: str = ""
    sugerido: str = ""  # lo que aparece escrito de entrada en el formulario
    opciones: tuple[tuple[str, str], ...] = ()  # (valor, texto) para «opcion»
    formato_fecha: str = "%Y-%m-%d"  # cómo la espera el bot
    # "" = un solo valor · "repetir" = --x a --x b · "juntos" = --x a b.
    # En la pantalla van uno por renglón.
    varios: str = ""

    def como_dict(self) -> dict[str, Any]:
        return {
            "nombre": self.nombre,
            "etiqueta": self.etiqueta,
            "tipo": self.tipo,
            "obligatorio": self.obligatorio,
            "ayuda": self.ayuda,
            "sugerido": self.sugerido,
            "opciones": [{"valor": v, "texto": t} for v, t in self.opciones],
            "varios": bool(self.varios),
        }


@dataclass(frozen=True)
class BotHUS:
    id: str
    nombre: str
    sistema: str  # COOSALUD, SIMED, DGH, ADRES, PDF, XML…
    que_hace: str
    donde_corre: str  # "nube" | "pc_hus"
    disparo: str  # "automatizacion" | "lotes" | "cola" | "manual"
    archivo: str = ""  # módulo/cmd en tools/
    automatizacion_id: str = ""  # si disparo == "automatizacion"
    comando_pc: str = ""  # cómo lo corre el agente del PC (si "cola")
    parametros_ayuda: str = ""  # qué parámetros espera (texto para el auditor)
    riesgo: str = ""  # advertencias (piloto de 1 factura, CUV, etc.)
    grupo: str = "Portales"
    campos: tuple[CampoBot, ...] = ()  # los datos que pide (ver armar_argumentos)
    al_menos_uno: tuple[tuple[str, ...], ...] = ()  # de cada grupo, uno lleno
    excluyentes: tuple[tuple[str, ...], ...] = ()  # de cada grupo, solo uno
    # (campo, el que exige, por qué): si el primero se llena, el segundo también.
    # 06-11-2026: «Enviar sin Nota de Ajuste» exige «Una sola factura».
    requiere: tuple[tuple[str, str, str], ...] = ()
    limite_minutos: int = 60  # tope de una corrida en el PC

    def como_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "sistema": self.sistema,
            "que_hace": self.que_hace,
            "donde_corre": self.donde_corre,
            "disparo": self.disparo,
            "archivo": self.archivo,
            "automatizacion_id": self.automatizacion_id,
            "parametros_ayuda": self.parametros_ayuda,
            "riesgo": self.riesgo,
            "grupo": self.grupo,
            "campos": [c.como_dict() for c in self.campos],
            "al_menos_uno": [list(g) for g in self.al_menos_uno],
            "excluyentes": [list(g) for g in self.excluyentes],
            "requiere": [list(r) for r in self.requiere],
            "limite_minutos": self.limite_minutos,
        }


def _b(**kw) -> BotHUS:
    return BotHUS(**kw)


def _c(nombre: str, etiqueta: str, tipo: str = "texto", bandera: str = "", **kw) -> CampoBot:
    return CampoBot(nombre=nombre, etiqueta=etiqueta, tipo=tipo, bandera=bandera, **kw)


# Campos que se repiten en muchos bots.
_NAVEGADOR = _c(
    "con_cabeza",
    "Mostrar el navegador",
    "casilla",
    "--con-cabeza",
    ayuda="Para mirar lo que hace el bot. Solo funciona si el agente corre con la sesión abierta.",
)
_SIMULACRO = _c(
    "simulacro",
    "Simulacro (solo muestra qué haría, no escribe nada)",
    "casilla",
    "--simulacro",
)
_SIN_SUBCARPETAS = _c(
    "sin_recursion", "Solo esa carpeta, sin entrar a las subcarpetas", "casilla", "--sin-recursion"
)


def _radicador(*extra: CampoBot, con_navegador: bool = True) -> tuple[CampoBot, ...]:
    """Los datos de los radicadores autónomos (radicador_comun). Sin `con_navegador`
    donde el navegador es el de la persona y siempre se ve (GENESIS)."""
    return (
        _c(
            "limite",
            "Cuántas facturas radicar",
            "numero",
            "--limite",
            sugerido="1",
            ayuda="Sin la casilla del piloto, radica UNA sola aunque aquí diga más.",
        ),
        _c(
            "piloto_ok",
            "Ya revisé en el portal la factura piloto",
            "casilla",
            "--piloto-ok",
            ayuda="Márquela solo después de mirar en el portal que la primera quedó bien.",
        ),
        *((_NAVEGADOR,) if con_navegador else ()),
        *extra,
    )


CATALOGO_BOTS: tuple[BotHUS, ...] = (
    # ── Portales de EPS (PC del HUS) ─────────────────────────────────────
    _b(
        id="coosalud-responder",
        nombre="Responder glosas en COOSALUD",
        sistema="COOSALUD",
        que_hace="Carga las respuestas del lote al portal VCO de COOSALUD, factura por factura, con evidencia.",
        donde_corre="pc_hus",
        disparo="lotes",
        archivo="tools/responder_glosas_coosalud.py",
        riesgo="Correr piloto de 1 factura antes del masivo.",
    ),
    _b(
        id="coosalud-radicar",
        nombre="Radicar respuestas en COOSALUD (autónomo)",
        sistema="COOSALUD",
        que_hace=(
            "Toma del libro de radicación las glosas que un humano ya aprobó y "
            "las radica solo en el portal, guardando el comprobante."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_coosalud.py",
        comando_pc="py tools/radicar_glosas_coosalud.py",
        campos=_radicador(),
        riesgo=(
            "PILOTO OBLIGATORIO: radica 1 factura y se detiene. Revísela en el "
            "portal antes de pedir el masivo (casilla «Ya revisé en el portal la "
            "factura piloto»)."
        ),
    ),
    _b(
        # 03-12-2026 (G-59): «no me mande a subir nada a mano o desde otra parte que no
        # sea en la bandeja del motor». Como FOMAG: el robot escribe cada objeción.
        id="simed-radicar",
        nombre="Radicar respuestas en SIMED (Dispensario)",
        sistema="SIMED",
        que_hace=(
            "Contesta en el SIMED las glosas del Dispensario que ya están listas en el "
            "motor: en cada objeción pone el escrito del motor con aceptado 0 y sube el PDF "
            "radicable; después oprime el botón verde, toma el pantallazo y deja la glosa "
            "radicada en el motor."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_simed.py",
        comando_pc="py tools/radicar_glosas_simed.py",
        campos=_radicador(
            _c(
                "ensayo",
                "Ensayo: llenar la primera objeción SIN guardar (una factura)",
                "casilla",
                "--ensayo",
                ayuda="Deja un pantallazo de cómo quedaría y cierra sin «Confirmar». No toca "
                "el libro de radicación. Va con la factura de abajo.",
            ),
            _c(
                "factura",
                "Factura del ensayo",
                bandera="--factura",
                ayuda="Ej. HUS0000568991. Solo para el ensayo.",
            ),
        ),
        riesgo=(
            "Usa el usuario y la clave del SIMED guardados en el PC (SIMED_USER y "
            "SIMED_PASSWORD). Si una objeción acepta plata, o el SIMED y el motor no tienen "
            "las mismas objeciones, no la radica: queda para una persona. PRIMERO el "
            "ensayo, después el PILOTO de 1 factura."
        ),
        # 17-12-2026, HUS0000582761: 96 objeciones, cada una con su PDF y, si la grilla no
        # deja ver el servicio, una vuelta antes para leerlo. En 60 minutos no cabía.
        limite_minutos=180,
    ),
    _b(
        # 09-12-2026 (G-63): «no, la idea es que se radique todo desde el motor como ya se
        # habia quedado claro en la bitacora». Lo que hace sale de la grabación de Yesid.
        id="dusakawi-radicar",
        nombre="Radicar respuestas en DUSAKAWI (SIE)",
        sistema="DUSAKAWI",
        que_hace=(
            "Contesta en SIE, la plataforma de DUSAKAWI EPS-I, las glosas que ya están listas "
            "en el motor: en «Respuesta Glosa 1» abre la factura, pone en cada renglón la "
            "respuesta y la observación del motor, sube el PDF radicable en «Soportes "
            "Adicionales» y oprime «Enviar»; toma el pantallazo y deja la glosa radicada en "
            "el motor."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_dusakawi.py",
        comando_pc="py tools/radicar_glosas_dusakawi.py",
        campos=_radicador(
            _c(
                "ensayo",
                "Ensayo: llenar el primer renglón SIN enviar (una factura)",
                "casilla",
                "--ensayo",
                ayuda="Deja un pantallazo de cómo quedaría y sale sin subir el PDF ni oprimir "
                "«Enviar». No toca el libro de radicación. Va con la factura de abajo.",
            ),
            _c(
                "factura",
                "Factura del ensayo",
                bandera="--factura",
                ayuda="Ej. HUS0000566059. Solo para el ensayo.",
            ),
        ),
        riesgo=(
            "Usa el usuario y la clave de SIE guardados en el PC (DUSAKAWI_USER y "
            "DUSAKAWI_PASSWORD). Hoy solo radica la extemporánea (RE9502, «Glosa 996 (GI = "
            "0)»), con la misma observación en todos los renglones; si el motor trae otra "
            "respuesta, plata aceptada o renglones que no cuadran con SIE, queda para una "
            "persona. PRIMERO el ensayo, después el PILOTO de 1 factura."
        ),
    ),
    _b(
        # 09-12-2026 (P-263, G-73): «Se construye, como el de Horus». Las piezas del portal
        # son las del robot de consola que radicó la NG-454-68001 el 25-11-2026.
        id="genesis-radicar",
        nombre="Radicar respuestas en GENESIS (PROTEGER)",
        sistema="PROTEGER",
        que_hace=(
            "Contesta en GENESIS, el portal de PROTEGER EPS, las glosas que ya están listas en "
            "el motor: busca la NG de la factura en «Notificación Glosa», abre «Gestionar "
            "Glosa», pone lo aceptado y el escrito del motor, el CUV, el .zip con el PDF "
            "radicable y el .json del RIPS, y guarda. Comprueba que la NG salió de "
            "pendientes, toma el pantallazo y deja la glosa radicada en el motor."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_genesis.py",
        comando_pc="py tools/radicar_glosas_genesis.py",
        campos=_radicador(
            _c(
                "ensayo",
                "Ensayo: llenar «Gestionar Glosa» SIN guardar (una factura)",
                "casilla",
                "--ensayo",
                ayuda="Deja un pantallazo de cómo quedaría y recarga la página sin guardar. "
                "No toca el libro de radicación. Va con la factura de abajo.",
            ),
            _c(
                "factura",
                "Factura del ensayo",
                bandera="--factura",
                ayuda="Ej. HUS0000574344. Solo para el ensayo.",
            ),
            con_navegador=False,
        ),
        riesgo=(
            "No tiene la clave de GENESIS: antes, una persona abre en el PC el Chrome de "
            "GENESIS con tools\\ABRIR_CHROME_GENESIS.cmd (sesión normal) y entra con su "
            "usuario; el robot usa esa sesión. Sin ese Chrome, la glosa queda en «La radica "
            "una persona». Radica las glosas de un solo servicio en GENESIS, con un solo "
            "escrito; si el valor de GENESIS no es el del motor o la factura sale en dos NG, "
            "queda para una persona. PRIMERO el ensayo, después el PILOTO de 1 factura."
        ),
    ),
    _b(
        id="mutualser-radicar",
        nombre="Radicar respuestas en Mutual Ser (autónomo)",
        sistema="MUTUAL SER",
        que_hace=(
            "Cierra en el portal de Mutual Ser las respuestas ya aprobadas, "
            "reusando una sesión sembrada a mano (el portal pide reCAPTCHA)."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_mutual_ser.py",
        comando_pc="py tools/radicar_glosas_mutual_ser.py",
        campos=_radicador(
            _c(
                "cdp",
                "Chrome del auditor ya abierto (CDP)",
                bandera="--cdp",
                ayuda="Ej. http://127.0.0.1:9222 — su Chrome abierto con "
                "--remote-debugging-port=9222 y con la sesión del portal ya iniciada.",
            ),
            _c(
                "storage_state",
                "Archivo de la sesión guardada",
                "archivo",
                "--storage-state",
                ayuda="Si se deja vacío: data/mutualser_sesion.json",
            ),
        ),
        riesgo=(
            "MUTUAL SER PIDE reCAPTCHA. Lo fiable es engancharse a SU Chrome: "
            "ábralo con --remote-debugging-port=9222, entre al portal a mano, y "
            "escriba http://127.0.0.1:9222 en «Chrome del auditor ya abierto». "
            "Sin sesión, las glosas se marcan HUMANO_REQUERIDO. PILOTO "
            "OBLIGATORIO de 1 factura."
        ),
    ),
    _b(
        # 27-11-2026 (G-59): «desde el motor hacer todo». En Horus el formulario de
        # respuesta ES la radicación: el robot escribe cada renglón y lo guarda.
        id="fomag-radicar",
        nombre="Radicar respuestas en FOMAG (Horus)",
        sistema="FOMAG",
        que_hace=(
            "Contesta en Horus (pestaña PENDIENTES) las glosas de FOMAG que ya están "
            "listas en el motor: en cada renglón pone el código de respuesta, el escrito, "
            "lo aceptado y lo no aceptado, y sube el PDF radicable. Guarda, toma el "
            "pantallazo y deja la glosa radicada en el motor."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_glosas_fomag.py",
        comando_pc="py tools/radicar_glosas_fomag.py",
        campos=_radicador(
            _c(
                "ensayo",
                "Ensayo: llenar el formulario SIN guardar (una factura)",
                "casilla",
                "--ensayo",
                ayuda="Deja un pantallazo de cómo quedaría y cierra sin guardar. No toca el "
                "libro de radicación. Va con la factura de abajo.",
            ),
            _c(
                "factura",
                "Factura del ensayo",
                bandera="--factura",
                ayuda="Ej. HUS0000580849. Solo para el ensayo.",
            ),
        ),
        riesgo=(
            "HORUS PIDE reCAPTCHA. El robot abre la ventana de Horus con el usuario y la "
            "clave de FOMAG ya escritos (las variables FOMAG_USER y FOMAG_PASSWORD del "
            "PC); si Horus pide «No soy un robot», márquelo usted y oprima INGRESAR: el "
            "robot espera 4 minutos y sigue solo. Sin eso, las glosas quedan en «La "
            "radica una persona». PRIMERO el ensayo, después el PILOTO de 1 factura."
        ),
    ),
    _b(
        id="coosalud-verificar",
        nombre="Verificar radicación COOSALUD",
        sistema="COOSALUD",
        que_hace="Recorre el portal y confirma qué facturas del lote quedaron radicadas de verdad.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/verificar_glosas_coosalud.py",
        comando_pc="py tools/verificar_glosas_coosalud.py",
        campos=(
            _c("facturas", "Facturas (separadas por coma)", bandera="--facturas"),
            _c("lista", "…o una lista TXT (una factura por renglón)", "archivo", "--lista"),
            _c("excel", "…o el Excel consolidado", "archivo", "--excel"),
            _c("hoja", "Hoja del Excel", bandera="--hoja", sugerido="BASE"),
            _c(
                "salida",
                "Dónde guardar el resultado (CSV)",
                "archivo",
                "--salida",
                ayuda="Si se deja vacío: verificacion_coosalud.csv en la carpeta del motor.",
            ),
            _NAVEGADOR,
        ),
        al_menos_uno=(("facturas", "lista", "excel"),),
        excluyentes=(("facturas", "lista", "excel"),),
    ),
    _b(
        id="simed-responder",
        nombre="Responder glosas en SIMED (Dispensario)",
        sistema="SIMED",
        que_hace="Carga las respuestas del lote al SIMED del Dispensario Médico.",
        donde_corre="pc_hus",
        disparo="lotes",
        archivo="tools/responder_glosas_simed.py",
        riesgo="Piloto de 1 factura antes del masivo.",
    ),
    _b(
        id="simed-soportes",
        nombre="Cargar soportes en SIMED",
        sistema="SIMED",
        que_hace="Sube los PDF de soporte de cada factura al SIMED.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/cargar_soportes_simed.py",
        comando_pc="py tools/cargar_soportes_simed.py",
        campos=(
            _c(
                "destino",
                "Carpeta base con las subcarpetas <GESTOR>\\<NOTA>",
                "carpeta",
                "--destino",
                obligatorio=True,
            ),
            _c("solo", "Solo esta nota (piloto)", bandera="--solo"),
            _c("lista", "…o la lista de notas (Excel/CSV)", "archivo", "--lista"),
            _c("todas", "…o todas las que encuentre", "casilla", "--todas"),
            _c("reporte", "Dónde guardar el reporte (CSV)", "archivo", "--reporte"),
            _NAVEGADOR,
        ),
        al_menos_uno=(("solo", "lista", "todas"),),
        limite_minutos=180,
    ),
    _b(
        id="fomag-responder",
        nombre="Responder glosas FOMAG",
        sistema="FOMAG",
        que_hace="Carga las respuestas al portal del FOMAG.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/responder_glosas_fomag.py",
        comando_pc="py tools/responder_glosas_fomag.py",
        campos=(
            _c(
                "modo",
                "Qué hacer",
                "opcion",
                obligatorio=True,
                opciones=(
                    ("--listar", "Solo listar la grilla a un CSV (no toca nada)"),
                    ("--diagnostico", "Diagnóstico del formulario de una factura"),
                    ("--responder", "Responder las glosas ratificadas"),
                ),
            ),
            _c(
                "tab",
                "Pestaña del portal",
                "opcion",
                "--tab",
                sugerido="RATIFICADAS",
                opciones=tuple(
                    (t, t)
                    for t in (
                        "RATIFICADAS",
                        "RADICADAS",
                        "PENDIENTES",
                        "CONCILIACION",
                        "CONSOLIDADO",
                        "HISTORICO",
                    )
                ),
            ),
            _c("solo", "Una sola factura (piloto)", bandera="--solo"),
            _c("facturas", "…o varias, separadas por coma", bandera="--facturas"),
            _c("lista", "…o una lista TXT", "archivo", "--lista"),
            _c(
                "pdf_dir",
                "Carpeta con los PDF de respuesta (<factura>.pdf)",
                "carpeta",
                "--pdf-dir",
            ),
            _c("texto_archivo", "TXT con el texto de respuesta", "archivo", "--texto-archivo"),
            _c("cod", "Código RTA2", bandera="--cod"),
            _c("max_filas", "Piloto: máximo de filas por factura", "numero", "--max-filas"),
            _c(
                "sin_guardar",
                "Piloto seguro: llenar sin dar GUARDAR RESPUESTA",
                "casilla",
                "--sin-guardar",
            ),
            _c("evidencias", "Carpeta de pantallazos", "carpeta", "--evidencias"),
            _c("reporte", "Dónde guardar el reporte (CSV)", "archivo", "--reporte"),
            _c(
                "con_cabeza",
                "Mostrar el navegador (OBLIGATORIO la primera vez: captcha)",
                "casilla",
                "--con-cabeza",
            ),
        ),
        excluyentes=(("solo", "facturas", "lista"),),
        limite_minutos=180,
        riesgo="Piloto de 1 factura antes del masivo.",
    ),
    _b(
        id="mutual-responder",
        nombre="Responder glosas MUTUAL SER",
        sistema="MUTUAL SER",
        # 05-11-2026: también la respuesta inicial (RESPONDER GLOSA), con un texto por
        # código de glosa, y con el MASIVO de DGH como Excel. Yesid: «toca responder a
        # la pagina de ellos de forma masiva … desde la pagina el motor de glosas».
        que_hace=(
            "Carga las respuestas al portal Zona Ser de MUTUAL SER: la respuesta inicial "
            "(RESPONDER GLOSA) o la subsanación, según en cuál esté cada factura. A cada "
            "glosa le pone el texto de su código."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/responder_glosas_mutual_ser.py",
        comando_pc="py tools/responder_glosas_mutual_ser.py",
        campos=(
            _c(
                "excel",
                "Excel de respuestas",
                "archivo",
                "--excel",
                ayuda="El MASIVO de DGH (el mismo que se le manda al Ing. Nelson) o el del "
                "extractor de los PDF de trámite.",
            ),
            # 06-11-2026, la entrada única: la revisión previa con el libro de Cartera
            # que se subió en «Subir Excel». El robot lo baja del motor.
            _c(
                "proceso",
                "…o el libro de «Subir Excel» (número del proceso)",
                "numero",
                "--proceso",
                ayuda="Lo llena la pantalla «Subir Excel». Solo para la revisión previa: el "
                "libro de Cartera no trae los textos de las respuestas.",
            ),
            _c("solo", "Una sola factura (piloto)", bandera="--solo"),
            _c("facturas", "…o varias, separadas por coma", bandera="--facturas"),
            _c("lista", "…o una lista TXT", "archivo", "--lista"),
            _c("todas", "…o todas las del Excel", "casilla", "--todas"),
            # 06-11-2026: obligatorio. Sin él, el robot abría un Chrome automático
            # oculto y el cortafuegos de Zona Ser lo bloquea como robot (la página de
            # error del «Codigo del Evento 20000051»).
            _c(
                "cdp",
                "Chrome del auditor ya abierto (CDP)",
                bandera="--cdp",
                obligatorio=True,
                sugerido="http://127.0.0.1:9222",
                ayuda="Abra antes Chrome con tools\\ABRIR_CHROME_ZONASER.cmd (doble clic) y "
                "entre a Zona Ser en esa ventana. Sin esto, el cortafuegos de Mutual Ser "
                "bloquea al robot.",
            ),
            _c("storage_state", "Archivo de la sesión guardada", "archivo", "--storage-state"),
            _c(
                "soportes",
                "Carpeta con los PDF de soporte",
                "carpeta",
                "--soportes",
                ayuda="La carpeta, no el PDF: un PDF por factura con su número "
                "(HUS0000554729.pdf). El robot comprueba que cada PDF quede en el portal; "
                "sin carpeta solo pone el valor y el texto.",
            ),
            _c("codigo", "Código de respuesta", bandera="--codigo", sugerido="RE9901"),
            _c(
                "finalizar",
                "ENVIAR al terminar (sin esto solo llena, no envía)",
                "casilla",
                "--finalizar",
                ayuda="Elige el código, envía, confirma y guarda el pantallazo del aviso "
                "«Respuesta de glosa enviada» en PNG y en PDF, en D:\\USUARIO CARTERA\\"
                "Documents\\MUTUAL SER <fecha>\\EVIDENCIA. Si el portal no muestra el "
                "aviso, la factura queda en ERROR.",
            ),
            _c(
                "revisar",
                "Solo revisar antes (no llena ni envía)",
                "casilla",
                "--revisar",
                ayuda="Abre cada factura y lee sus glosas: cuáles se pueden llenar, cuáles "
                "bloquea el portal (por ejemplo «por subsanar por nota de ajuste»), qué "
                "códigos no tienen texto y, con el MASIVO de DGH, si DGH y el portal cuadran.",
            ),
            _c(
                "sin_nota_de_ajuste",
                "Si el portal pide la nota de ajuste: enviar sin ella",
                "casilla",
                "--sin-nota-de-ajuste",
                ayuda="Con glosas de autorización «por subsanar por nota de ajuste», el "
                "portal pregunta si se envía sin la nota. Marcarla es decisión de Yesid: se "
                "envían las demás glosas y las de autorización quedan sin la nota. Sin "
                "marcarla, el robot cancela esa ventana y no envía.",
            ),
            _c("max_items", "Piloto: máximo de ítems por factura", "numero", "--max-items"),
            _c("reporte", "Dónde guardar el reporte (CSV)", "archivo", "--reporte"),
            _NAVEGADOR,
        ),
        al_menos_uno=(("solo", "facturas", "lista", "todas"), ("excel", "proceso")),
        excluyentes=(("solo", "facturas", "lista", "todas"), ("excel", "proceso")),
        # Yesid, 06-11-2026: «La decisión "Enviar sin Nota de Ajuste" debe quedar
        # registrada por factura, con usuario, fecha y hora. No debe heredarse
        # automáticamente a otras facturas». Una factura por trabajo: el trabajo
        # guarda quién lo pidió, cuándo y para cuál factura.
        requiere=(
            (
                "sin_nota_de_ajuste",
                "solo",
                "esa autorización es por factura, y queda anotada con quién la dio y cuándo",
            ),
            (
                "proceso",
                "revisar",
                "el libro de Cartera no trae los textos, así que con él solo se revisa",
            ),
        ),
        limite_minutos=180,
        riesgo=(
            "PILOTO OBLIGATORIO: primero una factura con «máximo de ítems» 1 y SIN «ENVIAR», "
            "y mirarla en el portal. Antes, doble clic en tools\\ABRIR_CHROME_ZONASER.cmd: "
            "abre un solo Chrome limpio con el puerto del robot. En esa ventana se entra a "
            "Zona Ser a mano (reCAPTCHA) y se abre la lista por el menú, sin recargarla: "
            "el cortafuegos de Mutual Ser bloquea como robot a quien la recarga."
        ),
    ),
    _b(
        id="mutual-extraer",
        nombre="Extraer respuestas MUTUAL SER",
        sistema="MUTUAL SER",
        que_hace="Baja del portal las respuestas ya radicadas para archivarlas.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/extraer_respuestas_glosa_mutualser.py",
        comando_pc="py tools/extraer_respuestas_glosa_mutualser.py",
        campos=(
            _c("pdf", "Un solo PDF de trámite de objeción", "archivo", "--pdf"),
            _c("carpeta", "…o la carpeta con varios PDF", "carpeta", "--carpeta"),
            _c("salida", "Excel de salida (.xlsx)", "archivo", "--salida", obligatorio=True),
        ),
        al_menos_uno=(("pdf", "carpeta"),),
        excluyentes=(("pdf", "carpeta"),),
    ),
    # ── DGH (programa de escritorio del hospital) ────────────────────────
    _b(
        id="dgh-responder",
        nombre="Responder glosas en DGH",
        sistema="DGH",
        que_hace="Registra las respuestas en Dinámica Gerencial (el ERP de escritorio del hospital).",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/responder_glosas_dgh.py",
        comando_pc="py tools/responder_glosas_dgh.py",
        campos=(
            _c("excel", "Excel de respuestas", "archivo", "--excel", obligatorio=True),
            _c("solo", "Solo esta factura (recomendado)", bandera="--solo"),
            _c("todas", "…o todas las facturas del Excel", "casilla", "--todas"),
            _c("cod_respuesta", "Código RE por defecto", bandera="--cod-respuesta"),
            _c(
                "grabar",
                "GRABAR de verdad (sin esto es piloto y no graba)",
                "casilla",
                "--grabar",
            ),
            _c(
                "calibrar",
                "Solo calibrar: mueve el mouse sin hacer clic",
                "casilla",
                "--calibrar",
            ),
            _c("lento", "Pausa extra entre pasos (segundos)", "numero", "--lento"),
        ),
        al_menos_uno=(("solo", "todas"),),
        excluyentes=(("solo", "todas"),),
        grupo="DGH",
    ),
    _b(
        id="dgh-tramites",
        nombre="Trámites masivos en DGH",
        sistema="DGH",
        que_hace="Arma el MASIVO de trámites de DGH (la respuesta de cada concepto) desde el export de SEGUIMIENTO.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/respuesta_tramites_dgh.py",
        comando_pc="py tools/respuesta_tramites_dgh.py",
        campos=(
            _c(
                "plantilla",
                "Export de trámites de DGH (PARA CARGUE DE TRAMITES…)",
                "archivo",
                "--plantilla",
                obligatorio=True,
            ),
            _c(
                "carpeta",
                "Carpeta(s) CARGUE MASIVO COOSALUD",
                "carpeta",
                "--carpeta",
                varios="repetir",
                ayuda="Una por renglón.",
            ),
            _c(
                "radicaciones",
                "Fuentes extra de fechas de radicación",
                "archivo",
                "--radicaciones",
                varios="repetir",
                ayuda="Excel o carpetas, uno por renglón.",
            ),
            _c(
                "glosas_y_devoluciones",
                "Hoja de Cartera GLOSAS_Y_DEVOLUCIONES (radicación y días a la recepción)",
                "archivo",
                "--glosas-y-devoluciones",
                ayuda="Su cuenta manda en la extemporaneidad (CO-04). Sin ella se cuenta "
                "con la radicación del portal VCO.",
            ),
            _c(
                "fecha_cargue",
                "Fecha del cargue",
                "fecha",
                "--fecha-cargue",
                formato_fecha="%d/%m/%Y",
                ayuda="Si se deja vacía, la de hoy.",
            ),
            _c("salida", "Archivo final", "archivo", "--salida"),
            _c(
                "texto_calidad",
                "TXT con la respuesta de CALIDAD a tiempo",
                "archivo",
                "--texto-calidad",
                ayuda="Sin él, la calidad a tiempo queda en blanco y en el REVISAR (P-10).",
            ),
            _c(
                "omitir_facturas",
                "TXT con facturas que YA se subieron (se dejan fuera)",
                "archivo",
                "--omitir-facturas",
            ),
            _c(
                "max_facturas_lote",
                "Máximo de facturas por archivo",
                "numero",
                "--max-facturas-lote",
                sugerido="400",
            ),
        ),
        al_menos_uno=(("carpeta", "radicaciones"),),
        grupo="DGH",
    ),
    _b(
        id="dgh-corregir",
        nombre="Corregir errores de cargue DGH",
        sistema="DGH",
        que_hace="Repara los registros que DGH rechazó en un cargue anterior.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/corregir_errores_dgh.py",
        comando_pc="py tools/corregir_errores_dgh.py",
        campos=(
            _c(
                "errores",
                "Excel de errores de DGH (VALIDACIONIMPORTACION)",
                "archivo",
                "--errores",
                obligatorio=True,
            ),
            _c(
                "objeciones",
                "El OBJECIONES.xlsx que se subió a DGH",
                "archivo",
                "--objeciones",
                obligatorio=True,
            ),
            _c("salida", "Dónde guardar el reintento", "archivo", "--salida"),
        ),
        grupo="DGH",
    ),
    # 03-12-2026 (CO-32, Parte 3): la base de DGH de un paquete de COOSALUD. Lo
    # encola la página del paquete («Buscar la base en el PC»): el robot baja del
    # motor la lista de facturas, busca los exports de DGH en Descargas, Escritorio
    # y Documentos de la sesión del auditor (CO-17: cada factura de una sola base)
    # y le sube al motor la base recortada. Con ella, el motor arma los OBJECIONES.
    _b(
        id="coosalud-base-dgh",
        nombre="Base de DGH de un paquete COOSALUD",
        sistema="DGH",
        que_hace=(
            "Busca en el PC las bases de DGH de las facturas de un paquete de COOSALUD, las "
            "recorta y se la sube al motor, que arma los OBJECIONES."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/filtrar_base_dgh.py",
        comando_pc="py tools/filtrar_base_dgh.py --buscar",
        parametros_ayuda="El número del proceso del paquete (lo pone la página del paquete).",
        riesgo="Solo lee las bases del PC: no escribe en DGH ni en ningún portal.",
        campos=(
            _c(
                "proceso",
                "Número del proceso del paquete (en «Subir Excel»)",
                "numero",
                "--proceso",
                obligatorio=True,
                ayuda="Lo pone la página del paquete al pedir la base.",
            ),
        ),
        grupo="DGH",
        limite_minutos=90,
    ),
    # ── Radicación y facturación ─────────────────────────────────────────
    _b(
        id="radicador",
        nombre="Radicador de facturación",
        sistema="FACTURACIÓN",
        que_hace="Radica facturas en el portal de la entidad con sus soportes.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radicar_facturacion.py",
        comando_pc="py tools/radicar_facturacion.py",
        campos=(
            _c(
                "origen",
                "Carpeta raíz del lote de facturación",
                "carpeta",
                "--origen",
                obligatorio=True,
            ),
            _c("destino", "Carpeta donde armar los paquetes", "carpeta", "--destino"),
            _c("entidad", "Solo esta entidad", bandera="--entidad"),
            _c(
                "layout",
                "Cómo está organizado el lote",
                "opcion",
                "--layout",
                sugerido="carpeta-factura",
                opciones=(
                    ("carpeta-factura", "Una carpeta por factura"),
                    ("lote", "Muchos archivos por carpeta (share)"),
                ),
            ),
            _c("manifiesto", "Manifiesto factura → entidad (CSV/XLSX)", "archivo", "--manifiesto"),
            _c("armar", "Armar los paquetes (carpetas y renombrado)", "casilla", "--armar"),
            _c("hacer_zip", "Comprimir cada paquete a ZIP", "casilla", "--zip"),
            _c("mover", "Mover en vez de copiar", "casilla", "--mover"),
            _c(
                "forzar",
                "Armar también las que están en REVISAR_TIPIFICACION",
                "casilla",
                "--forzar",
            ),
            _c("fecha", "Fecha para el nombre del ZIP", "fecha", "--fecha", formato_fecha="%Y%m%d"),
            _c("consecutivo", "Consecutivo inicial de los ZIP", "numero", "--consecutivo-inicial"),
            _c(
                "dry_run",
                "Simulacro (solo reporta, no toca archivos)",
                "casilla",
                "--dry-run",
            ),
            _c("reporte", "Reporte (CSV)", "archivo", "--reporte"),
            _c("xlsx", "Reporte en Excel", "archivo", "--xlsx"),
        ),
        limite_minutos=120,
        grupo="Radicación",
    ),
    _b(
        id="explorador-radicacion",
        nombre="Explorador de radicación",
        sistema="FACTURACIÓN",
        que_hace="Recorre el share y arma el tablero de qué está radicado y qué no.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/explorador_radicacion.py",
        comando_pc="py tools/explorador_radicacion.py",
        campos=(
            _c(
                "reporte",
                "Reporte del radicador (CSV o XLSX)",
                "archivo",
                "--reporte",
                obligatorio=True,
            ),
            _c("salida", "Dónde guardar el explorador (HTML)", "archivo", "--salida"),
            _c("titulo", "Título", bandera="--titulo"),
        ),
        grupo="Radicación",
    ),
    _b(
        id="verificar-radicacion",
        nombre="Verificar radicación",
        sistema="FACTURACIÓN",
        que_hace="Confirma contra el portal qué facturas quedaron radicadas.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/verificar_radicacion.py",
        comando_pc="py tools/verificar_radicacion.py",
        campos=(
            _c("carpeta", "Carpeta del lote a radicar", "carpeta", obligatorio=True),
            _c("lista", "Solo estas facturas (TXT)", "archivo", "--lista"),
            _c("salida", "Dónde guardar el Excel", "archivo", "--salida"),
        ),
        grupo="Radicación",
    ),
    # ── ADRES / FURIPS ───────────────────────────────────────────────────
    _b(
        id="adres-furips",
        nombre="Validador FURIPS (ADRES)",
        sistema="ADRES",
        que_hace="Valida reclamaciones FURIPS 1/2 contra la Circular 022/2023 y cruza con soportes.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/adres/validar_furips.py",
        comando_pc="py tools/adres/validar_furips.py",
        campos=(
            _c("raiz", "Raíz con las carpetas de factura (masivo)", "carpeta", "--raiz"),
            _c("carpeta", "…o la carpeta de UNA factura", "carpeta", "--carpeta"),
            _c("furips1", "TXT FURIPS 1 (si no, lo busca solo)", "archivo", "--furips1"),
            _c("furips2", "TXT FURIPS 2 (si no, lo busca solo)", "archivo", "--furips2"),
            _c(
                "salida", "Dónde guardar el informe (una carpeta o un .xlsx)", "archivo", "--salida"
            ),
            _c("sin_pdf", "No leer los PDF (más rápido)", "casilla", "--sin-pdf"),
        ),
        al_menos_uno=(("raiz", "carpeta"),),
        excluyentes=(("raiz", "carpeta"),),
        limite_minutos=180,
        grupo="ADRES",
    ),
    _b(
        id="adres-baja-cartera",
        nombre="Informe de baja de cartera",
        sistema="ADRES",
        que_hace="Genera el informe Word + Excel de baja de facturas (Res. 577/2019), con OCR.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/generar_informe_baja_cartera.py",
        comando_pc="py tools/generar_informe_baja_cartera.py",
        campos=(
            _c(
                "raiz",
                "Raíz con las carpetas de factura",
                "carpeta",
                "--raiz",
                obligatorio=True,
            ),
            _c("salida", "Dónde guardar el Word", "archivo", "--salida"),
            _c("salida_excel", "Dónde guardar el Excel", "archivo", "--salida-excel"),
            _c("ciudad", "Ciudad del encabezado", bandera="--ciudad", sugerido="Bucaramanga"),
            _c("elaborado", "Elaboró (nombre y cargo)", bandera="--elaborado"),
        ),
        limite_minutos=180,
        grupo="ADRES",
    ),
    # 08-10-2026: el bot de estado del SIA se había entregado por chat el
    # 05-10 y se perdió (no quedó en el repositorio). Este vive aquí y corre
    # desde la plataforma. Solo lee: no escribe nada en el portal.
    _b(
        id="adres-estado-sia",
        nombre="Estado de las reclamaciones (SIA ADRES)",
        sistema="ADRES",
        que_hace=(
            "Recorre «Consulte el estado de su reclamación» del portal SIA de la ADRES y deja "
            "un Excel con cada reclamación, el último estado de cada factura y un resumen que "
            "dice si faltó alguna página. Solo lee; si se corta, sigue donde quedó."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/estado_reclamaciones_adres.py",
        comando_pc="py tools/estado_reclamaciones_adres.py",
        campos=(
            _c(
                "max_paginas",
                "Piloto: cuántas páginas leer (vacío = todas)",
                "numero",
                "--max-paginas",
                ayuda="La primera vez, 2: se revisa el Excel y después se corre entero "
                "(sigue desde donde quedó el piloto).",
            ),
            _c(
                "salida",
                "Carpeta donde dejar el Excel",
                "carpeta",
                "--salida",
                ayuda="Si se deja vacío: Documentos\\ESTADO_RECLAMACIONES_ADRES del PC.",
            ),
            _c(
                "cdp",
                "Chrome con la sesión del SIA",
                bandera="--cdp",
                sugerido="http://127.0.0.1:9222",
                ayuda="El que abre tools\\ABRIR_CHROME_ADRES.cmd. No hay que cambiarlo.",
            ),
            _c(
                "espera",
                "Minutos para iniciar sesión y abrir la consulta",
                "numero",
                "--espera-minutos",
                sugerido="10",
            ),
            _c(
                "empezar_de_cero",
                "Empezar de cero (no seguir el avance guardado hoy)",
                "casilla",
                "--empezar-de-cero",
            ),
        ),
        riesgo=(
            "El SIA pide contraseña y reCAPTCHA: los pone una persona. Antes de ejecutar: "
            "doble clic en tools\\ABRIR_CHROME_ADRES.cmd (sesión normal, sin administrador), "
            "iniciar sesión y abrir «Consulte el estado de su reclamación». Primero un piloto "
            "de 2 páginas."
        ),
        limite_minutos=240,
        grupo="ADRES",
    ),
    _b(
        id="nueva-eps-de4401",
        nombre="Informe DE4401 NUEVA EPS (XML DIAN)",
        sistema="NUEVA EPS",
        que_hace="Completa el informe de devoluciones DE4401 leyendo los XML DIAN del repositorio.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/completar_informe_xml_dian.py",
        comando_pc="py tools/completar_informe_xml_dian.py",
        campos=(
            _c("excel", "Informe a completar (Excel)", "archivo", "--excel", obligatorio=True),
            _c(
                "facturas",
                "Carpeta raíz con los XML (y JSON) de las facturas",
                "carpeta",
                "--facturas",
                obligatorio=True,
            ),
            _c("salida", "Dónde guardar el Excel completo", "archivo", "--salida"),
            _c("hoja", "Hoja (si no, la primera)", bandera="--hoja"),
        ),
        grupo="Radicación",
    ),
    # ── Notas crédito del Dispensario ────────────────────────────────────
    _b(
        id="notas-cuv",
        nombre="Verificar CUV de notas crédito",
        sistema="SIMED",
        que_hace="Valida el CUV de cada nota ANTES de cargarla: el portal acepta CUV inválidos pero quedan mal radicadas.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/verificar_cuv_notas.py",
        comando_pc="py tools/verificar_cuv_notas.py",
        campos=(
            _c("facturas", "Facturas HUS (separadas por coma)", bandera="--facturas"),
            _c("lista", "…o una lista TXT", "archivo", "--lista"),
            _c(
                "periodos",
                "Periodos AAAAMM (separados por coma)",
                bandera="--periodos",
                ayuda="Si se deja vacío, revisa todos los del share.",
            ),
            _c("base", "Carpeta del share", "carpeta", "--base"),
            _c("reporte", "Dónde guardar el reporte (CSV)", "archivo", "--reporte"),
        ),
        al_menos_uno=(("facturas", "lista"),),
        excluyentes=(("facturas", "lista"),),
        riesgo="OBLIGATORIO antes de cargar notas al SIMED.",
        grupo="Notas crédito",
    ),
    _b(
        id="notas-organizar",
        nombre="Renombrar y organizar notas crédito",
        sistema="SIMED",
        que_hace="Renombra, organiza por acta y deja listas las notas crédito para el cargue.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/renombrar_y_organizar_notas.py",
        comando_pc="py tools/renombrar_y_organizar_notas.py",
        campos=(
            _c(
                "destino",
                "Carpeta base con las subcarpetas por nota",
                "carpeta",
                "--destino",
                obligatorio=True,
            ),
            _c("origen", "Carpeta con los PDF a renombrar", "carpeta", "--origen"),
            _c(
                "en_sitio",
                "El PDF ya está dentro de cada subcarpeta (renombrar ahí mismo)",
                "casilla",
                "--en-sitio",
            ),
            _c("mapa", "CSV nota → factura", "archivo", "--mapa"),
            _c("mover", "Mover en vez de copiar", "casilla", "--mover"),
            _c(
                "crear_carpetas",
                "Crear la carpeta de la nota si no existe",
                "casilla",
                "--crear-carpetas",
            ),
            _c("hus_corto", "HUS sin ceros de relleno (HUS409621)", "casilla", "--hus-corto"),
            _c("dry_run", "Simulacro (no toca archivos)", "casilla", "--dry-run"),
            _c("reporte", "Dónde guardar el reporte (CSV)", "archivo", "--reporte"),
        ),
        grupo="Notas crédito",
    ),
    # ── Herramientas de PC que eran de doble clic (ahora por la cola) ────
    _b(
        id="unir-pdfs",
        nombre="Unir PDFs por carpeta",
        sistema="PDF",
        que_hace="Une los PDF de cada carpeta en un solo archivo por carpeta.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/unir_pdfs_carpetas.py",
        comando_pc="py tools/unir_pdfs_carpetas.py",
        campos=(
            _c("raiz", "Carpeta a procesar", "carpeta", obligatorio=True),
            _c(
                "minimo",
                "Mínimo de PDF para unir una carpeta",
                "numero",
                "--minimo",
                sugerido="2",
            ),
            _c("prefijo", "Prefijo del PDF unido", bandera="--prefijo", sugerido="_UNIDO_"),
            _c("tambien_cmd", "Dejar también una copia .cmd", "casilla", "--tambien-cmd"),
            _c("comprimir", "Reducir el peso (150 dpi, sigue legible)", "casilla", "--comprimir"),
            _SIN_SUBCARPETAS,
            _SIMULACRO,
        ),
        limite_minutos=120,
        grupo="Archivos",
    ),
    _b(
        id="pdf-a-cmd",
        nombre="PDF → CMD (por carpeta)",
        sistema="PDF",
        que_hace="Convierte los PDF de una carpeta al formato CMD que pide el portal.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/pdf_a_cmd.py",
        comando_pc="py tools/pdf_a_cmd.py",
        campos=(
            _c("raiz", "Carpeta a procesar", "carpeta", obligatorio=True),
            _SIN_SUBCARPETAS,
            _SIMULACRO,
        ),
        grupo="Archivos",
    ),
    # 03-12-2026 (CO-31, CO-32, Parte 5): la carpeta del GI de un paquete de COOSALUD. La
    # encola la página del paquete («Armar la carpeta del GI»): el robot baja del motor
    # el Excel de entrada, pone el GI, arma SOPORTES y el PDF en Documentos con los
    # pantallazos de cierre de VCO, y le devuelve al motor el control.
    _b(
        id="coosalud-gi",
        nombre="Carpeta del GI de un paquete COOSALUD",
        sistema="COOSALUD",
        que_hace=(
            "Pone el GI a las facturas de un paquete de COOSALUD y arma su carpeta en "
            "Documentos: SOPORTES con los pantallazos de cierre de VCO y el PDF. Le cuenta "
            "al motor cuáles quedaron sin pantallazo."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/armar_gi_notificacion.py",
        comando_pc="py tools/armar_gi_notificacion.py",
        parametros_ayuda="El proceso del paquete y el GI (los pone la página del paquete).",
        riesgo=(
            "Escribe solo en Documentos (la carpeta del GI). No sube nada a VCO ni a DGH, y "
            "no toca Z: (la copia en Z: espera la ruta del mes, P-12)."
        ),
        campos=(
            _c(
                "proceso",
                "Número del proceso del paquete (en «Subir Excel»)",
                "numero",
                "--proceso",
                obligatorio=True,
                ayuda="Lo pone la página del paquete al pedir la carpeta.",
            ),
            _c(
                "gi",
                "El GI (GI-33-5701-2026)",
                "texto",
                "--gi-coosalud",
                obligatorio=True,
            ),
        ),
        grupo="Archivos",
    ),
    # 03-12-2026 (CO-02, CO-32): «Guardar en el PC», en la página del paquete. El robot
    # baja del motor todo el paquete y lo deja junto en Documentos, en «COOSALUD <fecha del
    # cargue>». El motor guarda solo los últimos 30 paquetes: la copia del PC es la que queda.
    _b(
        id="coosalud-paquete-al-pc",
        nombre="Paquete COOSALUD a Documentos",
        sistema="COOSALUD",
        que_hace=(
            "Deja todo un paquete de COOSALUD junto en Documentos, en «COOSALUD <fecha del "
            "cargue>» (CO-02): el ZIP de VCO, lo que se entrega, la base de DGH, los OBJECIONES, "
            "el MASIVO y el Excel del GI."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/paquete_coosalud_al_pc.py",
        comando_pc="py tools/paquete_coosalud_al_pc.py",
        parametros_ayuda="El número del proceso del paquete (lo pone la página del paquete).",
        riesgo=(
            "No borra nada: si un archivo ya estaba y cambió, el de antes queda con «(anterior "
            "…)» en el nombre. Si la carpeta de esa fecha es de otro paquete o se armó a mano, "
            "usa «COOSALUD <fecha> (2)»."
        ),
        campos=(
            _c(
                "proceso",
                "Número del proceso del paquete (en «Subir Excel»)",
                "numero",
                "--proceso",
                obligatorio=True,
                ayuda="Lo pone la página del paquete con «Guardar en el PC».",
            ),
            _c(
                "destino",
                "Dónde se crea la carpeta COOSALUD <fecha>",
                "carpeta",
                "--destino",
                ayuda=r"Vacío: D:\USUARIO CARTERA\Documents (CO-02).",
            ),
        ),
        grupo="Archivos",
    ),
    # 03-12-2026 (CO-32, Parte 6): lo suelto de COOSALUD, que se corría en la consola, ahora
    # con sus casillas y sin consola. El MASIVO de facturas sueltas ya tenía la suya
    # («dgh-tramites»). Los que solo muestran (buscar el GI, revisar el índice) dejan lo que
    # encontraron en «Ver registros».
    _b(
        id="coosalud-regimen",
        nombre="Facturas de COOSALUD por régimen",
        sistema="COOSALUD",
        que_hace=(
            "Separa facturas de COOSALUD en Subsidiado y Contributivo (por el RIPS), copia la "
            "carpeta de cada una desde el share de facturación electrónica con sus soportes de "
            "radicación, y deja el Excel de auditoría con las fechas del RIPS contra las de la "
            "factura."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/clasificar_regimen_coosalud.py",
        comando_pc="py tools/clasificar_regimen_coosalud.py",
        riesgo=(
            "Solo copia: no mueve ni borra nada, y escribe solo en la carpeta de destino. "
            "Córralo primero con una factura (G-31)."
        ),
        campos=(
            _c(
                "solo",
                "Solo estas facturas (separadas por coma)",
                bandera="--solo",
                ayuda="Para el piloto: una sola, como HUS472660.",
            ),
            _c("lista", "…o una lista TXT (una factura por renglón)", "archivo", "--lista"),
            _c("excel", "…o el Excel con la columna FACTURA", "archivo", "--excel"),
            _c(
                "destino",
                "Carpeta donde quedan Subsidiado y Contributivo",
                "carpeta",
                "--destino",
                sugerido=r"D:\USUARIO CARTERA\Documents\COOSALUD\CLASIFICADO_REGIMEN",
            ),
            _c(
                "lote",
                "Nombre del lote, para dejarlas con el formato del cargue de COOSALUD",
                bandera="--lote",
                ayuda="RIPS e IMG por régimen y lote. Vacío: cada factura en su carpeta.",
            ),
            _c(
                "piloto",
                "Cuántas procesar (las primeras)",
                "numero",
                "--piloto",
                ayuda="Vacío: todas.",
            ),
            _c(
                "meses",
                "Solo estos meses del share (AAAAMM, separados por coma)",
                bandera="--meses",
            ),
            _c(
                "sin_copiar",
                "Solo el Excel de auditoría: no copiar carpetas",
                "casilla",
                "--sin-copiar",
            ),
            _c(
                "sin_soportes",
                "Sin buscar los soportes de radicación (más rápido)",
                "casilla",
                "--sin-soportes",
            ),
            _c(
                "share",
                "Share de facturación electrónica",
                "carpeta",
                "--share",
                ayuda=r"Vacío: el de siempre, \\172.16.32.83\factura_electronica_net22.",
            ),
        ),
        al_menos_uno=(("solo", "lista", "excel"),),
        excluyentes=(("solo", "lista", "excel"),),
        grupo="Radicación",
        limite_minutos=180,
    ),
    _b(
        id="buscar-gi",
        nombre="¿Se subió, y en qué GI?",
        sistema="CARTERA",
        que_hace=(
            "Para las facturas con el GI en #N/D: busca en Documentos y en las carpetas de los "
            "robots los pantallazos de cierre (VCO) o de respuesta (SIMED), los reportes del "
            "robot y las carpetas de GI que la nombran, y dice si se subió y en qué GI."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/buscar_gi_facturas.py",
        comando_pc="py tools/buscar_gi_facturas.py",
        riesgo="Solo busca y muestra: no escribe nada. Lo que encontró sale en «Ver registros».",
        campos=(
            _c(
                "facturas",
                "Facturas (una por renglón)",
                varios="juntos",
                ayuda="HUS0000549713, HUS549713 o 549713.",
            ),
            _c(
                "excel",
                "…o el consolidado (toma las filas con el GI en #N/D)",
                "archivo",
                "--excel",
            ),
            _c(
                "responsable",
                "Responsable de las filas, en el consolidado",
                bandera="--responsable",
                ayuda="Vacío: el de siempre (YESID).",
            ),
            _c(
                "raiz",
                "Dónde buscar",
                "carpeta",
                "--raiz",
                ayuda=r"Vacío: D:\USUARIO CARTERA\Documents.",
            ),
            _c(
                "buscar_tambien",
                "Otras carpetas donde buscar",
                "carpeta",
                "--buscar-tambien",
                varios="repetir",
                ayuda="Una por renglón.",
            ),
        ),
        al_menos_uno=(("facturas", "excel"),),
        grupo="Archivos",
    ),
    _b(
        id="coosalud-indice-armar",
        nombre="Índice de soportes COOSALUD: agregar meses",
        sistema="COOSALUD",
        que_hace=(
            "Recorre las carpetas de soportes de Y: (uno o varios meses) y agrega al índice las "
            "facturas nuevas, para que el robot de VCO halle el PDF que adjunta."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/indice_soportes_coosalud.py",
        comando_pc="py tools/indice_soportes_coosalud.py armar --actualizar",
        riesgo=(
            "Conserva lo que ya está en el índice y solo agrega. Si no encuentra ninguna "
            "carpeta de factura no escribe nada: un Y: desconectado no borra el índice. "
            "Rehacerlo desde cero se hace en la consola."
        ),
        campos=(
            _c(
                "raiz",
                "Carpeta(s) de soportes del mes",
                "carpeta",
                "--raiz",
                obligatorio=True,
                varios="repetir",
                ayuda=(
                    r"Una por renglón, como Y:\8. AGOSTO 2026 - SOPORTES RADICACION. Son los "
                    "meses de radicación de las facturas, no los de la glosa."
                ),
            ),
            _c(
                "salida",
                "El índice",
                "archivo",
                "--salida",
                obligatorio=True,
                sugerido=r"D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt",
            ),
        ),
        limite_minutos=120,
    ),
    _b(
        id="coosalud-indice-revisar",
        nombre="Índice de soportes COOSALUD: revisar antes del portal",
        sistema="COOSALUD",
        que_hace=(
            "Para una lista de facturas dice cuáles están en el índice, si su carpeta se "
            "alcanza, qué PDF va a adjuntar el robot de VCO y cuánto pesa, y cuáles pasan del "
            "límite del portal."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/indice_soportes_coosalud.py",
        comando_pc="py tools/indice_soportes_coosalud.py revisar",
        riesgo=(
            "Solo mira: no toca nada. Si a alguna le falta el soporte, el trabajo termina con "
            "error, y en «Ver registros» dice cuál y por qué."
        ),
        campos=(
            _c(
                "indice",
                "El índice",
                "archivo",
                "--indice",
                obligatorio=True,
                sugerido=r"D:\USUARIO CARTERA\Desktop\BUSCADOR_HUS\indice_facturas_HUS.txt",
            ),
            _c(
                "lista",
                "Las facturas (TXT, una por renglón)",
                "archivo",
                "--lista",
                obligatorio=True,
            ),
        ),
    ),
    _b(
        id="carpeta-gi-gr",
        nombre="Carpeta del GI o del GR, a su ruta de Z:",
        sistema="CARTERA",
        que_hace=(
            "Arma la carpeta de un GI o un GR: SOPORTES con el trámite de DGH de cada "
            "factura (con el nombre corto), el oficio y <GI>_SOPORTES.pdf, con los trámites "
            "en un solo PDF como el GI-33-5738-2026: carátula y, al pie de cada hoja, el GI "
            "y la factura (G-53). Si se pide, la deja en su ruta de Z: sin reemplazar nada "
            "y llena una copia del control del mes (OT-10)."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/carpeta_gi_gr.py",
        comando_pc="py tools/carpeta_gi_gr.py",
        riesgo=(
            "Escribe en Z: solo con «Dejarla en Z:», y solo agrega: lo que ya está no se "
            "reemplaza. Córralo primero con «Ensayo» y mire lo que dice."
        ),
        campos=(
            _c(
                "consecutivo",
                "Consecutivo (GI-33-5679-2026 o GR-19-2236-2026)",
                "texto",
                "--consecutivo",
                obligatorio=True,
            ),
            _c(
                "entidad",
                "Entidad, como se llama su carpeta en Z:",
                "texto",
                "--entidad",
                obligatorio=True,
                ayuda="Por ejemplo, MUTUAL SER.",
            ),
            _c(
                "facturas",
                "Facturas",
                "texto",
                "--facturas",
                obligatorio=True,
                varios="juntos",
                ayuda="Una por renglón: HUS0000554729.",
            ),
            _c(
                "oficio",
                "Oficio del GI o del GR (el Word y el PDF)",
                "archivo",
                "--oficio",
                varios="repetir",
                ayuda="Uno por renglón.",
            ),
            _c(
                "buscar_en",
                "Dónde están los trámites del DGH",
                "carpeta",
                "--buscar-en",
                varios="repetir",
                ayuda="Si se deja vacío: Descargas y Documentos.",
            ),
            _c(
                "carpeta_local",
                "Dónde dejar la carpeta armada",
                "carpeta",
                "--carpeta-local",
                ayuda=(
                    "Si se deja vacío: Documentos (en el PC de cartera, "
                    "D:\\USUARIO CARTERA\\Documents)."
                ),
            ),
            _c(
                "mes",
                "Mes de la respuesta (1 a 12)",
                "numero",
                "--mes",
                ayuda="Si se deja vacío, el de hoy.",
            ),
            _c(
                "control",
                "Control del mes, para llenar una copia",
                "archivo",
                "--control",
                ayuda="El original no se toca: la copia queda en Documentos.",
            ),
            _c(
                "responsable",
                "Responsable en el control",
                "texto",
                "--responsable",
                sugerido="YESID",
            ),
            _c(
                "raiz_z",
                "Carpeta de respuestas en este PC (RESPUESTA GLOSAS (GI-GR-DEV) del año)",
                "carpeta",
                "--raiz-z",
                ayuda=(
                    "Casi nunca hace falta: si se deja vacío, el bot la busca por la Z:, y si "
                    "este PC no la tiene, por el nombre de red "
                    "(\\\\Prime\\servidor_cartera_glosas) en su forma larga, que no se corta "
                    "en las 259 letras de Windows."
                ),
            ),
            _c("copiar", "Dejarla en Z:", "casilla", "--copiar"),
            _c("ensayo", "Ensayo (solo dice lo que haría, no escribe nada)", "casilla", "--ensayo"),
        ),
        grupo="Archivos",
    ),
    _b(
        id="comprimir-zip",
        nombre="Comprimir a ZIP",
        sistema="PDF",
        que_hace="Comprime carpetas de soportes a ZIP listos para subir.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/comprimir_zip.py",
        comando_pc="py tools/comprimir_zip.py",
        campos=(
            _c("raiz", "Carpeta a procesar", "carpeta", obligatorio=True),
            _c(
                "reemplazar",
                "Sobrescribir el ZIP original (si no, crea <nombre>_LIGERO.zip)",
                "casilla",
                "--reemplazar",
            ),
            _SIN_SUBCARPETAS,
            _SIMULACRO,
        ),
        grupo="Archivos",
    ),
    _b(
        id="partir-zip",
        nombre="Partir ZIP en partes de 30 MB",
        sistema="PDF",
        que_hace="Parte un ZIP grande en partes que los portales sí aceptan.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/partir_zip.py",
        comando_pc="py tools/partir_zip.py",
        campos=(
            _c("raiz", "Carpeta a procesar", "carpeta", obligatorio=True),
            _c("max_mb", "Tope de MB por parte", "numero", "--max-mb", sugerido="29"),
            _c(
                "sin_comprimir",
                "Solo partir, sin recomprimir",
                "casilla",
                "--sin-comprimir",
            ),
            _SIN_SUBCARPETAS,
            _SIMULACRO,
        ),
        grupo="Archivos",
    ),
    _b(
        id="organizar-correos",
        nombre="Organizar correos de glosas",
        sistema="CORREO",
        que_hace="Clasifica los correos exportados de glosas por pagador y factura.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/organizar_correos_glosas.py",
        comando_pc="py tools/organizar_correos_glosas.py",
        campos=(
            _c("base", "Carpeta raíz donde archivar", "carpeta", "--base"),
            _c("dias", "Revisar los últimos N días", "numero", "--dias"),
            _c("desde", "…o desde esta fecha", "fecha", "--desde"),
            _c("max", "Máximo de correos por corrida", "numero", "--max"),
            _c("dry_run", "Simulacro (no escribe ni etiqueta)", "casilla", "--dry-run"),
            _c("no_marcar", "No poner la etiqueta en Gmail", "casilla", "--no-marcar"),
            _c("sin_pdf_correo", "No generar el PDF del correo", "casilla", "--sin-pdf-correo"),
        ),
        grupo="Archivos",
    ),
    _b(
        id="cruzar-glosas",
        nombre="Cruzar glosas con XML",
        sistema="XML",
        que_hace="Cruza el Excel de glosas contra los XML DIAN y marca diferencias.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/cruzar_glosas_xml.py",
        comando_pc="py tools/cruzar_glosas_xml.py",
        campos=(
            _c("glosas", "Excel de glosas de la EPS", "archivo", obligatorio=True),
            _c("carpeta_xml", "Carpeta con los XML radicados", "carpeta", obligatorio=True),
            _c("salida", "Dónde guardar el Excel", "archivo", "--salida"),
        ),
        grupo="Informes",
    ),
    _b(
        id="semaforo",
        nombre="Semáforo de vencimientos",
        sistema="CARTERA",
        que_hace="Genera el semáforo de glosas por vencer del área.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/semaforo_vencimientos.py",
        comando_pc="py tools/semaforo_vencimientos.py",
        campos=(
            _c(
                "glosas",
                "Excel de glosas (factura + fecha de notificación)",
                "archivo",
                obligatorio=True,
            ),
            _c("plazo", "Días hábiles de plazo", "numero", "--plazo", sugerido="20"),
            _c("hoy", "Fecha de corte (si no, hoy)", "fecha", "--hoy"),
            _c("salida", "Dónde guardar el Excel", "archivo", "--salida"),
        ),
        grupo="Informes",
    ),
    _b(
        id="tablero-cartera",
        nombre="Tablero de cartera",
        sistema="CARTERA",
        que_hace="Arma el tablero HTML de cartera con los cortes del área.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/tablero_cartera.py",
        comando_pc="py tools/tablero_cartera.py",
        campos=(
            _c(
                "radicacion",
                "Reporte(s) del radicador (CSV/XLSX)",
                "archivo",
                "--radicacion",
                obligatorio=True,
                varios="juntos",
                ayuda="Uno por renglón.",
            ),
            _c("seguimiento", "Planilla de cartera (opcional)", "archivo", "--seguimiento"),
            _c("salida", "Dónde guardar el tablero (HTML)", "archivo", "--salida"),
            _c("corte", "Fecha de corte (si no, hoy)", "fecha", "--fecha-corte"),
            _c("titulo", "Título", bandera="--titulo"),
        ),
        grupo="Informes",
    ),
    _b(
        id="informe-gerencia",
        nombre="Informe de gerencia",
        sistema="CARTERA",
        que_hace="Genera el informe ejecutivo mensual para gerencia.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/informe_gerencia.py",
        comando_pc="py tools/informe_gerencia.py",
        campos=(
            _c(
                "bitacora",
                "REGISTRO_BOTS.csv",
                "archivo",
                ayuda="Si se deja vacío: REGISTRO_BOTS.csv en la carpeta del motor.",
            ),
            _c("salida", "Dónde guardar el informe (HTML)", "archivo", "--salida"),
        ),
        grupo="Informes",
    ),
    _b(
        # 04-12-2026: las cinco miradas que Yesid pidió («arranca de una vez con todas
        # estas 5»). Lee la base en solo lectura y deja un Excel en Documentos.
        id="radiografia-cartera",
        nombre="Radiografía de cartera",
        sistema="CARTERA",
        que_hace=(
            "Mira todas las glosas a la vez y deja un Excel de cinco hojas: los escritos "
            "por radicar con su riesgo, la plata escondida, los contratos, la mesa por "
            "entidad y los tiempos. Solo lee la base."
        ),
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/radiografia_de_cartera.py",
        comando_pc="py tools/radiografia_de_cartera.py",
        campos=(
            _c(
                "salida",
                "Dónde guardar el Excel",
                "archivo",
                "--salida",
                ayuda="Una carpeta o un archivo .xlsx. Si se deja vacío: Documentos.",
            ),
            _c("hoy", "Fecha de corte (si no, hoy)", "fecha", "--hoy"),
            _c("desde", "Solo las glosas que llegaron desde", "fecha", "--desde"),
        ),
        grupo="Informes",
    ),
    _b(
        id="auditar-dev-eps",
        nombre="Auditar devoluciones EPS",
        sistema="CARTERA",
        que_hace="Audita el archivo de devoluciones que manda la EPS y señala inconsistencias.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/auditar_devoluciones_eps.py",
        comando_pc="py tools/auditar_devoluciones_eps.py",
        campos=(
            _c(
                "excel",
                "Excel de devoluciones de la EPS",
                "archivo",
                obligatorio=True,
                ayuda="Ej. D:\\NUEVA EPS\\NUEVA_EPS_DEV.xlsx",
            ),
            _c(
                "facturas_base",
                "Carpeta de las facturas/JSON",
                "carpeta",
                "--facturas-base",
                ayuda="Si se deja vacío: \\\\172.16.32.83\\factura_electronica_net22",
            ),
            _c(
                "soportes_base",
                "Carpeta de los soportes de radicación",
                "carpeta",
                "--soportes-base",
                ayuda="Si se deja vacío: \\\\Prime\\radicacion_2026",
            ),
            _c("salida", "Dónde guardar el Excel auditado", "archivo", "--salida"),
            _c("limite", "Prueba: solo las primeras N facturas", "numero", "--limite"),
            _c("trabajadores", "Cuántos PDF leer a la vez", "numero", "--trabajadores"),
            _c(
                "ocr_fino",
                "Releer a 300 dpi los PDE sin autorización",
                "casilla",
                "--ocr-fino",
            ),
        ),
        limite_minutos=240,
        grupo="Informes",
    ),
    _b(
        id="buscar-factura",
        nombre="Buscar factura en el share",
        sistema="FACTURACIÓN",
        que_hace="Encuentra en el share todos los archivos de una factura.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/buscar_facturas.py",
        comando_pc="py tools/buscar_facturas.py",
        campos=(
            _c(
                "carpeta",
                "Carpeta donde buscar (incluye subcarpetas)",
                "carpeta",
                obligatorio=True,
            ),
            _c(
                "facturas",
                "Facturas (separadas por coma o espacio)",
                bandera="--facturas",
                ayuda="HUS0000533470, HUS533470 o 533470: cualquiera sirve.",
            ),
            _c("lista", "…o una lista TXT (una por renglón)", "archivo", "--lista"),
            _c(
                "destino",
                "Carpeta donde dejar lo encontrado",
                "carpeta",
                "--destino",
                obligatorio=True,
            ),
        ),
        al_menos_uno=(("facturas", "lista"),),
        excluyentes=(("facturas", "lista"),),
        grupo="Radicación",
    ),
    _b(
        id="glosas-aceptadas",
        nombre="Completar trámite de glosas aceptadas",
        sistema="DGH",
        que_hace="Arma el Excel de trámite de las glosas aceptadas para el cargue en DGH.",
        donde_corre="pc_hus",
        disparo="cola",
        archivo="tools/completar_tramite_glosas_aceptadas.py",
        comando_pc="py tools/completar_tramite_glosas_aceptadas.py",
        campos=(
            _c(
                "consolidado",
                "Consolidado mensual de glosas aceptadas (Excel)",
                "archivo",
                obligatorio=True,
            ),
            _c(
                "circularizacion",
                "Circularización de glosas (con la hoja GENERAL)",
                "archivo",
                obligatorio=True,
            ),
            _c("salida", "Dónde guardar el consolidado completo", "archivo", obligatorio=True),
            _c("reporte", "Reporte de novedades (opcional)", "archivo"),
            _c("rehacer", "Rehacer también las filas ya llenas", "casilla", "--rehacer"),
        ),
        grupo="DGH",
    ),
    # ── Conversores que ya corren en la nube ─────────────────────────────
    _b(
        id="savia-erp",
        nombre="Glosas de SAVIA SALUD → ERP",
        sistema="SAVIA",
        que_hace="Convierte el Excel de SAVIA al formato de 16 columnas del ERP.",
        donde_corre="nube",
        disparo="automatizacion",
        automatizacion_id="objeciones-savia",
        grupo="Conversores",
    ),
    _b(
        id="vco-erp",
        nombre="Glosas de VCO → ERP",
        sistema="VCO",
        que_hace="Convierte el consolidado de VCO al formato del ERP.",
        donde_corre="nube",
        disparo="automatizacion",
        automatizacion_id="objeciones-vco",
        grupo="Conversores",
    ),
    _b(
        id="emssanar-erp",
        nombre="Glosas de EMSSANAR (PDF) → ERP",
        sistema="EMSSANAR",
        que_hace="Lee el PDF de EMSSANAR y arma el Excel de cargue.",
        donde_corre="nube",
        disparo="automatizacion",
        automatizacion_id="objeciones-emssanar",
        grupo="Conversores",
    ),
    _b(
        id="xml-facturas",
        nombre="Revisar XML de facturas",
        sistema="XML",
        que_hace="Valida los XML DIAN y arma el Excel con CUFE, NIT, valor y fecha.",
        donde_corre="nube",
        disparo="automatizacion",
        automatizacion_id="revisar-xml",
        grupo="Conversores",
    ),
    _b(
        id="excel-csv",
        nombre="Excel → CSV",
        sistema="CSV",
        que_hace="Convierte a CSV para los portales que lo exigen.",
        donde_corre="nube",
        disparo="automatizacion",
        automatizacion_id="excel-a-csv",
        grupo="Conversores",
    ),
)

_POR_ID = {b.id: b for b in CATALOGO_BOTS}


def obtener(bot_id: str) -> BotHUS | None:
    return _POR_ID.get(bot_id)


def catalogo() -> list[BotHUS]:
    return list(CATALOGO_BOTS)


def grupos() -> dict[str, list[dict[str, Any]]]:
    salida: dict[str, list[dict[str, Any]]] = {}
    for b in CATALOGO_BOTS:
        salida.setdefault(b.grupo, []).append(b.como_dict())
    return salida


# ─── Del formulario a la línea de órdenes ────────────────────────────────


class ParametrosInvalidos(ValueError):
    """Lo que se escribió en el formulario no alcanza para correr el bot."""


_SI = {"1", "si", "sí", "s", "x", "true", "on", "yes"}
_LARGO_MAXIMO = 1000


def _es_si(valor: Any) -> bool:
    if isinstance(valor, bool):
        return valor
    return str(valor or "").strip().lower() in _SI


def _valores(campo: CampoBot, crudo: Any) -> list[str]:
    """Lo escrito en el campo, limpio. Los «varios» van uno por renglón."""
    if crudo is None:
        return []
    if campo.varios:
        piezas = crudo if isinstance(crudo, list) else str(crudo).splitlines()
        return [str(p).strip().strip('"') for p in piezas if str(p).strip().strip('"')]
    texto = str(crudo).strip()
    if campo.tipo in ("carpeta", "archivo"):
        # Al copiar la ruta con «Copiar como ruta» Windows le pone comillas.
        texto = texto.strip('"').strip()
    return [texto] if texto else []


def _lleno(campo: CampoBot, crudo: Any) -> bool:
    return _es_si(crudo) if campo.tipo == "casilla" else bool(_valores(campo, crudo))


def _fecha(campo: CampoBot, valor: str) -> str:
    """Acepta la del calendario (AAAA-MM-DD) o la escrita (DD/MM/AAAA) y la
    entrega como la espera el bot."""
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%Y%m%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(valor, formato).strftime(campo.formato_fecha)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, abajo se dice que no es una fecha
    raise ParametrosInvalidos(f"«{campo.etiqueta}»: «{valor}» no es una fecha (use DD/MM/AAAA).")


def _numero(campo: CampoBot, valor: str) -> str:
    texto = valor.replace(",", ".")
    try:
        numero = float(texto)
    except ValueError:
        raise ParametrosInvalidos(f"«{campo.etiqueta}» debe ser un número y dice «{valor}».")
    if numero < 0:
        raise ParametrosInvalidos(f"«{campo.etiqueta}» no puede ser negativo.")
    return str(int(numero)) if numero == int(numero) else texto


def _revisar(campo: CampoBot, valor: str) -> str:
    """Un valor no puede colarse como bandera ni partir la orden en dos."""
    if len(valor) > _LARGO_MAXIMO:
        raise ParametrosInvalidos(f"«{campo.etiqueta}» es demasiado largo.")
    if re.search(r"[\x00-\x1f]", valor):
        raise ParametrosInvalidos(f"«{campo.etiqueta}» trae caracteres de control.")
    if campo.tipo == "numero":
        return _numero(campo, valor)
    if campo.tipo == "fecha":
        return _fecha(campo, valor)
    if campo.tipo == "opcion":
        permitidos = [v for v, _ in campo.opciones]
        if valor not in permitidos:
            raise ParametrosInvalidos(
                f"«{campo.etiqueta}»: «{valor}» no es una de las opciones ({', '.join(permitidos)})."
            )
        return valor
    if valor.startswith("-"):
        raise ParametrosInvalidos(f"«{campo.etiqueta}» no puede empezar con «-».")
    return valor


def armar_argumentos(bot: BotHUS, parametros: dict[str, Any] | None) -> list[str]:
    """Valida lo que llegó del formulario y arma los argumentos del bot.

    Va como LISTA (nunca como texto para una consola): una ruta con
    espacios, comillas o «&» llega intacta y no puede volverse otra orden.
    Si falta algo o algo no sirve, se dice TODO de una vez —el auditor no
    tiene por qué descubrir los errores de a uno—.
    """
    datos = parametros or {}
    errores: list[str] = []
    posicionales: list[str] = []
    banderas: list[str] = []
    for campo in bot.campos:
        crudo = datos.get(campo.nombre)
        if campo.tipo == "casilla":
            if _es_si(crudo):
                banderas.append(campo.bandera)
            continue
        valores = _valores(campo, crudo)
        if not valores:
            if campo.obligatorio:
                errores.append(f"Falta «{campo.etiqueta}».")
            continue
        try:
            valores = [_revisar(campo, v) for v in valores]
        except ParametrosInvalidos as e:
            errores.append(str(e))
            continue
        if not campo.bandera:
            if campo.tipo == "opcion":
                banderas.extend(valores)  # la opción elegida es la bandera
            else:
                posicionales.extend(valores)
        elif campo.varios == "repetir":
            for v in valores:
                banderas += [campo.bandera, v]
        elif campo.varios == "juntos":
            banderas += [campo.bandera, *valores]
        else:
            banderas += [campo.bandera, valores[0]]

    por_nombre = {c.nombre: c for c in bot.campos}

    def _nombres(grupo: tuple[str, ...]) -> str:
        etiquetas = [f"«{por_nombre[n].etiqueta.lstrip('…o ')}»" for n in grupo]
        return ", ".join(etiquetas[:-1]) + " o " + etiquetas[-1]

    for grupo in bot.al_menos_uno:
        if not any(_lleno(por_nombre[n], datos.get(n)) for n in grupo):
            errores.append(f"Llene uno de estos: {_nombres(grupo)}.")
    for grupo in bot.excluyentes:
        if sum(_lleno(por_nombre[n], datos.get(n)) for n in grupo) > 1:
            errores.append(f"Llene solo uno de estos: {_nombres(grupo)}.")
    for campo, exige, porque in bot.requiere:
        if _lleno(por_nombre[campo], datos.get(campo)) and not _lleno(
            por_nombre[exige], datos.get(exige)
        ):
            si = "Si marca" if por_nombre[campo].tipo == "casilla" else "Si llena"
            pida = "marque" if por_nombre[exige].tipo == "casilla" else "llene"
            errores.append(
                f"{si} «{por_nombre[campo].etiqueta.lstrip('…o ')}», {pida} "
                f"«{por_nombre[exige].etiqueta}»: {porque}."
            )
    if errores:
        raise ParametrosInvalidos(" ".join(errores))
    return posicionales + banderas
