"""Lo que corre al arrancar y al cerrar el motor (`lifespan`).

La conexión a la base (con reintentos), las columnas y tablas que faltan, los índices,
las semillas, los relojes de fondo y el vigía del bucle; y al cerrar, apagarlos.

Salió de `app/main.py` el 28-11-2026 (F1), tal cual: es la misma función, renglón por
renglón, salvo las dos rutas a la carpeta `data/` de las semillas, que ahora salen de
`_RAIZ_DEL_MOTOR` (abajo dice por qué). `app/main.py` la sigue entregando
(`app.main.lifespan`).
"""

import asyncio as _asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.arranque.indices import (
    _INDICES_HISTORIAL,
    SQL_INDICE_FACTURA_NORMALIZADA,
    SQL_INDICE_ORDEN_BANDEJA,
)
from app.arranque.semillas import _MARCAS_NORMA_VIGENTE, _sembrar_contratos_default
from app.auth import cerrar_las_sesiones, get_password_hash
from app.core.config import check_security_config, get_settings
from app.core.logging_utils import clave_para_log, logger
from app.database import Base, SessionLocal, engine
from app.models.db import ContratoRecord, UsuarioRecord
from app.services.tramos import _NO_EXISTE

#: La raíz del repositorio, donde está la carpeta `data/` de las semillas. Cuando este
#: código vivía en `app/main.py` se calculaba con `Path(__file__).resolve().parent.parent`;
#: desde aquí (`app/arranque/ciclo.py`) son tres niveles. Lo encontró la prueba que
#: arranca el motor contra una base nueva (28-11-2026): sin esto, las cláusulas y el
#: banco HUS no se sembraban.
_RAIZ_DEL_MOTOR = Path(__file__).resolve().parents[2]

# El chequeo de motores duplicados corre UNA vez por proceso: en las pruebas
# el lifespan arranca cientos de veces y recorrer la tabla de procesos en
# cada una sería puro peaje.
_MOTOR_YA_CHEQUEADO = False


#: Lo que `_arranque_programadores_y_vigias` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_10 = ()


def _arranque_programadores_y_vigias() -> dict:
    """El arranque, 10 de 10: los programadores de tareas y los vigías.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: si se saltan los programadores, el de la IA auditora, el del resumen ejecutivo,
    el de mantenimiento, el del índice de soportes, los modelos de Groq, el vigía del bucle y el
    contador de las rutas (F8).

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # Guard global: DISABLE_SCHEDULERS=1 salta TODOS los schedulers en background.
    # Útil en CI/tests donde múltiples TestClient arrancan lifespan y crean
    # decenas de asyncio tasks que se acumulan hasta OOM.
    _SKIP_SCHEDULERS = os.environ.get("DISABLE_SCHEDULERS", "").lower() in ("1", "true", "yes")
    if _SKIP_SCHEDULERS:
        logger.info("[SCHEDULERS] DISABLE_SCHEDULERS=1 — schedulers desactivados")

    # Ronda 2: iniciar scheduler de IA auditora proactiva (6 AM diario).
    # No bloquea el startup si falla; sólo deja logs.
    if not _SKIP_SCHEDULERS:
        try:
            from app.services.ia_auditora_proactiva import iniciar_scheduler

            iniciar_scheduler()
        except Exception as _e:
            logger.warning(f"No se pudo iniciar scheduler de pre-análisis: {_e}")

    # Ronda 20: scheduler del digest ejecutivo (sólo si DIGEST_DESTINATARIOS
    # está configurado). No bloquea startup si falla.
    if not _SKIP_SCHEDULERS:
        try:
            from app.services.digest_scheduler import iniciar_scheduler as iniciar_digest_scheduler

            iniciar_digest_scheduler()
        except Exception as _e:
            logger.warning(f"No se pudo iniciar scheduler del digest: {_e}")

    # R57 P2: scheduler diario de mantenimiento (3 AM) — purga
    # ai_cache > 30d, ai_calls > 90d, papelera > 30d. No bloquea
    # startup ni rompe si falla — el mantenimiento es secundario.
    if not _SKIP_SCHEDULERS:
        try:
            from app.services.mantenimiento_scheduler import (
                iniciar_scheduler as iniciar_mant_scheduler,
            )

            iniciar_mant_scheduler()
        except Exception as _e:
            logger.warning(f"No se pudo iniciar scheduler de mantenimiento: {_e}")

    # Reindex diario del share de soportes (2 AM) + build inicial al
    # arrancar para que el primer gestor del día encuentre el índice
    # caliente. No bloquea startup si el mount aún no está disponible
    # — el healthz lo refleja y el reintento ocurre al día siguiente.
    if not _SKIP_SCHEDULERS:
        try:
            from app.services.soportes_reindex_scheduler import (
                iniciar_scheduler as iniciar_soportes_scheduler,
            )

            iniciar_soportes_scheduler()
        except Exception as _e:
            logger.warning(f"No se pudo iniciar scheduler de soportes: {_e}")

    # 03-09-2026 (V2, Pilar 4) — los días restantes del plazo legal NO se
    # refrescan con un job: se calculan en caliente al consultar
    # (motor_vencimientos.evaluar → vencimiento_dinamico), cruzando la fecha
    # de radicación contra hoy con días hábiles y festivos colombianos.

    # 19-10-2026 — le pregunta a Groq qué modelos tiene activos, en un hilo
    # aparte (no frena el arranque). Sin GROQ_API_KEY, con DISABLE_SCHEDULERS o
    # en las pruebas no sale. Se vuelve a pedir cuando el motor arma una cadena
    # y ya pasaron 6 h (30 min si falló). Ver app/services/modelos_groq.py.
    try:
        from app.services import modelos_groq

        modelos_groq.programar_verificacion()
    except Exception as _e:
        logger.warning(f"No se pudo pedir la lista de modelos de Groq: {_e}")

    # 14-10-2026 — vigía del bucle: si el motor se traba 90 s, deja dicho
    # dónde (data/bucle_trabado.log) y se cierra para que el vigilante lo
    # levante. La página se caía «a cada rato» y quedaba caída hasta que
    # alguien la reiniciaba a mano. Ver app/services/vigia_del_bucle.py.
    try:
        from app.services import vigia_del_bucle

        vigia_del_bucle.arrancar()
    except Exception as _e:
        logger.warning(f"No se pudo encender el vigía del bucle: {_e}")

    # 02-12-2026 (F8 del plan único) — cuántas veces se usa cada ruta: el cronómetro
    # de las peticiones las suma en memoria y este hilo las escribe cada 5 minutos en
    # `uso_rutas`. Ver app/services/uso_rutas.py.
    try:
        from app.services import uso_rutas

        uso_rutas.arrancar()
    except Exception as _e:
        logger.warning(f"No se pudo encender el contador de uso de las rutas: {_e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_10}


#: Lo que `_arranque_clausulas_y_cierre_de_semillas` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_9 = ()


def _arranque_clausulas_y_cierre_de_semillas(
    *,
    _semillas_que_fallaron,
    db,
    _json=_NO_EXISTE,
) -> dict:
    """El arranque, 9 de 10: las cláusulas de contrato, las radicadas a mano y guardar.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: las cláusulas reales de los contratos, las marcadas radicadas a mano que
    quedaron sin su fecha, el `commit` y el aviso de las semillas que no cargaron.

    Corre dentro del `try` de las semillas: si algo falla, el `except` anota el error y deshace
    lo que no se guardó, y el arranque sigue. Ni el `except`, ni el `finally`, ni lo que viene
    después leen lo que este tramo asigna (lo comprobó la herramienta de la Fase 2b antes de
    mudarlo).

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # Lo que no existía en `lifespan` tampoco existe aquí.
    if _json is _NO_EXISTE:
        del _json
    # ── Cláusulas reales de contrato (06-08-2026) ────────────────────
    # data/clausulas_contrato_base.json trae 26 cláusulas LITERALES de
    # contratos firmados, pero solo se cargaban corriendo a mano
    # scripts/seed_clausulas_contrato.py. Nadie lo corrió: el
    # Diagnóstico del hospital reporta "0 cláusulas extraídas de 0
    # contratos" y por eso TODOS los dictámenes pierden puntos por
    # «falta cláusula del contrato vigente con esta EPS», el motor no
    # tiene una cláusula real que citar, y el verificador de citas no
    # puede validar ninguna cita contractual.
    #
    # Se siembra al arrancar, igual que el banco de plantillas.
    # Idempotente por (eps, numero_clausula): si el texto cambió se
    # actualiza; si es igual no se toca.
    try:
        from app.models.db import ClausulaContrato as _CCR

        archivo_cl = _RAIZ_DEL_MOTOR / "data" / "clausulas_contrato_base.json"
        if not archivo_cl.exists():
            logger.warning(f"[SEED-CLAUSULAS] archivo no encontrado en {archivo_cl}")
            _semillas_que_fallaron.append("[SEED-CLAUSULAS]")
        else:
            with archivo_cl.open(encoding="utf-8") as _fh:
                _filas_cl = _json.load(_fh).get("clausulas", [])
            # La cláusula cuelga del contrato (llave foránea) y el motor
            # la busca por la MISMA clave de EPS que usa el auditor en
            # pantalla. El archivo trae razones sociales largas —
            # "SEGUROS DE VIDA AURORA S.A." por "AURORA", "COMPENSAR
            # EPS" por "COMPENSAR", "FAMISANAR" por "FAMISANAR EPS"— así
            # que sin traducir la clave las 26 cláusulas o no entran o
            # entran donde nadie las va a encontrar. Se resuelve por
            # contención y solo cuando la coincidencia es ÚNICA; lo que
            # no resuelva se salta con aviso, sin inventar un contrato.
            _eps_contratos = [c.eps for c in db.query(ContratoRecord).all() if c.eps]

            def _clave_de_contrato(nombre: str) -> str:
                n = (nombre or "").upper().strip()
                if not n:
                    return ""
                if n in _eps_contratos:
                    return n
                candidatos = [k for k in _eps_contratos if k in n or n in k]
                return candidatos[0] if len(candidatos) == 1 else ""

            cl_creadas = cl_actualizadas = cl_saltadas = 0
            for fila in _filas_cl:
                eps_cl = _clave_de_contrato(fila.get("eps") or "")
                if not eps_cl:
                    logger.warning(
                        f"[SEED-CLAUSULAS] sin contrato registrado para "
                        f"«{fila.get('eps')}» — cláusula no cargada"
                    )
                    cl_saltadas += 1
                    continue
                texto_cl = (fila.get("texto_literal") or "").strip()
                # Un placeholder sin llenar es peor que nada: la IA lo
                # citaría como si fuera texto del contrato.
                if not eps_cl or not texto_cl:
                    cl_saltadas += 1
                    continue
                if texto_cl.startswith("[") and texto_cl.endswith("]"):
                    cl_saltadas += 1
                    continue
                tema_cl = (fila.get("tema") or "NN").upper().strip()
                if tema_cl not in {"TA", "SO", "AU", "CO", "FA", "NN"}:
                    tema_cl = "NN"
                num_cl = (fila.get("numero_clausula") or "").strip()
                existe_cl = (
                    db.query(_CCR)
                    .filter(_CCR.eps == eps_cl, _CCR.numero_clausula == num_cl)
                    .first()
                )
                if existe_cl:
                    if (existe_cl.texto_literal or "").strip() != texto_cl:
                        existe_cl.tema = tema_cl
                        existe_cl.titulo = (fila.get("titulo") or "").strip()
                        existe_cl.texto_literal = texto_cl
                        existe_cl.pagina = fila.get("pagina")
                        cl_actualizadas += 1
                    continue
                db.add(
                    _CCR(
                        eps=eps_cl,
                        numero_clausula=num_cl,
                        tema=tema_cl,
                        titulo=(fila.get("titulo") or "").strip(),
                        texto_literal=texto_cl,
                        pagina=fila.get("pagina"),
                    )
                )
                cl_creadas += 1
            if cl_creadas or cl_actualizadas:
                db.commit()
            logger.info(
                f"[SEED-CLAUSULAS] {cl_creadas} creadas · {cl_actualizadas} actualizadas · "
                f"{cl_saltadas} saltadas (sin texto real) · "
                f"total en archivo: {len(_filas_cl)}"
            )
    except Exception as _e_cl:
        logger.warning(f"[SEED-CLAUSULAS] no se pudieron cargar las cláusulas: {_e_cl}")
        _semillas_que_fallaron.append("[SEED-CLAUSULAS]")
        db.rollback()

    # ── Las marcadas radicadas a mano que quedaron como recibidas (25-11-2026) ──
    # «Marcar radicada» las dejaba en RADICADA, el estado con que nace toda glosa,
    # y el reloj de plazos las seguía contando (#9449, PROTEGER). Una sola vez
    # cada una, con su renglón en la auditoría (`radicacion_eps`).
    try:
        from app.services.radicacion_eps import corregir_las_marcadas_a_mano

        corregir_las_marcadas_a_mano(db)
    except Exception as _e_rad:  # noqa: BLE001 — no impide arrancar
        logger.warning(f"[RADICACION] no se corrigieron las marcadas a mano: {_e_rad}")
        db.rollback()

    # ── Las fichas de una glosa que ya salió por otra ficha (18-12-2026) ──
    # HUS0000576726: el correo salió desde la ficha de «Analizar glosa» y la del libro
    # siguió contra el reloj. Una sola vez cada una, con su renglón en la auditoría
    # (`fichas_de_la_misma_glosa`).
    try:
        from app.services.fichas_de_la_misma_glosa import corregir_las_que_ya_salieron

        corregir_las_que_ya_salieron(db)
    except Exception as _e_fichas:  # noqa: BLE001 — no impide arrancar
        logger.warning(f"[RADICACION] no se cerraron las fichas de la misma glosa: {_e_fichas}")
        db.rollback()

    db.commit()
    logger.info("Base de datos inicializada correctamente")
    if _semillas_que_fallaron:
        logger.warning(
            f"[ARRANQUE] no cargaron: {', '.join(dict.fromkeys(_semillas_que_fallaron))}. "
            "El motor arranca igual, pero sin esos datos: mire los avisos de arriba."
        )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_9}


