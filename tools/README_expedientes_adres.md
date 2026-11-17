# Guía: `expedientes_adres.py` — el expediente de cada factura del ADRES, sin tocar los originales

Revisa un paquete del ADRES completo y deja, en una **carpeta aparte**, los
archivos finales de cada factura:

```
<resultados>\<RESPONSABLE>\<HUS######>\
    680010079201_HUS######_EPICRIS.pdf   portada + soportes, en el orden de la hoja del área
    680010079201_HUS######_FACTURA.pdf   factura + detallado + representación gráfica + nota crédito
    680010079201_HUS######_FACTURA.xml   el XML, copiado tal cual
<resultados>\CONTROL_EXPEDIENTES.xlsx        una fila por factura, y el resumen
<resultados>\INVENTARIO_EXPEDIENTES.json     lo que se vio dentro de cada archivo
<resultados>\LEEME - EXPEDIENTES ADRES.txt   qué es la carpeta, las cuentas y lo pendiente
```

Son los mismos tres archivos de una carpeta «…-OK» del paquete (AD-18).

Lo pidió Yesid el 17-11-2026 para el paquete 31112: «sin modificar las carpetas
originales», el resultado «en una carpeta de resultados separada», y «es
preferible dejar una factura pendiente de revisión que generar un PDF con
documentos de otra factura».

## En qué se diferencia de `unir_soportes_adres.py`

| | `unir_soportes_adres.py` | `expedientes_adres.py` |
|---|---|---|
| Dónde escribe | Dentro de la carpeta del gestor | Solo en la carpeta de resultados |
| Los soportes | Les cambia el nombre (los numera) | No los toca: solo los lee |
| Cómo sabe qué es cada PDF | Por el nombre | Por el nombre y por lo que trae adentro |
| Un folio que ya unió el gestor | Lo toma por una epicrisis suelta | Lo reconoce por su portada y lo copia igual |
| Qué entrega además | Un CSV archivo por archivo | El control por factura, con estado y validación |

El bot de siempre sigue sirviendo para una carpeta recién bajada. Este es para
un paquete donde los gestores ya unieron parte de los folios a mano.

## Las tres carpetas que lee

Se le da la carpeta del paquete y él busca las tres:

| Carpeta | Qué trae |
|---|---|
| `4. SOPORTES\<RESPONSABLE>\<HUS######…>\` | Lo que juntó cada gestor. La carpeta puede llamarse `HUS461890-OK` |
| `2.FACTURA-XML\` | `680010079201_HUS######_FACTURA.pdf` y su `.xml` |
| `DETALLADOS\` | El detallado sin lo aceptado, en PDF, y el `CUADRE_SIN_ACEPTADO_*.xlsx` |

Primero busca la que se llama **exactamente así**. Si no está, la que se llame
parecido (`3. SOPORTES`, `4.FACTURAS CON XML`). Si hay dos parecidas y ninguna
exacta, no adivina: pide que se le diga con `--soportes`, `--facturas-xml` o
`--detallados`. A esas opciones se les puede dar la ruta completa o solo el
nombre de la carpeta dentro del paquete (`--soportes "4. SOPORTES"`).

**En `DETALLADOS` tienen que estar los PDF del detallado sin lo aceptado y el
CUADRE.** Son los del ZIP `DETALLADOS_SIN_ACEPTADO_ADRES_31112_13-11-2026.zip`:
la carpeta `DETALLADOS_31112_PDF` y el `CUADRE_SIN_ACEPTADO_31112.xlsx`. Con el
CUADRE el bot comprueba que el detallado sea el vigente. Sin él lo dice en la
fila de cada factura («no se comprobó que el detallado sea el de sin lo
aceptado»).

## Cómo se corre

Sesión normal, sin administrador, con el Python del motor (ya trae lo que
necesita). En el servidor **solo lee**; escribe en la carpeta de `--salida`.

```
cd C:\motor-glosas\repo

REM 1) SIMULACIÓN: mira todo y deja el CONTROL, el INVENTARIO y el LÉAME. No arma nada.
venv\Scripts\python.exe tools\expedientes_adres.py --paquete "\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\1-INFORMACION GESTORES\00.00PROYECTO ADRES ADRES\2026\7.PAQUETE 31112*" --salida "D:\USUARIO CARTERA\Documents\ADRES 17-11-2026\EXPEDIENTES_31112"

REM 2) PILOTO: arma tres facturas, una de cada estado.
… el mismo comando, con  --piloto 3 --aplicar

