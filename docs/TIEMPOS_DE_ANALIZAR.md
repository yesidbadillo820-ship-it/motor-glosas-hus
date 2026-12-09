# En qué se va el tiempo de «Analizar» y de «⚡ Analizar todos»

**Para qué sirve.** El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la
factura de POSITIVA (163 análisis para 330 renglones) y no alcanzó a terminar antes de las
5. Para arreglarlo bien hay que saber en qué se va ese tiempo. Un comando lo lee de dos
sitios del PC del motor: las grabaciones de cada análisis y el registro.

## Lo que el motor anota

Cada análisis deja un renglón en el registro del motor (`data\servidor.log`):

```
[TIEMPOS] total=96.2s revisar=0.1s indice=0.0s soportes=41.3s folios=20.1s tarifa=0.2s ia=33.9s guardar=0.8s
```

Son solo segundos. No lleva la factura, el paciente ni el texto de la glosa.

Desde el 04-12-2026 «Re-analizar» deja el suyo, que empieza por `Re-análisis [TIEMPOS]`.
No trae `subidos`, porque ahí no se sube nada.

| Parte | Qué es |
|---|---|
| `revisar` | Las comprobaciones de antes de leer nada |
| `subidos` | Leer los PDF que subió el gestor |
| `indice` | Esperar el índice de los soportes del servidor |
| `soportes` | Leer los soportes de la factura en el servidor |
| `folios` | El mapa de folios (el «auditor forense»: otra llamada a la IA) |
| `tarifa` | Buscar el contrato, los ejemplos y la tarifa |
| `ia` | Escribir el escrito: las llamadas a la IA y los frenos del motor |
| `guardar` | Guardar la glosa y armar la respuesta |

## Cómo se lee

En el PC del motor, PowerShell normal, **sin administrador**:

```
cd C:\motor-glosas\repo
.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
```

- Sin nada más, mira los últimos 7 días. Con `--dias 2`, los últimos 2.
- Con `--desde 2026-12-01 --hasta 2026-12-01`, solo ese día entero (hora de Bogotá).
- Con `--salida "D:\USUARIO CARTERA\Documents\tiempos.txt"` deja el informe en ese
  archivo, fuera del repositorio.
- Con `--rips` al final, abre además el RIPS de las facturas a las que les faltó la fecha
  del servicio y dice por qué (bloque D).
- **Solo lee.** No abre la base del motor, no llama a la IA y no cambia nada. Las
  grabaciones se abren en solo lectura.
- No saca pacientes ni correos: segundos, cuentas, el nombre de la entidad, el tipo de
  glosa (TA, SO…) y el número de la glosa (GL-…) de las más lentas. El número de la
  factura sale solo donde hace falta para ir a buscar su RIPS: en el renglón de la fecha
  del servicio y en el bloque D.

El informe trae tres bloques, y un cuarto si se pide:

- **A) Con el renglón de tiempos:** los análisis hechos desde el 03-12-2026, con cada
  parte exacta. Sale del registro.
- **B) De antes:** los reconstruye con los renglones que el registro ya traía. Les falta
  lo que tarda guardar, que no dejaba renglón.
- **C) Lo que grabó el motor de cada análisis:** sale de las grabaciones
  (`data\grabaciones_glosas.db`), que guardan 120 días. Es el bloque que alcanza a los
  lotes viejos, como el de POSITIVA del 01-12.
- **D) Por qué faltó la fecha del RIPS** (solo con `--rips`): lo que hay hoy en la carpeta
  de cada factura a la que le faltó la fecha del servicio.

El registro alcanza poco: el arranque del motor lo borra cuando pasa de 5 MB. El 04-12-2026
en el PC solo quedaban 2 análisis. El informe dice de cuándo a cuándo va.

En los bloques A y B el informe también dice:

- **Cuántos son de «Re-analizar».**
- **Qué pasó con el mapa de folios:** quién lo hizo, cuántas veces ya estaba guardado,
  cuántas no salió y por qué, y cuántas no hacía falta (tarifas y cobertura). Leer los
  folios es otra llamada a la IA, con los PDF de la factura, y tarda 1 o 2 minutos.
