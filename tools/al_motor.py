"""al_motor.py — Un robot del PC le habla al motor con la llave del agente (03-12-2026).

Lo usan los robots que corren desde la página del motor, por la cola del agente del PC
(`tools/agente_bots_hus.py`): el agente les pasa la dirección del motor y su llave
(MOTOR_URL y AGENTE_LOTES_TOKEN, `agente_bots_hus._entorno`). Así un robot baja del motor
lo que necesita (la lista de facturas de un paquete, el Excel del GI) y le sube lo que
armó (la base de DGH, el control del GI), sin pasar por el chat ni por una carpeta
compartida. Desde la consola no hay ni dirección ni llave, y el robot lo dice.

Se presenta como navegador: Cloudflare corta con 403 a «Python-urllib» (el agente del PC
lo aprendió el 07-10-2026).

Lo usan `filtrar_base_dgh.py --proceso` (la base de DGH del paquete de COOSALUD),
`armar_gi_notificacion.py --proceso` (el GI del paquete, CO-31) y
`paquete_coosalud_al_pc.py` (el paquete entero en Documentos, CO-02).
"""

from __future__ import annotations

import os
import urllib.request
import uuid
from pathlib import Path

UA_ROBOT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RobotHUS/1"


class SinMotor(RuntimeError):
    """El robot no corre desde la página del motor: no tiene dirección ni llave."""


def motor_y_llave() -> tuple[str, str]:
    """La dirección del motor y la llave del agente: se las da el agente del PC."""
    url = (os.environ.get("MOTOR_URL") or os.environ.get("MOTOR_GLOSAS_URL") or "").rstrip("/")
    return url, (os.environ.get("AGENTE_LOTES_TOKEN") or "").strip()


def pedir(ruta: str, datos: bytes | None = None, tipo: str = "", timeout: int = 300) -> bytes:
    """GET (o POST con `datos`) a una ruta del motor, con la llave del agente."""
    url, llave = motor_y_llave()
    if not url or not llave:
        raise SinMotor(
            "con --proceso el robot corre desde la página del motor (el agente del PC le da "
            "la dirección y la llave)"
        )
    cabeceras = {"X-Agente-Token": llave, "User-Agent": UA_ROBOT}
    if tipo:
        cabeceras["Content-Type"] = tipo
    peticion = urllib.request.Request(
        url + ruta, data=datos, method="POST" if datos is not None else "GET", headers=cabeceras
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as r:
        return r.read()


def subir(ruta: str, archivos: dict[str, Path], campos: dict[str, str] | None = None) -> bytes:
    """POST de un formulario con archivos (multipart) a una ruta del motor."""
    frontera = uuid.uuid4().hex
    partes: list[bytes] = []
    for nombre, valor in (campos or {}).items():
        partes.append(
            (
                f'--{frontera}\r\nContent-Disposition: form-data; name="{nombre}"\r\n\r\n'
                f"{valor}\r\n"
            ).encode("utf-8")
        )
    for nombre, ruta_archivo in archivos.items():
        partes.append(
            (
                f'--{frontera}\r\nContent-Disposition: form-data; name="{nombre}"; '
                f'filename="{ruta_archivo.name}"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n"
            ).encode("utf-8")
            + ruta_archivo.read_bytes()
            + b"\r\n"
        )
    partes.append(f"--{frontera}--\r\n".encode("utf-8"))
    return pedir(ruta, b"".join(partes), f"multipart/form-data; boundary={frontera}")
