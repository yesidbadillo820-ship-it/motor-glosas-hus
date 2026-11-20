"""Las salidas del bot: la consola, el texto para la IA y la lectura por reglas.

La lectura por reglas es la que sale cuando no hay IA (sin clave, sin red o
con ``--sin-ia``). Dice lo mismo que la de la IA, con frases armadas a partir
de los números: menos fluida, igual de cierta.
"""

from __future__ import annotations

from collections.abc import Sequence

from . import conocimiento


def numero(x: float | int | None, decimales: int = 2) -> str:
    """Formato colombiano: punto para los miles y coma para los decimales."""
    if x is None:
        return "sin dato"
    texto = f"{x:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def signo(x: float | None, decimales: int = 2, unidad: str = " %") -> str:
    if x is None:
        return "sin dato"
    return f"{'+' if x > 0 else ''}{numero(x, decimales)}{unidad}"


def fecha(iso: str | None) -> str:
    if not iso:
        return "sin fecha"
    anio, mes, dia = iso[:10].split("-")
    return f"{dia}-{mes}-{anio}"


MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


def mes_texto(iso: str) -> str:
    """«2026-02» o «2026-02-01» → «febrero de 2026»."""
    anio, mes = iso[:7].split("-")
    return f"{MESES[int(mes) - 1]} de {anio}"


_TIPOGRAFIA = str.maketrans(
    {"\u202f": " ", "\u2009": " ", "\u00a0": " ", "\u2010": "-", "\u2011": "-", "\u2012": "-"}
)


def para_consola(texto: str) -> str:
    """El texto de la IA para la consola: sin los ** de negrita y sin espacios ni guiones raros.

    La IA marca títulos con **negrita** (la consola mostraba los asteriscos) y
    escribe «3 685,50» con un espacio angosto que algunas consolas de Windows no
    saben mostrar.
    """
    return texto.replace("**", "").translate(_TIPOGRAFIA)


