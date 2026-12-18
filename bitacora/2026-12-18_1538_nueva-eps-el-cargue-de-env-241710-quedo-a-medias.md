### NUEVA EPS: el cargue de ENV-241710 quedó a medias (18-12)

**Lo que pidió Yesid (18-12-2026):** «hicimos un cargue de nueva eps de una radicacion de
facturas necesito mirar para saber si ya quedo si no enviarlas ya mismo».

**Cómo se miró, sin abrir el portal.** El robot que radica en FACTRAMED
(`tools/radicar_nueva_eps.py`) guarda su memoria en `D:\USUARIO CARTERA\Documents\RADICACION
NUEVA EPS\`:
- `ESTADO_RADICACION_NUEVA_EPS.json`, con cada lote y el paso en que quedó;
- el Excel de cada corrida;
- los certificados;
- el registro de cada corrida.

Se le entregó en el chat `REVISAR_CARGUE_NUEVA_EPS.py`. Solo lee esa carpeta y dice, lote por
lote y factura por factura, qué quedó radicado y qué no. Tapa los números largos: documentos y
autorizaciones. Se probó con cuatro carpetas armadas con datos inventados: todo cerrado, un lote
abierto, un corte justo al guardar y un lote cerrado sin certificado. También sin carpeta y sin
memoria. No está en el repositorio, porque es una revisión de una vez.

**Lo que dijo en el PC (18-12-2026, 3:37 p. m.):** el cargue de **ENV-241710** (18 facturas)
**no terminó**.
- **Radicada, 1:** HUS600029, el piloto. Está en el lote 750099, cerrado el 16-12 a la 1:31
  p. m., con su certificado.
- **Sin radicar, 15:** HUS600030, 600033, 600036, 600044, 600049, 600056, 600059, 600064,
  600068, 600075, 600094, 601528, 602048, 602049 y 602051.
  - Están en el **lote 750972**, que se creó en el portal el 16-12 a las 3:53 p. m. El portal
    validó los 15 RIPS «sin error».
  - El robot empezó a subir los 74 soportes y escribió en su registro: «No pude escoger la
    carpeta entera (Locator.set_input_files: Timeout 30000ms exceeded.): escojo los 74
    archivos uno por uno». A las 3:54 p. m. la corrida terminó, sin subir los soportes ni
    cerrar el lote. Para el robot, el lote quedó LOTE_ABIERTO.
- **Retenidas, 2:**
  - HUS600046: la autorización del RIPS no está en el PDE. Sigue en rojo.
  - HUS600053: el tipo de documento. Esa corrida era la versión (5); desde la (6) la lista de
    chequeo del HUS no retiene (NE-20), así que hoy debe salir LISTA.
- La memoria es de la versión (5) del robot, porque esa fue la última radicación. La versión
  vigente es la (9).

**Lo que hace el robot (9) con ese lote** (`correr_portal`):
- en el piloto o el masivo, después de la entrada al portal, primero retoma cada lote abierto
  (`retomar_lote`): sube los soportes, lo cierra y baja el certificado;
- el masivo exige un piloto cerrado hoy (G-31). Por eso el camino es la **opción 2 (PILOTO)**
  con `D:\USUARIO CARTERA\Documents\ENV-241710`: termina el lote 750972 y después hace el
  piloto con la que quede LISTA, que debe ser HUS600053;
- el piloto pregunta S/N antes de «Guardar» y antes de cerrar.

**Lo que no está arreglado.** Cuando la carpeta no entra, el robot sube los 74 archivos en una
sola llamada (`poner_archivos`), con el mismo plazo de 30 s (`page.set_default_timeout(30000)`).
Con el equipo cargado puede volver a pasarse. Es lo de G-74: se arregla si se repite, con el
caso a la vista. *Lo propuso Claude:* que el plazo de los soportes crezca con el número de
archivos.

#### PENDIENTE

- Yesid: correr la opción 2 de `RADICAR_NUEVA_EPS.cmd` con ENV-241710, con la versión (9) y
  los Excel del robot cerrados. Después, volver a correr `REVISAR_CARGUE_NUEVA_EPS.py` y pegar
  la pantalla. Debe decir los lotes 750099 y 750972 cerrados, más el del piloto.
- Si se vuelve a caer al subir los soportes: pegar el registro y arreglar el plazo (G-74).
- HUS600046: corregir la autorización del PDE, o decidir.

#### LO QUE SIGUE

- Con el lote 750972 cerrado, mirar su certificado: 15 facturas.

#### CHANGELOG

- Sin cambios de código en el repositorio.
- Entregado en el chat: `REVISAR_CARGUE_NUEVA_EPS.py`, versión 2026-12-18.1. Solo lee la carpeta
  del robot. Las pruebas están en `nueva_eps_revisar/` de la carpeta temporal de la sesión.
