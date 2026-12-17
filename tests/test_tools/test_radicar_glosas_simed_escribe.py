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
            ([_ob(1, 38300), _ob(2, 100)], [(38300, "A")], "2 objeción"),
            ([_ob(1, 999)], [(38300, "A")], "no está entre los renglones"),
            ([_ob(1, None)], [(38300, "A")], "No pude leer el valor"),
            (
                # Dos del mismo valor con escritos distintos, y la plata no va en el orden
                # del motor (la #2 vale $ 100 y el segundo renglón $ 38.300).
                [_ob(1, 38300), _ob(2, 100), _ob(3, 38300)],
                [(38300, "A"), (38300, "B"), (100, "C")],
                "escritos distintos",
            ),
        ],
    )
    def test_si_no_cuadra_no_adivina(self, objeciones, escritos, dice):
        with pytest.raises(rc.RequierePersona, match=dice):
            rad.emparejar(objeciones, _escritos(*escritos))


class TestUnoAUnoEnSuLugar:
    """17-12-2026 (lo propuso Claude, G-75): el SIMED y el motor tienen las mismas
    objeciones, pero dos renglones valen lo mismo con escritos distintos. Si toda la plata
    cuadra en el orden del motor (el del detalle del DGH, que es el del SIMED), cada
    objeción va con el renglón de su lugar; si no, no se adivina."""

    def test_dos_del_mismo_valor_van_cada_uno_en_su_lugar(self, caplog):
        escritos = _escritos((38300, "A"), (38300, "B"))
        caplog.set_level("INFO", logger="radicador")
        pares = rad.emparejar([_ob(1, 38300), _ob(2, 38300)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [(1, "A"), (2, "B")]
        assert "cada objeción va con el renglón de su lugar" in caplog.text

    def test_con_numeros_saltados_y_el_empate_al_final(self):
        # La grilla del SIMED puede saltarse un número (en la HUS0000583503 no estaba la #4).
        escritos = _escritos((500, "X"), (900, "Y"), (700, "Z"), (700, "W"))
        objeciones = [_ob(1, 500), _ob(3, 900), _ob(5, 700), _ob(6, 700)]
        pares = rad.emparejar(objeciones, escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [
            (1, "X"),
            (3, "Y"),
            (5, "Z"),
            (6, "W"),
        ]

    def test_sin_empate_queda_igual_que_por_el_valor(self, caplog):
        # La plata en otro orden y sin empates: se empareja por el valor, como siempre.
        escritos = _escritos((38300, "A"), (254500, "B"), (38300, "A"))
        caplog.set_level("INFO", logger="radicador")
        pares = rad.emparejar([_ob(1, 254500), _ob(2, 38300), _ob(3, 38300)], escritos)
        assert [(o.num, e.detalle) for o, e in pares] == [(1, "B"), (2, "A"), (3, "A")]
        assert "su lugar" not in caplog.text

    def test_si_la_plata_no_va_en_su_lugar_dice_las_dos_listas(self):
        escritos = _escritos((38300, "A"), (38300, "B"), (100, "C"))
        with pytest.raises(rc.RequierePersona) as e:
            rad.emparejar([_ob(1, 38300), _ob(2, 100), _ob(3, 38300)], escritos)
        dice = str(e.value)
        assert "no cuadra en el orden del motor" in dice
        assert "En el SIMED: #1 $ 38.300; #2 $ 100; #3 $ 38.300" in dice

    def test_si_falta_un_valor_del_simed_no_se_adivina(self):
        escritos = _escritos((38300, "A"), (38300, "B"))
        with pytest.raises(rc.RequierePersona, match="No pude leer el valor"):
            rad.emparejar([_ob(1, 38300), _ob(2, None)], escritos)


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
    """Anota cada paso que el robot da en el SIMED, en orden.

    `subidas` dice qué pasa con el PDF de cada objeción («subido», «ya estaba» o una
    excepción); `guardado` es lo que el SIMED ya tiene en las contestadas: (escrito,
    aceptado)."""

    def __init__(
        self,
        monkeypatch,
        tmp_path,
        grilla,
        envio="OK",
        no_pendiente=False,
        subidas=None,
        guardado=None,
    ):
        self.pasos: list[str] = []
        self.escrito: dict[int, tuple[int, str]] = {}
        self.grilla = grilla
        self.tmp_path = tmp_path
        self.subidas = subidas or {}
        self.guardado = guardado or {}
        pdf = tmp_path / "HUS0000568991.pdf"
        pdf.write_bytes(b"%PDF-1.4 radicable")
        self.pdf = pdf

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

        def subir(page, ctx, pdf, solo_a_la_cola=False):
            self.pasos.append(f"subir:{ctx}:{Path(pdf).name}" + (":cola" if solo_a_la_cola else ""))
            que = self.subidas.get(int(ctx.split("#")[1]), "subido")
            if isinstance(que, Exception):
                raise que
            return "en la cola" if solo_a_la_cola else que

        def guardado_en_el_simed(ctx, page):
            self.pasos.append(f"leer:{ctx}")
            return self.guardado.get(int(ctx.split("#")[1]), ("", 0))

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
        monkeypatch.setattr(rad, "subir_el_pdf", subir)
        monkeypatch.setattr(rad, "lo_que_tiene_el_simed", guardado_en_el_simed)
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
    # Antes de avisar no se confirma nada. 17-12-2026: el aviso va justo antes del primer
    # «Confirmar», con el PDF ya subido: subirlo no guarda nada en el SIMED.
    primer_aviso = pasos.index("AVISO")
    assert not any(p.startswith(("confirmar", "boton")) for p in pasos[:primer_aviso])
    assert pasos[primer_aviso - 1] == "subir:ventanita#1:HUS0000568991.pdf"
    assert pasos[primer_aviso + 1] == "confirmar:ventanita#1"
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
    assert "subir:ventanita#2:HUS0000568991.pdf" in pasos
    assert pasos[-2:] == ["confirmar_form", "boton_verde"]


# ─── 17-12-2026, HUS0000583503 (trabajo #76): el PDF que no subió ────────────


def test_si_el_pdf_no_sube_no_confirma_ni_avisa(monkeypatch, tmp_path):
    """En la #1 el PDF no subió y el robot confirmó igual. Ahora cierra sin «Confirmar»
    y no avisa: no se guardó nada y la glosa vuelve a la cola."""
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 117300)],
        subidas={1: rad.NoSubioElPdf("el cargador no tomó HUS0000568991.pdf")},
    )
    avisos = []
    with pytest.raises(RuntimeError) as e:
        rad.radicar(object(), _fila(_renglon()), lambda: avisos.append(1))
    dice = str(e.value)
    assert "El PDF de la objeción #1 no subió (el cargador no tomó" in dice
    assert "No se confirmó esa objeción" in dice and "SIN_PDF_1" in dice
    assert avisos == []
    assert "cerrar_sin_confirmar" in imitado.pasos
    assert not any(p.startswith(("confirmar", "boton")) for p in imitado.pasos)