# -------------------------------------------------------------- para la IA
def datos_para_ia(foto: dict, medicion: dict | None = None) -> str:
    """Los números que la IA puede usar, uno por línea. Lo que no está aquí no existe."""
    p, t, m = foto["precio"], foto["tecnico"], foto["maximo"]
    c = p["cambios"]
    lineas = [
        f"Fuente del precio: {foto['origen_oro']}. Calculado el {fecha(foto['generado'])}.",
        f"Precio del oro al cierre del {fecha(p['fecha'])}: {numero(p['cierre'])} USD por onza.",
    ]
    if p.get("en_curso"):
        lineas.append(
            f"Sesión en curso del {fecha(p['en_curso']['fecha'])} (sin cerrar): "
            f"{numero(p['en_curso']['precio'])} USD."
        )
    lineas += [
        f"Cambio del oro: en el día {signo(c['dia'])}; en la semana {signo(c['semana'])}; en el mes "
        f"{signo(c['mes'])}; en el trimestre {signo(c['trimestre'])}; en un año {signo(c['anio'])}; "
        f"en lo que va del año {signo(c['en_el_anio'])}.",
        f"Máximo histórico en estos datos: {numero(m['maximo'])} USD el {fecha(m['fecha_maximo'])}; "
        f"cierre más alto {numero(m['cierre_maximo'])} el {fecha(m['fecha_cierre_maximo'])}; hoy está "
        f"{signo(m['caida_desde_cierre_maximo_pct'])} por debajo de ese cierre.",
        f"Volatilidad anualizada: {numero(p['volatilidad_anual_21'], 1)} % (último mes) y "
        f"{numero(p['volatilidad_anual_252'], 1)} % (último año).",
        f"Medias exponenciales: 20 días {numero(t['ema']['20'])}; 50 días {numero(t['ema']['50'])}; "
        f"190 días {numero(t['ema']['190'])}; 200 días {numero(t['ema']['200'])}. Tendencia: "
        f"{t['tendencia']}. {t['tendencia_texto']}",
        f"RSI de 14 días: {numero(t['rsi14'], 1)}. ATR de 14 días: {numero(t['atr14'])} USD "
        f"({numero(t['atr14_pct'])} % del precio). MACD {numero(t['macd'])}, señal "
        f"{numero(t['macd_senal'])}.",
        f"Techo y piso de las últimas 20 sesiones: {numero(t['techo20'])} y {numero(t['piso20'])}; "
        f"de las últimas 55: {numero(t['techo55'])} y {numero(t['piso55'])}.",
    ]
    for f in foto["factores"]:
        lineas.append(
            f"Factor «{f['nombre']}» ({f['grupo']}, {f['fuente']}, dato del {fecha(f['fecha'])}): {f['lectura']}"
        )
    b = foto["balance"]
    lineas.append(
        "Según la regla de las guías, este mes empujaron a favor del oro: "
        f"{', '.join(b['a_favor']) or 'ninguno'}; en contra: {', '.join(b['en_contra']) or 'ninguno'}."
    )
    pos = foto.get("posicionamiento")
    if pos:
        lineas.append(
            f"Fondos especulativos (CFTC, semana del {fecha(pos['fecha'])}): {numero(pos['fondos_largos'], 0)} "
            f"contratos comprados y {numero(pos['fondos_cortos'], 0)} vendidos; neto "
            f"{numero(pos['fondos_neto'], 0)} ({numero(pos['fondos_neto_pct_interes'], 1)} % del interés "
            f"abierto), percentil {numero(pos['percentil_3_anios'], 0)} de los últimos 3 años. Cambio del "
            f"neto en 4 semanas: {numero(pos['cambio_neto_4_semanas'], 0)}; en 13 semanas: "
            f"{numero(pos['cambio_neto_13_semanas'], 0)}."
        )
    real = foto.get("precio_real")
    if real:
        lineas.append(
            f"Precio real (en dólares de hoy, con el IPC de {mes_texto(real['ipc_usado'])}): "
            f"{numero(real['precio_real_hoy'])}; percentil {numero(real['percentil_desde_2000'], 1)} desde "
            f"el año 2000; el más alto fue {numero(real['maximo_real'])} en {mes_texto(real['mes_maximo_real'])}."
        )
    r = foto["riesgo"]
    mov = r["movimientos"]
    uno = next((u for u in mov["umbrales"] if u["pct"] == 1.0), None)
    if uno:
        lineas.append(
            f"Desde {fecha(mov['desde'])}, el oro se movió 1 % o más de un cierre a otro en el "
            f"{numero(uno['pct_dias_cierre'], 1)} % de las sesiones ({numero(uno['dias_cierre'], 0)} de "
            f"{numero(mov['sesiones'], 0)}). Peor día: {signo(mov['peor_dia']['pct'])} el "
            f"{fecha(mov['peor_dia']['fecha'])}."
        )
    for a in r["apalancamiento"]:
        lineas.append(
            f"Con apalancamiento 1:{a['apalancamiento']} y todo el capital de margen, un "
            f"{numero(a['movimiento_que_borra_pct'])} % en contra borra la cuenta; pasó al cierre en "
            f"{numero(a['dias_que_lo_borraron_al_cierre'], 0)} sesiones y dentro del día en "
            f"{numero(a['dias_que_lo_borraron_dentro_del_dia'], 0)}."
        )
    if r.get("stop_atr"):
        s = r["stop_atr"]
        lineas.append(
            f"Un stop de 1,5 ATR hoy queda a {numero(s['stop_usd'])} USD ({numero(s['stop_pct'])} % del precio)."
        )
    for v in foto.get("velas", []):
        lineas.append(
            f"Vela del {fecha(v['fecha'])}: {v['patron']} ({v['sentido']}; el libro le pone fiabilidad "
            f"{v['fiabilidad_del_libro']}, sin medir)."
        )
    lineas += lineas_de_entradas(foto.get("entradas"))
    if medicion:
        lineas += lineas_de_medicion(medicion)
    return "\n".join(f"- {linea}" for linea in lineas)


def _plural(lado: str) -> str:
    return "compras" if lado == "compra" else "ventas"


def texto_niveles(n: dict) -> str:
    """Los niveles de una posible entrada, en una frase."""
    objetivos = " y ".join(
        f"{numero(o['precio'])} ({numero(o['veces'], 0)} veces el riesgo)" for o in n["objetivos"]
    )
    return (
        f"{'Si se diera hoy, con' if n['hipotetico'] else 'Con'} referencia en el cierre "
        f"({numero(n['entrada'])}): stop {numero(n['stop'])}, objetivo {objetivos}. Riesgo "
        f"{numero(n['riesgo_onza'])} USD por onza, que es lo que arriesga el lote mínimo (0,01); "
        f"para que eso sea el 1 % de la cuenta, hace falta una de {numero(n['capital_para_1pct'], 0)} USD."
    )


