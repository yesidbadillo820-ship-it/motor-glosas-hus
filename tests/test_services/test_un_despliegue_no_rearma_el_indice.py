"""Un despliegue no vuelve a armar el índice de soportes (19-11-2026).

Yesid, 19-11-2026: «porque esta volviendo hacer los Archivos en el índice cada
vez que hago deploy otra vez como la vez pasada si eso ya se habia arreglado se
supone que ya no iba a reiniciar todo».

LO QUE PASABA. Dos reglas que se contradecían:

- al arrancar, el motor no recorre el servidor si el índice tiene menos de 20 h
  (11-09-2026): «repetirlo porque hubo un despliegue no agrega NADA»;
- el análisis, el re-análisis, la búsqueda de «Soportes» y la ficha de la glosa
  lo daban por frío a las 6 h, y en pleno día lo recorrían entero (129.015
  facturas por la red) y se quedaban esperando. Así se cortó a los 100 s el
  re-análisis de la glosa #9444 el 18-11.

Como el recorrido solo se guarda al terminar, un despliegue a mitad lo perdía:
después del reinicio seguía frío, y el siguiente análisis empezaba otro. Y la
tarjeta de «Soportes» contaba los archivos de ese recorrido desde cero, como si
el índice se estuviera volviendo a hacer.

LO QUE QUEDA. Una sola regla, `HORAS_QUE_VALE_EL_INDICE` (26 h), para el
arranque y para todo lo demás: lo pone al día el recorrido de las 2 a. m. La
tarjeta cuenta los archivos del índice que se está usando, y el avance del
recorrido va aparte.

Cada prueba arma su carpeta de soportes de juguete y guarda el índice aparte.
"""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services import soportes_reindex_scheduler as sch
from app.services.soportes_autodiscovery_service import SoportesIndexer

FACTURA = "HUS548170"


def _expediente(raiz, factura: str, entidad: str = "NUEVA EPS"):
    carpeta = raiz / "11. NOVIEMBRE 2026 - SOPORTES RADICACION" / entidad / "ENV-1" / factura
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"FEV_900006037_{factura}.pdf").write_bytes(b"%PDF-1.4")
    (carpeta / f"HEV_900006037_{factura}.pdf").write_bytes(b"%PDF-1.4")
    return carpeta


@pytest.fixture
def servidor(tmp_path, monkeypatch):
    """El servidor de soportes de juguete, con su índice guardado aparte."""
    monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(tmp_path / "indice.json"))
    monkeypatch.setattr(sas, "_calentando", None, raising=False)
    raiz = tmp_path / "radicacion_2026"
    for n in range(5):
        _expediente(raiz, f"HUS54817{n}")
    return raiz


class _Contado(SoportesIndexer):
    """El indexador de verdad, contando cuántas veces recorre el servidor."""

    def __init__(self, raiz):
        self.recorridos = 0
        super().__init__(raiz=str(raiz))

    def rebuild(self):
        self.recorridos += 1
        return super().rebuild()


def _el_de_la_madrugada(raiz, horas: float) -> None:
    """El índice que dejó el recorrido de las 2 a. m., guardado en disco hace
    `horas`. Es lo que encuentra el motor al reiniciarse."""
    ix = SoportesIndexer(raiz=str(raiz))
    ix.rebuild()
    ix._construido_en = time.time() - horas * 3600
    ix._guardar_en_disco()


def _reiniciar(raiz, monkeypatch) -> _Contado:
    """El motor vuelve después del despliegue: abre el índice guardado."""
    ix = _Contado(raiz)
    monkeypatch.setattr(sas, "get_indexer", lambda: ix)
    return ix


class TestUnaSolaRegla:
    def test_el_arranque_y_el_analisis_usan_las_mismas_horas(self, tmp_path):
        assert sas.HORAS_QUE_VALE_EL_INDICE == 26
        assert sch._HORAS_PARA_NO_REPETIR == sas.HORAS_QUE_VALE_EL_INDICE
        assert SoportesIndexer(raiz=str(tmp_path)).ttl_segundos == 26 * 3600


