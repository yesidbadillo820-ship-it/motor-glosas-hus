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
        # Calentar: el primer análisis de cada proceso carga el motor (con 8
        # procesos en 4 núcleos, 13 s). Lo que se mide aquí es la lectura.
        asyncio.run(servicio.analizar(_ta(1), contexto_pdf="", contratos_db={}))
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
        fila del lector. Si todos los lectores siguen ocupados después de su plazo,
        la glosa no espera: dice que no se alcanzó a leer. (Se ocupan todos los
        lectores a la vez: 8 desde la segunda revisión del 28-10, 4 desde la
        simplificación de ese día.)"""
        n = us.HILOS_DEL_LECTOR
        _con_indice(monkeypatch, tmp_path, _facturas(n + 2))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.2")
        monkeypatch.setattr(us, "MARGEN_DE_ESPERA", 0.3)

        def colgado(ruta, *a, **k):
            soltar.wait(20)
            raise OSError("sin respuesta")

        monkeypatch.setattr(us, "_leer_bytes", colgado)

        async def _tres():
            await asyncio.gather(*[us.leer_sin_estorbar(f"HUS0000{560000 + i}") for i in range(n)])
            await asyncio.sleep(0.1)
            t = time.monotonic()
            r = await us.leer_sin_estorbar(f"HUS0000{560000 + n + 1}")
            return r, time.monotonic() - t

        r, s = asyncio.run(_tres())
        assert s < 0.2
        assert r["leidos"] == [] and r["motivo"]

    def test_la_que_ya_esperaba_en_la_fila_tampoco_espera_los_10_s(
        self, monkeypatch, tmp_path, soltar
    ):
        """Simplificación del 28-10: con 4 lectores, las filas 5.ª a 8.ª del masivo
        entraban a la fila antes de que los lectores quedaran colgados, y con el
        share caído esperaban los 10 s de la fila. Ahora, en cuanto todos pasan su
        plazo y su margen, la que espera turno se va."""
        n = us.HILOS_DEL_LECTOR + 2
        _con_indice(monkeypatch, tmp_path, _facturas(n))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.2")
        monkeypatch.setattr(us, "MARGEN_DE_ESPERA", 0.3)

        def colgado(ruta, *a, **k):
            soltar.wait(20)
            raise OSError("sin respuesta")

        monkeypatch.setattr(us, "_leer_bytes", colgado)

        async def todas():
            t = time.monotonic()
            res = await asyncio.gather(
                *[us.leer_sin_estorbar(f"HUS0000{560000 + i}") for i in range(n)]
            )
            return res, time.monotonic() - t

        res, s = asyncio.run(todas())
        assert s < 3.0, f"esperó {s:.1f} s en la fila"
        assert [r["motivo"] for r in res[-2:]] == [us.LECTORES_OCUPADOS] * 2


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


# ── Segunda revisión en contra (28-10-2026) ────────────────────────────────
# El lector tenía 2 hilos y el plazo de 10 s empezaba a correr mientras la glosa
# esperaba en la fila: en el masivo con 8 filas a la vez, 4 de 8 glosas leían
# 0, 10 u 11 de sus 25 PDF y ofrecían una epicrisis que sí estaba en Y:, y el
# motivo culpaba al tiempo de lectura. Desde entonces hay un tope de lo que se
# tiene en memoria a la vez; el plazo empieza cuando la lectura de ESA glosa
# arranca, y la espera en la fila tiene su propio tope. Los hilos pasaron a 8 y,
# con la lectura plana de la simplificación del 28-10, a 4: con PDF de tamaño
# real, 8 hilos repartían PyMuPDF entre 8 glosas y ninguna terminaba.


def _de_varios_pdf(n: int, pdfs: int, epi_en: int) -> dict:
    """`n` facturas de `pdfs` PDF cada una; la epicrisis en el lugar `epi_en`."""
    por = {}
    for i in range(n):
        archivos = []
        for k in range(pdfs):
            if k == epi_en:
                archivos.append(
                    (f"EPI_900006037_HUS{560000 + i}.pdf", "EPI", "epicrisis", _epi_de_12())
                )
            else:
                archivos.append(
                    (f"PDX_{k:02d}_HUS{560000 + i}.pdf", "PDX", "pdx", _pdf([f"HOJA {k} DE {i}"]))
                )
        por[f"HUS0000{560000 + i}"] = archivos
    return por


def _nombra_su_epicrisis(i: int, r) -> bool:
    sc = r.soportes_citados
    return bool(
        sc
        and sc.pdf_leidos == sc.pdf_en_el_servidor
        and any(c.hallado and c.archivo == f"EPI_900006037_HUS{560000 + i}.pdf" for c in sc.citas)
    )


class TestLasUltimasDelMasivoTambienLeen:
    @pytest.mark.parametrize("filas", [8, 12])
    def test_el_masivo_con_un_share_normal(self, monkeypatch, tmp_path, soltar, filas):
        """Como el masivo: un hilo por fila, cada uno con `asyncio.run`. Cada glosa
        tiene 10 PDF a 0,15 s (1,5 s) y un plazo de 5 s (holgado: PyMuPDF abre un PDF
        a la vez entre todas). Con 2 hilos y el plazo corriendo en la fila, desde la
        7.ª no le alcanzaba."""
        from concurrent.futures import ThreadPoolExecutor

        from app.services.glosa_service import GlosaService

        _con_indice(monkeypatch, tmp_path, _de_varios_pdf(filas, 10, epi_en=6))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "5")
        monkeypatch.setattr(us, "_leer_bytes", _lento(0.15, soltar))
        _motor(monkeypatch)

        def fila(i):
            return i, asyncio.run(
                GlosaService(groq_api_key=None).analizar(_so(i), contexto_pdf="", contratos_db={})
            )

        with ThreadPoolExecutor(max_workers=filas) as ex:
            res = list(ex.map(fila, range(filas)))
        cortas = {
            i: (r.soportes_citados.pdf_leidos, r.soportes_citados.motivo)
            for i, r in res
            if not _nombra_su_epicrisis(i, r)
        }
        assert cortas == {}

    async def test_generar_lote_con_un_solo_servicio(self, monkeypatch, tmp_path, soltar):
        """Como `/glosas/generar-lote` (gather en el lazo del motor), con 8 a la vez."""
        _con_indice(monkeypatch, tmp_path, _de_varios_pdf(8, 10, epi_en=6))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "5")
        monkeypatch.setattr(us, "_leer_bytes", _lento(0.15, soltar))
        servicio = _motor(monkeypatch)
        res = await asyncio.gather(
            *[servicio.analizar(_so(i), contexto_pdf="", contratos_db={}) for i in range(8)]
        )
        assert [i for i, r in enumerate(res) if not _nombra_su_epicrisis(i, r)] == []

    def test_el_plazo_empieza_cuando_arranca_su_lectura(self, monkeypatch, tmp_path, soltar):
        """Más glosas que hilos: la que espera turno tiene su plazo entero cuando
        le llega (el plazo es de 1,5 s y cada lectura tarda 0,6 s). Son 10: con 2
        hilos y el plazo contando en la fila, de la 5.ª en adelante no alcanzaban."""
        n = max(10, us.HILOS_DEL_LECTOR + 2)
        _con_indice(monkeypatch, tmp_path, _facturas(n))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "1.5")
        monkeypatch.setattr(us, "_leer_bytes", _lento(0.6, soltar))

        async def todas():
            return await asyncio.gather(
                *[us.leer_sin_estorbar(f"HUS0000{560000 + i}") for i in range(n)]
            )

        res = asyncio.run(todas())
        assert [len(r["leidos"]) for r in res] == [1] * n, [r["motivo"] for r in res]

    def test_la_espera_en_la_fila_tiene_su_tope(self, monkeypatch, tmp_path, soltar):
        """Con todos los lectores ocupados (aún en su plazo), la que espera en la fila
        no espera para siempre: a su tope dice que no se alcanzó a leer."""
        n = us.HILOS_DEL_LECTOR + 1
        _con_indice(monkeypatch, tmp_path, _facturas(n))
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "5")
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS", "0.3")
        monkeypatch.setattr(us, "_leer_bytes", _lento(3.0, soltar))

        async def la_ultima():
            ocupadas = [
                asyncio.ensure_future(us.leer_sin_estorbar(f"HUS0000{560000 + i}"))
                for i in range(n - 1)
            ]
            await asyncio.sleep(0.1)
            t = time.monotonic()
            r = await us.leer_sin_estorbar(f"HUS0000{560000 + n - 1}")
            s = time.monotonic() - t
            soltar.set()
            await asyncio.gather(*ocupadas)
            return r, s

        r, s = asyncio.run(la_ultima())
        assert s < 1.0
        assert r["leidos"] == [] and r["motivo"] == us.LECTORES_OCUPADOS


class TestLaFilaAlcanzaUnaVuelta:
    """Cuarta revisión en contra del 28-10. La fila esperaba 10 s, lo mismo que el
    plazo de lectura: con un share de 0,45 s por PDF, los 4 primeros lectores
    agotaban su plazo justo cuando la fila de los demás se vencía, y las filas 5.ª a
    8.ª del masivo no leían nada (`masivo_cpu.py`: [20, 20, 20, 0, 0, 20, 0, 0]).
    Ahora la fila alcanza una vuelta entera de los lectores; si el share no
    contesta, no se espera (`test_la_que_ya_esperaba_en_la_fila_tampoco_espera_los_10_s`)."""

    def test_por_defecto_la_fila_espera_una_vuelta(self, monkeypatch):
        monkeypatch.delenv("GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS", raising=False)
        monkeypatch.delenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", raising=False)
        assert us.espera_en_la_fila() > us.segundos_de_lectura() + us.MARGEN_DE_ESPERA
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "20")
        assert us.espera_en_la_fila() > 20 + us.MARGEN_DE_ESPERA
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS", "3")
        assert us.espera_en_la_fila() == 3.0

    def test_la_segunda_tanda_lee_cuando_la_primera_agota_su_plazo(
        self, monkeypatch, tmp_path, soltar
    ):
        """El doble de glosas que lectores, cada una con 4 PDF que no alcanza a leer
        en su plazo: la que esperaba turno lee algo cuando le llega."""
        n = 2 * us.HILOS_DEL_LECTOR
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                f"HUS0000{560000 + i}": [
                    (f"PDX_{k}_HUS{560000 + i}.pdf", "PDX", "pdx", _pdf([f"HOJA {k}"]))
                    for k in range(4)
                ]
                for i in range(n)
            },
        )
        monkeypatch.delenv("GLOSA_NOMBRAR_SOPORTES_FILA_SEGUNDOS", raising=False)
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "0.6")
        monkeypatch.setattr(us, "MARGEN_DE_ESPERA", 0.3)
        monkeypatch.setattr(us, "_leer_bytes", _lento(0.25, soltar))

        async def todas():
            return await asyncio.gather(
                *[us.leer_sin_estorbar(f"HUS0000{560000 + i}") for i in range(n)]
            )

        res = asyncio.run(todas())
        leidos = [len(r["leidos"]) for r in res]
        assert all(0 < k < 4 for k in leidos), leidos


class TestUnErrorDelShareNoCortaAlQueEspera:
    def test_un_timeouterror_del_share_es_un_pdf_que_no_se_pudo_abrir(self, monkeypatch, tmp_path):
        """Desde Python 3.11 el `TimeoutError` del share es el mismo de
        `concurrent.futures`. El que esperaba esa lectura lo tomaba como «se acabó
        el plazo» y dejaba de leer los demás PDF (0 de 5; el dueño, 4 de 5)."""
        archivos = [(f"PDX_{k}_HUS560000.pdf", "PDX", "pdx", _pdf([f"HOJA {k}"])) for k in range(4)]
        archivos.insert(0, ("PDX_LENTO_HUS560000.pdf", "PDX", "pdx", _pdf(["LENTO"])))
        _con_indice(monkeypatch, tmp_path, {"HUS0000560000": archivos})
        original = us._leer_bytes

        def share(ruta, *a, **k):
            if "LENTO" in str(ruta):
                time.sleep(0.4)
                raise TimeoutError(110, "Connection timed out")
            return original(ruta, *a, **k)

        monkeypatch.setattr(us, "_leer_bytes", share)
        salidas: dict = {}

        def leer(nombre, espera):
            time.sleep(espera)
            salidas[nombre] = us.leer_los_radicados("HUS0000560000")

        hilos = [
            threading.Thread(target=leer, args=("primero", 0)),
            threading.Thread(target=leer, args=("segundo", 0.1)),
        ]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(10)
        for nombre in ("primero", "segundo"):
            s = salidas[nombre]
            assert (len(s["leidos"]), s["sin_leer"]) == (4, 1), (nombre, s["motivo"])
            assert "no se pudo abrir" in s["motivo"] and "tiempo" not in s["motivo"]


class TestElTopeDeMemoria:
    def test_lo_que_se_lee_a_la_vez_tiene_tope(self, monkeypatch, tmp_path, soltar):
        """Con 8 hilos, lo leído del share que está en memoria a la vez no pasa del
        tope (aquí 1 MB, con archivos de 600 KB: de a uno), y todas terminan."""
        n = us.HILOS_DEL_LECTOR
        indice = _con_indice(monkeypatch, tmp_path, _facturas(n))
        for filas in indice._por.values():
            for f in filas:
                f["tamano_kb"] = 600
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_VUELO_MB", "1")
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_SEGUNDOS", "5")
        lento = _lento(0.1, soltar)
        maximo = [0]

        def midiendo(ruta, *a, **k):
            maximo[0] = max(maximo[0], us.bytes_en_vuelo())
            return lento(ruta, *a, **k)

        monkeypatch.setattr(us, "_leer_bytes", midiendo)

        async def todas():
            return await asyncio.gather(
                *[us.leer_sin_estorbar(f"HUS0000{560000 + i}") for i in range(n)]
            )

        res = asyncio.run(todas())
        assert [len(r["leidos"]) for r in res] == [1] * n
        assert 0 < maximo[0] <= 1024 * 1024
        assert us.bytes_en_vuelo() == 0
