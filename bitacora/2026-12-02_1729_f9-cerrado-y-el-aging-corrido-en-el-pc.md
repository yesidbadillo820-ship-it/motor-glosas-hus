### F9 cerrado y el aging corrido en el PC (02-12)

**02-12-2026.** Yesid fusionó el #1394 (el paquete F7 a F10) a las 5:16 p. m. Desplegó con
`autodeploy_motor_local.cmd YA` y corrió el aging en el PC.

**El aging, con datos reales** (`tools\AGING_POR_PAGADOR.cmd`, corte al 02-12):
- Salieron 7.603 glosas y $19.681.480.006 objetados. Las 15 entidades con más plata,
  más «Las demás» (49 entidades), suman exacto el total.
- En la tabla de etapas por tramo, las celdas suman $1 menos que el total. No falta
  plata: cada celda se redondea al peso en pantalla. El CSV lleva los centavos.
- Por etapa:
  - sin contestar: $4.654.336.205 (1.239 glosas); ninguna lleva más de 90 días;
  - contestada, esperando a la entidad: $13.835.865.749 (6.153 glosas), el 70 %;
    1.832 llevan más de 90 días ($739.307.098);
  - con decisión de la entidad o cerrada: $1.191.278.051 (211 glosas).
- COOSALUD es el 67 % de la plata: $13.231.313.751.
- **Lo que no cuadra:** dos entidades salen partidas en dos nombres. Una es ADRES, con
  guion y sin guion. La otra es, muy probablemente, el Dispensario: «DISPENSARIO MEDICO»
  y «DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA». Quedó como P-299,
  con la propuesta de Claude. No se juntaron solas, porque cambia la comparación contra
  la línea base congelada.
- Con esto, F10 quedó hecho en `PROYECTO.md`. El plan pide «sin fecha» cuando no hay
  fecha de pago. P-296 sigue abierta, para el promedio de días hasta el pago.

**F9: las dos corridas en el mismo commit.** Fue el `842587da4`, el del #1394:
- **A, el gate de siempre** (`bash scripts/verificar.sh`): VERDE. Pasaron 36.326
  pruebas, 59 se saltaron, el juego dorado dio 347 de 347, y la batería tardó 929 s
  (15:28).
- **B, la misma batería con `--dist worksteal`**: el mismo resultado en 877 s (14:37), 52
  s menos. Con ese reparto, un trabajador que termina le quita pruebas al que va
  atrasado.
- **Lo que esto prueba:**
  - Es una sola comparación. Dos corridas iguales pueden diferir unos 30 s (963 s y
    929 s, con el reparto de siempre), así que la mejora es real pero chica.
  - Más trabajadores no caben: cada uno usa cerca de 1,6 GB, y con 8 se acabó la memoria
    del contenedor antes de terminar.
  - Con 4 trabajadores, el procesador va en promedio al 68 %.
- **Corregido:** la bitácora del paquete y el tablero decían «con 8 trabajadores no
  baja». Eso no quedó comprobado, porque esa corrida se cortó por la memoria. Ahora dicen
  «no se pudo medir».
- `scripts/verificar.sh` usa desde ahora `--dist worksteal`. `tools/VERIFICAR.cmd` (el
  del PC) sigue igual: allá no se midió, y un pytest-xdist más viejo que la versión 3.2 no
  conoce ese reparto.

#### PENDIENTE
- P-299: si los informes juntan las entidades que salen con dos nombres.
- P-296: qué cuenta como pendiente de pago, y de dónde sale la fecha de pago.
- **En el PC, de la tanda del #1394:**
  - abrir una ficha con VENCE del libro, y ver que «vence» y los días cuadren;
  - analizar una glosa sin el paciente en los soportes, y ver el nombre de la ficha en la
    cabecera.
- Esta rama no lleva PR (PU-33): va con el próximo paquete.

#### LO QUE SIGUE
- Las respuestas de Yesid a P-296, P-297, P-298 y P-299.
- El 09-12, cerrar la semana del quality gate (P-295).

#### CHANGELOG
- `scripts/verificar.sh`: la batería con `--dist worksteal`, y la nota de cuánto tarda con
  las dos corridas.
- `CLAUDE.md`: «unos 15 minutos» con 4 núcleos.
- `PROYECTO.md`: F9 y F10 marcados hechos, con lo medido y lo corrido en el PC.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-299.
- `bitacora/2026-12-02_1617_…`: corregido lo de «con 8 trabajadores no baja».