class TestDespuesDeUnDespliegue:
    """El caso de Yesid: el índice es de esta madrugada y el motor se reinicia
    a media mañana por un despliegue."""

    def test_al_arrancar_no_se_recorre(self, servidor, monkeypatch):
        _el_de_la_madrugada(servidor, horas=9)
        ix = _reiniciar(servidor, monkeypatch)

        asyncio.run(sch._ejecutar_safe(solo_si_hace_falta=True))

        assert ix.recorridos == 0
        assert ix.stats()["facturas_indexadas"] == 5

    def test_el_primer_analisis_tampoco_lo_recorre_ni_lo_espera(self, servidor, monkeypatch):
        """Antes, con 6 h, aquí empezaba un recorrido entero y el análisis lo
        esperaba (la glosa #9444)."""
        _el_de_la_madrugada(servidor, horas=9)
        ix = _reiniciar(servidor, monkeypatch)

        espero = asyncio.run(sas.indice_caliente_sin_congelar())

        assert espero is False and ix.recorridos == 0

    def test_buscar_los_soportes_de_una_factura_tampoco(self, servidor, monkeypatch):
        """La ruta de «Soportes» corre en un hilo aparte: ahí `lookup` sí podía
        recorrer el servidor entero antes de contestar."""
        _el_de_la_madrugada(servidor, horas=9)
        ix = _reiniciar(servidor, monkeypatch)
        hallados: list = []

        hilo = threading.Thread(target=lambda: hallados.extend(ix.lookup(FACTURA)))
        hilo.start()
        hilo.join(10)

        assert ix.recorridos == 0
        assert {s["tipo_codigo"] for s in hallados} == {"FEV", "HEV"}
        assert ix.buscar("NUEVA EPS") and ix.recorridos == 0

    @pytest.mark.parametrize("horas", [1, 9, 20, 25])
    def test_vale_todo_el_dia(self, servidor, monkeypatch, horas):
        _el_de_la_madrugada(servidor, horas=horas)
        assert _reiniciar(servidor, monkeypatch)._esta_caliente()

    def test_lo_que_se_subio_hoy_entra_en_el_recorrido_de_la_madrugada(self, servidor, monkeypatch):
        """El precio de no recorrer de día, como ya lo decía la pantalla: lo que
        se suba al servidor después del recorrido no aparece hasta el próximo
        (o hasta «Volver a armar el índice»)."""
        _el_de_la_madrugada(servidor, horas=9)
        _expediente(servidor, "HUS548199")
        ix = _reiniciar(servidor, monkeypatch)

        assert ix.lookup("HUS548199") == []
        ix.rebuild()  # el de la madrugada, o el botón
        assert {s["tipo_codigo"] for s in ix.lookup("HUS548199")} == {"FEV", "HEV"}


class TestSiElDeLaMadrugadaNoSeHizo:
    def test_al_arrancar_si_se_recorre(self, servidor, monkeypatch):
        _el_de_la_madrugada(servidor, horas=27)
        ix = _reiniciar(servidor, monkeypatch)

        asyncio.run(sch._ejecutar_safe(solo_si_hace_falta=True))

        assert ix.recorridos == 1

    def test_el_analisis_lo_pone_al_dia_antes_de_preguntar(self, servidor, monkeypatch):
        _el_de_la_madrugada(servidor, horas=27)
        _expediente(servidor, "HUS548199")
        ix = _reiniciar(servidor, monkeypatch)

        espero = asyncio.run(sas.indice_caliente_sin_congelar())

        assert espero is True and ix.recorridos == 1
        assert ix._esta_caliente()
        assert ix.lookup("HUS548199", auto_rebuild=False)


class _QueSeDetiene(SoportesIndexer):
    """Un recorrido que se queda quieto a mitad, para mirar la tarjeta."""

    def __init__(self, raiz):
        self.a_mitad = threading.Event()
        self.seguir = threading.Event()
        self.detenerse = False
        super().__init__(raiz=str(raiz))

    def _recorrer_con_contenido(self, raiz):
        for i, carpeta in enumerate(SoportesIndexer._recorrer_con_contenido(raiz)):
            yield carpeta
            if self.detenerse and i == 6:
                self.a_mitad.set()
                self.seguir.wait(10)


class TestLaTarjetaMientrasSeRecorre:
    def test_cuenta_el_indice_en_uso_y_el_avance_aparte(self, servidor):
        ix = _QueSeDetiene(servidor)
        ix.rebuild()
        en_uso = ix.stats()["archivos_indexados"]
        assert en_uso == 10 and ix.stats()["avance_archivos"] is None
        for n in range(5, 9):
            _expediente(servidor, f"HUS54817{n}")
        ix.detenerse = True

        hilo = threading.Thread(target=ix.rebuild)
        hilo.start()
        assert ix.a_mitad.wait(10)
        try:
            a_mitad = ix.stats()
            assert a_mitad["construyendo"] is True
            # Las cifras de arriba son las del índice que se sigue usando…
            assert a_mitad["archivos_indexados"] == en_uso
            assert a_mitad["facturas_indexadas"] == 5
            # …y el recorrido lleva su propia cuenta, que empieza en cero.
            assert 0 <= a_mitad["avance_archivos"] < 18
        finally:
            ix.seguir.set()
            hilo.join(10)

        al_final = ix.stats()
        assert al_final["construyendo"] is False and al_final["avance_archivos"] is None
        assert al_final["archivos_indexados"] == 18 and al_final["facturas_indexadas"] == 9

    def test_lo_que_devuelve_el_recorrido_es_lo_nuevo(self, servidor):
        """El turno de las 2 a. m. anota lo que devuelve `rebuild()`."""
        ix = SoportesIndexer(raiz=str(servidor))
        ix.rebuild()
        _expediente(servidor, "HUS548199")

        stats = ix.rebuild()

        assert stats["archivos_indexados"] == 12 and stats["avance_archivos"] is None

    def test_si_el_servidor_no_contesta_quedan_las_de_antes(self, servidor, monkeypatch):
        from tests._servidor_caido import tumbar_el_servidor

        ix = SoportesIndexer(raiz=str(servidor))
        ix.rebuild()
        tumbar_el_servidor(monkeypatch, servidor)

        stats = ix.rebuild()

        assert stats["archivos_indexados"] == 10 and stats["avance_archivos"] is None
