"""El plazo del art. 57 de la Ley 1438 en el banco de plantillas y en el chat (02-12-2026).

Lo encontró la Fase 2 de la normativa (MG-36) al revisar la familia FA. La FA-G05 le
atribuía al art. 57 «30 DÍAS HÁBILES PARA FORMULAR LA GLOSA… 30 DÍAS HÁBILES PARA
RESOLVER», y la FA-G06 lo citaba entre comillas con «TREINTA (30)». El art. 57 dice
veinte (20), quince (15) y diez (10). El 30 era del art. 23 del Decreto 4747, que no se
compiló en el Decreto 780 (P-285). Se corrigió sin preguntar, por la regla «No inventar»
de `CLAUDE.md`, como el número del Decreto 1082 el 01-12-2026.

Las plantillas del banco le llegan a la IA como ejemplo, con prelación sobre las demás.
Por eso las dos viejas de la base del PC se cambian al arrancar, y un escrito que repita
el plazo errado no se sirve de ejemplo (`FRASES_RETIRADAS_DEL_BANCO`).

La respuesta rápida del chat sobre el art. 57 decía «30 días hábiles para que la EPS
responda» y «opera el silencio positivo». Ahora dice lo mismo que la de «plazo», con la
frase de MG-07, y también el resumen de la Ley 1438 en `normativa.py`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.services.few_shot_gold import FRASES_RETIRADAS_DEL_BANCO
from app.services.mapa_de_defensa import _plano
from app.services.normativa_completa import _TODAS_LAS_NORMAS as N

RAIZ = Path(__file__).resolve().parents[2]
ART_57 = N["LEY 1438 DE 2011"]["articulos"]["57"]["texto"]


def _banco() -> dict[str, dict]:
    datos = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    return {p["codigo_glosa"]: p for p in datos["plantillas"]}


def _como_estaba(argumento: str) -> str:
    """La plantilla como estaba antes del 02-12-2026 (así sigue en la base del PC
    hasta que el motor arranque con este cambio)."""
    return (
        argumento.replace("20 DÍAS HÁBILES PARA FORMULAR", "30 DÍAS HÁBILES PARA FORMULAR")
        .replace("10 DÍAS HÁBILES PARA RESOLVER", "30 DÍAS HÁBILES PARA RESOLVER")
        .replace(
            "LOS 20 DÍAS HÁBILES SIGUIENTES A LA RADICACIÓN",
            "LOS 30 DÍAS HÁBILES SIGUIENTES A LA RADICACIÓN",
        )
        .replace("VEINTE (20) DÍAS HÁBILES", "TREINTA (30) DÍAS HÁBILES")
    )


def _la_cita(argumento: str) -> str:
    return re.search(r'ESTABLECE: "([^"]+)"', argumento).group(1)


# ── 1. Lo que dice el art. 57 ──────────────────────────────────────────────
@pytest.mark.parametrize(
    "plazo", ["veinte (20) días hábiles", "quince (15) días hábiles", "diez (10) días hábiles"]
)
def test_el_art_57_cargado_trae_los_tres_plazos(plazo):
    assert plazo in ART_57
    assert "treinta (30)" not in ART_57


# ── 2. Las plantillas del banco ────────────────────────────────────────────
class TestElBanco:
    def test_la_fa_g05_dice_los_plazos_del_art_57(self):
        arg = _banco()["FA-G05"]["argumento"]
        assert (
            "EL ART. 57 LEY 1438 ESTABLECE: 20 DÍAS HÁBILES PARA FORMULAR LA GLOSA, 15 DÍAS "
            "HÁBILES PARA RESPONDER, 10 DÍAS HÁBILES PARA RESOLVER." in arg
        )

    def test_la_fa_g06_cuenta_los_20_dias(self):
        assert "POR FUERA DEL TÉRMINO DE LOS 20 DÍAS HÁBILES" in _banco()["FA-G06"]["argumento"]

    def test_la_cita_de_la_fa_g06_es_literal(self):
        assert _plano(_la_cita(_banco()["FA-G06"]["argumento"])) in _plano(ART_57)

    def test_la_cita_de_antes_no_lo_era(self):
        """El control: con «TREINTA (30)», la cita no estaba en el artículo."""
        vieja = _como_estaba(_banco()["FA-G06"]["argumento"])
        assert "TREINTA (30)" in vieja
        assert _plano(_la_cita(vieja)) not in _plano(ART_57)

    def test_ninguna_plantilla_le_da_30_dias_habiles_al_art_57(self):
        for codigo, p in _banco().items():
            texto = f"{p['titulo']} {p['argumento']}".upper()
            assert "30 DÍAS HÁBILES" not in texto, codigo
            assert "TREINTA (30) DÍAS HÁBILES" not in texto, codigo


# ── 3. La base del PC ──────────────────────────────────────────────────────
class TestLaBaseDelPC:
    @pytest.mark.parametrize("codigo", ["FA-G05", "FA-G06"])
    def test_al_arrancar_se_cambia_la_vieja_por_la_del_archivo(self, codigo):
        """La condición de `app/arranque/ciclo.py`: la de la base trae una frase
        retirada y la del archivo no."""
        nueva = _banco()[codigo]["argumento"]
        vieja = _como_estaba(nueva)
        assert vieja != nueva
        assert any(f in vieja.upper() for f in FRASES_RETIRADAS_DEL_BANCO)
        assert not any(f in nueva.upper() for f in FRASES_RETIRADAS_DEL_BANCO)

    def test_ninguna_plantilla_del_archivo_trae_una_frase_retirada_nueva(self):
        """Las dos frases nuevas solo estaban en la FA-G05 y la FA-G06 viejas."""
        nuevas = FRASES_RETIRADAS_DEL_BANCO[-2:]
        for codigo, p in _banco().items():
            assert not any(f in p["argumento"].upper() for f in nuevas), codigo


@pytest.fixture
def db():
    from app.core.tz import ahora_utc
    from app.database import Base
    from app.models.db import PlantillaGoldRecord

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for i, p in enumerate(x for x in _banco().values() if x["codigo_glosa"].startswith("FA")):
        s.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa=p["codigo_glosa"],
                tipo="PLANTILLA_HUS_BASE",
                titulo=p["titulo"],
                argumento=p["argumento"],
                usos=100 - i,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _servidas(db, vieja: str) -> list[str]:
    from app.core.tz import ahora_utc
    from app.models.db import PlantillaGoldRecord
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db.add(
        PlantillaGoldRecord(
            eps="GENERICO",
            codigo_glosa="FA-G05",
            tipo="PLANTILLA_HUS_BASE",
            titulo="la de la base del PC",
            argumento=vieja,
            usos=900,
            activa=1,
            creado_en=ahora_utc(),
        )
    )
    db.commit()
    # El banco FA solo se sirve cuando la glosa objeta la forma de la factura o los
    # términos (`objecion_fa_que_no_es_de_forma`, 30-09-2026): justo donde van estas dos.
    glosa = "FA0101 - GLOSA POR TÉRMINOS: LA RADICACIÓN DE LA FACTURA NO CUMPLE"
    return [
        e["argumento"] for e in obtener_ejemplos_gold(db, "NUEVA EPS", "FA0101", texto_glosa=glosa)
    ]


class TestElEjemploParaLaIA:
    def test_la_fa_g05_vieja_no_se_sirve(self, db):
        servidas = _servidas(db, _como_estaba(_banco()["FA-G05"]["argumento"]))
        assert servidas, "las demás del banco sí se sirven"
        assert not any("30 DÍAS HÁBILES" in a for a in servidas)

    def test_control_la_misma_sin_el_plazo_errado_si_se_sirve(self, db):
        """Lo que la saca es la frase retirada, no otra cosa: con el plazo bien, la de la
        base (con más usos) sí llega."""
        servidas = _servidas(db, _banco()["FA-G05"]["argumento"] + " ")
        assert any("20 DÍAS HÁBILES PARA FORMULAR LA GLOSA" in a for a in servidas)


# ── 4. El chat y el resumen de la Ley 1438 ─────────────────────────────────
@pytest.mark.parametrize(
    "pregunta", ["¿Qué es el art. 57 de la Ley 1438?", "explícame el 57 de la ley 1438"]
)
def test_el_chat_da_los_plazos_del_art_57_sin_el_silencio(pregunta):
    from app.api.routers.chat_glosa import _respuesta_rapida

    glosa = SimpleNamespace(
        codigo_glosa="FA0101", eps="NUEVA EPS", valor_objetado=100000, dictamen="", id=1
    )
    r = _respuesta_rapida(pregunta, glosa)
    for plazo in ("20 días hábiles", "15 días hábiles", "10 días hábiles"):
        assert plazo in r
    assert "30 días" not in r
    assert "silencio" not in r.lower()
    assert "Superintendencia Nacional de Salud" in r


def test_el_resumen_de_la_ley_1438():
    from app.services.normativa import NORMAS_VIGENTES

    resumen = NORMAS_VIGENTES["LEY 1438/2011"]["resumen"]
    assert "20 días hábiles para que la EPS formule glosas" in resumen
    assert "30 días" not in resumen
