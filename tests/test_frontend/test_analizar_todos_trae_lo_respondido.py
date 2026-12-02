"""«Analizar todos» trae como está lo que ya tiene respuesta, sin IA (01-12-2026).

Yesid, con la HUS0000577048 (PPL): «que analizar todos se salte los de la medica PORQUE YA
ESTA PERO QUE TRAIGA TODOS LOS CONCEPTOS DE LA BANDEJA DE UNA VEZ PARA NO TENER QUE DAR
VOLVER ANALIZAR A TODOS». Antes, «Analizar todos» volvía a pasar por la IA los renglones
que ya tenían la respuesta de la médica, y la cambiaba por la suya (5 minutos cada uno).

Corre el lote de la página en node, con el banco de
`test_analizar_todos_una_vez_por_glosa.py`: `GUARDADAS` es lo que el servidor dice que
ya está respondido (`POST /glosas/respuestas-guardadas`).
"""

from __future__ import annotations

from tests.test_frontend.test_analizar_todos_una_vez_por_glosa import CUATRO, _correr

ESC = """
  globalThis.escHtml = function(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); };
  globalThis.paParcialDeLaFila = function(k){ return (window._parciales || {})[k] || 0; };
"""


def _guardada(cid, glosa, **mas) -> str:
    x = {
        "concepto_id": cid,
        "glosa_id": glosa,
        "de_una_persona": True,
        "veredicto": "LISTO",
        "calificado_ahora": False,
        "motivos": [],
        "faltan": [],
        "valor_aceptado": 0,
        "dictamen_html": f"<div>RESPUESTA DE LA MÉDICA DEL RENGLÓN {cid}</div>",
    }
    x.update(mas)
    import json

    return json.dumps(x)


def _guion(*guardadas: str, antes: str = "") -> str:
    return (
        CUATRO
        + ESC
        + antes
        + "  GUARDADAS = ["
        + ", ".join(guardadas)
        + """];
  await responderTodosLosConceptos();
  await esperarQueTermine();
  var inf = informe();
  inf.leidos = LEIDOS;
  inf.avisos = AVISOS.slice();
  inf.items = (window._lote_resultados || []).map(function(r){
    return { n: r.n, guardado: !!r.guardado, glosa_id: r.glosa_id, bloqueado: r.bloqueado,
             dictamen: r.snap && r.snap.dictamen };
  });
  process.stdout.write(JSON.stringify(inf));
"""
    )


class TestTodoRespondido:
    """Los cuatro renglones ya tienen la respuesta de la médica: no se gasta IA."""

    def _r(self, tmp_path):
        return _correr(
            tmp_path,
            _guion(*(_guardada(c, 9100 + c) for c in (1, 2, 3, 4))),
        )

    def test_no_llama_a_la_ia(self, tmp_path):
        r = self._r(tmp_path)
        assert r["llamadas"] == []
        assert r["pedidos"] == []  # ni copia al grupo
        assert r["leidos"] == [[1, 2, 3, 4]]

    def test_trae_los_cuatro_con_su_respuesta(self, tmp_path):
        items = self._r(tmp_path)["items"]
        assert [x["n"] for x in items] == [1, 2, 3, 4]
        assert all(x["guardado"] for x in items)
        assert [x["glosa_id"] for x in items] == [9101, 9102, 9103, 9104]
        assert items[0]["dictamen"] == "<div>RESPUESTA DE LA MÉDICA DEL RENGLÓN 1</div>"

    def test_el_aviso_y_la_pantalla_lo_dicen(self, tmp_path):
        r = self._r(tmp_path)
        assert "4 ya tienen su respuesta guardada" in r["confirmar"][0]
        assert "No se analiza ninguno con IA" in r["confirmar"][0]
        assert "se trajeron como estaban, sin IA" in r["pantalla"]
        assert "La respuesta la escribió una persona" in r["pantalla"]
        assert "RESPUESTA DE LA MÉDICA DEL RENGLÓN 4" in r["pantalla"]
        assert set(r["estados"].values()) == {"listo"}


class TestUnaParte:
    def test_solo_analiza_lo_que_no_tiene_respuesta(self, tmp_path):
        """El CO0601 (renglón 3) tiene la respuesta de la médica; los tres CO0701 son la
        misma glosa y se analizan una sola vez (MG-24)."""
        r = _correr(tmp_path, _guion(_guardada(3, 9103)))
        assert r["llamadas"] == ["c1"]
        assert "1 ya tienen su respuesta guardada" in r["confirmar"][0]
        assert "serán 1 análisis" in r["confirmar"][0]
        assert [(x["n"], x["guardado"]) for x in r["items"]] == [(1, False), (3, True)]
        assert r["items"][1]["glosa_id"] == 9103
        # El grupo se copia a sus gemelos; el renglón 3 no se toca.
        assert r["pedidos"][-1]["cuerpo"]["conceptos"] == [2, 4]

    def test_lo_no_listo_se_trae_y_no_deja_marcar_respondida(self, tmp_path):
        g = [
            _guardada(
                c,
                9100 + c,
                veredicto="NO LISTO" if c == 2 else "LISTO",
                motivos=["falta el folio"] if c == 2 else [],
            )
            for c in (1, 2, 3, 4)
        ]
        r = _correr(tmp_path, _guion(*g))
        assert r["llamadas"] == []
        assert r["estados"]["2"] == "no_listo"
        assert [x["bloqueado"] for x in r["items"]] == [False, True, False, False]
        assert "NO LISTO PARA RADICAR" in r["pantalla"] and "falta el folio" in r["pantalla"]
        assert "No se puede marcar como RESPONDIDA" in r["pantalla"]

    def test_lo_que_el_gestor_cambio_de_accion_se_analiza(self, tmp_path):
        """El renglón 3 tiene una defensa guardada y el gestor lo marcó «✓ Aceptar
        100%» en la lista: ese sí va a la IA, con su acción nueva."""
        r = _correr(
            tmp_path,
            _guion(
                _guardada(3, 9103),
                antes="  window._concepto_modos = { c3: 'aceptar_total' };\n",
            ),
        )
        assert "c3" in r["llamadas"]
        assert all(not x["guardado"] for x in r["items"])


class TestSinSaberLoGuardado:
    def test_si_no_se_puede_leer_no_analiza_nada(self, tmp_path):
        guion = (
            CUATRO
            + ESC
            + """
  fetch = async function(url){
    if(url === '/glosas/respuestas-guardadas') return { ok: false, status: 500, json: async function(){ return { detail: 'caído' }; } };
    throw new Error('no debía pedir ' + url);
  };
  await responderTodosLosConceptos();
  process.stdout.write(JSON.stringify({ llamadas: LLAMADAS.slice(), avisos: AVISOS.slice(),
                                        lote: !!window._lote, confirmar: CONFIRMAR.slice() }));
"""
        )
        r = _correr(tmp_path, guion)
        assert r["llamadas"] == [] and r["lote"] is False and r["confirmar"] == []
        assert r["avisos"] == ["No se analizó nada"]