- **Por qué se le pidió a la IA escribir otra vez.** El motor anota en el registro las
  reglas que el primer escrito no pasó. El informe cuenta en cuántos análisis salió cada
  una. Son nombres de reglas (`tarifa_sin_cifra`, por ejemplo), sin nada de la glosa. Si
  una regla sale en casi todos, conviene arreglar lo que se le pide a la IA para que el
  primer escrito ya la cumpla: eso ahorra una llamada por análisis.

Si el archivo de grabaciones está pero no se deja leer (ocupado o dañado), el bloque C lo
dice con el error, y los bloques A y B salen igual.

## El bloque C: las grabaciones

Desde el 28-09-2026 el motor guarda cada análisis que termina bien, para poder repetirlo
sin pagar la IA (`app/services/grabadora_glosas.py`). Con cada uno guarda cuánto tardó
escribir el escrito, y cada llamada a la IA con su papel, el modelo que contestó y lo que
tardó. De cada grabación el comando saca solo cuentas y nombres de reglas del motor: el
texto de la glosa y lo que se le mandó a la IA no se imprimen. Del archivo se leen solo
los días pedidos.

Lo que dice:

- **Cuánto tardó escribir cada escrito** (el promedio, la mitad y el más largo).
- **Cuántas llamadas a la IA hizo cada análisis**, por papel:
  - la principal;
  - el reintento por defectos: la IA escribe otra vez porque el primer escrito no pasó
    una regla del motor;
  - el refinamiento: una llamada más cuando el escrito sacó menos de 70 puntos.
- **Por qué se le pidió a la IA escribir otra vez** (desde el 04-12-2026). El pedido de
  reintento que quedó grabado trae la lista de lo que el motor mandó corregir. El comando
  dice el nombre de la regla del motor de cada cosa, y en cuántos análisis salió; y aparte,
  en cuántos el reintento se pidió por una sola regla. Si una regla sale en casi todos,
  conviene arreglar lo que se le pide a la IA para que el primer escrito ya la cumpla: eso
  ahorra una llamada por análisis.
  - El mensaje del motor puede llevar datos de la glosa, y no se imprime. Se reconoce por
    las palabras fijas con que empieza, que el comando saca del código del motor de esa
    misma carpeta.
  - «otro motivo» es una frase que el motor de hoy no escribe con esas palabras: una regla
    que cambió de texto desde que se grabó.
  - **Cómo quedaron los que se escribieron otra vez** (desde el 04-12-2026): cuántos
    quedaron LISTO y cuántos NO LISTO. Y de los que se reescribieron por
    `afirma_el_contrato_sin_fecha`, en cuántos la IA insistió y el escrito quedó NO LISTO
    por lo mismo. Si casi todos quedan LISTO, el segundo escrito solo costó tiempo. Si
    muchos quedan NO LISTO, además no sirvió.
