### El extractor de detalle de glosas, que estaba en una rama desde julio (04-11)

**Qué pidió Yesid (04-11-2026).** Después de que `REVISAR_RAMAS` sacara las 11
ramas con algo que la principal no tiene, de todo eso lo único que era pérdida
de verdad era `tools/extraer_detalle_glosas.py`. Pidió traerlo «con su propio
PR y gate».

No fue una corazonada: el propio `docs/MANUAL_ARQUITECTURA_SINAC_OS.md` del
repositorio ya lo tenía catalogado como huérfano del PR #157 y recomendaba
adoptarlo —«es la única entrada real del proceso y hoy vive fuera del
sistema… si el Orquestador no lo absorbe, el sistema arranca a mitad del
proceso»—.

#### Qué hace

Recorre **la carpeta de un día** del servidor de glosas (la que organiza
`organizar_correos_glosas.py`), abre los adjuntos de cada entidad —también
dentro de los `.zip`— y arma el **Excel de entrega** con las hojas
`INICIAL / RATIFICADA / DEVOLUCIONES`, una fila por factura, con el
**RESPONSABLE** por entidad y la **FECHA DE VENCIMIENTO** en días hábiles.

Entiende nueve formatos, cada uno con su maña:

| Entidad | Qué lee |
|---|---|
| AUDITOOL / Dispensario | `AUDITORIA_GLOSA_*.csv` (`;`, latin-1, por servicio) |
| FAMISANAR | `DEVYGLOSAS*.txt` (`|`, los códigos DE son devolución) |
| SURA | `*MASIVO*.TXT` (`;`, por glosa) |
| SANITAS | `.xlsx`, hoja «Glosa» |
| POLICÍA / GÉNESIS | `.xlsx`, hoja «OBJECIONES» |
| FACTRAMED / NUEVA EPS | `.xlsx` con histórico, filtrado por ventana de fechas |
| AXA | PDF de liquidación |
| SEGUROS BOLÍVAR | PDF de acta |
| PDF escaneado (`DEV*`) | deja la fila con el radicado para completar a mano |

Los PDF que son correos impresos se ignoran a propósito: **son la evidencia, no
los datos.**

#### Cómo llegó, y qué se le arregló

Llegó **entero**: sus 43 pruebas pasan tal cual, `ruff` limpio, y solo usa la
librería estándar más `openpyxl` y `pdfplumber` (los dos ya están). No trae
claves ni datos de pacientes.

**Lo que sí había que arreglar: escribía el Excel dentro de `Z:`.** La carpeta
del día vive en `Z:\SERVIDOR GLOSAS`, y `Y:`, `Z:` y `\\Prime` son de **solo
lectura**. Tal como venía, guardaba el consolidado al lado de lo que leía, así
que la corrida reventaba **al final**, con todo el trabajo ya hecho. Ahora:

- lo que se pida con `--salida` se usa **tal cual**, sin discutirlo;
- si la carpeta del día se puede escribir, el Excel queda ahí;
- si es de solo lectura, se va a `Documentos\GLOSAS_ENTREGA` **y lo dice en
  pantalla**;
- si la ruta pedida queda **dentro** del repositorio, avisa: el autodespliegue
  hace `git reset --hard` y ahí el archivo se borra solo. Avisa, pero respeta
  la ruta.

#### Los festivos: dos copias, pero comprobadas

El bot carga **su propia copia** de los festivos colombianos, porque
`INSTALAR_BOT_GLOSAS.bat` lo instala suelto fuera del repositorio y desde allá
no puede leer el motor. Se comprobó que esa copia sea **idéntica** a la del
motor: **72 fechas y 72, sin una sola diferencia**. Y quedó una prueba que lo
vigila, porque dos listas distintas serían dos vencimientos distintos para la
misma glosa.

**Están escritos hasta 2028.** Desde 2029 los plazos saldrían mal **en
silencio**, y eso le pasa igual a las otras tres copias del motor.

#### Lo que NO se trajo de esa rama, a propósito

- **`openrouter_service.py`, `plantilla_service.py` y `excel_service.py`.**
  Faltan en la principal, pero **cero archivos los mencionan hoy**: se quitaron
  a propósito. Traerlos sería resucitar código muerto.
- **`INSTALAR_BOT_GLOSAS.bat` y `CAMBIAR_CARPETA_DESTINO.bat`.** Son el
  instalador del *organizador de correos*, no de este bot, y la principal ya
  tiene `tools/instalar_organizador_correos.bat`. Se dejan donde están.

#### PENDIENTE
- **Correrlo contra una carpeta de día de verdad** (mandamiento 12). Lo
  probado son 49 pruebas con adjuntos armados a propósito; falta la corrida
  contra `Z:\SERVIDOR GLOSAS`, que es lo que dirá si algún formato de entidad
  cambió desde julio. Lo que salga en «SIN PARSER» es lo que hay que mirar.
- **Los festivos de 2029** hay que agregarlos a mano en los cuatro sitios antes
  de que acabe 2028, o los plazos salen mal sin avisar.
- Si lo quiere de doble clic, falta su `.cmd`: hoy se corre desde PowerShell.

#### LO QUE SIGUE
- Seguir con el ADRES: las 183 reclamaciones que no entraron al SIA
  ($1.176.659.867 las 151 con valor) y las 34 que se reenvían en vano.

#### CHANGELOG
- `tools/extraer_detalle_glosas.py` (1.241 renglones) y
  `tools/README_extraer_detalle_glosas.md`, rescatados de
  `claude/archived-chats-view-au8nqp`.
- `destino_entrega()`, `se_puede_escribir()` y
  `avisar_si_esta_en_el_repositorio()`: el Excel ya no se intenta escribir en
  un servidor de solo lectura.
- `tests/test_tools/test_extraer_detalle_glosas.py`: las 43 pruebas que traía
  más **6 nuevas** (el destino, la carpeta de solo lectura, la ruta del
  auditor, el aviso del repositorio, y que los festivos sean los del motor).
