### COOSALUD: el MASIVO de las 25 facturas viejas, otra vez, con la fecha de hoy (09-12)

**09-12-2026.** Yesid mandó 25 facturas: «tengo estas facturas porque estan sin
registrar en DGH algunas de estas ya se las habiamos enviado al ING, busca lo que
tengas y si algo armamos un archivo para que el ing las suba, hazlo lo mas rapido
que puedas».

- **Son las mismas 25 del 19-11, sin una de más ni de menos.** Ese día se armó
  `MASIVO COOSALUD 19112026.xlsx`, en VERDE: 90 ítems, todos con RE9502, valor
  aceptado 0 y $7.448.708. Ver `bitacora/2026-11-19_1043_masivo-coosalud-de-25-…`.
- Según esa nota, algunas ya habían ido antes al Ing.:
  - la HUS385734 y la HUS388436 iban en el MASIVO del 22-09;
  - de la HUS347898 y la HUS355572 se cargaron a mano en DGH las objeciones
    del 24-09.
  Coincide con lo que dice Yesid.
- **Lo que se entregó.** Un bloque de PowerShell que se corre con la sesión
  normal y no necesita el export de DGH:
  - busca el MASIVO del 19-11 en
    `D:\USUARIO CARTERA\Documents\MASIVO COOSALUD 25 FACTURAS 19-11-2026`. Si no
    está ahí (se ha venido reorganizando Documentos), lo busca en
    `D:\USUARIO CARTERA` y avisa cada 5.000 carpetas que sigue buscando. Si
    encuentra dos copias distintas, no escoge ninguna;
  - antes de tocar nada, revisa que sean las 25, sin Oid repetidos, todo con
    RE9502 y valor aceptado 0;
  - deja al lado `MASIVO COOSALUD 09122026.xlsx`, que solo cambia la FECHA DE
    CARGUE a 09/12/2026 (G-01). Lo compara celda por celda con el del 19-11, y
    debe dar 0 diferencias fuera de la fecha;
  - deja el correo de CO-30, `CORREO PARA EL ING. NELSON 09-12-2026.txt`, con el
    mismo texto que arma el motor.
- *Lo propuso Claude:* no se volvió a correr el bot del MASIVO. Habría pedido el
  export de DGH y los archivos de VCO del 22-09, y el bot solo pone la fecha en
  esa columna. Con la misma copia, todo lo demás queda igual al que ya se revisó
  el 19-11.
- **Cómo se probó.** Con un MASIVO de ensayo de 25 facturas y 90 ítems:
  - lo encontró por búsqueda dentro de una carpeta `_AGRUPADO`;
  - salió en VERDE, con 0 celdas distintas, el mismo encabezado, la misma hoja y
    los decimales iguales;
  - al correrlo otra vez dio lo mismo;
  - con un archivo que no era el de las 25, no armó nada y dijo por qué.

**Lo que dio en el PC (09-12).** Yesid corrió el bloque y dio **VERDE**.
- El MASIVO del 19-11 ya no estaba en `Documents\MASIVO COOSALUD 25 FACTURAS
  19-11-2026`. La búsqueda recorrió más de 65.000 carpetas de
  `D:\USUARIO CARTERA` y lo encontró en
  `D:\USUARIO CARTERA\Documents\_AGRUPADO\02_COOSALUD\MASIVO COOSALUD 25 FACTURAS
  19-11-2026\`. Había una sola copia.
- Ahí quedaron:
  - `MASIVO COOSALUD 09122026.xlsx`: 25 facturas y 90 ítems, todos con RE9502,
    valor aceptado 0, $7.448.707,70 y fecha de cargue 09/12/2026. Comparado
    con el del 19-11, tiene 0 celdas distintas fuera de la fecha;
  - `CORREO PARA EL ING. NELSON 09-12-2026.txt`.
- **Ojo con las rutas.** Documentos se reorganizó en `_AGRUPADO`, y lo de
  COOSALUD está en `_AGRUPADO\02_COOSALUD`. Los bloques del informe del 04-12
  usan las rutas viejas:
  - el del GI-33-5595-2026 (`GI-33-5595-2026`, `CIERRES VCO 09-10-2026`);
  - los comandos de la HUS559276 y la HUS570220 (`CONSOLIDADOS COOSALUD
    09-11-2026`, `CIERRES VCO 09-11-2026`).

  Si esas carpetas también se movieron, esos bloques dicen que no ven la
  carpeta y no hacen nada. Hay que darles la ruta nueva.

#### PENDIENTE

- Que Yesid le mande al Ing. Nelson `MASIVO COOSALUD 09122026.xlsx` con el
  correo: los dos ya están en la carpeta de `_AGRUPADO\02_COOSALUD`.
- Si el Ing. dice que alguna ya tenía trámite, o DGH da error: el archivo o el
  pantallazo, y se rehace el MASIVO COMPLETO sin esas (DGH-01).

#### LO QUE SIGUE

- Con la confirmación del cargue, anotar las 25 como cerradas en DGH.

#### CHANGELOG

- Sin cambios de código. El script vive en el chat, porque lleva los números de
  las 25.