REM 3) TODO el paquete.
… el mismo comando, con  --aplicar
```

La primera línea de la pantalla dice `Expedientes del ADRES · versión
17-11-2026`. Si no sale, el PC todavía no tiene esta versión.

El asterisco en `7.PAQUETE 31112*` es a propósito: el nombre de esa carpeta
lleva dos espacios seguidos, que al copiar y pegar se pierden.

La primera vez tiene que abrir todos los PDF del servidor: puede tardar varios
minutos, y va mostrando en qué factura va. Las corridas siguientes no vuelven a
abrir los que no cambiaron.

| Opción | Para qué |
|---|---|
| `--paquete` | La carpeta del paquete (acepta `*`) |
| `--salida` | La carpeta de resultados. Tiene que quedar **fuera** del paquete |
| `--aplicar` | Armar de verdad. Sin esto solo simula |
| `--piloto N` | Armar solo N facturas, una de cada estado mientras alcance |
| `--solo HUS1,HUS2` | Armar solo esas facturas. El control sigue trayendo todo el paquete |
| `--respuestas` | Carpeta con las respuestas a glosa en PDF (`RTA_ADRES_HUS######.pdf`) |
| `--notas` | Carpeta con las notas crédito en PDF |
| `--cuadre` | El `CUADRE_SIN_ACEPTADO`, si no está dentro de `DETALLADOS` |
| `--prefijo` | El código del prestador, si los archivos no lo traen en el nombre |

Se puede correr las veces que haga falta, y se puede cortar: lo ya mirado y lo
ya armado no se pierden. Lo que ya está armado y no cambió no se arma otra vez;
se vuelve a comprobar.

## Los cinco estados

Así llega cada factura (columna «Estado inicial»):

| Estado | Qué quiere decir | Qué hace el bot |
|---|---|---|
| 1 COMPLETO | Folio con portada, folio de la factura con el detallado vigente, y XML | Copia los tres igual |
| 2 UNIFICADO SIN PORTADA | Los soportes ya están unidos en un PDF, sin índice | Si los soportes sueltos siguen en la carpeta, lo arma desde ellos con su portada. Si no, queda pendiente |
| 3 SOPORTES SEPARADOS | Los soportes están sueltos | Los une en su orden y les pone la portada |
| 4 FALTA FACTURA O DETALLADO | El folio de los soportes está listo; falta el de la factura | Trae la factura y el detallado de sus carpetas y arma el folio |
| 5 INCOMPLETO O CON INCONSISTENCIAS | Sin carpeta de soportes, un PDF dañado, un XML de otra factura, una hoja de otro paciente… | No arma nada. Queda pendiente, con el motivo |

El «Estado final» es uno de tres:

- **COMPLETO**: sus tres archivos están en resultados y pasaron la comprobación.
- **LISTA PARA ARMAR**: no tiene nada pendiente; se arma al correr con `--aplicar`.
- **PENDIENTE**: algo no se pudo asegurar. **No se le arma nada** y no se le
  deja carpeta en resultados: así, toda carpeta de resultados es de una
  factura completa.

## Cómo decide

**La portada.** Es la hoja de índice que deja PDFsam: «2 HISTORIA CLINICA ____
2». Un PDF que abre con ella ya es un folio unido. El bot la escribe con las
mismas medidas, tomadas del folio que el gestor armó para la HUS461890. También
reconoce la carátula del bot de siempre («1.RESPUESTA A GLOSA»). Una hoja que
solo dice «Página 1 de 2» no pasa por portada.

**El orden de los soportes.**
- Si el gestor ya los numeró (`2 HISTORIA CLINICA.pdf`, `6 OTROS.pdf`), se
  respetan su orden y sus nombres.
- Si no (`EPI.pdf`, `HC.pdf`, `OTROS.pdf`), van en el orden de la hoja del área
  —respuesta a glosa, epicrisis, historia clínica, ayudas diagnósticas,
  medicamentos, notas de enfermería, insumos, otros— y con el nombre de su
  renglón. **El 1 es siempre de la respuesta a glosa**, esté o no: los demás
  arrancan en 2, como en el folio de ejemplo.

**Lo repetido.** Se reconoce por las páginas, no por el nombre: por lo que
dicen **y por cómo se ven**. Un soporte cuyas páginas ya están todas dentro de
otro PDF de la carpeta no se vuelve a meter. Dos formatos iguales llenados a
mano dicen lo mismo pero no se ven iguales: entran los dos, y queda el aviso.

**El folio unido sin portada.** Es el PDF que se llama como el folio
(`…_EPICRIS`, `…_SOPORTES`) y que salió de un programa de unir, o que trae
adentro dos o más de los soportes sueltos. Un `…_EPICRIS.pdf` que salió del
sistema es la epicrisis: así viene nombrada desde la radicación.

**El folio de la factura.** Queda: factura, **detallado**, y lo demás
(representación gráfica, nota crédito) en el orden en que viene.
- Si en `DETALLADOS` hay un `CUADRE_SIN_ACEPTADO`, el detallado tiene que sumar
  lo que dice el CUADRE: el de antes de quitarle lo aceptado no entra.
- Si la factura **ya trae pegado** un detallado:
  - y suma lo del CUADRE, se deja ese y no se le agrega otro;
  - y no es el vigente, **en su lugar va el vigente** (igual que en el bot de
    siempre: «el archivo aparte manda»). Queda anotado en las observaciones.
- El detallado pegado termina en la hoja de su «VALOR TOTAL ORDEN DE
  SERVICIO». Lo que siga sin marca no se quita ni se mueve.

**Que sea de esa factura.** Se comprueba con lo que hay adentro:
- el número, en el PDF de la factura, en el detallado y en el XML;
- el documento del paciente (sale del XML), **página por página**. Una hoja que
  nombra a otro paciente del paquete y no al de la factura detiene el folio;
