### Prueba y error de Validadores: RIPS y ADRES (11-11)

**Lo que pidió Yesid el 11-11-2026:** «dale, siga con Validadores». Es el botón
número trece de la prueba y error del menú (5 · Facturas nuevas), con sus dos
pestañas: «RIPS» y «ADRES (FURIPS)». **Esto es solo la evaluación: no se cambió
nada del motor.** Los arreglos van después, con su orden.

**Cómo se probó, y su límite.**
- En la copia de prueba, como gestor, coordinación, administración y usuario de solo
  consulta. Por las rutas del motor y en el navegador (51 pasos).
- Con archivos **ficticios**, sin pacientes ni facturas de verdad:
  - **20 archivos para la revisión del RIPS:** trece RIPS (entre HUS970001 y
    HUS970014), dos RIPS incompletos y cinco que no son un RIPS. Hay uno bueno, uno
    con reparos de la cuenta, uno con la estructura mala, en cero, negativo, con
    fecha del año entrante, con dos pacientes, de 700 servicios y de 15 MB;
  - **12 casos del ADRES**, armados con la malla del propio validador: tres
    reclamaciones (una con el sexo mal, otra repetida), en ZIP, vacíos, mal
    nombrados, con un renglón corto y sin el FURIPS 2. Aparte, un paquete de 2.000
    reclamaciones;
  - **9 casos de autorizaciones:** con número, vacía, nula y con la palabra «null».
- **Los casos difíciles:** el archivo equivocado (el CUV en vez del RIPS), el doble
  clic, el motor que no contesta, el motor que se reinicia, irse a otra pantalla y
  volver, veinte validaciones de otra persona, y el paquete grande.
- **Lo que no se pudo probar:**
  - con RIPS y FURIPS reales, ni con los PDF de los soportes (el cruce con los
    soportes lee los PDF, y aquí no había);
  - por el túnel, que es por donde una espera larga se corta;
  - con las claves de la IA: la copia no las tiene.
- Al terminar, la copia quedó como estaba: se borraron las 33 revisiones ficticias
  que quedaron anotadas.

**Qué hace.**
- **Pestaña «RIPS».**
  - **RIPS de una factura.** Se escoge el JSON del RIPS y el motor contesta «Se
    puede radicar», «Con advertencias» o «Bloqueado», con la lista de reparos y la
    plata en riesgo. Por dentro corre las reglas de la «Pre-auditoría antes de
    facturar» (la que está marcada «Experimental») y deja cada revisión anotada en
    su libro.
  - **ADRES (FURIPS).** Un cuadro con el mismo validador de la otra pestaña.
- **Pestaña «ADRES (FURIPS)»** (la pantalla de siempre, dentro de la página).
  - **Validar soportes del ADRES.** Revisa los FURIPS 1 y 2 contra la Circular 022
    de 2023, campo por campo, y cruza cada reclamación con sus soportes. Entrega un
    Excel de siete hojas.
  - **Buscar números de autorización.** Recorre los RIPS y dice qué servicios
    vienen sin autorización, cuáles con otro número y cuáles con «null». Entrega un
    Excel.

**Nota (la pone Claude): 6 de 10. Se queda.**
- **El validador del ADRES y el buscador de autorizaciones están bien hechos** (8).
  El Excel del ADRES se explica solo: resumen por factura, cada hallazgo con su
  regla de la Circular y una hoja de leyenda. La bitácora del 18-08 anota que Yesid
  lo probó con tres facturas reales y sirvió.
- **La revisión del RIPS promete más de lo que hace** (4). Dice «Se puede radicar»
  de un RIPS que el Ministerio rechaza.
- **Todo contesta rápido:** la revisión del RIPS, entre 0,06 y 0,11 s (700
  servicios incluidos); tres reclamaciones del ADRES, menos de un segundo; las
  autorizaciones de dos RIPS, 0,03 s. Sin un solo error en la página.

**Lo que no cuadra, y el arreglo que propone Claude.**