def texto_historia(h: dict, lado: str) -> str:
    """Cuánto ha funcionado la regla de ese lado, contra entrar cualquier día con la misma salida."""
    cabeza = (
        f"Sus {_plural(lado)} en la historia (desde el {fecha(h['desde'])}, objetivo a "
        f"{numero(h['veces'], 0)} veces el riesgo)"
    )
    if not h["casos"]:
        return f"{cabeza}: ninguna."
    texto = (
        f"{cabeza}: {h['casos']} casos; tocaron primero el objetivo el "
        f"{numero(h['objetivo_primero'], 1)} % de las veces (entrando cualquier día con la misma "
        f"salida, el {numero(h['base_objetivo_primero'], 1)} %); resultado medio "
        f"{signo(h['media'])} por operación (cualquier día, {signo(h['base_media'])})."
    )
    if h.get("pocos"):
        texto += " Son muy pocos casos para sacar conclusiones: hacen falta 30."
    return texto


def texto_dias_como_hoy(d: dict) -> str:
    partes = [
        f"a {h['sesiones']} sesiones, {signo(h['media'])} (margen {signo(h['bajo'])} a "
        f"{signo(h['alto'])}; subió el {numero(h['sube_pct'], 1)} % de las veces) contra "
        f"{signo(h['base_media'])} de un día cualquiera ({numero(h['base_sube_pct'], 1)} %)"
        for h in d["horizontes"]
    ]
    veredictos = sorted({h["veredicto"] for h in d["horizontes"]})
    return (
        f"Días como hoy ({d['descripcion']}) desde el {fecha(d['desde'])}: {d['dias']} días en "
        f"{d['episodios']} episodios. Después, en promedio: "
        + "; ".join(partes)
        + ". Veredicto: "
        + " / ".join(veredictos)
        + "."
    )


def lineas_de_entradas(entradas: dict | None) -> list[str]:
    """Las posibles entradas del día para la IA: la regla, lo que le falta, los niveles y la historia."""
    if not entradas:
        return []
    salida = [
        f"Posibles entradas con los precios del {fecha(entradas['fecha'])} (lo que dirían las "
        "reglas de las guías; no son recomendaciones). " + (entradas.get("veredicto") or "")
    ]
    for p in entradas["planes"]:
        cabeza = f"Regla «{p['nombre']}» ({p['guia']}, ficha {', '.join(p['fichas'])})"
        if not p["lado"]:
            salida.append(f"{cabeza}: hoy no busca entradas, porque {p['por_que']}.")
            continue
        if p["se_da_hoy"]:
            linea = f"{cabeza}, del lado de la {p['lado']}: SE CUMPLE HOY."
        else:
            linea = (
                f"{cabeza}, del lado de la {p['lado']} ({p['por_que']}): NO se cumple hoy; le falta "
                + "; ".join(p["falta"])
                + "."
            )
        if p["niveles"]:
            linea += " " + texto_niveles(p["niveles"])
        elif not p["se_da_hoy"]:
            linea += (
                " Su stop va más allá de la vela del día de la señal: sin señal no hay niveles."
            )
        for h in p["historia"]:
            linea += " " + texto_historia(h, p["lado"])
        salida.append(linea)
    if entradas.get("dias_como_hoy"):
        salida.append(texto_dias_como_hoy(entradas["dias_como_hoy"]))
    return salida


