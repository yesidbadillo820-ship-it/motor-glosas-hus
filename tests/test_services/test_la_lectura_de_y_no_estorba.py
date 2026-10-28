"""Leer los PDF radicados en Y: no frena al resto del motor (MP-13).

La revisión en contra del 28-10-2026 midió cinco cosas de la lectura de Y: que
hace «Analizar glosa» para nombrar el soporte con su archivo y su página:

1. Una lectura lenta dejaba hilos ocupados que frenaban a TODAS las glosas,
   también a las que no piden soportes: ocho SO con un PDF de 40 s y, justo
   después, una TA tardaba 23 s en vez de 0,4 s. El tope de 15 s soltaba la
   espera, pero el hilo seguía leyendo en el ejecutor que comparte todo el motor.
2. En el masivo (`asyncio.run` por fila) el tope no cortaba: la fila esperaba
   la lectura entera y después la botaba.
3. Cinco glosas de la misma factura a la vez leían cuatro o cinco veces lo
   mismo, y ninguna terminaba dentro del tope.
4. La caché de 64 PDF no acertaba nunca si el lote alternaba facturas, y no
   tenía tope de tamaño (con historias largas guardaba unos 350 MB).
5. Las glosas de texto fijo (extemporánea, ratificada) leían Y: y no usaban lo
   leído.

Ahora:
- la lectura va en un lector propio y pequeño del módulo (2 hilos), y cada
  archivo se lee por bloques mirando el reloj: no le quita hilos al motor, y el
  masivo no la espera;
- las lecturas de un mismo archivo que van en curso se juntan;
- la caché tiene tope en MB, no en número de archivos;
- lo que va por texto fijo no lee Y:.
"""

from __future__ import annotations

import asyncio
import os
import threading
import time

import pytest

from app.services import ubicacion_soportes as us
from tests.test_services.test_la_pantalla_nombra_el_soporte_con_su_pagina import (  # noqa: F401
    _con_indice,
    _epi_de_12,
    _glosa,
    _motor,
    _pdf,
    _sin_cache_ni_banderas,
)

SE_ACABO = getattr(us, "SeAcaboElTiempo", TimeoutError)


def _lento(segundos: float, soltar: threading.Event, contador: list | None = None):
    """Un share que tarda `segundos` en entregar cada archivo. Si el lector le
    pasa su plazo, lo respeta como la lectura por bloques (para en el plazo)."""
    original = us._leer_bytes

    def leer(ruta, *a, limite=None, reloj=time.monotonic, **k):
        if contador is not None:
            contador.append(ruta)
        fin = time.monotonic() + segundos
        while time.monotonic() < fin and not soltar.is_set():
            if limite is not None and reloj() > limite:
                raise SE_ACABO()
            time.sleep(0.02)
        return original(ruta)

    return leer


@pytest.fixture
def soltar():
    """Suelta los hilos que siguen «leyendo» al terminar cada prueba, para que no
    estorben a la siguiente."""
    evento = threading.Event()
    yield evento
    evento.set()
    time.sleep(0.1)


def _facturas(n: int) -> dict:
    return {
        f"HUS0000{560000 + i}": [
            (f"EPI_900006037_HUS{560000 + i}.pdf", "EPI", "epicrisis", _epi_de_12())
        ]
        for i in range(n)
    }


def _so(i: int):
    f = f"HUS0000{560000 + i}"
    return _glosa(
        texto=f"SO0101 | {f} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000.",
        factura=f,
    )


def _ta(i: int):
    f = f"HUS0000{560000 + i}"
    return _glosa(
        texto=f"TA0201 | {f} | NUEVA EPS. LA TARIFA NO CORRESPONDE. VALOR OBJETADO $500.000.",
        factura=f,
    )