1. **«Se puede radicar» no quiere decir que el RIPS esté bien.**
   - **La prueba:** un RIPS ficticio con nueve errores de estructura (campos
     obligatorios vacíos, la fecha de nacimiento como «15/06/1985», la atención sin
     la hora, una nota sin tipo) salió «Se puede radicar · Sin alertas». Son
     errores de los que el Ministerio rechaza, según el validador de estructura
     que ya tiene el motor.
   - También salieron «Se puede radicar» una factura en $ 0, una con valor
     negativo (−$ 68.000) y una con la atención fechada en 2027.
   - **Por qué:** lo que corre es la pre-auditoría de la cuenta, que se hizo para
     que el sistema de facturación consulte antes de timbrar. No revisa la
     estructura del RIPS. Y con el RIPS solo le falta la mitad:
     - la tarifa y el contrato no se revisan, porque el RIPS no dice la entidad y
       la pantalla no deja escogerla;
     - el sexo, la edad y la vía solo se revisan en los 158 códigos cuyo nombre
       conoce el motor. Con cualquier otro código la regla no opina, y la pantalla
       no lo dice. Un hombre con una ecografía obstétrica salió «Bloqueado»; otro
       hombre, con un código que el motor no tiene en esa lista, salió «Se puede
       radicar».
   - **El validador de estructura ya existe** (`tools/validar_json_rips.py`, de
     agosto, con sus pruebas). Al mismo archivo le encontró los nueve errores. Solo
     se usa por consola: la pantalla no lo llama.
   - **Arreglo:**
     - que el veredicto diga lo que es: «Sin reparos en lo que se pudo revisar», y
       debajo, en claro, qué no se revisó y en cuántos servicios;
     - *(decide Yesid, P-185)* sumarle a la pestaña la revisión de estructura que
       ya existe, el cruce con el XML de la factura y un selector de entidad. Con
       eso sí sería un validador de RIPS.
2. **Dos pacientes en la misma factura salen como «doble facturación».** Un RIPS
   con dos usuarios, cada uno con una consulta el mismo día, salió «El mismo
   servicio aparece más de una vez», con $ 68.000 en riesgo. *Arreglo:* contar los
   repetidos por paciente.
3. **Las pruebas de esta pantalla cambian las cifras de la Pre-auditoría.**
   - Cada revisión queda en el libro, y la página de Pre-auditoría muestra «RIPS
     (últimos 90 días): tantas evaluadas… riesgo sin resolver».
   - En la prueba, una factura ficticia bloqueada dejó «riesgo sin resolver
     $ 235.000». Al revisarla otra vez ya corregida, esa plata pasó a contarse
     como «dinero salvado» en el tablero de la pre-auditoría antes de facturar.
   - Un doble clic en «Revisar el RIPS» la anota dos veces (comprobado: dos
     renglones en el libro).
   - El usuario de solo consulta también anota, aunque no puede ver el libro.
   - **No se pudo comprobar** si el sistema de facturación ya le manda facturas al
     motor. Si no, esas cifras son solo lo que se revisa a mano aquí.
   - *Arreglo:* apagar el botón al primer clic. *(Decide Yesid, P-185)* que lo
     revisado a mano se cuente aparte de lo que manda el sistema de facturación.
