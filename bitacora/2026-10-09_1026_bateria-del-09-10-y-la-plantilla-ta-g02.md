### Batería del 09-10: de 16 a 9 NO LISTO, y la plantilla TA-G02 (09-10)

**La batería con el código del PR #936** (`BATERIA_IA_20261009_b2.xlsx`, que mandó
Yesid; 78 escritos, 24 minutos):

| | 08-10 (55f35501) | 09-10 (#936) |
|---|---|---|
| NO LISTO | 16 | **9** |
| De diseño (N26, sin entidad) | 3 | 3 |
| NO LISTO reales | 13 | **6** |
| Escritos con citas graves | 5 | **1** |

- Desaparecieron los NO LISTO de N02 (falso «no contesta»), N23-3 (falso
  hallazgo grave), N19-3 (hecho clínico sin soporte) y las citas graves de
  N08, N12 y N19.
- Segundo intento: se pidió en 40 de 78 análisis; 126 llamadas a la IA.
- **«Código del motor: no se pudo saber».** Lo que pasó en la batería se lee
  en las listas del segundo intento (traen `tarifa_sin_cifra`), y eso dice
  que corrió el código del #936. Pero el sello salió vacío: git no respondió
  en la sesión del PC.

**Los 6 NO LISTO reales:**
- **5 de tarifa (N16, N17 y N25 ×3): todos copian al pie de la letra la
  plantilla TA-G02 del banco HUS** («APLICACIÓN ESQUEMA SOAT VIGENTE»).
  - La plantilla afirma «EL VALOR LIQUIDADO COINCIDE CON LA TARIFA SOAT
    PLENO» sin una sola cifra, y el freno de la tarifa la bloquea.
  - El segundo intento le pedía a la IA quitar la afirmación, y el prompt le
    ordenaba copiar la plantilla del banco tal cual: ganaba la plantilla.
  - Pasaba con contratos vencidos: NUEVA EPS (31-03-2026) y COMPENSAR
    (03-04-2026). Con contrato vigente, la regla del 30-09 ya no servía la
    plantilla.
- **N24-3: una cita grave en la sección de la segunda causal**, que la
  escribe otra llamada y no pasa por el segundo intento. Ya estaba anotado.

**Decisión de Yesid (09-10): «No servir esa plantilla».**
- Es la misma regla del 30-09 —no se sirve la plantilla que el propio freno
  bloquearía—, ahora con el freno de la tarifa sin cifras.
- Aplica a 4 plantillas que ese freno bloquea tal como están: TA-G02, G09,
  G10 y G11.
- Solo cuando el párrafo de tarifa que el motor pega no trae su propia
  cuenta. **El texto del banco no se toca.**
- **Comprobado en pruebas:**
  - sin la cuenta, la TA-G02 no se sirve; con la cuenta, sí;
  - ninguna plantilla servida queda bloqueada por el freno;
  - el motor le dice al selector si tiene la cuenta.
  Las que prueban el cambio fallan con el código de antes.
- **Lo que no se puede comprobar sin la IA de verdad:** si sin la plantilla
  la IA escribe la defensa de tarifa sin afirmar la coincidencia. Lo dirá la
  próxima batería.

**El sello del código:**
- Si git no responde, el commit se lee de los archivos de `.git`, y el Excel
  dice qué contestó git (por ejemplo, «dubious ownership»).
- La batería y la medición sin IA sellan igual; una prueba lo vigila.

**El inventario del share salió vacío** (0 archivos). El comando silenciaba
los errores. Se le pasó a Yesid uno de diagnóstico que dice:
- si la ruta `\\Prime` y la unidad `Z:` se ven;
- con qué cuenta corre la sesión;
- qué contesta git.

**Fallas que el motor no frenó (calidad, no NO LISTO) — para la siguiente
ronda:**
- **N01 y N02:** el escrito usa la plantilla genérica de cobertura y no nombra
  el producto (la cánula o la dextrosa).
- **N15:** no dice junto al «30» que ese artículo no existe. En la vuelta 3
  sí lo dice, pero lejos del número: puede ser el chequeo, que es estricto.
- **N19:** defiende el 100 % de una estancia donde la diferencia de días la
  decide el auditor.

**Control local VERDE** (17.317 pruebas).
- Se puso ROJO una vez: el precedente de ejemplo de la prueba del relleno por
  similitud decía «el valor facturado corresponde a la tarifa pactada» sin
  cifra, y la regla nueva ya no lo sirve. Se cambió el texto del ejemplo; la
  prueba sigue cuidando el relleno.

#### PENDIENTE

- **El diagnóstico del share ya volvió (09-10, tarde):**
  - La ventana corrió con la cuenta `esehus\cpimiento`. Según la bitácora
    del 21-08 y del 24-08, la cuenta del día a día del motor, la que entra
    al servidor, es `cartera`.
  - Con esa cuenta no se ve ni `\\Prime\servidor_cartera_glosas\…\0-INFORMACION
    COORDINACION` ni `Z:`. El inventario de 0 archivos muy probablemente
    corrió también con esa cuenta (sin comprobar).
  - Ojo: `Test-Path` y `Get-ChildItem` de PowerShell 5.1 dicen «no existe»
    también cuando el servidor no responde o la clave no sirve. Esa salida no
    dice cuál de las dos es.
  - En esa ventana git no existe. Muy probablemente por eso la batería dijo
    «Código del motor: no se pudo saber». Desde el #938 el sello lee el
    commit de la carpeta `.git` sin git; hay una prueba para el caso «git no
    instalado».
- **Yesid:** correr el inventario nuevo (chat del 09-10, tarde) con la cuenta
  con la que abre `Z:` todos los días, en sesión normal. Ese comando dice
  nivel por nivel hasta dónde llega y con qué código de Windows se cae, y
  cuenta los errores en vez de callarlos.
- **Yesid:** correr la batería cuando baje este cambio y mandar el Excel.
- N24: la sección de la segunda causal no pasa por el segundo intento.
- Lo de la bitácora de las 09:04 que sigue abierto:
  - la fila del 890302 en TARIFAS_HUS.xlsx;
  - el homologador de CUPS (55 de 108 descripciones distintas de la tabla
    oficial);
  - la malla de contratos con contratos vencidos.

#### LO QUE SIGUE

- Con el Excel nuevo: ver si quedan NO LISTO de tarifa.
- N01, N02, N15 y N19: las fallas que el motor no frena.

#### CHANGELOG

- `app/services/few_shot_gold.py`: `obtener_ejemplos_gold(…,
  el_motor_pone_la_cuenta=…)` y `_bloqueada_por_la_tarifa_sin_cifras` dentro
  de `_no_sirve_para_este_caso`.
- `app/services/glosa_service.py`: antes de escoger las plantillas, se prevé
  si el párrafo de tarifa del motor trae su cuenta
  (`_parrafo_de_tarifa_del_motor` + `_trae_una_cuenta`).
- `tools/probar_ia.py` y `tools/medir_bateria_sin_ia.py`:
  `_commit_de_la_carpeta_git`; el sello dice qué contestó git.
- Pruebas:
  - `tests/test_services/test_la_plantilla_que_el_freno_bloquearia.py`
    (nueva);
  - 3 nuevas en `tests/test_tools/test_probar_ia.py`.
