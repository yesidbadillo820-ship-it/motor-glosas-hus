"""P-86 (G-73, 09-12-2026): la pregunta a los PDF busca también lo mismo
dicho con otras palabras.

«¿Dónde se aplicó la vacuna antitetánica?» no encontraba la página que dice
«toxoide tetánico». Yesid, el 09-12-2026: «R: de acuerdo con las 54»; lo
propuesto era «una lista corta de sinónimos médicos, a la vista en el código».
La lista es `_SINONIMOS_MEDICOS` de `app/services/consulta_soportes.py`.

Lo que la lista no tiene lo sigue cubriendo el aviso de las páginas sin ver
(`TestLasQueLoDicenConOtrasPalabras` en `test_consulta_soportes.py`).
"""

from __future__ import annotations

import pytest

from app.services import consulta_soportes as cs

RELLENO = "Nota de evolucion: paciente en manejo por cirugia general, renglon {} sin novedad"


def _doc(*paginas: str) -> cs.Documento:
    return cs.Documento(archivo="HC.pdf", origen=cs.ORIGEN_SUBIDO, paginas=list(paginas))


def _relleno(n: int = 40) -> str:
    return "\n".join(RELLENO.format(i) for i in range(n))


def _terminos(pregunta: str) -> dict[str, float]:
    return dict(cs.terminos_de_la_pregunta(pregunta))


class TestElCasoDeP86:
    PREGUNTA = "¿Dónde se aplicó la vacuna antitetánica?"

    def test_busca_el_toxoide_tetanico_como_titulo(self):
        t = _terminos(self.PREGUNTA)
        assert t["toxoide tetanico"] == 3.0  # varias palabras: señal fuerte
        assert t["toxoide"] == 1.0

    def test_la_pagina_que_dice_toxoide_tetanico_entra_primero(self):
        """12 páginas que no caben enteras; solo la 10 dice lo preguntado, con
        otras palabras. Antes quedaba sin ver; ahora es la que más pesa."""
        paginas = [_relleno() for _ in range(12)]
        paginas[9] = "NOTA DE ENFERMERIA\nSe administra toxoide tetánico 0.5 ml IM\n" + _relleno()
        sel = cs.escoger_paginas([_doc(*paginas)], self.PREGUNTA)
        assert sel.hubo_aciertos
        assert (0, 9) in sel.elegidas
        assert (0, 9) not in sel.sin_ver and (0, 9) not in sel.por_fuera

    def test_lo_que_la_lista_no_tiene_sigue_sin_ver(self):
        """«Td adulto» no está en la lista: la página sigue contándose como
        no vista y la respuesta no puede ser «No aparece»."""
        paginas = [_relleno() for _ in range(12)]
        paginas[9] = "NOTA DE ENFERMERIA\nSe administra Td adulto 0.5 ml IM\n" + _relleno()
        sel = cs.escoger_paginas([_doc(*paginas)], self.PREGUNTA)
        assert not sel.hubo_aciertos
        assert (0, 9) in sel.por_fuera


@pytest.mark.parametrize(
    "pregunta, en_la_pagina",
    [
        ("¿Dónde está la escanografía de cráneo?", "TOMOGRAFIA DE CRANEO SIMPLE"),
        ("¿Dónde está la tomografía de cráneo?", "ESCANOGRAFIA DE CRANEO SIMPLE"),
        ("¿Dónde dice la transfusión?", "Se transfunden 2 unidades"),
        ("¿Dónde dice que se transfundió?", "HEMOCOMPONENTE: plaquetas"),
        ("¿Dónde está la glucometría?", "glicemia capilar de las 06:00"),
        ("¿Dónde dice la glicemia?", "GLUCOMETRIA 110 mg/dl"),
        ("¿Dónde está el hemograma?", "CUADRO HEMATICO completo"),
        ("¿Dónde está el uroanálisis?", "PARCIAL DE ORINA: normal"),
        ("¿Dónde dice la hemodiálisis?", "terapia de reemplazo renal intermitente"),
        ("¿Cuándo lo intubaron?", "intubacion orotraqueal sin complicaciones"),
        ("¿Dónde está la nebulización?", "TERAPIA RESPIRATORIA: micronebulizacion"),
        ("¿Dónde está el electrocardiograma?", "EKG: ritmo sinusal"),
        ("¿Dónde dice el oxígeno?", "por canula nasal a 2 litros"),
        ("¿Dónde dice la vacuna?", "Se aplica biologico en deltoides"),
    ],
)
def test_lo_mismo_con_otras_palabras(pregunta, en_la_pagina):
    """La página dice lo preguntado con otras palabras y no comparte con la
    pregunta ninguna palabra que cuente: sin la lista no era candidata."""
    paginas = [_relleno(5), en_la_pagina + "\n" + _relleno(5), _relleno(5)]
    sel = cs.escoger_paginas([_doc(*paginas)], pregunta)
    assert sel.hubo_aciertos, pregunta
    planas = [cs.normalizar(p) for p in paginas]
    pesos = _terminos(pregunta)
    nombran = {i for i, plana in enumerate(planas) for t in pesos if cs._donde(plana, t) >= 0}
    assert nombran == {1}, (pregunta, nombran)


class TestLaListaSeQuedaCortaYVisible:
    def test_es_corta(self):
        assert 1 <= len(cs._SINONIMOS_MEDICOS) <= 15

    @pytest.mark.parametrize("grupo", cs._SINONIMOS_MEDICOS, ids=lambda g: g[0][0])
    def test_se_escribe_como_se_compara(self, grupo):
        """La pregunta y la página se comparan en minúsculas y sin tildes: un
        término con tilde o mayúscula no encontraría nada."""
        disparadores, buscados = grupo
        for t in disparadores + buscados:
            assert t == cs.normalizar(t), t

    @pytest.mark.parametrize("grupo", cs._SINONIMOS_MEDICOS, ids=lambda g: g[0][0])
    def test_sin_siglas_de_dos_letras(self, grupo):
        """«Td» o «rx» atraparían cualquier palabra que empiece igual. Solo
        «o2» (oxígeno), que no es el comienzo de ninguna palabra."""
        disparadores, buscados = grupo
        for t in disparadores + buscados:
            assert len(t) >= 3 or t == "o2", t

    def test_no_toca_las_preguntas_que_no_la_disparan(self):
        """La pregunta de Yesid del 19-10 (la cirugía) busca lo mismo que antes."""
        pregunta = (
            "en donde dice que se le realiza el procediendo y debe decir la fecha el medico y todo"
        )
        medicos = {b for _, buscados in cs._SINONIMOS_MEDICOS for b in buscados}
        assert not medicos & set(_terminos(pregunta))
