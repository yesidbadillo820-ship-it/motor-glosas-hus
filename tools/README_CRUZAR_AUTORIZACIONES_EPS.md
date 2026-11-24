# CRUZAR AUTORIZACIONES NUEVA EPS — el PDE contra el RIPS, servicio por servicio

## Para qué es

Lo pidió Yesid el 24-11-2026, con 38 facturas de NUEVA EPS:

> «si esta el numero de autorización como en la imagen, compararlo con lo que
> se tiene en el rips y que la autorizacion concuerde con la del servicio,
> porque por ejemplo hay vecess que dan 5 dias de estancia pero dan 3 dias con
> un coodigo de autorizacion y dan 2 con otro numero pero en los rips solo
> colocan el de un solo codigo entonces es verificar y hacer un informe en
> excel de todos estos hallazgos»

AUDITAR_DEV_EPS ya compara los números de autorización del PDE con los del
RIPS. Este bot va un paso más allá: lee **qué autoriza** cada número (la tabla
CODIGO / CANT / DESCRIPCION del PDE) y lo compara con cada servicio del RIPS,
con su código y su cantidad.

## Cómo se corre (PC de cartera, sesión normal, sin administrador)

```
cd C:\motor-glosas\repo
py tools\cruzar_autorizaciones_eps.py --limite 3 --trabajadores 5 --facturas HUS561042 HUS562297 HUS562784
```

- **Primero el piloto** (`--limite 3`): se mira el Excel y, si cuadra con los
  PDE, se corre la lista completa sin `--limite`.
- `--lista "D:\...\facturas.txt"`: las facturas en un archivo, una por renglón
  (también sirven separadas por espacios o comas, y con o sin ceros:
  `HUS0000561042`).
- `--trabajadores 5`: cuántos PDE se leen a la vez. Con 5 anduvo bien el PC de
  cartera el 06-10-2026; con 7, Tesseract se quedaba sin memoria.
- `--sin-relectura`: no relee los PDE donde faltó algo. Va más rápido, pero
  encuentra menos.
