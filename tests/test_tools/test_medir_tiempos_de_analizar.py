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


# ─── Las grabaciones (04-12-2026) ─────────────────────────────────────────
#
# El 04-12-2026 Yesid corrió el comando en el PC y el registro solo traía 2 análisis: el
# de POSITIVA del 01-12 ya se había borrado. Pero el motor graba cada análisis desde el
# 28-09-2026 (`app/services/grabadora_glosas.py`), con lo que tardó cada llamada a la IA.
# Las grabaciones de aquí las escribe la grabadora de verdad, con datos inventados.

PACIENTE = "PACIENTE FICTICIO DE PRUEBA"
FACTURA_GRABADA = "HUS0000990123"


def _grabar(
    ruta,
    cuando: datetime,
    segundos: float,
    llamadas,
    *,
    factura=FACTURA_GRABADA,
    eps="POSITIVA",
    codigo="SO3401",
    pedido="",
    contexto="",
):
    """Una grabación escrita por la grabadora del motor, con la hora que se le diga.
    `pedido`: lo que el motor le agrega al reintento; con una lista, lo que le agrega a
    cada llamada, en orden y del papel que sea. `contexto`: lo que recibió la IA."""
    import sqlite3

    from app.services import grabadora_glosas as grab

    if isinstance(pedido, str):
        agregados = [pedido if rol == "reintento" else "" for rol, *_ in llamadas]
    else:
        agregados = list(pedido)
    numero = grab.guardar(
        {
            "data": {"numero_factura": factura, "eps": eps, "tabla_excel": f"GLOSA DE {PACIENTE}"},
            "contexto_pdf": contexto,
        },
        [
            grab.Llamada(
                rol,
                "texto",
                system="ERES UN AUDITOR",
                user=f"LA HISTORIA CLINICA DE {PACIENTE}" + agregado,
                respuesta="" if error else f"ESCRITO PARA {PACIENTE}",
                modelo=modelo,
                error=error,
                segundos=seg,
            )
            for (rol, modelo, seg, error), agregado in zip(llamadas, agregados, strict=True)
        ],
        {
            "codigo_glosa": codigo,
            "modelo_ia": llamadas[-1][1] if llamadas else "texto fijo del motor",
        },
        segundos,
        ruta,
    )
    assert numero is not None
    con = sqlite3.connect(str(ruta))
    con.execute(
        "UPDATE glosa_grabada SET creado_en = ? WHERE id = ?",
        (cuando.isoformat(timespec="seconds"), numero),
    )
    con.commit()
    con.close()
    return numero


GROQ = "groq/openai/gpt-oss-120b"


@pytest.fixture
def grabaciones(tmp_path):
    """Un lote de cinco análisis de una factura (uno cada 96 segundos), y uno suelto."""
    ruta = tmp_path / "grabaciones_glosas.db"
    for n in range(5):
        llamadas = [("principal", GROQ, 40.0, "")]
        if n in (1, 3):
            llamadas.append(("reintento", GROQ, 18.0, ""))
        _grabar(ruta, T0 + timedelta(seconds=96 * n), 58.0 if n in (1, 3) else 40.5, llamadas)
    # Otra factura, de otra entidad: una glosa de tarifas escrita por el motor, sin IA.
    _grabar(
        ruta,
        T0 + timedelta(hours=3),
        0.4,
        [],
        factura="HUS0000990999",
        eps="Salud Total EPS",
        codigo="TA0801",
    )
    # Y una en que la IA no contestó a la primera.
    _grabar(
        ruta,
        T0 + timedelta(hours=4),
        75.0,
        [
            ("principal", "", 15.0, "APIConnectionError: Connection error."),
            ("principal", GROQ, 60.0, ""),
        ],
        factura="HUS0000990555",
    )
    return ruta


class TestLeerLasGrabaciones:
    def test_lee_lo_que_escribe_la_grabadora_del_motor(self, grabaciones):
        grabados = medir.leer_grabaciones(grabaciones)
        assert len(grabados) == 7
        primero = grabados[0]
        assert (primero.entidad, primero.segundos, primero.cuando) == ("POSITIVA", 40.5, T0)
        assert [(ll.rol, ll.modelo, ll.segundos, ll.fallo) for ll in grabados[1].llamadas] == [
            ("principal", GROQ, 40.0, ""),
            ("reintento", GROQ, 18.0, ""),
        ]
        assert grabados[5].llamadas == [] and grabados[5].entidad == "SALUD TOTAL EPS"
        assert [ll.fallo for ll in grabados[6].llamadas] == ["sin conexión", ""]

    def test_el_tramo_de_fechas(self, grabaciones):
        solo_el_lote = medir.leer_grabaciones(grabaciones, T0, T0 + timedelta(hours=1))
        assert len(solo_el_lote) == 5
        assert medir.leer_grabaciones(grabaciones, T0 + timedelta(days=1)) == []

    def test_no_escribe_nada_en_el_archivo(self, grabaciones):
        antes = grabaciones.read_bytes()
        medir.leer_grabaciones(grabaciones)
        assert grabaciones.read_bytes() == antes

    def test_una_grabacion_danada_cuenta_sin_sus_llamadas(self, grabaciones):
        import sqlite3

        con = sqlite3.connect(str(grabaciones))
        con.execute("UPDATE glosa_grabada SET llamadas = ? WHERE id = 1", (b"no es zlib",))
        con.commit()
        con.close()
        grabados = medir.leer_grabaciones(grabaciones)
        assert len(grabados) == 7 and grabados[0].llamadas == [] and grabados[0].ilegible
        assert not any(g.ilegible for g in grabados[1:])
        texto = "\n".join(medir.bloque_de_grabaciones(grabados))
        # La dañada no se cuenta como «escrita sin IA»: de esa no se sabe.
        assert "Sin IA, con el texto del motor: 1." in texto
        assert "Grabaciones que no se pudieron leer: 1 (cuentan como análisis" in texto

    def test_el_codigo_de_la_glosa(self, grabaciones):
        grabados = medir.leer_grabaciones(grabaciones)
        assert [g.codigo for g in grabados] == ["SO3401"] * 5 + ["TA0801", "SO3401"]

    @pytest.mark.parametrize(
        "desde, hasta, cuantos",
        [
            (T0, T0 + timedelta(seconds=96), 1),  # el de «hasta» en punto queda por fuera
            (T0, T0 + timedelta(seconds=96.5), 2),  # medio segundo después, ya entra
            (T0 + timedelta(seconds=1), T0 + timedelta(seconds=96), 0),
            (T0 + timedelta(seconds=96), None, 6),
            (None, T0 + timedelta(seconds=1), 1),
        ],
    )
    def test_los_bordes_del_tramo(self, grabaciones, desde, hasta, cuantos):
        assert len(medir.leer_grabaciones(grabaciones, desde, hasta)) == cuantos

    def test_solo_le_pide_al_archivo_los_dias_del_tramo(self, grabaciones, monkeypatch):
        """El archivo puede pesar 2 GB: lo de otros días no se trae para descartarlo aquí."""
        import sqlite3

        pedido = []
        abrir = sqlite3.connect

        class Espia:
            def __init__(self, con):
                self._con = con

            def execute(self, consulta, valores=()):
                pedido.append((consulta, list(valores)))
                return self._con.execute(consulta, valores)

            def close(self):
                self._con.close()

        monkeypatch.setattr(medir.sqlite3, "connect", lambda *a, **k: Espia(abrir(*a, **k)))
        medir.leer_grabaciones(grabaciones, T0, T0 + timedelta(hours=1))
        ((consulta, valores),) = pedido
        assert "creado_en >= ?" in consulta and "creado_en < ?" in consulta
        # Con la forma en que la grabadora escribe la hora, y un segundo de holgura al final.
        assert valores == ["2026-12-01T19:00:00+00:00", "2026-12-01T20:00:01+00:00"]

    def test_la_hora_se_compara_como_la_escribe_la_grabadora(self, tmp_path):
        """La hora que deja `grab.guardar`, sin tocarla, cae en el tramo de «ahora»."""
        from app.services import grabadora_glosas as grab

        ruta = tmp_path / "g.db"
        assert grab.guardar({"data": {"numero_factura": "HUS1", "eps": "E"}}, [], {}, 1.0, ruta)
        ahora = datetime.now(timezone.utc)
        dentro = medir.leer_grabaciones(
            ruta, ahora - timedelta(minutes=5), ahora + timedelta(minutes=5)
        )
        assert len(dentro) == 1
        assert medir.leer_grabaciones(ruta, ahora + timedelta(minutes=5)) == []
        assert medir.leer_grabaciones(ruta, None, ahora - timedelta(minutes=5)) == []

    @pytest.mark.parametrize(
        "error, motivo",
        [
            ("", ""),
            ("RateLimitError: Error code: 429 - rate_limit_exceeded", "límite de uso"),
            ("APIConnectionError: Connection error.", "sin conexión"),
            ("ReadTimeout: timed out", "sin conexión"),
            ("HTTP 402: credit balance is too low", "sin saldo"),
            ("AuthenticationError: Error code: 401 - invalid api key", "clave rechazada"),
            ("RuntimeError: Groq devolvió content vacío", "otro error"),
        ],
    )
    def test_el_motivo_de_la_llamada_que_no_contesto(self, error, motivo):
        assert medir.motivo_del_fallo(error) == motivo