#: Lo que `_arranque_plantillas_y_banco_hus` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_8 = ("_json",)


def _arranque_plantillas_y_banco_hus(
    *,
    _semillas_que_fallaron,
    db,
) -> dict:
    """El arranque, 8 de 10: las plantillas Gold y el banco HUS.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: las plantillas Gold canónicas y el banco de plantillas jurídicas del HUS (solo
    crea lo que falta y cambia lo que trae una norma retirada).

    Corre dentro del `try` de las semillas: si algo falla, el `except` anota el error y deshace
    lo que no se guardó, y el arranque sigue. Ni el `except`, ni el `finally`, ni lo que viene
    después leen lo que este tramo asigna (lo comprobó la herramienta de la Fase 2b antes de
    mudarlo).

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # ─── Seed Plantillas Gold canónicas (contratos ya se siembran arriba) ──
    # Pone los textos institucionales fijos como "Gold" desde el día 1
    # para que el motor IA los use como few-shot sin esperar que glosas
    # LEVANTADAS los pueblen. Idempotente: solo agrega lo que falta.
    try:
        from app.models.db import PlantillaGoldRecord as _PGR
        from app.services.glosa_service import (
            TEXTO_RATIFICADA as _TXT_RAT,
            TEXTO_DMBUG_TARIFAS as _TXT_DMBUG,
        )

        _GOLD_CANONICAS = [
            {
                "eps": "TODAS",
                "codigo_glosa": "RATIFICADA",
                "tipo": "RATIFICADA",
                "titulo": "Glosa ratificada — texto canónico HUS",
                "argumento": _TXT_RAT,
                "notas": "Plantilla institucional para ratificadas.",
            },
            {
                "eps": "DISPENSARIO MEDICO",
                "codigo_glosa": "TA",
                "tipo": "TARIFAS_DMBUG",
                "titulo": "DMBUG — Tarifas con contrato 440-DIGSA/DMBUG-2025",
                "argumento": _TXT_DMBUG,
                "notas": "Texto fijo institucional aprobado por Yesid.",
            },
        ]
        gold_creadas = 0
        gold_actualizadas = 0
        for p in _GOLD_CANONICAS:
            existe = (
                db.query(_PGR)
                .filter(
                    _PGR.eps == p["eps"],
                    _PGR.codigo_glosa == p["codigo_glosa"],
                    _PGR.titulo == p["titulo"],
                )
                .first()
            )
            if existe:
                # Norma derogada en una plantilla ya sembrada: la
                # Resolución 3047 de 2008 la derogó la 2284 de 2023, y
                # el texto viejo sigue en la base alimentando los
                # ejemplos que ve la IA. Se corrige en su sitio (decisión
                # de Yesid, 05-08-2026); el resto de la plantilla queda
                # intacto porque lo aprobó él.
                if "3047" in (existe.argumento or "") and "3047" not in p["argumento"]:
                    existe.argumento = p["argumento"]
                    gold_actualizadas += 1
                continue
            db.add(
                _PGR(
                    eps=p["eps"],
                    codigo_glosa=p["codigo_glosa"],
                    tipo=p["tipo"],
                    titulo=p["titulo"],
                    argumento=p["argumento"],
                    glosa_origen_id=0,
                    valor_recuperado=0.0,
                    usos=0,
                    creado_por="auto_seed_lifespan",
                    notas=p["notas"],
                    activa=1,
                )
            )
            gold_creadas += 1
        if gold_creadas or gold_actualizadas:
            db.commit()
            logger.info(
                f"Seed Plantillas Gold canónicas: {gold_creadas} creadas · "
                f"{gold_actualizadas} corregidas (norma derogada)."
            )
    except Exception as _e:
        logger.warning(f"[SEED-GOLD] no se pudieron cargar las plantillas gold canónicas: {_e}")
        _semillas_que_fallaron.append("[SEED-GOLD]")
        db.rollback()

    # Seed del banco HUS: 50 plantillas jurídicas genéricas (TA/SO/CO/FA/CL)
    # Idempotente — sólo crea las que no existen aún (match por eps+codigo+titulo).
    try:
        import json as _json

        archivo_hus = _RAIZ_DEL_MOTOR / "data" / "plantillas_hus_base.json"
        if not archivo_hus.exists():
            logger.warning(
                f"[SEED-HUS] archivo no encontrado en {archivo_hus} — "
                "el banco HUS NO se cargará. Verificar COPY data/*.json en Dockerfile."
            )
            _semillas_que_fallaron.append("[SEED-HUS]")
        else:
            with archivo_hus.open(encoding="utf-8") as _fh:
                _data_hus = _json.load(_fh)
            _filas_hus = _data_hus.get("plantillas", [])
            # 05-10-2026 — dos títulos nombraban la Res. 2641 de 2024 (la
            # CUPS de 2025) como plan de beneficios. El banco se empareja
            # por título: se renombran en la base antes, para que las
            # plantillas guardadas se reconozcan y no se dupliquen.
            for _cod_t, _viejo_t, _nuevo_t in (
                (
                    "CO-G01",
                    "SERVICIO COBIJADO POR PBS — RES. 2641/2024",
                    "SERVICIO COBIJADO POR EL PLAN DE BENEFICIOS DEL AÑO DEL SERVICIO",
                ),
                (
                    "CL-G05",
                    "MEDICAMENTOS PERTINENTES — PBS RES. 2641/2024 + CNPMD",
                    "MEDICAMENTOS PERTINENTES — PLAN DE BENEFICIOS + CNPMD",
                ),
            ):
                db.query(_PGR).filter(
                    _PGR.eps == "GENERICO",
                    _PGR.codigo_glosa == _cod_t,
                    _PGR.titulo == _viejo_t,
                ).update({"titulo": _nuevo_t}, synchronize_session=False)
            from app.services.few_shot_gold import (
                FRASES_RETIRADAS_DEL_BANCO as _FRASES_RETIRADAS,
            )

            hus_creadas = 0
            hus_existentes = 0
            hus_actualizadas = 0
            for fila in _filas_hus:
                eps = (fila.get("eps") or "").upper().strip()
                cod = (fila.get("codigo_glosa") or "").upper().strip()
                tit = (fila.get("titulo") or "").strip()[:200]
                arg = (fila.get("argumento") or "").strip()
                if not eps or not cod or not arg:
                    continue
                existe = (
                    db.query(_PGR)
                    .filter(
                        _PGR.eps == eps,
                        _PGR.codigo_glosa == cod,
                        _PGR.titulo == tit,
                    )
                    .first()
                )
                if existe:
                    hus_existentes += 1
                    # 06-08-2026 — la misma corrección en sitio que ya se
                    # le hizo a las plantillas Gold. Seis plantillas del
                    # banco fundaban la defensa en la Resolución 3047 de
                    # 2008, que la 2284 de 2023 reemplazó; se vio en dos
                    # dictámenes de prueba (SUMIMEDICAL SO0101 y MUTUAL
                    # SER SO0201) citándola como norma propia y de
                    # primera. Fundar en norma derogada le regala el
                    # argumento a la entidad. Ahora va adelante la
                    # vigente y la vieja queda como antecedente. Este
                    # bloque solo toca las que traen el texto viejo: el
                    # resto del banco queda intacto porque lo aprobó
                    # Yesid.
                    _arg_bd = existe.argumento or ""
                    if (
                        "3047" in _arg_bd
                        and not any(m in _arg_bd for m in _MARCAS_NORMA_VIGENTE)
                        and any(m in arg for m in _MARCAS_NORMA_VIGENTE)
                    ):
                        existe.argumento = arg
                        hus_actualizadas += 1
                    # 28-10-2026 (MG-16, P-138): lo que se retiró del banco
                    # («FOLIO/SECCIÓN DISTINTA A LA REVISADA», «SC-1990») se
                    # cambia por la versión del archivo cuando esta ya no lo
                    # trae. La SO-G09, que se funda en la sentencia, se queda
                    # como está: no se sirve (`FRASES_RETIRADAS_DEL_BANCO`).
                    # 29-10-2026 (P-140): también la CO-G05 con la cita vieja
                    # del art. 8 de la Ley 1751. 02-12-2026 (MG-36): y la FA-G05
                    # y la FA-G06, con el plazo del art. 57 de la Ley 1438 errado.
                    elif any(f in _arg_bd.upper() for f in _FRASES_RETIRADAS) and not any(
                        f in arg.upper() for f in _FRASES_RETIRADAS
                    ):
                        existe.argumento = arg
                        hus_actualizadas += 1
                    # 05-10-2026 — y las tres (CO-G01, CO-G09, CL-G05) que
                    # fundaban el plan de beneficios en la Res. 2641 de
                    # 2024, que es la CUPS de 2025 y no rige desde el
                    # 1-1-2026. Aprobado por Yesid: la norma del plan de
                    # beneficios según el año del servicio (la escoge
                    # `few_shot_gold.con_el_plan_de_beneficios_del_anio`).
                    # Se cambia solo la norma, no el texto entero: lo
                    # demás que se haya ajustado en la base se respeta.
                    elif "2641 DE 2024" in _arg_bd.upper():
                        import re as _re_pbs

                        from app.services.few_shot_gold import (
                            PLAN_DE_BENEFICIOS_SIN_FECHA as _PBS_SIN_FECHA,
                        )

                        existe.argumento = _re_pbs.sub(
                            r"RESOLUCI[ÓO]N 2641 DE 2024",
                            _PBS_SIN_FECHA,
                            _arg_bd,
                            flags=_re_pbs.IGNORECASE,
                        )
                        hus_actualizadas += 1
                    continue
                db.add(
                    _PGR(
                        eps=eps,
                        codigo_glosa=cod,
                        tipo=fila.get("tipo") or "PLANTILLA_HUS_BASE",
                        titulo=tit,
                        argumento=arg,
                        valor_recuperado=0.0,
                        usos=0,
                        creado_por="auto_seed_lifespan",
                        notas=fila.get("notas") or None,
                        activa=1,
                    )
                )
                hus_creadas += 1
            if hus_creadas or hus_actualizadas:
                db.commit()
            logger.info(
                f"[SEED-HUS] {hus_creadas} creadas · {hus_existentes} ya existían · "
                f"{hus_actualizadas} actualizadas (norma derogada) · "
                f"total filas en archivo: {len(_filas_hus)}"
            )
    except Exception as _e:
        logger.warning(f"[SEED-HUS] no se pudo cargar el banco HUS de plantillas: {_e}")
        _semillas_que_fallaron.append("[SEED-HUS]")
        db.rollback()
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_8}


#: Lo que `_arranque_contratos_y_usuarios` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_7 = ()


def _arranque_contratos_y_usuarios(
    *,
    cfg,
    db,
) -> dict:
    """El arranque, 7 de 10: los contratos por defecto, el administrador y los usuarios.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: los contratos que faltan, el administrador (su rol y el cambio controlado de su
    clave), los usuarios corporativos y los equipos compartidos.

    Corre dentro del `try` de las semillas: si algo falla, el `except` anota el error y deshace
    lo que no se guardó, y el arranque sigue. Ni el `except`, ni el `finally`, ni lo que viene
    después leen lo que este tramo asigna (lo comprobó la herramienta de la Fase 2b antes de
    mudarlo).

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # Contratos default: solo sembrar los que FALTAN. Los textos
    # editados desde la UI persisten entre deploys (la BD manda);
    # FORCE_RESEED_CONTRATOS=1 fuerza la re-sincronización masiva.
    _sembrar_contratos_default(
        db,
        force_reseed=os.getenv("FORCE_RESEED_CONTRATOS", "").lower() in ("1", "true", "yes"),
    )

    # Crear admin solo si no existe
    # CORRECCIÓN: contraseña desde variable de entorno, sin hardcodear.
    # Si ADMIN_PASSWORD no está configurada, usamos un fallback aleatorio
    # distinto en cada arranque → obliga al operador a configurar la env.
    # 12-11-2026: si la base no tenía ninguna cuenta, es nueva. Solo en una
    # base nueva se siembran las cuentas del equipo (ver más abajo).
    _la_base_es_nueva = db.query(UsuarioRecord).count() == 0
    if _la_base_es_nueva:
        from app.core.config import _UNCONFIGURED_ADMIN_PASSWORD
        import secrets as _secrets

        admin_pass = cfg.admin_password
        if admin_pass == _UNCONFIGURED_ADMIN_PASSWORD:
            # Genera password aleatorio imposible de adivinar —
            # operador DEBE configurar ADMIN_PASSWORD y correr el reset.
            admin_pass = _secrets.token_urlsafe(32)
            logger.error(
                "ADMIN_PASSWORD no configurada. Admin creado con password "
                "aleatorio IMPOSIBLE de adivinar. Define ADMIN_PASSWORD en "
                "Environment y usa FORCE_RESET_ADMIN_PASSWORD=1 para setear "
                "tu password conocido."
            )
        db.add(
            UsuarioRecord(
                nombre="Auditor Principal",
                email="admin@hus.gov.co",
                password_hash=get_password_hash(admin_pass),
                rol="SUPER_ADMIN",
                activo=1,
                must_change_password=1,  # forzar cambio en primer login
            )
        )
        logger.warning(
            "Usuario admin creado. Cambiar contraseña inmediatamente "
            "usando la variable de entorno ADMIN_PASSWORD + "
            "FORCE_RESET_ADMIN_PASSWORD=1."
        )

    # Asegurar que admin@hus.gov.co tenga rol SUPER_ADMIN
    admin = db.query(UsuarioRecord).filter(UsuarioRecord.email == "admin@hus.gov.co").first()
    if admin and admin.rol != "SUPER_ADMIN":
        logger.warning("Actualizando rol de admin@hus.gov.co a SUPER_ADMIN")
        admin.rol = "SUPER_ADMIN"

    # Reset controlado de password para admin@hus.gov.co.
    # Toggle: FORCE_RESET_ADMIN_PASSWORD=1 en Render Environment.
    # Al arrancar con este flag activo, el password del admin se actualiza
    # al valor actual de ADMIN_PASSWORD env var. Usar UNA SOLA VEZ para el
    # cambio inicial a un password fuerte, luego QUITAR la variable.
    if os.getenv("FORCE_RESET_ADMIN_PASSWORD", "").lower() in ("1", "true", "yes"):
        if admin:
            nuevo_pass = cfg.admin_password
            # Validación básica: no permitir passwords débiles conocidos
            passwords_debiles = {"admin", "admin123", "password", "123456", "hus2026"}
            if nuevo_pass.lower() in passwords_debiles:
                logger.error(
                    "[FORCE_RESET_ADMIN_PASSWORD] ABORTADO: ADMIN_PASSWORD "
                    "coincide con un password débil conocido. Usa un password "
                    "de al menos 12 caracteres con mayúsculas, números y símbolos."
                )
            elif len(nuevo_pass) < 10:
                logger.error(
                    "[FORCE_RESET_ADMIN_PASSWORD] ABORTADO: ADMIN_PASSWORD "
                    f"tiene solo {len(nuevo_pass)} caracteres. Mínimo requerido: 10."
                )
            else:
                admin.password_hash = get_password_hash(nuevo_pass)
                admin.must_change_password = 1  # forzar cambio en primer login
                cerrar_las_sesiones(admin)  # 07-12-2026: la clave vieja ya no entra
                logger.warning(
                    "[FORCE_RESET_ADMIN_PASSWORD] Password de admin@hus.gov.co "
                    f"actualizado al valor de ADMIN_PASSWORD ({len(nuevo_pass)} chars) "
                    "+ must_change_password=1. QUITAR la variable "
                    "FORCE_RESET_ADMIN_PASSWORD del entorno después de este redeploy."
                )
        else:
            logger.error(
                "[FORCE_RESET_ADMIN_PASSWORD] No se encontró admin@hus.gov.co en la base de datos."
            )

    # Sembrar usuarios corporativos de gestores de glosas (solo en una base
    # nueva; ver «LA SIEMBRA» más abajo).
    # El 'nombre' debe coincidir con la columna GESTOR del Excel de recepción
    # para que cada gestor vea sus asignaciones (matching ILIKE).
    USUARIOS_CORPORATIVOS = [
        ("glosashus09@sinacsc.com", "SUPER_ADMIN", "YESID PEREZ"),
        ("glosashus11@sinacsc.com", "AUDITOR", "DIANEYDA QUINTERO"),
        ("glosashus02@sinacsc.com", "AUDITOR", "CAROLINA CIFUENTES"),
        ("glosashus04@sinacsc.com", "AUDITOR", "JHON JAIMES"),
        ("glosashus05@sinacsc.com", "AUDITOR", "MARICELA ROJAS"),
        ("carterahus01@sinacsc.com", "AUDITOR", "IRMA RIOS"),
        ("carterahus04@sinacsc.com", "AUDITOR", "RUBY MILENA"),
        ("carterahus05@sinacsc.com", "AUDITOR", "PATRICIA QUIÑONES"),
        ("radicadevoluciones@sinacsc.com", "AUDITOR", "KAREN ORTIZ"),
        ("devoluciones01@sinacsc.com", "AUDITOR", "SEBASTIAN SANCHES"),
        ("coordinacioncartera@hus.gov.co", "AUDITOR", "YUDY AMAYA"),
        ("glosashus08@sinacsc.com", "AUDITOR", "CLAUDIA SUAREZ"),
        ("glosashus07@sinacsc.com", "AUDITOR", "YENFERSON ORTEGA"),
        ("glosashus12@sinacsc.com", "AUDITOR", "A_A_A_A (EQUIPO ASEGURADORAS)"),
        ("devoluciones02@sinacsc.com", "AUDITOR", "A_A_A_A (EQUIPO ASEGURADORAS)"),
        ("glosashus10@sinacsc.com", "AUDITOR", "A_A_A_A (EQUIPO ASEGURADORAS)"),
        ("glosashus16@sinacsc.com", "AUDITOR", "A_A_A_A (EQUIPO ASEGURADORAS)"),
        # Usuarios adicionales creados desde la UI (añadidos al seed
        # para que reaparezcan si alguna vez la DB se recrea desde cero):
        ("auditorhus01@sinacsc.com", "AUDITOR", "LAURA DIAZ"),
        ("auditorhus02@sinacsc.com", "AUDITOR", "LEIDY JHOANA SANGUINO"),
        ("auditorhus03@sinacsc.com", "AUDITOR", "LEYDI ZULAY GONZALEZ"),
        ("devoluciones03@sinacsc.com", "AUDITOR", "JOHANNA MORENO"),
        ("carterahus02@sinacsc.com", "AUDITOR", "EDGAR SILVA"),
        ("glosashus03@sinacsc.com", "AUDITOR", "OSCAR VILLAMIZAR"),
        # Pedido 03-08-2026: ELIAS con todos los permisos de admin.
        ("glosashus15@sinacsc.com", "SUPER_ADMIN", "ELIAS CARVAJAL"),
    ]
    # LA SIEMBRA, DESDE EL 12-11-2026 (prueba y error de «Configuración»,
    # punto 1; reglas en app/services/cuentas.py):
    #
    # · Las cuentas del equipo que falten se crean SOLO en una base nueva
    #   (o con FORCE_RESEED_USERS=1). Antes se creaban en cada arranque: la
    #   que alguien borraba en la pantalla, o a la que le cambiaban el
    #   correo, reaparecía sola en el siguiente reinicio, activa.
    # · La clave inicial es al azar y no la conoce nadie. Antes era el
    #   prefijo del correo: quien supiera cómo son los correos podía entrar
    #   por una cuenta que nunca se hubiera usado. Para que la persona
    #   entre, administración le pone una clave en Configuración → «Clave»,
    #   y el motor le pide cambiarla al entrar.
    from app.services import cuentas as _cuentas

    force_reseed = os.getenv("FORCE_RESEED_USERS", "").lower() in ("1", "true", "yes")
    force_reset_pwd = os.getenv("FORCE_RESET_PASSWORDS", "").lower() in ("1", "true", "yes")
    _sembrar = _cuentas.se_siembra(la_base_es_nueva=_la_base_es_nueva, forzado=force_reseed)
    for email, rol, nombre in USUARIOS_CORPORATIVOS:
        existente = db.query(UsuarioRecord).filter(UsuarioRecord.email == email).first()
        if not existente:
            if not _sembrar:
                # Alguien la quitó o le cambió el correo: no vuelve sola.
                continue
            db.add(
                UsuarioRecord(
                    nombre=nombre,
                    email=email,
                    password_hash=get_password_hash(_cuentas.clave_al_azar()),
                    rol=rol,
                    activo=1,
                    must_change_password=1,  # obligado a cambiar en primer login
                )
            )
            logger.warning(
                f"Usuario sembrado: {email} ({rol}), con una clave al azar. "
                "Administración le pone una en Configuración."
            )
        # Si el usuario YA existe, la base de datos es la fuente de verdad:
        # NO sobrescribimos nombre/rol/password. Los cambios hechos por un
        # SUPER_ADMIN desde la UI deben persistir a través de redeploys.
        # Toggles de re-sincronización masiva:
        #   FORCE_RESEED_USERS=1 → resincroniza nombre y rol
        #   FORCE_RESET_PASSWORDS=1 → deja la clave al azar + must_change=1
        #   (administración le pone una a cada cuenta desde la pantalla)
        elif force_reseed or force_reset_pwd:
            cambios = []
            if force_reseed and existente.rol != rol:
                cambios.append(f"rol {existente.rol}->{rol}")
                existente.rol = rol
            if force_reseed and existente.nombre != nombre:
                cambios.append(f"nombre '{existente.nombre}'->'{nombre}'")
                existente.nombre = nombre
            if force_reset_pwd:
                existente.password_hash = get_password_hash(_cuentas.clave_al_azar())
                existente.must_change_password = 1
                cerrar_las_sesiones(existente)  # 07-12-2026: ni sus sesiones
                cambios.append("clave al azar + must_change=1")
            if cambios:
                logger.warning(f"[FORCE_RESEED] {email}: {', '.join(cambios)}")

    # EQUIPOS COMPARTIDOS: los 4 correos del EQUIPO ASEGURADORAS comparten
    # bandeja de "Mis glosas" e "Historial". Seteamos campo equipo para
    # que las queries los agrupen.
    EQUIPOS_COMPARTIDOS = {
        "EQUIPO_ASEGURADORAS": [
            "glosashus12@sinacsc.com",
            "devoluciones02@sinacsc.com",
            "glosashus10@sinacsc.com",
            "glosashus16@sinacsc.com",
        ],
    }
    for equipo_codigo, emails_equipo in EQUIPOS_COMPARTIDOS.items():
        for email_eq in emails_equipo:
            u = db.query(UsuarioRecord).filter(UsuarioRecord.email == email_eq).first()
            if u and u.equipo != equipo_codigo:
                u.equipo = equipo_codigo
                logger.info(f"Usuario {email_eq} asignado a equipo {equipo_codigo}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_7}


#: Lo que `_arranque_mesa_alembic_y_sesion_nueva` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_6 = (
    "_semillas_que_fallaron",
    "db",
)


