### El recorrido paso a paso de la semana que viene: dónde está cada paso (13-11)

**Lo que pidió Yesid el 13-11-2026 (2:55 p. m.):** «sigue y corrige todos los pendientes
que desde la otra semana nos vamos a poner paso a paso: llega la factura - alistamos
soportes - radicamos ante la entidad - la entidad glosa o devuelve - hacemos la
respuesta para enviar a la entidad - radicamos eso respuesta junto con los soportes
pertinentes - alistamos la carpeta GI que contenga y la dejamos en la ruta
correspondiente - si llega de nuevo se arma la respuesta de ratificacion - se arma la
carpeta de GR y se deja en su respuectiva ruta - si llega el correo de conciliacion
colocar la fecha con su link y todo - armar la hoja de trabajo para trabajar la mesa
de conciliacion - la del boton de preauditoria y glosas adres como lo sacan en vivo
entonces ese trabajo si se que esta perfecto».

Pre-auditoría y Glosas ADRES quedan por fuera, como él dijo.

| # | Paso | Dónde se hace en el motor | Cómo está | Lo que queda abierto |
|---|---|---|---|---|
| 1 | Llega la factura | «Radicar facturas nuevas», paso 1 (el informe de Y: con net22) | Probado en la prueba y error, con 8 arreglos | — |
| 2 | Alistamos soportes | «Radicar facturas nuevas», paso 2: «Armar paquete» (Y: + ZIP de net22) | Probado en la prueba y error | — |
| 3 | Radicamos ante la entidad | «Radicar facturas nuevas», paso 3; robots de COOSALUD, SIMED y MUTUAL | Probado; los robots, siempre con piloto | — |
| 4 | La entidad glosa o devuelve | «Subir Excel» (recepción del DGH y Libro de Cartera), Buzón y Bandeja | Probado; el 13-11, la fila real en los avisos | P-112 |
| 5 | Hacemos la respuesta | «Analizar glosa» | Probado a fondo, del 10 al 13-11 | P-207, P-210.2 y P-114; confirmar PN-38 |
| 6 | Radicamos la respuesta con sus soportes | «Objeciones DGH», «Radicar respuestas a glosas» (robots) y «Salud Total» | Probado | P-111; MUTUAL: 513550 y 562049 |
| 7 | Carpeta GI en su ruta | Bot «Carpeta del GI o del GR, a su ruta de Z:» (13-11) | Probado con carpetas armadas; falta un caso real | El primer uso, con «Ensayo» y piloto |
| 8 | Respuesta de ratificación | «Analizar glosa», con el texto de ratificada | Visto en las pruebas de «Analizar» | — |
| 9 | Carpeta GR en su ruta | El mismo bot, con el GR | Igual que el 7 | Igual que el 7 |
| 10 | Correo de conciliación: fecha y link | «Conciliaciones»: la agenda guarda fecha, hora y enlace de la reunión | Probado | Se llena a mano desde el correo |
| 11 | Hoja de trabajo de la mesa | «Conciliaciones»: mesa, hoja de trabajo y acta | Probado | P-113 y P-110 |

**Lo que había para los pasos 7 y 9** (antes del bot, que se armó el mismo 13-11 a
pedido de Yesid: nota `2026-11-13_1518_…`).
- `tools/armar_gi_notificacion.py` pone el GI en el consolidado del mes y arma la
  carpeta con los pantallazos, pero solo para Dispensario y COOSALUD, solo GI (no GR)
  y sin dejarla en Z:.
- Los programas del 11-11 que armaron la carpeta del GI-33-5679 de MUTUAL y la
  copiaron a Z: (`armar_gi_5679.py` y `dejar_gi_noviembre_v3.py`) quedaron en ese
  chat: no están en el repositorio.

**Lo que el registro ya dice de esas carpetas (OT-10)**, para no volver a preguntarlo:
- la ruta es `Z:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\0.
  GESTION ENTIDADES\2. TRAMITE DE GLOSAS\2026\RESPUESTA GLOSAS (GI-GR-DEV)\<mes>\<entidad>`
  (Yesid, 11-11);
- la carpeta lleva los SOPORTES (el trámite de objeción del DGH, un PDF por factura,
  con el nombre corto, `HUS552338.pdf`) y el GI o el GR en Word con el membrete;
- en Z: solo se agrega: no se reemplaza ni se borra;
- el control del mes se llena en una copia: columna T de INICIAL y L de RATIFICADA,
  solo sus facturas, sin pisar una celda que ya trae algo.

#### PENDIENTE

- El bot de las carpetas GI y GR (Yesid escogió «Ya, antes del lunes», PN-40): su
  primer uso real, con «Ensayo» y piloto, el día del paso 7.
- Las preguntas abiertas que tocan el recorrido: P-112 (paso 4); P-207, P-210.2 y
  P-114 (paso 5); P-111 (paso 6); P-113 y P-110 (paso 11). Y confirmar PN-37 y PN-38.

#### LO QUE SIGUE

- El recorrido paso a paso, desde la semana del 16-11, con casos reales.

#### CHANGELOG

- Sin cambios de código: es el mapa del recorrido.
