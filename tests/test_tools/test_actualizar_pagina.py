"""El despliegue no puede quedarse colgado ni ser invisible.

24-08-2026. El autodespliegue corre cada 5 minutos y usa un archivo como
candado para no pisarse consigo mismo. Una pasada se quedó colgada en
`git fetch` —GitHub sin contestar— y como nunca soltó el candado, TODAS las
siguientes se saltaron: durante horas el registro solo decía «otra pasada
sigue trabajando» y el hospital se quedó con la versión vieja sin que nada
en pantalla lo delatara.

Dos cosas lo evitan: `git` tiene prohibido esperar y tiene tope de tiempo, y
el auditor cuenta con un bot de doble clic que actualiza a la vista y suelta
el candado si quedó trabado.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
AUTO = RAIZ / "tools" / "autodeploy_motor_local.cmd"
MANUAL = RAIZ / "tools" / "ACTUALIZAR_PAGINA.cmd"
ESTADO = RAIZ / "tools" / "estado_motor.ps1"


def _texto(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8", errors="ignore")


class TestGitNoSePuedeColgar:
    def test_el_autodespliegue_le_prohibe_a_git_preguntar(self):
        """Sin nadie que escriba usuario y clave, un prompt es un cuelgue."""
        assert "GIT_TERMINAL_PROMPT=0" in _texto(AUTO)

    def test_el_fetch_tiene_tope_de_tiempo(self):
        t = _texto(AUTO)
        assert "WaitForExit(" in t, "el fetch no tiene tope de tiempo: puede colgarse para siempre"
        tope = int(re.search(r"WaitForExit\((\d+)\)", t).group(1))
        assert 30_000 <= tope <= 600_000, f"tope raro: {tope} ms"
        # Y no puede quedar ningún `git fetch` suelto sin vigilancia.
        suelto = re.search(r"^\s*git fetch\b", t, re.M)
        assert suelto is None, "quedó un `git fetch` sin tope de tiempo"

    def test_avisa_el_motivo_en_el_registro(self):
        """Fallar en silencio fue justo lo que costó las horas de atraso."""
        t = _texto(AUTO)
        assert "NO SE PUDO CONSULTAR GITHUB" in t
        assert "3 minutos" in t


class TestElBotDeDobleClic:
    def test_existe_y_conserva_los_finales_de_linea_de_windows(self):
        assert MANUAL.exists(), "falta tools/ACTUALIZAR_PAGINA.cmd"
        crudo = MANUAL.read_bytes()
        assert b"\r\n" in crudo
        assert crudo.count(b"\n") == crudo.count(b"\r\n"), "hay saltos de línea sin CR"

    def test_libera_el_candado_trabado(self):
        t = _texto(MANUAL)
        assert "autodeploy.lock" in t
        assert re.search(r"del .*CANDADO", t), "no suelta el candado trabado"

    def test_tambien_le_pone_tope_y_mordaza_a_git(self):
        t = _texto(MANUAL)
        assert "GIT_TERMINAL_PROMPT=0" in t
        assert "WaitForExit(" in t
        assert re.search(r"^\s*git fetch\b", t, re.M) is None

    def test_reinicia_solo_el_motor_de_produccion(self):
        """El de pruebas (otro puerto) no se toca: ya pasó una vez."""
        t = _texto(MANUAL)
        assert "--port\\s+8080" in t or "--port 8080" in t
        assert "--port 8000" not in t and "--port\\s+8000" not in t

    def test_comprueba_que_la_pagina_volvio_a_responder(self):
        t = _texto(MANUAL)
        assert "/health" in t, "no comprueba que la página conteste"
        # 03-09-2026: la red de seguridad SIGUE, pero ya no arranca uvicorn
        # crudo. Aquel arranque directo dejaba el motor sin SOPORTES_ROOT ni
        # AUTO_PILOT_ENABLED, ocupando el 8080 mientras el vigilante de verdad
        # esperaba parqueado detrás. Ahora entra por el arranque oficial, que
        # prepara el entorno completo — por eso se comprueba la puerta, no la
        # frase de antes.
        assert ":no_subio" in t, "no hay red de seguridad si el motor no vuelve"
        assert "servidor_motor_local.cmd" in t, (
            "la red de seguridad no pasa por el arranque oficial"
        )

    def test_le_dice_al_auditor_lo_que_sigue(self):
        """Sin el Ctrl + F5 el navegador sigue mostrando la pantalla vieja."""
        t = _texto(MANUAL)
        assert "Ctrl + F5" in t
        assert t.rstrip().endswith("pause"), "la ventana se cierra sin que alcance a leer"


class TestLaPantallaDeEstadoDelataElCandado:
    """La falla no se veía: el registro solo repetía «otra pasada sigue
    trabajando» y en la pantalla de estado todo salía bien."""

    def test_avisa_si_el_candado_lleva_mucho_puesto(self):
        t = _texto(ESTADO)
        assert "autodeploy.lock" in t, "la pantalla no mira el candado"
        assert "trabado" in t
        assert "ACTUALIZAR_PAGINA.cmd" in t, "no dice qué hacer para destrabarlo"

    def test_sigue_en_ascii(self):
        """Windows PowerShell lee este archivo como ANSI: con tildes, los
        mensajes salen rotos en pantalla."""
        for n, linea in enumerate(_texto(ESTADO).splitlines(), 1):
            assert all(ord(c) < 128 for c in linea), f"línea {n} tiene tildes"


class TestAlDiaEnDiscoNoEsAlDiaEnMemoria:
    """El bot ya no se despide sin mirar qué código está SIRVIENDO el motor.

    16-09-2026, le pasó a Yesid con el PDF de los oficios de devolución: el
    autodespliegue bajó el código un minuto antes SIN alcanzar a reiniciar el
    motor. Este bot encontró el disco al día y se despedía en el paso [2/5]
    —«YA ESTA AL DIA»— sin llegar nunca al paso [5/5] que reinicia. Resultado:
    disco nuevo, motor viejo en la memoria, y los dos bots diciendo «al día»
    mientras la página servía el código anterior.

    La salida: el motor sabe confesar cuánto lleva corriendo su proceso
    (`/sistema/version` → `proceso_lleva_segundos`), y git sabe hace cuánto se
    movió el código en el disco (el reflog). Si el proceso es más viejo que el
    código, hay que reiniciar aunque el disco esté al día.
    """

    def test_con_el_disco_al_dia_le_pregunta_al_motor_que_esta_corriendo(self):
        t = _texto(MANUAL)
        assert "proceso_lleva_segundos" in t, (
            "el bot volvió a fiarse solo del disco: no le pregunta al motor "
            "qué código está sirviendo"
        )
        assert "reflog" in t, "sin el reflog no sabe hace cuánto se movió el código"

    def test_usa_la_direccion_buena_del_motor(self):
        """La ruta es /sistema/version — /version a secas da 404.

        Con la dirección mala, la pregunta falla siempre y el bot reiniciaría
        el motor en cada corrida sin necesidad.
        """
        t = _texto(MANUAL)
        assert "8080/sistema/version" in t
        assert "8080/version" not in t.replace("8080/sistema/version", "")

    def test_si_el_motor_es_mas_viejo_que_el_codigo_va_derecho_al_reinicio(self):
        t = _texto(MANUAL)
        assert "goto :reiniciar" in t
        # …y la etiqueta vive exactamente sobre el paso que reinicia.
        m = re.search(r"^:reiniciar\s*$\n(.*)", t, re.M)
        assert m and "[5/5] Reiniciando el motor" in m.group(1), (
            "la etiqueta :reiniciar no está sobre el paso [5/5]"
        )

    def test_el_camino_con_cambios_sigue_intacto(self):
        """Cuando SÍ hay algo que bajar, el flujo de siempre: 3 → 4 → 5."""
        t = _texto(MANUAL)
        assert 'if not "%LOCAL%"=="%REMOTO%" goto :hay_cambios' in t
        assert t.index(":hay_cambios") < t.index("[3/5] Cambios que van a entrar")

    def test_el_reinicio_por_codigo_viejo_queda_en_el_registro(self):
        """Un reinicio que nadie pidió tiene que poder explicarse después."""
        assert "motor con codigo viejo en memoria" in _texto(MANUAL)

    def test_la_ruta_del_motor_existe_es_publica_y_dice_lo_que_el_bot_necesita(self):
        """El candado entero cuelga de esta ruta: si cambia, el bot queda ciego."""
        from fastapi.testclient import TestClient

        from app.main import app

        r = TestClient(app).get("/sistema/version")
        assert r.status_code == 200, "/sistema/version dejó de ser pública"
        d = r.json()
        assert "proceso_lleva_segundos" in d
        assert "commit" in d


class TestSinGitHubIgualRevisaElMotor:
    """14-10-2026. Yesid: «LA PAGINA SE ME ESTA CAYENDO A CADA RATO». El motor
    estaba trabado (502 de Cloudflare) y GitHub no contestaba: el bot decía
    «No se pudo consultar GitHub» y se despedía sin mirar el motor. Justo el
    bot que debía revivir la página no hacía nada."""

    RESET = b"git reset --hard origin/motor-glosas\r\n"
    BYTE_DE_RETOMA = 5970  # el del bot que corre hoy en el PC (2b9e4688)

    def _retoma(self, b: bytes) -> int:
        assert b.count(self.RESET) == 1
        return b.index(self.RESET) + len(self.RESET)

    def test_sin_github_va_a_revisar_el_motor(self):
        t = _texto(MANUAL)
        falla = t[t.index("[X] No se pudo consultar GitHub") :]
        assert falla[: falla.index("\n)")].rstrip().endswith("goto :nogit")
        bloque = t[t.index("\n:nogit") : t.index("\n:reiniciar")]
        assert "127.0.0.1:8080/health" in bloque
        assert "goto :final" in bloque  # si atiende, no se toca
        assert 'set "SIN_GITHUB=1"' in bloque  # si no, cae al reinicio

    def test_al_volver_no_dice_que_es_la_version_nueva(self):
        t = _texto(MANUAL)
        arriba = t[t.index("\n:arriba") :]
        assert arriba.index("if defined SIN_GITHUB") < arriba.index(
            "La pagina ya esta con la version nueva"
        )

    def test_la_regla_del_byte(self):
        """Este bot también hace `git reset --hard` mientras corre, y cmd.exe
        sigue leyendo el archivo NUEVO por el byte donde iba el viejo. Todo lo
        nuevo va debajo del reset: lo de arriba mide lo mismo que en el PC."""
        b = MANUAL.read_bytes()
        assert self._retoma(b) == self.BYTE_DE_RETOMA
        assert b[self.BYTE_DE_RETOMA :].startswith(b"if errorlevel 1 (\r\n")
        assert b.index(b"\r\n:nogit\r\n") > self.BYTE_DE_RETOMA

    def test_el_bot_del_pc_retoma_bien_en_el_archivo_nuevo(self):
        import subprocess

        viejo = subprocess.run(
            ["git", "show", "2b9e4688:tools/ACTUALIZAR_PAGINA.cmd"],
            cwd=RAIZ,
            capture_output=True,
            check=False,
        )
        if viejo.returncode != 0:
            pytest.skip("no está el historial de git (2b9e4688) en este equipo")
        crlf = viejo.stdout.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        assert self._retoma(crlf) == self.BYTE_DE_RETOMA