class TestLosLotes:
    def test_los_seguidos_de_una_factura_son_un_lote(self, grabaciones):
        lotes = medir.lotes_de(medir.leer_grabaciones(grabaciones))
        assert [len(x) for x in lotes] == [5, 1, 1]

    def test_una_pausa_larga_parte_el_lote(self, tmp_path):
        ruta = tmp_path / "g.db"
        for minutos in (0, 2, 4, 60, 62):
            _grabar(ruta, T0 + timedelta(minutes=minutos), 30.0, [("principal", GROQ, 30.0, "")])
        assert [len(x) for x in medir.lotes_de(medir.leer_grabaciones(ruta))] == [3, 2]

    def test_otra_factura_es_otro_lote(self, tmp_path):
        ruta = tmp_path / "g.db"
        for n, factura in enumerate(("HUS1", "HUS1", "HUS2", "HUS2")):
            _grabar(ruta, T0 + timedelta(minutes=n), 30.0, [], factura=factura)
        assert [len(x) for x in medir.lotes_de(medir.leer_grabaciones(ruta))] == [2, 2]

    def test_otro_gestor_analizando_en_medio_no_parte_el_lote(self, tmp_path):
        """En el motor trabajan varios a la vez: los análisis de dos facturas se cruzan."""
        ruta = tmp_path / "g.db"
        for n, factura in enumerate(("HUS1", "HUS2", "HUS1", "HUS2", "HUS1")):
            _grabar(ruta, T0 + timedelta(minutes=n), 30.0, [], factura=factura)
        lotes = medir.lotes_de(medir.leer_grabaciones(ruta))
        assert [(x[0].factura, len(x)) for x in lotes] == [("1", 3), ("2", 2)]

    def test_sin_numero_de_factura_cada_uno_va_solo(self, tmp_path):
        ruta = tmp_path / "g.db"
        for n in range(3):
            _grabar(ruta, T0 + timedelta(minutes=n), 30.0, [], factura="")
        assert [len(x) for x in medir.lotes_de(medir.leer_grabaciones(ruta))] == [1, 1, 1]