class TestUnaLecturaLentaNoFrenaAlMotor:
    async def test_una_glosa_de_tarifa_no_espera_por_los_pdf_de_otras(
        self, monkeypatch, tmp_path, soltar
    ):
        """Más glosas SO que hilos tiene el ejecutor del motor, cada una con un PDF
        que tarda 20 s; justo después, una TA que no pide soportes."""
        n = min(32, (os.cpu_count() or 1) + 4) + 1
        _con_indice(monkeypatch, tmp_path, _facturas(n + 1))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.5")
        monkeypatch.setattr(us, "_leer_bytes", _lento(20.0, soltar))
        servicio = _motor(monkeypatch)
        await servicio.analizar(_ta(n), contexto_pdf="", contratos_db={})  # calentar
        await asyncio.gather(
            *[servicio.analizar(_so(i), contexto_pdf="", contratos_db={}) for i in range(n)]
        )
        t = time.monotonic()
        await servicio.analizar(_ta(n), contexto_pdf="", contratos_db={})
        assert time.monotonic() - t < 1.5

    def test_el_masivo_no_espera_la_lectura(self, monkeypatch, tmp_path, soltar):
        """El masivo corre cada fila con `asyncio.run` en un hilo, y `asyncio.run`
        espera, al cerrar, a los hilos de su ejecutor. La lectura va en otro."""
        _con_indice(monkeypatch, tmp_path, _facturas(1))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.5")
        monkeypatch.setattr(us, "MARGEN_DE_ESPERA", 1.0, raising=False)

        def colgado(ruta, *a, **k):  # un share que no contesta: ni mira el plazo
            soltar.wait(20)
            raise OSError("sin respuesta")

        monkeypatch.setattr(us, "_leer_bytes", colgado)
        servicio = _motor(monkeypatch)
        salida: dict = {}

        def fila():
            t = time.monotonic()
            salida["r"] = asyncio.run(servicio.analizar(_so(0), contexto_pdf="", contratos_db={}))
            salida["s"] = time.monotonic() - t

        hilo = threading.Thread(target=fila)
        hilo.start()
        hilo.join(15)
        assert "s" in salida, "la fila del masivo se quedó esperando la lectura"
        assert salida["s"] < 6
        sc = salida["r"].soportes_citados
        assert sc.motivo and not any(c.hallado for c in sc.citas)

    def test_cada_archivo_se_lee_por_bloques_mirando_el_reloj(self, monkeypatch, tmp_path):
        ruta = tmp_path / "grande.pdf"
        ruta.write_bytes(b"x" * (us.BLOQUE_DE_LECTURA * 10))
        abierto = open

        class _Lento:
            def __init__(self, r):
                self._f = abierto(r, "rb")

            def read(self, n=-1):
                time.sleep(0.1)
                return self._f.read(n)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self._f.close()

        monkeypatch.setattr(us, "_abrir", _Lento)
        t = time.monotonic()
        with pytest.raises(us.SeAcaboElTiempo):
            us._leer_bytes(str(ruta), limite=time.monotonic() + 0.25)
        assert time.monotonic() - t < 0.8
        assert us._leer_bytes(str(ruta)) == ruta.read_bytes()

    def test_con_los_lectores_colgados_no_se_espera(self, monkeypatch, tmp_path, soltar):
        """Con el share caído, cada lectura nueva esperaría su tope entero en la
        fila del lector. Si los dos lectores siguen ocupados después de su plazo,
        la glosa no espera: dice que no se alcanzó a leer."""
        _con_indice(monkeypatch, tmp_path, _facturas(4))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.2")
        monkeypatch.setattr(us, "MARGEN_DE_ESPERA", 0.3)

        def colgado(ruta, *a, **k):
            soltar.wait(20)
            raise OSError("sin respuesta")

        monkeypatch.setattr(us, "_leer_bytes", colgado)

        async def _tres():
            for i in range(2):
                await us.leer_sin_estorbar(f"HUS0000{560000 + i}")
            await asyncio.sleep(0.1)
            t = time.monotonic()
            r = await us.leer_sin_estorbar("HUS0000560003")
            return r, time.monotonic() - t

        r, s = asyncio.run(_tres())
        assert s < 0.2
        assert r["leidos"] == [] and r["motivo"]