def lineas_de_medicion(medicion: dict) -> list[str]:
    salida = [
        f"Medición de estrategias desde {fecha(medicion['desde_senales'])}, con costos "
        f"(diferencial {numero(medicion['costos']['diferencial_usd'])} USD por onza, swap "
        f"{numero(medicion['costos']['swap_anual_pct'], 1)} % al año en compras):"
    ]
    for s in medicion["senales"]:
        if s.get("media") is None:
            salida.append(f"{s['nombre']}: sin casos.")
            continue
        salida.append(
            f"{s['nombre']}: {s['casos']} operaciones, {signo(s['media'])} por operación (margen "
            f"{numero(s['media_bajo'])} a {numero(s['media_alto'])}); entrar cualquier día con la misma "
            f"salida da {signo(s['base_media'])}. Veredicto: {s['veredicto']}."
        )
    cr = medicion.get("cruce") or {}
    if cr.get("rendimiento_anual") is not None:
        salida.append(
            f"{cr['nombre']}: {numero(cr['rendimiento_anual'])} % al año contra "
            f"{numero(cr['rendimiento_anual_mantener'])} % de comprar y mantener; peor caída "
            f"{numero(cr['peor_caida'], 1)} % contra {numero(cr['peor_caida_mantener'], 1)} %; "
            f"{cr['casos']} operaciones. Veredicto: {cr['veredicto']}."
        )
    ef = medicion.get("enero_febrero") or {}
    if ef.get("casos"):
        salida.append(
            f"Enero y febrero: {ef['casos']} años, {signo(ef['media'])} en promedio contra "
            f"{signo(ef['base_media'])} de un bimestre cualquiera. Veredicto: {ef['veredicto']}."
        )
    tm = medicion.get("tras_maximo") or {}
    for h in tm.get("horizontes", []):
        if h.get("casos"):
            salida.append(
                f"Después de un mes con máximo histórico, a {h['nombre']}: {signo(h['media'])} "
                f"({h['casos']} meses en {tm['episodios']} rachas) contra {signo(h['base_media'])} "
                f"normal. Veredicto: {h['veredicto']}."
            )
    rf = medicion.get("refugio") or {}
    for h in rf.get("horizontes", []):
        if h.get("casos"):
            salida.append(
                f"Días en que el S&P 500 cayó 2 % o más ({h['casos']} desde {fecha(rf['desde'])}), el oro "
                f"en {h['nombre']}: {signo(h['media'])} contra {signo(h['base_media'])} de un día "
                f"cualquiera. Veredicto: {h['veredicto']}."
            )
    return salida


def fichas_para_ia(ids: Sequence[str], con_comprobacion: bool = False) -> str:
    """Las fichas que se le pasan a la IA, sin repetir.

    Para la lectura del día van sin la comprobación: los números ya están en los
    datos, y el cupo gratis de Groq (unos 8.000 tokens por minuto) no alcanza
    para todo junto. Para una pregunta, que lleva menos fichas, sí van.
    """
    vistas, lineas = set(), []
    for i in ids:
        if i in vistas:
            continue
        vistas.add(i)
        f = conocimiento.por_id(i)
        if f:
            linea = f"[{f.id}] ({f.tipo}) {f.afirmacion} — {f.cita}."
            if con_comprobacion and f.comprobacion:
                linea += f" Comprobación: {f.comprobacion}"
            lineas.append(linea)
    return "\n".join(lineas)


def fichas_de_la_foto(foto: dict) -> list[str]:
    ids: list[str] = []
    for f in foto["factores"]:
        ids += f["fichas"]
    for parte in (
        "tecnico",
        "maximo",
        "riesgo",
        "fondo",
        "precio_real",
        "posicionamiento",
        "entradas",
    ):
        valor = foto.get(parte) or {}
        ids += valor.get("fichas", [])
    return ids