4. **El Excel del ADRES se demora mucho con paquetes grandes, y se arma al bajarlo.**
   - **Medido con reclamaciones ficticias:**

     | Reclamaciones | Validar | Armar el Excel |
     |---|---|---|
     | 50 | 0,02 s | 7 s |
     | 100 | 0,03 s | 19 s |
     | 200 | 0,07 s | 1 min 2 s |
     | 400 | 0,09 s | 3 min 35 s |
     | 2.000 | 1,3 s | no terminó en 16 minutos |

   - Con las 2.000, el motor pasó de 174 a 685 MB de memoria. Las otras pantallas
     siguieron contestando, más despacio: una consulta que contesta en 0,01 s
     tardó entre 0,14 y 0,21 s.
   - **Hoy no le pega:** las corridas reales que anota la bitácora fueron de 3 y de
     50 facturas. Le pegaría con paquetes de varios cientos. Y por el túnel una
     espera de más de 100 segundos se corta (bitácora del 28-07).
   - Las reclamaciones ficticias traen unos 33 hallazgos cada una. Con menos
     hallazgos el Excel sale algo más rápido, pero no mucho: tres de cada cuatro
     renglones del informe son de la hoja «FURIPS1 CAMPOS», que lleva 102 por
     reclamación en cualquier caso.
   - **La causa está ubicada:** el informe vuelve a medir toda la hoja antes de
     escribir cada renglón, y arma el formato celda por celda
     (`tools/adres/validar_furips.py`, donde escribe cada fila).
   - *Arreglo:* llevar la cuenta del renglón y reutilizar el formato (le sirve
     también al bot de doble clic), y armar el Excel cuando termina la validación,
     no al bajarlo.
5. **Un FURIPS vacío sale «Listo · 0 facturas» y el Excel falla.** En las dos
   pestañas. Al oprimir el botón del Excel, la nueva dice «El motor tuvo un
   problema al responder», y la de siempre, «No se pudo descargar. El informe no
   se pudo generar». *Arreglo:* decir «Los FURIPS que subió no traen ninguna
   reclamación» y no ofrecer el Excel.
6. **El buscador de autorizaciones dice que todo está bien cuando no leyó nada.**
   - Si se escoge el CUV, u otro JSON que no es un RIPS, la pantalla dice en verde
     «Informe descargado. Se revisaron 1 archivo(s)», y la hoja ALERTAS del Excel
     dice «Sin hallazgos: todos los servicios traen su autorización y coinciden».
     La hoja RESUMEN sí dice que el archivo no se pudo leer.
   - Si dos archivos se llaman igual (puede pasar al escoger una carpeta completa,
     con sus subcarpetas), el informe trae solo el último y dice que revisó dos.
   - *Arreglo:* avisar si no se leyó ningún RIPS; que ALERTAS no diga «sin
     hallazgos» con cero servicios; decir cuántos se leyeron y cuántos no; y no
     pisar los que se llaman igual.
7. **La misma herramienta está en dos sitios, y están cruzadas.**
   - La pestaña «RIPS» trae un cuadro del ADRES. Es lo mismo de la pestaña ADRES,
     pero pierde el resultado al cambiar de pantalla; la otra lo conserva.
   - La pestaña «ADRES» trae el buscador de autorizaciones, que trabaja con RIPS.
   - *Arreglo (decide Yesid, P-185):* en «RIPS», lo de los RIPS (la revisión y las
     autorizaciones); en «ADRES», el validador del ADRES, una sola vez.
8. **El usuario de solo consulta ve la pantalla, y la mitad no le funciona.**
   - Revisar un RIPS: sí puede, y queda anotado.
   - Validar el ADRES o buscar autorizaciones: después de escoger los archivos le
     sale «Se requiere rol AUDITOR o superior».
   - La guía dice «Quién la ve: todos los roles» (4.3 y 4.19).
   - *Arreglo (decide Yesid, P-185):* es de permisos, como RF-14. Se propone
     quitársela del menú.