class TestLaMismaFacturaSeLeeUnaVez:
    def test_cinco_glosas_a_la_vez(self, monkeypatch, tmp_path, soltar):
        archivos = [(f"PDX_{i}_HUS549506.pdf", "PDX", "pdx", _pdf([f"HOJA {i}"])) for i in range(5)]
        _con_indice(monkeypatch, tmp_path, {"HUS0000549506": archivos})
        lecturas: list[str] = []
        monkeypatch.setattr(us, "_leer_bytes", _lento(0.2, soltar, lecturas))
        salidas: list[dict] = []
        hilos = [
            threading.Thread(target=lambda: salidas.append(us.leer_los_radicados("HUS0000549506")))
            for _ in range(5)
        ]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(10)
        assert len(lecturas) == 5, f"{len(lecturas)} lecturas del servidor; bastaban 5"
        assert all(s["motivo"] is None and len(s["leidos"]) == 5 for s in salidas)


class TestLaCache:
    def test_un_lote_que_alterna_facturas_no_vuelve_a_leer(self, monkeypatch, tmp_path):
        por = {
            f"HUS000056000{f}": [
                (f"PDX_{f}_{k}_HUS56000{f}.pdf", "PDX", "pdx", _pdf([f"HOJA {k}"]))
                for k in range(25)
            ]
            for f in range(3)
        }
        _con_indice(monkeypatch, tmp_path, por)
        lecturas: list[str] = []
        original = us._leer_bytes

        def contando(ruta, *a, **k):
            lecturas.append(ruta)
            return original(ruta, *a, **k)

        monkeypatch.setattr(us, "_leer_bytes", contando)
        for _ in range(4):
            for f in range(3):
                us.leer_los_radicados(f"HUS000056000{f}")
        assert len(lecturas) == 75

    def test_tiene_tope_en_megas(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_CACHE_MB", "1")
        renglon = "EVOLUCION MEDICA DEL PACIENTE " * 3
        grande = _pdf(["\n".join([renglon] * 40) for _ in range(150)])  # ~0,6 MB de texto
        por = {
            f"HUS000056000{f}": [(f"HEV_{f}_HUS56000{f}.pdf", "HEV", "historia_clinica", grande)]
            for f in range(3)
        }
        _con_indice(monkeypatch, tmp_path, por)
        for f in range(3):
            assert us.leer_los_radicados(f"HUS000056000{f}")["leidos"]
        assert 0 < us.bytes_en_cache() <= 1024 * 1024


class TestElTextoFijoNoLeeY:
    async def _lecturas(self, monkeypatch, tmp_path, glosa) -> list[str]:
        _con_indice(monkeypatch, tmp_path, _facturas(1))
        leidas: list[str] = []
        original = us.leer_los_radicados

        def contando(f, **k):
            leidas.append(f)
            return original(f, **k)

        monkeypatch.setattr(us, "leer_los_radicados", contando)
        await _motor(monkeypatch).analizar(glosa, contexto_pdf="", contratos_db={})
        return leidas

    async def test_la_extemporanea(self, monkeypatch, tmp_path):
        from datetime import date

        glosa = _so(0).model_copy(
            update={"fecha_radicacion": date(2026, 1, 5), "fecha_recepcion": date(2026, 4, 20)}
        )
        assert await self._lecturas(monkeypatch, tmp_path, glosa) == []

    async def test_la_ratificada_de_una_eps(self, monkeypatch, tmp_path):
        glosa = _so(0).model_copy(update={"etapa": "RATIFICACION"})
        assert await self._lecturas(monkeypatch, tmp_path, glosa) == []

    async def test_la_de_termino_si_lee(self, monkeypatch, tmp_path):
        assert await self._lecturas(monkeypatch, tmp_path, _so(0)) == ["HUS0000560000"]

    async def test_la_ratificada_de_una_aseguradora_si_lee(self, monkeypatch, tmp_path):
        """Con una aseguradora la ratificación va al análisis (25-08-2026), y ahí sí se
        nombra el soporte."""
        glosa = _so(0).model_copy(update={"etapa": "RATIFICACION", "eps": "SEGUROS BOLIVAR"})
        assert await self._lecturas(monkeypatch, tmp_path, glosa) == ["HUS0000560000"]