- un soporte que nombra otra factura del paquete y no esta, tampoco entra;
- un archivo cuyo nombre dice otra factura, o una carpeta de otra factura
  metida dentro, no se usan.

**Los soportes sueltos.** En la carpeta del gestor suelen quedar soportes al
lado de las carpetas, sin meter (`HUS392861-MEDICAMENTOS.pdf`). Si el nombre
dice la factura y están con el mismo responsable, se toman como de esa factura
y queda anotado. Una factura que solo tiene soportes sueltos también se arma.
Si el archivo está con **otro** responsable, no se usa y la factura queda
pendiente.

**Lo que no es PDF.** Una imagen (`.jpg`, `.png`…) deja la factura pendiente:
hay que pasarla a PDF. Un Word u otro archivo queda en las observaciones.

## Cómo arma y comprueba

1. Escribe cada archivo con otro nombre (`….armando`).
2. Lo abre y revisa:
   - que abra y tenga las páginas que debía tener;
   - que la portada esté y diga lo planeado;
   - que las páginas sean las de los originales, **una por una y en su orden**
     (por lo que dicen y por cómo se ven);
   - que el folio de la factura nombre esa factura y traiga el detallado;
   - que el XML copiado sea idéntico al original.
3. Solo si los tres pasan reciben su nombre final. Si alguno no pasa, no queda
   nada con nombre final y la factura sale como «NO PASÓ».

En el PC de cartera el antivirus abre cada archivo recién escrito y, por un
instante, Windows contesta «Acceso denegado». El bot espera y vuelve a
intentar, igual que el de siempre. Si de verdad está bloqueado —el PDF abierto
en un visor—, esa factura queda pendiente: se cierra el visor y se corre otra
vez.

En la carpeta de resultados quedan dos archivos que empiezan por punto
(`.expedientes_vistos.json` y `.expedientes_escritos.json`). Son la memoria del
bot: lo que ya miró y lo que ya dejó. **No los borre.** Sin el primero vuelve a
abrir todos los PDF; sin el segundo no reconoce como suyo lo que ya armó, y no
lo reemplaza.

## Qué mirar en el `CONTROL_EXPEDIENTES.xlsx`

- **RESUMEN**: cuántas facturas hay, cuántas en cada estado, cuántas quedaron
  completas y por qué quedaron las pendientes.
- **CONTROL**: una fila por factura. Filtre «Estado final» = PENDIENTE y lea
  «Motivo por el que quedó pendiente». «OK, CON AVISOS» quiere decir que se
  armó, pero hay algo para mirar en «Observaciones».
- **ARCHIVOS**: cada archivo de la factura —los de la carpeta del gestor y los
  de las otras carpetas—, qué es, qué trae adentro y qué se hizo con él.
- **SIN ASOCIAR**: lo que no es de ninguna factura, o no se pudo abrir.

Si el control está abierto en Excel cuando el bot termina, lo deja al lado con
la hora en el nombre (`CONTROL_EXPEDIENTES_153012.xlsx`).

## Los candados

1. **Solo escribe en la carpeta de resultados.** Todo lo que escribe pasa por
   un solo punto (`Zona`) que se niega a escribir fuera. La carpeta de
   resultados no puede estar dentro del paquete, ni el paquete dentro de ella.
2. **Los originales solo se leen.** Ni se renombran, ni se mueven, ni se abren
   para escribir. Hay una prueba que arma un paquete entero y comprueba que
   quedó idéntico, byte por byte.
3. **Simula por defecto.** Sin `--aplicar` no arma ningún folio.
4. **En los resultados no pisa lo que no dejó él.** Si alguien cambió un
   archivo de la carpeta de resultados, no lo reemplaza y lo avisa.
5. **Un PDF malo o una carpeta que no abre no tumban el lote.** Quedan
   anotados y sigue con las demás. El control se escribe pase lo que pase.

## Lo que no hace

- **No distingue dos facturas del mismo paciente** por los soportes: el
  documento es el mismo. Ahí manda la carpeta en que el gestor los dejó, y
  queda anotado en las observaciones de las dos.
- **No le inventa la portada a un PDF unido sin índice** cuando los soportes
  sueltos ya no están: no hay de dónde saber en qué página empieza cada grupo.
- **No mete imágenes ni Word.** Los avisa para que se pasen a PDF.
- **No pasa el detallado de Excel a PDF.** Eso lo hace
  `descontar_aceptado_detallado.py` con `excel_a_pdf.py`.
- **No borra nada.** Si una factura que ya estaba armada queda pendiente en
  una corrida posterior, sus archivos viejos siguen en resultados y el control
  dice «no lo use».

## Pruebas

`tests/test_tools/test_expedientes_adres.py` (109 pruebas). Arman paquetes de
mentiras con la misma forma de los de verdad y comprueban cada estado, el
orden, lo repetido, la hoja del paciente equivocado, el detallado pegado, el
XML, la segunda corrida, lo que pasa cuando algo falla y que los originales no
cambian.
