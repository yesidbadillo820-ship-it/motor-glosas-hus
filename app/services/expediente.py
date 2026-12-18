"""El expediente de una glosa: cómo se busca, qué se dice y a quién.

12-11-2026 (PN-36), prueba y error de «Expediente»
(`bitacora/2026-11-12_1417_prueba-y-error-de-expediente.md`). Yesid: «dale,
arregle todos y siga con el siguiente botón».

Lo que se vio en la prueba y se arregla aquí:

- **La caja de buscar mezclaba dos cosas.** Con «700» abría la glosa de número
  interno 700 y escondía las 19 facturas que tienen «700». Traía diez sin decir
  que había más (con «7» había 2.581), y un «%» traía cualquier cosa.
- **Una glosa eliminada salía como «no existe»**, estando en la papelera.
- **«Toda la factura» sumaba varias facturas como una** si se le daba un pedazo
  del número.
- **La línea de tiempo salía en clave** («AI CALL», «VERIFICACION CONTRACTUAL»),
  con el correo en vez del nombre y un «detalle técnico» en crudo.
- **El gestor y el de consulta veían** desde qué equipo se hizo cada cosa y lo
  que costó cada llamada a la IA: lo que «Auditoría» solo le muestra a
  coordinación y a administración.
- **Viajaba el nombre del paciente**, que la pantalla no pinta, y con cada
  expediente el motor buscaba hasta 25 soportes para una lista que nadie usa.

El expediente lo sigue armando `construir_expediente`
(`app/api/routers/glosas.py`). Esta pieza dice cómo se busca y cómo se le
entrega a cada quien; las rutas solo reciben, validan y responden.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.db import ROL_COORDINADOR, ROL_SUPER_ADMIN, GlosaRecord, UsuarioRecord
from app.services import papelera, registro_actividad
from app.services.estado_ia_modelos import es_admin

#: Cuántas facturas muestra la búsqueda. Si hay más, lo dice.
TOPE_DE_FACTURAS = 20
#: Con menos letras la búsqueda trae media base.
MINIMO_PARA_BUSCAR = 2
#: Las glosas de una factura que la búsqueda manda para abrirlas de un clic.
TOPE_DE_GLOSAS = 200
#: Cuántas glosas de la papelera nombra la búsqueda. Si hay más, dice cuántas.
TOPE_DE_LA_PAPELERA = 3


class FacturaSinGlosas(LookupError):
    """No hay ninguna glosa de esa factura."""


# ─── Quién ve qué ──────────────────────────────────────────────────────────


def ve_todo(usuario: Optional[UsuarioRecord]) -> bool:
    """Coordinación y administración: los mismos que ven «Auditoría».

    El gestor y el de consulta abren el expediente (por «Línea de tiempo», en
    la ventana de una glosa), pero sin el equipo desde el que se hizo cada cosa,
    sin lo que costó la IA y sin quién miró los documentos. *Lo propuso Claude
    (PN-36); si Yesid prefiere que no lo abran del todo, sigue en P-203.*
    """
    return (getattr(usuario, "rol", "") or "") in (ROL_SUPER_ADMIN, ROL_COORDINADOR)


#: Lo que solo ve quien ve «Auditoría»: el equipo y lo que costó la IA.
_SOLO_COORDINACION = ("ip", "tokens_in", "tokens_out", "cost_usd")

#: Lo que solo ve administración: con qué proveedor y qué modelo escribió la IA
#: (regla del 06-10; P-208 la llevó a la línea de tiempo el 09-12-2026, G-73).
_SOLO_ADMINISTRACION = ("proveedor", "modelo")

# ─── En claro ──────────────────────────────────────────────────────────────

#: Lo que no viene del registro de actividad, con sus palabras.
_QUE_PASO = {
    "CREAR_GLOSA": "Entró la glosa al motor",
    "AI_CALL": "Llamada a la IA",
    "COMENTARIO": "Comentario",
    "COMENTARIO_RESUELTO": "Comentario resuelto",
    "VERSION_CREAR": "Se guardó el escrito",
    "VERSION_REFINAR": "Se refinó el escrito con IA",
    "VERSION_REANALIZAR": "Se volvió a analizar",
    "VERSION_AGENTE_BORRADOR": "El agente de bandeja dejó un borrador para revisión humana",
    "VERSION_RESTAURAR": "Se volvió a una versión anterior del escrito",
}

#: Los grupos de la línea de tiempo, en el orden de los botones de la pantalla.
GRUPOS: dict[str, str] = {
    "cambios": "Cambios",
    "escrito": "Escrito",
    "constancias": "Constancias del contrato",
    "comentarios": "Comentarios",
    "ia": "IA",
    "consultas": "Quién miró documentos",
    "robots": "Robots",
}
_GRUPO_DE_LA_CLASE = {
    registro_actividad.CLASE_CAMBIOS: "cambios",
    registro_actividad.CLASE_CONSTANCIAS: "constancias",
    registro_actividad.CLASE_CONSULTAS: "consultas",
    registro_actividad.CLASE_ROBOTS: "robots",
}
_NOMBRE_DEL_CAMPO = {
    "estado": "el estado",
    "workflow_state": "el estado del escrito",
    "auditor_email": "el responsable",
    "gestor_nombre": "el responsable",
    "valor_aceptado": "el valor aceptado",
    "valor_objetado": "el valor objetado",
    "decision_eps": "la decisión de la entidad",
    "dictamen": "el escrito",
}


def _como_se_lee(codigo: str) -> str:
    limpio = str(codigo or "").replace("_", " ").strip().lower()
    return limpio[:1].upper() + limpio[1:] if limpio else "—"


def _pesos(valor: Any) -> str:
    try:
        return "$ " + f"{float(valor or 0):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "—"


def _numero(valor: Any) -> str:
    try:
        return f"{int(valor or 0):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "—"


def que_paso(tipo: Optional[str]) -> str:
    """El nombre de un renglón de la línea de tiempo, como lo dice «Auditoría»."""
    t = str(tipo or "")
    if t in _QUE_PASO:
        return _QUE_PASO[t]
    if t.startswith("AUDIT_"):
        return registro_actividad.nombre_de_la_accion(t[len("AUDIT_") :])
    if t.startswith("VERSION_"):
        return "Escrito: " + _como_se_lee(t[len("VERSION_") :]).lower()
    return _como_se_lee(t)


def grupo_de(evento: dict[str, Any]) -> str:
    """En cuál botón de la línea de tiempo cae el renglón."""
    t = str(evento.get("tipo") or "")
    if t == "AI_CALL":
        return "ia"
    if t.startswith("VERSION_"):
        return "escrito"
    if t.startswith("COMENTARIO"):
        return "comentarios"
    if t.startswith("AUDIT_"):
        rol = (evento.get("metadata") or {}).get("rol")
        clase = registro_actividad.clase_de(t[len("AUDIT_") :], rol)
        return _GRUPO_DE_LA_CLASE.get(clase, "cambios")
    return "cambios"


def _nombres(db: Session, correos: Iterable[Any]) -> dict[str, str]:
    """El nombre de cada cuenta, en una sola consulta."""
    buscados = {str(c).strip().lower() for c in correos if c and "@" in str(c)}
    if not buscados:
        return {}
    return {
        str(correo).lower(): (nombre or "").strip()
        for correo, nombre in db.query(UsuarioRecord.email, UsuarioRecord.nombre).filter(
            func.lower(UsuarioRecord.email).in_(buscados)
        )
    }


def _quien(actor: Any, nombres: dict[str, str]) -> str:
    """El nombre de la cuenta; si no tiene, lo que haya (el correo, «—»)."""
    texto = str(actor or "").strip()
    return nombres.get(texto.lower()) or texto or "—"


def _datos(evento: dict[str, Any], completo: bool) -> list[dict[str, str]]:
    """Lo que antes salía como «detalle técnico» en crudo, dicho en renglones."""
    m = evento.get("metadata") or {}
    t = str(evento.get("tipo") or "")
    datos: list[tuple[str, Any]] = []
    if t == "CREAR_GLOSA":
        datos.append(("Valor objetado", _pesos(m.get("valor_objetado"))))
        if m.get("estado"):
            datos.append(("Estado de hoy", m.get("estado")))
    elif t == "AI_CALL":
        if completo:
            if m.get("cost_usd") is not None:
                costo = f"{float(m.get('cost_usd') or 0):.5f}".replace(".", ",")
                datos.append(("Costo", "US$ " + costo))
            datos.append(
                (
                    "Tamaño",
                    f"{_numero(m.get('tokens_in'))} de entrada y "
                    f"{_numero(m.get('tokens_out'))} de salida (tokens)",
                )
            )
    elif t.startswith("VERSION_"):
        if m.get("version_id") is not None:
            datos.append(("Versión guardada n.º", m.get("version_id")))
    elif t == "COMENTARIO":
        datos.append(("Resuelto", "sí" if m.get("resuelto") else "no"))
    elif t.startswith("AUDIT_"):
        constancia = m.get("constancia") if isinstance(m.get("constancia"), dict) else None
        if constancia:
            contrato = constancia.get("contrato") or {}
            if contrato.get("numero"):
                datos.append(("Contrato", contrato.get("numero")))
            if contrato.get("factor") is not None:
                datos.append(("Factor", contrato.get("factor")))
            if constancia.get("fecha_evaluada"):
                datos.append(("Fecha con la que se miró", constancia.get("fecha_evaluada")))
        else:
            if m.get("campo"):
                campo = str(m.get("campo"))
                datos.append(("Qué cambió", _NOMBRE_DEL_CAMPO.get(campo.lower(), campo)))
            if m.get("valor_anterior"):
                datos.append(("Antes", m.get("valor_anterior")))
            if m.get("valor_nuevo"):
                datos.append(("Después", m.get("valor_nuevo")))
        if completo and m.get("ip"):
            datos.append(("Equipo", m.get("ip")))
    return [{"nombre": n, "valor": str(v)} for n, v in datos if v not in (None, "")]


def _llamada_a_la_ia(m: dict[str, Any]) -> str:
    """«claude-sonnet-4-6 (anthropic) · tardó 2,5 s». Lo que costó va aparte."""
    modelo = str(m.get("modelo") or "").strip()
    proveedor = str(m.get("proveedor") or "").strip()
    partes = [f"{modelo} ({proveedor})" if modelo and proveedor else (modelo or proveedor)]
    try:
        segundos = float(m.get("latency_ms") or 0) / 1000
    except (TypeError, ValueError):
        segundos = 0.0
    if segundos > 0:
        partes.append("tardó " + f"{segundos:.1f}".replace(".", ",") + " s")
    return " · ".join(p for p in partes if p)


def eventos_para(
    db: Session, usuario: Optional[UsuarioRecord], eventos: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    """La línea de tiempo como se le entrega a quien la pide.

    A todos: qué pasó en palabras, quién por su nombre y los datos en renglones.
    Al gestor y al de consulta, además, sin el equipo, sin el costo de la IA y
    sin los renglones de quién miró documentos. El proveedor y el modelo de la
    IA solo le llegan a administración (P-208).
    """
    completo = ve_todo(usuario)
    con_modelos = es_admin(getattr(usuario, "rol", None))
    eventos = [dict(e) for e in eventos]
    nombres = _nombres(db, (e.get("actor") for e in eventos))
    salida: list[dict[str, Any]] = []
    for e in eventos:
        grupo = grupo_de(e)
        if grupo == "consultas" and not completo:
            continue
        e["grupo"] = grupo
        e["que_paso"] = que_paso(e.get("tipo"))
        e["quien"] = _quien(e.get("actor"), nombres)
        e["datos"] = _datos(e, completo)
        if e.get("tipo") == "AI_CALL":
            # «proveedor/modelo · 2500ms · $0.04500» → en claro, y sin lo que
            # costó: eso va en los datos, y solo para quien lo puede ver.
            # P-208 (G-73): el proveedor y el modelo, solo para administración
            # (regla del 06-10); los demás leen cuánto tardó.
            meta = dict(e.get("metadata") or {})
            if not con_modelos:
                meta = {k: v for k, v in meta.items() if k not in _SOLO_ADMINISTRACION}
                e["metadata"] = meta
            en_claro = _llamada_a_la_ia(meta)
            if con_modelos:
                e["detalle"] = en_claro or str(e.get("detalle") or "").rsplit(" · $", 1)[0]
            else:
                e["detalle"] = en_claro
        if not completo:
            e["metadata"] = {
                k: v for k, v in (e.get("metadata") or {}).items() if k not in _SOLO_COORDINACION
            }
        salida.append(e)
    return salida


def para_la_pantalla(
    db: Session, usuario: Optional[UsuarioRecord], expediente: dict[str, Any]
) -> dict[str, Any]:
    """El expediente que viaja a la pantalla: en claro, y lo que le toca a cada rol.

    No lleva el nombre del paciente ni la lista de soportes: la pantalla no los
    pinta (los documentos van en `documentos`, el Centro Documental).
    """
    exp = dict(expediente)
    ficha = dict(exp.get("ficha") or {})
    ficha.pop("paciente", None)
    correo = str(ficha.get("auditor") or "").strip()
    nombre = _nombres(db, [correo]).get(correo.lower(), "") if correo else ""
    ficha["responsable"] = str(ficha.get("responsable") or "").strip() or nombre or correo or ""
    exp["ficha"] = ficha
    exp.pop("soportes", None)
    exp["timeline"] = eventos_para(db, usuario, exp.get("timeline") or [])
    exp["total_eventos"] = len(exp["timeline"])
    presentes = {e["grupo"] for e in exp["timeline"]}
    exp["grupos"] = [{"id": g, "nombre": n} for g, n in GRUPOS.items() if g in presentes]
    exp["ve_todo"] = ve_todo(usuario)
    return exp


# ─── Buscar ────────────────────────────────────────────────────────────────


def _escapar(texto: str) -> str:
    """Para que «%» y «_» escritos por la persona se busquen como letras."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _clave_de_factura() -> Any:
    return func.upper(func.trim(GlosaRecord.factura))


