### coosalud: robot de radicacion en el portal nuevo (10-12)

**Qué pidió Yesid.** El 10-12-2026, urgente y para ese mismo día, pidió un robot
que radique los soportes factura por factura en el portal nuevo de COOSALUD
(`ctamedicas.coosalud.com`, que no es el de glosas VCO) y que baje el PDF del
acuse. Mandó:
- su prueba manual: HUS587764, con el acuse RAD-33917_20261210_112403;
- el manual con 14 pantallazos;
- las carpetas de `\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD`:
  KARIN, LILIANA, SOFIA y FACTURAS DEVUELTAS. Ojo: la ruta lleva dos espacios.

**Qué se hizo.**
- **El robot.** `tools/radicar_coosalud_portal.py`, con su lanzador
  `tools/RADICAR_COOSALUD.cmd` (sesión normal, sin administrador) y la guía
  `tools/LEEME_radicar_coosalud.txt`. Por cada factura hace esto:
  - busca en «Mis facturas» que no esté ya radicada;
  - la carga como en la prueba de Yesid: XML, JSON de RIPS, CUV y los PDF
    tipificados;
  - comprueba que el portal la vea completa, la envía y espera el resultado;
  - baja el acuse y lo anota todo en `REGISTRO_RADICACION.csv`.
- **El menú del robot:** revisar carpetas, simulacro, piloto y masivo (factura
  por factura o un envío por ENV), solo bajar acuses y organizar acuses.
- **Dónde quedan los acuses (CO-35).** Primero dijo que en la carpeta de cada ENV,
  «ASI COMO EN EL PANTALLAZASO». Más tarde: «podemos dejar las descargas en una
  carpeta … COOSALUD\DESCARGAS DE ACUSE Y LUEGO LAS ORGANIZAMOS». Así quedó: el
  robot los baja todos a `DESCARGAS DE ACUSE`, y la opción 6 los copia a la
  carpeta de su ENV. No borra ni pisa nada.
- **Se probó contra una réplica del portal.** La réplica
  (`tests/test_tools/replica_portal_coosalud.py`) se armó con la guía pública
  del portal y los pantallazos. La prueba completa siguió el orden en que se va a
  usar, con 14 facturas en carpetas como las de `\\prime`:
  - el simulacro;
  - el piloto y el masivo: 6 radicadas con su acuse, 1 rechazada con el motivo
    del portal, 1 lenta que quedó con el acuse pendiente, y 1 que ya estaba
    radicada y no se volvió a mandar;
  - 3 en REVISAR: un PDF sin tipificar, una sin CUV y una copia sin FEV_;
  - una segunda corrida, que bajó el acuse que faltaba sin reenviar nada;
  - organizar, que copió los 8 acuses a su ENV.
- **La falla que se encontró y se arregló.** El navegador se cerraba solo al bajar
  el acuse cuando su perfil guardaba una descarga de la corrida anterior, que es
  justo lo que deja el simulacro. Ahora el robot borra esa lista antes de abrir
  (la sesión no se toca). Si el navegador se cae, lo abre otra vez, hasta 3
  veces, y repite la factura buscándola primero en el portal.
- **Entrega.** `RADICAR_COOSALUD.zip` en el chat, para descomprimir en
  `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 10-12-2026`.

**Lo comprobado y lo que falta comprobar.** Todo lo de arriba se comprobó contra
la réplica. Los botones y textos del portal real salen del manual y de la guía,
pero todavía no se han probado en el portal de verdad: el SIMULACRO en el PC es
la primera prueba real, y toma fotos de cada paso.

#### PENDIENTE
- Yesid, en el PC: la opción 1 (revisar carpetas) y la 2 (simulacro). Si algo
  falla, manda las fotos de `CAPTURAS`. Después, el piloto (opción 3).
- Cuando el piloto real salga bien: la batería en VERDE y el PR (G-68). Hasta
  entonces el robot no está en `C:\motor-glosas\repo`, y se corre desde la
  carpeta de D:.
- Del frente anterior (los PDF sin tipificar, en el archivo de bitácora de las
  10:26): siguen en manos de Yesid el PASO 2 completo y la LISTA.

#### LO QUE SIGUE
- Con las fotos del simulacro, ajustar lo que el portal real muestre distinto.
- Se le ofrecen a Yesid («¿lo implemento?»):
  - comparar el SHA-256 que trae el acuse con el de los archivos subidos;
  - usar el Excel de «Mis facturas» para la revisión previa, que es más rápido
    con miles de facturas;
  - colgar el robot de la página Robots del motor (CO-32).

#### CHANGELOG
- `tools/radicar_coosalud_portal.py` (nuevo). Solo ASCII, para que la consola de
  Windows no lo dañe. Hace:
  - el paquete de cada factura, con la clasificación de los PDF y la búsqueda del
    XML, el RIPS y el CUV en la carpeta de la factura, en RIPS, en el ENV y en IMG;
  - la búsqueda previa en «Mis facturas»;
  - el cargue, el envío, la espera del resultado y la descarga del acuse;
  - el registro CSV, reanudable y con varias ventanas;
  - `limpiar_descargas_del_perfil()` y la reapertura del navegador;
  - `organizar_acuses()`;
  - el código de salida 10 para «Salir».
- `tools/RADICAR_COOSALUD.cmd` (nuevo, CRLF). Instala Python, playwright y
  Chromium sin administrador; si Chromium no baja, el robot usa Edge.
