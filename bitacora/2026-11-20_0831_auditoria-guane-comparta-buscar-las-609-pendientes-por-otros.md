### Auditoría Guane / Comparta: buscar las 609 pendientes por otros caminos (20-11)

**Lo que pidió Yesid:** «revisar bien en esta rutas ... si de esas 609 que quedaron
pendientes se puede encontrar algo cualquier archivo y con nombre de su pdf nos sirve».
Las rutas son las partes `D07_804006936_SOPORTES.1` a `.5` y el PDF suelto
`D07_804006936_161171.pdf`, en la carpeta `SoportesDetalle` de la descarga de la
acreencia. Las 609 son las facturas con la 8.1 sin un PDF con su número en esa descarga:
el grupo D del informe ejecutivo, con $226.556.482 en juego.

**Por qué hacía falta.** El cruce solo reconoce los PDF con el nombre que pidió la
liquidación, `D07_<NIT>_número.pdf`. No veía estos casos:
- un archivo con otro nombre que lleve el número;
- una carpeta con el número adentro del ZIP;
- el número dentro del texto de otro PDF;
- un número mal digitado en el nombre.

**La herramienta nueva:** `tools\BUSCAR_PENDIENTES_AUDITORIA.cmd`
(`buscar_pendientes.py`). Solo lee la base y no abre los ZIP, así que tarda un par de
minutos. Hace esto:
- **Busca el número de cada pendiente en el nombre de todos los archivos** de los tres
  orígenes: sueltos, dentro de un ZIP y dentro de un ZIP de adentro, también en las
  carpetas y en los nombres de los ZIP.
- **Lo busca en el texto de las páginas ya leídas**, digital u OCR. La resolución y los
  listados, que nombran muchas facturas, se cuentan aparte. De cada hallazgo dice:
  - qué es la página;
  - si el número tiene «factura» al lado;
  - si el documento es el PDF de otra factura.
- **Anota los nombres parecidos**, que pueden ser un error de digitación. Si el 161171 no
  está en la lista, ahí sale a qué pendiente se parece.
- **Hace el inventario de cada archivo de la descarga de la acreencia:** las cinco partes y
  los sueltos.
- **Entrega** el Excel `PENDIENTES_BUSQUEDA_<fecha>.xlsx` y el resumen para el chat.

Se probó con carpetas inventadas: 24 pruebas. Se pusieron 13 errores a propósito y las
pruebas los atraparon todos.

Una cosa que no cuadró en la prueba: en una tanda los 13 errores «salieron atrapados»,
pero era porque una prueba ya fallaba sin dañar nada (una corrección no se había aplicado).
Desde ahí, el programa de Claude que pone los errores corre primero las pruebas sin dañar
nada, y para si alguna falla.

Otra cosa que no cuadró: la batería salió ROJO la primera vez. No era por este cambio: un
archivo de otra sesión, `app/services/factura_del_concepto_dgh.py`, había llegado sin
formato a la rama principal. Claude lo formateó, y esa sesión lo arregló igual al mismo
tiempo (39fbb8ea). Al juntar las ramas quedó idéntico, y la batería salió VERDE: 31.292
pruebas.

#### PENDIENTE

- **Yesid** (sesión normal, sin administrador):
  - fusionar el PR;
  - correr `autodeploy_motor_local.cmd YA` y `BUSCAR_PENDIENTES_AUDITORIA.cmd`;
  - pegar el resumen.

  *Hecho el 20-11, a las 09:08.* Lo que mostró está en la nota «lo que mostró la búsqueda
  de las 609».
- **Yesid:** abrir lo que salga en las hojas `Por_el_nombre` y `En_el_texto` del Excel.
  Un archivo con el número no prueba que sea el soporte.
- **Si se quiere buscar también dentro de los PDF de las facturas sin la 8.1** (pueden
  traer soportes de otras): primero `LEER_SOPORTES_AUDITORIA.cmd --todas`, que hace su
  OCR. Después, otra vez la búsqueda. El cálculo de una hora y cuarto estaba de más. Se
  corrigió el 20-11 a unos 20 a 30 minutos, porque quedan a lo sumo unas 2.650 páginas sin
  pasar por el OCR.
- Lo que sigue de la nota de las 17:13 del 19-11: el CD (P-230), la revisión a mano y el
  Anexo Técnico 5.

#### LO QUE SIGUE

El resumen de la búsqueda. Con él se ve cuántas de las 609 se pueden salvar con lo que ya
está en las descargas, y cuánta plata tienen.

#### CHANGELOG

- `tools/auditoria_documental/buscar_pendientes.py` (versión 2026-11-20), nuevo:
  - `pendientes`, `por_el_nombre`, `parecidos`, `por_el_texto`, `paginas_sin_texto` e
    `inventario`;
  - el resumen para el chat, con los nombres enmascarados por `nombre_para_el_chat`;
  - el Excel con siete hojas.
- `tools/BUSCAR_PENDIENTES_AUDITORIA.cmd`, nuevo: CRLF, el Python del motor y `pause`.
- `tools/auditoria_documental/relacionar.py`: `origenes_de_la_acreencia` y `en_juego` salen
  de `tabla_de_la_81`, para que la búsqueda use las mismas reglas. El resultado no cambia:
  pasan las mismas 53 pruebas.
- `tests/test_tools/test_buscar_pendientes_auditoria.py`, nuevo, con 24 pruebas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la etapa 4, segunda parte, y el estado.