class TestElBloqueDeLasGrabaciones:
    def _texto(self, grabaciones) -> str:
        return "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(grabaciones)))

    def test_las_cuentas_del_lote(self, grabaciones):
        texto = self._texto(grabaciones)
        assert "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS: 7 análisis" in texto
        # 9 llamadas en 7 análisis; una grabación sin IA.
        assert (
            "Llamadas a la IA: 1,3 por análisis (9 en total). Sin IA, con el texto del motor: 1."
            in texto
        )
        # La que no contestó (15 s) no entra en el promedio: (5 × 40 + 60) / 6 = 43,3 s.
        assert (
            "la principal: 7 llamadas, en 6 análisis (86 %); 43,3 s cada una, "
            "y la más larga 1 min 0 s." in texto
        )
        assert (
            "el reintento por defectos: 2 llamadas, en 2 análisis (29 %); 18,0 s cada una" in texto
        )
        assert "No contestaron 1 (sin conexión: 1); en esperarlas se fueron 15,0 s." in texto
        assert f"Quién contestó cada llamada: {GROQ}: 8" in texto
        assert f"Quién escribió: {GROQ}: 6 · texto fijo del motor: 1" in texto
        assert "Por entidad: POSITIVA: 6 · SALUD TOTAL EPS: 1" in texto
        assert "guardadas" not in texto

    def test_por_tipo_de_glosa(self, grabaciones):
        """Lo que hace falta para decidir si las de tarifa se escriben sin IA: cuántas son,
        cuánto tardan y cuántas llamadas hacen. SO: (3 × 40,5 + 2 × 58 + 75) / 6 = 52,1 s."""
        texto = self._texto(grabaciones)
        so = "SO: 6 análisis · escribir, 52,1 s cada uno · 1,5 llamadas a la IA por análisis"
        ta = "TA: 1 análisis · escribir, 0,4 s cada uno · 0,0 llamadas a la IA por análisis"
        assert so in texto and ta in texto
        assert texto.index(so) < texto.index(ta)  # primero, el que más tiempo se llevó

    @pytest.mark.parametrize("codigo", ["", "N/A", "MIXTO", "sin código", "0801"])
    def test_sin_codigo_lo_dice(self, tmp_path, codigo):
        """Lo que no tiene forma de código no se toma por un tipo de glosa («MI», «SI»)."""
        ruta = tmp_path / "g.db"
        _grabar(ruta, T0, 3.0, [("principal", GROQ, 3.0, "")], codigo=codigo)
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(ruta)))
        assert "sin código: 1 análisis" in texto

    def test_la_respuesta_que_ya_estaba_guardada_no_es_una_llamada_nueva(self, tmp_path):
        """El motor guarda la respuesta de la IA para una glosa idéntica. Esa llamada queda
        grabada, pero contesta al instante: no puede bajar el promedio de las de verdad."""
        ruta = tmp_path / "g.db"
        _grabar(ruta, T0, 30.2, [("principal", GROQ, 30.0, "")])
        _grabar(ruta, T0 + timedelta(minutes=1), 0.3, [("principal", GROQ, 0.02, "")])
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(ruta)))
        assert "la principal: 2 llamadas, en 2 análisis (100 %); 30,0 s cada una" in texto
        assert "Respuestas que el motor ya tenía guardadas: 1 (menos de 0,5 s" in texto

    def test_un_papel_en_que_ninguna_contesto_va_sin_promedio(self, tmp_path):
        ruta = tmp_path / "g.db"
        _grabar(
            ruta,
            T0,
            50.0,
            [
                ("principal", GROQ, 30.0, ""),
                ("refinamiento", "", 20.0, "RateLimitError: Error code: 429"),
            ],
        )
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(ruta)))
        assert "el refinamiento: 1 llamadas, en 1 análisis (100 %)." in texto
        assert "No contestaron 1 (límite de uso: 1); en esperarlas se fueron 20,0 s." in texto

    def test_el_lote_dice_cuanto_fue_escribir_y_cuanto_lo_demas(self, grabaciones):
        """Cinco análisis, uno cada 96 s: 384 s de reloj entre el primero y el último. De
        los cuatro que tienen uno delante, escribir fueron 58 + 40,5 + 58 + 40,5 = 197 s; lo
        demás, 187 s."""
        texto = self._texto(grabaciones)
        assert (
            "5 análisis de POSITIVA el 01/12/2026 14:00: 6 min 24 s de reloj, 1 min 36 s por análisis."
            in texto
        )
        assert "escribir el escrito: 49,2 s por análisis" in texto
        assert "lo demás (soportes, folios, guardar y la página): 46,8 s (49 %)" in texto
        # 7 llamadas en los 5 análisis del lote; dos de ellos con reintento.
        assert (
            "llamadas a la IA: 1,4 por análisis · con reintento por defectos: 2 · "
            "con refinamiento: 0" in texto
        )

    def test_no_saca_nada_del_paciente_ni_la_factura(self, grabaciones):
        texto = self._texto(grabaciones)
        for prohibido in (
            PACIENTE,
            "FICTICIO",
            "HISTORIA CLINICA",
            "990123",
            "ERES UN AUDITOR",
            "Connection error",
        ):
            assert prohibido not in texto, prohibido

    def test_sin_grabaciones_en_el_tramo(self):
        assert medir.bloque_de_grabaciones([]) == [
            "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS: ninguno en esos días."
        ]


class TestElTramo:
    AHORA = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)

    def test_sin_fechas_son_los_ultimos_dias(self):
        desde, hasta = medir.tramo(None, None, 7, self.AHORA)
        assert (desde, hasta) == (self.AHORA - timedelta(days=7), None)

    def test_un_dia_de_bogota_entero(self):
        from datetime import date

        desde, hasta = medir.tramo(date(2026, 12, 1), date(2026, 12, 1), 7, self.AHORA)
        # El 1 de diciembre en Bogotá va de las 05:00 UTC a las 05:00 UTC del 2.
        assert desde == datetime(2026, 12, 1, 5, 0, tzinfo=timezone.utc)
        assert hasta == datetime(2026, 12, 2, 5, 0, tzinfo=timezone.utc)

    def test_las_formas_de_escribir_el_dia(self):
        from datetime import date

        for texto in ("2026-12-01", "01-12-2026", "01/12/2026"):
            assert medir._dia(texto) == date(2026, 12, 1)
        with pytest.raises(Exception):
            medir._dia("ayer")


class TestElComandoConLasGrabaciones:
    def test_un_dia_con_su_lote(self, grabaciones, tmp_path, capsys):
        registro = tmp_path / "servidor.log"
        registro.write_text("", encoding="utf-8")
        codigo = medir.main(
            [
                "--registro",
                str(registro),
                "--grabaciones",
                str(grabaciones),
                "--desde",
                "2026-12-01",
                "--hasta",
                "2026-12-01",
            ]
        )
        dicho = capsys.readouterr().out
        assert codigo == 0
        assert "A) y B) No hay ningún análisis en el registro" in dicho
        assert "C) LO QUE GRABÓ EL MOTOR DE CADA ANÁLISIS: 7 análisis" in dicho
        assert "5 análisis de POSITIVA" in dicho
        assert PACIENTE not in dicho and "990123" not in dicho

    def test_avisa_que_esta_leyendo_sin_meterlo_en_el_informe(self, grabaciones, tmp_path, capsys):
        registro = tmp_path / "servidor.log"
        registro.write_text("", encoding="utf-8")
        medir.main(["--registro", str(registro), "--grabaciones", str(grabaciones)])
        salida = capsys.readouterr()
        assert "Leyendo las grabaciones del motor" in salida.err
        assert "Leyendo las grabaciones" not in salida.out

    def test_sin_el_archivo_de_grabaciones_lo_dice(self, tmp_path, capsys, monkeypatch):
        registro = tmp_path / "servidor.log"
        registro.write_text("", encoding="utf-8")
        monkeypatch.setattr(medir, "GRABACIONES_POR_DEFECTO", tmp_path / "no_esta.db")
        assert medir.main(["--registro", str(registro)]) == 0
        assert "no se encontró el archivo de grabaciones" in capsys.readouterr().out

    def test_unas_grabaciones_que_no_existen(self, tmp_path, capsys):
        assert medir.main(["--grabaciones", str(tmp_path / "nada.db")]) == 2
        assert "No existe" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "contenido, error",
        [
            (b"", "no such table"),  # el archivo vacío: todavía sin su tabla
            (b"esto no es una base de datos " * 40, "DatabaseError"),
        ],
    )
    def test_un_archivo_que_no_se_deja_leer_no_tumba_el_informe(
        self, tmp_path, capsys, contenido, error
    ):
        """En el PC eso sería un texto técnico en la pantalla del auditor, y otra vuelta
        de correr y pegar. El informe sale con lo del registro y dice el error."""
        registro = tmp_path / "servidor.log"
        registro.write_text("\n".join(_de_ahora(1)) + "\n", encoding="utf-8")
        malo = tmp_path / "grabaciones_glosas.db"
        malo.write_bytes(contenido)
        codigo = medir.main(
            ["--registro", str(registro), "--grabaciones", str(malo), "--dias", "3650"]
        )
        dicho = capsys.readouterr().out
        assert codigo == 0
        assert "A) CON EL RENGLÓN DE TIEMPOS (desde el cambio del 03-12-2026): 1 análisis" in dicho
        assert "el archivo de grabaciones está, pero no se dejó leer." in dicho
        assert error in dicho
        assert "Traceback" not in dicho


