"""`tools/medir_tiempos_de_analizar.py`: en qué se va el tiempo de «Analizar» (03-12-2026).

Lee el registro del motor (`data\\servidor.log`) y dice cuánto tardó cada parte de cada
análisis. Solo lee. El registro de aquí es armado a propósito, con la forma de los
renglones que el motor escribe de verdad (`app/core/logging_utils.StructuredFormatter`).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import medir_tiempos_de_analizar as medir  # noqa: E402

T0 = datetime(2026, 12, 1, 19, 0, tzinfo=timezone.utc)  # las 2 p. m. de Bogotá


def _renglon(momento: datetime, mensaje: str, pedido: str, glosa: int | None = None) -> str:
    dato = {
        "timestamp": momento.isoformat(),
        "level": "INFO",
        "logger": "motor_glosas",
        "message": mensaje,
        "request_id": pedido,
        "user_email": "gestor@ejemplo.test",
    }
    if glosa is not None:
        dato["glosa_id"] = glosa
    return json.dumps(dato)


def _de_antes(n: int, soportes: int = 60, folios: int = 20, ia: int = 25) -> list[str]:
    """Un análisis como los de antes del 03-12-2026: sin el renglón de tiempos."""
    t, r = T0 + timedelta(minutes=3 * n), f"antes{n:03d}"
    fin_soportes = t + timedelta(seconds=soportes)
    fin_folios = fin_soportes + timedelta(seconds=folios)
    fin_ia = fin_folios + timedelta(seconds=ia)
    return [
        _renglon(t, f"[{r}] Análisis solicitado por: gestor@ejemplo.test | eps=POSITIVA", r),
        _renglon(t + timedelta(seconds=5), f"[{r}] Soporte auto inyectado: HEV.pdf (nativo)", r),
        _renglon(fin_soportes, f"[{r}] Soportes auto-detectados inyectados: 3/5 | total 15000", r),
        _renglon(fin_folios, f"[{r}] Auditor forense pre-pass sin mapa: sin conexión | x", r),
        _renglon(
            fin_ia - timedelta(seconds=2),
            "[GROQ-CALL] model=openai/gpt-oss-120b latency_ms=21500 intento=1/4 pos_cadena=1/3",
            r,
        ),
        _renglon(
            fin_ia, f"[{r}] Análisis completado | modelo=groq/openai/gpt-oss-120b", r, 9000 + n
        ),
    ]


def _de_ahora(n: int) -> list[str]:
    """Un análisis con el renglón `[TIEMPOS]`."""
    t, r = T0 + timedelta(hours=26, minutes=n), f"ahora{n:03d}"
    return [
        _renglon(t, f"[{r}] Análisis solicitado por: gestor@ejemplo.test | eps=POSITIVA", r),
        _renglon(
            t + timedelta(seconds=22),
            "[GROQ-CALL] model=openai/gpt-oss-120b latency_ms=19000 intento=1/4 pos_cadena=1/3",
            r,
        ),
        _renglon(
            t + timedelta(seconds=24), f"[{r}] Análisis completado | modelo=groq/x", r, 9100 + n
        ),
        _renglon(
            t + timedelta(seconds=25),
            f"[{r}] [TIEMPOS] total=25.0s revisar=0.1s subidos=0.0s indice=0.1s soportes=0.6s "
            "folios=0.2s tarifa=0.3s ia=22.9s guardar=0.8s",
            r,
            9100 + n,
        ),
    ]


class TestLeerElRegistro:
    def test_el_analisis_de_antes_se_reconstruye(self):
        (a,) = medir.leer_registro(_de_antes(0))
        assert a.exactos is None
        assert a.tiempos == {"soportes": 60.0, "folios": 20.0, "ia": 25.0, "total": 105.0}
        assert a.glosa == 9000
        assert a.llamadas == [("groq/openai/gpt-oss-120b", 21500)]

    def test_el_de_ahora_usa_su_renglon(self):
        (a,) = medir.leer_registro(_de_ahora(0))
        assert a.exactos is not None
        assert (
            a.tiempos["total"] == 25.0 and a.tiempos["ia"] == 22.9 and a.tiempos["soportes"] == 0.6
        )

    def test_sin_mapa_de_folios_ese_tiempo_es_de_la_ia(self):
        """Una glosa de tarifas no pasa por el mapa de folios: no hay ese renglón."""
        renglones = [r for r in _de_antes(0) if "Auditor forense" not in r]
        (a,) = medir.leer_registro(renglones)
        assert a.tiempos == {"soportes": 60.0, "ia": 45.0, "total": 105.0}

    def test_lo_que_no_es_del_motor_se_salta(self):
        basura = [
            "[01/12/2026 14:00:00,00] arranca el motor",
            "INFO:     127.0.0.1:5000 - GET /health HTTP/1.1 200 OK",
            '{"timestamp": "roto"',
            "{}",
            "[1, 2, 3]",
            json.dumps({"timestamp": "no es una fecha", "message": "x", "request_id": "r1"}),
            "",
        ]
        assert medir.leer_registro(basura) == []
        assert len(medir.leer_registro(basura + _de_antes(0) + basura)) == 1

    def test_el_analisis_que_no_termino_no_cuenta(self):
        a_medias = _de_antes(0)[:3]  # se cortó leyendo los soportes
        assert medir.leer_registro(a_medias) == []

    def test_van_en_el_orden_en_que_empezaron(self):
        renglones = _de_ahora(0) + _de_antes(1) + _de_antes(0)
        assert [a.pedido for a in medir.leer_registro(renglones)] == [
            "antes000",
            "antes001",
            "ahora000",
        ]

    def test_desde_una_fecha(self):
        renglones = _de_antes(0) + _de_ahora(0)
        solo_los_nuevos = medir.leer_registro(renglones, desde=T0 + timedelta(hours=1))
        assert [a.pedido for a in solo_los_nuevos] == ["ahora000"]


class TestElInforme:
    def _informe(self) -> str:
        renglones = [r for n in range(3) for r in _de_antes(n)] + [
            r for n in range(2) for r in _de_ahora(n)
        ]
        return medir.informe(medir.leer_registro(renglones), "data\\servidor.log")

    def test_dice_en_que_se_va_el_tiempo(self):
        texto = self._informe()
        assert "B) DE ANTES, reconstruidos del registro: 3 análisis" in texto
        # 60 de 105 segundos leyendo los soportes: 57,1 %.
        assert " 57,1 %     1 min 0 s por análisis  · leer los soportes de la factura" in texto
        assert "A) CON EL RENGLÓN DE TIEMPOS (desde el cambio del 03-12-2026): 2 análisis" in texto
        assert " 91,6 %        22,9 s por análisis  · escribir el escrito" in texto
        assert "ANTES Y DESPUÉS: 1 min 45 s por análisis antes, 25,0 s ahora." in texto
        assert "no son las mismas glosas" in texto

    def test_las_horas_son_las_de_bogota(self):
        assert "del 01/12/2026 14:00 al 01/12/2026 14:06" in self._informe()

    def test_las_llamadas_a_la_ia(self):
        texto = self._informe()
        assert "Llamadas a la IA para escribir: 1,0 por análisis; cada una tardó 21,5 s" in texto
        assert "groq/openai/gpt-oss-120b: 3" in texto

    def test_no_saca_correos_ni_facturas(self):
        texto = self._informe()
        assert "@" not in texto and "ejemplo.test" not in texto and "POSITIVA" not in texto
        assert "GL-9000" in texto  # el número de la glosa sí: no es un dato del paciente

    def test_sin_analisis_lo_dice(self):
        texto = medir.informe([], "data\\servidor.log")
        assert "No hay ningún análisis en el registro" in texto

    @pytest.mark.parametrize(
        "segundos, dicho",
        [
            (0.44, "0,4 s"),
            (38.2, "38,2 s"),
            (59.94, "59,9 s"),
            (130, "2 min 10 s"),
            (3900, "1 h 5 min"),
        ],
    )
    def test_como_se_dice_una_duracion(self, segundos, dicho):
        assert medir._duracion(segundos) == dicho


class TestElComando:
    def test_lee_el_archivo_y_deja_el_informe(self, tmp_path, capsys):
        registro = tmp_path / "servidor.log"
        ahora = datetime.now(timezone.utc) - timedelta(hours=2)
        renglones = [
            _renglon(ahora, "[r1] Análisis solicitado por: x@ejemplo.test | eps=E", "r1"),
            _renglon(
                ahora + timedelta(seconds=30), "[r1] Análisis completado | modelo=m", "r1", 77
            ),
        ]
        registro.write_text("\n".join(renglones) + "\n", encoding="utf-8")
        salida = tmp_path / "fuera" / "tiempos.txt"
        assert medir.main(["--registro", str(registro), "--salida", str(salida)]) == 0
        dicho = capsys.readouterr().out
        assert "1 análisis" in dicho and "30,0 s" in dicho
        assert "30,0 s" in salida.read_text(encoding="utf-8")
        # El registro no se toca.
        assert registro.read_text(encoding="utf-8") == "\n".join(renglones) + "\n"

    def test_sin_registro_dice_donde_buscarlo(self, tmp_path, capsys):
        assert medir.main(["--registro", str(tmp_path / "no_existe.log")]) == 2
        assert "No existe" in capsys.readouterr().out

    def test_lo_viejo_queda_por_fuera_de_los_dias(self, tmp_path, capsys):
        registro = tmp_path / "servidor.log"
        registro.write_text("\n".join(_de_antes(0)) + "\n", encoding="utf-8")  # del 01-12-2026
        hace_mucho = (datetime.now(timezone.utc) - T0).days > 1
        assert medir.main(["--registro", str(registro), "--dias", "1"]) == 0
        if hace_mucho:
            assert "No hay ningún análisis" in capsys.readouterr().out


class TestDiceLoMismoQueElMotor:
    def test_las_partes_y_su_explicacion(self):
        """La herramienta corre sin las librerías del motor, y por eso repite la lista."""
        from app.services import tiempos_del_analisis as tiempos

        assert medir.TRAMOS == tiempos.TRAMOS
        assert medir.MARCA == tiempos.MARCA

    def test_lee_el_renglon_que_escribe_el_motor(self):
        from app.services import tiempos_del_analisis as tiempos

        c = tiempos.Cronometro()
        for nombre in tiempos.TRAMOS:
            c.tramo(nombre)
        (a,) = medir.leer_registro([_renglon(T0, f"[r9] {c.renglon()}", "r9", 5)])
        assert set(a.exactos) == {"total", *tiempos.TRAMOS}

    def test_los_renglones_que_busca_los_sigue_escribiendo_el_motor(self):
        """Si alguien cambia esos mensajes, la reconstrucción de «los de antes» y la cuenta
        de las llamadas dejarían de funcionar sin que nada falle."""
        analizar = (RAIZ / "app" / "api" / "routers" / "analizar.py").read_text(encoding="utf-8")
        servicio = (RAIZ / "app" / "services" / "glosa_service.py").read_text(encoding="utf-8")
        for mensaje in (
            "Análisis solicitado por",
            "Soportes auto-detectados inyectados",
            "Auditor forense pre-pass",
            "Análisis completado",
        ):
            assert mensaje in analizar, mensaje
        assert "[GROQ-CALL] model={modelo} latency_ms={latencia_ms}" in servicio
        assert "[ANTHROPIC-CALL] model={modelo} latency_ms={latencia_ms}" in servicio


class TestElLanzador:
    def test_es_de_doble_clic_y_dice_con_que_permisos(self):
        crudo = (RAIZ / "tools" / "MEDIR_TIEMPOS_DE_ANALIZAR.cmd").read_bytes()
        texto = crudo.decode("ascii")  # sin tildes: cmd.exe las daña
        assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
        assert "PERMISOS: sesion normal" in texto
        assert "tools\\medir_tiempos_de_analizar.py %*" in texto
        assert "SOLO LEE" in texto