# --------------------------------------------------------- lectura por reglas
def lectura_por_reglas(foto: dict) -> str:
    """La lectura del día armada con reglas, para cuando no hay IA."""
    p, m, t = foto["precio"], foto["maximo"], foto["tecnico"]
    c = p["cambios"]
    parrafos = []
    mov = "subió" if (c["mes"] or 0) > 0 else "bajó"
    parrafos.append(
        f"El oro cerró el {fecha(p['fecha'])} en {numero(p['cierre'])} USD por onza: {mov} "
        f"{numero(abs(c['mes'] or 0))} % en el último mes y está {numero(abs(m['caida_desde_cierre_maximo_pct'] or 0))} % "
        f"por debajo de su cierre más alto ({numero(m['cierre_maximo'])}, el {fecha(m['fecha_cierre_maximo'])}). "
        f"{t['tendencia_texto']}"
    )
    b = foto["balance"]
    contra = ", ".join(b["en_contra"]) or "ninguno"
    favor = ", ".join(b["a_favor"]) or "ninguno"
    cumplidas = [
        f["nombre"]
        for f in foto["factores"]
        if (f["correlaciones"].get("ultimos_3_anios") or {}).get("distinta_de_cero")
        and f["signo_clasico"] != 0
        and ((f["correlaciones"]["ultimos_3_anios"]["r"] > 0) == (f["signo_clasico"] > 0))
    ]
    parrafos.append(
        f"Corto plazo. Según las reglas de las guías, este mes empujaron en contra del oro: {contra}; "
        f"a favor: {favor}. Pero no todas esas reglas se están cumpliendo: en los últimos 3 años, "
        f"semana a semana, solo se cumplió la de {', '.join(cumplidas) or 'ningún factor'}; las demás "
        "no se distinguen de cero en los datos."
    )
    pos = foto.get("posicionamiento")
    fondo = "Fondo. " + " ".join(foto["fondo"]["texto"][:2])
    if pos:
        fondo += (
            f" Los fondos especulativos tienen un neto comprador de {numero(pos['fondos_neto'], 0)} contratos "
            f"({numero(pos['fondos_neto_pct_interes'], 1)} % del interés abierto, semana del {fecha(pos['fecha'])}), "
            f"percentil {numero(pos['percentil_3_anios'], 0)} de los últimos 3 años."
        )
    parrafos.append(fondo)
    if foto.get("entradas"):
        parrafos.append(parrafo_de_entradas(foto["entradas"]))
    r = foto["riesgo"]
    s = r.get("stop_atr") or {}
    cien = next((a for a in r["apalancamiento"] if a["apalancamiento"] == 100), None)
    texto_riesgo = (
        f"Riesgo. Hoy el oro se mueve en promedio {numero(t['atr14'])} USD por sesión "
        f"({numero(t['atr14_pct'])} % del precio)"
    )
    if s:
        texto_riesgo += f"; un stop de 1,5 ATR queda a {numero(s['stop_usd'])} USD"
    texto_riesgo += "."
    if cien:
        texto_riesgo += (
            f" Con apalancamiento 1:100 y todo el capital como margen, un 1 % en contra borra la cuenta: "
            f"desde {fecha(r['movimientos']['desde'])} eso pasó al cierre en "
            f"{numero(cien['dias_que_lo_borraron_al_cierre'], 0)} sesiones."
        )
    parrafos.append(texto_riesgo)
    return "\n\n".join(parrafos)


def parrafo_de_entradas(entradas: dict) -> str:
    """El párrafo de las posibles entradas en la lectura por reglas."""
    cumplen = [p for p in entradas["planes"] if p["se_da_hoy"]]
    if cumplen:
        texto = "Posibles entradas. Hoy se cumple " + "; ".join(
            f"la regla «{p['nombre']}», del lado de la {p['lado']}" for p in cumplen
        )
    else:
        texto = "Posibles entradas. Hoy no se cumple ninguna de las reglas de las guías"
    faltan = [
        f"«{p['nombre']}» ({p['lado']}) espera {p['falta'][0]}"
        for p in entradas["planes"]
        if p["lado"] and not p["se_da_hoy"] and p["falta"]
    ]
    if faltan:
        texto += (": " if not cumplen else ". De las demás, ") + "; ".join(faltan)
    texto += "."
    d = entradas.get("dias_como_hoy") or {}
    h = next((x for x in d.get("horizontes", []) if x["sesiones"] == 20), None)
    if h:
        texto += (
            f" Después de días como hoy ({d['descripcion']}), a 20 sesiones el oro hizo "
            f"{signo(h['media'])} en promedio, contra {signo(h['base_media'])} de un día cualquiera; "
            f"veredicto: {h['veredicto'].lower()}."
        )
    if entradas.get("veredicto"):
        texto += " " + entradas["veredicto"]
    return texto + " Ninguna es una recomendación: la decisión es suya."