class TestLeeLoQueGrabaElMotorDeVerdad:
    def test_los_papeles_son_los_de_la_grabadora(self):
        from app.services import grabadora_glosas as grab

        assert set(medir.ROLES) == {grab.ROL_PRINCIPAL, grab.ROL_REINTENTO, grab.ROL_REFINAMIENTO}

    def test_las_columnas_que_lee_existen_en_la_grabadora(self):
        """Si la grabadora cambia de columnas, el comando del PC fallaría allá y no aquí."""
        from app.services import grabadora_glosas as grab

        for columna in (
            "creado_en",
            "factura_digitos",
            "eps",
            "modelo_ia",
            "segundos",
            "codigo_glosa",
            "llamadas",
        ):
            assert columna in grab._ESQUEMA, columna
        campos = set(grab.Llamada.__dataclass_fields__)
        assert {"rol", "modelo", "segundos", "error"} <= campos


class TestLoQueSalioEnElPcEl0412:
    """Lo que Yesid pegó el 04-12-2026: el registro solo traía dos análisis, sin las
    llamadas a la IA, y el informe no decía hasta dónde alcanzaba ni quién escribió."""

    def _registro(self) -> list[str]:
        ayer = datetime(2026, 12, 3, 16, 30, tzinfo=timezone.utc)
        hoy = datetime(2026, 12, 4, 12, 39, tzinfo=timezone.utc)
        return [
            _renglon(ayer - timedelta(minutes=2), "Motor arriba", ""),
            _renglon(ayer, "[a1] Análisis solicitado por: x@ejemplo.test | eps=E", "a1"),
            _renglon(
                ayer + timedelta(seconds=0.4),
                "[a1] Análisis completado | modelo=texto fijo del motor | few_shots=0 | tarifa_match=True",
                "a1",
            ),
            _renglon(hoy, "[b2] Análisis solicitado por: x@ejemplo.test | eps=E", "b2"),
            _renglon(
                hoy + timedelta(seconds=7.2),
                "[b2] Análisis completado | modelo=groq/openai/gpt-oss-120b | few_shots=2 | tarifa_match=False",
                "b2",
            ),
            _renglon(hoy + timedelta(minutes=30), "otra cosa del motor", ""),
        ]

    def test_dice_hasta_donde_alcanza_el_registro(self):
        visto: dict = {}
        analisis = medir.leer_registro(self._registro(), visto=visto)
        texto = medir.informe(analisis, "data\\servidor.log", visto=visto)
        assert (
            "El registro va del 03/12/2026 11:28 al 04/12/2026 08:09: lo de antes ya no está ahí."
            in texto
        )

    def test_dice_quien_escribio_aunque_no_haya_llamadas_con_duracion(self):
        analisis = medir.leer_registro(self._registro())
        assert [a.modelo for a in analisis] == ["texto fijo del motor", "groq/openai/gpt-oss-120b"]
        texto = medir.informe(analisis, "data\\servidor.log")
        assert "Quién escribió: texto fijo del motor: 1 · groq/openai/gpt-oss-120b: 1" in texto

    def test_el_mas_rapido_no_lleva_un_parentesis_vacio(self):
        texto = medir.informe(medir.leer_registro(self._registro()), "data\\servidor.log")
        assert "()" not in texto
        assert "(ia 7,2 s)" in texto

    def test_el_tramo_no_recorta_lo_que_se_vio_del_registro(self):
        """«visto» es del registro entero, aunque se pidan solo los últimos días."""
        visto: dict = {}
        medir.leer_registro(
            self._registro(), desde=datetime(2026, 12, 4, tzinfo=timezone.utc), visto=visto
        )
        assert visto["primero"] == datetime(2026, 12, 3, 16, 28, tzinfo=timezone.utc)


# ── Por qué se le pidió a la IA escribir otra vez (04-12-2026) ────────────────────────
#
# Un análisis puede llamar a la IA hasta cuatro veces para un escrito: la principal, dos
# reintentos por defectos y el refinamiento. El motor anota en el registro qué reglas no
# pasó el primer escrito («[VALIDACION-IA] Defectos detectados en primera respuesta…»).
# Son nombres de reglas, sin nada de la glosa. El comando las cuenta.


def _con_defectos(n: int, reglas: list[str], veces: int = 1) -> list[str]:
    """Un análisis de ahora en que el primer escrito no pasó esas reglas."""
    from app.services.validador_dictamen import resumen_defectos

    defectos = [{"regla": regla, "mensaje": "PACIENTE FICTICIO"} for regla in reglas]
    renglones = _de_ahora(n)
    pedido = f"ahora{n:03d}"
    aviso = _renglon(
        T0 + timedelta(hours=26, minutes=n, seconds=10),
        f"[VALIDACION-IA] Defectos detectados en primera respuesta: {resumen_defectos(defectos)}",
        pedido,
    )
    return renglones[:1] + [aviso] * veces + renglones[1:]