- `tools/LEEME_radicar_coosalud.txt` (nuevo).
- `tests/test_tools/replica_portal_coosalud.py` (nuevo). Réplica del portal;
  `arrancar()` la sube en un hilo para las pruebas.
- `tests/test_tools/test_radicar_coosalud_portal.py` (nuevo), con 43 pruebas.
  Una corre con un navegador de verdad contra la réplica y tarda unos 50 s:
  simulacro, piloto con el mismo perfil, segunda corrida y organizar. Falla con
  el código de antes, sin la limpieza del perfil.
- Después de mandar el ZIP salieron dos textos viejos en el robot:
  - la opción 3 del menú decía que el acuse se baja «a la carpeta del ENV», cuando va
    a DESCARGAS DE ACUSE, como dice el renglón de abajo del menú;
  - el aviso de cuando un acuse no se puede guardar también nombraba la carpeta del
    ENV.

  Se corrigieron en el repositorio. No se mandó otro ZIP (G-69): el arreglo viaja con
  la versión que salga del simulacro real.
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 2.7, con CO-34 y CO-35. El CO-33 ya lo
  había tomado otro chat («lo que no entra por plano va a mano en DGH»).

### 10-12-2026, tarde — lo que salió en las primeras corridas reales

**La opción 1 (REVISAR CARPETAS) sobre el servidor de verdad** contó 4.430 facturas:
- 2 ya con su acuse;
- 3.755 listas para enviar;
- 673 a REVISAR.

En la muestra de 25 que mostró la pantalla, la mayoría solo tenía la extensión en
mayúscula (`CRC_900006037_HUS590704.PDF`). Los demás motivos sí necesitan una persona:
- falta el XML o el CUV;
- el NIT mal escrito (`FEV_9000060347_HUS587651.pdf`);
- un espacio (`FEV_900006037_ HUS591133.pdf`);
- un guion bajo de más (`HEV_900006037_HUS589094_.pdf`);
- un número de factura mal copiado (`FEV_900006037_HUS5900693.pdf`);
- una carpeta HUS590692 con los archivos de HUS590642.

**La opción 2 (SIMULACRO) se cayó en el portal real.** La búsqueda de HUS587764 sí
funcionó: salió radicada, con RAD-33917_20261210_112403. Pero el clic en «Ver» esperó
30 segundos y paró el robot. En el portal real, el número de la factura es un enlace
que se estira sobre toda la fila con una capa invisible; el «Ver» queda debajo y no
recibe el clic. El mismo clic se usaba después de enviar, para bajar el acuse.

Arreglos, con sus pruebas:
- El detalle se abre yendo a la dirección del enlace de la factura (`/facturas/<id>`),
  tanto en «Mis facturas» como en el resumen del envío. Si una capa tapa un botón, el
  clic se le manda directo al botón.
- El simulacro ya no se cae si el acuse de prueba falla: lo dice, saca la foto y sigue.
  Un error inesperado termina con un aviso claro, no con la pantalla de Python.
- Un soporte `.PDF`, `.XML` o `.JSON` en mayúscula se sube como una copia con la
  extensión en minúscula (`tmp\renombrados`); en `\\prime` no se cambia nada. Ya no
  manda la factura a REVISAR. Lo propuso Claude; el portal pide
  `PREFIJO_900006037_FACTURA.pdf`.
- La réplica ahora tiene la misma fila del portal real: un `<th scope="row">` con el
  enlace estirado, y el «Ver» como texto. Con la réplica nueva, el robot de antes se
  cae con el mismo mensaje del portal real (`... subtree intercepts pointer events`).
  Se comprobó corriéndolo. El de ahora pasa las 46 pruebas.

**Dos de las tres mejoras que pidió Yesid** («listo implementa las tres mejoras ya»):
- **Las huellas del acuse.** El acuse trae, en «ARCHIVOS RECIBIDOS», la huella SHA-256
  de cada archivo que recibió el portal. El robot la compara con la del archivo de la
  carpeta y anota en el registro HUELLAS IGUALES o HUELLAS DISTINTAS, con el archivo
  que cambió, el que no llegó o el que no está en la carpeta. Se probó con el acuse de
  verdad de HUS587764: salen sus 7 archivos con su huella completa. La opción 6
  (ORGANIZAR) también las compara, en la columna Huellas.
- **El Excel de «Mis facturas».** El robot baja el Excel del botón «Descargar Excel»
  y manda sin buscar una por una las facturas que no aparecen ahí. Solo se fía del
  Excel si trae todas las facturas que el registro ya sabe que están en el portal, y
  la de prueba. Si no las trae, sigue buscando cada factura. Lo que el robot ya mandó
  alguna vez se busca siempre, y el Excel se vuelve a bajar cada 20 minutos.
- `RADICAR_COOSALUD.cmd` instala pypdf y openpyxl. Sin ellos el robot igual corre: no
  compara huellas y busca cada factura.
- Lo de las huellas y el Excel se probó en la réplica (55 pruebas). En el portal real
  todavía no: el simulacro de Yesid dirá si el Excel de verdad sirve.

#### PENDIENTE
- Que Yesid instale el ZIP nuevo (`RADICAR_COOSALUD_v2.zip`) y repita la opción 2
  (simulacro). Después, la 3 (piloto de 1 factura).
- La tercera mejora: la tarjeta del robot en la página Robots del motor (CO-32).
