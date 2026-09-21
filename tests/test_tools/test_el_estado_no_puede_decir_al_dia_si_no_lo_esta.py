"""El diagnóstico decía «al día» mientras el motor contestaba con código viejo.

16-09-2026. La página se cayó (502 de Cloudflare) y el auditor corrió
`ESTADO_MOTOR.cmd`. Todo salió en verde, incluido esto:

    EL CODIGO QUE ESTA CORRIENDO
      [OK] version 179c73b7 - al dia con lo ultimo que se consulto

Pero los números decían otra cosa:

    el proceso que atiende el 8080 arrancó   12:16 p. m.
    el último commit de la carpeta es de     14:12 p. m.

Estaba sirviendo código de **dos horas antes** del último cambio.

POR QUÉ. Todo el bloque de versión miraba LA CARPETA: comparaba el HEAD local
contra `origin/motor-glosas`. Pero el motor lee el código UNA sola vez, cuando
arranca, y se queda con él: el autodespliegue puede bajar diez versiones y ese
proceso sigue contestando con la que cargó.

Y la causa casi nunca es una falla. El autodespliegue **aplaza el reinicio
mientras haya gente trabajando**, hasta una hora (`data/deploy_aplazado.txt`).
Eso está bien pensado —no se le tumba la página a nadie a mitad de un análisis—
pero no se veía por ningún lado, y el diagnóstico decía «al día».

LO QUE COSTÓ. Es la causa de que salieran dictámenes con defectos ya corregidos:
el 15-09 se arregló «COOSALUD BAJO» y al día siguiente seguía apareciendo en el
cargue. Y de que yo le dijera al auditor que su PC estaba desactualizado cuando
no lo estaba — el PC sí tenía el código; el motor vivo, no.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ESTADO = (RAIZ / "tools" / "estado_motor.ps1").read_text(encoding="utf-8", errors="ignore")
AUTO = (RAIZ / "tools" / "autodeploy_motor_local.cmd").read_text(encoding="utf-8", errors="ignore")


class TestElEstadoMiraElProcesoNoSoloLaCarpeta:
    def test_lee_la_hora_a_la_que_arranco_el_motor_de_la_pagina(self):
        assert "StartTime" in ESTADO
        assert "LocalPort 8080" in ESTADO

    def test_lee_la_fecha_del_ultimo_commit(self):
        assert "git log -1 --format=%cI" in ESTADO

    def test_compara_las_dos(self):
        assert "$arranque -lt $commit" in ESTADO

    def test_dice_de_cuantas_horas_es_el_atraso(self):
        assert "TotalHours" in ESTADO

    def test_y_lo_dice_en_castellano_claro(self):
        assert "esta contestando con codigo de" in ESTADO
        assert "los arreglos nuevos NO estan puestos" in ESTADO

    def test_cuando_si_esta_al_dia_tambien_lo_dice(self):
        assert "ya tiene el codigo de" in ESTADO


class TestExplicaLaCausaMasComun:
    """Aplazar por gente trabajando no es una falla, pero hay que verlo."""

    def test_mira_el_archivo_de_aplazamiento(self):
        assert "deploy_aplazado.txt" in ESTADO

    def test_ese_archivo_es_el_que_usa_el_autodespliegue(self):
        assert "deploy_aplazado.txt" in AUTO

    def test_dice_desde_cuando_esta_aplazado(self):
        assert "habia gente trabajando (desde" in ESTADO


class TestLeDiceAlAuditorQueHacer:
    def test_le_da_la_orden_para_aplicarlo_ya(self):
        assert "autodeploy_motor_local.cmd YA" in ESTADO

    def test_esa_orden_existe_de_verdad_en_el_autodespliegue(self):
        """Una instrucción que no funciona es peor que ninguna."""
        assert 'if /i "%~1"=="YA" set "FORZADO=1"' in AUTO

    def test_no_le_propone_cerrar_procesos_a_mano(self):
        """El tablero SOLO mira: si ademas tocara cosas, nadie lo correria.

        La primera version de este aviso le decia al auditor «Stop-Process -Id
        ... -Force». Funciona, pero rompe la regla del bot —que ya estaba
        protegida por una prueba del 04-08— y deja al auditor tumbando procesos
        a mano en vez de usar el bot que hace el reinicio completo y ordenado.
        """
        assert "Stop-Process" not in ESTADO
        assert "taskkill" not in ESTADO

    def test_avisa_que_la_pagina_parpadea(self):
        """Para que nadie se asuste con el 502 de unos segundos."""
        assert "parpadea" in ESTADO


class TestNoSeRompioLoQueYaHabia:
    def test_sigue_comparando_la_carpeta_contra_lo_publicado(self):
        assert "origin/motor-glosas" in ESTADO
        assert "falta aplicar codigo nuevo" in ESTADO

    def test_sigue_avisando_si_git_no_responde(self):
        assert "git no responde en esta carpeta" in ESTADO

    def test_todo_va_dentro_de_un_try_para_no_tumbar_el_diagnostico(self):
        """Si no se puede leer el proceso, el resto del estado igual sale."""
        bloque = ESTADO[ESTADO.index("Y lo que de verdad importa") :]
        assert "ErrorAction Stop" in bloque
        assert "} catch {" in bloque
