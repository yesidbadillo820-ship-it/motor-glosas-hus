"""Lo que mostró la tanda 3 de la batería masiva de la IA (11-11-2026).

La corrió Yesid en el PC del motor: M201 a M300, una vuelta, código b2d617ce (ya con
los arreglos de la tanda 2), Groq de principal. 100 análisis en 35 minutos, ninguno
vacío, 5 NO LISTO y 4 chequeos en falla (`BATERIA_IA_masiva_b4_b2d617ce.xlsx`). Los
chequeos del Excel no lo vieron todo. Al leer los escritos y reproducirlos con el motor
salieron tres defectos, que estas pruebas dejan fijos:

1. **La tarifa de un contrato que no regía le llegaba a la IA como «pactada»** (M227,
   M269 y M300). La base de tarifas no mira la vigencia del contrato. Con el contrato
   440 del Dispensario terminado el 30-07-2026 y la glosa radicada el 31-08-2026, el
   motor le decía a la IA «Contrato vigente: SIN CONTRATO PACTADO» y, tres renglones
   más abajo, «Valor pactado: $2.651.032» y «BLOQUE EXTRA: TARIFA ESPECÍFICA DEL CUPS
   (autoritativa)… Contrato: 440-DIGSA-DMBUG-2025… Cita SIEMPRE el contrato». El
   escrito salió LISTO con «EL VALOR PACTADO EN EL CONTRATO 440-DIGSA-DMBUG-2025 ES DE
   $2.651.032». En M269 y M300, además, el bloque «EXCEDENTE FACTURADO» hizo la cuenta
   con esa tarifa y el escrito concedió parte de la glosa: «EL EXCEDENTE RECONOCIDO ES
   $992.892, POR LO QUE SOLO ESE MONTO ES LEGÍTIMO». Ya estaba decidido (MG-06 y
   DS-09): con el contrato vencido la tarifa no se llama «pactada». Ahora esa fila
   se cambia por la tarifa institucional, de referencia. Y como con solo la fecha
   de radicación no se sabe si el servicio se prestó mientras el contrato regía, si
   se facturó más de lo que ese contrato pactaba el motor recomienda REVISAR y le
   muestra la cuenta al auditor: la plata la decide él.
2. **Tres formas de negar el cobro doble que el freno no veía** (M222, M232 y M291;
   MG-01). Los tres escritos salieron LISTO: «NO SE HA COMPROBADO NINGÚN REGISTRO DE
   FACTURACIÓN DUPLICADA…», «NO HA SIDO PREVIAMENTE COBRADO EN OTRA FACTURA» y «LA
   AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUÉ COBRADO… NO SE AJUSTA A LA
   REALIDAD» (con «FUÉ» con tilde). La batería usa el mismo detector, así que el Excel
   tampoco los marcó.
3. **«CONTRATO NO. 12076…»: el «NO.» de «número» se tomaba por una negación** (M202 y
   M224; MG-12). El freno del contrato sin la fecha del servicio no deja pasar de un
   «NO» («EL CONTRATO NO ESTÁ VIGENTE» no afirma nada), y así no veía «LA TARIFA SOAT
   -15% PACTADA EN EL CONTRATO NO. 0525 DE 2017» ni «EL ACTA DE NEGOCIACIÓN TARIFARIA
   NO. 012 ESTABLECE UN DESCUENTO DEL 20%». Los dos escritos salieron LISTO; el del
   FOMAG, con dos descuentos distintos (−15 % y −20 %).

Los casos son los de `tools/bateria_ia_casos_4.json`, inventados, sin pacientes. Los
escritos están copiados tal cual del Excel (`escritos_de_la_tanda_3.py`).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from app.services import glosa_service as gs
from app.services.contrato_sin_fecha import (
    _sin_la_abreviatura_de_numero,
    afirmaciones_del_contrato,
)
from app.services.generador.tarifas import (
    excedente_con_el_contrato_apartado,
    sin_la_fila_de_un_contrato_que_no_regia,
)
from app.services.tarifa_lookup_service import referencia_del_catalogo_oficial
from tests.test_services.escritos_de_la_tanda_3 import ESCRITOS
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor

RAIZ = Path(__file__).resolve().parents[2]
_CASOS_4 = {
    c["id"]: c
    for c in json.loads((RAIZ / "tools" / "bateria_ia_casos_4.json").read_text("utf-8"))["casos"]
}
_MOTIVO_COBRO_DOBLE = "Niega el cobro doble que precisa la entidad sin un registro que lo pruebe"
_MOTIVO_CONTRATO = "Afirma la vigencia o la tarifa del contrato sin la fecha del servicio"


def _fila(cups: str, servicio: str, pactado: float, contrato: str, **cambios) -> dict:
    """Una fila de valor fijo del anexo de un contrato, como la deja `evaluar_glosa_tarifa`.

    En el PC del motor salen de la tabla `tarifas_contratadas`, que guarda el anexo de
    cada contrato y no se filtra por vigencia.
    """
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 0.0,
        "valor_reconocido": 0.0,
        "valor_objetado": 0.0,
        "valor_pactado_calc": pactado,
        "tarifa": {
            "codigo_cups": cups,
            "descripcion": servicio,
            "contrato_numero": contrato,
            "valor_pactado": pactado,
            "tipo_tarifa": "VALOR_FIJO",
            "fuente_archivo": "anexo_tarifas.xlsx",
            "vigencia_desde": None,
            "vigencia_hasta": None,
        },
    }
    info.update(cambios)
    return info


# Las tres filas que el motor tenía en el PC, con las cifras que escribió la IA.
_FILAS = {
    "M227": lambda: _fila(
        "552603", "BIOPSIA DE RINON VIA PERCUTANEA", 2651032.0, "440-DIGSA-DMBUG-2025"
    ),
    "M269": lambda: _fila(
        "341303",
        "RESECCION DE QUISTE O TUMOR BENIGNO DEL MEDIASTINO POR TORACOSCOPIA",
        9932708.0,
        "440-DIGSA-DMBUG-2025",
        valor_facturado=10925600.0,
    ),
    "M300": lambda: _fila(
        "525204",
        "PANCREATECTOMIA DISTAL VIA LAPAROSCOPICA",
        5724800.0,
        "CSS009-2024",
        valor_facturado=6296900.0,
    ),
}


def _solo_la_ia(escrito: str) -> str:
    """El escrito del Excel sin el párrafo de tarifa que le pegó el motor."""
    return re.sub(
        r"EN CUANTO A LA OBJECIÓN TARIFARIA:.*?"
        r"(?=POR LO EXPUESTO|SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA)",
        "",
        escrito,
        flags=re.DOTALL,
    )


def _correr(monkeypatch, caso: str, respuestas: list[str], **campos):
    """El motor completo con el caso de la batería: (resultado, [(system, user)])."""
    c = _CASOS_4[caso]
    campos.setdefault("fecha_radicacion", c["fecha_radicacion"])
    if campos["fecha_radicacion"] is None:
        del campos["fecha_radicacion"]
    return _motor(monkeypatch, c["glosa"], respuestas, eps=c["eps"], **campos)


def _neutro(caso: str) -> str:
    """Un escrito de tarifa que no nombra el contrato ni afirma nada de él."""
    c = _CASOS_4[caso]
    return (
        f"ESE HUS NO ACEPTA LA GLOSA {c['codigo_principal']} POR CONCEPTO DE TARIFAS, "
        f"INTERPUESTA POR {c['eps']}, POR VALOR OBJETADO DE {c['valor_principal']}. LA ENTIDAD "
        "NO PRECISA LA CLÁUSULA NI LA NORMA EN QUE APOYA EL VALOR QUE RECONOCE, NI APORTA LA "
        "LIQUIDACIÓN DE LA DIFERENCIA. LA RESOLUCIÓN 2284 DE 2023 REGULA EL TRÁMITE DE LAS "
        "GLOSAS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )


# ═══════════════════════════════════════════════════════════════════════
#  1 · La fila del anexo de un contrato que no regía no es «lo pactado»
# ═══════════════════════════════════════════════════════════════════════


class TestLaFilaDeUnContratoQueNoRegia:
    """La regla sola: qué `info_tarifa` sigue para el resto del análisis."""

    def test_con_la_radicacion_despues_del_contrato_va_la_tarifa_de_referencia(self):
        fila = _FILAS["M227"]()
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            fila, eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 31), fecha_cierta=False
        )
        assert nueva is not fila
        assert nueva["encontrada"] is True
        assert nueva["tarifa"]["fuente_archivo"] == "Catálogo oficial HUS"
        assert nueva["valor_pactado_calc"] == 2916100.0
        assert nueva["fila_apartada"] == {
            "contrato_numero": "440-DIGSA-DMBUG-2025",
            "valor_pactado": 2651032.0,
            "motivo": "el contrato 440-DIGSA/DMBUG-2025 terminó el 30/07/2026",
            "termino": True,
            "fecha_cierta": False,
        }
        # El aviso dice qué se apartó, por qué y cómo conseguir la tarifa del contrato.
        assert "contrato 440-DIGSA-DMBUG-2025 ($ 2.651.032) no se usó como pactada" in aviso
        assert "terminó el 30/07/2026" in aviso
        assert "31/08/2026" in aviso and "no es la del servicio" in aviso
        assert "RIPS de la factura" in aviso
        assert "siguió con la tarifa institucional del HUS, como referencia y no como" in aviso

    def test_con_la_fecha_del_rips_el_aviso_no_manda_a_buscar_el_rips(self):
        _, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            _FILAS["M227"](), eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 9, 1)
        )
        assert "y el servicio es del 01/09/2026 (fecha del RIPS)." in aviso
        assert "vuelva a analizar" not in aviso

    def test_el_contrato_que_todavia_no_empezaba_tampoco_fija_lo_pactado(self):
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            _FILAS["M227"](), eps="DISPENSARIO MEDICO", fecha_servicio=date(2025, 10, 15)
        )
        assert nueva["tarifa"]["fuente_archivo"] == "Catálogo oficial HUS"
        assert "empezó el 30/12/2025" in aviso
        assert nueva["fila_apartada"]["termino"] is False

    def test_sin_ninguna_fecha_no_se_aparta_nada(self):
        """Ahí el Dispensario contesta con su texto fijo, que nombra el anexo del
        contrato 440 y necesita esa fila («pide menos de lo que ya le pagaron»).
        Qué hacer sin ninguna fecha es la pregunta P-71, que decide Yesid."""
        fila = _FILAS["M227"]()
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            fila, eps="DISPENSARIO MEDICO", fecha_servicio=None, fecha_cierta=False
        )
        assert nueva is fila
        assert aviso == ""

    @pytest.mark.parametrize(
        "eps, fecha",
        [
            ("DISPENSARIO MEDICO", date(2026, 3, 10)),  # dentro del contrato 440
            ("DISPENSARIO MEDICO", date(2026, 7, 30)),  # su último día
            ("FAMISANAR EPS", date(2026, 9, 21)),  # contrato vigente
            ("SANITAS", date(2026, 9, 21)),  # la malla no conoce al pagador
            ("", date(2026, 9, 21)),
        ],
    )
    def test_si_el_motor_no_sabe_que_no_regia_la_fila_sigue_igual(self, eps, fecha):
        fila = _FILAS["M227"]()
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(fila, eps=eps, fecha_servicio=fecha)
        assert nueva is fila
        assert aviso == ""

    def test_el_dia_siguiente_al_ultimo_ya_no_rige(self):
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            _FILAS["M227"](), eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 7, 31)
        )
        assert "fila_apartada" in nueva and aviso

    @pytest.mark.parametrize("info", [None, {}, {"encontrada": False, "tarifa": None}])
    def test_sin_fila_no_hay_nada_que_apartar(self, info):
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            info, eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 31)
        )
        assert nueva is info
        assert aviso == ""

    def test_la_tarifa_del_catalogo_oficial_ya_era_de_referencia(self):
        del_catalogo = referencia_del_catalogo_oficial("552603")
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            del_catalogo, eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 31)
        )
        assert nueva is del_catalogo
        assert aviso == ""

    def test_si_el_catalogo_no_tiene_el_cups_queda_como_tarifa_no_encontrada(self):
        fila = _fila("999999", "SERVICIO QUE NO EXISTE", 100000.0, "440-DIGSA-DMBUG-2025")
        nueva, aviso = sin_la_fila_de_un_contrato_que_no_regia(
            fila, eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 31)
        )
        assert nueva["encontrada"] is False
        assert nueva["tarifa"] is None
        assert nueva["valor_pactado_calc"] == 0.0
        assert nueva["fila_apartada"]["valor_pactado"] == 100000.0
        assert "no se usó como pactada" in aviso
        assert "como referencia" not in aviso

    def test_lo_facturado_leido_se_conserva_y_lo_supuesto_no(self):
        leido, _ = sin_la_fila_de_un_contrato_que_no_regia(
            _FILAS["M269"](), eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 10)
        )
        assert leido["valor_facturado"] == 10925600.0
        supuesto, _ = sin_la_fila_de_un_contrato_que_no_regia(
            _fila(
                "341303",
                "RESECCION",
                9932708.0,
                "440-DIGSA-DMBUG-2025",
                valor_facturado=2292200.0,
                facturado_asumido=True,
            ),
            eps="DISPENSARIO MEDICO",
            fecha_servicio=date(2026, 8, 10),
        )
        assert supuesto["valor_facturado"] == 0.0

    def test_no_cambia_la_fila_que_recibe(self):
        fila = _FILAS["M300"]()
        copia = json.loads(json.dumps(fila))
        sin_la_fila_de_un_contrato_que_no_regia(
            fila, eps="COMPENSAR", fecha_servicio=date(2026, 9, 9)
        )
        assert fila == copia


class TestLaReferenciaDelCatalogoOficial:
    """El respaldo que ya usaba la búsqueda previa, ahora en una sola función."""

    def test_la_tarifa_institucional_como_la_dejaba_la_busqueda_previa(self):
        info = referencia_del_catalogo_oficial("552603", facturado=2916100.0, reconocido=5.0)
        assert info["encontrada"] is True
        assert info["tarifa"]["fuente_archivo"] == "Catálogo oficial HUS"
        assert info["valor_pactado_calc"] == 2916100.0
        assert info["valor_facturado"] == 2916100.0
        assert info["valor_reconocido"] == 5.0
        assert info["recomendacion"] == {
            "accion": "DEFENDER_TOTAL",
            "titulo": "Valor oficial conocido",
            "razon": "",
        }

    def test_con_otro_facturado_recomienda_revisar(self):
        info = referencia_del_catalogo_oficial("552603", facturado=1000000.0)
        assert info["recomendacion"]["accion"] == "REVISAR"

    def test_sin_el_cups_en_el_catalogo_no_hay_referencia(self):
        assert referencia_del_catalogo_oficial("999999") is None


class TestLoQueRecibeLaIaConElContratoQueNoRegia:
    """De punta a punta: el prompt que arma el motor y cómo queda el escrito."""

    def test_m227_ya_no_recibe_la_tarifa_del_contrato_440(self, monkeypatch):
        r, recibido = _correr(monkeypatch, "M227", [_neutro("M227")], info_tarifa=_FILAS["M227"]())
        _system, user = recibido[0]
        # Lo que el motor ya decía del contrato…
        assert "• Contrato vigente  : SIN CONTRATO PACTADO" in user
        # …y lo que lo contradecía, que ya no va.
        assert "440-DIGSA-DMBUG-2025" not in user
        assert "2.651.032" not in user and "2,651,032" not in user
        assert "• Valor pactado     : $" not in user
        assert "TARIFA ESPECÍFICA DEL CUPS (autoritativa)" not in user
        assert "Cita SIEMPRE el contrato" not in user
        # En su lugar, la tarifa institucional, como referencia (MG-06).
        assert "• Tarifa de referencia (institucional HUS, no pactada): $2.916.100" in user
        assert "BLOQUE EXTRA: TARIFA DE REFERENCIA DEL CUPS" in user
        # El auditor se entera, con el contrato, la cifra y qué hacer.
        avisos = [c for c in (r.correcciones or []) if "no se usó como pactada" in c]
        assert len(avisos) == 1
        assert "440-DIGSA-DMBUG-2025 ($ 2.651.032)" in avisos[0]
        assert "31/08/2026" in avisos[0] and "RIPS de la factura" in avisos[0]
        # Con un escrito que no afirma nada del contrato, este cambio no frena.
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])

    def test_m227_con_el_rips_despues_del_contrato_tampoco(self, monkeypatch):
        """Con la fecha cierta y posterior al 30-07-2026 es DS-09 a secas: el
        escrito no menciona el contrato, y la IA no lo recibe."""
        r, recibido = _correr(
            monkeypatch,
            "M227",
            [_neutro("M227")],
            info_tarifa=_FILAS["M227"](),
            fecha_del_rips="2026-09-01",
        )
        _system, user = recibido[0]
        assert "440-DIGSA-DMBUG-2025" not in user
        assert "2.651.032" not in user and "2,651,032" not in user
        assert "• Tarifa de referencia (institucional HUS, no pactada): $2.916.100" in user
        aviso = next(c for c in r.correcciones if "no se usó como pactada" in c)
        assert "(fecha del RIPS)" in aviso

    def test_m227_con_el_servicio_dentro_del_contrato_todo_sigue_igual(self, monkeypatch):
        r, recibido = _correr(
            monkeypatch,
            "M227",
            [_neutro("M227")],
            info_tarifa=_FILAS["M227"](),
            fecha_del_rips="2026-03-10",
        )
        _system, user = recibido[0]
        assert "• Contrato vigente  : CONTRATO No. 440-DIGSA/DMBUG-2025" in user
        assert "• Valor pactado     : $2.651.032" in user
        assert "TARIFA ESPECÍFICA DEL CUPS (autoritativa)" in user
        assert "• Contrato         : 440-DIGSA-DMBUG-2025" in user
        assert not [c for c in (r.correcciones or []) if "no se usó como pactada" in c]

    def test_m227_el_escrito_que_salio_listo_ya_no_tiene_de_donde_sacar_la_cifra(self, monkeypatch):
        """El escrito real, con «EL VALOR PACTADO EN EL CONTRATO 440-DIGSA-DMBUG-2025
        ES DE $2.651.032». Esa cifra ya no sale del motor: el control de cifras la
        ve como lo que es, y el escrito no queda LISTO."""
        r, _ = _correr(
            monkeypatch,
            "M227",
            [_solo_la_ia(ESCRITOS["M227"])],
            info_tarifa=_FILAS["M227"](),
        )
        assert r.bloqueado_para_radicar
        assert any("cifra" in m.lower() for m in (r.motivos_bloqueo or []))

    def test_m269_no_se_hace_la_cuenta_del_excedente_con_el_contrato_vencido(self, monkeypatch):
        """Con la fila del 440 el motor le dictaba a la IA «Excedente: $992,892…
        DECISIÓN: ACEPTAR_PARCIAL», y el escrito concedió ese valor."""
        _r, recibido = _correr(monkeypatch, "M269", [_neutro("M269")], info_tarifa=_FILAS["M269"]())
        _system, user = recibido[0]
        assert "992,892" not in user and "992.892" not in user
        assert "9.932.708" not in user and "9,932,708" not in user
        assert "440-DIGSA-DMBUG-2025" not in user
        # Lo facturado, que sí viene en la glosa, se conserva.
        assert "• Valor facturado   : $10.925.600" in user
        assert "• Tarifa de referencia (institucional HUS, no pactada): $10.925.600" in user

    def test_m269_con_el_servicio_dentro_del_contrato_el_excedente_sigue(self, monkeypatch):
        """Esa cuenta, con el contrato que sí regía, es la pregunta P-43: no se tocó."""
        _r, recibido = _correr(
            monkeypatch,
            "M269",
            [_neutro("M269")],
            info_tarifa=_FILAS["M269"](),
            fecha_del_rips="2026-03-10",
        )
        _system, user = recibido[0]
        assert "Excedente  : $992,892" in user
        assert "• Valor pactado     : $9.932.708" in user

    def test_sin_ninguna_fecha_no_se_toco_nada(self, monkeypatch):
        """Sin ninguna fecha la IA sigue recibiendo la fila del anexo, al lado de
        «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)». Es parte de la pregunta P-71."""
        r, recibido = _correr(
            monkeypatch,
            "M227",
            [_neutro("M227")],
            info_tarifa=_FILAS["M227"](),
            fecha_radicacion=None,
        )
        _system, user = recibido[0]
        # 19-11-2026: la IA ya no recibe la marca, sino el aviso de la fecha.
        assert "⚠ FALTA LA FECHA DEL SERVICIO" in user
        assert "NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)" not in user
        assert "• Valor pactado     : $2.651.032" in user
        assert not [c for c in (r.correcciones or []) if "no se usó como pactada" in c]

    def test_con_el_contrato_vigente_a_la_radicacion_no_se_toco_nada(self, monkeypatch):
        """El otro caso (M218, M226 y M290): contrato vigente a la fecha de
        radicación y sin RIPS. La IA sigue recibiendo el contrato y su tarifa, y
        si los afirma el freno de MG-12 la deja NO LISTO. Cambiarlo es de la
        pregunta P-185, que decide Yesid."""
        fila = _fila(
            "902210", "HEMOGRAMA IV", 321600.0, "S-13-1-03-1-04958", valor_facturado=321600.0
        )
        _r, recibido = _correr(monkeypatch, "M226", [_neutro("M226")], info_tarifa=fila)
        _system, user = recibido[0]
        assert "• Contrato vigente  : CONTRATO S-13-1-03-1-04958" in user
        assert "• Valor pactado     : $321.600" in user


class TestElExcedenteQueDecideElAuditor:
    """M269 y M300: con la fila del contrato vencido el motor recomendaba
    ACEPTAR_PARCIAL. Sin ella no puede recomendar defender el 100 % sin decirlo."""

    _RECUADRO = "LA TARIFA DEPENDE DE LA FECHA DEL SERVICIO: LO DECIDE EL AUDITOR"

    def _apartada(self, caso: str, eps: str, fecha: date, **mas) -> dict:
        nueva, _ = sin_la_fila_de_un_contrato_que_no_regia(
            _FILAS[caso](), eps=eps, fecha_servicio=fecha, **mas
        )
        return nueva

    def test_con_solo_la_radicacion_avisa_con_las_tres_cifras(self):
        info = self._apartada("M269", "DISPENSARIO MEDICO", date(2026, 8, 10), fecha_cierta=False)
        aviso = excedente_con_el_contrato_apartado(info)
        assert "el contrato 440-DIGSA/DMBUG-2025 terminó el 30/07/2026" in aviso
        assert "lo pactado era $ 9.932.708 y se facturaron $ 10.925.600" in aviso
        assert "la diferencia, $ 992.892, le daría la razón a la entidad" in aviso
        assert "RIPS de la factura" in aviso
        # 26-11-2026 (P-251, MG-25): ya no dice cuánto defender ni que se escriba lo
        # aceptado en «Valor aceptado».
        assert "«Valor aceptado»" not in aviso and "decida" not in aviso.lower()

    def test_con_la_fecha_del_rips_no_hay_nada_que_decidir(self):
        """El servicio es posterior al contrato: su tarifa no aplica."""
        info = self._apartada("M269", "DISPENSARIO MEDICO", date(2026, 9, 1))
        assert excedente_con_el_contrato_apartado(info) == ""

    def test_si_el_contrato_empezo_despues_tampoco(self):
        """El servicio es anterior a la radicación: no pudo caer en ese contrato."""
        info = self._apartada("M269", "DISPENSARIO MEDICO", date(2025, 10, 15), fecha_cierta=False)
        assert "fila_apartada" in info
        assert excedente_con_el_contrato_apartado(info) == ""

    def test_sin_lo_facturado_no_hay_cuenta(self):
        info = self._apartada("M227", "DISPENSARIO MEDICO", date(2026, 8, 31), fecha_cierta=False)
        assert excedente_con_el_contrato_apartado(info) == ""

    def test_si_lo_facturado_no_supera_lo_del_contrato_no_avisa(self):
        fila = _fila(
            "341303", "RESECCION", 9932708.0, "440-DIGSA-DMBUG-2025", valor_facturado=9932708.0
        )
        info, _ = sin_la_fila_de_un_contrato_que_no_regia(
            fila, eps="DISPENSARIO MEDICO", fecha_servicio=date(2026, 8, 10), fecha_cierta=False
        )
        assert excedente_con_el_contrato_apartado(info) == ""

    def test_el_total_de_varias_unidades_no_se_compara_con_una(self):
        info = self._apartada("M269", "DISPENSARIO MEDICO", date(2026, 8, 10), fecha_cierta=False)
        assert excedente_con_el_contrato_apartado({**info, "unidades": 3}) == ""
        assert excedente_con_el_contrato_apartado(
            {**info, "unidades": 3, "facturado_es_unitario": True}
        )

    @pytest.mark.parametrize("info", [None, {}, {"encontrada": True}, {"fila_apartada": "x"}])
    def test_sin_fila_apartada_no_dice_nada(self, info):
        assert excedente_con_el_contrato_apartado(info) == ""

    def test_m269_el_motor_recomienda_revisar_y_muestra_la_cuenta(self, monkeypatch):
        r, _ = _correr(monkeypatch, "M269", [_neutro("M269")], info_tarifa=_FILAS["M269"]())
        assert r.accion_ia == "REVISAR"
        texto = re.sub(r"<[^>]+>", " ", r.dictamen or "")
        assert self._RECUADRO in texto
        assert "lo pactado era $ 9.932.708 y se facturaron $ 10.925.600" in texto
        assert "$ 992.892" in texto
        # 26-11-2026 (MG-25, P-251): el recuadro ya no recomienda dejar de defender.
        assert "El escrito defiende toda la glosa: desde el motor no se acepta nada" in texto
        assert "no recomienda defender" not in texto
        # La cuenta va en el recuadro para el auditor, no en el escrito que se radica.
        from app.services.dictamen_secciones import argumentacion_html

        escrito = re.sub(r"<[^>]+>", " ", argumentacion_html(r.dictamen) or "")
        assert "992.892" not in escrito and "9.932.708" not in escrito

    def test_m300_tambien_con_el_texto_fijo_del_motor(self, monkeypatch):
        """30-11-2026. Con la malla del 28-07, el CSS009-2024 de COMPENSAR había
        terminado el 03-04-2026 y salía el recuadro de la fecha. La malla del
        18-11-2026 lo lleva hasta el 03-04-2027: ahora rige, la fila es la de su
        anexo y la cuenta, que favorece a la entidad, también la decide el auditor."""
        r, _ = _correr(monkeypatch, "M300", [_neutro("M300")], info_tarifa=_FILAS["M300"]())
        assert r.accion_ia == "REVISAR"
        texto = " ".join(re.sub(r"<[^>]+>", " ", r.dictamen or "").split())
        assert self._RECUADRO not in texto
        assert "LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD: LO DECIDE EL AUDITOR" in texto
        assert "con el contrato CSS009-2024" in texto
        assert "la diferencia, $ 572.100, favorece a la entidad" in texto
        assert "desde el motor no se acepta nada (MG-25)" in texto

    def test_m269_con_el_rips_despues_del_contrato_no_hay_recuadro(self, monkeypatch):
        r, _ = _correr(
            monkeypatch,
            "M269",
            [_neutro("M269")],
            info_tarifa=_FILAS["M269"](),
            fecha_del_rips="2026-09-01",
        )
        assert self._RECUADRO not in re.sub(r"<[^>]+>", " ", r.dictamen or "")

    def test_m227_sin_lo_facturado_no_hay_recuadro(self, monkeypatch):
        r, _ = _correr(monkeypatch, "M227", [_neutro("M227")], info_tarifa=_FILAS["M227"]())
        assert self._RECUADRO not in re.sub(r"<[^>]+>", " ", r.dictamen or "")
        assert r.accion_ia != "REVISAR"


# ═══════════════════════════════════════════════════════════════════════
#  2 · Tres formas de negar el cobro doble que el freno no veía (MG-01)
# ═══════════════════════════════════════════════════════════════════════

_NIEGAN = [
    # M222
    "DADO QUE NO SE HA COMPROBADO NINGÚN REGISTRO DE FACTURACIÓN DUPLICADA EN LA FACTURA "
    "HUS9822201000 NI EN LA FACTURA HUS9747256013 MENCIONADA POR LA ENTIDAD.",
    # M232: el adverbio va delante del participio.
    "EL SERVICIO DE RESONANCIA MAGNÉTICA, FACTURADO POR UN VALOR DE $ 662.400, NO HA SIDO "
    "PREVIAMENTE COBRADO EN OTRA FACTURA SEGÚN LOS REGISTROS DISPONIBLES.",
    "EL SERVICIO NO FUE ANTERIORMENTE FACTURADO EN NINGUNA OTRA FACTURA.",
    # M291: «FUÉ», con tilde.
    "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO YA FUÉ COBRADO EN LA FACTURA "
    "HUS9795875850 DEL 05/08/2026 NO SE AJUSTA A LA REALIDAD.",
    "EL SERVICIO NO FUÉ FACTURADO EN OTRA FACTURA.",
    # M277
    "FUE FACTURADO ÚNICAMENTE EN LA FACTURA HUS9827701000 Y NO SE HA COMPROBADO REGISTRO DE "
    "COBRO DUPLICADO EN OTRA FACTURA.",
    "NO SE HA ENCONTRADO REGISTRO DE DOBLE FACTURACIÓN DEL SERVICIO.",
    "NO SE HA HALLADO EVIDENCIA DE QUE EL SERVICIO SE HAYA COBRADO DOS VECES.",
]
_NO_NIEGAN = [
    # La fórmula de MG-01 y lo condicionado.
    "EL HOSPITAL VERIFICARÁ EL REGISTRO DE FACTURACIÓN Y, EN CASO DE CONFIRMARSE UN COBRO "
    "DUPLICADO, RECONOCERÁ EL VALOR OBJETADO.",
    "SI NO SE HA COMPROBADO NINGÚN REGISTRO DE FACTURACIÓN DUPLICADA, SE APORTARÁ EL DE CADA UNA.",
    "SI EL SERVICIO NO HA SIDO PREVIAMENTE COBRADO EN OTRA FACTURA, SE APORTARÁ EL REGISTRO.",
    # Lo que dice la entidad, sin negarlo.
    "LA ENTIDAD AFIRMA QUE EL SERVICIO YA FUÉ COBRADO EN LA FACTURA HUS9795875850.",
    # «No se ha verificado» algo que no es del cobro doble.
    "NO SE HA VERIFICADO NINGÚN SOPORTE DE LA AUTORIZACIÓN QUE EXIGE LA ENTIDAD.",
    # Verificar el registro (con artículo) es justo lo que pide la fórmula.
    "A LA FECHA NO SE HA VERIFICADO EL REGISTRO DE CADA CONSULTA; EL HOSPITAL LO HARÁ.",
]


class TestElCobroDobleQueElFrenoNoVeia:
    @pytest.mark.parametrize("frase", _NIEGAN)
    def test_niega_el_cobro_doble(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is not None

    @pytest.mark.parametrize("frase", _NO_NIEGAN)
    def test_no_lo_niega(self, frase):
        assert gs.donde_niega_la_duplicidad(frase) is None

    @pytest.mark.parametrize("caso", ["M222", "M232", "M277", "M291"])
    def test_los_escritos_que_salieron_listo_se_reconocen(self, caso):
        assert gs.donde_niega_la_duplicidad(ESCRITOS[caso]) is not None

    def test_la_glosa_que_dice_fue_con_tilde_tambien_es_un_cobro_doble_precisado(self):
        assert gs._cobro_doble_concreto(
            "EL SERVICIO YA FUÉ COBRADO EN LA FACTURA HUS9795875850 DEL 05/08/2026"
        )

    @pytest.mark.parametrize("caso", ["M222", "M232", "M291"])
    def test_si_la_ia_insiste_queda_no_listo(self, monkeypatch, caso):
        """En la corrida real salieron LISTO: el segundo intento se pidió por otra
        cosa y el motor se quedó con este, que niega."""
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso]])
        assert len(recibido) >= 2, "se le pide a la IA la fórmula de MG-01"
        assert "El escrito niega el cobro doble que precisa la entidad" in recibido[1][1]
        assert _MOTIVO_COBRO_DOBLE in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    @pytest.mark.parametrize("caso", ["M222", "M232", "M291"])
    def test_si_la_ia_corrige_con_la_formula_queda_listo(self, monkeypatch, caso):
        c = _CASOS_4[caso]
        formula = (
            f"ESE HUS NO ACEPTA LA GLOSA {c['codigo_principal']} DE PLANO, INTERPUESTA POR "
            f"{c['eps']}, POR VALOR OBJETADO DE {c['valor_principal']}. EL HOSPITAL VERIFICARÁ "
            "EL REGISTRO DE CADA SERVICIO Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR; "
            "DE LO CONTRARIO, APORTARÁ EL REGISTRO DE CADA UNO. SE SOLICITA EL LEVANTAMIENTO DE "
            "LA GLOSA EN LO QUE NO CORRESPONDA."
        )
        r, recibido = _correr(monkeypatch, caso, [ESCRITOS[caso], formula])
        assert len(recibido) >= 2
        assert _MOTIVO_COBRO_DOBLE not in (r.motivos_bloqueo or [])
        assert r.accion_ia == "REVISAR"

    def test_la_bateria_usa_el_mismo_detector(self):
        """Por eso el Excel de la tanda 3 tampoco marcó estos escritos: el chequeo
        `no_niega_duplicidad` de `tools/probar_ia.py` llama al freno del motor."""
        fuente = (RAIZ / "tools" / "probar_ia.py").read_text("utf-8")
        assert "donde_niega_la_duplicidad" in fuente


# ═══════════════════════════════════════════════════════════════════════
#  3 · «CONTRATO NO. 12076…»: ese «NO.» es «número», no una negación (MG-12)
# ═══════════════════════════════════════════════════════════════════════

_AFIRMAN_EL_CONTRATO = [
    # M224 (FOMAG)
    "EL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012 ESTABLECE UN DESCUENTO DEL 20% SOBRE LA TARIFA "
    "SOAT PARA EL CUPS 867104.",
    "EL CONTRATO NO. 12076-359-2025 ESTABLECE UN DESCUENTO DEL 20% SOBRE LA TARIFA SOAT.",
    # M202 (POSITIVA)
    "EL VALOR FACTURADO DE $ 102.600 SE APLICA CON LA TARIFA SOAT -15% PACTADA EN EL CONTRATO "
    "NO. 0525 DE 2017 Y OTROSÍ NO. 03.",
    # Las otras formas de abreviar «número».
    "EL CONTRATO N.º 0525 DE 2017 SE ENCUENTRA VIGENTE.",
    "EL CONTRATO NRO. 0525 DE 2017 CUBRE LA ATENCIÓN.",
    "EL CONTRATO NÚM. 0525 DE 2017 RIGE LA RELACIÓN ENTRE LAS PARTES.",
    "EL CONTRATO No. 12076-359-2025 SE ENCUENTRA VIGENTE.",
    "EL ACTA DE NEGOCIACIÓN TARIFARIA Nº 012 SE ENCUENTRA VIGENTE.",
]
_NO_AFIRMAN_EL_CONTRATO = [
    # La negación de verdad sigue sin contar (P-71: decir que no está vigente no se frena).
    "EL CONTRATO NO ESTÁ VIGENTE.",
    "EL CONTRATO NO. 12076-359-2025 NO SE ENCUENTRA VIGENTE.",
    "EL ACTA DE NEGOCIACIÓN TARIFARIA NO ESTABLECE UN DESCUENTO PARA ESTE SERVICIO.",
    # Nombrar el contrato sin afirmar nada, lo condicionado y lo que dice la entidad.
    "LA GLOSA MENCIONA EL CONTRATO NO. 12076-359-2025 Y NO PRECISA LA CLÁUSULA.",
    "SI EL CONTRATO NO. 12076-359-2025 ESTABLECE UN DESCUENTO, LA ENTIDAD DEBE CITAR LA CLÁUSULA.",
    # Un «NO.» que no va pegado a un número no se toca.
    "LA ENTIDAD DICE QUE NO. EL HOSPITAL PONE A DISPOSICIÓN LA HISTORIA CLÍNICA.",
]


class TestElNumeroDelContratoNoEsUnaNegacion:
    @pytest.mark.parametrize("frase", _AFIRMAN_EL_CONTRATO)
    def test_afirma_la_vigencia_o_la_tarifa(self, frase):
        assert afirmaciones_del_contrato(frase, eps="FOMAG")

    @pytest.mark.parametrize("frase", _NO_AFIRMAN_EL_CONTRATO)
    def test_no_afirma_nada(self, frase):
        assert afirmaciones_del_contrato(frase, eps="FOMAG") == []

    def test_la_abreviatura_cambia_sin_correr_las_letras(self):
        texto = "CONTRATO NO. 12076, OTROSÍ N.º 03, ACTA NRO. 012 Y ANEXO NÚM. 1. LA ENTIDAD DICE QUE NO."
        cambiado = _sin_la_abreviatura_de_numero(texto)
        assert len(cambiado) == len(texto)
        assert cambiado == (
            "CONTRATO Nº  12076, OTROSÍ Nº  03, ACTA Nº   012 Y ANEXO Nº   1. LA ENTIDAD DICE QUE NO."
        )

    @pytest.mark.parametrize("caso", ["M202", "M224"])
    def test_los_escritos_que_salieron_listo_se_reconocen(self, caso):
        assert afirmaciones_del_contrato(_solo_la_ia(ESCRITOS[caso]), eps=_CASOS_4[caso]["eps"])

    @pytest.mark.parametrize("caso", ["M202", "M224"])
    def test_si_la_ia_insiste_queda_no_listo(self, monkeypatch, caso):
        r, recibido = _correr(monkeypatch, caso, [_solo_la_ia(ESCRITOS[caso])])
        assert len(recibido) >= 2, "se le pide a la IA quitar la afirmación"
        assert _MOTIVO_CONTRATO in (r.motivos_bloqueo or [])

    @pytest.mark.parametrize("caso", ["M202", "M224"])
    def test_el_escrito_que_no_afirma_nada_sigue_listo(self, monkeypatch, caso):
        """El párrafo de tarifa que pega el motor no dispara el freno (tanda 2)."""
        r, _ = _correr(monkeypatch, caso, [_neutro(caso)])
        assert _MOTIVO_CONTRATO not in (r.motivos_bloqueo or [])
