"""«Marcar respondida» en «Analizar glosa»: el candado del 85 % y el escrito corregido a mano.

30-11-2026, HUS0000570465 (SANITAS, SO3601, $ 21.488.164, vencía ese día). Yesid corrigió el
escrito con «Corregir a mano»; el motor lo dejó «✓ LISTO PARA RADICAR» y el control de
calidad le dio 100/100. Aun así, «Marcar RESPONDIDA» salió bloqueado: «La confianza de la IA
(50 %) no supera el umbral del 85 %. Corrija el dictamen (re-analizar o editar) y vuelva a
intentar». Ya lo había corregido.

La causa: esa confianza (`autopilot_service.evaluar_glosa_autopilot`) no mide el escrito.
Sale de la probabilidad de que la entidad ratifique (el historial con la causal), de las
plantillas Gold y del largo del dictamen. En «REVISAR» vale 0,50 fijo y en «CASI_LISTA»
nunca pasa de 0,75: corregir el escrito no la mueve. Y en «INTERVENIR» vale 0,30 más esa
probabilidad, así que en las de más riesgo (ratifica ≥ 55 %) pasaba del 85 % y el botón se
abría: al revés de lo que el candado del 03-09-2026 quería.

Ahora:
  - con el escrito corregido a mano y LISTO (el de la glosa, o el de todos los conceptos de
    la glosa del libro), la confianza no bloquea; los hallazgos graves y la zona roja, sí;
  - «INTERVENIR» bloquea por sí mismo, sin mirar la cifra.

La función de la página se corre en Node tal como está; lo demás, contra una base de
prueba. Las facturas y los escritos son inventados.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import respuesta_del_concepto as rdc
from app.services import veredicto_guardado as vg
from app.services.escrito_cambiado import ORIGEN_A_MANO, guardar_el_veredicto
from tests.test_services import test_el_motor_envia_la_respuesta as _envio
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

# La base y el cliente de las pruebas del envío.
db = _envio.db
client = _envio.client

ESCRITO = _sanitas._html(_sanitas.ESCRITO)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El candado, como está en la página
# ═══════════════════════════════════════════════════════════════════════


def _candado() -> str:
    umbral = re.search(r"var UMBRAL_CONFIANZA_RESPONDIDA = [0-9.]+;", PAGINA)
    assert umbral, "no está el umbral"
    ini = PAGINA.index("function _bloqueosEstadoFinal(aud, ap){")
    fin = PAGINA.index("\n}\n", ini) + 3
    return umbral.group(0) + "\n" + PAGINA[ini:fin]


def _bloqueos(aud, ap, tmp_path: Path) -> list[str]:
    guion = (
        _candado()
        + "\nprocess.stdout.write(JSON.stringify(_bloqueosEstadoFinal("
        + json.dumps(aud)
        + ", "
        + json.dumps(ap)
        + ")));\n"
    )
    archivo = tmp_path / "candado.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        encoding="utf-8",
    )
    assert r.returncode == 0, f"La página reventó:\n{r.stderr[-2000:]}"
    return json.loads(r.stdout)


#: Lo que dio el control de calidad con el escrito de la HUS0000570465.
CALIDAD_100 = {"ok": True, "puntaje": 100, "hallazgos": []}


def _piloto(estado: str, confianza: float, *, a_mano: bool = False) -> dict:
    return {
        "estado_autopilot": estado,
        "confianza": confianza,
        "corregido_a_mano_y_listo": a_mano,
    }


def test_el_escrito_de_la_ia_con_50_sigue_bloqueado(tmp_path):
    b = _bloqueos(CALIDAD_100, _piloto("REVISAR", 0.5), tmp_path)
    assert b == ["La confianza de la IA (50%) no supera el umbral del 85%"]


def test_corregido_a_mano_y_listo_la_confianza_no_bloquea(tmp_path):
    """El caso de la HUS0000570465."""
    assert _bloqueos(CALIDAD_100, _piloto("REVISAR", 0.5, a_mano=True), tmp_path) == []
    assert _bloqueos(CALIDAD_100, _piloto("CASI_LISTA", 0.7, a_mano=True), tmp_path) == []


def test_intervenir_bloquea_aunque_la_cifra_pase_del_85(tmp_path):
    """0,30 + 0,70 de probabilidad de ratificar = 1,0: antes el botón se abría."""
    b = _bloqueos(CALIDAD_100, _piloto("INTERVENIR", 1.0), tmp_path)
    assert len(b) == 1 and "intervenir antes de enviar" in b[0]
    assert _bloqueos(CALIDAD_100, _piloto("INTERVENIR", 0.3), tmp_path) == b
    # Corregido a mano y LISTO, tampoco bloquea.
    assert _bloqueos(CALIDAD_100, _piloto("INTERVENIR", 1.0, a_mano=True), tmp_path) == []


def test_lo_demas_sigue_igual(tmp_path):
    assert _bloqueos(CALIDAD_100, _piloto("LISTA_ENVIAR", 0.88), tmp_path) == []
    assert len(_bloqueos(CALIDAD_100, _piloto("CASI_LISTA", 0.7), tmp_path)) == 1
    # Sin la evaluación del piloto no se bloquea por confianza (como antes).
    assert _bloqueos(CALIDAD_100, None, tmp_path) == []
    # El hallazgo grave y la zona roja bloquean aunque se haya corregido a mano.
    grave = {
        "ok": False,
        "puntaje": 90,
        "hallazgos": [{"severidad": "alta", "titulo": "Cita falsa"}],
    }
    b = _bloqueos(grave, _piloto("REVISAR", 0.5, a_mano=True), tmp_path)
    assert b == ["Hallazgo grave del control de calidad: Cita falsa"]
    roja = {"ok": False, "puntaje": 40, "hallazgos": []}
    assert _bloqueos(roja, _piloto("REVISAR", 0.5, a_mano=True), tmp_path) == [
        "Calidad del dictamen 40/100 (zona roja)"
    ]


def test_el_aviso_dice_como_se_desbloquea():
    assert "Corríjalo con «✍ Corregir a mano» y vuelva a intentar" in PAGINA
    assert "Corrija el dictamen (re-analizar o editar)" not in PAGINA


# ═══════════════════════════════════════════════════════════════════════
#  2 · Quién cuenta como «corregido a mano y LISTO»
# ═══════════════════════════════════════════════════════════════════════


def _a_mano(glosa, *, listo: bool = True) -> None:
    revision = SimpleNamespace(
        motivos=[] if listo else ["Afirma lo que dice un documento que no se aportó"],
        faltan=[],
        dictamen=glosa.dictamen,
    )
    guardar_el_veredicto(glosa, revision, ORIGEN_A_MANO)


def _glosa(db, **kw) -> GlosaRecord:
    datos = dict(
        eps=_sanitas.ENTIDAD,
        factura=_sanitas.FACTURA,
        codigo_glosa="SO3601",
        valor_objetado=1_559_700.0,
        etapa="INICIAL",
        estado="RADICADA",
        texto_glosa_original="SO3601 SE OBJETA LA TOTALIDAD DE LA FACTURA",
        dictamen=ESCRITO,
    )
    datos.update(kw)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def test_la_glosa_corregida_a_mano_y_listo(db):
    g = _glosa(db)
    _a_mano(g)
    db.commit()
    assert rdc.corregido_a_mano_y_listo(db, g) is True


def test_no_listo_o_cambiada_despues_no_cuenta(db):
    g = _glosa(db)
    _a_mano(g, listo=False)
    db.commit()
    assert rdc.corregido_a_mano_y_listo(db, g) is False
    # LISTO, pero el escrito cambió después (otro análisis, Refinar…).
    h = _glosa(db)
    _a_mano(h)
    h.dictamen = ESCRITO + "<p>OTRO PÁRRAFO</p>"
    db.commit()
    assert vg.leer(h)["estado"] == vg.ESCRITO_CAMBIO
    assert rdc.corregido_a_mano_y_listo(db, h) is False


def test_la_que_dejo_lista_el_analisis_no_cuenta(db):
    g = _glosa(db)
    vg.guardar(g, SimpleNamespace(bloqueado_para_radicar=False), g.dictamen)
    db.commit()
    assert vg.leer(g)["estado"] == vg.LISTO
    assert rdc.corregido_a_mano_y_listo(db, g) is False


def _libro_con_conceptos(db, n: int = 3) -> tuple[GlosaRecord, list[GlosaRecord]]:
    """La glosa del libro con n renglones, cada uno contestado por su copia."""
    libro = _glosa(db, dictamen=None, valor_objetado=0.0)
    copias = []
    for i in range(n):
        c = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=_sanitas.FACTURA,
            codigo_glosa="SO3601",
            valor_objetado=100_000.0 + i,
            observacion_eps=f"SO3601 SERVICIO {i}",
            dictamen_html=ESCRITO,
        )
        db.add(c)
        db.commit()
        copias.append(
            _glosa(
                db, estado=rdc.OCULTA, responde_concepto_id=c.id, valor_objetado=c.valor_objetado
            )
        )
    return libro, copias


def _al_dia(db, libro) -> None:
    rdc.poner_al_dia(db, libro)
    db.commit()


def test_el_libro_con_todos_sus_conceptos_corregidos_a_mano(db):
    libro, copias = _libro_con_conceptos(db)
    for c in copias:
        _a_mano(c)
    db.commit()
    _al_dia(db, libro)
    assert vg.leer(libro)["estado"] == vg.LISTO
    assert vg.leer(libro)["origen"] == rdc.ORIGEN
    assert rdc.corregido_a_mano_y_listo(db, libro) is True
    # Y cada renglón, por su cuenta.
    assert all(rdc.corregido_a_mano_y_listo(db, c) for c in copias)


def test_el_libro_con_un_concepto_que_dejo_la_ia_no_cuenta(db):
    libro, copias = _libro_con_conceptos(db)
    for c in copias[:-1]:
        _a_mano(c)
    vg.guardar(copias[-1], SimpleNamespace(bloqueado_para_radicar=False), copias[-1].dictamen)
    db.commit()
    _al_dia(db, libro)
    assert vg.leer(libro)["estado"] == vg.LISTO  # el libro está LISTO…
    assert rdc.corregido_a_mano_y_listo(db, libro) is False  # …pero no todo es del gestor


def test_el_libro_con_un_concepto_no_listo_no_cuenta(db):
    libro, copias = _libro_con_conceptos(db)
    _a_mano(copias[0], listo=False)
    for c in copias[1:]:
        _a_mano(c)
    db.commit()
    _al_dia(db, libro)
    assert vg.leer(libro)["estado"] == vg.NO_LISTO
    assert rdc.corregido_a_mano_y_listo(db, libro) is False


# ═══════════════════════════════════════════════════════════════════════
#  3 · La evaluación del piloto lo dice a la página
# ═══════════════════════════════════════════════════════════════════════


def test_el_piloto_dice_si_se_corrigio_a_mano(db, client):
    g = _glosa(db)
    r = client.get(f"/autopilot/glosa/{g.id}")
    assert r.status_code == 200 and r.json()["corregido_a_mano_y_listo"] is False
    _a_mano(g)
    db.commit()
    r = client.get(f"/autopilot/glosa/{g.id}")
    assert r.status_code == 200 and r.json()["corregido_a_mano_y_listo"] is True
    # La confianza es la de siempre: no se toca, solo deja de bloquear en la página.
    assert isinstance(r.json()["confianza"], float)


def test_si_no_se_puede_mirar_el_candado_sigue_cerrado(db, client, monkeypatch):
    g = _glosa(db)
    _a_mano(g)
    db.commit()

    def _revienta(*_a, **_k):
        raise RuntimeError("la base no contestó")

    monkeypatch.setattr(rdc, "corregido_a_mano_y_listo", _revienta)
    r = client.get(f"/autopilot/glosa/{g.id}")
    assert r.status_code == 200 and r.json()["corregido_a_mano_y_listo"] is False