class TestPorQueSePidioEscribirOtraVez:
    def _texto(self) -> str:
        renglones = (
            _con_defectos(1, ["tarifa_sin_cifra", "valor_no_textual"])
            + _con_defectos(2, ["tarifa_sin_cifra"], veces=2)
            + _de_ahora(3)
        )
        return medir.informe(medir.leer_registro(renglones), "data\\servidor.log")

    def test_cuenta_las_reglas_del_motor(self):
        texto = self._texto()
        assert "Se le pidió a la IA escribir otra vez en 2 análisis." in texto
        # Cada regla cuenta una vez por análisis, aunque el registro la repita.
        assert "tarifa_sin_cifra: 2 · valor_no_textual: 1" in texto

    def test_no_saca_el_mensaje_del_defecto(self):
        """El mensaje puede citar el escrito; el nombre de la regla, no."""
        assert "FICTICIO" not in self._texto()

    def test_sin_defectos_no_dice_nada(self):
        texto = medir.informe(medir.leer_registro(_de_ahora(1)), "data\\servidor.log")
        assert "escribir otra vez" not in texto

    def test_el_motor_sigue_escribiendo_ese_renglon(self):
        """Si alguien cambia ese mensaje, la cuenta dejaría de salir sin que nada falle."""
        servicio = (RAIZ / "app" / "services" / "glosa_service.py").read_text(encoding="utf-8")
        assert 'f"[VALIDACION-IA] Defectos detectados en primera "' in servicio
        assert 'f"respuesta: {resumen_defectos(_defectos)}"' in servicio


class TestLosDeReanalizar:
    def _renglones(self) -> list[str]:
        momento = T0 + timedelta(hours=30)
        return [
            _renglon(
                momento,
                "[re000001] Re-análisis [TIEMPOS] total=80.0s revisar=0.1s indice=0.1s "
                "soportes=30.0s folios=20.0s tarifa=0.2s ia=29.0s guardar=0.6s",
                "re000001",
                9200,
            )
        ]

    def test_entran_en_el_bloque_de_los_tiempos_exactos(self):
        (a,) = medir.leer_registro(self._renglones())
        assert a.reanalisis is True
        assert a.exactos["soportes"] == 30.0
        # No dejó «Análisis solicitado»: empezó 80 segundos antes de su renglón.
        assert a.inicio == T0 + timedelta(hours=30) - timedelta(seconds=80)

    def test_el_informe_dice_cuantos_son(self):
        texto = medir.informe(
            medir.leer_registro(self._renglones() + _de_ahora(1)), "data\\servidor.log"
        )
        assert "A) CON EL RENGLÓN DE TIEMPOS (desde el cambio del 03-12-2026): 2 análisis" in texto
        assert "De estos, 1 son de «Re-analizar»." in texto

    def test_sin_ninguno_no_lo_dice(self):
        texto = medir.informe(medir.leer_registro(_de_ahora(1)), "data\\servidor.log")
        assert "Re-analizar" not in texto

    def test_la_marca_es_la_que_escribe_el_motor(self):
        glosas = (RAIZ / "app" / "api" / "routers" / "glosas.py").read_text(encoding="utf-8")
        assert 'logger.info(f"[{req_id}] Re-análisis {_cronometro.renglon()}")' in glosas
        assert medir.MARCA_DE_REANALIZAR == "Re-análisis " + medir.MARCA


class TestElMapaDeFolios:
    """04-12-2026. Leer los folios es otra llamada a la IA, con los PDF, y tarda 1 o 2
    minutos. El registro dice quién hizo el mapa, si ya estaba guardado o por qué no
    salió. El informe lo cuenta: es lo que hace falta para saber si conviene pedirlo una
    sola vez por factura."""

    def _analisis(self, n: int, mensaje: str) -> list[str]:
        renglones = _de_ahora(n)
        aviso = _renglon(T0 + timedelta(hours=26, minutes=n, seconds=5), mensaje, f"ahora{n:03d}")
        return renglones[:1] + [aviso] + renglones[1:]

    @staticmethod
    def _motivo() -> str:
        """El motivo como lo arma el motor de verdad (`auditor_forense.motivo_legible`)."""
        from app.services.auditor_forense import motivo_legible

        return motivo_legible(
            "Todos los proveedores con vision/PDF fallaron. Anthropic: Error red Anthropic: "
            "ConnectError: PACIENTE FICTICIO. Gemini-PDF: HTTP 402: prepayment credits. "
            "Gemini-IMG: no intentado."
        )

    def _texto(self) -> str:
        modelo = "anthropic/claude-sonnet-5/forense"
        renglones = (
            self._analisis(
                1, f"[r] Auditor forense pre-pass OK (cache_hit=False, 2100 chars, {modelo})"
            )
            + self._analisis(
                2, f"[r] Auditor forense pre-pass OK (cache_hit=False, 1800 chars, {modelo})"
            )
            + self._analisis(
                3, f"[r] Auditor forense pre-pass OK (cache_hit=True, 2100 chars, {modelo})"
            )
            + self._analisis(4, f"[r] Auditor forense pre-pass sin mapa: {self._motivo()} | X")
            + self._analisis(5, "[r] Tarifa o cobertura: sin el mapa de folios del forense")
            + self._analisis(6, "[r] Auditor forense pre-pass falló: PACIENTE FICTICIO")
            + _de_ahora(7)
        )
        return medir.informe(medir.leer_registro(renglones), "data\\servidor.log")

    def test_dice_que_paso_con_el_mapa(self):
        texto = self._texto()
        assert (
            "El mapa de folios: lo hizo anthropic/claude-sonnet-5/forense: 2 · "
            "ya estaba guardado: 1 · no salió (Anthropic: sin conexión; Gemini: sin saldo): 1 · "
            "no hacía falta (tarifa o cobertura): 1 · no salió: 1" in texto
        )

    def test_no_saca_el_texto_del_error(self):
        texto = self._texto()
        assert "FICTICIO" not in texto and "ConnectError" not in texto

    @pytest.mark.parametrize(
        "motivo",
        [
            "No such file: HUS0000990123_HC.pdf",
            "Sin soportes disponibles para esta factura",
            "Anthropic: sin conexión; Gemini: HUS0000990123",
            "Anthropic: <b>x</b>; Gemini: sin saldo",
        ],
    )
    def test_un_motivo_que_no_es_de_palabras_fijas_no_se_repite(self, motivo):
        """Si el error no es la lista de proveedores, el motor lo escribe tal cual, y
        podría traer el nombre de un archivo con el número de la factura."""
        renglones = self._analisis(1, f"[r] Auditor forense pre-pass sin mapa: {motivo} | X")
        texto = medir.informe(medir.leer_registro(renglones), "data\\servidor.log")
        assert "El mapa de folios: no salió (otro motivo): 1" in texto
        assert "990123" not in texto and "<b>" not in texto

    @pytest.mark.parametrize(
        "motivo",
        [
            "Anthropic: sin conexión; Gemini: sin saldo",
            "Anthropic: sin clave; Gemini: no respondió",
            "Anthropic: sin conexión, no se volvió a intentar; Gemini: límite de uso",
            "Anthropic: clave rechazada; Gemini: sin saldo; Groq: sin texto extraído de los soportes",
        ],
    )
    def test_los_motivos_que_arma_el_motor_si_se_repiten(self, motivo):
        renglones = self._analisis(1, f"[r] Auditor forense pre-pass sin mapa: {motivo} | X")
        texto = medir.informe(medir.leer_registro(renglones), "data\\servidor.log")
        assert f"El mapa de folios: no salió ({motivo}): 1" in texto

    def test_sin_esos_renglones_no_dice_nada(self):
        texto = medir.informe(medir.leer_registro(_de_ahora(1)), "data\\servidor.log")
        assert "El mapa de folios:" not in texto

    def test_el_motor_sigue_escribiendo_esos_renglones(self):
        analizar = (RAIZ / "app" / "api" / "routers" / "analizar.py").read_text(encoding="utf-8")
        for pedazo in (
            'f"[{req_id}] Auditor forense pre-pass OK "',
            "f\"(cache_hit={_ev.get('cache_hit')}, {len(_ev['evidencia'])} chars, \"",
            'f"[{req_id}] Auditor forense pre-pass sin mapa: {_motivo_af} "',
            medir._FOLIOS_NO_HACIAN_FALTA,
        ):
            assert pedazo in analizar, pedazo


