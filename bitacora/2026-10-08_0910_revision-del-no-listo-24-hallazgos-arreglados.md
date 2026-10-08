### La revisión del cambio «lo que falta completar no es NO LISTO»: 24 hallazgos arreglados (08-10)

**Qué pasó:**
- El cambio del 07-10 (PR #923) se revisó en contra con 4 revisores, cada uno
  con su frente, y un escéptico por frente que intentaba tumbar cada hallazgo:
  - el papel que va a la entidad;
  - el veredicto;
  - la pantalla;
  - las herramientas y las pruebas.
- Quedaron **24 hallazgos confirmados** y 1 descartado.
- Yesid fusionó el #923 mientras la revisión corría. Los arreglos van en un
  cambio nuevo.

**Los dos que importaban de verdad:**
1. **El papel radicable podía salir sin el escrito.** El Excel y el PDF que van
   a la entidad quedaban con la tabla y el título, y nada debajo. Pasaba en
   dos casos:
   - en el texto fijo del Dispensario, cuando el escrito «pide menos plata»
     de la que la entidad ya reconoció;
   - cuando el escrito traía por casualidad las palabras de un aviso del
     motor («LA ENTIDAD AFIRMA SIN PROBAR…»).

   Arreglo, en dos partes:
   - el recuadro del escrito nunca se borra entero;
   - el aviso del Dispensario ya no va dentro del escrito.
2. **Una glosa que no es de tarifa, sin fecha y con el contrato vencido salía
   «✓ VALIDADO».** Contradecía la regla de Yesid del 05-10 (GL-4895): «sin
   fechas, el documento no sale validado». Arreglo: el aviso de la fecha que
   falta sale en todas las causales, no solo en las de tarifa. El escrito
   queda «LISTO — antes de radicar, complete la fecha».

**Los demás:**
- **Tarifa, cuando la cuenta del contrato le da la razón a la entidad:**
  vuelve a ser NO LISTO, como antes del 07-10. Ayer quedaba como «falta un
  dato», con un aviso que decía, falsamente, que el motor no había podido hacer
  la cuenta.
- **Factura de compra sin fecha:** vuelve a NO LISTO. Sin la fecha no se sabe
  si regía la Res. 1885, y el escrito la cita.
- **El aviso de la cuenta de tarifa** ya no sale reescrito como «un CONTRATO QUE
  RIGIÓ LA RELACIÓN ENTRE LAS PARTES».
- **El piloto automático**, ante un dato pendiente, ahora dice «Antes de
  radicar, complete: …». Antes decía «el motor no deja radicar» y se ponía en
  rojo.
- **La repetición de glosas grabadas** ya no cuenta un dato que falta como
  empeoramiento.
- **Más recuadros para el auditor que ya no llegan a la entidad:**
  - «LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD… el motor no recomienda
    defender el 100 %», que era una confesión ante la entidad;
  - cobro doble;
  - aceptación parcial declarada;
  - glosa que supera lo facturado;
  - la cuenta SOAT;
  - devolución;
  - códigos sin procesar;
  - Quality Gate;
  - la nota que remitía a un aviso que ya no aparece.
- **El botón «📄 PDF» del detalle de la glosa** imprimía el dictamen crudo, con
  todos los avisos, bajo el membrete del hospital. Ahora baja el mismo PDF
  radicable del servidor.
- **La pantalla:**
  - «REVISE» manda sobre «LISTO» cuando las citas no se revisaron;
  - en el lote, cada concepto confirma sus propios datos pendientes;
  - la tarjeta del lote ya no promete «listo para radicar» cuando hay datos
    por completar.
- **La herramienta de medición:**
  - nunca escribe dentro del repositorio;
  - su sello dice si se midió código sin commitear;
  - en Windows conecta con un bucle que sí se puede cortar y escribe en UTF-8;
  - ya no da la alarma falsa por la base del motor que está corriendo.
- **Las pruebas:**
  - una nueva protege de verdad el freno de la GL-4895;
  - otra fuerza al piloto a partir de «enviable».
- **La bitácora del 07-10:** se corrigieron dos números.

**La medición sin IA, otra vez** (58 casos, la IA de prueba que contesta la
objeción):

| | NO LISTO | Listos con un dato | Listos sin pendientes | Error esperado |
|---|---|---|---|---|
| Antes del 07-10 | 51 | — | 6 | 1 |
| 07-10 | 2 | 44 | 11 | 1 |
| Hoy | 2 | 49 | 6 | 1 |

- Los 2 NO LISTO son los casos armados a propósito sin entidad.
- Los 5 que pasan de «listos sin pendientes» a «listos con un dato» son los
  que ahora piden la fecha.
- Los datos pendientes: el soporte, 46; la fecha, 18; la cuenta de tarifa, 13.
- Con la IA de prueba que no contesta la objeción siguen saliendo 13 NO LISTO.

**Pruebas:**
- `tests/test_services/test_la_revision_del_no_listo.py`: 35 nuevas.
  - 31 fallan con el código de ayer.
  - Las otras 4 son de control y de protección: lo que tenía que seguir
    igual, y el freno de la GL-4895.
- 3 pruebas viejas al día.
- 2 de la factura de compra vuelven a lo de antes del 07-10.

**Lo que se vio y no se tocó:**
- La advertencia de la Resolución 100 (zona gris del anexo, `maos`) va dentro
  del escrito y llega a la entidad. Además dice «confirmá» (voseo). Ya pasaba
  antes.
- La etiqueta «Revise» tiene poco contraste: 3,71, cuando el mínimo es 4,5.
- «Nota: Generado con asistencia de IA. Verificar antes de radicar ante la
  EPS.» sigue en el papel. Lo decide Yesid.

**La batería de verdad del 08-10** (`BATERIA_IA_20261008_b2.xlsx`, que mandó
Yesid; 78 escritos con Groq, 30 minutos):

- Salieron **73 de 78 NO LISTO**, pero **con el código de antes del #923**. Se
  nota en tres cosas:
  - la hoja «Escritos» no trae la columna nueva;
  - sale el motivo viejo «el documento trae instrucciones para el auditor»;
  - sale el título viejo de tarifa.

  El #923 se fusionó a las 8:26 y la corrida empezó a las 9:01: hay que
  revisar por qué el autodespliegue no lo bajó (`data\autodeploy.log`).
- Con las reglas nuevas, **35 de esos 73 pasarían a «listo con un dato»**. Es
  una estimación sobre los motivos del Excel, no una corrida.
- **Los defectos de verdad que quedan:**
  - **26 escritos con citas literales inventadas** (49 citas): la IA pone entre
    comillas un supuesto texto de una ley o de una cláusula, como «ARTÍCULO 48
    DE LA LEY 100 DISPONE QUE…» o «LAS TARIFAS VIGENTES… SON DE OBLIGATORIO
    CUMPLIMIENTO»;
  - 18 de tarifa sin la cuenta;
  - 4 que dicen lo que contiene un documento no adjuntado;
  - 3 sin entidad identificada;
  - 2 que no contestan lo objetado;
  - 1 que niega el cobro doble sin prueba;
  - 1 que dice que adjunta documentos y el expediente está vacío.
- **La causa probable de las citas inventadas** es una contradicción del
  prompt. La regla 8.duodecies y la de los chevrones prohíben poner entre
  comillas un texto que la IA no tiene delante, y el formato del argumento
  (`glosa_ia_prompts.py`, «Cuando cites un artículo o sentencia, incluye UNA
  frase literal entre comillas…») se lo exige. Es la decisión D7 del plan:
  queda para Yesid.

**D7, decidido por Yesid el 08-10: entre comillas, solo lo que el motor le
entrega a la IA.**
- Se quitó del formato del argumento la orden «incluye UNA frase literal entre
  comillas».
- Las demás reglas dicen ahora lo mismo:
  - la de las normas: solo si el texto está al pie de la letra en el bloque de
    normativa literal o en el marco normativo; de memoria, nunca;
  - la de las cláusulas: la única excepción es el bloque de cláusulas
    literales;
  - la del modo blindaje de la calibración.
- Si el texto no está, la IA nombra la norma y explica lo que dice, sin
  comillas.
- Esto solo se puede medir con la IA de verdad: hay que repetir la batería en
  el PC.
- **Por qué la batería del 08-10 corrió con el código viejo** (registro del
  autodespliegue que mandó Yesid): la batería ocupaba el motor desde las 9:01.
  El autodespliegue esperó un hueco hasta 60 minutos y aplicó el #923 a las
  9:29, con la corrida ya a la mitad. Además el registro dice que no pudo
  preguntarle a GitHub por la revisión automática («sin internet, sin
  llave…»): revisar `data\github_token.txt` en el PC.

#### PENDIENTE

- **Yesid:**
  - correr la batería de verdad en el PC
    (`cd C:\motor-glosas\repo` y `.\tools\PROBAR_IA_NUEVA.cmd`, sesión
    normal);
  - correr la medición gratis
    (`.\venv\Scripts\python.exe tools\medir_bateria_sin_ia.py --texto contesta`).
- **Decisiones de Yesid:**
  - la nota «Generado con asistencia de IA» en el papel;
  - ¿mover a «falta un dato» alguno de los motivos que siguen como NO LISTO?
- **La advertencia de la Resolución 100** dentro del escrito.
- **D7:** hecho (ver arriba). Falta medirlo con la batería de verdad, cuando el
  PC tenga el #928 (el #927 se fusionó un momento antes de que se subiera el
  D7, así que el D7 va en un PR aparte): fusionarlo, esperar a que el autodespliegue lo baje (sin la
  batería corriendo) y entonces correr `.\tools\PROBAR_IA_NUEVA.cmd`.