- **La fecha del servicio** (desde el 04-12-2026). Es la del RIPS que está en la carpeta
  de la factura (P-45): cuántos análisis la tuvieron, a cuántos les faltó y de qué
  facturas. Van aparte las facturas sin la fecha en ninguno de sus análisis y las que la
  tuvieron en unos sí y en otros no.
  - Sin esa fecha el escrito no puede afirmar el contrato ni su tarifa. Si la IA lo
    afirma, el motor le pide escribir otra vez (`afirma_el_contrato_sin_fecha`).
  - Las grabaciones de antes del 25-09-2026 no traen ese dato, y no se cuentan.
  - **Los que llegaron sin número de factura** (desde el 07-12-2026): sin el número, el
    motor no busca el RIPS. El renglón dice de qué entidad son y si el texto de la glosa
    nombraba la factura: una sola, varias o ninguna. Una factura escrita sin un solo
    número («HUS») cuenta como sin número. Del texto no sale nada más.
    - Cuenta como nombrada la HUS que esté en el texto, el número rotulado como factura
      («FACTURA 582761», «FV: 582761») y, desde la segunda corrida del 07-12, el número
      que va solo en la primera celda de una fila pegada («582761<tab>CO0701…»). No cuenta
      el número que el texto rotula como CUPS ni el que escribe como plata. Son las formas
      que reconoce el rescate de la ruta (`_facturas_candidatas`), y una prueba compara las
      dos con los mismos textos.
    - **Por dónde llegaron** (desde la segunda corrida del 07-12). La grabación no guarda
      el camino: se deduce de la etapa con que llegó el análisis y de la forma del texto.
      Cada camino dice de dónde debía salir la factura:

      | Camino | Cómo se reconoce | De dónde sale la factura |
      |---|---|---|
      | «Analizar glosa», con el texto que arma la lista de conceptos de la factura | Una etapa de los botones de la página (Inicial, Ratificación, Respuesta) y el texto «… - Valor objetado: $ …» | Del campo «N° Factura», que se llena al buscar la factura |
      | «Analizar glosa», con una fila del DGH pegada (el código de glosa y el número del concepto) | Etapa de la página, el código en la primera columna y un número de 5 a 12 cifras en la segunda | Del campo «N° Factura» o del concepto guardado con ese número (PN-61). Hasta el 07-12-2026 el motor miraba ese número solo al guardar el escrito; desde la versión de ese día, también antes de buscar los soportes y el RIPS. Si uno de después llegó sin factura, el concepto no estaba en el motor, era de varias facturas o de otro código |
      | «Analizar glosa», con una fila de Excel pegada | Etapa de la página y un texto con tabuladores | Del campo «N° Factura» o de la fila pegada |
      | «Analizar glosa», con un texto pegado o escrito | Etapa de la página y cualquier otro texto | Del campo «N° Factura» o del texto pegado |
      | Una glosa guardada en el motor («Responder en Analizar», «Re-analizar» o «Rehacer») | Otra etapa: la guardada («RESPUESTA A GLOSA» en lo importado) | De la glosa guardada: si llega vacía, la glosa se guardó sin factura |
      | La importación masiva de un Excel | El texto «<código> VALOR GLOSADO <valor> …» | De la segunda columna del Excel |
      | El robot de Salud Total | La etapa «RESPUESTA GLOSA» | Del archivo de Salud Total |

      Una glosa analizada desde la página y después rehecha con «Re-analizar» lleva la
      etapa que se guardó con ella (Inicial, por ejemplo), y sale como de la página: en los
      dos casos, la factura es la que tenía el campo ese día.
- **El quality gate** (desde la segunda corrida del 07-12-2026). Si la grabación dice que
  la bandera `QUALITY_GATE_ENABLED` estaba encendida, un renglón dice en cuántos análisis,
  y cuántos de los que escribió la IA los escribió Claude, que es la IA de pago. Hasta el
  arreglo de P-295 (09-12-2026), con el gate la glosa «compleja» iba primero a Claude: toda
  la de FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la Policía, el Dispensario y las
  demás de las Fuerzas Militares, y la de las demás entidades desde $ 1 millón, ratificada
  o extemporánea, con dos códigos o más, sin código o de más de 800 letras
  (`ia_router.enrutar`). Desde ese arreglo va a Claude solo lo que iba sin el gate: el caso
  que el análisis marca como difícil y lo que el administrador pide con «IA de pago». Una
  prueba comprueba que el gate ya no manda esas entidades. Cuánto cuesta lo dice
  `tools\MEDIR_QUALITY_GATE.cmd` (guía: `docs/QUALITY_GATE_F6.md`).
- **Las respuestas que el motor ya tenía guardadas.** El motor guarda la respuesta de la
  IA para una glosa idéntica, una hora en memoria y 30 días en la base. Esa llamada queda
  grabada igual, pero contesta al instante. El comando las reconoce porque tardaron menos
  de medio segundo, y no las mete en los promedios.
- **Las que no contestaron**, con el motivo en pocas palabras (sin conexión, límite de
  uso, sin saldo, clave rechazada) y cuánto se fue en esperarlas.
- **Quién contestó cada llamada y quién escribió** (qué modelo). Si aparece un modelo que
  no es el de siempre, el de siempre no contestó y el motor pasó al siguiente de su lista.
- **Cuántos análisis hubo por entidad y por tipo de glosa** (las dos letras del código:
  TA, SO, FA…), con lo que tardó cada tipo y cuántas llamadas hizo.