def _arranque_mesa_alembic_y_sesion_nueva(
    *,
    _TS_TIPO,
    _tiene_columna,
    _tiene_tabla,
    db,
    text,
) -> dict:
    """El arranque, 6 de 10: la mesa, vacaciones, Alembic y la sesión de las semillas.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: las columnas nuevas de la mesa y sus soportes, RustDesk, la clave nueva pedida,
    las vacaciones, la base al día con Alembic, los avisos de P-177, el cierre de la sesión y la
    sesión nueva con la que se siembra.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # El acta 2026 (06-10-2026): aceptado en trámite, abogado, valor a
    # refacturar y las firmas. La lista vive junto a los modelos.
    from app.models.db import COLUMNAS_NUEVAS_MESA

    for tabla_mesa, columnas_mesa in COLUMNAS_NUEVAS_MESA.items():
        for col_name, col_ddl in columnas_mesa:
            try:
                if _tiene_tabla(tabla_mesa) and not _tiene_columna(tabla_mesa, col_name):
                    logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a {tabla_mesa}")
                    db.execute(text(f"ALTER TABLE {tabla_mesa} ADD COLUMN {col_name} {col_ddl}"))
                    db.commit()
            except Exception as e:
                try:
                    db.rollback()
                except Exception:
                    pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
                logger.warning(f"MIGRACIÓN {tabla_mesa} {col_name}: {e}")

    # Los soportes de la mesa pasaron de guardarse como base64 en la base a
    # guardarse en disco (08-09-2026): los escaneos de cartera pesan 25-40 MB
    # y cargarlos en memoria tumbaba el contenedor, que corre con 640 MB.
    # `contenido_b64` se deja para poder seguir leyendo lo ya subido.
    _SOPORTES_MESA_NUEVAS = [
        ("ruta_relativa", "VARCHAR(400)"),
        ("sha256", "VARCHAR(64)"),
    ]
    for col_name, col_ddl in _SOPORTES_MESA_NUEVAS:
        try:
            if _tiene_tabla("soportes_mesa") and not _tiene_columna("soportes_mesa", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a soportes_mesa")
                db.execute(text(f"ALTER TABLE soportes_mesa ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN soportes_mesa {col_name}: {e}")

    # `contenido_b64` nació NOT NULL. Ahora los soportes nuevos no lo usan,
    # así que la restricción impediría guardarlos. SQLite no sabe quitar un
    # NOT NULL con ALTER, y rehacer la tabla por esto sería desproporcionado:
    # el servicio escribe cadena vacía en su lugar. Se anota para que nadie
    # se sorprenda al ver esa columna vacía en las filas nuevas.

    # RustDesk: 2 columnas opcionales en usuarios para acceso remoto
    _USUARIOS_RUSTDESK = [
        ("rustdesk_id", "VARCHAR(40)"),
        ("rustdesk_etiqueta", "VARCHAR(120)"),
    ]
    for col_name, col_ddl in _USUARIOS_RUSTDESK:
        try:
            if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a usuarios")
                db.execute(text(f"ALTER TABLE usuarios ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN usuarios {col_name}: {e}")

    # 01-12-2026 (PN-96): cuándo pidió una clave nueva desde la entrada.
    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "clave_pedida_en"):
            logger.warning("MIGRACIÓN: Agregando columna 'clave_pedida_en' a usuarios")
            db.execute(text(f"ALTER TABLE usuarios ADD COLUMN clave_pedida_en {_TS_TIPO}"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN usuarios clave_pedida_en: {e}")

    # Vacaciones / delegacion temporal: 4 columnas opcionales
    _USUARIOS_VACACIONES = [
        ("vacaciones_desde", _TS_TIPO),
        ("vacaciones_hasta", _TS_TIPO),
        ("delega_a_email", "VARCHAR(200)"),
        ("vacaciones_motivo", "VARCHAR(200)"),
    ]
    for col_name, col_ddl in _USUARIOS_VACACIONES:
        try:
            if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a usuarios")
                db.execute(text(f"ALTER TABLE usuarios ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN usuarios {col_name}: {e}")

    # ── 08-12-2026 (Fase 4.1 de la auditoría): DESDE AQUÍ, EL ESQUEMA LO LLEVA ALEMBIC.
    # Los ALTER de arriba quedan congelados: ponen al día una base vieja hasta la
    # migración base, y no se les agrega ninguno más (lo vigila
    # tests/test_models/test_el_esquema_lo_lleva_alembic.py). Una columna o tabla
    # nueva va en una migración de alembic/versions/ (ver alembic/README) y llega a
    # la base aquí, sola. La base que nunca tuvo Alembic queda sellada en la
    # migración base, sin tocar ninguna tabla (app/arranque/esquema_alembic.py).
    from app.arranque.esquema_alembic import poner_al_dia_al_arrancar

    poner_al_dia_al_arrancar(engine, logger)

    # 10-11-2026, P-177 (Yesid: «dale, saque los avisos de plazo del Buzón»):
    # lo abierto de esas reglas se cierra una vez, con su nota, para que el
    # buzón del PC quede limpio sin esperar a que se suba otro libro.
    try:
        from app.services.procesos_entrada import retirar_del_buzon_lo_que_no_va

        _cerradas = retirar_del_buzon_lo_que_no_va(db)
        if _cerradas:
            logger.info(f"[buzón] {_cerradas} aviso(s) de plazo salieron del buzón (P-177).")
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"[buzón] No se pudieron sacar los avisos de plazo: {e}")

    db.close()

    db = SessionLocal()
    # 27-11-2026 (A4 del plan del fin de semana): las semillas que no cargaron. Al
    # final del arranque, un solo aviso las nombra todas ([ARRANQUE]).
    _semillas_que_fallaron: list[str] = []
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_6}


#: Lo que `_arranque_textos_usuarios_y_contratos` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_5 = ()


def _arranque_textos_usuarios_y_contratos(
    *,
    _TS_TIPO,
    _is_sqlite,
    _tiene_columna,
    _tiene_tabla,
    db,
    text,
) -> dict:
    """El arranque, 5 de 10: el tamaño de los textos, usuarios, conciliaciones y contratos.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: el tamaño de las columnas de texto (solo en PostgreSQL), la verificación en dos
    pasos, las conciliaciones, las tarifas, los conceptos de glosa, los contratos, el piloto de
    1 factura, la mesa y la papelera.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # Resize de columnas TEXT/VARCHAR cuyo tamaño original quedó corto.
    # Caso 27-abr-2026: importación de Excel falla con
    # "value too long for type character varying(50)" en EPS oficial
    # "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO
    # BUCARAMANG" (71 chars). Ampliamos a 300 para tener margen.
    # Los ALTER TYPE en Postgres son seguros mientras la nueva
    # longitud sea >= a la actual y los datos existentes quepan.
    if not _is_sqlite:
        _HISTORIAL_RESIZE = [
            ("eps", "VARCHAR(300)"),
            ("paciente", "VARCHAR(300)"),
            ("etapa", "VARCHAR(120)"),
            ("estado", "VARCHAR(50)"),
            ("modelo_ia", "VARCHAR(120)"),
        ]
        for col_name, col_ddl in _HISTORIAL_RESIZE:
            try:
                if _tiene_tabla("historial") and _tiene_columna("historial", col_name):
                    db.execute(
                        text(f"ALTER TABLE historial ALTER COLUMN {col_name} TYPE {col_ddl}")
                    )
                    db.commit()
            except Exception as e:
                try:
                    db.rollback()
                except Exception:
                    pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
                logger.warning(f"MIGRACIÓN resize {col_name}: {e}")

    # Migraciones para usuarios - 2FA TOTP
    _USUARIOS_MISSING_2FA = [
        ("totp_secret", "VARCHAR(64)"),
        ("totp_activo", "INTEGER DEFAULT 0"),
    ]
    for col_name, col_ddl in _USUARIOS_MISSING_2FA:
        try:
            if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a usuarios")
                db.execute(text(f"ALTER TABLE usuarios ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN usuarios {col_name}: {e}")

    # Migraciones para conciliaciones - trazabilidad bilateral
    _CONCILIACION_MISSING = [
        ("contra_respuesta_eps", "TEXT"),
        ("fecha_contra_respuesta_eps", "TIMESTAMP WITH TIME ZONE"),
        ("postura_hus", "TEXT"),
        ("fecha_acta", "TIMESTAMP WITH TIME ZONE"),
        ("valor_ratificado_hus", "FLOAT DEFAULT 0"),
        ("estado_bilateral", "VARCHAR(40) DEFAULT 'PROGRAMADA'"),
    ]
    for col_name, col_ddl in _CONCILIACION_MISSING:
        try:
            if _tiene_tabla("conciliaciones") and not _tiene_columna("conciliaciones", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a conciliaciones")
                col_ddl_adapted = (
                    col_ddl.replace("TIMESTAMP WITH TIME ZONE", "TIMESTAMP")
                    if _is_sqlite
                    else col_ddl
                )
                db.execute(
                    text(f"ALTER TABLE conciliaciones ADD COLUMN {col_name} {col_ddl_adapted}")
                )
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN conciliaciones {col_name}: {e}")

    # Migraciones para tarifas_contratadas - soporte formulaic (SOAT %)
    # + Ronda 45: codigo_ips para homologación Res. 2641/2025
    _TARIFAS_MISSING = [
        ("tipo_tarifa", "VARCHAR(30) DEFAULT 'VALOR_FIJO'"),
        ("factor_ajuste", "DOUBLE PRECISION DEFAULT 0"),
        ("codigo_ips", "VARCHAR(30)"),
    ]
    for col_name, col_ddl in _TARIFAS_MISSING:
        try:
            if _tiene_tabla("tarifas_contratadas") and not _tiene_columna(
                "tarifas_contratadas", col_name
            ):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a tarifas_contratadas")
                col_ddl_adapted = (
                    col_ddl.replace("DOUBLE PRECISION", "REAL") if _is_sqlite else col_ddl
                )
                db.execute(
                    text(f"ALTER TABLE tarifas_contratadas ADD COLUMN {col_name} {col_ddl_adapted}")
                )
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN tarifas_contratadas {col_name}: {e}")

    # Migraciones para conceptos_glosa (Ronda 50 — bug #4 DGH)
    # codigo_syscafe: código interno numérico del DGH (ej. "423") distinto
    # del código canónico Res. 2284/2023 (ej. "TA0201"). Se guarda al
    # importar si viene, y se usa al exportar para DGH.
    _CONCEPTOS_GLOSA_MISSING = [
        ("codigo_syscafe", "VARCHAR(20)"),
        # El sello de la evidencia de cada ítem (02-12-2026, F2, PU-32). Los ítems
        # viejos quedan vacíos, «sin sello».
        ("sello_evidencia", "VARCHAR(16)"),
        ("sello_motivo", "TEXT"),
        ("sello_soportes", "TEXT"),
        ("sello_huella", "VARCHAR(64)"),
        ("sello_en", "TIMESTAMP WITH TIME ZONE"),
    ]
    for col_name, col_ddl in _CONCEPTOS_GLOSA_MISSING:
        try:
            if _tiene_tabla("conceptos_glosa") and not _tiene_columna("conceptos_glosa", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a conceptos_glosa")
                db.execute(text(f"ALTER TABLE conceptos_glosa ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN conceptos_glosa {col_name}: {e}")

    # Migraciones para contratos (PDF + cláusulas extraídas con IA)
    # pdf_path / pdf_subido_en se llenan cuando el usuario sube el PDF del
    # contrato vigente; las cláusulas viven en tabla nueva clausulas_contrato
    # creada vía Base.metadata.create_all (no requiere ALTER TABLE).
    _CONTRATOS_MISSING = [
        ("pdf_path", "VARCHAR(500)"),
        ("pdf_subido_en", _TS_TIPO),
        # Metadatos enriquecidos (auditoría 10-jun-2026 P0-CITADA): la
        # otra IA cita NIT, número de proceso SECOP, fecha exacta y
        # plazo. Sin esto el sistema producía dictámenes genéricos.
        ("numero_contrato", "VARCHAR(120)"),
        ("nit_eps", "VARCHAR(40)"),
        ("nit_ips", "VARCHAR(40)"),
        ("razon_social_eps", "VARCHAR(300)"),
        ("razon_social_ips", "VARCHAR(300)"),
        ("numero_proceso_secop", "VARCHAR(120)"),
        ("secop_url", "VARCHAR(500)"),
        ("fecha_suscripcion", _TS_TIPO),
        ("fecha_inicio", _TS_TIPO),
        ("fecha_fin", _TS_TIPO),
        ("objeto_contractual", "TEXT"),
        ("anexos_descripcion", "TEXT"),
        ("modalidades_tarifarias", "TEXT"),
    ]
    for col_name, col_ddl in _CONTRATOS_MISSING:
        try:
            if _tiene_tabla("contratos") and not _tiene_columna("contratos", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a contratos")
                db.execute(text(f"ALTER TABLE contratos ADD COLUMN {col_name} {col_ddl}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN contratos {col_name}: {e}")

    # IM F1.3: tabla nueva `lotes_importacion` — la crea Base.metadata
    # .create_all automaticamente si no existe. No requiere ALTER TABLE.

    # 07-10-2026 — el piloto de 1 factura de los lotes de Excel que se suben
    # desde «Radicar en portales». La tabla `lotes` ya existía sin la columna.
    try:
        if _tiene_tabla("lotes") and not _tiene_columna("lotes", "solo_factura"):
            logger.warning("MIGRACIÓN: Agregando columna 'solo_factura' a lotes")
            db.execute(text("ALTER TABLE lotes ADD COLUMN solo_factura VARCHAR(60)"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN solo_factura: {e}")

    # La mesa de conciliación enlaza cada renglón con su glosa del motor,
    # para poder abrir el historial y los comentarios desde la audiencia.
    # La tabla ya existía sin esta columna: create_all() no la agrega.
    try:
        if _tiene_tabla("mesa_conciliacion_lineas") and not _tiene_columna(
            "mesa_conciliacion_lineas", "glosa_id"
        ):
            logger.warning("MIGRACIÓN: Agregando columna 'glosa_id' a mesa_conciliacion_lineas")
            db.execute(text("ALTER TABLE mesa_conciliacion_lineas ADD COLUMN glosa_id INTEGER"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN mesa_conciliacion_lineas glosa_id: {e}")

    # 12-11-2026 — LA PAPELERA GUARDA LO QUE CUELGA DE LA GLOSA.
    # Al borrar una glosa la base borra con ella sus conceptos, las versiones
    # del escrito, los comentarios y su conciliación; la papelera guardaba solo
    # la glosa, y al restaurar volvía sin nada de eso. Las copias de antes
    # quedan en NULL, que es la verdad: de ellas no se guardó.
    try:
        if _tiene_tabla("glosas_eliminadas") and not _tiene_columna(
            "glosas_eliminadas", "colgaba_json"
        ):
            logger.warning("MIGRACIÓN: Agregando columna 'colgaba_json' a glosas_eliminadas")
            db.execute(text("ALTER TABLE glosas_eliminadas ADD COLUMN colgaba_json TEXT"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN glosas_eliminadas colgaba_json: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_5}


#: Lo que `_arranque_indices_y_preauditoria` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_4 = ()


def _arranque_indices_y_preauditoria(
    *,
    _tiene_columna,
    _tiene_tabla,
    db,
    text,
) -> dict:
    """El arranque, 4 de 10: los índices de los caminos calientes y la pre-auditoría.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: los índices del historial, el del aviso de factura ya cargada, el del orden de
    la bandeja y las columnas y tablas de la pre-auditoría.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # Índices idempotentes para caminos calientes de historial (auditoría
    # jun-2026 P2 #10): /historial ordena por creado_en, "responder por
    # factura" filtra por factura y el tablero de workflow por
    # workflow_state. Mismo mecanismo que el índice de nota_credito; los
    # nombres coinciden con los Index() de GlosaRecord.__table_args__.
    for _ix_nombre, _ix_col in _INDICES_HISTORIAL:
        try:
            if _tiene_tabla("historial") and _tiene_columna("historial", _ix_col):
                db.execute(
                    text(f"CREATE INDEX IF NOT EXISTS {_ix_nombre} ON historial ({_ix_col})")
                )
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN índice {_ix_nombre}: {e}")
    # El del aviso de «factura ya cargada» es de una expresión, no de una
    # columna: va aparte de _INDICES_HISTORIAL (24-10-2026).
    try:
        if _tiene_tabla("historial") and _tiene_columna("historial", "factura"):
            db.execute(text(SQL_INDICE_FACTURA_NORMALIZADA))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN índice ix_historial_factura_norm: {e}")
    # El del orden de la bandeja (T4.2 del encargo del 23-11-2026), también de
    # expresiones. Solo acelera la lectura: no cambia ningún dato.
    try:
        if (
            _tiene_tabla("historial")
            and _tiene_columna("historial", "fecha_recepcion")
            and _tiene_columna("historial", "fecha_radicacion_factura")
        ):
            db.execute(text(SQL_INDICE_ORDEN_BANDEJA))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN índice ix_glosa_orden_bandeja: {e}")

    # Pre-auditoría (23-09-2026, caso real): la alerta de facturas sin
    # enviar cruza `preaud_fuente_radicacion` contra `preaud_facturas` por
    # `factura`. `preaud_fuente_radicacion.factura` nunca tuvo índice —
    # cruzarla sin uno es recorrer la tabla entera cada vez, y con miles de
    # filas eso dejó el motor entero sin atender a nadie más por minutos
    # (registro real: ese único cruce tardó hasta 144 segundos). El índice
    # es nuevo en el modelo; `create_all()` no lo agrega a una tabla que ya
    # existía, así que se crea acá, igual que los demás de este bloque.
    try:
        if _tiene_tabla("preaud_fuente_radicacion"):
            db.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_preaud_fuente_radicacion_factura "
                    "ON preaud_fuente_radicacion (factura)"
                )
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN índice preaud_fuente_radicacion.factura: {e}")

    # Pre-auditoría v2: la tabla `preaud_facturas` cambió de forma
    # oficio-céntrica (Modelo A, con `oficio_id`) a factura canónica (Modelo B,
    # con `num_subsanacion`). create_all() NO altera una tabla existente, así
    # que si quedó el esquema viejo Y está vacía, la recreamos con la forma
    # nueva. Si tuviera datos, se avisa para migración manual (no se destruye).
    try:
        if (
            _tiene_tabla("preaud_facturas")
            and _tiene_columna("preaud_facturas", "oficio_id")
            and not _tiene_columna("preaud_facturas", "num_subsanacion")
        ):
            _n_preaud = db.execute(text("SELECT COUNT(*) FROM preaud_facturas")).scalar() or 0
            if _n_preaud == 0:
                logger.warning(
                    "MIGRACIÓN pre-auditoría: recreando preaud_facturas con el esquema v2"
                )
                db.execute(text("DROP TABLE preaud_facturas"))
                db.commit()
                from app.models.db import FacturaPreauditoriaRecord

                FacturaPreauditoriaRecord.__table__.create(bind=engine)
            else:
                logger.warning(
                    "preaud_facturas tiene datos con esquema v1; requiere migración manual a v2"
                )
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN pre-auditoría v2: {e}")

    # Pre-auditoría: la observación que escribe el auditor ahora también queda
    # en el historial de la factura (antes solo se guardaba el motivo de las
    # devoluciones y lo escrito al radicar se perdía).
    try:
        if _tiene_tabla("preaud_factura_eventos") and not _tiene_columna(
            "preaud_factura_eventos", "observaciones"
        ):
            logger.warning("MIGRACIÓN pre-auditoría: agregando observaciones a los eventos")
            db.execute(text("ALTER TABLE preaud_factura_eventos ADD COLUMN observaciones TEXT"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN pre-auditoría observaciones: {e}")

    # Pre-auditoría (23-09-2026): el PDF del oficio de devolución que se
    # entrega a Facturación ya no lleva el nombre real del auditor, solo su
    # código interno — guardado en esta columna nueva. `Base.metadata.
    # create_all()` NO agrega columnas a una tabla que ya existe (caso real:
    # el primer PDF tras el deploy contestó error 500, "no such column:
    # preaud_oficios_devolucion.generado_por_codigo" — sin este ALTER TABLE,
    # ningún PDF de oficio de devolución se podía descargar).
    try:
        if _tiene_tabla("preaud_oficios_devolucion") and not _tiene_columna(
            "preaud_oficios_devolucion", "generado_por_codigo"
        ):
            logger.warning(
                "MIGRACIÓN pre-auditoría: agregando generado_por_codigo a oficios de devolución"
            )
            db.execute(
                text(
                    "ALTER TABLE preaud_oficios_devolucion ADD COLUMN generado_por_codigo VARCHAR(80)"
                )
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN pre-auditoría generado_por_codigo: {e}")

    # Pre-auditoría (23-09-2026, caso real Edgar Silva): el código del auditor
    # que decidió CADA factura se guarda ahora en el propio evento, al
    # momento de crearlo — no reconstruido después por el nombre, que no
    # puede distinguir cuando dos cuentas comparten el mismo nombre real
    # (`carterahus02` y `devoluciones1` compartían ese nombre). Mismo
    # ALTER TABLE manual de siempre: `create_all()` no le agrega columnas a
    # una tabla que ya existía.
    try:
        if _tiene_tabla("preaud_factura_eventos") and not _tiene_columna(
            "preaud_factura_eventos", "auditor_codigo"
        ):
            logger.warning(
                "MIGRACIÓN pre-auditoría: agregando auditor_codigo a los eventos de factura"
            )
            db.execute(
                text("ALTER TABLE preaud_factura_eventos ADD COLUMN auditor_codigo VARCHAR(80)")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN pre-auditoría auditor_codigo: {e}")

    # Pre-auditoría: el mismo envío puede volver en un oficio posterior —
    # facturación reenvía las subsanaciones con el MISMO número de envío
    # (caso real 30-07-2026). El candado único pasa de (envio) a
    # (envio, oficio_id): sigue bloqueando el doble clic en el mismo oficio.
    try:
        if _tiene_tabla("preaud_envios_cargados"):
            from sqlalchemy import inspect as _sa_inspect

            _idx_envio = next(
                (
                    i
                    for i in _sa_inspect(engine).get_indexes("preaud_envios_cargados")
                    if i.get("name") == "ix_preaud_envio_cargado"
                ),
                None,
            )
            _cols = list((_idx_envio or {}).get("column_names") or [])
            _es_correcto = (
                _idx_envio is not None
                and _cols == ["envio", "oficio_id"]
                and bool(_idx_envio.get("unique"))
            )
            # Se repara SIEMPRE que el candado no sea el correcto: ausente
            # (p. ej. un arranque anterior murió entre el DROP y el CREATE —
            # en SQLite el DDL no es transaccional), con la forma vieja
            # (solo envio), o recreado a mano sin UNIQUE. Así la migración
            # se auto-repara en el siguiente arranque en vez de dejar la
            # tabla sin candado para siempre.
            if not _es_correcto:
                logger.warning(
                    "MIGRACIÓN pre-auditoría: candado de envíos por oficio (envio, oficio_id)"
                )
                if _idx_envio is not None:
                    db.execute(text("DROP INDEX ix_preaud_envio_cargado"))
                # Si la tabla estuvo un tiempo sin candado pudieron colarse
                # duplicados exactos (doble clic): se retiran conservando la
                # fila más antigua, o el índice único no se podría crear.
                db.execute(
                    text(
                        "DELETE FROM preaud_envios_cargados WHERE id NOT IN "
                        "(SELECT MIN(id) FROM preaud_envios_cargados "
                        "GROUP BY envio, oficio_id)"
                    )
                )
                db.execute(
                    text(
                        "CREATE UNIQUE INDEX ix_preaud_envio_cargado "
                        "ON preaud_envios_cargados (envio, oficio_id)"
                    )
                )
                db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN pre-auditoría envíos por oficio: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_4}


#: Lo que `_arranque_buzon_bitacora_y_plata` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_3 = ()


def _arranque_buzon_bitacora_y_plata(
    *,
    _tiene_columna,
    _tiene_tabla,
    db,
    text,
) -> dict:
    """El arranque, 3 de 10: el buzón, la bitácora del piloto, las facturas ADRES y la plata.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: la huella del buzón, la bitácora del Auto-Pilot, las marcas de las glosas
    viejas, `facturas_adres`, el radicado de la PPL, lo que cuenta para la plata y el índice de
    las notas crédito.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    # El buzón busca por huella en cada proceso de la entrada única: el índice
    # que create_all() le pone a una tabla nueva, puesto a mano en una vieja.
    try:
        if _tiene_tabla("sugerencias") and _tiene_columna("sugerencias", "huella"):
            db.execute(
                text("CREATE INDEX IF NOT EXISTS ix_sugerencias_huella ON sugerencias (huella)")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN índice ix_sugerencias_huella: {e}")

    # Bitácora del Auto-Pilot: trazabilidad del fallback de modelos. La tabla
    # nació en el Pilar 2 sin esta columna; un servidor que ya la creó con
    # create_all() necesita el ALTER para no reventar al registrar decisiones.
    try:
        if _tiene_tabla("auto_pilot_bitacora") and not _tiene_columna(
            "auto_pilot_bitacora", "modelo_utilizado"
        ):
            logger.warning("MIGRACIÓN: Agregando columna 'modelo_utilizado' a auto_pilot_bitacora")
            db.execute(
                text("ALTER TABLE auto_pilot_bitacora ADD COLUMN modelo_utilizado VARCHAR(100)")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN auto_pilot_bitacora.modelo_utilizado: {e}")

    # Las glosas que ya estaban cargadas no traen marcada la glosa total (la
    # columna nació después). Se deduce igual que al importar: sin causal
    # propia, es el desglose de una reclamación glosada entera por el FURIPS.
    # Se corrige por el contenido, no por si la columna está en NULL: el ALTER
    # la creó con DEFAULT 0, así que las filas viejas quedaron en 0 aunque sean
    # glosa total. Es idempotente: la segunda vez no encuentra nada que hacer.
    # OJO: acá NO se usa `_tiene_columna`, porque el inspector tiene cacheada la
    # lista de columnas de ANTES del ALTER de arriba y diría que no existe. Si
    # de verdad falta, la consulta falla y queda el aviso en el log.
    try:
        if _tiene_tabla("glosas_adres"):
            sin_marcar = db.execute(
                text(
                    "SELECT COUNT(*) FROM glosas_adres "
                    "WHERE (causal_codigo IS NULL OR TRIM(causal_codigo) = '') "
                    "  AND (glosa_total IS NULL OR glosa_total = 0)"
                )
            ).scalar()
            if sin_marcar:
                logger.warning(f"MIGRACIÓN: marcando glosa_total en {sin_marcar} glosa(s) ADRES")
                db.execute(
                    text(
                        "UPDATE glosas_adres SET glosa_total = 1 "
                        "WHERE (causal_codigo IS NULL OR TRIM(causal_codigo) = '') "
                        "  AND (glosa_total IS NULL OR glosa_total = 0)"
                    )
                )
                db.execute(
                    text(
                        "UPDATE glosas_adres SET glosa_total = 0 "
                        "WHERE causal_codigo IS NOT NULL AND TRIM(causal_codigo) <> '' "
                        "  AND glosa_total IS NULL"
                    )
                )
                db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN glosa_total (relleno): {e}")

    # `facturas_adres` es tabla nueva: create_all() la crea vacía. Los paquetes
    # que ya estaban cargados no tendrían ni una factura y la lista de trabajo
    # saldría en blanco. Se rellena desde las glosas que ya hay.
    try:
        if _tiene_tabla("facturas_adres") and _tiene_tabla("glosas_adres"):
            faltan = db.execute(
                text(
                    "SELECT COUNT(*) FROM (SELECT DISTINCT paquete_id, factura_clave "
                    "FROM glosas_adres g WHERE NOT EXISTS (SELECT 1 FROM facturas_adres f "
                    "WHERE f.paquete_id = g.paquete_id AND f.factura_clave = g.factura_clave)) x"
                )
            ).scalar()
            if faltan:
                logger.warning(f"MIGRACIÓN: creando {faltan} factura(s) ADRES para la lista")
                db.execute(
                    text(
                        "INSERT INTO facturas_adres "
                        "(paquete_id, factura_clave, factura, radicacion, doc_victima, "
                        " gestor, medico, estado) "
                        "SELECT g.paquete_id, g.factura_clave, MIN(g.factura), "
                        "       MIN(g.radicacion), MIN(g.doc_victima), MIN(g.gestor), "
                        "       MIN(g.medico), 'PENDIENTE' "
                        "FROM glosas_adres g "
                        "WHERE NOT EXISTS (SELECT 1 FROM facturas_adres f "
                        "  WHERE f.paquete_id = g.paquete_id "
                        "    AND f.factura_clave = g.factura_clave) "
                        "GROUP BY g.paquete_id, g.factura_clave"
                    )
                )
                # Las que ya traían alguna decisión no están «pendientes».
                db.execute(
                    text(
                        "UPDATE facturas_adres SET estado = 'EN PROCESO' "
                        "WHERE estado = 'PENDIENTE' AND EXISTS ("
                        "  SELECT 1 FROM glosas_adres g "
                        "  WHERE g.paquete_id = facturas_adres.paquete_id "
                        "    AND g.factura_clave = facturas_adres.factura_clave "
                        "    AND g.decision IS NOT NULL AND TRIM(g.decision) <> '')"
                    )
                )
                db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN facturas_adres (relleno): {e}")

    # 30-11-2026 (PPL, HUS0000577048): el radicado entraba con el «_x000D_» de Excel
    # («VCO-FIDUPREVISORA-2024-R1-18931_x000D_») y así salía en el PDF que va a la
    # entidad. La importación ya lo quita; esto limpia los que quedaron guardados.
    # Es idempotente: la segunda vez no encuentra nada.
    try:
        from app.services.recepcion_service import limpiar_radicados_guardados

        limpias = limpiar_radicados_guardados(db)
        db.commit()
        if limpias:
            logger.warning(f"MIGRACIÓN: radicado sin «_x000D_» de Excel en {limpias} glosa(s)")
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN radicado con «_x000D_»: {e}")

    # 25-11-2026: lo que cuenta para la plata en las facturas ADRES que siguen
    # abiertas, con la regla por servicio. La marca se guardaba mirando solo
    # renglones seguidos y a la HUS314460 (paquete 31142) le contaba tres CLENOX
    # de más: $1.168.742 donde el ADRES glosó $1.126.808,50. Las CERRADAS no se
    # tocan. Es idempotente: la segunda vez no encuentra nada que cambiar.
    try:
        if _tiene_tabla("glosas_adres") and _tiene_tabla("facturas_adres"):
            from app.services.preauditoria_adres import recalcular_conteo

            corregidos = recalcular_conteo(db)
            db.commit()
            if corregidos:
                logger.warning(
                    f"MIGRACIÓN: {corregidos} renglón(es) ADRES con la marca de conteo al día"
                )
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN cuenta_valor ADRES: {e}")

    # Índice idempotente sobre numero_nota_credito (declarado index=True en
    # el modelo). create_all() no lo agrega para tablas pre-existentes.
    try:
        if _tiene_tabla("historial") and _tiene_columna("historial", "numero_nota_credito"):
            db.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_historial_numero_nota_credito "
                    "ON historial (numero_nota_credito)"
                )
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN índice nota_credito: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_3}


#: Lo que `_arranque_el_historial_y_adres` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_2 = ()


def _arranque_el_historial_y_adres(
    *,
    _is_sqlite,
    _tiene_columna,
    _tiene_tabla,
    db,
    text,
) -> dict:
    """El arranque, 2 de 10: las columnas que le faltan al historial y a las glosas ADRES.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: las dos listas y los dos ciclos que las agregan si no están.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    _HISTORIAL_MISSING_COLUMNS = [
        ("workflow_state", "VARCHAR(50) DEFAULT 'RADICADA'"),
        ("responsable", "VARCHAR(200)"),
        ("fecha_vencimiento", "TIMESTAMP WITH TIME ZONE"),
        ("auditor_email", "VARCHAR(200)"),
        ("decision_eps", "VARCHAR(50)"),
        ("fecha_decision_eps", "TIMESTAMP WITH TIME ZONE"),
        ("valor_recuperado", "DOUBLE PRECISION DEFAULT 0"),
        ("observacion_eps", "TEXT"),
        ("gestor_nombre", "VARCHAR(200)"),
        ("fecha_radicacion_factura", "TIMESTAMP WITH TIME ZONE"),
        ("fecha_documento_dgh", "TIMESTAMP WITH TIME ZONE"),
        ("fecha_recepcion", "TIMESTAMP WITH TIME ZONE"),
        ("fecha_entrega", "TIMESTAMP WITH TIME ZONE"),
        ("consecutivo_dgh", "VARCHAR(50)"),
        ("es_devolucion", "VARCHAR(1)"),
        ("radicado_info", "VARCHAR(200)"),
        ("referencia", "VARCHAR(300)"),
        ("observacion_tecnico", "TEXT"),
        ("tipo_glosa_excel", "VARCHAR(50)"),
        ("profesional_medico", "VARCHAR(200)"),
        ("texto_glosa_original", "TEXT"),
        ("codigo_respuesta", "VARCHAR(20)"),
        ("cups_servicio", "VARCHAR(50)"),
        ("servicio_descripcion", "VARCHAR(400)"),
        ("concepto_glosa", "TEXT"),
        ("eps_codigo", "VARCHAR(20)"),
        ("tecnico_recepcion", "VARCHAR(200)"),
        ("fecha_objecion_eps", "TIMESTAMP WITH TIME ZONE"),
        ("saldo_factura", "DOUBLE PRECISION DEFAULT 0"),
        ("valor_factura", "DOUBLE PRECISION DEFAULT 0"),
        ("tercero_nit", "VARCHAR(30)"),
        ("dias_radicacion_dgh", "INTEGER DEFAULT 0"),
        ("tercero_nombre", "VARCHAR(300)"),
        # Evidencia de radicación ante la entidad (marcar-radicada)
        ("radicado_en", "TIMESTAMP WITH TIME ZONE"),
        ("radicado_por", "VARCHAR(200)"),
        ("radicado_observacion", "TEXT"),
        # Nota crédito (commit cfafe7d / hotfix 4adbb7b)
        ("numero_nota_credito", "VARCHAR(60)"),
        ("fecha_nota_credito", "TIMESTAMP WITH TIME ZONE"),
        ("valor_nota_credito", "DOUBLE PRECISION DEFAULT 0"),
        ("nota_credito_observacion", "TEXT"),
        # Stale-detection del dictamen vs tarifas/contratos cargados después.
        ("dictamen_generado_en", "TIMESTAMP WITH TIME ZONE"),
        # Por cuál hoja de la recepción entró la glosa (20-10-2026). Las
        # viejas quedan en blanco, que es la verdad.
        ("etapa_recepcion", "VARCHAR(20)"),
        # El veredicto del motor sobre el escrito (29-10-2026, paso 3.1 del
        # plan de la página nueva). Las glosas viejas quedan «sin calificar».
        ("veredicto_radicar", "VARCHAR(12)"),
        ("veredicto_motivos", "TEXT"),
        ("veredicto_faltan", "TEXT"),
        ("veredicto_soportes", "TEXT"),
        ("veredicto_en", "TIMESTAMP WITH TIME ZONE"),
        ("veredicto_huella", "VARCHAR(64)"),
        # Cómo se calificó (30-10-2026): vacío al analizar, LOTE_SIN_IA después.
        ("veredicto_origen", "VARCHAR(20)"),
        # El concepto de la glosa del libro que contesta (23-11-2026, PN-82).
        # Las glosas viejas quedan vacías.
        ("responde_concepto_id", "INTEGER"),
        # El sello de la evidencia del escrito calificado (02-12-2026, F2, PU-32).
        # Las glosas viejas quedan vacías: no se adivina.
        ("veredicto_sello", "TEXT"),
    ]
    for col_name, col_ddl in _HISTORIAL_MISSING_COLUMNS:
        try:
            if _tiene_tabla("historial") and not _tiene_columna("historial", col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a historial")
                # Reemplazar TIMESTAMP WITH TIME ZONE por TIMESTAMP en SQLite
                col_ddl_adapted = (
                    col_ddl.replace("TIMESTAMP WITH TIME ZONE", "TIMESTAMP")
                    if _is_sqlite
                    else col_ddl
                )
                col_ddl_adapted = (
                    col_ddl_adapted.replace("DOUBLE PRECISION", "REAL")
                    if _is_sqlite
                    else col_ddl_adapted
                )
                db.execute(text(f"ALTER TABLE historial ADD COLUMN {col_name} {col_ddl_adapted}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN {col_name}: {e}")

    # Glosas ADRES: columnas que se agregaron después del primer cargue. Sin
    # esto, un servidor que ya tenía el paquete 31068 cargado revienta con
    # "no such column" apenas alguien abre la pantalla, porque create_all()
    # crea tablas nuevas pero NO agrega columnas a las que ya existen.
    _ADRES_MISSING_COLUMNS = [
        # (tabla, columna, tipo)
        ("glosas_adres", "glosa_total", "BOOLEAN DEFAULT 0"),
        ("glosas_adres", "centro_costos_por", "VARCHAR(200)"),
        ("glosas_adres", "requiere_asignacion", "BOOLEAN DEFAULT 0"),
        ("glosas_adres", "area_sugerida", "VARCHAR(60)"),
        ("glosas_adres", "motivo_area", "TEXT"),
        ("glosas_adres", "area_asignada_por", "VARCHAR(200)"),
        ("glosas_adres", "area_asignada_en", "TIMESTAMP WITH TIME ZONE"),
        ("paquetes_adres", "catalogo_centros", "TEXT"),
        ("glosas_adres", "cuenta_valor", "BOOLEAN DEFAULT 1"),
        ("facturas_adres", "valor_glosado_oficial", "DOUBLE PRECISION"),
        # Pre-auditoría (07-09-2026): devoluciones extra autorizadas por
        # coordinación por encima del tope de 3 (excepción con testigo).
        ("preaud_facturas", "devoluciones_extra", "INTEGER DEFAULT 0"),
        # Pre-auditoría (13-10-2026): radicar sin factura electrónica,
        # autorizado por coordinación para una factura puntual (con testigo).
        ("preaud_facturas", "excepcion_fe", "TEXT"),
        # El buzón como centro de control (06-11-2026, app/services/buzon.py):
        # las incidencias que reportan los bots, agrupadas por causa raíz.
        ("sugerencias", "origen", "VARCHAR(20)"),
        ("sugerencias", "categoria", "VARCHAR(20)"),
        ("sugerencias", "gravedad", "VARCHAR(10)"),
        ("sugerencias", "entidad", "VARCHAR(200)"),
        ("sugerencias", "factura", "VARCHAR(50)"),
        ("sugerencias", "proceso_id", "INTEGER"),
        ("sugerencias", "bot", "VARCHAR(80)"),
        ("sugerencias", "regla", "VARCHAR(60)"),
        ("sugerencias", "huella", "VARCHAR(40)"),
        ("sugerencias", "ocurrencias", "INTEGER DEFAULT 1"),
        ("sugerencias", "detalle_json", "TEXT"),
        ("sugerencias", "recomendacion", "TEXT"),
        ("sugerencias", "ultima_vez", "TIMESTAMP WITH TIME ZONE"),
        ("sugerencias", "verificado_en", "TIMESTAMP WITH TIME ZONE"),
        ("sugerencias", "es_tarea", "INTEGER DEFAULT 0"),
        # «Subir Excel» (17-11-2026): el proceso que coordinación quita de la
        # lista, con quién, cuándo y por qué. No se borra.
        ("procesos_entrada", "quitado_en", "TIMESTAMP WITH TIME ZONE"),
        ("procesos_entrada", "quitado_por", "VARCHAR(200)"),
        ("procesos_entrada", "quitado_motivo", "VARCHAR(300)"),
    ]
    for tabla, col_name, col_ddl in _ADRES_MISSING_COLUMNS:
        try:
            if _tiene_tabla(tabla) and not _tiene_columna(tabla, col_name):
                logger.warning(f"MIGRACIÓN: Agregando columna '{col_name}' a {tabla}")
                col_ddl_adapted = (
                    col_ddl.replace("TIMESTAMP WITH TIME ZONE", "TIMESTAMP")
                    if _is_sqlite
                    else col_ddl
                )
                col_ddl_adapted = (
                    col_ddl_adapted.replace("DOUBLE PRECISION", "REAL")
                    if _is_sqlite
                    else col_ddl_adapted
                )
                db.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {col_name} {col_ddl_adapted}"))
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
            logger.warning(f"MIGRACIÓN {tabla}.{col_name}: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_2}


#: Lo que `_arranque_la_base_y_los_primeros_campos` le devuelve a `lifespan`.
_SALIDAS_DE_ARRANQUE_1 = (
    "_TS_TIPO",
    "_is_sqlite",
    "_tiene_columna",
    "_tiene_tabla",
    "cfg",
    "db",
    "text",
)


async def _arranque_la_base_y_los_primeros_campos() -> dict:
    """El arranque, 1 de 10: la base, el inspector y los primeros campos que le faltan.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `lifespan`, con sus comentarios y en el
    mismo orden: el aviso de inicio, la revisión de la configuración de seguridad, la conexión a
    la base con sus reintentos (cediendo el turno), la sesión, el inspector con sus dos ayudas
    (`_tiene_columna` y `_tiene_tabla`), el tipo de fecha según el motor y los primeros campos
    que se agregan.

    Devuelve, con los mismos nombres, lo que `lifespan` lee después.
    """
    logger.info("=== INICIANDO APLICACIÓN ===")
    check_security_config()

    # Conexión inicial DB con retry — Render Free Postgres a veces tiene
    # SSL drops o pausas por inactividad. Antes el startup fallaba en
    # frío y el contenedor nunca respondía. Ahora reintentamos hasta 5
    # veces con backoff exponencial (2s, 4s, 8s, 16s, 32s = ~1 min total).
    from sqlalchemy.exc import OperationalError, DBAPIError

    _max_intentos_db = 5
    for _intento in range(1, _max_intentos_db + 1):
        try:
            Base.metadata.create_all(bind=engine)
            logger.info(f"Base de datos inicializada (intento {_intento})")
            break
        except (OperationalError, DBAPIError) as e:
            if _intento >= _max_intentos_db:
                logger.error(
                    f"DB inalcanzable tras {_max_intentos_db} intentos: {e}. "
                    "El motor va a arrancar igual; los endpoints que necesiten "
                    "DB van a devolver 503 hasta que se resuelva."
                )
                break
            espera = 2**_intento
            logger.warning(
                f"DB no disponible (intento {_intento}/{_max_intentos_db}): "
                f"{type(e).__name__}. Reintento en {espera}s."
            )
            # 09-09-2026 — ERA `_time.sleep()`, Y ESTO CORRE DENTRO DEL
            # `lifespan`, que es async. Un sleep normal no cede el turno: se
            # queda el hilo entero. Con la base caída, los cinco reintentos
            # suman 2+4+8+16 = 30 segundos en los que el servidor no puede
            # ni contestar el /health ni aceptar una conexión: parece muerto
            # cuando en realidad está esperando. `asyncio.sleep` espera igual
            # pero deja respirar al resto.
            await _asyncio.sleep(espera)

    db = SessionLocal()
    cfg = get_settings()
    from sqlalchemy import text, inspect

    # Helper dialect-agnostic para verificar si una columna existe.
    # Funciona tanto en SQLite (dev) como en PostgreSQL (prod).
    inspector = inspect(engine)

    def _tiene_columna(tabla: str, columna: str) -> bool:
        try:
            cols = [c["name"] for c in inspector.get_columns(tabla)]
            return columna in cols
        except Exception:
            return False

    def _tiene_tabla(tabla: str) -> bool:
        try:
            return inspector.has_table(tabla)
        except Exception:
            return False

    # Tipo de timestamp compatible con ambos motores
    from app.core.config import get_settings as _gs

    _cfg_local = _gs()
    _is_sqlite = _cfg_local.database_url.startswith("sqlite")
    _TS_TIPO = "TIMESTAMP" if _is_sqlite else "TIMESTAMP WITH TIME ZONE"
    _TS_DEFAULT = "CURRENT_TIMESTAMP" if _is_sqlite else "NOW()"

    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "creado_en"):
            logger.warning("MIGRACIÓN: Agregando columna 'creado_en' a tabla usuarios")
            db.execute(
                text(f"ALTER TABLE usuarios ADD COLUMN creado_en {_TS_TIPO} DEFAULT {_TS_DEFAULT}")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN creado_en: {e}")

    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "activo"):
            logger.warning("MIGRACIÓN: Agregando columna 'activo' a tabla usuarios")
            db.execute(text("ALTER TABLE usuarios ADD COLUMN activo INTEGER DEFAULT 1"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN activo: {e}")

    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "rol"):
            logger.warning("MIGRACIÓN: Agregando columna 'rol' a tabla usuarios")
            db.execute(text("ALTER TABLE usuarios ADD COLUMN rol VARCHAR(50) DEFAULT 'AUDITOR'"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN rol: {e}")

    # 08-12-2026 (Fase 4.1 de la auditoría): aquí había dos ALTER que le agregaban
    # a `usuarios` las columnas `workload` y `nota_workflow`. El modelo las quitó y
    # la migración de mayo (alembic/versions/ca03329c3e5b) las borra: el arranque
    # las volvía a poner en cada base nueva, y esa base quedaba distinta del modelo.
    # Nada las lee (la `nota_workflow` que se usa es la de `historial`). Las bases
    # que ya las tienen las conservan, vacías y sin estorbar.

    # Campo must_change_password (forzar cambio en primer login)
    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "must_change_password"):
            logger.warning("MIGRACIÓN: Agregando columna 'must_change_password' a tabla usuarios")
            db.execute(
                text(
                    "ALTER TABLE usuarios ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0"
                )
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN must_change_password: {e}")

    # Campo password_changed_at (timestamp último cambio)
    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "password_changed_at"):
            logger.warning("MIGRACIÓN: Agregando columna 'password_changed_at' a tabla usuarios")
            db.execute(text(f"ALTER TABLE usuarios ADD COLUMN password_changed_at {_TS_TIPO}"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN password_changed_at: {e}")

    # 07-12-2026 (Fase 3.3 de la auditoría): la vuelta de las sesiones de la cuenta.
    # Arranca en 0 para todas: los tokens que ya están abiertos siguen sirviendo.
    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "version_de_sesion"):
            logger.warning("MIGRACIÓN: Agregando columna 'version_de_sesion' a tabla usuarios")
            db.execute(
                text("ALTER TABLE usuarios ADD COLUMN version_de_sesion INTEGER NOT NULL DEFAULT 0")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN version_de_sesion: {e}")

    # Campo equipo (agrupación de usuarios que comparten bandeja)
    try:
        if _tiene_tabla("usuarios") and not _tiene_columna("usuarios", "equipo"):
            logger.warning("MIGRACIÓN: Agregando columna 'equipo' a tabla usuarios")
            db.execute(text("ALTER TABLE usuarios ADD COLUMN equipo VARCHAR(50)"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN equipo: {e}")

    try:
        if _tiene_tabla("historial") and not _tiene_columna("historial", "numero_radicado"):
            logger.warning("MIGRACIÓN: Agregando columna 'numero_radicado' a historial")
            db.execute(text("ALTER TABLE historial ADD COLUMN numero_radicado VARCHAR(50)"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN numero_radicado: {e}")

    # 09-09-2026 — LA CONFIANZA QUE SE VE EN PANTALLA, GUARDADA.
    # Se calculaba, se mostraba y se botaba. Con 397 glosas analizadas, la
    # pregunta del área —«¿qué modelo de IA da mejor Confianza?»— no se podía
    # contestar con datos porque el número no quedaba en ninguna parte. (La
    # columna `score`, que sí existía, es la fórmula vieja de probabilidad de
    # éxito: otra cosa.) Las glosas viejas quedan en NULL, que es la verdad:
    # de ellas no se guardó y no se puede inventar hacia atrás.
    try:
        if _tiene_tabla("historial") and not _tiene_columna("historial", "confianza_score"):
            logger.warning("MIGRACIÓN: Agregando columnas de confianza a historial")
            db.execute(text("ALTER TABLE historial ADD COLUMN confianza_score REAL"))
            db.execute(text("ALTER TABLE historial ADD COLUMN confianza_nivel VARCHAR(10)"))
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN confianza: {e}")

    try:
        if _tiene_tabla("historial") and not _tiene_columna("historial", "request_id"):
            logger.warning("MIGRACIÓN: Agregando columnas a historial")
            db.execute(text("ALTER TABLE historial ADD COLUMN request_id VARCHAR(50)"))
            db.execute(text("ALTER TABLE historial ADD COLUMN nota_workflow VARCHAR(500)"))
            db.execute(
                text("ALTER TABLE historial ADD COLUMN prioridad VARCHAR(50) DEFAULT 'NORMAL'")
            )
            db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # adorno: si falla, no pasa nada (deshacer lo que ya falló; el aviso va abajo)
        logger.warning(f"MIGRACIÓN historial: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_ARRANQUE_1}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 18-12-2026: 100 puestos para atender a la vez, no los 40 de anyio
    # (app/core/puestos.py). Con 40, cuando las conexiones a la base se acababan,
    # hasta la página de Inicio hacía fila.
    try:
        from app.core.puestos import abrir_puestos

        logger.info(f"[ARRANQUE] {abrir_puestos()} puestos para atender a la vez")
    except Exception as e:  # noqa: BLE001 — sin esto el motor igual arranca, con 40
        logger.warning(f"[ARRANQUE] No se pudieron abrir más puestos: {type(e).__name__}")

    # Fase 2b: movido tal cual a `_arranque_la_base_y_los_primeros_campos`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_1 = await _arranque_la_base_y_los_primeros_campos()
    _TS_TIPO = _arranque_1["_TS_TIPO"]
    _is_sqlite = _arranque_1["_is_sqlite"]
    _tiene_columna = _arranque_1["_tiene_columna"]
    _tiene_tabla = _arranque_1["_tiene_tabla"]
    cfg = _arranque_1["cfg"]
    db = _arranque_1["db"]
    text = _arranque_1["text"]

    # Fase 2b: movido tal cual a `_arranque_el_historial_y_adres`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_2 = _arranque_el_historial_y_adres(
        _is_sqlite=_is_sqlite,
        _tiene_columna=_tiene_columna,
        _tiene_tabla=_tiene_tabla,
        db=db,
        text=text,
    )
    # Fase 2b: movido tal cual a `_arranque_buzon_bitacora_y_plata`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_3 = _arranque_buzon_bitacora_y_plata(
        _tiene_columna=_tiene_columna,
        _tiene_tabla=_tiene_tabla,
        db=db,
        text=text,
    )

    # Fase 2b: movido tal cual a `_arranque_indices_y_preauditoria`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_4 = _arranque_indices_y_preauditoria(
        _tiene_columna=_tiene_columna,
        _tiene_tabla=_tiene_tabla,
        db=db,
        text=text,
    )

    # Fase 2b: movido tal cual a `_arranque_textos_usuarios_y_contratos`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_5 = _arranque_textos_usuarios_y_contratos(
        _TS_TIPO=_TS_TIPO,
        _is_sqlite=_is_sqlite,
        _tiene_columna=_tiene_columna,
        _tiene_tabla=_tiene_tabla,
        db=db,
        text=text,
    )

    # Fase 2b: movido tal cual a `_arranque_mesa_alembic_y_sesion_nueva`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_6 = _arranque_mesa_alembic_y_sesion_nueva(
        _TS_TIPO=_TS_TIPO,
        _tiene_columna=_tiene_columna,
        _tiene_tabla=_tiene_tabla,
        db=db,
        text=text,
    )
    _semillas_que_fallaron = _arranque_6["_semillas_que_fallaron"]
    db = _arranque_6["db"]

    try:
        # Fase 2b: movido tal cual a `_arranque_contratos_y_usuarios`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _arranque_7 = _arranque_contratos_y_usuarios(
            cfg=cfg,
            db=db,
        )

        # Fase 2b: movido tal cual a `_arranque_plantillas_y_banco_hus`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _arranque_8 = _arranque_plantillas_y_banco_hus(
            _semillas_que_fallaron=_semillas_que_fallaron,
            db=db,
        )
        if _arranque_8["_json"] is not _NO_EXISTE:
            _json = _arranque_8["_json"]

        # Fase 2b: movido tal cual a `_arranque_clausulas_y_cierre_de_semillas`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _arranque_9 = _arranque_clausulas_y_cierre_de_semillas(
            _semillas_que_fallaron=_semillas_que_fallaron,
            db=db,
            _json=locals().get("_json", _NO_EXISTE),
        )
    except Exception as e:
        logger.error(f"Error inicializando BD: {e}")
        db.rollback()
    finally:
        db.close()

    try:
        _ant = os.getenv("ANTHROPIC_API_KEY", "")
        _gem = os.getenv("GEMINI_API_KEY", "")
        _grq = os.getenv("GROQ_API_KEY", "")
        _prim = os.getenv("PRIMARY_AI", "groq")
        # 09-09-2026: antes se logueaban los 10 primeros caracteres de cada
        # clave. No alcanzan para usarla, pero sí dicen de qué proveedor y de
        # qué tipo es, y le ahorran la mitad del trabajo a quien tenga una
        # copia parcial. Lo único que hace falta saber acá es si está.
        logger.info(
            f"[IA-PROVIDERS] primary={_prim} (dictamen: groq+anthropic) | "
            f"groq={clave_para_log(_grq)} | "
            f"anthropic={clave_para_log(_ant)} | "
            f"gemini(solo OCR)={clave_para_log(_gem)}"
        )
    except Exception as _e_diag:
        logger.warning(f"[IA-PROVIDERS] no se pudo loguear estado: {_e_diag}")

    # ¿Quedó otro motor vivo del arranque anterior? (04-08-2026)
    # En Windows el uvicorn nuevo puede convivir con el viejo sobre el mismo
    # puerto: las peticiones caen en cualquiera de los dos y el viejo
    # responde con la clave y el código anteriores. Se avisa UNA vez por
    # proceso, aquí, que es el momento en que todavía se puede cerrar el
    # sobrante antes de trabajar.
    global _MOTOR_YA_CHEQUEADO
    if not _MOTOR_YA_CHEQUEADO:
        _MOTOR_YA_CHEQUEADO = True
        try:
            from app.services.motor_proceso import estado_motor

            _est = estado_motor()
            if _est["estado"] == "ok":
                logger.info(f"[MOTOR] {_est['mensaje']}")
            elif _est["estado"] == "error":
                # Dos en el MISMO puerto: eso sí es un problema.
                logger.warning(f"[MOTOR-DUPLICADO] {_est['mensaje']}")
            else:
                # Puertos distintos: normal en el PC del hospital (el 8080
                # sirve la página por internet). Etiqueta aparte para que el
                # bot no mande a cerrar nada — la etiqueta anterior lo metía
                # en un bucle de «cerrá y volvé a intentar» que nunca
                # terminaba, porque el vigilante revive el otro motor.
                logger.warning(f"[MOTORES] {_est['mensaje']}")
        except Exception as _e_motor:
            logger.warning(f"[MOTOR] no se pudo inspeccionar el proceso: {_e_motor}")

    # Fase 2b: movido tal cual a `_arranque_programadores_y_vigias`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _arranque_10 = _arranque_programadores_y_vigias()

    yield

    try:
        from app.services import vigia_del_bucle as _vigia

        _vigia.detener()
    except Exception:
        pass  # adorno: si falla, no pasa nada (apagar al cerrar el motor)

    # F8: lo contado desde la última escritura se guarda antes de cerrar.
    try:
        from app.services import uso_rutas as _uso_rutas

        _uso_rutas.detener()
    except Exception as _e:
        logger.warning(f"No se pudo guardar el uso de las rutas al cerrar: {_e}")

    # Shutdown: detener schedulers limpiamente
    try:
        from app.services.ia_auditora_proactiva import detener_scheduler

        detener_scheduler()
    except Exception:
        pass  # adorno: si falla, no pasa nada (apagar al cerrar el motor)
    try:
        from app.services.digest_scheduler import detener_scheduler as detener_digest_scheduler

        detener_digest_scheduler()
    except Exception:
        pass  # adorno: si falla, no pasa nada (apagar al cerrar el motor)
    try:
        from app.services.mantenimiento_scheduler import detener_scheduler as detener_mant

        detener_mant()
    except Exception:
        pass  # adorno: si falla, no pasa nada (apagar al cerrar el motor)
    try:
        from app.services.soportes_reindex_scheduler import detener_scheduler as detener_soportes

        detener_soportes()
    except Exception:
        pass  # adorno: si falla, no pasa nada (apagar al cerrar el motor)
    logger.info("=== APLICACIÓN CERRADA ===")
