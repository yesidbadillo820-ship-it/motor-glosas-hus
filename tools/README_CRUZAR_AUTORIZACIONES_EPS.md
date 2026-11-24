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
| LA AUTORIZACIÓN ES DE OTRO SERVICIO | rojo | El número está en el PDE, pero allí autoriza otro código. También la consulta de urgencias de especialista (890750, 890793, 890783…) cobrada con la autorización de urgencias por medicina general (890701): es hallazgo (CA-02, la decidió Yesid el 24-11-2026). |
| EL PDE ES DE OTRO PACIENTE | rojo | El documento del PDE no es el del RIPS. |
| SIN AUTORIZACIÓN EN EL RIPS | rojo | El servicio va sin autorización en el RIPS, y el PDE sí trae una para ese código. Si el PDE tampoco la trae (casi todo lo de adentro de una hospitalización), no es hallazgo: se cuenta en el RESUMEN (CA-01, la decidió Yesid el 24-11-2026). |
| AUTORIZACIÓN PARECIDA EN EL PDE | amarillo | En el PDE hay un número que difiere en una o dos cifras del RIPS. Casi siempre es el OCR; puede ser un error de digitación. Se mira el PDE. También la del PDE que difiere en una cifra de la que el RIPS usa y termina igual: la misma, leída distinto en otra hoja. |
| INSUMO O MEDICAMENTO CON LA AUTORIZACIÓN DE OTRO SERVICIO | amarillo | Un insumo o medicamento cobrado con la autorización de un procedimiento que el PDE sí autoriza (CA-01). |
| NO SE LEYÓ LA CANTIDAD AUTORIZADA | amarillo | El PDE trae el servicio con esa autorización, pero no se leyó cuánto, y el RIPS cobra más de uno. |
| NO SE LEYÓ QUÉ AUTORIZA | amarillo | El número está en el PDE, pero su tabla no se pudo leer. |
| NO SE PUDO VERIFICAR | amarillo | No hay PDE, o no se leyó ningún número en él. Si ninguna hoja trae el número del RIPS, la nota lo dice. Si el PDE trae solo la solicitud de autorización del hospital («SOLICITUD DE AUTORIZACIÓN DE SERVICIOS DE SALUD») y no la respuesta de la EPS, también lo dice: así venía HUS575718 el 24-11-2026. |

Los números se comparan por sus **últimos 9 dígitos**, como en AUDITAR_DEV_EPS:
«(POS - 13484) P016-322478283» y «322478283» son el mismo.

## Las formas del PDE

La corrida real del 24-11-2026 (38 facturas) mostró que el PDE de NUEVA EPS no
viene de una sola forma:

1. **La vieja, casi siempre escaneada:** «CODIGO | CANT | DESCRIPCION» y cada
   servicio en un renglón.
2. **La nueva, en PDF con texto:** «Código / Cantidad / Descripción Servicio», y
   el código, la cantidad y la descripción cada uno en su renglón.
3. **Las estancias, sin tabla, en una frase:** «Estancia de 10 día por
   INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE [129A02]». De ahí
   salen los días y el código; es lo que deja ver los días partidos en dos
   autorizaciones.

Además:

- **La tabla solo se lee debajo de su encabezado.** Leída desde arriba, el bot
  tomaba por un servicio el NIT del hospital, el diagnóstico o el valor de la
  lista de chequeo de la factura.
- **La tabla termina en el pie de la autorización o en el título del
  formulario.** En la capa de texto que deja la aplicación de escaneo, la tabla
  sale arriba y el formulario debajo.
- **La misma autorización impresa varias veces no suma:** el mismo código con la
  misma cantidad cuenta una vez.
- **Solo valen números de 9 cifras;** «438101» venía en el nombre de un archivo.
- **Una hoja que dice «N° Autorización:» sin número legible es otra
  autorización**, no la continuación de la anterior.

## Reconocer el servicio por su descripción

El OCR daña más el código que la descripción («820344» por 890344, «E9224» por
890247). Cuando el código no cuadra, el servicio se reconoce por su nombre en el
catálogo CUPS del motor (`app/data`) o por el que trae el RIPS:

- se toleran pocos errores, una letra de cada ocho;
- no vale si otro código del catálogo que empieza igual encaja igual o mejor y
  es más largo («…ENDOCRINOLOGIA» frente a «…ENDOCRINOLOGIA PEDIATRICA»), o si
  encaja mejor («…PEDIATRIA» frente a «…PSIQUIATRIA»).

En la corrida real se reconocieron así 12 servicios, y los 12 eran los del RIPS.
La hoja AUTORIZACIONES PDE lo dice: «820344 (es el 890344, por la
descripción)».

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

- **Pruebas:** 86, con datos armados en la forma de las hojas reales. Una corre
  el camino entero con Tesseract de verdad, sobre un PDE escaneado de prueba con
  los 5 días de estancia (3 + 2); se salta en un equipo sin Tesseract.
- **Con los PDE de verdad (corrida del 24-11, 38 facturas).** La primera
  versión casi no leía las tablas (15 renglones en 38 PDE), porque solo conocía
  la forma vieja. La corrida oficial en el PC, con la versión del PR #1265, dio:
  - 18 facturas en OK, 6 para mirar a ojo y 13 con hallazgos;
  - una sin verificar: su PDE trae solo la solicitud de autorización del
    hospital, no la autorización;
  - 44 renglones en HALLAZGOS. Los 36 rojos se revisaron uno por uno contra el
    texto del PDE.

  Entre ellos están los días de estancia partidos, como los pidió Yesid: 6
  facturas con más días cobrados que los autorizados con ese número.
- **Después de esa corrida** se arreglaron tres cosas del informe:
  - la nota de la solicitud sin autorización;
  - la cantidad de un hallazgo que junta renglones repetidos: es la suma, la
    misma que dice el detalle;
  - la cantidad vacía, y no 0, cuando no se leyó la tabla.

  Pasado por lo que leyó el PC, el código nuevo cambia solo esos 3 renglones de
  los 44.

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
