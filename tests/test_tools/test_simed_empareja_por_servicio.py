"""SIMED: cada objeción con el escrito de su servicio (HUS0000582761, 17-12-2026).

El ensayo de la HUS0000582761 (Dispensario, GI-33-5881-2026) se detuvo antes de escribir
nada: «El SIMED muestra 96 objeción(es) y el motor tiene 36 renglón(es) para esta factura:
no se sabe qué va en cada una».

La plata cuadra por servicio y no por renglón. La terapia respiratoria (939403) son 47
objeciones de $ 8.549 en el SIMED ($ 401.803) y 12 renglones en el DGH (11 de $ 35.951 y
1 de $ 6.342). Ninguna suma de objeciones da $ 35.951, así que por la plata no se puede
repartir. Además, tres terapias tienen objeciones de $ 8.549. Lo que dice de qué servicio
es cada objeción es el servicio mismo, que el SIMED muestra en su renglón o en su ventana.

Los 36 renglones de estas pruebas son los del detalle del DGH de esa factura: el código de
la glosa, el servicio, su nombre y su valor, sin datos del paciente. Cómo reparte el SIMED
la plata de cada servicio está armado a propósito (Mandamiento 12): lo real lo dirán el
ensayo y la radicación en el PC.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.models.db import TrabajoBotRecord
from app.services import robot_desde_la_ventana as rv
from tests.test_services.test_el_robot_desde_la_ventana import (  # noqa: F401
    GI,
    _fomag_lista,
    db,
    gestor,
)
from tests.test_tools.test_radicar_glosas_simed_escribe import PortalImitado

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicador_comun as rc  # noqa: E402
import radicar_glosas_simed as rad  # noqa: E402

# (código de glosa, servicio, nombre del servicio, valor): los 36 del DGH, en su orden.
DGH_582761 = [
    ("CL0101", "110A01", "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS", 1369390),
    ("TA0101", "107M01", "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO ADULTOS", 890700),
    ("TA0101", "110A01", "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS", 5519460),
    ("TA0201", "890444H", "INTERCONSULTA POR ESPECIALISTA EN ENDOCRINOLOGIA", 20394),
    ("TA0201", "890466", "INTERCONSULTA POR ESPECIALISTA EN MEDICINA INTERNA", 21408),
    ("TA0201", "890471H", "INTERCONSULTA POR ESPECIALISTA EN NEUMOLOGIA", 10197),
    ("TA0201", "890701", "CONSULTA DE URGENCIAS POR MEDICINA GENERAL", 21873),
    ("TA0401", "960201", "INSERCION DE VIA AEREA OROFARINGEA SOD", 34377),
    *[("TA0401", "939403", "TERAPIA RESPIRATORIA INTEGRAL", 35951)] * 11,
    ("TA0401", "939403", "TERAPIA RESPIRATORIA INTEGRAL", 6342),
    ("TA0401", "938303H", "TERAPIA OCUPACIONAL INTEGRAL", 9590),
    ("TA0401", "937001", "TERAPIA FONOAUDIOLOGICA INTEGRAL SOD", 17098),
    ("TA0401", "931001", "TERAPIA FISICA INTEGRAL", 35951),
    ("TA0401", "931001", "TERAPIA FISICA INTEGRAL", 6794),
    ("TA0801", "871121", "RADIOGRAFIA DE TORAX", 11658),
    ("TA0801", "881141", "ECOGRAFIA DE TIROIDES", 6311),
    ("TA0801", "881202", "ECOCARDIOGRAMA TRANSTORACICO", 160330),
    ("TA0801", "882840H", "ECOGRAFIA DOPPLER COMO GUIA", 83900),
    ("TA0801", "903111", "ACIDO LACTICO AUTOMATIZADO", 11868),
    ("TA0801", "902210", "HEMOGRAMA IV", 21595),
    ("TA0801", "903605", "IONOGRAMA", 72394),
    ("TA0801", "901221H", "HEMOCULTIVO AEROBIO AUTOMATIZADO", 32816),
    ("TA0801", "904921", "TIROXINA LIBRE", 26502),
    ("TA0801", "902210", "HEMOGRAMA IV", 10709),
    ("TA0801", "906841H", "PROCALCITONINA", 20527),
    ("TA0801", "903066H", "PEPTIDO ATRIAL NATRIURETICO", 14548),
]


def _escrito_de(glosa: str, servicio: str) -> str:
    """Un escrito por servicio y glosa, como los 23 que se pegaron el 16-12."""
    return f"ESE HUS NO ACEPTA LA GLOSA {glosa} DEL SERVICIO {servicio.rstrip('H')}"


def _renglon(glosa, servicio, nombre, valor) -> dict:
    return {
        "concepto_id": None,
        "codigo_glosa": glosa,
        "servicio": servicio,
        "descripcion": nombre,
        "valor_objetado": float(valor),
        "valor_aceptado": 0.0,
        "codigo_respuesta": "RE9901",
        "texto": _escrito_de(glosa, servicio),
        "motivo": "",
    }


def _renglones() -> list[dict]:
    return [_renglon(*r) for r in DGH_582761]


def _escritos():
    return rad.revisar_renglones(_renglones())


# Cómo el SIMED reparte la plata de cada servicio (armado a propósito): (código que
# muestra, nombre, valores de sus objeciones). Va en otro orden que el del DGH.
SIMED_POR_SERVICIO = [
    ("110A01", "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS", [1369390]),
    ("107M01", "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO ADULTOS", [890700]),
    ("110A01", "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS", [5519460]),
    ("960201", "INSERCION DE VIA AEREA OROFARINGEA SOD", [34377]),
    ("939403", "TERAPIA RESPIRATORIA INTEGRAL", [8549] * 47),
    ("938303", "TERAPIA OCUPACIONAL INTEGRAL", [9590]),
    ("937001", "TERAPIA FONOAUDIOLOGICA INTEGRAL SOD", [8549] * 2),
    ("931001", "TERAPIA FISICA INTEGRAL", [8549] * 5),
    ("871121", "RADIOGRAFIA DE TORAX", [11658]),
    ("881141", "ECOGRAFIA DE TIROIDES", [6311]),
    ("881202", "ECOCARDIOGRAMA TRANSTORACICO", [160330]),
    ("882840", "ECOGRAFIA DOPPLER COMO GUIA", [83900]),
    ("903111", "ACIDO LACTICO AUTOMATIZADO", [11868]),
    ("902210", "HEMOGRAMA IV", [10768, 10768, 10768]),
    ("903605", "IONOGRAMA", [18098, 18098, 18098, 18100]),
    ("901221", "HEMOCULTIVO AEROBIO AUTOMATIZADO", [16408, 16408]),
    ("904921", "TIROXINA LIBRE", [26502]),
    ("906841", "PROCALCITONINA", [20527]),
    ("903066", "PEPTIDO ATRIAL NATRIURETICO", [14548]),
    # Las interconsultas, al final en el SIMED.
    ("890444", "INTERCONSULTA POR ESPECIALISTA EN ENDOCRINOLOGIA", [20394]),
    ("890466", "INTERCONSULTA POR ESPECIALISTA EN MEDICINA INTERNA", [21408]),
    ("890471", "INTERCONSULTA POR ESPECIALISTA EN NEUMOLOGIA", [10197]),
    ("890701", "CONSULTA DE URGENCIAS POR MEDICINA GENERAL", [21873]),
]


def _simed(con_codigo=True, con_nombre=True, por_servicio=SIMED_POR_SERVICIO):
    """Las objeciones del SIMED, numeradas en su orden, con lo que muestra su renglón."""
    objeciones, num = [], 0
    for codigo, nombre, valores in por_servicio:
        for valor in valores:
            num += 1
            partes = [str(num), "17/10/2026"]
            if con_codigo:
                partes.append(codigo)
            if con_nombre:
                partes.append(nombre)
            partes += [f"{valor:,}".replace(",", "."), "0,00", "Pendiente"]
            objeciones.append(
                rad.ObjecionDelSimed(
                    num=num, objetado=valor, contestada=False, texto=" ".join(partes)
                )
            )
    return objeciones


def _escrito_por_numero(pares) -> dict[int, str]:
    return {o.num: e.detalle for o, e in pares}


class TestLaHus0000582761:
    def test_la_plata_cuadra_por_servicio_y_no_por_renglon(self):
        simed = _simed()
        assert sum(o.objetado for o in simed) == sum(r[3] for r in DGH_582761) == 8832193
        # Ninguna suma de objeciones de $ 8.549 da los $ 35.951 de un renglón del DGH.
        assert 35951 % 8549 != 0 and 401803 == 47 * 8549

    def test_cada_objecion_lleva_el_escrito_de_su_servicio(self, caplog):
        simed = _simed()
        caplog.set_level("INFO", logger="radicador")
        pares = rad.emparejar(simed, _escritos())
        assert len(pares) == len(simed) == 80
        escrito = _escrito_por_numero(pares)
        # La UCI tiene dos glosas: la que vale lo de la CL0101 lleva el escrito de la CL0101.
        assert escrito[1] == _escrito_de("CL0101", "110A01")
        assert escrito[2] == _escrito_de("TA0101", "107M01")
        assert escrito[3] == _escrito_de("TA0101", "110A01")
        assert escrito[4] == _escrito_de("TA0401", "960201")
        # Las 47 de la terapia respiratoria, las 2 de la fonoaudiológica y las 5 de la física.
        assert {escrito[n] for n in range(5, 52)} == {_escrito_de("TA0401", "939403")}
        assert escrito[52] == _escrito_de("TA0401", "938303H")
        assert {escrito[n] for n in (53, 54)} == {_escrito_de("TA0401", "937001")}
        assert {escrito[n] for n in range(55, 60)} == {_escrito_de("TA0401", "931001")}
        # El código propio del HUS (890444H) es el 890444 del SIMED.
        assert escrito[77] == _escrito_de("TA0201", "890444H")
        assert "va con el escrito de su servicio" in caplog.text

    def test_sin_codigo_va_por_el_nombre_del_servicio(self):
        pares = rad.emparejar(_simed(con_codigo=False), _escritos())
        escrito = _escrito_por_numero(pares)
        assert escrito[1] == _escrito_de("CL0101", "110A01")
        assert {escrito[n] for n in range(5, 52)} == {_escrito_de("TA0401", "939403")}
        assert {escrito[n] for n in range(55, 60)} == {_escrito_de("TA0401", "931001")}

    def test_el_codigo_de_la_glosa_desempata_el_mismo_servicio(self):
        """Si el SIMED muestra el código de la glosa, ese manda, aunque la plata de las dos
        glosas de la UCI se pareciera."""
        simed = _simed()
        simed[0].texto += " CL01 01"
        simed[2].texto += " TA0101"
        pares = rad.emparejar(simed, _escritos())
        escrito = _escrito_por_numero(pares)
        assert escrito[1] == _escrito_de("CL0101", "110A01")
        assert escrito[3] == _escrito_de("TA0101", "110A01")

    def test_si_la_plata_de_un_servicio_no_cuadra_no_adivina(self):
        sin_una = [s if s[0] != "939403" else (s[0], s[1], [8549] * 46) for s in SIMED_POR_SERVICIO]
        with pytest.raises(rc.RequierePersona) as e:
            rad.emparejar(_simed(por_servicio=sin_una), _escritos())
        dice = str(e.value)
        assert "Por el servicio tampoco" in dice
        assert "939403 el SIMED suma $ 393.254 y el motor $ 401.803" in dice

    def test_si_la_grilla_no_muestra_el_servicio_lo_dice(self):
        with pytest.raises(rc.RequierePersona) as e:
            rad.emparejar(_simed(con_codigo=False, con_nombre=False), _escritos())
        dice = str(e.value)
        assert "El SIMED muestra 80 objeción(es) y el motor tiene 36 renglón(es)" in dice
        assert "El SIMED no deja ver de qué servicio es cada objeción" in dice

    def test_una_objecion_de_un_servicio_que_el_motor_no_tiene(self):
        otra = [*SIMED_POR_SERVICIO, ("999999", "OTRO SERVICIO CUALQUIERA", [5000])]
        with pytest.raises(rc.RequierePersona, match=r"no se ve el servicio \(#81\)"):
            rad.emparejar(_simed(por_servicio=otra), _escritos())

    def test_sin_el_texto_de_la_grilla_queda_como_antes(self):
        """Las pruebas de antes no traen el texto de la grilla: emparejar hace lo mismo."""
        simed = [rad.ObjecionDelSimed(n, v, False) for n, v in ((1, 38300), (2, 254500))]
        escritos = rad.revisar_renglones(
            [_renglon("TA0201", "890282H", "CONSULTA", 254500), _renglon("TA0201", "", "", 38300)]
        )
        pares = rad.emparejar(simed, escritos)
        assert [(o.num, e.objetado) for o, e in pares] == [(1, 38300), (2, 254500)]


class TestLosCodigos:
    @pytest.mark.parametrize(
        ("codigo", "base"),
        [("890444H", "890444"), ("890444", "890444"), ("110A01", "110A01"), ("93.94.03", "939403")],
    )
    def test_el_codigo_base(self, codigo, base):
        assert rad._codigo_base(codigo) == base

    def test_los_codigos_de_un_renglon_de_la_grilla(self):
        texto = "5 17/10/2026 939403 TERAPIA RESPIRATORIA 8.549 0,00 Pendiente 1.369.390"
        codigos = rad._codigos_en(texto)
        assert "939403" in codigos
        assert "8549" not in codigos  # una cifra corta no cuenta

    def test_el_codigo_de_la_glosa_junto_o_separado(self):
        assert rad._glosas_en("CL01 01 y TA0101") == {"CL0101", "TA0101"}


# ─── Con la ventana de cada objeción ─────────────────────────────────────────


def _fila_582761() -> dict:
    return {"glosa_id": 7, "factura": "HUS0000582761", "renglones": _renglones()}


def _sin_servicio_en_la_grilla():
    return [
        rad.ObjecionDelSimed(o.num, o.objetado, False, f"{o.num} 17/10/2026 Pendiente")
        for o in _simed()
    ]


def test_si_la_grilla_no_lo_muestra_lee_la_ventana_de_cada_una(monkeypatch, tmp_path):
    """La grilla no deja ver el servicio: el robot abre la ventana de cada objeción sin
    escribir nada, lee el servicio, la cierra sin «Confirmar» y después contesta."""
    ventanas = {o.num: o.texto for o in _simed()}
    imitado = PortalImitado(monkeypatch, tmp_path, _sin_servicio_en_la_grilla())
    monkeypatch.setattr(rad, "lo_que_dice_la_ventana", lambda ctx: ventanas[int(ctx.split("#")[1])])
    radicado, _ = rad.radicar(object(), _fila_582761(), lambda: imitado.pasos.append("AVISO"))
    assert radicado == "SIMED-582761"
    pasos = imitado.pasos
    primer_aviso = pasos.index("AVISO")
    # Antes de escribir la primera: las 80 ventanas abiertas y cerradas sin «Confirmar».
    lectura = pasos[: pasos.index("llenar:ventanita#1")]
    assert lectura.count("cerrar_sin_confirmar") == 80
    assert not any(p.startswith(("confirmar", "llenar", "subir")) for p in lectura)
    assert primer_aviso > len(lectura)
    escrito = {n: detalle for n, (_, detalle) in imitado.escrito.items()}
    assert escrito[1] == _escrito_de("CL0101", "110A01")
    assert {escrito[n] for n in range(5, 52)} == {_escrito_de("TA0401", "939403")}
    assert len(escrito) == 80


def test_si_ni_la_ventana_lo_dice_queda_el_archivo_de_lo_leido(monkeypatch, tmp_path):
    PortalImitado(monkeypatch, tmp_path, _sin_servicio_en_la_grilla())
    monkeypatch.setattr(rad, "lo_que_dice_la_ventana", lambda ctx: "Información Glosa")
    with pytest.raises(rc.RequierePersona) as e:
        rad.radicar(object(), _fila_582761(), lambda: None)
    dice = str(e.value)
    archivo = tmp_path / "evidencias" / "SIMED_582761_lo_que_dice_cada_objecion.txt"
    assert f"Lo que el robot leyó de cada objeción quedó en {archivo}." in dice
    # El archivo va antes de las dos listas, que son largas.
    assert dice.index("quedó en") < dice.index("En el SIMED: #1")
    renglones = archivo.read_text(encoding="utf-8").splitlines()
    assert len(renglones) == 80
    assert renglones[0].startswith("#1\t$ 1.369.390\tpendiente\t1 17/10/2026 Pendiente")


def test_el_ensayo_tambien_lee_la_ventana(monkeypatch, tmp_path):
    ventanas = {o.num: o.texto for o in _simed()}
    imitado = PortalImitado(monkeypatch, tmp_path, _sin_servicio_en_la_grilla())
    monkeypatch.setattr(rad, "lo_que_dice_la_ventana", lambda ctx: ventanas[int(ctx.split("#")[1])])
    pagina = type("Pagina", (), {"wait_for_timeout": lambda self, ms: None})()
    evidencias = tmp_path / "evidencias"
    assert rad.ensayar(pagina, _fila_582761(), evidencias) == 0
    assert not any(p.startswith(("confirmar", "boton")) for p in imitado.pasos)
    txt = (evidencias / "ENSAYO_SIMED_582761_lo_que_va.txt").read_text(encoding="utf-8")
    assert "── Objeción #5 ($ 8.549) ← renglón TA0401 de $ 35.951 · servicio 939403" in txt


# ─── La ventana de «Marcar radicada» muestra el motivo entero ────────────────


def test_la_ventana_no_corta_el_motivo_en_600_letras(db, gestor):  # noqa: F811
    libro = _fomag_lista(db)
    r = rv.pedir_al_robot(db, libro, gestor, GI)
    t = db.get(TrabajoBotRecord, r["trabajo_id"])
    motivo = "El SIMED muestra 96 objeción(es). " + "#5 $ 8.549; " * 150
    t.estado, t.error = "ERROR", motivo
    db.commit()
    assert len(motivo) > 1500
    assert rv.como_va(db, libro)["corrida"]["error"] == motivo


def test_el_robot_del_simed_tiene_tiempo_para_96_objeciones():
    """Cada objeción lleva su PDF y, si la grilla no deja ver el servicio, una vuelta antes
    para leerlo: en el tope de 60 minutos no cabían las 96 de la HUS0000582761."""
    from app.services import bots_hus

    assert bots_hus.obtener("simed-radicar").limite_minutos == 180


# ─── 17-12-2026, 13:10: la objeción que no dijo su servicio ─────────────────
#
# El ensayo de la HUS0000582761 leyó las 96 ventanas del SIMED. 95 dijeron su servicio y
# la plata de cada servicio cuadró al peso; la #1 ($ 1.369.390) no lo dijo, y era justo
# lo que le faltaba a la CL0101 de la UCI. Estos son los 96 valores que mostró el SIMED,
# en su orden (del registro del robot); el servicio de cada uno es el que cuadra al peso.
SIMED_582761_DE_VERDAD = [
    (None, "", [1369390]),
    ("107M01", "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO ADULTOS", [890700]),
    ("110A01", "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS", [5519460]),
    ("960201", "INSERCION DE VIA AEREA OROFARINGEA SOD", [34377]),
    ("939403", "TERAPIA RESPIRATORIA INTEGRAL", [8549] * 47),
    ("938303", "TERAPIA OCUPACIONAL INTEGRAL", [1918] * 5),
    ("937001", "TERAPIA FONOAUDIOLOGICA INTEGRAL SOD", [8549] * 2),
    ("931001", "TERAPIA FISICA INTEGRAL", [8549] * 5),
    ("871121", "RADIOGRAFIA DE TORAX", [3886] * 3),
    ("881141", "ECOGRAFIA DE TIROIDES", [6311]),
    ("881202", "ECOCARDIOGRAMA TRANSTORACICO", [160330]),
    ("882840", "ECOGRAFIA DOPPLER COMO GUIA", [41950] * 2),
    ("890444", "INTERCONSULTA POR ESPECIALISTA EN ENDOCRINOLOGIA", [10197] * 2),
    ("890466", "INTERCONSULTA POR ESPECIALISTA EN MEDICINA INTERNA", [21408]),
    ("890471", "INTERCONSULTA POR ESPECIALISTA EN NEUMOLOGIA", [10197]),
    ("890701", "CONSULTA DE URGENCIAS POR MEDICINA GENERAL", [21873]),
    ("901221", "HEMOCULTIVO AEROBIO AUTOMATIZADO", [16408] * 2),
    ("902210", "HEMOGRAMA IV", [4038] * 8),
    ("903066", "PEPTIDO ATRIAL NATRIURETICO", [14548]),
    ("903111", "ACIDO LACTICO AUTOMATIZADO", [11868]),
    ("903605", "IONOGRAMA", [36197] * 2),
    ("906841", "PROCALCITONINA", [20527]),
    ("904921", "TIROXINA LIBRE", [4417] * 6),
]


def _de_verdad(sin_servicio=(1,)):
    objeciones, num = [], 0
    for codigo, nombre, valores in SIMED_582761_DE_VERDAD:
        for valor in valores:
            num += 1
            dice = "" if num in sin_servicio else f"Información Glosa {codigo} {nombre}"
            objeciones.append(rad.ObjecionDelSimed(num, valor, False, dice))
    return objeciones


class TestLaObjecionQueNoDijoSuServicio:
    def test_los_96_del_simed_suman_lo_del_motor(self):
        simed = _de_verdad()
        assert len(simed) == 96
        assert sum(o.objetado for o in simed) == 8832193

    def test_la_1_va_con_la_cl0101_por_la_plata_que_le_falta(self, caplog):
        caplog.set_level("INFO", logger="radicador")
        pares = rad.emparejar(_de_verdad(), _escritos())
        escrito = _escrito_por_numero(pares)
        assert len(escrito) == 96
        assert escrito[1] == _escrito_de("CL0101", "110A01")
        assert escrito[3] == _escrito_de("TA0101", "110A01")
        # El mismo valor ($ 10.197) en dos servicios: cada uno con el suyo.
        assert escrito[71] == escrito[72] == _escrito_de("TA0201", "890444H")
        assert escrito[74] == _escrito_de("TA0201", "890471H")
        assert {escrito[n] for n in range(52, 57)} == {_escrito_de("TA0401", "938303H")}
        assert "De la #1 ($ 1.369.390) no se vio el servicio" in caplog.text

    def test_dos_sin_servicio_que_se_pueden_cambiar_no_se_adivina(self):
        """Una de la respiratoria y una de la física, las dos de $ 8.549: por la plata
        cualquiera va en cualquiera."""
        with pytest.raises(rc.RequierePersona) as e:
            rad.emparejar(_de_verdad(sin_servicio=(5, 59)), _escritos())
        assert "la plata que les falta a los servicios no dice de cuál es" in str(e.value)

    def test_dos_sin_servicio_de_distinto_valor_si(self):
        pares = rad.emparejar(_de_verdad(sin_servicio=(1, 68)), _escritos())
        escrito = _escrito_por_numero(pares)
        assert escrito[1] == _escrito_de("CL0101", "110A01")
        assert escrito[68] == _escrito_de("TA0801", "881202")

    def test_si_la_plata_que_falta_no_es_la_de_la_objecion_no_se_adivina(self):
        simed = _de_verdad()
        simed[0] = rad.ObjecionDelSimed(1, 1369000, False, "")  # $ 390 menos
        with pytest.raises(rc.RequierePersona, match="no dice de cuál es"):
            rad.emparejar(simed, _escritos())


def test_la_ventana_se_lee_otra_vez_mientras_carga(monkeypatch):
    """La ventana abre antes de terminar de cargar: se lee hasta que deja de crecer."""
    lecturas = iter(["", "", "Información Glosa 110A01 INTERNACION", "Información Glosa"])

    class _Cuerpo:
        first = None

        def evaluate(self, js, timeout=None):
            return next(lecturas)

    cuerpo = _Cuerpo()
    cuerpo.first = cuerpo
    ventana = type("Ventana", (), {"locator": lambda self, sel: cuerpo})()
    monkeypatch.setattr(rad, "PAUSA_ENTRE_LECTURAS", 0)
    assert rad.lo_que_dice_la_ventana(ventana) == "Información Glosa 110A01 INTERNACION"
