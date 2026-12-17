"""SIMED (Dispensario) desde «Marcar radicada» de la Bandeja (03-12-2026, G-59).

Yesid, 01-12-2026, con la HUS0000568991: «no me mande a subir nada a mano o desde otra
parte que no sea en la bandeja del motor». Como FOMAG, el robot de SIMED escribe la
respuesta: cada objeción con el escrito del motor, aceptado 0 y el PDF radicable, y
después el botón verde.

Dos clases de pruebas:
- el motor: SIMED escribe la respuesta, la ventana trae su robot y el robot recibe los
  renglones;
- el robot (`tools/radicar_glosas_simed.py`) con las pantallas del SIMED imitadas: qué
  revisa antes de tocar el portal, cómo empareja cada objeción con su renglón, que no
  guarda nada antes de avisar al motor, y el ensayo que no confirma.

Mandamiento 12: esto prueba la lógica. Que encaja con el SIMED de verdad lo dicen el
ensayo y el piloto de una factura en el PC.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.services import bots_hus
from app.services import radicacion_eps as svc
from app.services import robot_desde_la_ventana as rv
from tests.test_api.test_robot_de_fomag_en_el_motor import ESCRITO_TA, _concepto, _libro

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicador_comun as rc  # noqa: E402
import radicar_glosas_simed as rad  # noqa: E402
import responder_glosas_simed as simed  # noqa: E402


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


def _dispensario(db, **kw):
    """Una glosa del Dispensario con su concepto contestado: lista para el robot."""
    kw.setdefault("eps", "DISPENSARIO MEDICO BUCARAMANGA")
    kw.setdefault("factura", "HUS0000568991")
    libro = _libro(db, **kw)
    _concepto(
        db,
        libro,
        codigo="TA0201",
        cups="890282H",
        desc="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA",
        valor=117300.0,
        escrito=ESCRITO_TA,
    )
    return libro


# ─── El motor ───────────────────────────────────────────────────────────────


def test_simed_escribe_la_respuesta():
    assert "SIMED" in svc.PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
    assert svc.BOT_DEL_PORTAL["SIMED"] == "simed-radicar"


def test_la_ventana_trae_el_robot_del_simed(db):
    r = rv.robot_de_la_glosa(db, _dispensario(db))
    assert r["portal"] == "SIMED" and r["bot_id"] == "simed-radicar"
    assert r["nombre"] == "SIMED (Dispensario)" and r["ensayo"] is True
    assert "SIMED_USER" in r["persona"] and "nota crédito" in r["persona"]


def test_el_robot_recibe_un_renglon_por_concepto(db):
    libro = _dispensario(db)
    datos = svc.lo_que_lleva_el_robot(db, libro, "SIMED")
    (renglon,) = datos["renglones"]
    assert renglon["codigo_glosa"] == "TA0201" and renglon["valor_objetado"] == 117300.0
    assert renglon["codigo_respuesta"] == "RE9901" and renglon["valor_aceptado"] == 0
    assert renglon["texto"].startswith("ESE HUS NO ACEPTA LA GLOSA TA0201")
    assert renglon["motivo"] == ""


@pytest.fixture
def gestor(db):
    from app.models.db import UsuarioRecord

    u = UsuarioRecord(email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR", activo=1)
    db.add(u)
    db.commit()
    return u


def test_la_ventana_le_pide_al_robot_del_simed_esa_glosa(db, gestor):
    import json

    from app.models.db import RadicacionEpsRecord, TrabajoBotRecord

    libro = _dispensario(db, auditor_email=gestor.email)
    r = rv.pedir_al_robot(db, libro, gestor, "GI-33-5900-2026")
    assert r["portal"] == "SIMED" and r["gi"] == "GI-33-5900-2026"
    fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
    assert fila.portal == "SIMED"
    t = db.get(TrabajoBotRecord, r["trabajo_id"])
    assert t.bot_id == "simed-radicar"
    assert bots_hus.armar_argumentos(
        bots_hus.obtener("simed-radicar"), json.loads(t.parametros)
    ) == [
        "--limite",
        "1",
    ]


def test_el_ensayo_del_simed_va_con_su_factura(db, gestor):
    import json

    from app.models.db import RadicacionEpsRecord, TrabajoBotRecord

    libro = _dispensario(db, auditor_email=gestor.email)
    r = rv.pedir_al_robot(db, libro, gestor, None, ensayo=True)
    assert db.query(RadicacionEpsRecord).count() == 0
    datos = json.loads(db.get(TrabajoBotRecord, r["trabajo_id"]).parametros)
    assert bots_hus.armar_argumentos(bots_hus.obtener("simed-radicar"), datos) == [
        "--ensayo",
        "--factura",
        "HUS0000568991",
    ]


def test_el_catalogo_trae_el_ensayo_del_simed():
    bot = bots_hus.obtener("simed-radicar")
    banderas = {c.bandera for c in bot.campos}
    assert {"--ensayo", "--factura"} <= banderas
    assert "ensayo" in bot.riesgo.lower() and "PILOTO" in bot.riesgo


# ─── El robot: lo que revisa antes de tocar el portal ───────────────────────


def _renglon(valor=117300.0, texto="ESE HUS NO ACEPTA LA GLOSA TA0201.", **kw) -> dict:
    base = {
        "concepto_id": 1,
        "codigo_glosa": "TA0201",
        "valor_objetado": valor,
        "valor_aceptado": 0.0,
        "codigo_respuesta": "RE9901",
        "texto": texto,
        "motivo": "",
    }
    base.update(kw)
    return base


class TestRevisarRenglones:
    def test_el_escrito_queda_como_lo_pide_el_simed(self):
        (escrito,) = rad.revisar_renglones(
            [_renglon(texto="ESE HUS NO ACEPTA LA GLOSA TA0201 (RESOLUCIÓN 2284 DE 2023); Ñ.")]
        )
        assert escrito.detalle == "ESE HUS NO ACEPTA LA GLOSA TA0201 RESOLUCION 2284 DE 2023 N"
        assert escrito.objetado == 117300

    @pytest.mark.parametrize(
        ("renglon", "dice"),
        [
            (_renglon(motivo="no tiene respuesta en el motor"), "no tiene respuesta en el motor"),
            (_renglon(texto="  "), "no tiene escrito"),
            (_renglon(valor_aceptado=1700.0), "nota crédito"),
            (_renglon(texto="—¿?—"), "queda vacío"),
            (_renglon(texto="A " * 2001), "4.000"),
            (_renglon(valor=None), "no trae su valor objetado"),
        ],
    )
    def test_lo_que_no_deja_radicar_solo(self, renglon, dice):
        with pytest.raises(rc.RequierePersona, match=dice):
            rad.revisar_renglones([renglon])

    def test_sin_renglones(self):
        with pytest.raises(rc.RequierePersona, match="ningún renglón"):
            rad.revisar_renglones([])


# ─── El robot: emparejar cada objeción con su renglón ───────────────────────


def _escritos(*valores_y_textos):
    return rad.revisar_renglones([_renglon(valor=v, texto=t) for v, t in valores_y_textos])


def _ob(num, objetado, contestada=False):
    return rad.ObjecionDelSimed(num=num, objetado=objetado, contestada=contestada)


class TestEmparejar:
    def test_por_el_valor_aunque_el_orden_sea_otro(self):
        escritos = _escritos((38300, "TEXTO A"), (254500, "TEXTO B"))
        pares = rad.emparejar([_ob(1, 254500), _ob(2, 38300)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [(1, "TEXTO B"), (2, "TEXTO A")]

    def test_valores_iguales_con_el_mismo_escrito_da_igual(self):
        escritos = _escritos((38300, "MISMO"), (38300, "MISMO"))
        pares = rad.emparejar([_ob(1, 38300), _ob(2, 38300)], escritos)
        assert [o.num for o, _ in pares] == [1, 2]

    @pytest.mark.parametrize(
        ("objeciones", "escritos", "dice"),
        [
            ([], [(38300, "A")], "no muestra objeciones"),
            ([_ob(1, 38300, contestada=True)], [(38300, "A")], "ya tiene 1 objeción"),
            ([_ob(1, 38300), _ob(2, 100)], [(38300, "A")], "2 objeción"),
            ([_ob(1, 999)], [(38300, "A")], "no está entre los renglones"),
            ([_ob(1, None)], [(38300, "A")], "No pude leer el valor"),
            (
                [_ob(1, 38300), _ob(2, 38300)],
                [(38300, "A"), (38300, "B")],
                "escritos distintos",
            ),
        ],
    )
    def test_si_no_cuadra_no_adivina(self, objeciones, escritos, dice):
        with pytest.raises(rc.RequierePersona, match=dice):
            rad.emparejar(objeciones, _escritos(*escritos))


class TestElSimedPartioRenglones:
    """16-12-2026, HUS0000583503: el SIMED mostró 16 objeciones y el motor tenía 13
    renglones. Si el Dispensario partió renglones y la plata cuadra, cada parte va con el
    escrito de su renglón; si queda duda, no se adivina."""

    def test_las_partes_de_un_renglon_llevan_su_escrito(self):
        escritos = _escritos((38300, "TEXTO A"), (254500, "TEXTO B"))
        pares = rad.emparejar([_ob(1, 30000), _ob(2, 254500), _ob(3, 8300)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [
            (1, "TEXTO A"),
            (2, "TEXTO B"),
            (3, "TEXTO A"),
        ]

    def test_renglones_iguales_con_el_mismo_escrito_no_estorban(self):
        escritos = _escritos((200, "MISMO"), (200, "MISMO"), (50, "OTRO"))
        pares = rad.emparejar([_ob(1, 100), _ob(2, 100), _ob(3, 200), _ob(4, 50)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [
            (1, "MISMO"),
            (2, "MISMO"),
            (3, "MISMO"),
            (4, "OTRO"),
        ]

    def test_dos_maneras_de_repartir_las_desempata_el_orden_del_motor(self):
        """17-12-2026: de las dos maneras que cuadran con la plata, una sola va en el orden
        del motor (el del detalle del DGH, que es el del SIMED)."""
        escritos = _escritos((200, "A"), (200, "B"))
        pares = rad.emparejar([_ob(1, 100), _ob(2, 100), _ob(3, 200)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [(1, "A"), (2, "A"), (3, "B")]

    def test_si_ninguna_manera_va_en_el_orden_no_se_adivina(self):
        escritos = _escritos((100, "A"), (100, "B"))
        with pytest.raises(rc.RequierePersona, match="no se sabe qué va"):
            rad.emparejar([_ob(1, 60), _ob(2, 100), _ob(3, 40)], escritos)

    def test_la_hus0000583503_del_dispensario(self, caplog):
        """17-12-2026, el ensayo de la HUS0000583503 (trabajo #74): el SIMED mostró 16
        objeciones (la #4 no está) y el motor tenía 13 renglones. El TA0801 de $ 16.152 va
        en las #12 a #15 ($ 4.038 cada una), y los dos renglones de $ 1.418.516, con
        escritos distintos, en la #7 y la #8 en el orden del motor."""
        simed = [
            (1, 849931),
            (2, 27901),
            (3, 890703),
            (5, 1418514),
            (6, 1329858),
            (7, 1418516),
            (8, 1418516),
            (9, 730070),
            (10, 157524),
            (11, 440032),
            (12, 4038),
            (13, 4038),
            (14, 4038),
            (15, 4038),
            (16, 21873),
            (17, 160330),
        ]
        motor = [
            (849931, "CL0101"),
            (27901, "TA0101 PRIMERO"),
            (890703, "TA0101 SEGUNDO"),
            (1418514, "TA5801 PRIMERO"),
            (1329858, "TA5801 SEGUNDO"),
            (1418516, "TA5801 TERCERO"),
            (1418516, "TA5801 CUARTO"),
            (730070, "TA5801 QUINTO"),
            (157524, "TA5801 SEXTO"),
            (440032, "TA5801 SEPTIMO"),
            (16152, "TA0801 PRIMERO"),
            (21873, "TA0201"),
            (160330, "TA0801 SEGUNDO"),
        ]
        caplog.set_level("INFO", logger="radicador")
        pares = rad.emparejar([_ob(n, v) for n, v in simed], _escritos(*motor))
        assert [(o.num, e.detalle) for o, e in pares] == [
            (1, "CL0101"),
            (2, "TA0101 PRIMERO"),
            (3, "TA0101 SEGUNDO"),
            (5, "TA5801 PRIMERO"),
            (6, "TA5801 SEGUNDO"),
            (7, "TA5801 TERCERO"),
            (8, "TA5801 CUARTO"),
            (9, "TA5801 QUINTO"),
            (10, "TA5801 SEXTO"),
            (11, "TA5801 SEPTIMO"),
            (12, "TA0801 PRIMERO"),
            (13, "TA0801 PRIMERO"),
            (14, "TA0801 PRIMERO"),
            (15, "TA0801 PRIMERO"),
            (16, "TA0201"),
            (17, "TA0801 SEGUNDO"),
        ]
        assert "una sola va en el orden del motor" in caplog.text

    def test_si_los_totales_no_cuadran_dice_las_dos_listas(self):
        escritos = _escritos((38300, "A"))
        with pytest.raises(rc.RequierePersona) as e:
            rad.emparejar([_ob(1, 38300), _ob(7, 5000)], escritos)
        dice = str(e.value)
        assert "En el SIMED: #1 $ 38.300; #7 $ 5.000 (total $ 43.300)" in dice
        assert "(total $ 38.300)" in dice

    def test_si_las_partes_no_suman_ningun_renglon_no_se_adivina(self):
        escritos = _escritos((300, "A"), (300, "B"))
        with pytest.raises(rc.RequierePersona, match="3 objeción"):
            rad.emparejar([_ob(1, 250), _ob(2, 250), _ob(3, 100)], escritos)


# ─── El robot: radicar con las pantallas del SIMED imitadas ─────────────────


class PortalImitado:
    """Anota cada paso que el robot da en el SIMED, en orden."""

    def __init__(self, monkeypatch, tmp_path, grilla, envio="OK", no_pendiente=False):
        self.pasos: list[str] = []
        self.escrito: dict[int, tuple[int, str]] = {}
        self.grilla = grilla
        self.tmp_path = tmp_path
        pdf = tmp_path / "HUS0000568991.pdf"
        pdf.write_bytes(b"%PDF-1.4 radicable")

        def paso(nombre, valor=None):
            def f(*a, **k):
                self.pasos.append(nombre)
                return valor

            return f

        def abrir_factura(page, corta):
            self.pasos.append("abrir_factura")
            if no_pendiente:
                raise simed.FacturaNoPendiente("no está en la grilla de pendientes")

        def abrir_modal(page, num, rehacer=False, objetado=None):
            self.pasos.append(f"abrir_modal#{num}")
            return f"ventanita#{num}"

        def llenar(ctx, page, aceptado, detalle):
            self.pasos.append(f"llenar:{ctx}")
            self.escrito[int(ctx.split("#")[1])] = (aceptado, detalle)

        def subir(ctx, page, archivos):
            self.pasos.append(f"subir:{ctx}:{[Path(a).name for a in archivos]}")
            return ""

        def enviar(page, corta, ev=None):
            self.pasos.append("boton_verde")
            (Path(ev) / f"HUS{corta}_20261203_101010.png").write_bytes(b"png")
            return envio

        for nombre, f in (
            ("ir_a_respuesta_glosa_web", paso("ir")),
            ("filtrar_por_factura", paso("filtrar")),
            ("abrir_factura", abrir_factura),
            ("abrir_modal_objecion", abrir_modal),
            ("llenar_informacion_glosa", llenar),
            ("subir_soportes_modal", subir),
            ("confirmar_modal", lambda ctx, page: self.pasos.append(f"confirmar:{ctx}")),
            ("confirmar_form_principal", paso("confirmar_form")),
            ("enviar_finalizar", enviar),
            ("_cerrar_popup_forzado", paso("cerrar_sin_confirmar")),
            (
                "_screenshot_evidencia",
                lambda page, corta, ev, sufijo="": self._foto(ev, corta, sufijo),
            ),
        ):
            monkeypatch.setattr(simed, nombre, f)
        monkeypatch.setattr(rad, "leer_objeciones", lambda page: self._grilla())
        monkeypatch.setattr(rad, "_la_cola", lambda: _ColaFalsa())
        monkeypatch.setattr(
            rad, "bajar_pdf_radicable", lambda cola, gid, factura, carpeta: self._pdf(pdf)
        )
        rad.radicar.evidencias = str(tmp_path / "evidencias")

    def _grilla(self):
        self.pasos.append("leer_grilla")
        return self.grilla

    def _pdf(self, pdf):
        self.pasos.append("bajar_pdf")
        return pdf

    def _foto(self, ev, corta, sufijo):
        ruta = Path(ev) / f"HUS{corta}_{sufijo}.png"
        ruta.write_bytes(b"png")
        return ruta


class _ColaFalsa:
    def cerrar(self):
        pass


def _fila(*renglones):
    return {"glosa_id": 7, "factura": "HUS0000568991", "renglones": list(renglones)}


def test_escribe_cada_objeccion_y_avisa_antes_de_guardar(monkeypatch, tmp_path):
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 254500), _ob(2, 38300)])
    avisos = []

    def avisar():
        avisos.append(len(imitado.pasos))
        imitado.pasos.append("AVISO")

    radicado, comprobante = rad.radicar(
        object(),
        _fila(_renglon(valor=38300, texto="TEXTO, DE A."), _renglon(valor=254500, texto="TEXTO B")),
        avisar,
    )
    assert radicado == "SIMED-568991" and comprobante.endswith(".png")
    pasos = imitado.pasos
    # Antes de avisar no se sube ni se confirma nada.
    primer_aviso = pasos.index("AVISO")
    assert not any(p.startswith(("subir", "confirmar", "boton")) for p in pasos[:primer_aviso])
    assert pasos[:6] == [
        "bajar_pdf",
        "ir",
        "filtrar",
        "abrir_factura",
        "leer_grilla",
        "abrir_modal#1",
    ]
    # Cada objeción con su escrito, limpio, y aceptado 0; el PDF radicable en cada una.
    assert imitado.escrito == {1: (0, "TEXTO B"), 2: (0, "TEXTO DE A")}
    assert "subir:ventanita#1:['HUS0000568991.pdf']" in pasos
    assert pasos[-2:] == ["confirmar_form", "boton_verde"]