- **Los lotes más grandes:** los análisis de una misma factura, uno tras otro, con menos
  de 20 minutos entre uno y el siguiente. Cuentan como un lote aunque otro gestor haya
  analizado otra factura en medio. De cada lote, cuánto duró de reloj, cuánto fue
  escribir y cuánto fue lo demás: leer los soportes, el mapa de folios, guardar y la
  página.
  - **Lo demás, por tipo de glosa y con el mapa de folios** (desde el 04-12-2026). De cada
    análisis, lo que pasó desde que terminó el anterior hasta que este empezó a
    escribirse. Las glosas de tarifas (TA) y de cobertura (CO) no llevan mapa de folios:
    si las demás tardan mucho más en empezar, lo que pesa es el mapa; si todas tardan
    parecido, pesan los soportes y guardar.
- **Los tramos seguidos** (desde el 04-12-2026): diez o más análisis de varias facturas,
  con menos de 3 minutos entre uno y el siguiente. Es el lote de una recepción, o un robot
  que vuelve a analizar. Sirve para comparar: facturas pequeñas, una glosa cada una. Si
  los analizó una persona de a uno, en «lo demás» va también lo que tardó en pasar al
  siguiente.

Lo que el bloque C no puede decir:

- **Un análisis que falló no quedó grabado.** Si en un lote hubo glosas que no se
  pudieron escribir, aquí no salen.
- **El mapa de folios no se ve con su reloj propio.** Es una llamada a la IA que se hace
  antes de escribir, y su tiempo queda dentro de «lo demás». El bloque C dice cuánto
  tardan en empezar a escribirse las que lo llevaron y las que no; el tiempo exacto del
  mapa solo sale en el bloque A.
- **Si el mapa se pidió y no salió,** el análisis cuenta como «sin el mapa», aunque sí
  gastó ese tiempo. Por eso va también la cuenta por tipo de glosa.

## El bloque D: por qué faltó la fecha del RIPS (`--rips`)

Las grabaciones dicen en qué facturas faltó la fecha, y no por qué. Eso está en los
archivos de la factura. El RIPS puede estar en dos sitios:

- **La carpeta de radicación** (el servidor de soportes). Hasta el 04-12-2026 era el
  único sitio donde lo buscaba el análisis de glosas, y abría solo el primer `.json`.
- **El servidor de facturación electrónica**, en la carpeta del mes de la factura
  (`app/services/rips_localizador.py`, del 08-09-2026). Allá lo buscaban el módulo del
  ADRES y la ficha de la Bandeja. **Desde el 04-12-2026 el análisis de glosas también
  busca allá** (más abajo, «Lo que se arregló el 04-12-2026»).

El bloque dice además si, con la versión de hoy del motor, esa factura ya tendría su fecha.

Con `--rips`, el comando toma las 8 facturas con más análisis sin la fecha y de cada una:

1. La busca en el índice de soportes que el motor guarda en el disco
   (`data\soportes_indice.json`). No recorre el servidor.
2. Lista los archivos que el índice tiene como RIPS, en el orden en que los prueba el
   motor.
3. Abre cada uno con el mismo lector del motor y dice qué trae.
4. Si ninguno da la fecha, la busca en el servidor de facturación electrónica, 6 meses a
   cada lado de la fecha del formulario (la de radicación o la de recepción, que es la
   que quedó grabada), y abre el RIPS que encuentre.

| Dice | Qué quiere decir |
|---|---|
| El índice no tiene ningún archivo de esa factura | En el servidor de soportes no hay nada con ese número, o llegó después de armado el índice |
| El índice tiene N archivos y ninguno es un RIPS | Están los PDF, y falta el `.json` del RIPS |
| da la fecha: ingreso el … | Hoy el motor sí la saca. El día del análisis no la tuvo: el archivo llegó después, o el servidor no respondió a tiempo |
| no da la fecha: … | El archivo está, y no sirve: no es un RIPS, no trae la fecha de ingreso o no cumple la Res. 2275 (dice el campo) |
| es el RIPS de otra factura | El archivo tiene el número de esta factura en el nombre y el de otra por dentro |
| se leyó en N s: el motor espera 3 s | El servidor tardó más de lo que el motor espera, y el análisis siguió sin la fecha |
| El primero no da la fecha y el 2 sí | Hasta el 04-12-2026 el motor abría solo el primero. Desde esa versión los prueba todos, y saca la fecha |
| En el servidor de facturación electrónica: `Rips_….json` (carpeta del mes …): da la fecha | El RIPS que sirve está allá. Desde el 04-12-2026 el análisis lo busca allá, y saca la fecha |
| … en un mes donde el análisis no busca (busca en …) | El RIPS está allá, pero en un mes que el análisis no mira: hay que ampliar esos meses. Es un arreglo del motor |
| En el servidor de facturación electrónica: no está (se miró de … a …) | Tampoco está allá, en esos meses |
| … no se buscó: este PC no lo tiene configurado | Falta `config\facturacion_electronica_root.txt` con la ruta del servidor |