def _ficha_corta(g: GlosaRecord) -> dict[str, Any]:
    return {
        "glosa_id": g.id,
        "factura": g.factura,
        "eps": g.eps,
        "codigo_glosa": g.codigo_glosa,
        "estado": g.estado,
        "valor_objetado": float(g.valor_objetado or 0),
    }


def buscar(db: Session, texto: str) -> dict[str, Any]:
    """Lo que encuentra la caja de «Expediente». Se busca por FACTURA.

    - `facturas`: las que tienen ese texto en el número, una por factura (con
      cuántas glosas y cuánto suman), la más reciente primero. `total_facturas`
      dice cuántas hay aunque solo vengan las primeras `tope`.
    - `por_numero_interno`: si lo escrito son solo números y hay una glosa con
      ese número interno, va APARTE: ya no tapa las facturas.
    - `en_la_papelera`: las glosas eliminadas de esa factura (o con ese número
      interno), con quién las eliminó y cuándo. Van las `TOPE_DE_LA_PAPELERA`
      más recientes; `total_en_la_papelera` dice cuántas hay.
    - `resultados`: las glosas de las facturas mostradas, para abrirlas.
    """
    limpio = " ".join(str(texto or "").split())[:60]
    vacio = {
        "buscado": limpio,
        "facturas": [],
        "total_facturas": 0,
        "tope": TOPE_DE_FACTURAS,
        "por_numero_interno": None,
        "en_la_papelera": [],
        "total_en_la_papelera": 0,
        "resultados": [],
    }
    if len(limpio) < MINIMO_PARA_BUSCAR and not limpio.isdigit():
        return vacio

    facturas: list[dict[str, Any]] = []
    total_facturas = 0
    resultados: list[dict[str, Any]] = []
    if len(limpio) >= MINIMO_PARA_BUSCAR:
        condiciones = [GlosaRecord.factura.ilike(f"%{_escapar(limpio)}%", escape="\\")]
        # «HUS512345» también encuentra «HUS0000512345»: sin el prefijo ni los ceros.
        corto = limpio.upper().replace("HUS", "").lstrip("0")
        if len(corto) >= MINIMO_PARA_BUSCAR and corto != limpio.upper():
            condiciones.append(GlosaRecord.factura.ilike(f"%{_escapar(corto)}%", escape="\\"))
        clave = _clave_de_factura()
        agrupadas = (
            db.query(
                clave.label("factura"),
                func.count(GlosaRecord.id),
                func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
                func.max(GlosaRecord.id),
                func.min(GlosaRecord.eps),
            )
            .filter(or_(*condiciones))
            .filter(func.coalesce(func.trim(GlosaRecord.factura), "") != "")
            .group_by(clave)
        )
        total_facturas = agrupadas.count()
        filas = agrupadas.order_by(func.max(GlosaRecord.id).desc()).limit(TOPE_DE_FACTURAS).all()
        for factura, cuantas, valor, mayor, entidad in filas:
            facturas.append(
                {
                    "factura": factura,
                    "entidad": entidad,
                    "glosas": int(cuantas or 0),
                    "valor_objetado": float(valor or 0),
                    # Con una sola glosa se abre de una; con varias, la factura.
                    "glosa_id": int(mayor) if int(cuantas or 0) == 1 else None,
                }
            )
        if facturas:
            resultados = [
                _ficha_corta(g)
                for g in db.query(GlosaRecord)
                .filter(clave.in_([f["factura"] for f in facturas]))
                .order_by(GlosaRecord.id.desc())
                .limit(TOPE_DE_GLOSAS)
            ]

    por_numero = None
    numero = int(limpio) if limpio.isdigit() and len(limpio) <= 9 else None
    if numero is not None:
        g = db.get(GlosaRecord, numero)
        if g is not None:
            por_numero = _ficha_corta(g)
            if not resultados:
                resultados = [por_numero]

    eliminadas = papelera.donde_esta(
        db, glosa_id=numero, factura=limpio if len(limpio) >= MINIMO_PARA_BUSCAR else ""
    )
    return {
        **vacio,
        "facturas": facturas,
        "total_facturas": int(total_facturas),
        "por_numero_interno": por_numero,
        "en_la_papelera": eliminadas[:TOPE_DE_LA_PAPELERA],
        "total_en_la_papelera": len(eliminadas),
        "resultados": resultados,
    }