def texto_entradas(entradas: dict) -> list[str]:
    """La sección de la consola: cada regla con su lista de chequeo, sus niveles y su historia."""
    s = ["", "  POSIBLES ENTRADAS HOY (lo que dirían las guías; no son recomendaciones)"]
    for p in entradas["planes"]:
        if not p["lado"]:
            s += _envolver(f"{p['nombre']}: hoy no busca entradas ({p['por_que']}).", 66, "    ")
            continue
        estado = "SE CUMPLE HOY" if p["se_da_hoy"] else "no se cumple hoy"
        s += _envolver(f"{p['nombre']} — {p['lado']}: {estado}", 66, "    ")
        for c in p["condiciones"]:
            s += _envolver(
                f"[{'sí' if c['cumple'] else 'NO'}] {c['texto']} ({c['valor']})", 64, "      "
            )
        if p["falta"]:
            s += _envolver("Le falta: " + "; ".join(p["falta"]) + ".", 64, "      ")
        if p["niveles"]:
            s += _envolver(texto_niveles(p["niveles"]), 64, "      ")
        for h in p["historia"]:
            s += _envolver(texto_historia(h, p["lado"]), 64, "      ")
    if entradas.get("dias_como_hoy"):
        s += _envolver(texto_dias_como_hoy(entradas["dias_como_hoy"]), 66, "    ")
    s += _envolver(entradas["aviso"], 66, "    ")
    return s


# ------------------------------------------------------------------ consola
def texto(foto: dict, lectura: dict | None = None) -> str:
    """El informe completo para la consola."""
    p, m, t = foto["precio"], foto["maximo"], foto["tecnico"]
    c = p["cambios"]
    raya = "─" * 70
    s = [
        raya,
        f"  ORO — {fecha(p['fecha'])}   ({foto['origen_oro']})",
        raya,
        f"  Cierre            {numero(p['cierre'])} USD/onza",
    ]
    if p.get("en_curso"):
        s.append(
            f"  Ahora (sin cerrar) {numero(p['en_curso']['precio'])}  — sesión del {fecha(p['en_curso']['fecha'])}"
        )
    s += [
        f"  Día {signo(c['dia'])} · semana {signo(c['semana'])} · mes {signo(c['mes'])} · "
        f"año {signo(c['anio'])} · en el año {signo(c['en_el_anio'])}",
        f"  Máximo histórico  {numero(m['maximo'])} ({fecha(m['fecha_maximo'])}) · desde el cierre "
        f"más alto: {signo(m['caida_desde_cierre_maximo_pct'])}",
        "",
        "  TENDENCIA (medias exponenciales)",
        f"    20: {numero(t['ema']['20'])}   50: {numero(t['ema']['50'])}   190: {numero(t['ema']['190'])}   "
        f"200: {numero(t['ema']['200'])}",
        f"    RSI 14: {numero(t['rsi14'], 1)}   ATR 14: {numero(t['atr14'])} USD ({numero(t['atr14_pct'])} %)",
        f"    {t['tendencia_texto']}",
        "",
        "  FACTORES — qué hicieron y si la regla de las guías se está cumpliendo",
    ]
    for f in foto["factores"]:
        tres = f["correlaciones"].get("ultimos_3_anios") or {}
        if f["signo_clasico"] == 0 or not tres:
            estado = "      "
        elif not tres.get("distinta_de_cero"):
            estado = "  ≈ 0 "
        elif (tres["r"] > 0) == (f["signo_clasico"] > 0):
            estado = "  sí  "
        else:
            estado = " al revés"
        mes = f["cambios"]["mes"]
        s.append(
            f"    {f['nombre'][:30]:<30} {numero(f['valor']):>10}  mes {signo(mes, 1, ' ' + f['unidad_cambio']):>12}"
            f"   ¿se cumple?{estado}"
        )
    b = foto["balance"]
    s.append(
        f"    Este mes, según las guías: a favor {len(b['a_favor'])} · en contra {len(b['en_contra'])}"
    )
    pos = foto.get("posicionamiento")
    if pos:
        s += [
            "",
            f"  FONDOS ESPECULATIVOS (CFTC, {fecha(pos['fecha'])})",
            f"    Neto comprador {numero(pos['fondos_neto'], 0)} contratos ({numero(pos['fondos_neto_pct_interes'], 1)} % "
            f"del interés abierto) · percentil {numero(pos['percentil_3_anios'], 0)} en 3 años · "
            f"4 semanas: {signo(pos['cambio_neto_4_semanas'], 0, '')}",
        ]
    real = foto.get("precio_real")
    if real:
        s += [
            "",
            f"  PRECIO REAL: percentil {numero(real['percentil_desde_2000'], 1)} desde el año 2000 "
            f"(en dólares de hoy, el más alto fue {numero(real['maximo_real'])} en "
            f"{mes_texto(real['mes_maximo_real'])}) [A03]",
        ]
    r = foto["riesgo"]
    s += ["", "  RIESGO CON APALANCAMIENTO (todo el capital como margen)"]
    for a in r["apalancamiento"]:
        s.append(
            f"    1:{a['apalancamiento']:<4} un {numero(a['movimiento_que_borra_pct'])} % en contra borra la cuenta · "
            f"pasó al cierre {numero(a['dias_que_lo_borraron_al_cierre'], 0)} veces de "
            f"{numero(a['sesiones'], 0)} sesiones"
        )
    if foto.get("velas"):
        s += ["", "  VELAS DE LOS ÚLTIMOS DÍAS (el libro no publica cuánto aciertan)"]
        for v in foto["velas"]:
            s.append(f"    {fecha(v['fecha'])}  {v['patron']} ({v['sentido']})")
    if foto.get("entradas"):
        s += texto_entradas(foto["entradas"])
    s += [
        "",
        "  LECTURA DEL DÍA"
        + (
            f"  (IA: {lectura['modelo']})"
            if lectura and lectura.get("modelo") and lectura.get("texto")
            else "  (por reglas)"
        ),
    ]
    cuerpo = para_consola((lectura or {}).get("texto") or lectura_por_reglas(foto))
    for parrafo in cuerpo.split("\n\n"):
        s += _envolver(parrafo, 66, "    ") + [""]
    quitadas = ((lectura or {}).get("guardia") or {}).get("quitadas") or []
    if quitadas:
        s.append(f"  La guardia borró {len(quitadas)} frase(s) de la IA:")
        for q in quitadas:
            s.append(f"    · {q['motivo']}: «{para_consola(q['frase'])[:90]}»")
        s.append("")
    if lectura and lectura.get("motivo"):
        s += [f"  (Lectura por reglas: {lectura['motivo']})", ""]
    calidad = foto["calidad"]
    if calidad["avisos"] or calidad["faltantes"]:
        s.append("  CALIDAD DE LOS DATOS")
        for a in calidad["faltantes"]:
            s += _envolver(f"FALTÓ: {a}", 66, "    ")
        for a in calidad["avisos"]:
            s += _envolver(a, 66, "    ")
        s.append("")
    s += [raya] + [f"  {x}" for x in foto["advertencia"].splitlines()] + [raya]
    return "\n".join(s)


