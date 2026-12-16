### COOSALUD usuario y observacion del Excel de diciembre y acuses de DESCARGAS (16-12)

**16-12-2026.** Yesid pidió llenar el Excel `Coosalud_Diciembre_2026.xlsx` (4.910
facturas): «colocándole el usuario que lo radicó y la observación que se tuvo al
momento del cargue, el usuario es el nombre de la persona que la tenía en su carpeta».

- **De dónde salieron los datos.** La nube no ve el PC, así que Yesid corrió un
  comando de PowerShell que juntó en `PARA_CLAUDE_USUARIOS.zip`:
  - los 8 registros del robot (hasta el 16-12-2026 08:09);
  - la búsqueda y las copias del disco E: del 14-12;
  - la lista de las carpetas HUS que hay en `\\prime\...\COOSALUD` y en cada carpeta
    de E: (8.593 rutas).
- **LORENA no es una gestora.** La primera entrega puso LORENA en 185 facturas, las que
  el robot radicó desde la copia del disco E:. Yesid lo corrigió el mismo día: «esas de
  lorena no es una gestora es que se trabajaron en el disco duro que venia con una
  carpeta con ese nombre». Quedó como CO-45 en `docs/DECISIONES_DEL_AUDITOR.md`.
- **Cómo se llenó** (versión corregida, la que vale):
  - USUARIO es la gestora de la carpeta desde la que el robot la radicó: SOFIA, KARIN o
    LILIANA.
  - Si el robot la radicó desde otra carpeta (la copia del disco E: o
    `COOSALUD\COOSALUD`), USUARIO es la gestora que tiene la carpeta de la factura en Z:.
    Si en Z: no está la de la factura, es la que tiene en Z: la carpeta del mismo ENV.
    Esta regla la propuso Claude.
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
  - Por persona: SOFIA 1.798, KARIN 1.681, LILIANA 1.303, [sin carpeta] 91 y
    [solo en el disco E] 37.
  - La F_RAD del Excel coincide con la fecha del robot en todas las que tienen fecha.
- **Las 185 del disco E:**
  - 127 tienen su carpeta en Z: (todas de SOFIA, en las «FALTA CERTIF»);
  - 21 salen por la carpeta de su ENV en Z: (KARIN 16, SOFIA 3, LILIANA 2);
  - 37 quedan «[solo en el disco E]», porque en Z: no está ni su carpeta ni la de su ENV
    (ENV-240927: 8, ENV-240973: 1, ENV-241044: 12, ENV-241055: 6, ENV-241131: 10). Las 37
    están en «No se envió (REVISAR)».
  - De las 185, el robot radicó 15. Las otras: 166 sin enviar, 3 que ya estaban en el
    portal y HUS602680.
  - Las 16 del ENV-241598 quedaron a nombre de KARIN, porque su carpeta en Z: es
    `KARIN\ENV-241598-PDTE (9) FACTURA`. De ellas, 9 no se enviaron, y el nombre de la
    carpeta dice «PDTE (9)». Cuadra, pero no está comprobado que sean las mismas 9.
- **Lo que no cuadra** (está en la hoja RESUMEN):
  - 20 tienen F_RAD = #N/A, pero el robot ya las radicó (14, 15 y 16-12);
  - 73 dicen «DEVUELTA A FACTURACION NO ACEPTACION» y el robot las radicó el 10-12.
- **Acuses.** Yesid pidió «enviar los acuses a sus carpetas»: 133 que quedaron en
  `COOSALUD\DESCARGAS DE ACUSE`. Corrió la opción 6 del robot (CO-43) seis veces:
  - la vuelta sobre todo COOSALUD pasó 118. En su lista están las huellas de cada uno:
    `ORGANIZAR_ACUSES_16122026_093143.csv`;
  - después pasaron 8 más: HUS602662 (LILIANA\ENV-241161-OKDGH) y 7 de
    SOFIA\ENV-241647-. En la entrega se dijo «8 de ENV-241647», y eran 7. Los 8 ya
    estaban iguales en su ENV, así que el de DESCARGAS se fue a
    `ACUSES_QUITADOS_DE_DESCARGAS`;
  - la última vuelta paró: «No encuentro la carpeta: E:\LORENA\ENV-241598-OK». Quedaron 7
    en DESCARGAS: HUS606921 a HUS606926 y HUS606957.
  - Para esos 7 se le dio un comando de PowerShell que los pasa a la carpeta del
    ENV-241598 en Z: (`KARIN\ENV-241598-PDTE (9) FACTURA`). No mueve nada si en Z: no
    hay exactamente una carpeta ENV-241598. Nunca pisa un acuse, y el que ya estaba igual
    en el ENV lo deja aparte, como el robot. Se probó con una copia de mentira de las
    carpetas.
- **El programa** que llenó el Excel es `llenar_usuarios.py`. Quedó en el borrador de
  la sesión y no se sube al repositorio: trabaja con datos reales de un solo auditor
  (ítem 10).

#### PENDIENTE
- Que Yesid corra el comando de los 7 acuses del ENV-241598 y pegue lo que sale. En la
  misma salida viene el resumen de la vuelta 1 (09:31) y las que tengan «HUELLAS
  DISTINTAS».
- Que Yesid diga de quién son las 37 «[solo en el disco E]», si lo sabe. Sus ENV no
  están en ninguna carpeta de Z:.
- Que confirme la regla de USUARIO para lo que se trabajó en el disco: la gestora de la
  carpeta de la factura en Z:, o si no, la del ENV. La propuso Claude (CO-45).
- Que suba `CORRIDA_COOSALUD.zip` del 15-12, para confirmar que la v9 escogió la sede
  en el portal de verdad.
- El autodespliegue del PC dejó de revisar cada 5 minutos el 14-12 después de las 13:04.
  También avisó «revise data\github_token.txt». Falta el comando que revisa la tarea
  programada.

#### LO QUE SIGUE
- Con la salida del comando: confirmar que en DESCARGAS ya no queda ninguno de los 133 y
  mirar las facturas con «HUELLAS DISTINTAS», si sale alguna.

#### CHANGELOG
- Sin cambios de código en el repositorio: esta nota y CO-45 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