- **El PC:** confirmar que bajó el #927 y el #928 antes de la próxima corrida.

#### LO QUE SIGUE

- Con el Excel de la batería de verdad, atacar los defectos reales que sigan
  saliendo.
- El incremento 2: que el motor escriba el encabezado, los términos y la
  petición, y que el prompt baje a unos 4.000 a 7.000 caracteres.

#### CHANGELOG

- `html_a_texto`:
  - `_contiene_el_escrito` reconoce el recuadro del escrito («white-space:
    pre-wrap») y nunca lo borra;
  - 9 títulos más en `_CUADROS_DE_TRABAJO`.
- `glosa_service`:
  - el aviso del Dispensario «pide menos» se pega fuera del escrito;
  - el aviso de la fecha sale en todas las causales;
  - el recuadro rojo «EL MOTOR HIZO LA CUENTA…» vuelve cuando la cuenta
    favorece a la entidad;
  - el aviso de la cuenta de tarifa ya no dice «contrato vigente»;
  - el piloto recibe los datos aparte;
  - `refinar_dictamen` corta también en «RELACIÓN DE SOPORTES».
- `marcas_de_bloqueo`: el título viejo de tarifa vuelve a ser un defecto.
- `auto_pilot_decision.frenar_por_bloqueo(…, datos=)`.
- `repeticion_glosas._bloqueos`: solo cuenta los defectos.
- `factura_de_compra`: la fecha vuelve a `confirmar`.
- `static/index.html`:
  - sello;
  - escuchador del lote;
  - tarjeta del lote;
  - `imprimirDictamenModal` → `descargarPdfRespuesta`.
- `tools/medir_bateria_sin_ia.py`:
  - `--salida` validada antes de crear nada;
  - `_commit` con huella de los cambios sin commitear;
  - `archivos_del_repo` con `git ls-files`;
  - bucle de selector en Windows;
  - UTF-8.