def test_si_acepta_plata_no_toca_el_portal(monkeypatch, tmp_path):
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)])
    with pytest.raises(rc.RequierePersona, match="nota crédito"):
        rad.radicar(object(), _fila(_renglon(valor_aceptado=500.0)), lambda: None)
    assert imitado.pasos == []


def test_la_factura_que_no_esta_pendiente_la_mira_una_persona(monkeypatch, tmp_path):
    PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)], no_pendiente=True)
    with pytest.raises(rc.RequierePersona, match="no está pendiente en el SIMED"):
        rad.radicar(object(), _fila(_renglon()), lambda: None)


def test_si_el_portal_no_confirma_queda_dudosa(monkeypatch, tmp_path):
    PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)], envio="NO_CONFIRMADA")
    with pytest.raises(RuntimeError, match="no confirmó el envío"):
        rad.radicar(object(), _fila(_renglon()), lambda: None)


def test_sin_renglones_hace_lo_de_antes(monkeypatch, tmp_path):
    """Un motor anterior al 03-12-2026 no manda renglones: solo el botón verde."""
    imitado = PortalImitado(monkeypatch, tmp_path, [])
    radicado, _ = rad.radicar(object(), {"factura": "HUS0000568991"})
    assert radicado == "SIMED-568991"
    assert imitado.pasos == ["abrir_factura", "boton_verde"]


