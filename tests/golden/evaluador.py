"""Evaluador del golden set — corre los detectores y sanitizers DETERMINISTAS
del motor sobre casos reales y verifica criterios objetivos de calidad.

NO llama al LLM (caro, no determinista, requiere API key). Mide exactamente
el pipeline determinista donde estuvieron las 20 rondas de bugs:
  - Detección de EPS efectiva (dropdown vs texto)
  - Detección de sub-conceptos (concepto×concepto)
  - Detección de complejidad (escalación a Claude)
  - Detección de sanciones ilegales
  - Detección de contrato y cláusulas citadas
  - Sanitizers que limpian dictámenes con bugs conocidos

Uso programático:
    from tests.golden.evaluador import evaluar_todo
    reporte = evaluar_todo()
    assert reporte["fallidos"] == 0
"""

from __future__ import annotations

import json
import re
import os

_CASOS_PATH = os.path.join(os.path.dirname(__file__), "casos_glosas.json")


def cargar_casos() -> dict:
    with open(_CASOS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _evaluar_caso_glosa(caso: dict) -> list[dict]:
    """Corre los detectores sobre una glosa y verifica sus criterios.
    Devuelve lista de {criterio, ok, detalle}.
    """
    from app.services.cups_soat_service import homologar_cups_a_soat  # noqa: F401
    from app.services.glosa_ia_prompts import resolver_eps_efectiva
    from app.services.glosa_service import (
        _RE_SANCION_EPS_MENCIONADA,
        _auditar_clausulas_citadas_en_glosa,
        _detectar_contrato_citado_en_glosa,
    )
    from app.services.routing_complejidad import detectar_complejidad_critica
    from app.services.subconceptos_glosa import detectar_subconceptos

    glosa = caso["glosa"]
    crit = caso.get("criterios", {})
    res: list[dict] = []

    def _check(nombre: str, ok: bool, detalle: str = "") -> None:
        res.append({"criterio": nombre, "ok": bool(ok), "detalle": detalle})

    # EPS efectiva
    if "eps_efectiva_contiene" in crit:
        eps_ef, corregida, _ = resolver_eps_efectiva(caso.get("eps_dropdown", ""), glosa)
        _check(
            "eps_efectiva_contiene",
            crit["eps_efectiva_contiene"].upper() in eps_ef.upper(),
            f"esperado≈{crit['eps_efectiva_contiene']} obtenido={eps_ef}",
        )
        if "eps_fue_corregida" in crit:
            _check(
                "eps_fue_corregida",
                corregida == crit["eps_fue_corregida"],
                f"corregida={corregida}",
            )

    # Sub-conceptos
    subs = detectar_subconceptos(glosa)
    if "min_subconceptos" in crit:
        _check(
            "min_subconceptos",
            len(subs) >= crit["min_subconceptos"],
            f"esperado>={crit['min_subconceptos']} obtenido={len(subs)}",
        )
    if "max_subconceptos" in crit:
        _check(
            "max_subconceptos",
            len(subs) <= crit["max_subconceptos"],
            f"esperado<={crit['max_subconceptos']} obtenido={len(subs)}",
        )

    # Sanción ilegal
    if "detecta_sancion_ilegal" in crit:
        tiene = bool(_RE_SANCION_EPS_MENCIONADA.search(glosa))
        _check(
            "detecta_sancion_ilegal",
            tiene == crit["detecta_sancion_ilegal"],
            f"esperado={crit['detecta_sancion_ilegal']} obtenido={tiene}",
        )

    # Contrato citado
    if "contrato_citado" in crit:
        cod = _detectar_contrato_citado_en_glosa(glosa)
        _check(
            "contrato_citado",
            cod == crit["contrato_citado"],
            f"esperado={crit['contrato_citado']} obtenido={cod}",
        )

    # Cláusulas citadas
    if "clausulas_citadas" in crit:
        # Dictamen dummy NO vacío que no menciona cláusulas → las citadas en
        # la glosa quedan "evadidas" = exactamente las detectadas. (Con
        # dictamen vacío la función retorna temprano sin evaluar.)
        _ok, evadidas = _auditar_clausulas_citadas_en_glosa(
            "dictamen de prueba sin mencion de clausulas", glosa
        )
        detectadas = sorted(evadidas)
        esperadas = sorted(crit["clausulas_citadas"])
        _check(
            "clausulas_citadas",
            all(c in detectadas for c in esperadas),
            f"esperadas={esperadas} detectadas={detectadas}",
        )

    # Complejidad (escalación a Claude)
    if "es_complejo" in crit:
        try:
            valor = int(caso.get("valor_objetado") or 0)
        except (TypeError, ValueError):
            valor = 0
        comp = detectar_complejidad_critica(
            valor=valor,
            num_codigos=len(subs),
            texto_glosa=glosa,
        )
        _check(
            "es_complejo",
            comp.es_complejo == crit["es_complejo"],
            f"esperado={crit['es_complejo']} obtenido={comp.es_complejo} motivos={comp.motivos}",
        )
        if "complejidad_motivo_contiene" in crit:
            motivos_txt = " ".join(comp.motivos).upper()
            _check(
                "complejidad_motivo_contiene",
                crit["complejidad_motivo_contiene"].upper() in motivos_txt,
                f"esperado≈{crit['complejidad_motivo_contiene']} motivos={comp.motivos}",
            )

    # ── Detectores nacidos de las tandas de prueba del 05 y 06-08-2026 ──
    # Cada uno salió de un dictamen real que Yesid pegó al chat. Tenerlos
    # acá convierte su ronda manual en una prueba que corre sola en CI.
    if "glosa_mayor_que_facturado" in crit:
        # Se llama a LA REGLA del motor, no a una copia del umbral: si
        # alguien cambia el margen o invierte la comparación, este caso se
        # pone rojo. Con el umbral repetido acá se quedaba en verde.
        from app.services.glosa_service import _excede_lo_facturado, _facturado_y_objetado

        fact, obj = _facturado_y_objetado(glosa)
        excede = _excede_lo_facturado(fact, obj)
        _check(
            "glosa_mayor_que_facturado",
            excede == crit["glosa_mayor_que_facturado"],
            f"facturado={fact} objetado={obj}",
        )

    if "doble_glosa_mismo_item" in crit:
        from app.services.glosa_service import _doble_glosa_sobre_el_mismo_item

        v = _doble_glosa_sobre_el_mismo_item(glosa)
        _check("doble_glosa_mismo_item", v == crit["doble_glosa_mismo_item"], f"obtenido={v}")

    if "glosa_anterior_a_la_factura" in crit:
        from app.services.glosa_service import _glosa_anterior_a_la_factura

        r = _glosa_anterior_a_la_factura(glosa)
        _check(
            "glosa_anterior_a_la_factura",
            bool(r) == crit["glosa_anterior_a_la_factura"],
            f"fechas={r}",
        )

    if "glosa_contradictoria" in crit:
        from app.services.glosa_service import _contradiccion_no_prestado_vs_tarifa

        v = _contradiccion_no_prestado_vs_tarifa(glosa)
        _check("glosa_contradictoria", v == crit["glosa_contradictoria"], f"obtenido={v}")

    if "es_de_pertinencia" in crit:
        from app.services.glosa_service import _glosa_es_de_pertinencia

        v = _glosa_es_de_pertinencia(glosa)
        _check("es_de_pertinencia", v == crit["es_de_pertinencia"], f"obtenido={v}")

    if "cups_extraido" in crit:
        from app.utils.parsers_glosa import _extraer_cups_servicio

        cups, _serv = _extraer_cups_servicio(glosa)
        _check(
            "cups_extraido",
            cups == crit["cups_extraido"],
            f"esperado={crit['cups_extraido']!r} obtenido={cups!r}",
        )

    # Defensa clínica (tecnología cara → literatura nivel 1A)
    if "defensa_clinica_titulo_contiene" in crit:
        from app.services.defensa_clinica import detectar_defensa_clinica

        d = detectar_defensa_clinica(glosa)
        titulo = d["titulo"] if d else ""
        _check(
            "defensa_clinica_titulo_contiene",
            crit["defensa_clinica_titulo_contiene"].lower() in titulo.lower(),
            f"esperado≈{crit['defensa_clinica_titulo_contiene']} obtenido={titulo}",
        )

    return res


def _evaluar_dictamen_con_bugs(caso: dict) -> list[dict]:
    """Aplica el sanitizer indicado a un dictamen sucio y verifica que
    limpie el bug (no_debe_contener) y conserve lo bueno (debe_contener).
    """
    from app.services.glosa_service import (
        _neutralizar_alucinaciones_prompt,
        _neutralizar_clausulas_sin_respaldo,
        _neutralizar_periodo_inventado,
        _quitar_signos_vacios,
        _rechazar_sancion_eps_ilegal,
        _reescribir_negacion_contrato,
    )

    sucio = caso["dictamen_sucio"]
    aplicar = caso["aplicar"]
    glosa_ctx = caso.get("glosa_contexto", "")
    eps_ctx = caso.get("eps", "")

    if aplicar == "neutralizar_alucinaciones_prompt":
        limpio = _neutralizar_alucinaciones_prompt(sucio)
    elif aplicar == "reescribir_negacion_contrato":
        limpio = _reescribir_negacion_contrato(sucio, texto_glosa=glosa_ctx)
    elif aplicar == "rechazar_sancion_eps_ilegal":
        limpio = _rechazar_sancion_eps_ilegal(sucio, texto_glosa=glosa_ctx)
    # ── Redes nacidas de las tandas del 05 y 06-08-2026 ──
    elif aplicar == "neutralizar_clausulas_sin_respaldo":
        # Esta red consulta la tabla de cláusulas. Sin aislarla, el caso
        # dependería de qué haya en la base del momento: en CI arranca
        # vacía —así que la rama "cláusula respaldada se conserva" nunca se
        # ejercitaba— y en el PC del hospital, con las 26 sembradas,
        # cualquier número que contuviera "4.2" volvía rojo el caso sin que
        # nadie tocara código. El caso declara qué hay cargado.
        import app.services.glosa_service as _gs

        cargadas = set(caso.get("clausulas_cargadas") or [])
        _original = _gs._clausulas_cargadas
        _gs._clausulas_cargadas = lambda eps="": cargadas
        try:
            limpio = _neutralizar_clausulas_sin_respaldo(sucio, eps_ctx, texto_glosa=glosa_ctx)
        finally:
            _gs._clausulas_cargadas = _original
    elif aplicar == "neutralizar_periodo_inventado":
        limpio = _neutralizar_periodo_inventado(sucio, glosa_ctx)
    elif aplicar == "quitar_signos_vacios":
        limpio = _quitar_signos_vacios(sucio)
    else:
        return [{"criterio": "aplicar_desconocido", "ok": False, "detalle": aplicar}]

    res: list[dict] = []
    limpio_low = limpio.lower()
    for frag in caso.get("no_debe_contener", []):
        res.append(
            {
                "criterio": f"no_contiene:{frag[:30]}",
                "ok": frag.lower() not in limpio_low,
                "detalle": f"resultado={limpio[:120]}",
            }
        )
    for frag in caso.get("debe_contener", []):
        res.append(
            {
                "criterio": f"contiene:{frag[:30]}",
                "ok": frag.lower() in limpio_low,
                "detalle": f"resultado={limpio[:120]}",
            }
        )
    alguno = caso.get("debe_contener_alguno", [])
    if alguno:
        res.append(
            {
                "criterio": "contiene_alguno",
                "ok": any(f.lower() in limpio_low for f in alguno),
                "detalle": f"resultado={limpio[:120]}",
            }
        )
    return res


# ─── LOS PAPELES REALES (21-09-2026, Fase 0) ──────────────────────────────
#
# Cada uno de estos es un escrito que el motor produjo DE VERDAD para una
# factura DE VERDAD, capturado del PDF con `tools/grabar_caso_real.py`. No son
# ejemplos inventados: son lo que la entidad habría leído.
#
# Las invariantes de abajo no salieron de un manual. Cada una es un defecto que
# ya nos costó encontrar leyendo un PDF con los ojos, y que a partir de ahora
# se comprueba solo, gratis y en segundos, sobre todos los papeles guardados:
#
#   · los recuadros de trabajo filtrándose al documento que se radica (21-09)
#   · la frase partida a la mitad, «REQUERIDO.OS MEDICU…» (17-09)
#   · «LA PRESENTE RESPUESTA ES DEFINITIVA», que sólo delata (17-09)
#   · la ficha técnica impresa encima del escrito (17-09)
#   · el escrito que reclama $0.00 por una causal «N/A» (21-09)
#
# Un caso puede declarar `defectos_conocidos`: es el papel malo guardado A
# PROPÓSITO, como evidencia de lo que el motor NO debe volver a producir. Esa
# invariante no se le exige a él —ya sabemos que la incumple— pero sí a todos
# los demás.
_RECUADROS_INTERNOS = (
    "tarifa pactada encontrada",
    "conceptos de la glosa sin responder",
    "cláusulas del contrato sin responder",
    "defensa clínica débil",
    "entidad pagadora corregida",
    "recomendación:",
    "no se leyó de la factura",
)
# Un punto pegado a 1-3 mayúsculas es el rabo de una palabra partida… salvo
# cuando es la extensión de un archivo («FEV_900006037_HUS549506.PDF») o una
# abreviatura normal. Lo enseñaron los papeles reales: la primera versión de
# esta invariante marcó como frase partida el nombre de un soporte.
_NO_ES_RABO = frozenset(
    "PDF XML ZIP DOC XLS CSV JPG PNG TXT COM GOV ORG NET EDU "
    "A E O U Y I II III IV V VI VII VIII IX X EL LA LO DE EN SE ES SI NO AL "
    "SU UN LOS LAS DEL CON POR QUE SUS ESE ESA UNA HUS EPS IPS UCI PBS CUP "
    "ART NUM INC LIT PAR CAP PAG SAS NIT IVA RES DEC LEY".split()
)
_RABO_CANDIDATO = re.compile(r"\.([A-ZÁÉÍÓÚÑ]{1,3})(?=\s)")


def _frase_partida(texto: str):
    """La primera frase que quedó empezando con el rabo de una palabra."""
    for m in _RABO_CANDIDATO.finditer(texto):
        if m.group(1).upper() not in _NO_ES_RABO:
            return m
    return None


_EMOJIS_DE_RECUADRO = ("⚠", "📋", "💡", "✅", "🛡", "❗")


#: Los códigos de respuesta de un papel que acepta plata: RE9801 (parcial) y RE9701
#: (toda). Solo los puede llevar la respuesta de la médica en una CL (MG-25, MG-26).
_CODIGOS_QUE_ACEPTAN = {"RE9701", "RE9801"}


def _evaluar_papel_real(caso: dict) -> list[dict]:
    """Las invariantes del papel que se radica, sobre un escrito real."""
    texto = caso.get("texto") or ""
    conocidos = set(caso.get("defectos_conocidos") or [])
    res: list[dict] = []

    def _check(nombre: str, ok: bool, detalle: str = "") -> None:
        if nombre in conocidos:
            res.append(
                {
                    "criterio": f"{nombre}__defecto_conocido",
                    "ok": True,
                    "detalle": "guardado a propósito como evidencia",
                }
            )
            return
        res.append({"criterio": nombre, "ok": ok, "detalle": detalle})

    bajo = texto.lower()
    filtrados = [m for m in _RECUADROS_INTERNOS if m in bajo]
    _check(
        "sin_recuadros_internos",
        not filtrados,
        f"el papel lleva nuestro trabajo interno: {filtrados}",
    )

    rabo = _frase_partida(texto)
    _check(
        "sin_media_palabra_pegada",
        rabo is None,
        f"frase partida: «{texto[max(0, rabo.start() - 40) : rabo.start() + 40]}»" if rabo else "",
    )

    _check(
        "sin_respuesta_definitiva",
        "RESPUESTA ES DEFINITIVA" not in texto.upper(),
        "el escrito se declara definitivo — sólo delata que lo armó una máquina",
    )

    sobran = [e for e in _EMOJIS_DE_RECUADRO if e in texto]
    _check("sin_emojis_de_recuadro", not sobran, f"quedaron emojis de pantalla: {sobran}")

    _check(
        "sin_encabezados_del_navegador",
        "about:blank" not in bajo,
        "el papel trae impresa la barra del navegador",
    )

    # 01-12-2026 (HUS0000577180, CL0701). Desde el motor no se acepta nada (MG-25),
    # pero en una glosa de pertinencia va la respuesta de la médica tal cual, también
    # cuando acepta (MG-26): ese papel lleva RE9801 o RE9701, arranca con «ESE HUS
    # ACEPTA» y no pide el levantamiento. No es un defecto. Lo que sí lo es: que acepte
    # en una glosa que no es de pertinencia.
    cod = (caso.get("codigo_glosa") or "").strip().upper()
    acepta = (caso.get("codigo_respuesta") or "").strip().upper() in _CODIGOS_QUE_ACEPTAN
    _check(
        "trae_la_argumentacion",
        ("ESE HUS ACEPTA" if acepta else "ESE HUS NO ACEPTA") in texto.upper(),
        "no se encuentra el arranque del escrito",
    )

    if acepta:
        _check(
            "acepta_solo_en_pertinencia",
            cod.startswith("CL"),
            f"el papel acepta plata en una glosa {cod or 'sin código'}, que no es de "
            "pertinencia: desde el motor no se acepta nada (MG-25)",
        )
    else:
        # 21-09-2026 — un escrito que no pide nada. El concepto 1 de la 549506
        # cierra con «SE REAFIRMA QUE LA COBERTURA ES INTEGRAL» y nunca solicita el
        # levantamiento. La entidad no tiene qué conceder: puede archivarlo.
        _check(
            "pide_el_levantamiento",
            "LEVANTAMIENTO" in texto.upper() or "SE SOLICITA" in texto.upper(),
            "el escrito no pide nada — la entidad no tiene qué conceder",
        )

    _check(
        "nombra_la_causal",
        bool(cod) and cod not in {"N/A", "NA", "—"},
        f"el papel no dice por qué causal responde (salió «{cod or 'vacío'}»)",
    )

    val = re.sub(r"[^0-9]", "", caso.get("valor_objetado") or "")
    _check(
        "reclama_una_plata",
        bool(val) and int(val) > 0,
        f"reclama {caso.get('valor_objetado') or 'nada'} — la entidad lo desestima sin leerlo",
    )

    eps = (caso.get("eps") or "").strip().upper()
    _check(
        "identifica_a_la_entidad",
        bool(eps) and "SIN IDENTIFICAR" not in eps,
        f"no se sabe a quién se radica (salió «{eps or 'vacío'}»)",
    )

    return res


def evaluar_todo() -> dict:
    """Corre TODOS los casos y devuelve un reporte agregado.

    Returns:
        {
          "total_criterios": int,
          "aprobados": int,
          "fallidos": int,
          "detalle_por_caso": {caso_id: [{criterio, ok, detalle}, ...]},
          "fallos": [{caso, criterio, detalle}, ...],
        }
    """
    data = cargar_casos()
    detalle: dict[str, list] = {}
    fallos: list[dict] = []
    total = aprobados = 0

    for caso in data.get("casos_glosa", []):
        res = _evaluar_caso_glosa(caso)
        detalle[caso["id"]] = res
        for r in res:
            total += 1
            if r["ok"]:
                aprobados += 1
            else:
                fallos.append({"caso": caso["id"], **r})

    for caso in data.get("papeles_reales", []):
        res = _evaluar_papel_real(caso)
        detalle[caso["id"]] = res
        for r in res:
            total += 1
            if r["ok"]:
                aprobados += 1
            else:
                fallos.append({"caso": caso["id"], **r})

    for caso in data.get("dictamenes_con_bugs", []):
        res = _evaluar_dictamen_con_bugs(caso)
        detalle[caso["id"]] = res
        for r in res:
            total += 1
            if r["ok"]:
                aprobados += 1
            else:
                fallos.append({"caso": caso["id"], **r})

    return {
        "total_criterios": total,
        "aprobados": aprobados,
        "fallidos": total - aprobados,
        "detalle_por_caso": detalle,
        "fallos": fallos,
    }