def test_si_el_pdf_no_sube_en_la_segunda_la_primera_ya_quedo(monkeypatch, tmp_path):
    """La #1 sí quedó: el aviso ya se dio y la glosa queda dudosa, para retomarla."""
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 254500), _ob(2, 38300)],
        subidas={2: rad.NoSubioElPdf("no terminó de subir")},
    )
    avisos = []
    with pytest.raises(RuntimeError, match="objeción #2 no subió"):
        rad.radicar(
            object(),
            _fila(_renglon(valor=38300, texto="TEXTO A"), _renglon(valor=254500, texto="TEXTO B")),
            lambda: avisos.append(1),
        )
    assert avisos == [1]
    assert "confirmar:ventanita#1" in imitado.pasos
    assert "confirmar:ventanita#2" not in imitado.pasos
    assert "boton_verde" not in imitado.pasos


def test_retoma_la_contestada_con_el_escrito_del_motor(monkeypatch, tmp_path):
    """La #1 quedó contestada sin el PDF: el robot no la vuelve a escribir, le sube el
    PDF, la confirma y sigue con las demás."""
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 254500, contestada=True), _ob(2, 38300)],
        guardado={1: ("texto  b", 0)},
    )
    avisos = []

    def avisar():
        avisos.append(1)
        imitado.pasos.append("AVISO")

    radicado, _ = rad.radicar(
        object(),
        _fila(_renglon(valor=38300, texto="TEXTO A"), _renglon(valor=254500, texto="TEXTO B")),
        avisar,
    )
    assert radicado == "SIMED-568991"
    pasos = imitado.pasos
    assert "leer:ventanita#1" in pasos and "llenar:ventanita#1" not in pasos
    assert pasos.index("subir:ventanita#1:HUS0000568991.pdf") < pasos.index("AVISO")
    assert pasos.index("AVISO") < pasos.index("confirmar:ventanita#1")
    assert "llenar:ventanita#2" in pasos and "confirmar:ventanita#2" in pasos
    assert pasos[-2:] == ["confirmar_form", "boton_verde"]


def test_la_contestada_que_ya_tiene_el_pdf_no_se_vuelve_a_guardar(monkeypatch, tmp_path):
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 254500, contestada=True), _ob(2, 38300)],
        guardado={1: ("TEXTO B", 0)},
        subidas={1: "ya estaba"},
    )
    rad.radicar(
        object(),
        _fila(_renglon(valor=38300, texto="TEXTO A"), _renglon(valor=254500, texto="TEXTO B")),
        lambda: None,
    )
    assert "confirmar:ventanita#1" not in imitado.pasos
    assert "cerrar_sin_confirmar" in imitado.pasos
    assert "confirmar:ventanita#2" in imitado.pasos and imitado.pasos[-1] == "boton_verde"