# ─── Con lo grabado: por qué se escribió dos veces y cuánto pesa el mapa (04-12-2026) ───
#
# El 04-12-2026 Yesid corrió el comando con el lote de POSITIVA del 01-12 y salió que el
# 85 % de los análisis le pidieron a la IA escribir otra vez, y que el 80 % del lote no fue
# escribir. El registro de ese día ya no estaba, así que no se sabía por cuál regla ni
# cuánto de ese 80 % era el mapa de folios. Las dos cosas están en las grabaciones.

VALOR = "$ 1.700"
MALO = (
    "<argumento>SE RESPONDE LA GLOSA DE ACUERDO CON LO PACTADO ENTRE LAS PARTES, YA QUE EL "
    "SERVICIO FUE PRESTADO Y FACTURADO CONFORME A LA TARIFA [VALOR] DEL MANUAL.</argumento>"
)


def _defectos_de_verdad() -> list[dict]:
    """Lo que el validador del motor le encuentra a un escrito malo, hoy."""
    from app.services.validador_dictamen import detectar_defectos_criticos

    defectos = detectar_defectos_criticos(
        MALO, codigo_glosa="TA0801", valor_objetado=VALOR, eps="ENTIDAD DE PRUEBA"
    )
    assert len({d["regla"] for d in defectos}) >= 4, defectos
    return defectos


def _pedido_de_verdad(defectos: list[dict]) -> str:
    from app.services.validador_dictamen import construir_instruccion_retry

    return construir_instruccion_retry(defectos)


class TestLasReglasDelMotor:
    def test_reconoce_lo_que_escribe_el_validador_de_verdad(self):
        """Cada defecto que el validador arma hoy, con su mensaje de verdad, tiene que
        salir con el nombre de su regla. Si alguien le cambia las palabras a un mensaje,
        esto lo sigue: las palabras fijas salen del mismo código."""
        reglas = medir.reglas_del_motor()
        for d in _defectos_de_verdad():
            assert medir.regla_de(d["mensaje"], reglas) == d["regla"], d

    @pytest.mark.parametrize(
        "vacio, regla", [("", "vacio"), ("<paciente>x</paciente>", "sin_argumento")]
    )
    def test_los_escritos_que_no_llegaron(self, vacio, regla):
        from app.services.validador_dictamen import detectar_defectos_criticos

        (d,) = detectar_defectos_criticos(vacio)
        assert (d["regla"], medir.regla_de(d["mensaje"], medir.reglas_del_motor())) == (
            regla,
            regla,
        )

    def test_las_frases_que_arma_otra_funcion_del_motor(self):
        """«No contesta la objeción» lo escribe `por_que_no_contesta`, en otro archivo."""
        from app.services.lo_que_pide_la_entidad import por_que_no_contesta

        frase = por_que_no_contesta("EL ESCRITO", {"objeto": "LA ESTANCIA", "origen": "glosa"})
        assert (
            frase and medir.regla_de(frase, medir.reglas_del_motor()) == "no_contesta_la_objecion"
        )

    def test_las_de_la_revision_de_citas_salen_con_su_familia(self):
        reglas = medir.reglas_del_motor()
        frase = "Pusiste entre comillas un texto que no está en ninguna norma ni cláusula"
        assert medir.regla_de(frase + " que se te entregó: «X»", reglas) == "revision_de_citas_…"

    def test_una_frase_que_no_es_del_motor_es_otro_motivo(self):
        reglas = medir.reglas_del_motor()
        assert medir.regla_de(f"El paciente {PACIENTE} no aparece", reglas) == medir.OTRO_MOTIVO
        assert medir.regla_de("", reglas) == medir.OTRO_MOTIVO
        assert medir.regla_de("cualquier cosa", ()) == medir.OTRO_MOTIVO

    def test_casi_todas_las_reglas_del_motor_tienen_sus_palabras_fijas(self):
        """Las que el comando no puede reconocer se quedan en «otro motivo». Hoy las
        reconoce todas; si baja de nueve de cada diez, el informe dejó de servir."""
        import re as _re

        nombres = set()
        for archivo in ("validador_dictamen.py", "glosa_service.py"):
            texto = (RAIZ / "app" / "services" / archivo).read_text(encoding="utf-8")
            nombres |= set(_re.findall(r'"regla": "([a-z0-9_]+)"', texto))
        reconocidas = {regla for _, regla in medir.reglas_del_motor()}
        assert len(nombres) >= 30
        assert len(nombres & reconocidas) >= 0.9 * len(nombres), sorted(nombres - reconocidas)

    def test_van_del_comienzo_mas_largo_al_mas_corto_y_ninguno_es_de_dos_reglas(self):
        reglas = medir.reglas_del_motor()
        largos = [len(comienzo) for comienzo, _ in reglas]
        assert largos == sorted(largos, reverse=True) and min(largos) >= medir.COMIENZO_MINIMO
        assert len({comienzo for comienzo, _ in reglas}) == len(reglas)

    def test_una_carpeta_que_no_se_deja_leer_no_tumba_el_informe(self, tmp_path, capsys):
        (tmp_path / "roto.py").write_text('x = {"regla": "a", "mensaje": (\n', encoding="utf-8")
        assert medir.reglas_del_motor(tmp_path) == ()
        assert "No se pudieron leer las reglas del motor" in capsys.readouterr().err

    def test_sigue_las_variables_y_el_esto_o_aquello(self, tmp_path):
        (tmp_path / "reglas.py").write_text(
            "FIJA = 'La entidad pide una cosa fija.'\n"
            "def revisar(x, tipo):\n"
            "    if x:\n"
            "        mensaje = f'Primera forma del mensaje: {x}'\n"
            "    else:\n"
            "        mensaje = 'Segunda forma del mensaje, sin datos.'\n"
            "    return [\n"
            "        {'regla': 'una', 'mensaje': mensaje},\n"
            "        {'regla': f'familia_{tipo}', 'mensaje': 'Un aviso de la familia ' + x},\n"
            "        {'regla': 'dos', 'mensaje': ('Con plural largo: ' if x else 'Con singular largo: ')},\n"
            "        {'regla': 'tres', 'mensaje': FIJA},\n"
            "        {'regla': 'corta', 'mensaje': f'{x} empieza con un dato'},\n"
            "    ]\n".replace("'regla'", '"regla"').replace("'mensaje'", '"mensaje"'),
            encoding="utf-8",
        )
        reglas = dict(medir.reglas_del_motor(tmp_path))
        assert reglas == {
            "Primera forma del mensaje: ": "una",
            "Segunda forma del mensaje, sin datos.": "una",
            "Un aviso de la familia ": "familia_…",
            "Con plural largo: ": "dos",
            "Con singular largo: ": "dos",
            "La entidad pide una cosa fija.": "tres",
        }

    def test_un_comienzo_que_comparten_dos_reglas_no_entra(self, tmp_path):
        (tmp_path / "reglas.py").write_text(
            'A = [{"regla": "una", "mensaje": "El mismo comienzo de las dos."},\n'
            '     {"regla": "otra", "mensaje": "El mismo comienzo de las dos."},\n'
            '     {"regla": "sola", "mensaje": "Un comienzo que es solo suyo."}]\n',
            encoding="utf-8",
        )
        assert medir.reglas_del_motor(tmp_path) == (("Un comienzo que es solo suyo.", "sola"),)


