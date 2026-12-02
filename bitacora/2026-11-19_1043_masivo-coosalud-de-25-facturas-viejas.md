### COOSALUD: el MASIVO de trámite de 25 facturas viejas (19-11)

Yesid mandó 25 facturas, de la HUS0000347898 a la HUS0000407030, y pidió:
«necesito identificar estas facturas y sacar el masivo para subir al ing para
el cargue de tramite».

**Primero, lo que había en el registro.** Solo 4 salían en la bitácora, del
paquete de COOSALUD del 22-09 (BITACORA.md, 30-09):
- HUS0000347898 y HUS0000355572: cargadas a mano en DGH el 24-09 (193206 y
  193207), y fuera del MASIVO del 22-09;
- HUS0000385734: en el MASIVO del 22-09 iba con la objeción anulada 193050;
  la vigente es la 193208;
- HUS0000388436: del mismo 193050, que seguía vigente, y ya iba en ese
  MASIVO.

Se le dio un bloque que solo lee:
- lista los archivos del PC que llevan esos números;
- saca sus renglones de la BD de Cartera de octubre (`sacar_de_bd_radicacion.py`).

**Identificadas, con lo que mandó** (`ARCHIVOS DE LAS 25 EN EL PC.csv` y
`BD RADICACION 25 FACTURAS.csv`):
- Las 25 son de COOSALUD (NIT 900226715), del paquete de VCO del 22-09-2026.
  Sus archivos están en `COOSALUD 22-09-2026\CARGUE MASIVO COOSALUD 22SEP`,
  LOTE 01.
- Se cerraron en VCO el 22-09-2026: las 25 tienen `HUS…_cierre.png` en
  `COOSALUD 22-09-2026\EVIDENCIA`.
- Recepción en DGH:
  - 22 el 22-09-2026, con los consecutivos 193049 a 193070, uno por factura;
  - 3 el 24-09-2026: HUS347898 (193206), HUS355572 (193207) y HUS385734
    (193208).
- En la BD, 13 son Glosa_Total y 12 Glosa_Inicial, por $7.448.708 glosados.
- Por plan son 18 del subsidiado, 3 del subsidiado de pruebas COVID y 4 del
  contributivo.
- La radicación del hospital va del 30-03-2025 al 15-08-2025. De ahí a la
  recepción hay de 268 a 363 días hábiles: las 25 son extemporáneas y van con
  RE9502, calidad incluida (CO-04).
- La HUS397916 tuvo una devolución, recibida en DGH el 16-12-2025 (N.º
  153143). Se cuenta con la radicación de la BD, como en el paquete del
  09-11.

**El MASIVO.** Falta el export de SEGUIMIENTO de DGH con su Oid (CO-26), que
no llegó con los CSV. Se le dio un bloque para correr apenas lo baje a
Descargas. Arma todo en
`D:\USUARIO CARTERA\Documents\MASIVO COOSALUD 25 FACTURAS 19-11-2026\`:
1. `IDENTIFICACION Y RADICACION 25 FACTURAS COOSALUD.xlsx`: la tabla de las
   25, que es también la hoja de radicación del bot del MASIVO, con FECHA
   RADICACION y FECHA RECEPCION de la BD.
2. Busca el export en Descargas. Reconoce la hoja
   `CRRPSEGUIMIENTORECEPCIONOBJECIO` y se salta los Excel que no lo son. Lo
   deja solo con las 25, cada una con su consecutivo de la BD: otra recepción
   de la misma factura no entra.
3. Corre `respuesta_tramites_dgh.py` con los archivos de VCO del 22-09 y la
   fecha de cargue 19/11/2026.
4. Revisa el MASIVO y escribe el correo de CO-30. Revisa esto:
   - los Oid, sin repetidos;
   - la fecha y el valor aceptado 0 en todos;
   - el código y el número de días de cada factura;
   - que estén todos los ítems vigentes del export.

   Si el bot dejó fuera algún ítem de la recepción porque no pudo amarrarlo
   con su glosa de VCO (pasa si se digitó a mano en DGH, como la HUS347898 y
   la HUS355572), lo agrega con RE9502 y lo anota en un TXT. En una factura
   extemporánea, la respuesta no depende de la glosa. *Lo propuso Claude.*

**Cómo se probó.** Con 25 facturas del paquete del 09-11, que tienen el mismo
formato:
- el MASIVO salió igual al del 11-11 que ya tiene el Ing.: los mismos 1.749
  Oid, el mismo encabezado de 38 columnas y 0 celdas distintas, fuera de la
  fecha de cargue;
- simulando 2 facturas digitadas a mano, el bot dejó 10 ítems fuera, la
  revisión los agregó y quedaron iguales a los del 11-11;
- también se probó que la búsqueda en Descargas se salta un export sin estas
  facturas y un Excel de otra hoja, que borra lo de una corrida anterior y
  que, sin export, lo dice y no arma nada.

Los scripts están en `scripts_1911/`, en la carpeta de trabajo de la sesión.
No van al repositorio porque llevan los datos de las 25.

**Primera corrida en el PC (19-11).**
- La hoja de identificación quedó en
  `MASIVO COOSALUD 25 FACTURAS 19-11-2026\IDENTIFICACION Y RADICACION 25
  FACTURAS COOSALUD.xlsx`.
- Se paró en «NO ENCONTRE EL EXPORT DE SEGUIMIENTO DE DGH» y no armó nada,
  como debía: el export todavía no estaba en Descargas.
- El script quedó guardado en `%TEMP%\masivo_coosalud_25.py`. Para volver a
  correrlo basta con las últimas líneas del bloque, sin pegarlo entero.

**El MASIVO, en VERDE (19-11).** Yesid bajó el export de SEGUIMIENTO y
volvió a correr las últimas líneas del bloque. Lo subió también al chat: tiene
61.641 renglones de 1.393 facturas.
- Salió `MASIVO COOSALUD 19112026.xlsx`: 25 facturas, 90 ítems, todos RE9502,
  por $7.448.708. La fecha de cargue es 19/11/2026 y el valor aceptado es 0.
- La revisión del bloque dio VERDE. Ningún ítem quedó sin amarrar con su glosa
  de VCO, así que no hubo que agregar nada.
- Se revisó aparte con el export que subió:
  - de las 25 trae 91 renglones. Uno es la objeción anulada 193050 de la
    HUS385734 (TA2901, $16.487), que no va; su vigente es la 193208;
  - los otros 90 están «Confirmado», con el consecutivo y el valor de la BD de
    Cartera en cada factura;
  - suman $7.448.707,70, al peso con lo glosado según la BD;
  - no hay calidad: 49 AU0202, 35 TA2901 y 6 TA0701.
- El correo de CO-30 quedó en la misma carpeta.

#### PENDIENTE

- Que Yesid le mande al Ing. Nelson `MASIVO COOSALUD 19112026.xlsx` con el
  correo.
- Según la bitácora del 30-09, el MASIVO del 22-09 ya llevaba buena parte de
  estas facturas. Si en DGH alguna ya tiene trámite, se saca y se rehace el
  archivo completo, para no repetirla.
- Del GI-33-5701-2026 (`bitacora/2026-11-09_1431_…`) siguen sin noticia la
  HUS559276 y la HUS570220.

#### LO QUE SIGUE

- Si el Ing. devuelve errores, o dice que alguna ya tenía trámite: el archivo
  o el pantallazo, y se rehace el MASIVO completo.