@pytest.mark.parametrize(
    ("guardado", "dice"),
    [
        (("OTRO ESCRITO DE UNA PERSONA", 0), "con otro escrito, no con el del motor"),
        (("TEXTO B", 5000), "y \\$ 5.000 aceptados"),
    ],
)
def test_la_contestada_por_otro_la_mira_una_persona(monkeypatch, tmp_path, guardado, dice):
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 254500, contestada=True), _ob(2, 38300)],
        guardado={1: guardado},
    )
    avisos = []
    with pytest.raises(rc.RequierePersona, match=dice):
        rad.radicar(
            object(),
            _fila(_renglon(valor=38300, texto="TEXTO A"), _renglon(valor=254500, texto="TEXTO B")),
            lambda: avisos.append(1),
        )
    assert avisos == []
    assert "cerrar_sin_confirmar" in imitado.pasos
    assert not any(p.startswith(("subir", "confirmar", "boton")) for p in imitado.pasos)


def test_las_contestadas_tambien_se_emparejan():
    """El robot las abre después para ver si tienen el escrito del motor."""
    pares = rad.emparejar([_ob(1, 38300, contestada=True)], _escritos((38300, "A")))
    assert [(o.num, o.contestada, e.detalle) for o, e in pares] == [(1, True, "A")]


def test_es_la_del_motor_no_mira_los_espacios_ni_las_mayusculas():
    (escrito,) = _escritos((100, "LA ESE HUS NO ACEPTA"))
    assert rad.es_la_del_motor("la ese  hus\nno acepta ", 0, escrito)
    assert rad.es_la_del_motor("LA ESE HUS NO ACEPTA", None, escrito)
    assert not rad.es_la_del_motor("LA ESE HUS ACEPTA", 0, escrito)
    assert not rad.es_la_del_motor("LA ESE HUS NO ACEPTA", 100, escrito)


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


def test_el_ensayo_pone_el_pdf_en_el_cargador_sin_subirlo(monkeypatch, tmp_path, caplog):
    """17-12-2026: el ensayo de la HUS0000583503 salió bien y la radicación se detuvo en
    el PDF, que el ensayo no tocaba. Ahora lo pone en el cargador, sin «Iniciar subida»."""
    imitado = PortalImitado(monkeypatch, tmp_path, [_ob(1, 117300)])
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    caplog.set_level("INFO", logger="radicador")
    codigo = rad.ensayar(pagina, _fila(_renglon()), tmp_path / "evidencias", imitado.pdf)
    assert codigo == 0
    assert "subir:ventanita#1:HUS0000568991.pdf:cola" in imitado.pasos
    assert not any(p.startswith(("confirmar", "boton")) for p in imitado.pasos)
    assert "El cargador de «Soportes» tomó el PDF" in caplog.text


def test_el_ensayo_avisa_si_el_pdf_no_entra_al_cargador(monkeypatch, tmp_path, caplog):
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 117300)],
        subidas={1: rad.NoSubioElPdf("el cargador no aceptó HUS0000568991.pdf: «Error»")},
    )
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    caplog.set_level("INFO", logger="radicador")
    assert rad.ensayar(pagina, _fila(_renglon()), tmp_path / "evidencias", imitado.pdf) == 1
    assert "El PDF no entró al cargador" in caplog.text and "«Error»" in caplog.text
    assert "cerrar_sin_confirmar" in imitado.pasos


def test_el_ensayo_con_una_contestada_del_motor_llena_la_siguiente(monkeypatch, tmp_path):
    imitado = PortalImitado(
        monkeypatch,
        tmp_path,
        [_ob(1, 254500, contestada=True), _ob(2, 38300)],
        guardado={1: ("TEXTO B", 0)},
    )
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    codigo = rad.ensayar(
        pagina,
        _fila(_renglon(valor=38300, texto="TEXTO A"), _renglon(valor=254500, texto="TEXTO B")),
        tmp_path / "evidencias",
        imitado.pdf,
    )
    # La #1 ya estaba contestada antes del ensayo: no cuenta como algo que el ensayo guardó.
    assert codigo == 0
    assert "leer:ventanita#1" in imitado.pasos and "llenar:ventanita#2" in imitado.pasos
    assert "subir:ventanita#2:HUS0000568991.pdf:cola" in imitado.pasos
    assert not any(p.startswith(("confirmar", "boton")) for p in imitado.pasos)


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