def aviso_de_la_papelera(db: Session, glosa_id: int) -> Optional[dict[str, Any]]:
    """Si la glosa que no se encontró está en la papelera, lo que hay que decir."""
    copias = papelera.donde_esta(db, glosa_id=glosa_id)
    if not copias:
        return None
    c = copias[0]
    quien = c.get("eliminado_por_nombre") or c.get("eliminado_por") or "alguien"
    factura = c.get("factura") or "sin número de factura"
    return {
        "mensaje": (
            f"La glosa de la factura {factura} está en la papelera: la eliminó {quien} "
            f"el {c.get('cuando')}. Le quedan {c.get('dias_restantes_restaurar')} día(s) "
            "para restaurarla."
        ),
        "en_la_papelera": c,
    }


# ─── Toda la factura ───────────────────────────────────────────────────────


def de_la_factura(db: Session, numero: str) -> dict[str, Any]:
    """Todas las glosas de UNA factura, con sus totales.

    El número va completo y se compara entero (sin importar mayúsculas ni
    espacios). Antes se buscaba «que contenga»: con un pedazo del número
    sumaba como una sola varias facturas distintas.
    """
    from app.services.motor_vencimientos import ESTADOS_CERRADOS
    from app.services.vencimiento_dinamico import dias_para_mostrar

    buscado = " ".join(str(numero or "").split()).upper()
    glosas = (
        db.query(GlosaRecord)
        .filter(_clave_de_factura() == buscado)
        .order_by(GlosaRecord.id)
        .limit(TOPE_DE_GLOSAS)
        .all()
        if buscado
        else []
    )
    if not glosas:
        raise FacturaSinGlosas(f"No hay glosas de la factura «{str(numero or '').strip()}».")
    nombres = _nombres(db, (g.auditor_email for g in glosas))
    fichas = [
        {
            "glosa_id": g.id,
            "codigo_glosa": g.codigo_glosa,
            "estado": g.estado,
            "etapa": g.etapa,
            "eps": g.eps,
            "valor_objetado": float(g.valor_objetado or 0),
            "valor_aceptado": float(g.valor_aceptado or 0),
            # 03-12-2026: los días de hoy, como en la Bandeja (antes, los guardados).
            "dias_restantes": dias_para_mostrar(g),
            "auditor": g.auditor_email,
            "responsable": (
                (getattr(g, "gestor_nombre", None) or "").strip()
                or nombres.get(str(g.auditor_email or "").strip().lower(), "")
                or (g.auditor_email or "")
            ),
            "cerrada": g.estado in ESTADOS_CERRADOS,
        }
        for g in glosas
    ]
    return {
        "factura": glosas[0].factura,
        "eps": glosas[0].eps,
        "glosas": fichas,
        "totales": {
            "glosas": len(fichas),
            "abiertas": sum(1 for f in fichas if not f["cerrada"]),
            "valor_objetado": sum(f["valor_objetado"] for f in fichas),
            "valor_aceptado": sum(f["valor_aceptado"] for f in fichas),
        },
        "en_la_papelera": papelera.donde_esta(db, factura=buscado, exacta=True),
    }