**Los análisis que llegaron sin número de factura** (desde el 07-12-2026). Van aparte,
por la factura que nombraba el texto de la glosa (solo los que nombraban una), con lo
mismo de arriba: qué hay de ella en la carpeta de radicación y en facturación
electrónica. Y dicen por qué el motor no la tomó del texto:

| Dice | Qué quiere decir |
|---|---|
| El servidor de radicación no la tiene, y por eso el motor no la tomó del texto | Con el campo vacío, el motor toma la factura del texto solo si ese servidor tiene archivos de ella (`_factura_que_reconoce_el_servidor`, en `app/api/routers/analizar.py`) |
| … Su RIPS sí está en facturación electrónica: con el número, el motor sacaría la fecha | El RIPS existe, en el otro servidor: si el motor tomara la factura del texto, tendría la fecha |
| Hoy el servidor de radicación sí la tiene … | El día del análisis no la tomó: o el texto no la daba como la de la fila (al comienzo, en su celda o rotulada), o los archivos llegaron después |

Si a todos los que les faltó la fecha llegaron sin número de factura y con un texto que
no nombraba una sola, el bloque D lo dice así: no hay factura que buscar, y por dónde
llegaron está en el bloque C. Hasta la segunda corrida del 07-12 decía «en esos días no le
faltó a ninguna factura», con 35 análisis sin la fecha.

- Mientras abre los archivos avisa cuál va abriendo. Si un servidor no responde, espera
  30 segundos por archivo y sigue.
- Si la carpeta de radicación ya da la fecha, no busca en el otro servidor.
- Usa el lector de RIPS del motor, así que corre con el Python del motor
  (`venv\Scripts\python.exe`). El lanzador ya lo escoge.
- De un RIPS que no cumple la estructura sale solo el nombre del campo, no su valor.
- Si el índice está en otra parte: `--indice "D:\...\soportes_indice.json"`.

## La medida de partida: el 01-12-2026, en el PC

Yesid corrió el comando el 04-12-2026 con las grabaciones del 01-12, el día del lote de
POSITIVA. Ese día el motor todavía leía enteros todos los soportes en cada glosa.

| Qué | Cuánto |
|---|---|
| Análisis grabados ese día | 239: 149 del Dispensario, 85 de POSITIVA y 5 de otras |
| Escribir cada escrito | 18,1 s en promedio; el más largo, 1 min 50 s |
| Llamadas a la IA | 2,1 por análisis: 499 en total |
| La principal | 8,8 s cada una |
| El reintento por defectos | En 203 de los 239 análisis (85 %); 246 llamadas de 7,3 s |
| El refinamiento | En 17 análisis (7 %) |
| Quién contestó | Groq, en las 499; 19 con el modelo de respaldo |
| Glosas de tarifas (TA) | 199 de las 239 |
| El lote de POSITIVA | 85 análisis en 2 h 12 min: 1 min 34 s cada uno |
| De ese minuto y medio | Escribir, 19,3 s. Lo demás, 1 min 15 s: el 80 % |

Lo que dice:

- **El 80 % del lote no fue la IA escribiendo.** Fue lo de antes y lo de después: buscar
  y leer los soportes, el mapa de folios y guardar. Ese día no se podía saber cuánto de
  cada cosa.
- **La IA casi siempre escribió dos veces.** De los 72 minutos de escritura del día, 30
  fueron reintentos.
- La IA no falló ni una vez, y contestó rápido.

### Por qué escribió dos veces (04-12-2026, 1:15 p. m.)

Yesid volvió a correr el comando con la versión que dice la regla. De los 203 análisis en
que se pidió escribir otra vez:

