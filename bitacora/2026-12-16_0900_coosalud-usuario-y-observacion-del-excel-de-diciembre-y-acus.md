### COOSALUD usuario y observacion del Excel de diciembre y acuses de DESCARGAS (16-12)

**16-12-2026.** Yesid pidió llenar el Excel `Coosalud_Diciembre_2026.xlsx` (4.910
facturas): «colocándole el usuario que lo radicó y la observación que se tuvo al
momento del cargue, el usuario es el nombre de la persona que la tenía en su carpeta».

- **De dónde salieron los datos.** El PC no lo ve la nube, así que Yesid corrió un
  comando de PowerShell que juntó en `PARA_CLAUDE_USUARIOS.zip`:
  - los 8 registros del robot (hasta el 16-12-2026 08:09);
  - la búsqueda y las copias del disco E: del 14-12;
  - la lista de las carpetas HUS que hay en `\\prime\...\COOSALUD` y en cada carpeta
    de E: (8.593 rutas).
- **Cómo se llenó.**
  - USUARIO es la persona de la carpeta desde la que el robot la radicó. Si se radicó
    desde una copia del disco E:, es la persona de E: (todas eran de LORENA).
  - Si la radicaron desde dos carpetas, vale la primera radicación. HUS606903 la
    radicó SOFIA el 11-12 y el 14-12 el robot la volvió a ver en la carpeta de LILIANA.
  - OBSERVACION dice la fecha, el número RAD y el estado en el portal, o por qué no
    se envió.
  - Solo se llenaron las columnas H e I. No se tocó nada más, y se agregaron las hojas
    RESUMEN y FUENTE.
- **Resultado.**
  - 4.189 radicadas.
  - 23 radicadas y devueltas por el portal.
  - 3 que ya estaban en el portal. El robot no anotó que las enviara: a las 12:57 no
    veía la sede. A las 13:18 ya estaban radicadas, con números RAD de las 13:12 a las
    13:14. Quién las mandó no está en el registro.
  - 601 no enviadas (REVISAR).
  - 1 que ya tiene acuse aunque el registro no la tenga: HUS602680.
  - 2 radicadas fuera del robot (con F_RAD).
  - 91 «[sin carpeta]»: el robot no las cargó y no están en Z: ni en E:. De ellas, 89
    son «DEVUELTA A FACTURACION»; 61 aparecen nombradas en el PDF PDE de otra factura
    nueva, y la OBSERVACION dice en cuál.
  - Por persona: SOFIA 1.668, KARIN 1.665, LILIANA 1.301, LORENA 185, [sin carpeta] 91.
  - La F_RAD del Excel coincide con la fecha del robot en todas las que tienen fecha.
- **Lo que no cuadra** (está en la hoja RESUMEN):
  - 127 de LORENA también tienen carpeta en Z: de SOFIA (las «FALTA CERTIF»);
  - 20 tienen F_RAD = #N/A, pero el robot ya las radicó (14, 15 y 16-12);
  - 73 dicen «DEVUELTA A FACTURACION NO ACEPTACION» y el robot las radicó el 10-12.
- **Acuses.** Yesid pidió «enviar los acuses a sus carpetas»: 133 que quedaron en
  `COOSALUD\DESCARGAS DE ACUSE`. Se le dio la opción 6 del robot (CO-43), que no pisa
  nada y lo anota todo:
  - una vuelta sobre todo COOSALUD, que pasa los 116 que tienen un solo ENV en Z:;
  - después, una vuelta por cada carpeta para los que están en dos ENV o solo en E:
    (los 7 de ENV-241598 van a `E:\LORENA\ENV-241598-OK`, porque en Z: no tienen
    carpeta).
  Se probó con una copia de mentira de las carpetas, y DESCARGAS quedó vacía.
- **El programa** que llenó el Excel es `llenar_usuarios.py`. Quedó en el borrador de
  la sesión y no se sube al repositorio: trabaja con datos reales de un solo auditor
  (ítem 10).

#### PENDIENTE
- Que Yesid corra el comando de los acuses y pegue el resumen de cada vuelta: cuántos
  movió y cuántos quedan en DESCARGAS.
- Que Yesid diga si las 185 de LORENA van a su nombre o a nombre de SOFIA, que tiene
  127 de ellas en Z:.
- Que suba `CORRIDA_COOSALUD.zip` del 15-12, para confirmar que la v9 escogió la sede
  en el portal de verdad.
- El autodespliegue del PC dejó de revisar cada 5 minutos el 14-12 después de las 13:04.
  También avisó «revise data\github_token.txt». Falta el comando que revisa la tarea
  programada.

#### LO QUE SIGUE
- Si quedan acuses en DESCARGAS después de las 6 vueltas, se mira la lista
  `ORGANIZAR_ACUSES_*.csv` de la carpeta `RADICACION COOSALUD 10-12-2026`.

#### CHANGELOG
- Sin cambios de código en el repositorio: solo esta nota.
