### auditoria guane comparta: el cruce de radicacion casi completo (17-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`2026-12-17_0836_auditoria-guane-comparta-la-radicacion-de-comparta-segun-sus.md`. Lo trabajó
el chat de los GI de Yesid (`claude/invoice-audit-bot-qa2koy`), porque Yesid pegó ahí la salida.

**Lo que llegó (17-12, 13:45).** Yesid pegó la salida del cruce de radicación
(`RADICACION_DE_COMPARTA_AUDITORIA.cmd`, versión 2026-12-17, con la hoja ESCANER), corrido
después del bloque 3. Tardó unos 19 minutos. A QUE_TRAE_EL_ORIGEN le faltaban **2 hojas** por
leer; a las 09:24 le faltaban 467. Sigue siendo preliminar, por poco (GC-06).

**Lo que mostró, frente a las 09:24:**
- 625 hojas de radicación en 415 archivos (antes 380 en 237). Los renglones de la Clínica
  pasaron de 12.522 a 25.622.
- **Las hojas nuevas sumaron una sola radicada**, del grupo D, con $1.574.736. Comparta radicó
  1.062 de las 1.741 glosadas, con $269.790.148 de los $325.304.839 en juego.
- Quedan 679 sin radicación de la Clínica, con $55.514.691: 599 solo con el NIT de otra IPS
  y 80 solo en renglones sin NIT. Ninguna deja de aparecer.
- Por grupo: A, 2 de 397; B, 0 de 98; C, 636 de 639; D, 424 de 607.
- **Lo nuevo de las hojas nuevas:**
  - 92 glosadas tienen ahora más de una fecha de radicación, y 8 más de un consecutivo. A las
    09:24, cada una tenía una sola.
  - 46 cambiaron su primera fecha de 2020 a una de 2019. Sale de las cuentas por año: 2019
    pasó de 65 a 111, 2020 de 489 a 443 y 2021 de 507 a 508.
  - 51 traen fecha de recepción, todas del mismo día de la radicación. Antes eran 3.
- **Dos de las 10 fechas más comunes no son día hábil, y las dos son el día 1 del mes:**
  - el 01/12/2019, un domingo, con 41 glosadas;
  - el 01/01/2020, año nuevo, con 46.

  Lo propuso Claude, sin comprobar: pueden ser fechas de corte de un informe y no el día de la
  radicación.
- Frente al ESCANER no cambió nada: 965 con la misma fecha y 41 con otra. El cruce toma, de
  varias fechas, la más cercana a la del ESCANER.
- Las 2.654 reclamadas sin la 8.1 siguen todas radicadas.

**Lo que vio Claude en el código de `radicacion_comparta.py`:**
- La «primera radicación» es la más vieja de las fechas con el NIT de la Clínica. De ella
  salen los años y las 10 fechas más comunes.
- El orden de una fecha escrita (día o mes primero) no lo decide la columna entera, como dice
  la guía. Lo deciden solo los renglones que se vuelven a leer, los que traen el número de una
  reclamada. En una hoja con pocos de esos renglones, una fecha con el mes primero puede
  leerse al revés. Queda anotado en la guía. No se cambió el programa.

**Lo que se entregó: `REVISAR_RADICACION_COMPARTA.py`** (versión 2026-12-17.1, huella SHA-256
que empieza por `bd5a3767df0b`). Se entregó por el chat y no está en el repositorio.
- Lee el Excel del cruce y contesta tres cosas, solo con cuentas, plata y fechas (GC-03):
  1. las sin radicación de la Clínica, por grupo, frente al ESCANER: cuántas tienen fecha,
     y de esas, cuántas tienen un renglón sin NIT o de otra IPS con esa misma fecha;
  2. de las 92 con varias fechas, si la del ESCANER es la primera u otra;
  3. de las fechas que caen en sábado, domingo o festivo de Colombia (Ley 51 de 1983), de qué
     hojas salen y cómo venían escritas.
- No escribe en el Excel, en los orígenes ni en la base. Deja su resumen,
  `REVISION_RADICACION_<fecha>.txt`, en `00_CONTROL_Y_BITACORA`.
- Cómo se probó:
  - con un Excel armado con el `exportar` del propio programa, con 8 glosadas inventadas que
    cubren cada caso;
  - con el Excel del caso de prueba del repositorio, corrido de punta a punta. Sus cuentas
    cuadran con las del resumen del programa;
  - los festivos de 2019, 2020 y 2021, comparados con la lista de cada año;
  - una columna cambiada, un Excel que no es del cruce y uno que no existe: los tres dicen
    «NO PUDE REVISAR».
- **No probado:** con el Excel de verdad. Lo corre Yesid.

#### PENDIENTE

- **Yesid** (PowerShell, sesión normal, sin administrador): correr la revisión y pegar lo que
  muestra. Solo lee el Excel y tarda uno o dos minutos.

  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe -I "D:\USUARIO CARTERA\Downloads\REVISAR_RADICACION_COMPARTA.py"
  ```
- **Yesid:** mirar cómo terminó la ventana del bloque 3. Puede haber terminado, haberse
  cortado o seguir leyendo. Si terminó o se cortó, volver a correrlo: al arrancar dice
  «por leer: 2» y cuántos GB son. Después, volver a correr el cruce. Los comandos están en la
  nota de las 08:36.

#### LO QUE SIGUE

- Con la salida de la revisión:
  - decir si las 679 son las que tampoco tienen fecha en el ESCANER, grupo por grupo;
  - decir si el 01/12/2019 y el 01/01/2020 vienen de una sola clase de hoja, como una fecha de
    corte;
  - decir, de las 92, cuál de sus fechas es la que anotó la Clínica.

  Qué hacer con eso lo deciden Yesid y el apoderado (mandamiento 9).
- Si esas fechas resultan ser de corte, arreglar el cruce en el programa (mandamiento 11), con
  sus pruebas. Por ejemplo, que avise la fecha que cae en día no hábil o que no la tome como
  la primera.
- El piloto de las carpetas de evidencia, cuando el bloque 3 haya leído todo. Los comandos
  están en la nota de las 09:11.

#### CHANGELOG

- `docs/AUDITORIA_GUANE_COMPARTA.md`: «Lo que mostró el cruce de radicación casi completo
  (17-12, 13:45)» y la fila del origen 5 en el estado.
- Fuera del repositorio: `REVISAR_RADICACION_COMPARTA.py` (versión 2026-12-17.1), entregado
  por el chat.