| Regla del motor que no pasó el primer escrito | En cuántos | Sola |
|---|---|---|
| `afirma_el_contrato_sin_fecha` | 154 | 79 |
| las de la revisión de citas | 68 | 23 |
| `tarifa_sin_cifra` | 28 | 3 |
| `entidad_no_mencionada` | 15 | |
| `no_contesta_la_objecion` | 12 | |
| `tarifa_propia_con_contrato` | 11 | |
| `sin_argumento` | 9 | |
| las demás (cinco reglas) | 24 | |

En 109 de los 203 el pedido fue por una sola regla.

- **La primera regla es la que pesa.** Salta cuando a la factura le falta la fecha del
  servicio y el escrito afirma el contrato o su tarifa. La fecha del servicio es la del
  RIPS de la carpeta de la factura (P-45, Yesid, 28-10-2026).
- **Por qué la IA lo afirma:** sin el RIPS, el primer pedido le sigue dando la ficha del
  contrato y su tarifa, y el molde del escrito trae la frase «…CONFORME A LA TARIFA
  PACTADA DE […] EN EL CONTRATO […] VIGENTE ENTRE…». El aviso de no afirmarlo llega solo
  en el segundo pedido. Comprobado en el código y con el detector del motor.
- **Qué hacer con eso es la pregunta P-185**, que decide Yesid.
- **Sin comprobar:** por qué faltó la fecha en esas facturas. Para eso es el bloque D. Lo
  que se sabe: el análisis de glosas buscaba el RIPS solo en la carpeta de radicación, y
  el RIPS de cada factura vive además en el servidor de facturación electrónica.
- **El mapa de folios no pesa.** En el lote de POSITIVA, lo demás tardó 1 min 14 s con el
  mapa (28 análisis) y 1 min 16 s sin él (56).
- **Varios a la vez sí ayuda.** Dos facturas analizadas al tiempo: 34 análisis en 34 min
  20 s, a 1 min 2 s cada uno; una sola, 47 análisis en 53 min 17 s, a 1 min 10 s.

## Lo que se arregló el 04-12-2026: de dónde sale la fecha del servicio

Yesid ya lo había dicho el 03-11-2026 (G-10 del registro): «serian que escaneara los rips
de esta ruta», la del servidor de facturación electrónica. La ficha de la Bandeja leía el
RIPS de allá desde ese día. El análisis de la glosa, no.

- **Ahora el análisis busca el RIPS en los dos servidores.** Primero en la carpeta de
  radicación, como siempre. Si ahí no hay uno que dé la fecha, en el servidor de
  facturación electrónica.
- **En la carpeta de radicación prueba todos los `.json`,** y no solo el primero por
  nombre. Antes, un `.json` que no era el RIPS dejaba la factura sin fecha con el RIPS al
  lado.
- **En el otro servidor va directo a la carpeta de la factura,** sin recorrerlo. La busca
  en los meses que dicen las fechas del formulario: el de la radicación, los dos de antes
  y el siguiente; y desde la recepción de la glosa, hasta cuatro meses atrás. Es la misma
  regla de la ficha de la Bandeja.
- **Un servidor que no responde no deja el análisis esperando:** 3 segundos como mucho por
  servidor, y durante dos minutos no se le vuelve a preguntar. Cada servidor tiene su
  corte: si uno se cae, las facturas del otro siguen teniendo su fecha.
- **El gestor ve de dónde salió.** En «Revisado»: «La fecha del servicio la tomé del RIPS
  de la factura, en el servidor de facturación electrónica: … (`Rips_….json`, la fecha)».
- **Lo que no cambia:** la fecha del servicio sigue siendo solo la del RIPS (P-45). Si la
  factura no tiene RIPS en ninguno de los dos servidores, todo sigue como antes, y qué
  hace el motor en ese caso es la pregunta P-185.
- **Sin comprobar:** en el PC. Se comprueba con el bloque D y analizando una glosa de una
  factura de esas.

## Lo que mostró el PC el 07-12-2026 (el bloque D con las grabaciones del 01-12)

Yesid corrió `--rips` con el 01-12. De los 239 análisis, a 235 les faltó la fecha:

- **POSITIVA, HUS0000573099 (85 análisis), y SALUD MÍA, HUS0000577180 (1):** el RIPS
  está en el servidor de facturación electrónica. El arreglo del 04-12 ya lo busca allá:
  un análisis nuevo de esas facturas tendría la fecha.
