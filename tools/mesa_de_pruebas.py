"""mesa_de_pruebas.py — Probar el motor glosa por glosa, como si fuéramos la EPS.

La idea (14-09-2026): en vez de suponer si el motor contesta bien, se toman
glosas de verdad, se lee el dictamen poniéndose en los zapatos de la entidad,
y si el escrito convence se marca LEVANTADA. Si no convence, RATIFICADA y
queda la nota de por qué.

Para qué sirve además de comprobar: el motor aprende SOLO de las glosas que
tienen veredicto. El «precedente interno» del puntaje de confianza y el banco
de argumentos ganadores que se le muestran a la IA leen de ahí. Al 09-09-2026
había 0 de 397 glosas marcadas — o sea, el motor no tenía de dónde aprender
por más glosas que entraran.

Corre en el PC del motor (Claude Code no ve esa base de datos). SOLO LEE,
salvo que se le pida marcar expresamente.

USO
    :: 1) Traer el siguiente lote para revisar en el chat
    venv\\Scripts\\python.exe tools\\mesa_de_pruebas.py --siguientes 5

       Filtros útiles:
         --causal TA        solo glosas de tarifas (TA, FA, SO, AU, CO, CL)
         --eps COOSALUD     solo de esa entidad
         --desde-valor 1000000   solo las de más de un millón

    :: 2) Después de leerlas, marcar el veredicto
    venv\\Scripts\\python.exe tools\\mesa_de_pruebas.py --levantar 12,15,18
    venv\\Scripts\\python.exe tools\\mesa_de_pruebas.py --ratificar 14 ^
        --nota "no cita el contrato"

       --levantar acepta --recuperado para anotar la plata que entró. Sin él,
       la glosa queda LEVANTADA pero la pantalla de plata recuperada avisa que
       falta el valor: no se supone, se pregunta.

    :: 3) Ver qué tarifas hacen falta y sacar el archivo para cargarlas
    venv\\Scripts\\python.exe tools\\mesa_de_pruebas.py --tarifas
    venv\\Scripts\\python.exe tools\\mesa_de_pruebas.py --tarifas --excel

Permisos: sesión normal del auditor, sin «Ejecutar como administrador».
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# El motor de pesos único de tools/ (ver tools/_dinero.py). Escribir otra vez
# «cómo se muestra un valor en pesos» es como llegaron a convivir diez copias
# de la regla, cuatro de ellas mal.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_texto  # noqa: E402


# Estados en los que la glosa ya no sirve de prueba: la EPS ya decidió.
YA_DECIDIDAS = ("LEVANTADA", "RATIFICADA", "ACEPTADA", "CONCILIADA")

# Con qué firma quedan los movimientos de la mesa en la bitácora de auditoría.
# `--deshacer` los busca por acá: sin esta firma no se devuelve nada, porque
# devolver a ciegas un estado que puso otra persona sería peor que no devolver.
USUARIO_MESA = "mesa_de_pruebas"
ACCION_MESA = "MESA_DE_PRUEBAS"
ACCION_DESHACER = "MESA_DE_PRUEBAS_DESHACER"
DETALLE_SIN_NOTA = "Veredicto de la mesa de pruebas"

# El motor marca así las glosas que entraron por importación y NADIE ha
# analizado todavía. Su "dictamen" es un aviso de que falta trabajarlas, no una
# respuesta: mandarlas a juzgar es pedirle al auditor que evalúe una hoja en
# blanco. Medido el 14-09-2026 sobre la base real: de 3.028 glosas, las cinco
# que más plata valían eran todas de estas.
# Son DOS familias, no una: las importadas de recepción, y las que el detector
# apartó por la regla del coordinador (más de $2M se verifica a mano antes de
# analizar con IA). En las dos el texto guardado dice que falta trabajarlas.
MODELOS_SIN_ANALIZAR = ("importacion_recepcion", "detector_pre_ia")

# Y por si aparece una tercera: el propio texto lo dice. Se filtra por las dos
# cosas —el modelo y lo que dice el texto— porque una sola no basta: hubo
# glosas sin modelo anotado, y podría haber modelos nuevos.
AVISOS_SIN_ANALIZAR = ("Glosa importada desde recepción", "pendiente de análisis")

# Texto de plantilla —extemporaneidad, los textos del área—. Es válido y hay
# 1.486, pero no lo escribió ninguna IA: revisarlo mide si un formato quedó
# completo, no si el motor argumenta bien.
MODELO_TEXTO_FIJO = "texto_fijo"

ANCHO = 78


def _linea(titulo: str = "") -> None:
    print("═" * ANCHO)
    if titulo:
        print(f" {titulo}")
        print("═" * ANCHO)


def sin_html(texto: str) -> str:
    """El dictamen sin etiquetas: acá se lee, no se pinta en pantalla."""
    t = re.sub(r"<br\s*/?>", "\n", texto or "", flags=re.I)
    t = re.sub(r"</(p|div|h[1-6]|li|tr)\s*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def sin_repeticiones(texto: str) -> str:
    """La misma frase repetida veinte veces se muestra una vez, y se dice cuántas.

    Las observaciones del portal repiten el renglón una vez por cada unidad del
    servicio: «...$94695 ...$94695 ...$94695». Leer veinte copias no agrega
    nada y tapa lo que sí hay que mirar. Esto es solo presentación — el dato
    guardado no se toca.
    """
    salida = []
    for linea in (texto or "").split("\n"):
        # El espacio del final se agrega a propósito: el renglón que se repite
        # lleva separador entre copias pero no después de la última, y sin esto
        # la última copia queda coja y no se reconoce el patrón.
        cuerpo = re.sub(r"\s+", " ", linea.strip()) + " "
        m = re.fullmatch(r"(.{20,}?)\1{1,}", cuerpo)
        if m:
            unidad = m.group(1)
            veces = len(cuerpo) // len(unidad)
            salida.append(f"{unidad.strip()}   [se repite {veces} veces]")
        else:
            salida.append(linea)
    return "\n".join(salida)


def para_leer(texto: str, largo: int) -> str:
    """Un bloque de texto listo para pegar en el chat."""
    limpio = sin_repeticiones(sin_html(texto))
    recorte = limpio[:largo]
    sangrado = "  " + recorte.replace("\n", "\n  ")
    if len(limpio) > largo:
        sangrado += f"\n  […recortado; son {len(limpio)} caracteres. Use --largo para ver más]"
    return sangrado


def _tiene_tarifa(db, eps: str, cups: str) -> bool:
    """¿El motor encontraría tarifa pactada para esa entidad y ese servicio?

    OJO: esto NO se calcula acá. Pregunta con el buscador del propio motor
    (`tarifa_lookup_service._buscar`), que es el que corre al analizar una
    glosa. La primera versión de esta función reimplementaba solo la mitad
    —el `ILIKE '%eps%'`— y por eso decía «NO» donde el motor sí encuentra:
    el buscador de verdad tiene una SEGUNDA pasada que compara por palabras
    significativas, y con ella «FAMISANAR EPS» alcanza las tarifas cargadas
    como «FAMISANAR». Con la mitad de la lógica, la columna mentía.
    """
    if not (eps or "").strip() or not (cups or "").strip():
        return False
    try:
        from app.services.tarifa_lookup_service import _buscar
    except Exception:
        return False
    try:
        return _buscar(db, eps, cups) is not None
    except Exception:
        return False


def _candidatas(db, args):
    """Las glosas que sirven para probar: con dictamen y sin veredicto."""
    from app.models.db import GlosaRecord

    q = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.dictamen.isnot(None))
        .filter(GlosaRecord.dictamen != "")
    )
    q = q.filter((GlosaRecord.estado.is_(None)) | (GlosaRecord.estado.notin_(YA_DECIDIDAS)))

    # Lo que NO sirve para probar el motor, salvo que se pida expresamente.
    if not getattr(args, "incluir_sin_analizar", False):
        q = q.filter(
            (GlosaRecord.modelo_ia.is_(None)) | (GlosaRecord.modelo_ia.notin_(MODELOS_SIN_ANALIZAR))
        )
        for aviso in AVISOS_SIN_ANALIZAR:
            q = q.filter(~GlosaRecord.dictamen.ilike(f"%{aviso}%"))
    if not getattr(args, "incluir_texto_fijo", False):
        q = q.filter(
            (GlosaRecord.modelo_ia.is_(None)) | (GlosaRecord.modelo_ia != MODELO_TEXTO_FIJO)
        )
    if args.causal:
        q = q.filter(GlosaRecord.codigo_glosa.ilike(f"{args.causal.strip().upper()}%"))
    if args.eps:
        q = q.filter(GlosaRecord.eps.ilike(f"%{args.eps.strip()}%"))
    if args.desde_valor:
        q = q.filter(GlosaRecord.valor_objetado >= args.desde_valor)
    # De mayor a menor valor: si el motor se equivoca, que se vea donde duele.
    return q.order_by(GlosaRecord.valor_objetado.desc())


# ─── 1) Traer el siguiente lote ──────────────────────────────────────────────


def mostrar_siguientes(db, args) -> int:
    sin_filtros = argparse.Namespace(
        causal=None,
        eps=None,
        desde_valor=None,
        incluir_sin_analizar=args.incluir_sin_analizar,
        incluir_texto_fijo=args.incluir_texto_fijo,
    )
    total_sin_veredicto = _candidatas(db, sin_filtros).count()
    glosas = _candidatas(db, args).limit(args.siguientes).all()

    _linea(f"MESA DE PRUEBAS — {len(glosas)} glosas para revisar")
    if not glosas:
        print("No quedan glosas con dictamen y sin veredicto que cumplan el filtro.")
        print("Pruebe sin filtros, o con --causal de otra familia.")
        return 0

    print(f"Sin veredicto en total: {total_sin_veredicto}")
    print("Copie todo lo de abajo y péguelo en el chat.\n")

    for g in glosas:
        con_tarifa = _tiene_tarifa(db, g.eps or "", g.cups_servicio or "")
        _linea()
        print(f"GLOSA #{g.id}   {g.codigo_glosa or 's/código'}   {a_texto(g.valor_objetado)}")
        print(f"  EPS ............ {g.eps or '—'}")
        print(f"  Factura ........ {g.factura or '—'}")
        print(
            f"  Servicio ....... {(g.cups_servicio or '—')}  {(g.servicio_descripcion or '')[:45]}"
        )
        print(f"  Etapa .......... {g.etapa or '—'}   Estado: {g.estado or '—'}")
        print(f"  Confianza ...... {g.confianza_nivel or '—'} ({g.confianza_score or 0:.0f})")
        print(f"  Modelo de IA ... {g.modelo_ia or '—'}")
        if g.cups_servicio:
            print(
                "  TARIFA PACTADA . "
                + (
                    "SÍ, cargada"
                    if con_tarifa
                    else "NO — el motor no puede comparar cifra contra cifra"
                )
            )
        else:
            print("  TARIFA PACTADA . no aplica (la glosa no trae código de servicio)")
        if g.texto_glosa_original:
            print("\n  ── LO QUE DIJO LA EPS ──")
            print(para_leer(g.texto_glosa_original, args.largo))
        print("\n  ── LO QUE CONTESTÓ EL MOTOR ──")
        print(para_leer(g.dictamen, args.largo))
        print()

    _linea("PARA MARCAR CUANDO DECIDAN")
    ids = ",".join(str(g.id) for g in glosas)
    print(f"  ...mesa_de_pruebas.py --levantar  {ids}")
    print(f'  ...mesa_de_pruebas.py --ratificar {ids} --nota "por qué no convenció"')
    return 0


# ─── 2) Marcar el veredicto ──────────────────────────────────────────────────


def marcar(db, ids: list[int], estado: str, nota: str, recuperado: float | None) -> int:
    from app.models.db import GlosaRecord
    from app.repositories.audit_repository import AuditRepository
    from app.repositories.glosa_repository import sellar_veredicto_eps

    audit = AuditRepository(db)
    hechas, no_estan = 0, []
    _linea(f"MARCANDO {len(ids)} GLOSAS COMO {estado}")
    for gid in ids:
        g = db.query(GlosaRecord).filter(GlosaRecord.id == gid).first()
        if not g:
            no_estan.append(gid)
            continue
        antes = g.estado
        g.estado = estado
        # Los dos campos, no uno: media plataforma lee `estado` y la otra
        # media `decision_eps`.
        sellar_veredicto_eps(g, estado)
        recuperado_antes = getattr(g, "valor_recuperado", None)
        if estado == "LEVANTADA" and recuperado is not None:
            g.valor_recuperado = recuperado
        if nota:
            g.observacion_eps = nota[:1000]
        audit.registrar(
            usuario_email=USUARIO_MESA,
            usuario_rol="AUDITOR",
            accion=ACCION_MESA,
            tabla="glosas",
            registro_id=gid,
            campo="estado",
            valor_anterior=antes,
            valor_nuevo=estado,
            detalle=(nota or "Veredicto de la mesa de pruebas")[:300],
        )
        # La plata se anota aparte para que --deshacer pueda devolverla. Sin
        # este renglon, deshacer un LEVANTADA con plata dejaba la cifra colgada
        # en el tablero de plata recuperada y nadie se enteraba.
        if estado == "LEVANTADA" and recuperado is not None:
            audit.registrar(
                usuario_email=USUARIO_MESA,
                usuario_rol="AUDITOR",
                accion=ACCION_MESA,
                tabla="glosas",
                registro_id=gid,
                campo="valor_recuperado",
                valor_anterior="" if recuperado_antes is None else str(recuperado_antes),
                valor_nuevo=str(recuperado),
                detalle="Plata anotada desde la mesa de pruebas",
            )
        # Avisarle al aprendizaje, que es de lo que vive esta mesa. Sin este
        # renglón el veredicto se guardaba y nada más: se midió el 14-09 que en
        # tarifas, soportes, cobertura, facturación y clínico el banco genérico
        # del HUS se quedaba con los dos cupos de ejemplos del prompt y el
        # dictamen aprobado por el auditor no llegaba nunca a la IA.
        #
        # Va en su propio try: si el aprendizaje falla, el veredicto NO se
        # pierde. Marcar es lo que el auditor vino a hacer; aprender es lo que
        # el motor hace después.
        aprendido = ""
        try:
            from app.services.aprendizaje_feedback import aprender_de_decision_eps

            r = aprender_de_decision_eps(db, g, estado, USUARIO_MESA) or {}
            if r.get("accion") == "promovida":
                aprendido = "  ← su argumento queda de ejemplo para la IA"
            elif r.get("accion") == "desactivadas" and r.get("cantidad"):
                aprendido = f"  ← se apagaron {r['cantidad']} plantilla(s) que fallaron"
        except Exception as e:  # noqa: BLE001 — el veredicto manda
            aprendido = f"  ← ojo: el aprendizaje no corrió ({type(e).__name__})"

        hechas += 1
        falta_plata = estado == "LEVANTADA" and not (g.valor_recuperado or 0)
        aviso = "  ← falta anotar la plata recuperada" if falta_plata else ""
        print(f"  #{gid}  {antes or '—'} → {estado}  {a_texto(g.valor_objetado)}{aviso}{aprendido}")
    db.commit()

    print()
    print(f"Marcadas: {hechas}")
    if no_estan:
        print(f"No existen esos números de glosa: {no_estan}")
    if estado == "LEVANTADA" and recuperado is None:
        print(
            "\nOJO: quedaron LEVANTADAS sin valor recuperado. La pantalla de plata\n"
            "     recuperada las va a listar como «levantadas sin valor». Si la EPS\n"
            "     pagó el objetado completo, vuelva a correr con --recuperado."
        )
    return 0


# ─── 2.bis) Devolver un veredicto de la mesa ─────────────────────────────────


def _ultimo_movimiento(db, gid: int, campo: str):
    """El último movimiento de la mesa sobre ese campo de esa glosa, o None.

    Se ordena por `id` y no por `timestamp` a propósito: cinco marcas seguidas
    caben en el mismo segundo y el orden por fecha las devuelve barajadas.
    """
    from app.models.db import AuditLogRecord

    return (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "glosas")
        .filter(AuditLogRecord.registro_id == gid)
        .filter(AuditLogRecord.accion == ACCION_MESA)
        .filter(AuditLogRecord.campo == campo)
        .order_by(AuditLogRecord.id.desc())
        .first()
    )


def _ya_se_deshizo(db, gid: int, id_marca: int) -> bool:
    """¿Esa marca ya se devolvió antes? Deshacer dos veces sería inventar."""
    from app.models.db import AuditLogRecord

    return (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "glosas")
        .filter(AuditLogRecord.registro_id == gid)
        .filter(AuditLogRecord.accion == ACCION_DESHACER)
        .filter(AuditLogRecord.id > id_marca)
        .first()
    ) is not None


def deshacer(db, ids: list[int]) -> int:
    """Devuelve las glosas al estado que tenían antes de que la mesa las marcara.

    El veredicto de la mesa se escribe en la base de producción: para el resto
    del motor, una RATIFICADA marcada acá pesa lo mismo que una que mandó la
    EPS de verdad —la pantalla «Mi día» la da por cerrada y el tablero de
    gerencia la cuenta como decidida—. Cuando la marca fue una prueba y no una
    decisión real, hay que poder devolverla.

    No adivina nada. Solo devuelve lo que la propia mesa dejó anotado en la
    bitácora de auditoría, y **se abstiene** en tres casos, diciéndolo:

      · la glosa no la marcó la mesa (no hay movimiento con su firma);
      · alguien la cambió DESPUÉS de la mesa (el estado de hoy no es el que
        dejó la marca) — pisar ese cambio sería borrar trabajo de otro;
      · esa marca ya se había devuelto antes.
    """
    from app.models.db import GlosaRecord
    from app.repositories.glosa_repository import ESTADOS_CON_VEREDICTO_EPS

    from app.repositories.audit_repository import AuditRepository

    audit = AuditRepository(db)
    _linea(f"DEVOLVIENDO {len(ids)} GLOSAS AL ESTADO ANTERIOR")
    hechas, sin_tocar = 0, []
    for gid in ids:
        g = db.query(GlosaRecord).filter(GlosaRecord.id == gid).first()
        if not g:
            sin_tocar.append((gid, "no existe esa glosa"))
            continue
        marca = _ultimo_movimiento(db, gid, "estado")
        if marca is None:
            sin_tocar.append((gid, "no la marcó la mesa: no se toca"))
            continue
        if _ya_se_deshizo(db, gid, marca.id):
            sin_tocar.append((gid, "esa marca ya se había devuelto"))
            continue
        if (g.estado or "") != (marca.valor_nuevo or ""):
            sin_tocar.append(
                (gid, f"alguien la cambió después (está en «{g.estado}») — se deja como está")
            )
            continue

        ahora = g.estado
        antes = marca.valor_anterior or None
        g.estado = antes
        # Los dos campos, como al marcar. Si el estado al que vuelve no es un
        # veredicto, el sello de la EPS no puede quedarse puesto.
        if (antes or "").strip().upper() not in ESTADOS_CON_VEREDICTO_EPS:
            g.decision_eps = None
            g.fecha_decision_eps = None
        # La nota se borra SOLO si es la que escribió la mesa. Una nota del
        # auditor escrita por otro lado no se toca.
        detalle = (marca.detalle or "").strip()
        nota_actual = (getattr(g, "observacion_eps", "") or "").strip()
        if detalle and detalle != DETALLE_SIN_NOTA and nota_actual.startswith(detalle):
            g.observacion_eps = None
        # Y la plata, si la mesa la anotó.
        plata = _ultimo_movimiento(db, gid, "valor_recuperado")
        devuelta = ""
        if plata is not None and not _ya_se_deshizo(db, gid, plata.id):
            anterior = (plata.valor_anterior or "").strip()
            g.valor_recuperado = float(anterior) if anterior else None
            devuelta = f"  · plata devuelta a {anterior or '(sin valor)'}"

        audit.registrar(
            usuario_email=USUARIO_MESA,
            usuario_rol="AUDITOR",
            accion=ACCION_DESHACER,
            tabla="glosas",
            registro_id=gid,
            campo="estado",
            valor_anterior=ahora,
            valor_nuevo=antes,
            detalle="Se devolvió un veredicto de la mesa de pruebas",
        )
        hechas += 1
        print(f"  #{gid}  {ahora} → {antes or '—'}{devuelta}")
    db.commit()

    print()
    print(f"Devueltas: {hechas}")
    for gid, razon in sin_tocar:
        print(f"  #{gid}  SIN TOCAR — {razon}")
    if sin_tocar:
        print(
            "\nLas que dicen SIN TOCAR no se devolvieron a propósito: la mesa solo\n"
            "     deshace lo que ella misma marcó y nadie cambió después."
        )
    return 0


# ─── 3) Qué tarifas hacen falta ──────────────────────────────────────────────


def revisar_tarifas(db, args) -> int:
    from app.models.db import TarifaContratadaRecord

    _linea("TARIFAS PACTADAS — qué hay y qué falta")
    print(f"Filas cargadas hoy en el catálogo: {db.query(TarifaContratadaRecord).count()}")

    glosas = _candidatas(db, args).all()
    con_cups = [g for g in glosas if (g.cups_servicio or "").strip()]
    print(
        f"Glosas sin veredicto: {len(glosas)}  ·  de esas, con código de servicio: {len(con_cups)}"
    )
    if not con_cups:
        print("Ninguna trae código de servicio: no hay nada que cruzar contra el catálogo.")
        return 0

    faltan: dict[tuple[str, str], dict] = {}
    tienen = 0
    for g in con_cups:
        eps = (g.eps or "").strip()
        cups = (g.cups_servicio or "").strip()
        if _tiene_tarifa(db, eps, cups):
            tienen += 1
            continue
        clave = (eps.upper(), cups)
        d = faltan.setdefault(
            clave,
            {
                "eps": eps,
                "cups": cups,
                "descripcion": (g.servicio_descripcion or "").strip(),
                "glosas": 0,
                "valor": 0.0,
            },
        )
        d["glosas"] += 1
        d["valor"] += float(g.valor_objetado or 0)
        if not d["descripcion"]:
            d["descripcion"] = (g.servicio_descripcion or "").strip()

    print(f"\n  CON tarifa cargada ... {tienen} glosas")
    print(
        f"  SIN tarifa cargada ... {len(con_cups) - tienen} glosas, en {len(faltan)} códigos distintos"
    )
    if not faltan:
        print("\nTodas las glosas pendientes tienen su tarifa pactada. Nada que cargar.")
        return 0

    orden = sorted(faltan.values(), key=lambda d: -d["valor"])
    print(f"\nLos {min(args.top, len(orden))} códigos que más plata representan:\n")
    print(f"  {'EPS':<22} {'CÓDIGO':<12} {'GLOSAS':>7} {'VALOR':>16}  SERVICIO")
    for d in orden[: args.top]:
        print(
            f"  {d['eps'][:22]:<22} {d['cups'][:12]:<12} {d['glosas']:>7} "
            f"{a_texto(d['valor']):>16}  {d['descripcion'][:28]}"
        )

    if args.excel:
        rutas = _escribir_plantillas(orden)
        print(f"\nSe generaron {len(rutas)} archivos, UNO POR ENTIDAD:\n")
        for eps, ruta in rutas:
            print(f"  {eps:<24} {ruta.name}")
        print(
            "\nVa uno por entidad a propósito: el cargue de tarifas le pone LA MISMA\n"
            "EPS a todo el archivo. Si fueran juntas, la tarifa de una entidad\n"
            "quedaría guardada bajo el nombre de la otra, y el motor defendería\n"
            "facturas con una tarifa que no es."
        )
        print(
            "\nQué hacer con cada uno: llenar la columna VALOR (y CONTRATO si se\n"
            "sabe) y subirlo en la pantalla Tarifas, eligiendo esa entidad."
        )
    else:
        print("\nAgregue --excel para sacar los archivos listos para llenar y cargar.")
    return 0


def _escribir_plantillas(filas: list[dict]) -> list[tuple[str, Path]]:
    """Un archivo POR ENTIDAD, listo para llenar el valor y cargarlo.

    Dos cosas aprendidas probándolo contra el propio lector del motor:

    1. El cargue le pone UNA sola EPS a todo el archivo. Si se mandaran las
       entidades mezcladas, la tarifa de MUTUAL quedaría guardada bajo
       COOSALUD — y el motor defendería facturas con una tarifa ajena sin que
       nada avise. Por eso va un archivo por entidad.
    2. Una sola hoja. Una segunda hoja con el valor GLOSADO la leía también el
       cargue y lo tomaba por el valor PACTADO, que es justo lo contrario de
       lo que se quiere guardar. Lo que pesa cada código se muestra en
       pantalla, no dentro del archivo que se sube.

    El nombre de la hoja es el que el motor usa como «modalidad» cuando la
    fila no la trae, así que dice algo sensato.
    """
    from openpyxl import Workbook

    por_eps: dict[str, list[dict]] = {}
    for d in filas:
        por_eps.setdefault(d["eps"] or "SIN ENTIDAD", []).append(d)

    salidas: list[tuple[str, Path]] = []
    for eps, suyas in sorted(por_eps.items(), key=lambda kv: -sum(d["valor"] for d in kv[1])):
        wb = Workbook()
        ws = wb.active
        ws.title = "TARIFA PACTADA"
        ws.append(["eps", "contrato", "cups", "descripcion", "valor", "modalidad"])
        for d in suyas:
            ws.append([eps, "", d["cups"], d["descripcion"], "", ""])
        ws.freeze_panes = "A2"
        for col, ancho in zip("ABCDEF", (26, 22, 14, 46, 14, 22)):
            ws.column_dimensions[col].width = ancho
        limpio = "".join(c if c.isalnum() else "_" for c in eps).strip("_")[:28]
        ruta = Path.cwd() / f"TARIFAS_POR_CARGAR_{limpio}_{datetime.now(timezone.utc):%d%m%Y}.xlsx"
        wb.save(ruta)
        salidas.append((eps, ruta))
    return salidas


# ─── Entrada ─────────────────────────────────────────────────────────────────


def _ids(texto: str) -> list[int]:
    """Los números de glosa, escritos como se quiera: «12,15 18» o «12;15»."""
    return [int(x) for x in re.split(r"[,;\s]+", texto or "") if x.strip()]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Mesa de pruebas del motor: revisar glosas y marcar el veredicto.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--siguientes", type=int, metavar="N", help="traer las próximas N glosas")
    p.add_argument("--levantar", metavar="IDS", help="marcar LEVANTADA (nos convenció)")
    p.add_argument("--ratificar", metavar="IDS", help="marcar RATIFICADA (no nos convenció)")
    p.add_argument(
        "--deshacer",
        metavar="IDS",
        help="devolver esas glosas al estado que tenían antes de marcarlas",
    )
    p.add_argument("--nota", default="", help="por qué se decidió así")
    p.add_argument("--recuperado", type=float, help="plata que entró, al levantar")
    p.add_argument("--tarifas", action="store_true", help="qué tarifas pactadas faltan")
    p.add_argument("--excel", action="store_true", help="sacar el archivo para cargarlas")
    p.add_argument("--top", type=int, default=25, help="cuántos códigos mostrar (25)")
    p.add_argument("--causal", help="filtrar por familia: TA, FA, SO, AU, CO, CL")
    p.add_argument("--eps", help="filtrar por entidad")
    p.add_argument("--desde-valor", type=float, help="solo glosas de más de este valor")
    p.add_argument("--largo", type=int, default=2500, help="cuánto texto mostrar (2500)")
    p.add_argument(
        "--incluir-texto-fijo",
        action="store_true",
        help="también las contestadas con plantilla (extemporaneidad, textos del área)",
    )
    p.add_argument(
        "--incluir-sin-analizar",
        action="store_true",
        help="también las que nadie ha analizado (su dictamen es un aviso, no una respuesta)",
    )
    args = p.parse_args(argv)

    if not any([args.siguientes, args.levantar, args.ratificar, args.tarifas, args.deshacer]):
        p.print_help()
        print("\nEmpiece por:  --siguientes 5")
        return 2

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        if args.tarifas:
            return revisar_tarifas(db, args)
        if args.deshacer:
            return deshacer(db, _ids(args.deshacer))
        if args.levantar:
            return marcar(db, _ids(args.levantar), "LEVANTADA", args.nota, args.recuperado)
        if args.ratificar:
            return marcar(db, _ids(args.ratificar), "RATIFICADA", args.nota, None)
        return mostrar_siguientes(db, args)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