class TestElPedidoDelReintento:
    def test_saca_la_lista_del_pedido_de_verdad(self):
        defectos = _defectos_de_verdad()
        pedido = "LO QUE SE LE PIDE A LA IA\n1. ❌ esto no es del pedido" + _pedido_de_verdad(
            defectos
        )
        assert medir.lo_que_se_pidio_corregir(pedido) == [d["mensaje"] for d in defectos]

    def test_sin_la_marca_no_hay_lista(self):
        assert medir.lo_que_se_pidio_corregir("1. ❌ algo que parece una lista") == []
        assert medir.lo_que_se_pidio_corregir("") == []

    def test_la_marca_es_la_que_escribe_el_motor(self):
        assert medir.MARCA_DEL_REINTENTO in _pedido_de_verdad(_defectos_de_verdad())
        from app.services import grabadora_glosas as grab

        assert grab.ROL_REINTENTO == "reintento"

    def test_la_marca_del_mapa_es_la_que_escribe_el_motor(self):
        from app.services.auditor_forense import ENCABEZADO_MAPA_CON_TEXTO

        assert ENCABEZADO_MAPA_CON_TEXTO.startswith(medir.MARCA_DEL_MAPA)
        analizar = (RAIZ / "app" / "api" / "routers" / "analizar.py").read_text(encoding="utf-8")
        assert f'"{medir.MARCA_DEL_MAPA} (folios auditados de los soportes) ═══"' in analizar


MAPA = "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══\nFOLIO 3: EPICRISIS\n"


@pytest.fixture
def lote_con_reintentos(tmp_path):
    """Un lote de seis análisis de una factura: tres de tarifas, sin mapa de folios, y tres
    de soportes, con el mapa. Las de soportes tardan más en empezar a escribirse."""
    ruta = tmp_path / "grabaciones_glosas.db"
    defectos = _defectos_de_verdad()
    uno = [d for d in defectos if d["regla"] == "valor_no_textual"]
    assert uno
    cuando = T0
    for n in range(6):
        de_soportes = n % 2 == 1
        cuando += timedelta(seconds=140 if de_soportes else 50)
        llamadas = [("principal", GROQ, 9.0, "")]
        pedido = ""
        if n in (0, 1, 2, 4):
            llamadas.append(("reintento", GROQ, 7.0, ""))
            pedido = _pedido_de_verdad(uno if n in (2, 4) else defectos)
        if n == 1:
            # El segundo pedido repite la lista y le suma: no cuenta otra vez.
            llamadas.append(("reintento", GROQ, 7.0, ""))
        _grabar(
            ruta,
            cuando,
            20.0,
            llamadas,
            codigo="SO3401" if de_soportes else "TA0801",
            pedido=pedido,
            contexto=(MAPA if de_soportes else "") + f"HISTORIA CLINICA DE {PACIENTE}",
        )
    return ruta