9. **Los avisos de error están escritos para programadores.**
   - Al escoger el CUV en vez del RIPS: «No hay nada que evaluar: el cuerpo no trae
     `usuarios` (RIPS) ni `items`/`factura`. Revise que el HIS esté enviando el
     RIPS completo».
   - Un RIPS sin número de factura: «[{'type': 'string_too_short', 'loc':
     ('numFactura',), 'msg': 'String should have at least 1 character'…».
   - Un JSON que no es un RIPS: «Revise «un dato»».
   - Un RIPS que pasa del tope (20.001 consultas, 15 MB): a los 7 segundos la
     pantalla muestra el archivo entero como error, 13 millones de letras.
   - Lo que no se revisó: «…numDocumentoIdObligado es el NIT del hospital… Si el
     HIS agrega el campo `eps`…».
   - Los reparos dicen «se corrige antes de timbrar»: le hablan al facturador, no
     a Cartera.
   - En autorizaciones, un archivo que no es JSON: «Expecting value: line 1 column
     1 (char 0)».
   - *Arreglo:* decirlo en claro. Por ejemplo: «Ese archivo no es un RIPS: parece
     el CUV. Escoja el JSON del RIPS».
10. **Menores:**
    - **El motor guarda las últimas 20 validaciones del ADRES.** Después de veinte
      validaciones de otra persona, la del gestor dio «Esa validación ya no está
      disponible», con el botón de bajar todavía en pantalla. También se pierden
      si el motor se reinicia (eso ya estaba anotado desde el 18-08). La pantalla
      nueva no dice «vuelva a subir los archivos»; la de siempre sí.
    - **El Excel muestra una carpeta interna del motor** (la columna CARPETA de la
      hoja SOPORTES y la columna RUTA de autorizaciones). Al auditor no le sirve.
    - Un archivo que no se acepta (un Excel) junto a los buenos se descarta sin
      avisar.
    - «Factura HUS970001 · · $ 68.000»: dos puntos seguidos cuando no hay entidad.
    - «Un RIPS no trae notas clínicas, así que no se llama a la IA»: si el archivo
      las trae, sí la llamaría. Es mejor que el resultado diga si se usó.
    - La pantalla de siempre todavía dice «Antes había que levantar la aplicación
      aparte del puerto 8010».
    - La revisión del RIPS es de a un archivo.

**Lo que funcionó bien en la prueba.**
- **El ADRES** cazó el sexo inválido, la reclamación repetida, el renglón corto, el
  nombre de archivo que no cumple la Circular y la falta del FURIPS 2, cada cosa
  con su regla. Aceptó el ZIP con los soportes adentro.
- **Los avisos de lo que no sirve:** «No se encontró ningún archivo FURIPS1*.txt /
  FURIPS2*.txt…», «Ninguno de los archivos sirve para validar. Se aceptan…», «El
  archivo pasa de 30 MB: no parece un RIPS de una factura», «No hay conexión con el
  motor. Revise la red y vuelva a intentar».
- **Las autorizaciones** distinguieron la vacía, la nula y la que trae la palabra
  «null», y marcaron el número distinto al de los demás servicios. No quedó ningún
  archivo temporal en el disco.
- **Los archivos del sistema de facturación** con marca al inicio (BOM) o con
  tildes en otra codificación se leyeron sin problema.

#### PENDIENTE

- **Los arreglos, cuando Yesid dé la orden.** Los puntos 2, 4, 5, 6, 9 y los
  menores no necesitan decisión. Del 1 y del 3, la parte que no necesita decisión
  es el letrero del veredicto y el doble clic.
- **Lo que decide Yesid (P-185 del registro):**
  - si la pestaña «RIPS» se vuelve un validador de verdad (estructura, cruce con el
    XML y entidad) o solo se le corrige el letrero;
  - si lo que se revisa a mano cuenta en las cifras de la Pre-auditoría;
  - si las herramientas se reordenan entre las dos pestañas;
  - si el usuario de solo consulta sigue viendo Validadores;
  - si al ADRES se le quita la marca «En prueba»: la bitácora del 18-08 anota la
    prueba con tres facturas reales.
- **Probar en el PC con un RIPS y un paquete del ADRES reales,** con sus PDF: aquí
  el cruce con los soportes no se pudo ejercitar.

#### LO QUE SIGUE

- **6 · Consultar:** Normatividad, Contratos y tarifas (con la Malla contractual) y
  Soportes.
- Después, **7 · Informes.**

#### CHANGELOG

- Sin cambios de código: es solo la evaluación.
- `docs/DECISIONES_DEL_AUDITOR.md`: el pendiente P-185.