- `--base` (por defecto `\\Prime\radicacion_2026`) y `--salida` (por defecto
  `D:\USUARIO CARTERA\Documents\NUEVA EPS AUTORIZACIONES <DD-MM-AAAA>\`).

La carpeta de radicación **solo se lee**: el bot nunca escribe en ella. Al lado
del Excel deja `cruce_autorizaciones_cache_lectura.json`, con el texto que sacó
el OCR. Si la corrida se corta o se vuelve a correr, no repite la lectura. Ese
archivo se puede borrar: el bot vuelve a leer todo.

## Qué deja

`CRUCE_AUTORIZACIONES_NUEVA_EPS_<DDMMAAAA>.xlsx`, con estas hojas:

| Hoja | Qué trae |
|---|---|
| **RESUMEN** | Una fila por factura: estado, hallazgos en rojo y en amarillo, las autorizaciones del RIPS y las del PDE, la carpeta y los archivos usados, y las notas. |
| **HALLAZGOS** | Un renglón por cada cosa que no cuadra, con el detalle en palabras. |
| **SERVICIOS RIPS** | Cada servicio del RIPS con su autorización, las del PDE para ese código y su estado. |
| **AUTORIZACIONES PDE** | Lo que se leyó en el PDE: archivo, hoja, número, fecha, paciente, código, cantidad, si el RIPS lo usa y **cómo se leyó**. Sirve para comprobar cada hallazgo contra el PDF. |
| **LEEME** | Cómo se lee el archivo. |

## Los hallazgos

| Hallazgo | Color | Qué quiere decir |
|---|---|---|
| CANTIDAD MAYOR A LA AUTORIZADA | rojo | El RIPS cobra con ese número más de lo que el PDE autoriza. Si el resto está autorizado con otro número que el RIPS no usa para ese código, lo dice. Es el caso de los 5 días de estancia. |
| AUTORIZACIÓN DEL PDE QUE NO ESTÁ EN EL RIPS | rojo | El PDE trae un número que ningún servicio del RIPS usa. |
| LA AUTORIZACIÓN DEL RIPS NO ESTÁ EN EL PDE | rojo | Ni ese número ni uno parecido que autorice ese código. |
| LA AUTORIZACIÓN ES DE OTRO SERVICIO | rojo | El número está en el PDE, pero allí autoriza otro código. |
| EL PDE ES DE OTRO PACIENTE | rojo | El documento del PDE no es el del RIPS. |
| SIN AUTORIZACIÓN EN EL RIPS | rojo o amarillo | Rojo si el PDE sí trae una para ese código; amarillo si no (urgencias, por ejemplo, no la necesita). |
| AUTORIZACIÓN PARECIDA EN EL PDE | amarillo | En el PDE hay un número que difiere en una o dos cifras del RIPS. Casi siempre es el OCR; puede ser un error de digitación. Se mira el PDE. |
| NO SE LEYÓ QUÉ AUTORIZA | amarillo | El número está en el PDE, pero su tabla no se pudo leer. |
| NO SE PUDO VERIFICAR | amarillo | No hay PDE, o no se leyó ningún número en él. |

Los números se comparan por sus **últimos 9 dígitos**, como en AUDITAR_DEV_EPS:
«(POS - 13484) P016-322478283» y «322478283» son el mismo.

## Cómo lee el PDE

Casi todos los PDE están escaneados, así que se leen con OCR (Tesseract, en
inglés, como está instalado en el PC). Todo esto se midió el 24-11-2026 con la
imagen que mandó Yesid y con una hoja de prueba, de la misma forma, escaneada:

1. **Primera lectura: 200 dpi, la hoja como una columna** (`--psm 4`). Es la
   única que leyó la tabla de un solo renglón. La lectura automática, la del
   bot de devoluciones, partía esa tabla por columnas y perdía la cantidad.
2. **Búsqueda del número del RIPS en la hoja.** Encuentra el número aunque el
   OCR lo haya leído con letras (B por 8, S por 5, O por 0), lo haya partido o
   le haya pegado basura al final. En la imagen del 24-11, el resaltador sobre
   el número salía como «12» o «18» detrás de él, y el número quedaba corrido.
   **Nunca cambia una cifra por otra**: así no confunde dos autorizaciones
   seguidas, como la 322478283 de 3 días y la 322478284 de 2 días.
3. **Relectura, solo de los PDE donde faltó algo** (ningún número, un número
   sin tabla o un número del RIPS que no salió), de dos formas más:
   - 300 dpi, la hoja como un solo bloque (`--psm 6`): fue la única que sacó
     el número de la imagen real;
   - 200 dpi automática (`--psm 3`): la del bot de devoluciones, que el 06-10
     leyó bien el número en el 89 % de 1.569 PDE.
4. **De cada hoja se usa lo mejor de las lecturas:** el número de la que lo
   halló y la tabla de la que la leyó. Si la hoja trae varias autorizaciones,
   no se mezclan lecturas, para no pegar un renglón a la autorización que no
   es. Las lecturas nunca se suman: un mismo renglón contaría dos veces.
5. **El código como lo deja el OCR:** «$12101» es S12101, y una O o una l
   entre cifras son 0 y 1.

La columna **CÓMO SE LEYÓ** de la hoja AUTORIZACIONES PDE dice si el número
salió de la lectura directa o buscando el del RIPS, y si se usó la relectura.

## Lo que está probado y lo que no

- **Probado:** 64 pruebas con datos armados. Una de ellas corre el camino
  entero con Tesseract de verdad sobre un PDE escaneado de prueba con los 5
  días de estancia (3 + 2), y da el hallazgo en rojo con su explicación. Se
  salta en un equipo sin Tesseract.
- **Con la imagen real del 24-11** (una captura de pantalla): el número sale
  con la relectura; la tabla no, porque en la captura la letra mide unos 5
  píxeles. **Falta el piloto con los PDE de verdad en el PC**: es el que dice
  si la tabla se lee bien en los escaneos reales.

## Archivos

- `tools/cruzar_autorizaciones_eps.py`: el bot.
- `tools/auditar_devoluciones_eps.py`: de ahí usa la búsqueda del paquete en la
  radicación, el OCR, el caché y la lectura del RIPS. El 24-11 se le agregó, sin
  cambiar lo que ya hacía:
  - el modo de Tesseract (`config`);
  - el separador de hojas;
  - la cantidad, el nombre y la fecha de cada servicio del RIPS;
  - `autorizaciones_en`, que dice dónde está cada número en la hoja.
- `tests/test_tools/test_cruzar_autorizaciones_eps.py`: las pruebas.
