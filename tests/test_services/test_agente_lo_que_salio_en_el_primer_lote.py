"""Lo que salió en el primer lote real del agente (18-12-2026, Dispensario).

Yesid corrió «Responder una entidad completa» con la DIRECCION DE SANIDAD EJERCITO -
DISPENSARIO MEDICO BUCARAMANGA: 13 glosas preparadas en 8 min 22 s, 9 con «1 por
corregir». Preguntó: «acá qué sigue con esas que salen 1 por corregir». Dos cosas de la
ventana no ayudaban:

- decía «El motor calificó el borrador NO LISTO (1 motivo(s))» sin decir cuál; el motivo
  estaba en la ficha de la glosa;
- la columna «Cuándo» decía «03:11 p. m.» para un trabajo de las 10:11 a. m.: la base del
  PC devuelve la hora sin zona y la pantalla la leía como hora de Colombia.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace


def test_el_motivo_del_no_listo_sale_en_palabras_sin_rutas_ni_paciente():
    from app.services.agente.herramientas import _motivos_en_palabras

    motivos = [
        "El escrito cita la Ley 9999 de 2026, que no existe en la biblioteca.",
        r"No se halló el soporte en \\Prime\soportes\HUS0000571992\EPI.pdf",
        "El escrito nombra a JUAN CARLOS PEREZ GOMEZ en el texto.",
        "",
        "uno",
        "dos",
        "tres",
    ]
    salida = _motivos_en_palabras(motivos, "Juan Carlos Pérez Gómez")
    assert salida[0].startswith("El escrito cita la Ley 9999")
    assert "Prime" not in salida[1] and "[ruta]" in salida[1]
    assert "PEREZ" not in salida[2] and "ficha" in salida[2]
    assert len(salida) == 5  # los vacíos no cuentan; a lo sumo cinco
    assert all(len(t) <= 240 for t in salida)


def _glosa():
    return SimpleNamespace(
        familia="CL",
        valor_objetado=1000.0,
        valor_aceptado=0.0,
        conceptos=[],
    )


def test_el_bloqueo_dice_el_motivo_y_que_hacer():
    from app.services.agente import verificador

    r = verificador.verificar(
        borrador={"dictamen": "Texto", "valor_aceptado": 0},
        glosa=_glosa(),
        factura=None,
        validacion={
            "veredicto": "NO_LISTO",
            "motivos": 1,
            "motivos_texto": ["El escrito cita una norma derogada (Decreto 1 de 1900)."],
            "citas": [],
        },
    )
    bloqueo = r["bloqueos"][0]
    assert "Decreto 1 de 1900" in bloqueo
    assert "«Corregir a mano»" in bloqueo and "«Aprobar igual»" in bloqueo


def test_sin_el_texto_del_motivo_queda_el_aviso_de_siempre():
    from app.services.agente import verificador

    r = verificador.verificar(
        borrador={"dictamen": "Texto", "valor_aceptado": 0},
        glosa=_glosa(),
        factura=None,
        validacion={"veredicto": "NO_LISTO", "motivos": 2, "citas": []},
    )
    assert "NO LISTO (2 motivo(s))" in r["bloqueos"][0]


def test_las_horas_del_agente_salen_con_su_zona():
    from app.services.agente.consulta import _fecha
    from app.services.agente.lote_por_entidad import _con_zona

    sin_zona = datetime(2026, 12, 18, 15, 11, 0)  # así la devuelve la base del PC
    for f in (_fecha, _con_zona):
        texto = f(sin_zona)
        assert texto.endswith("+00:00"), texto
        assert datetime.fromisoformat(texto) == sin_zona.replace(tzinfo=timezone.utc)
        assert f(None) is None


def test_la_ventana_dice_el_motivo_y_el_trabajo_guarda_solo_la_cuenta(monkeypatch):
    """El motivo en palabras sale en lo que se ve (la aprobación) y no en lo que se guarda:
    el texto de un motivo puede citar el escrito (A4 de la Fase 0)."""
    from app.services import veredicto_guardado
    from app.services.agente import fuentes, herramientas, verificador

    monkeypatch.setattr(
        herramientas,
        "validar_dictamen",
        lambda ctx: {"veredicto": "NO_LISTO", "motivos": 1, "citas": []},
    )
    monkeypatch.setattr(herramientas, "leer_glosa", lambda ctx: _glosa())
    monkeypatch.setattr(herramientas, "leer_factura", lambda ctx: None)
    monkeypatch.setattr(fuentes, "verificar_citas", lambda ctx: {})
    monkeypatch.setattr(
        veredicto_guardado,
        "leer",
        lambda g: {"motivos": ["Responde a otra cosa: no contesta lo que la entidad objeta"]},
    )
    glosa = SimpleNamespace(dictamen="Texto", valor_aceptado=0, paciente="Ana Ruiz")
    vivo = verificador.revisar_ahora(None, glosa, None, con_motivos=True)
    assert "Responde a otra cosa" in vivo["bloqueos"][0]
    guardable = verificador.revisar_ahora(None, glosa, None)
    assert "Responde a otra cosa" not in guardable["bloqueos"][0]
    assert "NO LISTO (1 motivo(s))" in guardable["bloqueos"][0]


def test_la_aprobacion_pide_los_motivos_y_el_lote_y_la_radicacion_no():
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2] / "app/services/agente"
    aprobacion = (raiz / "aprobacion.py").read_text(encoding="utf-8")
    assert aprobacion.count("revisar_ahora(db, glosa, usuario, con_motivos=True)") == 2
    for archivo in ("lote_por_entidad.py", "radicacion.py"):
        assert "con_motivos=True" not in (raiz / archivo).read_text(encoding="utf-8")