- **148 del Dispensario llegaron sin número de factura.** Sin él, el motor no busca el
  RIPS. Desde el 07-12 la medición dice si el texto de la glosa nombraba la factura y, con
  `--rips`, si esa factura tiene RIPS y dónde (arriba, en el bloque D).
- **Uno de FAMISANAR llegó con «HUS» en el campo.** El motor la tomó por factura y buscó
  el RIPS de «HUS». **Arreglado el 07-12:** una factura sin un solo número va como vacía,
  y el motor la toma del texto de la glosa (`GlosaInput.factura_sin_numero_es_vacia` y
  `_analizar_impl`; prueba: `tests/test_api/test_factura_sin_numero.py`).
- **Por mirar, la HUS0000573099:** su RIPS dice que la primera atención fue el
  17/10/2024, y está en la carpeta de octubre de 2026. En una cuenta ambulatoria, la
  fecha del servicio es la primera fecha de atención del RIPS: o la factura junta
  servicios de dos años, o una fecha está mal escrita. Con esa fecha el motor escoge el
  contrato de 2024.

### La segunda corrida del 07-12-2026 (con el #1440 desplegado a las 11:15)

Yesid volvió a correr el 01-12 y corrió del 05-12 al 07-12, los dos con `--rips`:

- **El 01-12:** en ninguno de los 148 del Dispensario el texto de la glosa nombraba la
  factura (la medición lo decía mal escrito: «nombraba ninguna en 148»).
- **El 07-12, hasta las 11:20:** 50 análisis. A 35 les faltó la fecha, todos sin número de
  factura (FAMISANAR 34 y el Dispensario 1), y el texto de ninguno nombraba la factura. El
  bloque D decía «en esos días no le faltó a ninguna factura». Los 15 de SALUD TOTAL, con
  el texto del motor, sí tuvieron la fecha.
- **Claude escribió 22 de los 35** que escribió la IA, con 35,5 s por llamada (Groq tardaba
  8,8 s el 01-12), y ninguno tuvo «reintento por defectos». No se cambió la IA principal:
  es la semana del quality gate (P-295, encendido el 02-12). El gate manda primero a Claude
  toda glosa de FAMISANAR, y hace él mismo los reintentos, que quedan grabados como
  llamadas principales. La guía de F6 no decía lo de las entidades: ya lo dice.
- **Lo que no se sabía, y ahora sí lo dice la medición:** por dónde llegaron los que no
  traían factura y si la bandera del gate estaba encendida. Con eso se sabe de dónde
  debía salir la factura de esos 34 de FAMISANAR.

## Lo que ya se arregló (03-12-2026)

Cada glosa de una factura lee los mismos soportes del servidor, hasta cinco. El motor
sacaba el texto de **todas** las hojas de cada uno y se quedaba con unas 7.000 letras: las
dos primeras hojas, el comienzo de las del medio y las dos últimas.

- **Ahora lee solo las hojas que usa.** Con un PDF armado de 300 hojas, pasó de 24
  segundos a 0,4. El texto que sale es el mismo, letra por letra.
- **Lo que ya leyó de un archivo no lo vuelve a leer** mientras el motor esté prendido. La
  segunda glosa de la factura ya no paga esa lectura. Si el archivo cambia en el servidor,
  se lee el nuevo.
- **El OCR que ya respondió tampoco se repite.** Lo que salió vacío y el OCR que no
  respondió sí se vuelven a intentar.

Cuánto baja de verdad en el PC depende de los soportes de cada factura: lo dice la parte
`soportes` del informe.

## Lo que falta decidir, con el informe en la mano

- **Varios análisis a la vez.** No se hizo todavía. Si Groq contesta «límite de uso», el
  motor pasa al modelo siguiente de su lista y el escrito lo hace ese otro modelo: con
  varios a la vez eso pasaría más. El informe dice cuánto pesa la IA y qué modelos están
  contestando.
- **El mapa de folios** se pide una vez por cada glosa distinta de la factura (las de
  tarifas y de cobertura no lo piden). Si la parte `folios` pesa mucho, se puede pedir una
  sola vez por factura; eso cambia lo que recibe la IA y hay que probarlo con casos
  reales.
- **Escribir sin IA las glosas de tarifa que traen sus cifras.** El texto que va para la
  entidad lo decide Yesid.