# ─── El ensayo: llena y no confirma ─────────────────────────────────────────


def test_el_ensayo_llena_la_primera_y_sale_sin_confirmar(monkeypatch, tmp_path):
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)])
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    evidencias = tmp_path / "evidencias"
    codigo = rad.ensayar(pagina, _fila(_renglon(texto="TEXTO DEL ENSAYO")), evidencias)
    assert codigo == 0
    assert "cerrar_sin_confirmar" in imitado.pasos
    assert not any(p.startswith(("subir", "confirmar", "boton")) for p in imitado.pasos)
    txt = (evidencias / "ENSAYO_SIMED_568991_lo_que_va.txt").read_text(encoding="utf-8")
    assert "Objeción #1" in txt and "TEXTO DEL ENSAYO" in txt


def test_el_ensayo_avisa_si_el_simed_guardo_algo(monkeypatch, tmp_path):
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)])
    lecturas = iter([[_ob(1, 117300)], [_ob(1, 117300, contestada=True)]])
    monkeypatch.setattr(rad, "leer_objeciones", lambda page: next(lecturas))
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    assert rad.ensayar(pagina, _fila(_renglon()), tmp_path / "evidencias") == 1
    assert "cerrar_sin_confirmar" in imitado.pasos


def test_el_ensayo_necesita_la_factura(capsys):
    assert rad.main(["--ensayo"]) == 2
    assert "--factura" in capsys.readouterr().err


def test_el_texto_que_el_portal_corta_va_a_una_persona_sin_guardar(monkeypatch, tmp_path):
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)])

    def corta(ctx, page, aceptado, detalle):
        imitado.pasos.append("llenar")
        raise simed.TextoCortado("el portal dejó 3.000 de 3.500 letras")

    monkeypatch.setattr(simed, "llenar_informacion_glosa", corta)
    avisos = []
    with pytest.raises(rc.RequierePersona, match="Objeción #1: el portal dejó"):
        rad.radicar(object(), _fila(_renglon()), lambda: avisos.append(1))
    assert avisos == []  # no se avisó: no se guardó nada
    assert "cerrar_sin_confirmar" in imitado.pasos
    assert not any(p.startswith(("subir", "confirmar", "boton")) for p in imitado.pasos)