class TestPorQueSeEscribioDosVecesSegunLoGrabado:
    def test_cada_analisis_trae_las_reglas_de_su_primer_pedido(self, lote_con_reintentos):
        grabados = medir.leer_grabaciones(lote_con_reintentos)
        todas = tuple(sorted({d["regla"] for d in _defectos_de_verdad()}))
        assert [g.reglas for g in grabados] == [
            todas,
            todas,
            ("valor_no_textual",),
            (),
            ("valor_no_textual",),
            (),
        ]

    def test_el_bloque_dice_la_regla_y_en_cuantos(self, lote_con_reintentos):
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(lote_con_reintentos)))
        assert "Por qué se le pidió escribir otra vez, en 4 análisis" in texto
        assert "valor_no_textual: 4" in texto
        assert "codigo_glosa_no_mencionado: 2" in texto
        assert "Por una sola regla, 2: valor_no_textual: 2" in texto
        assert "otro motivo" not in texto

    def test_no_saca_el_mensaje_ni_el_valor_ni_el_paciente(self, lote_con_reintentos):
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(lote_con_reintentos)))
        for dato in (
            PACIENTE,
            VALOR,
            "1.700",
            "ENTIDAD DE PRUEBA",
            "El valor objetado exacto",
            "FOLIO 3",
        ):
            assert dato not in texto, dato
        assert FACTURA_GRABADA not in texto

    def test_una_frase_que_el_motor_de_hoy_no_escribe_va_como_otro_motivo(self, tmp_path):
        ruta = tmp_path / "g.db"
        pedido = (
            f"\n═══ {medir.MARCA_DEL_REINTENTO} ═══\n\n1. ❌ Una frase vieja sobre {PACIENTE}.\n"
            "   ✅ Corrígela.\n"
        )
        _grabar(
            ruta,
            T0,
            20.0,
            [("principal", GROQ, 9.0, ""), ("reintento", GROQ, 7.0, "")],
            pedido=pedido,
        )
        (g,) = medir.leer_grabaciones(ruta)
        assert g.reglas == (medir.OTRO_MOTIVO,)
        texto = "\n".join(medir.bloque_de_grabaciones([g]))
        assert "otro motivo: 1" in texto and "no escribe con esas palabras" in texto
        assert PACIENTE not in texto

    def test_cuentan_las_reglas_del_primer_pedido_no_las_del_segundo(self, tmp_path):
        """El segundo pedido repite la lista del primero y le suma lo que salió nuevo. Lo
        que no pasó el PRIMER escrito es lo del primer pedido."""
        ruta = tmp_path / "g.db"
        defectos = _defectos_de_verdad()
        uno = [d for d in defectos if d["regla"] == "valor_no_textual"]
        _grabar(
            ruta,
            T0,
            30.0,
            [
                ("principal", GROQ, 9.0, ""),
                ("reintento", GROQ, 7.0, ""),
                ("reintento", GROQ, 7.0, ""),
            ],
            pedido=["", _pedido_de_verdad(uno), _pedido_de_verdad(defectos)],
        )
        (g,) = medir.leer_grabaciones(ruta)
        assert g.reglas == ("valor_no_textual",)

    def test_una_lista_en_otra_llamada_no_es_un_reintento(self, tmp_path):
        """Solo cuenta el pedido del reintento por defectos. Si el refinamiento trae una
        lista parecida, no es la razón de haber escrito otra vez."""
        ruta = tmp_path / "g.db"
        _grabar(
            ruta,
            T0,
            30.0,
            [("principal", GROQ, 9.0, ""), ("refinamiento", GROQ, 7.0, "")],
            pedido=["", _pedido_de_verdad(_defectos_de_verdad())],
        )
        (g,) = medir.leer_grabaciones(ruta)
        assert g.reglas == ()

    def test_un_reintento_sin_lista_no_cuenta(self, tmp_path):
        ruta = tmp_path / "g.db"
        _grabar(ruta, T0, 20.0, [("principal", GROQ, 9.0, ""), ("reintento", GROQ, 7.0, "")])
        (g,) = medir.leer_grabaciones(ruta)
        assert g.reglas == ()
        assert "Por qué se le pidió" not in "\n".join(medir.bloque_de_grabaciones([g]))


class TestLoDemasDeCadaLote:
    def test_dice_cuales_llevaron_el_mapa(self, lote_con_reintentos):
        grabados = medir.leer_grabaciones(lote_con_reintentos)
        assert [g.con_mapa for g in grabados] == [False, True, False, True, False, True]

    def test_lo_demas_por_tipo_de_glosa_y_con_el_mapa(self, lote_con_reintentos):
        """Entre el final de un escrito y el siguiente pasan 50 s o 140 s, y escribir
        tarda 20: lo demás es 30 s en las de tarifas y 2 min en las de soportes."""
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(lote_con_reintentos)))
        assert "lo demás, por tipo de glosa: SO: 2 min 0 s (3) · TA: 30,0 s (2)" in texto
        assert "lo demás, con el mapa de folios: 2 min 0 s (3) · sin el mapa: 30,0 s (2)" in texto

    def test_una_grabacion_sin_lo_que_recibio_la_ia_queda_sin_ese_dato(self, lote_con_reintentos):
        import sqlite3

        con = sqlite3.connect(str(lote_con_reintentos))
        con.execute("UPDATE glosa_grabada SET entradas = ?", (b"no es zlib",))
        con.commit()
        con.close()
        grabados = medir.leer_grabaciones(lote_con_reintentos)
        assert {g.con_mapa for g in grabados} == {None}
        texto = "\n".join(medir.bloque_de_grabaciones(grabados))
        assert "lo demás, por tipo de glosa" in texto and "mapa de folios" not in texto


class TestLosTramosSeguidos:
    def _tramo(self, ruta, desde, cuantos, cada=30, eps="DISPENSARIO MEDICO"):
        for n in range(cuantos):
            _grabar(
                ruta,
                desde + timedelta(seconds=cada * n),
                18.0,
                [("principal", GROQ, 9.0, "")],
                factura=f"HUS00009{desde.hour:02d}{n:03d}",
                eps=eps,
                codigo="TA0801",
            )

    def test_los_seguidos_de_varias_facturas_son_un_tramo(self, tmp_path):
        ruta = tmp_path / "g.db"
        self._tramo(ruta, T0, 12)
        self._tramo(ruta, T0 + timedelta(hours=2), 4)
        grabados = medir.leer_grabaciones(ruta)
        assert [len(t) for t in medir.tramos_seguidos(grabados)] == [12, 4]
        texto = "\n".join(medir.bloque_de_grabaciones(grabados))
        assert "Los tramos seguidos más largos" in texto
        assert (
            "12 análisis el " in texto
            and "(DISPENSARIO MEDICO: 12; 12 facturas): 5 min 30 s de reloj, 30,0 s por análisis"
            " · escribir, 18,0 s · lo demás, 12,0 s"
            in texto
        )
        # El de cuatro es muy corto para decir algo.
        assert "4 análisis el " not in texto
        assert "HUS00009" not in texto

    def test_una_pausa_larga_parte_el_tramo(self, tmp_path):
        ruta = tmp_path / "g.db"
        self._tramo(ruta, T0, 6)
        self._tramo(
            ruta,
            T0 + timedelta(seconds=30 * 5) + medir.PAUSA_QUE_PARTE_UN_TRAMO + timedelta(seconds=1),
            6,
        )
        assert [len(t) for t in medir.tramos_seguidos(medir.leer_grabaciones(ruta))] == [6, 6]

    def test_justo_en_la_pausa_sigue_el_tramo(self, tmp_path):
        ruta = tmp_path / "g.db"
        self._tramo(ruta, T0, 6)
        self._tramo(ruta, T0 + timedelta(seconds=30 * 5) + medir.PAUSA_QUE_PARTE_UN_TRAMO, 6)
        assert [len(t) for t in medir.tramos_seguidos(medir.leer_grabaciones(ruta))] == [12]

    def test_el_lote_de_una_sola_factura_no_se_repite_como_tramo(self, tmp_path):
        ruta = tmp_path / "g.db"
        for n in range(12):
            _grabar(ruta, T0 + timedelta(seconds=40 * n), 18.0, [("principal", GROQ, 9.0, "")])
        texto = "\n".join(medir.bloque_de_grabaciones(medir.leer_grabaciones(ruta)))
        assert "Los lotes más grandes" in texto and "Los tramos seguidos" not in texto
