"""Los conceptos con la misma glosa van juntos en el texto de la glosa (01-12-2026).

Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS». La importación del Excel de
recepción arma el texto de la glosa con un bloque por concepto
(`recepcion_service.componer_texto_desde_conceptos`) y lo cortaba en 30.000 letras. La
GL-7063 de MUNDIAL trae 129 conceptos; la GL-7071, 50, y la GL-8045 de AXA, 84: las tres
se cortaban. Con el texto cortado la IA no veía los últimos conceptos, y el motor dejaba
de leer el texto por bloques (`multi_codigo._bloques_del_lote`, «[... truncado]»): no
repartía el valor ni la sección de cada causal.

Ahora los renglones con la misma glosa van en un solo bloque, con la regla de «⚡
Analizar todos» (MG-24, `respuesta_del_concepto.llave_del_grupo`): el mismo código y la
misma observación, y en las de tarifa también el mismo servicio. El bloque dice cuántos
renglones junta, trae cada servicio con su valor, el total y la observación una sola
vez. Lo que se prueba:

1. un concepto solo queda exactamente como antes;
2. la regla de MG-24, y que sin servicio o sin valor el renglón va solo;
3. cada lector del texto sigue viendo cada renglón con su valor:
   - `factura_de_compra.renglones_del_lote`;
   - el aviso de lo facturado (`glosa_service._cada_renglon_con_sus_cifras`);
   - el servicio del renglón (`parsers_glosa._servicio_del_renglon_del_concepto`);
   - el reparto por causal (`multi_codigo.valores_por_codigo`);
   - la observación de la entidad (`lo_que_pide_la_entidad`);
4. una glosa armada con la forma de la GL-7063 (129 conceptos) ya no se corta;
5. si aun así no cabe, se corta entre bloques y dice cuántos conceptos faltan;
6. (03-12-2026) el bloque que no cabe va resumido y no se lleva los de después; el que
   ni resumido cabe se salta, y la marca cuenta solo esos conceptos.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.recepcion_service as recepcion
from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, componer_texto_desde_conceptos
from app.utils.parsers_glosa import RENGLONES_CON_LA_MISMA_GLOSA, renglones_del_bloque

MUNDIAL = "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"
OBS_CO = "CO0701 MEDICAMENTO: MUNDIAL 7031 SE OBJETA MEDICAMENTO NO CUBIERTO POR LA POLIZA SOAT"
OBS_CL = (
    "CL0101 HABITACION DE CUATRO O MAS CAMAS: MUNDIAL 6012 SE OBJETAN DIAS DE ESTANCIA NO "
    "PERTINENTES. DE ACUERDO CON SOPORTES SE EVIDENCIA FALTA DE OPORTUNIDAD EN LA DEFINICION "
    "DE CONDUCTA"
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _glosa(db, conceptos: list[dict]) -> GlosaRecord:
    g = GlosaRecord(eps=MUNDIAL, factura="HUS0000551657")
    db.add(g)
    db.flush()
    for c in conceptos:
        db.add(ConceptoGlosaRecord(glosa_id=g.id, factura=g.factura, **c))
    db.flush()
    return g


def _concepto(codigo="CO0701", cups="20004032-1", desc="ACETAMINOFEN 500 MG", valor=10_000, **kw):
    base = dict(
        codigo_glosa=codigo,
        nombre_glosa="Cobertura",
        cups_codigo=cups,
        cups_descripcion=desc,
        centro_costo="734005 - FARMACIA",
        valor_objetado=valor,
        observacion_eps=OBS_CO,
    )
    base.update(kw)
    return base


# ─── 1 y 2. El bloque y la regla de MG-24 ─────────────────────────────────


class TestElBloque:
    def test_un_concepto_solo_queda_como_siempre(self, db):
        g = _glosa(db, [_concepto(valor=47_800)])
        assert componer_texto_desde_conceptos(db, g) == (
            f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura HUS0000551657 — 1 concepto(s) "
            "objetado(s) por la EPS:\n\n"
            "CONCEPTO 1: CO0701 — Cobertura\n"
            "Servicio/CUPS: 20004032-1 — ACETAMINOFEN 500 MG\n"
            "Centro de costo: 734005 - FARMACIA\n"
            "Valor objetado: $47.800\n"
            f"Observación EPS: {OBS_CO}"
        )

    def test_los_renglones_con_la_misma_glosa_van_en_un_bloque(self, db):
        g = _glosa(
            db,
            [
                # La cifra que la entidad pega al final es de cada renglón (MG-24).
                _concepto(
                    cups="A1", desc="ACETAMINOFEN", valor=10_000, observacion_eps=OBS_CO + "$10000"
                ),
                _concepto(
                    cups="B2", desc="DIPIRONA", valor=20_000, observacion_eps=OBS_CO + "$20000"
                ),
                _concepto(
                    cups="C3", desc="OMEPRAZOL", valor=30_000, observacion_eps=OBS_CO + "$30000"
                ),
            ],
        )
        texto = componer_texto_desde_conceptos(db, g)
        assert "3 concepto(s) objetado(s) por la EPS, en 1 bloques" in texto
        assert texto.count("CONCEPTO ") == 1
        assert f"{RENGLONES_CON_LA_MISMA_GLOSA}: 3" in texto
        assert "Servicio/CUPS: A1 — ACETAMINOFEN ($10.000)" in texto
        assert "Servicio/CUPS: C3 — OMEPRAZOL ($30.000)" in texto
        assert "Valor objetado: $60.000" in texto
        assert texto.count("Observación EPS:") == 1
        assert texto.endswith(f"Observación EPS: {OBS_CO}")  # sin la cifra de un renglón

    def test_otra_observacion_u_otro_codigo_es_otro_bloque(self, db):
        g = _glosa(
            db,
            [
                _concepto(cups="A1"),
                _concepto(cups="B2", observacion_eps=OBS_CO + " SIN AUTORIZACION"),
                _concepto(codigo="SO0201", cups="C3"),
                _concepto(cups="D4"),
            ],
        )
        texto = componer_texto_desde_conceptos(db, g)
        assert texto.count("CONCEPTO ") == 3
        # El primero y el último van juntos, en el lugar del primero.
        assert texto.index("A1") < texto.index("D4") < texto.index("CONCEPTO 2:")

    def test_las_de_tarifa_solo_se_juntan_con_el_mismo_servicio(self, db):
        tarifa = dict(
            codigo="TA0201", observacion_eps="TA0201 DIFERENCIA EN LA TARIFA DE LA CONSULTA"
        )
        g = _glosa(
            db,
            [
                _concepto(cups="39143", **tarifa),
                _concepto(cups="39145", **tarifa),
                _concepto(cups="39143", **tarifa),
            ],
        )
        texto = componer_texto_desde_conceptos(db, g)
        assert texto.count("CONCEPTO ") == 2
        assert texto.count("Servicio/CUPS: 39143") == 2  # los dos 39143 juntos

    @pytest.mark.parametrize(
        "cambio",
        [
            dict(cups_codigo=None, cups_descripcion=None),  # sin servicio
            dict(valor_objetado=0),  # sin valor
            dict(observacion_eps=None),  # sin observación (MG-24)
        ],
    )
    def test_sin_servicio_sin_valor_o_sin_observacion_va_solo(self, db, cambio):
        g = _glosa(db, [_concepto(cups="A1", **cambio), _concepto(cups="B2", **cambio)])
        texto = componer_texto_desde_conceptos(db, g)
        assert texto.count("CONCEPTO ") == 2
        assert RENGLONES_CON_LA_MISMA_GLOSA not in texto


# ─── 3. Los lectores ven cada renglón con su valor ────────────────────────


@pytest.fixture
def texto_agrupado(db):
    """Tres medicamentos con la misma glosa y una estancia con otra causal."""
    g = _glosa(
        db,
        [
            _concepto(cups="A1", desc="ACETAMINOFEN", valor=10_000),
            _concepto(cups="B2", desc="DIPIRONA", valor=20_000),
            _concepto(
                codigo="CL0101",
                cups="38113",
                desc="HABITACION BIPERSONAL",
                valor=400_000,
                observacion_eps=OBS_CL,
            ),
            _concepto(cups="C3", desc="OMEPRAZOL", valor=30_000),
        ],
    )
    return componer_texto_desde_conceptos(db, g)


class TestLosLectores:
    def test_el_bloque_se_lee_renglon_por_renglon(self, texto_agrupado):
        bloque = texto_agrupado.split("CONCEPTO 1:")[1].split("CONCEPTO 2:")[0]
        assert renglones_del_bloque(bloque) == [
            {"codigo": "A1", "descripcion": "ACETAMINOFEN", "valor": "10.000"},
            {"codigo": "B2", "descripcion": "DIPIRONA", "valor": "20.000"},
            {"codigo": "C3", "descripcion": "OMEPRAZOL", "valor": "30.000"},
        ]
        assert renglones_del_bloque("CONCEPTO 2: CL0101\nValor objetado: $1") is None

    def test_si_falta_un_renglon_no_se_adivina(self):
        bloque = (
            "CONCEPTO 1: CO0701\nRenglones con esta misma glosa: 3\n"
            "Servicio/CUPS: A1 — X ($1.000)\nServicio/CUPS: B2 — Y ($2.000)\n"
        )
        assert renglones_del_bloque(bloque) == []

    def test_la_factura_de_compra_ve_cada_renglon(self, texto_agrupado):
        from app.services.factura_de_compra import renglones_del_lote

        renglones = renglones_del_lote(texto_agrupado)
        assert [(r["causal"], r["codigo"], r["objetado"]) for r in renglones] == [
            ("CO0701", "A1", 10_000),
            ("CO0701", "B2", 20_000),
            ("CO0701", "C3", 30_000),
            ("CL0101", "38113", 400_000),
        ]
        assert renglones[0]["descripcion"] == "ACETAMINOFEN"
        assert renglones[0]["observacion"] == OBS_CO

    def test_el_aviso_de_lo_facturado_mide_cada_renglon(self, texto_agrupado):
        from app.services.glosa_service import _cada_renglon_con_sus_cifras

        cifras = [
            (c, o)
            for c, _p, _f, o in _cada_renglon_con_sus_cifras(texto_agrupado, ["CO0701", "CL0101"])
        ]
        assert ("CO0701", 30_000.0) in cifras and ("CO0701", 60_000.0) not in cifras
        assert ("CL0101", 400_000.0) in cifras

    def test_lo_que_facturo_la_entidad_se_compara_con_cada_renglon(self, db):
        """«Facturado por $25.000» en la observación de un grupo de tres renglones de
        $10.000: ninguno supera lo facturado, aunque el bloque sume $30.000."""
        from app.services.glosa_service import renglon_que_supera_lo_facturado

        obs = "CO0701 SE OBJETA EL MEDICAMENTO FACTURADO POR $25.000 SIN COBERTURA"
        g = _glosa(
            db,
            [_concepto(cups=c, valor=10_000, observacion_eps=obs) for c in ("A1", "B2", "C3")]
            + [
                _concepto(
                    codigo="SO0201", cups="D4", valor=5_000, observacion_eps="SO0201 SIN SOPORTE"
                )
            ],
        )
        texto = componer_texto_desde_conceptos(db, g).upper()
        assert renglon_que_supera_lo_facturado(texto, ["CO0701", "SO0201"]) is None

    def test_el_servicio_del_renglon_sin_el_valor(self, texto_agrupado):
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        assert _servicio_del_renglon_del_concepto(texto_agrupado, "B2") == ("B2", "DIPIRONA")

    def test_varios_dias_de_la_misma_estancia_son_ese_servicio(self, db):
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        g = _glosa(
            db,
            [
                _concepto(codigo="CL0101", cups="38113", desc="HABITACION", observacion_eps=OBS_CL)
                for _ in range(5)
            ],
        )
        texto = componer_texto_desde_conceptos(db, g)
        assert _servicio_del_renglon_del_concepto(texto) == ("38113", "HABITACION")

    def test_el_reparto_por_causal_suma_cada_bloque(self, texto_agrupado):
        from app.services.multi_codigo import valores_por_codigo

        valores = valores_por_codigo(texto_agrupado.upper(), ["CO0701", "CL0101"])
        assert valores == {"CO0701": "$ 60.000", "CL0101": "$ 400.000"}

    def test_un_solo_bloque_es_una_sola_observacion(self, db):
        """Como en «Analizar todos»: la observación del grupo es lo que objeta la entidad."""
        from app.services.lo_que_pide_la_entidad import observacion_de_la_entidad

        g = _glosa(db, [_concepto(cups="A1"), _concepto(cups="B2")])
        obs, _cabeza = observacion_de_la_entidad(componer_texto_desde_conceptos(db, g))
        assert obs == OBS_CO


# ─── 4 y 5. La glosa grande ───────────────────────────────────────────────


def _como_la_gl_7063() -> list[dict]:
    """129 conceptos con la forma de la GL-7063 (diagnóstico del 01-12-2026): 9 causales,
    con renglones que repiten la misma observación. Datos inventados, sin pacientes."""
    conceptos = []
    for i in range(60):  # CO0701: la misma observación en 60 medicamentos
        conceptos.append(_concepto(cups=f"2000{i:04d}-1", desc=f"MEDICAMENTO {i}", valor=5_000 + i))
    for i in range(21):  # CL0601: tres observaciones distintas, siete renglones cada una
        conceptos.append(
            _concepto(
                codigo="CL0601",
                cups=f"90{i:04d}",
                desc=f"LABORATORIO {i}",
                valor=20_000,
                observacion_eps=(
                    f"CL0601 LABORATORIO: MUNDIAL 6062 SE OBJETA EL LABORATORIO GRUPO {i % 3} NO "
                    "PERTINENTE DE ACUERDO CON EL DIAGNOSTICO Y EL CUADRO CLINICO DESCRITO EN LA "
                    "HISTORIA, SUJETO A NUEVA AUDITORIA"
                ),
            )
        )
    for i in range(14):  # CL0201: la misma observación
        conceptos.append(
            _concepto(
                codigo="CL0201",
                cups=f"87{i:04d}",
                desc=f"IMAGEN {i}",
                valor=80_000,
                observacion_eps=(
                    "CL0201 IMAGENOLOGIA: MUNDIAL 6022 SE OBJETA EL ESTUDIO NO PERTINENTE NI "
                    "JUSTIFICADO DE ACUERDO CON EL CUADRO CLINICO DESCRITO"
                ),
            )
        )
    for _ in range(7):  # CL0101: los días de la misma estancia
        conceptos.append(
            _concepto(
                codigo="CL0101",
                cups="38113",
                desc="HABITACION",
                valor=400_000,
                observacion_eps=OBS_CL,
            )
        )
    for i in range(27):  # 27 renglones con observaciones distintas (no se juntan)
        conceptos.append(
            _concepto(
                codigo=("FA0502", "FA0105", "TA0601", "CL0801", "TA0101")[i % 5],
                cups=f"99{i:04d}",
                desc=f"SERVICIO {i}",
                valor=15_000 + i,
                observacion_eps=(
                    f"RENGLON {i}: MUNDIAL 3022 SE OBJETA EL CARGO {i} POR FALTA DE SOPORTE DE SU "
                    "REALIZACION EN LA HISTORIA CLINICA ANEXA, LA CUAL NO REGISTRA EL PROCEDIMIENTO "
                    "NI LA HORA DE APLICACION. SE RECONOCERA CON LA PRESENTACION DEL SOPORTE."
                ),
            )
        )
    assert len(conceptos) == 129
    return conceptos


class TestLaGlosaGrande:
    def test_la_glosa_de_129_conceptos_ya_no_se_corta(self, db):
        from app.services.multi_codigo import valores_por_codigo

        g = _glosa(db, _como_la_gl_7063())
        texto = componer_texto_desde_conceptos(db, g)
        assert "[... truncado]" not in texto
        assert "129 concepto(s) objetado(s) por la EPS, en 33 bloques" in texto
        assert len(texto) < recepcion._MAX_TEXTO_CONCEPTOS
        # Y el motor la vuelve a leer por bloques: cada causal con su plata.
        valores = valores_por_codigo(texto.upper(), ["CO0701", "CL0101", "CL0201"])
        assert valores["CL0101"] == "$ 2.800.000"
        assert valores["CL0201"] == "$ 1.120.000"

    def test_si_no_cabe_se_corta_entre_bloques_y_dice_cuantos_faltan(self, db, monkeypatch):
        from app.services.multi_codigo import valores_por_codigo

        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 6_000)
        g = _glosa(db, _como_la_gl_7063())
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 6_000  # con la marca incluida
        ultimo = texto.rsplit("\n\n", 1)[-1]
        assert ultimo.startswith("[... truncado] Faltan ") and "concepto(s)" in ultimo
        # El bloque de antes del corte está entero: termina con su observación.
        assert texto.rsplit("\n\n", 2)[-2].splitlines()[-1].startswith("Observación EPS:")
        # Con la marca, el motor no contesta una parte como si fuera todo.
        assert valores_por_codigo(texto.upper(), ["CO0701", "CL0601"]) == {}
        from app.services.factura_de_compra import renglones_del_lote

        assert renglones_del_lote(texto.upper()) == []


class TestLoQueMostroLaListaDelPC:
    """01-12-2026: la lista de solo lectura del PC (707 glosas cortadas). La GL-9455 de
    SALUD TOTAL (HUS0000566818, 1.328 conceptos casi todos con la misma SO3601) quedaba
    con 224 letras: el encabezado y la marca, sin un solo concepto, porque ese bloque no
    cabía. Y la GL-10113 pasaba del tope por la línea de la marca (30.033 letras)."""

    def test_un_bloque_de_1140_renglones_cabe_con_los_primeros_servicios(self, db):
        from app.services.multi_codigo import valores_por_codigo

        obs = "SO3601 FACTURA TOPE SOAT SIN SOPORTE DE LA ATENCION"
        g = _glosa(
            db,
            [
                _concepto(
                    codigo="SO3601",
                    cups=f"8{i:05d}",
                    desc=f"SERVICIO {i}",
                    valor=1_000,
                    observacion_eps=obs,
                )
                for i in range(1140)
            ],
        )
        texto = componer_texto_desde_conceptos(db, g)
        assert "[... truncado]" not in texto and len(texto) <= recepcion._MAX_TEXTO_CONCEPTOS
        assert f"{RENGLONES_CON_LA_MISMA_GLOSA}: 1140" in texto
        assert texto.count("Servicio/CUPS:") == recepcion._SERVICIOS_POR_BLOQUE_SI_NO_CABE
        assert "… y 1100 renglones más con esta misma glosa, por $1.100.000" in texto
        assert "Valor objetado: $1.140.000" in texto and texto.endswith(f"Observación EPS: {obs}")
        # El bloque abreviado no se lee renglón por renglón (no se adivina), pero el
        # reparto por causal sí sale, con el total.
        bloque = texto.split("CONCEPTO 1:")[1]
        assert renglones_del_bloque(bloque) == []
        assert valores_por_codigo(texto.upper(), ["SO3601", "TA0201"]) == {"SO3601": "$ 1.140.000"}
        from app.services.factura_de_compra import renglones_del_lote

        assert renglones_del_lote(texto) == []

    def test_si_cabe_entera_no_se_abrevia(self, db):
        g = _glosa(db, [_concepto(cups=f"A{i}", valor=1_000) for i in range(60)])
        texto = componer_texto_desde_conceptos(db, g)
        assert texto.count("Servicio/CUPS:") == 60 and "renglones más" not in texto

    def test_el_texto_nunca_pasa_del_tope(self, db, monkeypatch):
        g = _glosa(db, _como_la_gl_7063())
        for tope in (1_000, 3_000, 9_000):
            monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", tope)
            texto = componer_texto_desde_conceptos(db, g)
            assert len(texto) <= tope, tope
            assert "[... truncado]" in texto

    def test_si_ni_el_primer_bloque_cabe_va_cortado_y_no_vacio(self, db, monkeypatch):
        # 04-12-2026: con 800 letras ya cabe con lo mínimo (la prueba de abajo); con 600,
        # ni así, y va cortado.
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 600)
        g = _glosa(db, [_concepto(observacion_eps="SE OBJETA " * 200)])
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 600
        assert "CONCEPTO 1: CO0701" in texto and "Valor objetado: $10.000" in texto
        assert texto.endswith("[... truncado] Faltan 1 concepto(s) que no caben en el texto.")

    def test_el_bloque_solo_que_no_cabe_resumido_entra_con_lo_minimo(self, db, monkeypatch):
        """04-12-2026 (P-307). Con 800 letras iba cortado y con la marca de que faltaba;
        ahora entra con el comienzo de su observación, y no falta ningún concepto."""
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 800)
        g = _glosa(db, [_concepto(observacion_eps="SE OBJETA " * 200)])
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 800 and "[... truncado]" not in texto
        assert "Valor objetado: $10.000" in texto
        assert texto.endswith(recepcion.OBSERVACION_RECORTADA)
        obs = texto.split("Observación EPS: ")[1]
        assert len(obs) - len(recepcion.OBSERVACION_RECORTADA) - 1 <= (
            recepcion._LETRAS_DE_LA_OBSERVACION_LO_MINIMO
        )


# ─── 6. El bloque que no cabe ya no se lleva los demás (03-12-2026) ───────


def _cinco_causales(gigante: int, obs_gigante: str) -> list[dict]:
    """Cinco renglones de causales distintas (cinco bloques); el `gigante` (1 a 5) trae
    la observación `obs_gigante`."""
    codigos = ("FA0502", "TA0601", "SO3601", "CL0801", "CO0701")
    return [
        _concepto(
            codigo=codigo,
            cups=f"88{i}",
            desc=f"SERVICIO {i}",
            valor=10_000 * i,
            observacion_eps=obs_gigante if i == gigante else f"{codigo} SE OBJETA EL CARGO {i}",
        )
        for i, codigo in enumerate(codigos, start=1)
    ]


class TestElBloqueQueNoCabe:
    """La lista del `--aplicar` en el PC (03-12): 365 glosas siguieron cortadas, y en 13
    la marca de corte salía con mucho sitio libre. La GL-1734 del ADRES (62 conceptos en
    5 bloques) quedó con 4.133 letras de 30.000: el primer bloque que no cabía se llevaba
    por delante todos los que venían después. Ahora ese bloque va resumido, y los demás
    siguen."""

    def test_un_bloque_gigante_en_la_mitad_no_se_lleva_los_de_despues(self, db):
        from app.services.multi_codigo import valores_por_codigo

        g = _glosa(db, _cinco_causales(3, "SO3601 SE OBJETA LA ATENCION " * 1500))
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= recepcion._MAX_TEXTO_CONCEPTOS
        assert "[... truncado]" not in texto
        for n, codigo in enumerate(("FA0502", "TA0601", "SO3601", "CL0801", "CO0701"), 1):
            assert f"CONCEPTO {n}: {codigo}" in texto
        # El gigante va con el comienzo de su observación, y lo dice.
        gigante = texto.split("CONCEPTO 3:")[1].split("\n\nCONCEPTO 4:")[0]
        assert gigante.rstrip().endswith(recepcion.OBSERVACION_RECORTADA)
        assert "Valor objetado: $30.000" in gigante
        # Sin faltar ningún concepto, el motor reparte la plata de cada causal.
        valores = valores_por_codigo(texto.upper(), ["FA0502", "SO3601", "CO0701"])
        assert valores == {"FA0502": "$ 10.000", "SO3601": "$ 30.000", "CO0701": "$ 50.000"}

    def test_un_bloque_gigante_de_primero_no_tapa_las_demas_causales(self, db):
        g = _glosa(db, _cinco_causales(1, "FA0502 SE OBJETA LA FACTURA " * 1500))
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= recepcion._MAX_TEXTO_CONCEPTOS
        assert "[... truncado]" not in texto
        assert "CONCEPTO 1: FA0502" in texto and "CONCEPTO 5: CO0701" in texto
        assert recepcion.OBSERVACION_RECORTADA in texto.split("CONCEPTO 2:")[0]

    def test_el_que_ni_resumido_cabe_se_salta_y_la_marca_cuenta_solo_ese(self, db, monkeypatch):
        # 04-12-2026: a 1.200 letras ni con lo mínimo cabe; a 1.500 sí (la prueba de abajo).
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 1_200)
        g = _glosa(db, _cinco_causales(2, "TA0601 SE OBJETA LA TARIFA " * 200))
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 1_200
        assert "CONCEPTO 2:" not in texto
        for n in (1, 3, 4, 5):
            assert f"CONCEPTO {n}:" in texto, n
        assert texto.endswith("[... truncado] Faltan 1 concepto(s) que no caben en el texto.")

    def test_el_que_no_cabe_resumido_entra_con_lo_minimo(self, db, monkeypatch):
        """04-12-2026 (P-307). Con 1.500 letras el bloque 2 se saltaba (su resumen lleva
        1.500 letras de observación) y la IA no leía esa causal. Ahora entra con lo
        mínimo y no falta ninguna."""
        from app.services.multi_codigo import valores_por_codigo

        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 1_500)
        g = _glosa(db, _cinco_causales(2, "TA0601 SE OBJETA LA TARIFA " * 200))
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 1_500 and "[... truncado]" not in texto
        for n in (1, 2, 3, 4, 5):
            assert f"CONCEPTO {n}:" in texto, n
        segundo = texto.split("CONCEPTO 2:")[1].split("\n\nCONCEPTO 3:")[0]
        assert segundo.rstrip().endswith(recepcion.OBSERVACION_RECORTADA)
        assert "Valor objetado: $20.000" in segundo
        assert valores_por_codigo(texto.upper(), ["TA0601", "CO0701"]) == {
            "TA0601": "$ 20.000",
            "CO0701": "$ 50.000",
        }

    def test_el_bloque_resumido_no_se_lee_renglon_por_renglon(self, db, monkeypatch):
        from app.services.factura_de_compra import renglones_del_lote
        from app.services.multi_codigo import valores_por_codigo

        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 2_000)
        obs = "SO3601 FACTURA TOPE SOAT SIN SOPORTE DE LA ATENCION"
        conceptos = [
            _concepto(
                codigo="SO3601",
                cups=f"8{i:05d}",
                desc=f"SERVICIO {i}",
                valor=1_000,
                observacion_eps=obs,
            )  # fmt: skip
            for i in range(100)
        ] + [_concepto()]
        g = _glosa(db, conceptos)
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 2_000 and "[... truncado]" not in texto
        bloque = texto.split("CONCEPTO 1:")[1].split("\n\nCONCEPTO 2:")[0]
        assert bloque.count("Servicio/CUPS:") == 1
        assert "… y 99 renglones más con esta misma glosa, por $99.000" in bloque
        assert "Valor objetado: $100.000" in bloque
        # No se adivinan los renglones que no se ven; el total de cada causal sí sale.
        assert renglones_del_bloque(bloque) == []
        assert renglones_del_lote(texto) == []
        assert valores_por_codigo(texto.upper(), ["SO3601", "CO0701"]) == {
            "SO3601": "$ 100.000",
            "CO0701": "$ 10.000",
        }


# ─── 7. Cada glosa distinta entra primero (04-12-2026, P-307) ─────────────


def _tres_grandes_y_tres_largas() -> list[dict]:
    """Tres bloques de 40 renglones con la misma glosa y tres renglones solos con una
    observación de unas 1.100 letras."""
    conceptos = []
    for b, codigo in enumerate(("SO3601", "CO0701", "CL0601"), start=1):
        obs = f"{codigo} SE OBJETA EL SERVICIO DEL GRUPO {b} POR FALTA DE SOPORTE"
        conceptos += [
            _concepto(
                codigo=codigo,
                cups=f"{b}{i:05d}",
                desc=f"SERVICIO {b}-{i}",
                valor=1_000,
                observacion_eps=obs,
            )
            for i in range(40)
        ]
    for b, codigo in enumerate(("FA0502", "CO0101", "AU0101"), start=4):
        conceptos.append(
            _concepto(
                codigo=codigo,
                cups=f"9{b}",
                desc=f"OTRO {b}",
                valor=10_000 * b,
                observacion_eps=f"{codigo} SE OBJETA PORQUE " + "NO CUMPLE LO PACTADO " * 50,
            )
        )
    return conceptos


class TestCadaGlosaEntraPrimero:
    """La lectura del PC del 04-12 (P-307): 362 glosas seguían cortadas, 85 sin contar
    las de COOSALUD. Los primeros bloques entraban con sus 40 servicios y se gastaban el
    sitio, y las causales de atrás se quedaban por fuera aunque cupieran resumidas: la IA
    no las leía. Ahora entra primero cada glosa distinta con lo mínimo; con lo que sobra,
    las observaciones, y por último los servicios."""

    def test_las_de_atras_ya_no_se_quedan_por_fuera(self, db, monkeypatch):
        from app.services.multi_codigo import valores_por_codigo

        # Con el reparto de antes, a 3.000 letras entraban los tres bloques grandes y
        # faltaban los otros tres conceptos (FA0502, CO0101 y AU0101).
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 3_000)
        g = _glosa(db, _tres_grandes_y_tres_largas())
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 3_000 and "[... truncado]" not in texto
        for n, codigo in enumerate(("SO3601", "CO0701", "CL0601", "FA0502", "CO0101", "AU0101"), 1):
            assert f"CONCEPTO {n}: {codigo}" in texto, codigo
        # Los tres largos van con el comienzo de su observación, y lo dicen.
        assert texto.count(recepcion.OBSERVACION_RECORTADA) == 3
        assert valores_por_codigo(texto.upper(), ["SO3601", "FA0502", "AU0101"]) == {
            "SO3601": "$ 40.000",
            "FA0502": "$ 40.000",
            "AU0101": "$ 60.000",
        }

    def test_con_lo_que_sobra_van_primero_las_observaciones(self, db, monkeypatch):
        # A 5.000 letras caben las tres observaciones enteras, pero no los 40 servicios de
        # ningún bloque grande: cada uno lleva el primero y cuántos más hay.
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 5_000)
        g = _glosa(db, _tres_grandes_y_tres_largas())
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 5_000 and "[... truncado]" not in texto
        assert recepcion.OBSERVACION_RECORTADA not in texto
        assert texto.count("Servicio/CUPS:") == 6
        assert texto.count("… y 39 renglones más con esta misma glosa, por $39.000") == 3

    def test_si_sobra_mas_los_primeros_van_enteros(self, db, monkeypatch):
        # A 7.000 letras, además, el primer bloque grande lleva sus 40 servicios.
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 7_000)
        g = _glosa(db, _tres_grandes_y_tres_largas())
        texto = componer_texto_desde_conceptos(db, g)
        assert len(texto) <= 7_000 and "[... truncado]" not in texto
        assert recepcion.OBSERVACION_RECORTADA not in texto
        primero = texto.split("CONCEPTO 1:")[1].split("\n\nCONCEPTO 2:")[0]
        assert primero.count("Servicio/CUPS:") == 40 and "renglones más" not in primero
        assert texto.count("Servicio/CUPS:") == 45

    def test_el_texto_sale_en_su_orden(self, db, monkeypatch):
        monkeypatch.setattr(recepcion, "_MAX_TEXTO_CONCEPTOS", 3_000)
        g = _glosa(db, _tres_grandes_y_tres_largas())
        texto = componer_texto_desde_conceptos(db, g)
        import re

        assert [int(n) for n in re.findall(r"^CONCEPTO (\d+):", texto, re.M)] == [1, 2, 3, 4, 5, 6]


class TestLaMarcaDeLoQueFalta:
    def test_cuantos_conceptos_dejo_por_fuera(self):
        marca = "[... truncado] Faltan 12 concepto(s) que no caben en el texto."
        assert recepcion.conceptos_que_no_caben(f"CONCEPTO 1: CO0701\n\n{marca}") == 12
        assert recepcion.conceptos_que_no_caben(marca.upper()) == 12  # así lo recibe el motor
        assert recepcion.conceptos_que_no_caben("CONCEPTO 1: CO0701") == 0
        assert recepcion.conceptos_que_no_caben(None) == 0

    def test_lo_que_se_le_dice_al_auditor(self):
        motivo = recepcion.motivo_conceptos_sin_leer(12)
        assert motivo.startswith("Falta revisar 12 concepto(s) de la glosa que la IA no leyó")
        assert "antes de radicar" in motivo
