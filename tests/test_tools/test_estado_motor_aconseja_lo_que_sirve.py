"""La pantalla de estado tiene que aconsejar lo que de verdad arregla.

10-12-2026. Se cayó la página (502) y Yesid corrió `ESTADO_MOTOR.cmd`. Faltaba
la tarea `MotorGlosas_Arranque`, y `MotorGlosas_Backup` corría «solo con sesión
iniciada» y había fallado a las 9:00 a. m. con el código 3221225786. Para las
dos, el tablero decía «Doble clic en tools\\ARRANQUE_AUTOMATICO_MOTOR.cmd», y
eso estaba mal dos veces:

- ese bot exige «Ejecutar como administrador»; con doble clic, `schtasks`
  contesta «Acceso denegado» (regla de CLAUDE.md);
- ese bot crea `MotorGlosas_Arranque` y `MotorGlosas_Autodeploy`, pero no toca
  `MotorGlosas_Backup`: el auditor lo corre y el aviso del backup sigue igual.

El código 3221225786, solo, tampoco le decía nada a nadie.

Y una trampa que el consejo nuevo tenía que esquivar: sin sesión iniciada,
Windows no ve las letras de red ni la de Google Drive. Si la copia va a una de
esas, el bot del backup no encuentra el destino y termina «bien» sin copiar
nada. Por eso el aviso dice a dónde va la copia antes de mandar a cambiarla.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ESTADO = RAIZ / "tools" / "estado_motor.ps1"
ARRANQUE = RAIZ / "tools" / "ARRANQUE_AUTOMATICO_MOTOR.cmd"
MONTAR = RAIZ / "tools" / "MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd"
COPIA = RAIZ / "tools" / "copiar_backup_motor_glosas.cmd"


def _texto(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8", errors="ignore")


def _codigo() -> list[str]:
    """Las líneas del tablero que corren, sin los comentarios."""
    return [ln for ln in _texto(ESTADO).splitlines() if not ln.lstrip().startswith("#")]


def _asignacion(variable: str) -> str:
    for ln in _codigo():
        if re.match(rf"\s*\${variable}\s*=", ln):
            return ln
    raise AssertionError(f"el tablero ya no define ${variable}")


def _consejo_del_backup() -> tuple[str, str]:
    """(nombre de la variable, línea) del consejo que arregla el backup."""
    for ln in _codigo():
        m = re.match(r"\s*\$(\w+)\s*=", ln)
        if m and "schtasks /Change /TN MotorGlosas_Backup" in ln:
            return m.group(1), ln
    raise AssertionError("el tablero no dice cómo arreglar la tarea del backup")


class TestElArranqueAutomaticoSeAconsejaComoAdministrador:
    def test_ningun_aviso_manda_a_doble_clic_en_ese_bot(self):
        malas = [
            ln.strip()[:80]
            for ln in _codigo()
            if "ARRANQUE_AUTOMATICO_MOTOR" in ln and "doble clic" in ln.lower()
        ]
        assert not malas, f"manda a doble clic en un bot que exige administrador: {malas}"

    def test_donde_lo_aconseja_dice_como_administrador_y_con_que_cuenta(self):
        lineas = [ln for ln in _codigo() if "ARRANQUE_AUTOMATICO_MOTOR.cmd" in ln]
        assert lineas, "el tablero ya no dice qué bot crea la tarea de arranque"
        for ln in lineas:
            assert "Ejecutar como administrador" in ln, ln.strip()[:80]
            assert "NO la del administrador" in ln, ln.strip()[:80]

    def test_lo_aconseja_cuando_falta_la_de_arranque_o_la_del_autodespliegue(self):
        """Son las dos que ese bot crea."""
        codigo = "\n".join(_codigo())
        assert '"El motor NO arranca solo al prender el PC. " + $porArranque' in codigo
        i = codigo.index('elseif ($t -eq "MotorGlosas_Autodeploy")')
        assert "$porArranque" in codigo[i : i + 200]

    def test_la_premisa_ese_bot_exige_administrador(self):
        """Si algún día deja de exigirlo, este consejo hay que revisarlo."""
        t = _texto(ARRANQUE)
        assert "net session" in t
        assert "Ejecutar como administrador" in t


class TestElBackupTieneSuPropioConsejo:
    def test_no_manda_al_bot_que_no_lo_crea(self):
        _, consejo = _consejo_del_backup()
        assert "ARRANQUE_AUTOMATICO_MOTOR" not in consejo

    def test_le_pone_la_cuenta_del_motor_y_pide_la_clave(self):
        _, consejo = _consejo_del_backup()
        assert "/RU" in consejo and "$cuentaMotor" in consejo
        assert "/RP *" in consejo, "sin /RP la tarea sigue «solo con sesión»"
        assert "como administrador" in consejo
        assert "NO la del administrador" in consejo

    def test_la_cuenta_sale_de_la_tarea_del_autodespliegue_no_se_inventa(self):
        cuenta = _asignacion("cuentaMotor")
        assert 'Get-ScheduledTask -TaskName "MotorGlosas_Autodeploy"' in cuenta
        assert ".Principal.UserId" in cuenta

    def test_ese_consejo_es_el_que_sale_para_el_backup(self):
        variable, _ = _consejo_del_backup()
        assert any('"MotorGlosas_Backup"' in ln and f"${variable}" in ln for ln in _codigo()), (
            "el consejo del backup existe pero no se usa para el backup"
        )

    def test_dice_a_donde_va_la_copia_antes_de_mandar_a_cambiarla(self):
        """Sin sesión, una letra de red o la de Google Drive no existen."""
        _, consejo = _consejo_del_backup()
        assert "$destinoBackup" in consejo
        assert "Y:" in consejo and "Google Drive" in consejo
        destino = _asignacion("destinoBackup")
        assert "destino_backup.txt" in destino and "Get-Content" in destino

    def test_la_premisa_el_arranque_automatico_no_toca_el_backup(self):
        t = _texto(ARRANQUE)
        assert 'set "TAREA=MotorGlosas_Arranque"' in t
        assert re.search(r'schtasks /Create /F /TN "%TAREA%"', t)
        assert re.search(r'schtasks /Create /F /TN "MotorGlosas_Autodeploy"', t)
        assert not re.search(r"schtasks /(Create|Change)[^\n]*MotorGlosas_Backup", t)

    def test_la_premisa_el_backup_se_crea_sin_cuenta(self):
        """Por eso queda «solo con sesión». Si un día se crea con cuenta, este
        consejo sobra."""
        t = _texto(MONTAR)
        i = t.index('schtasks /Create /F /TN "MotorGlosas_Backup"')
        orden = t[i : t.index(">nul", i)]
        assert "/RU" not in orden

    def test_la_premisa_sin_destino_el_backup_termina_bien_sin_copiar(self):
        """Es lo que vuelve peligrosa una letra de red: no hay error que ver."""
        t = _texto(COPIA)
        i = t.index("no se pudo acceder al destino")
        assert "exit /b 0" in t[i : i + 200]


class TestElCodigoDeLaVentanaCerrada:
    def test_3221225786_se_explica(self):
        codigo = "\n".join(_codigo())
        i = codigo.index("3221225786")
        assert "se cerro su ventana" in codigo[i : i + 200]
        assert "Ctrl+C" in codigo[i : i + 200]


class TestSigueSiendoSoloUnTablero:
    def test_schtasks_solo_aparece_dentro_de_un_consejo(self):
        """El tablero solo mira: la orden la corre el auditor, si quiere."""
        corre = [ln.strip()[:80] for ln in _codigo() if re.match(r"\s*(&\s*)?schtasks\b", ln)]
        assert not corre, f"el tablero corre schtasks: {corre}"
