### Los GI de Yesid al control y a las carpetas del servidor: noviembre y diciembre (17-12)

**Fecha:** 17-12-2026.

**Lo que pidió Yesid.** Subió los controles del servidor `11_NOVIEMBRE.xlsx` y
`12_DICIEMBRE.xlsx` y pidió «gestionar y subir mi trabajo pendiente el de YESID solamente
el mio que me ayudes a colocar los GI-GR que me hagan falta en las carpetas y en los
exceles». La información está en Descargas y en Documentos de su PC. El destino son los dos
controles y las carpetas `11. NOVIEMBRE` y `12. DICIEMBRE` de `RESPUESTA GLOSAS
(GI-GR-DEV)` en el servidor. Esta vez pidió dejarlo en el servidor, no en una copia: quedó
en OT-10, con sus palabras.

**Lo que se encontró en los dos controles** (comprobado en los archivos que subió):
- **Noviembre, hoja INICIAL:** 895 filas a nombre de YESID PEREZ, ninguna con GI. La copia
  llena del 09-12 (881 facturas) nunca se pasó al control del servidor.
- RATIFICADA y DEVOLUCIONES de noviembre no tienen filas suyas.
- **Diciembre:** ninguna fila suya en ninguna hoja. Ahí no hay nada que llenar.
- Las 895: 808 de COOSALUD (entrega del 11-11), 58 del Dispensario (11-11), 14 del 17-11,
  2 del 24-11 y 13 del 30-11.
- La lista de COOSALUD y la del Dispensario cuadran con la bitácora: 808, y 56 por
  $ 8.679.242.
- El control de noviembre trae un vínculo a `D:\USUARIO CARTERA\Downloads\TRAMITE 16
  DIC.xlsx`, en dos fórmulas de RATIFICADA (P74 y P75). No es de sus filas y no se toca.

**Lo que se entregó: `MIS_GI_PENDIENTES.py`** (versión 2026-12-17.1). Va en el chat y no en
el repositorio, porque trae las facturas reales. Se guarda en Descargas y se corre con el
Python del motor, con la sesión normal, sin administrador. El ensayo no escribe nada en el
servidor.

Qué mira, solo leyendo:
- los dos controles del servidor (por Z: o por el nombre de red largo, G-73);
- lo que consta en la bitácora, GI por GI y con su fuente;
- la base del motor (`glosas.db`), en solo lectura y sin leer el paciente;
- Documentos y Descargas: las carpetas GI-33, los pantallazos de VCO y del SIMED, la copia
  del 09-12 y su registro «GI - GR - DEV»;
- las carpetas de noviembre y diciembre del servidor.

Qué deja: `Documentos\MIS GI PENDIENTES <fecha>\`, con «PLAN MIS GI.xlsx» (hojas LEAME,
CELDAS, CARPETAS, MOTOR, EN EL PC, SU REGISTRO y CONTROLES), el registro de la corrida y
«PARA SUBIR AL CHAT.zip».

Qué hace con `--aplicar` (primero con `--piloto`, que es una factura y una carpeta):
- **En el control.** Guarda una copia en RESPALDO y escribe solo las celdas vacías de sus
  filas: el GI, la fecha y el medio. Lo escribe directo en la hoja, sin rehacer el libro,
  y compara el libro entero antes de reemplazar el del servidor. No lo toca si alguien lo
  tiene abierto, si cambió mientras tanto, si es un libro compartido o si la hoja está
  protegida.
- **En las carpetas.** Copia las que faltan a `<mes>\<entidad>\[subcarpeta]\<GI>`, solo
  agregando, y al final vuelve a leer cada archivo. Antes mira si el GI ya está en ese mes.
  No sube:
  - una carpeta con un Word con datos entre corchetes;
  - una carpeta que trae facturas de otro GI;
  - cuando hay copias distintas en el PC, hasta que Yesid escoja (G-13).

Las reglas de cada factura:
- el GI se escribe si lo dicen la bitácora, «Marcar radicada» del motor o la copia del
  09-12. Si lo dicen solo una carpeta o su registro, queda POR CONFIRMAR;
- si dos fuentes dan GI distintos, NO CUADRA y no se escribe;
- la fecha y el medio, solo con constancia (DS-21, G-48). La fecha se toma, en este orden,
  de la bitácora, del motor, del pantallazo, de la copia del 09-12 o de su registro;
- quedan EN DUDA la HUS0000582761 y la HUS0000583503. El 09-12 Yesid las puso en el
  GI-33-5796; después, a la 583503 se le dio el GI-33-5881 el 16-12, y la 582761 no se había
  radicado el 17-12;
- la HUS0000585876 (FOMAG) sale NO CUADRA mientras el motor la tenga con el GI-33-5881. El
  plan da el comando de `tools/corregir_el_gi.py` de la nota de las 08:46.

**Cómo se probó** (aquí, con un PC y un servidor armados a propósito y los dos controles
reales que subió):
- el ensayo no toca nada;
- el piloto cambió 3 celdas de una fila y una carpeta;
- la corrida completa cambió 2.635 celdas, todas de YESID PEREZ, en T, U o V y antes vacías;
- la segunda corrida no cambió nada: el archivo quedó con la misma huella;
- LibreOffice abre el libro y lee la fecha como fecha;
- con la hoja protegida o con un libro compartido no escribe;
- con el aviso «~$» de Excel dice quién lo tiene abierto y no escribe;
- una copia del 09-12 que contradice un GI sale NO CUADRA.

**Sin comprobar con el caso real:** el PC real, el servidor real y Windows (las rutas largas
`\\?\`, el reemplazo del archivo con otros usuarios en la red). Eso lo dice el ensayo en el
PC.

#### PENDIENTE

- Que Yesid corra el ensayo y suba «PARA SUBIR AL CHAT.zip». Con eso se revisa el plan antes
  del piloto: las carpetas de cada entidad en el servidor, las facturas SIN GI y las POR
  CONFIRMAR.
- Que diga qué pasó con el GI-33-5796-2026: si se usó en la 582761 y
  la 583503, o si quedó sin usar desde que la 583503 salió con el GI-33-5881.
- La corrección del GI de la HUS0000585876 en el motor (5881 → 5883), con
  `tools/corregir_el_gi.py`, antes de subir las carpetas 5881 y 5883.
- Las que siguen sin GI en el control, según la bitácora: SURA 574652, las dos parciales del
  Dispensario (574667 y 574679) y ocho de las del 30-11: FAMISANAR 585335, 578311 y 580254,
  CAPRESOCA 580908, SANITAS 585496, MUTUAL SER 572027 y SALUD MIA 586304 y 586319. Si el
  motor o su registro traen el GI, el ensayo lo dice.
- La carpeta del GI-33-5678 sigue esperando el nombre y el cargo de quien firma (11-11).

#### LO QUE SIGUE

1. El ensayo en el PC y la revisión del plan en el chat.
2. El piloto y la corrida completa.
3. Si el trabajo se repite el mes que viene, volver el programa un bot del repositorio, con
   sus pruebas. Lo que trae de la bitácora (CONOCIDO) iría a un archivo aparte del PC.

#### CHANGELOG

- Sin cambios de código en el repositorio.
- `docs/DECISIONES_DEL_AUDITOR.md`: en OT-10, la nota del 17-12 con las palabras de Yesid
  (los GI van directo al control del servidor) y lo que aplicó Claude, marcado como suyo.
- Entregable en el chat: `MIS_GI_PENDIENTES.py`. La copia de trabajo y el ensayo están en
  la carpeta temporal de esta sesión (`gigr_scripts/`, `gigr_prueba/`).