def _envolver(texto: str, ancho: int, sangria: str) -> list[str]:
    palabras, lineas, actual = texto.split(), [], ""
    for palabra in palabras:
        if actual and len(actual) + 1 + len(palabra) > ancho:
            lineas.append(sangria + actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    if actual:
        lineas.append(sangria + actual)
    return lineas


def texto_medicion(medicion: dict) -> str:
    raya = "─" * 70
    s = [raya, "  ¿FUNCIONAN LAS ESTRATEGIAS DE LAS GUÍAS? — medido con la historia real", raya]
    s += [f"  {linea}" for linea in _envolver_lista(lineas_de_medicion(medicion))]
    s += ["", "  MES POR MES (contra un mes cualquiera)"]
    for x in medicion["meses"]:
        s.append(
            f"    {x['nombre']:<11} {x['casos']:>3} años  {signo(x['media']):>9}  sube {numero(x['positivos'], 0):>3} % "
            f"de las veces · {x['veredicto']}"
        )
    s += [
        "",
        f"  Se hicieron {medicion['pruebas']} comparaciones a la vez: los márgenes llevan la corrección",
        "  de Bonferroni. «MUESTRA INSUFICIENTE» = menos de 30 casos independientes.",
        raya,
    ]
    return "\n".join(s)


def _envolver_lista(lineas: Sequence[str]) -> list[str]:
    salida = []
    for linea in lineas:
        partes = _envolver(linea, 68, "")
        salida += [partes[0]] + ["  " + x for x in partes[1:]]
    return salida
