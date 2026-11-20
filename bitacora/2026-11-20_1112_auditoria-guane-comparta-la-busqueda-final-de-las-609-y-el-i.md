### Auditoría Guane / Comparta: la búsqueda final de las 609 y el informe versión 3 (20-11)

**Lo que corrió Yesid en el PC**, con el programa fusionado del PR #1225 (la copia guardada
es `leer_soportes_2026-11-20_79f41e2d0107.py`):
- **10:52, la lectura con `--todas --demas`.** Leyó con OCR 62 PDF que no son de ninguna
  factura (listados, expediente, anexos): 1.040 páginas en 12 minutos. La cuenta de Claude
  era de unas 1.039.
  - Esos 62 PDF tienen 4.487 páginas: 4.330 quedaron con texto y 157 sin texto.
  - El resumen nuevo ya dice lo de cada corrida y trae las facturas sin la 8.1. De esas
    2.654, 1.615 tienen PDF, y 1.599 de ellas traen solo la factura.
- **10:59, la búsqueda de las 609.** Ahora buscó en 14.483 páginas con texto, y las listas
  pasaron de 2 a 11, porque ya se leen los listados de radicación. Salieron 2 pendientes más
  en listados de radicación cortos: no son soportes, pero pueden mostrar la radicación.

| Las 609 | 09:08 | 10:05 | 10:59 | En juego a las 10:59 |
|---|---:|---:|---:|---:|
| Solo salen en listas | 602 | 601 | 599 | $223.884.402 |
| Hay algo con su número: abrir y revisar | 4 | 5 | 7 | $730.430 |
| Su PDF está en la descarga del recurso | 2 | 2 | 2 | $1.938.250 |
| Un nombre parecido | 1 | 1 | 1 | $3.400 |

Con alguna pista quedan 10 facturas y $2.672.080: el 1,2 % de lo que está en juego.
**Con esto se cerró la búsqueda en lo que hay en el PC.** Solo quedan sin texto 1.051
páginas: en blanco, casi en blanco o con tinta que el OCR no lee.

**El informe, versión 3.** Yesid: «ahora si sacame el informe».
- **Qué se entregó:** `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261120_v3.docx`, sin membrete
  y en Bookman (GC-09), para guardarlo junto al del 19-11 y a la versión 2, sin
  reemplazarlos.
- **Qué trae, frente a la versión 2:**
  - lo de las 10:59;
  - la lectura de los 62 PDF;
  - las facturas sin la 8.1 por tipo de PDF;
  - dónde ver en qué listas sale cada una;
  - las fuentes nuevas en el anexo A.
- **Cómo se revisó:** el validador de Word salió bien, y se miraron las páginas en PDF.

#### PENDIENTE

- **Yesid, en el informe:** llenar los dos campos entre corchetes, que son quién lo prepara y
  para quién, y el valor radicado, que está marcado «[pendiente]», si lo tiene.
- **Yesid:** abrir las 10 con pista en las hojas `Por_el_nombre`, `En_el_texto` y
  `Parecidos` de `PENDIENTES_BUSQUEDA_20261120_105923.xlsx`.
- **La Clínica, por medio de Yesid o de la apoderada:** el archivo de las 599 (soportes y
  constancia de la radicación) y, si se quiere buscar por paciente, la lista de factura,
  documento del paciente y fechas.
- **Opcional:** la segunda pasada de las 167 páginas nuevas (`--releer`, unos minutos). La
  primera vez dio texto en 19 de 1.028.
- Lo de antes: el CD (P-230), la revisión a mano y el Anexo Técnico 5.

#### LO QUE SIGUE

Lo que Yesid traiga de la Clínica, o lo que encuentre al abrir las 10 pistas.

#### CHANGELOG

- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - el estado de las etapas 4 y 5;
  - la versión 3 del informe;
  - la sección «Lo que mostró la lectura con `--demas` y la búsqueda de las 10:59 (20-11)».
