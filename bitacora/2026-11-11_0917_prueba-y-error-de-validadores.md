### Prueba y error de Validadores: RIPS y ADRES (11-11)

**Lo que pidió Yesid el 11-11-2026:** «dale, siga con Validadores». Es el botón
número trece de la prueba y error del menú (5 · Facturas nuevas), con sus dos
pestañas: «RIPS» y «ADRES (FURIPS)». **Lo que sigue es la evaluación, hecha sin
cambiar nada del motor. Los arreglos, del mismo día, están al final («Arreglado el
11-11-2026»).**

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
     - *(decide Yesid, P-187)* sumarle a la pestaña la revisión de estructura que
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
   - *Arreglo:* apagar el botón al primer clic. *(Decide Yesid, P-187)* que lo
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
   - *Arreglo (decide Yesid, P-187):* en «RIPS», lo de los RIPS (la revisión y las
     autorizaciones); en «ADRES», el validador del ADRES, una sola vez.
8. **El usuario de solo consulta ve la pantalla, y la mitad no le funciona.**
   - Revisar un RIPS: sí puede, y queda anotado.
   - Validar el ADRES o buscar autorizaciones: después de escoger los archivos le
     sale «Se requiere rol AUDITOR o superior».
   - La guía dice «Quién la ve: todos los roles» (4.3 y 4.19).
   - *Arreglo (decide Yesid, P-187):* es de permisos, como RF-14. Se propone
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

### Arreglado el 11-11-2026

**Lo que pidió Yesid:** «dale, arregle los diez y siga con Consultar».

1. **El veredicto del RIPS dice lo que es, y la estructura sí se revisa.**
   - Ya no dice «Se puede radicar». Dice «Sin reparos en lo que se pudo revisar»,
     «Con advertencias» o «Hay que corregir antes de radicar», y debajo, siempre,
     **qué se revisó y qué no**.
   - La estructura se revisa con el validador que ya existía: el RIPS de la prueba
     sale con sus nueve errores, cada uno con el sitio («Usuario 1 · consulta 1 ·
     codPrestador»), qué pasa y cómo se arregla.
   - **Se comprobó con el caso real que hay:** el RIPS que entregó el sistema de
     facturación (HUS558039) sale sin ningún error, como debe ser.
   - La factura en $ 0 y el valor negativo se avisan. La fecha futura y el servicio
     anterior al nacimiento del paciente son error.
   - Cuando el motor no conoce el nombre de un código, lo dice: «El sexo, la edad y
     la vía en 2 de los 3 servicios…».
2. **Los repetidos se cuentan por paciente.** Dos pacientes con la misma consulta
   el mismo día ya no salen como doble facturación; el mismo paciente dos veces, sí.
3. **Lo revisado a mano ya no cambia las cifras de la Pre-auditoría.**
   - Lo que revisa una persona se cuenta aparte: «RIPS (últimos 90 días): … · aparte,
     41 a mano».
   - El botón se apaga con el primer clic.
   - El usuario de solo consulta ya no puede anotar.
4. **El Excel del ADRES sale igual y sin la demora.**

   | Reclamaciones | Antes | Ahora |
   |---|---|---|
   | 100 | 19 s | 2 s |
   | 200 | 1 min 2 s | 4 s |
   | 2.000 | no terminó en 16 minutos | 39 s |

   - El libro es el mismo, celda por celda: se comparó con el de antes en siete
     paquetes ficticios (valores, colores, bordes y formato de los números).
   - Se arma cuando termina la validación, y la pantalla lo dice: «Armando el Excel
     de 2.000 factura(s)…». Bajarlo es inmediato.
   - El arreglo le sirve también al bot de doble clic (`VALIDAR_FURIPS.cmd`).
   - **Lo que sigue igual:** el Excel se arma en memoria. Con 2.000 reclamaciones
     ficticias ocupó cerca de 1 GB mientras se armaba.
5. **El FURIPS vacío se dice.** «Los FURIPS que subió no traen ninguna
   reclamación: están vacíos…», sin botón de Excel.
6. **Las autorizaciones ya no dicen que todo está bien sin haber leído nada.**
   - Si nada de lo subido es un RIPS, no baja ningún Excel y la pantalla dice qué
     era: «“CUV_HUS970022.json” no es un RIPS: parece el CUV…».
   - Si hay RIPS y otros archivos: «Se leyeron 2 RIPS. 1 archivo no era un RIPS:
     está al final de la hoja RESUMEN».
   - Dos archivos que se llaman igual ya no se pisan: de la carpeta completa cada
     uno viaja con su subcarpeta, y el Excel la muestra.
7. **Cada herramienta está una sola vez.** En «RIPS», la revisión y el buscador de
   autorizaciones. En «ADRES (FURIPS)», su validador. Las dos pestañas son ya de la
   página nueva.
8. **El usuario de solo consulta ya no tiene Validadores en el menú** (PN-28). Si
   llega por la dirección, la pantalla le dice que es de trabajo.
9. **Los avisos de error van en claro.** Por ejemplo:
   - «“cuv.json” no es el RIPS: parece el CUV (la respuesta del Ministerio). Escoja
     el JSON del RIPS»;
   - «Al RIPS le falta el número de la factura (numFactura)»;
   - «El RIPS trae 20.001 consultas de un mismo usuario y el tope es 20.000…». Ese
     aviso pesaba 13 MB y ahora pesa 122 letras;
   - los reparos dicen «se corrige antes de radicar».
10. **Menores:**
    - la validación más reciente de cada persona se conserva, aunque los demás
      validen veinte veces;
    - al cambiar de pantalla y volver, lo último que se revisó o validó sigue ahí;
    - la pantalla dice qué archivos no se tuvieron en cuenta;
    - el Excel muestra la carpeta como la subió el auditor («ADRES/HUS980001»);
    - se pueden revisar varios RIPS de una vez (hasta 50);
    - cada resultado dice si se usó la IA;
    - sin entidad ya no salen dos puntos seguidos, y se quitó lo del «puerto 8010».

**Lo que NO se hizo, y por qué:**
- **El cruce con el XML de la factura y con el CUV, y escoger la entidad** (para la
  tarifa y el contrato). En el repositorio no hay un XML ni un CUV reales del
  hospital con los cuales comprobar que no dé falsas alarmas. Cada resultado dice
  que esas tres cosas no se revisaron. Sigue en P-187.
- **Quitar la marca «En prueba».** Las dos pantallas cambiaron hoy: la marca se
  queda hasta que Yesid las pruebe en el PC. Sigue en P-187.

**Cómo queda la nota (la pone Claude): 8 de 10.** Ya no promete lo que no revisa,
y lo que no sirve lo dice en claro. Le falta el cruce con el XML y el CUV para ser
un validador completo del RIPS.

**De paso se encontró y se corrigió:**
- **La tabla de pantallas por rol de la guía** decía que consulta tenía 31. Desde
  RF-14 tenía 30, y con este cambio queda en 28.
- **El ZIP que se sube** podía dejar un archivo en la carpeta de al lado si su
  nombre empezaba igual. Ya no.
- **El informe de autorizaciones** salía en el orden que diera el disco. Ahora va
  siempre por carpeta.

**Una corrección del mismo día (salió al probar «Consultar»):**
- La pantalla titulaba «RIPS de una factura (Res. 2275 de 2023)», y el resultado
  decía que la estructura se revisó con esa resolución. Ese título venía de antes,
  y en los diez arreglos se repitió en el resultado.
- El motor tiene verificado desde el 24-08-2026 que **a la Res. 2275 de 2023 la
  derogó la Res. 948 del 14 de mayo de 2026**. El resto del motor ya lo dice así.
- **Cómo queda:** el título es «RIPS de una factura», sin resolución. El resultado
  dice que la estructura se revisó «con las reglas del anexo técnico de la Res.
  2275 de 2023» y, en «No se revisó», que no se comparó con la Res. 948 de 2026,
  porque el motor no tiene sus documentos técnicos.
- **Lo que se sabe y lo que no:** el RIPS real de la prueba (HUS558039) es del
  24-08-2026, ya con la 948 rigiendo, y pasa sin errores. No se sabe si la 948
  cambió algún campo. Quedó como tercera pregunta de P-187.
- **Visto y no tocado:** el aviso «el RIPS no cumple la estructura de la Resolución
  2275», de `app/services/rips_fechas_atencion.py`, que es de otro frente.

**Cómo se comprobó:**
- **La batería completa del motor quedó VERDE:** 26.680 pruebas pasaron y 55 se
  saltaron, en 11 min 45 s, ya con lo último de la base adentro. Va en el **PR
  #1131**, en borrador.
- **Con la corrección de la resolución se volvió a correr, y quedó VERDE:** 26.682
  pasaron y 55 se saltaron, en 11 min 44 s. Va en el mismo PR.
- **145 pruebas nuevas** (143 de los diez arreglos y 2 de la corrección de la
  resolución). Para comprobar que vigilan algo, se deshizo un arreglo a
  la vez en una copia (16 arreglos): las 16 veces falló la prueba que le toca.
- **En vivo, en la copia de prueba, con los mismos archivos ficticios de la
  evaluación:** 42 pasos en el navegador, sin un solo error en la página.
  - Como gestor, las dos pestañas completas; como consulta, el menú y las dos
    direcciones.
  - La página de siempre (su validador del ADRES y sus autorizaciones) y la página
    de Pre-auditoría.
  - Con volumen: 2.000 reclamaciones ficticias desde la pantalla, listas en 38 s.
  - Veintidós validaciones de otra persona: la del gestor siguió ahí, con su Excel.
- **Lo que no se pudo comprobar:**
  - con un paquete real del ADRES y sus PDF;
  - por el túnel;
  - con las claves de la IA;
  - cuánta memoria tiene el PC para un paquete muy grande.
- Al terminar, la copia quedó como estaba (se borraron 44 revisiones ficticias).

#### PENDIENTE

- **Probar en el PC, con un caso real:**
  - revisar el RIPS de una factura ya radicada: debe salir sin errores de
    estructura;
  - validar un paquete del ADRES con sus PDF y comparar el Excel con uno de antes;
  - buscar autorizaciones escogiendo una carpeta completa.
- **Falta que Yesid confirme** lo que propuso Claude junto a PN-28 (está en
  `docs/DECISIONES_DEL_AUDITOR.md`).
- **P-187:** si la pestaña «RIPS» cruza también con el XML y el CUV y deja escoger
  la entidad, cuándo se le quita «En prueba», y si la Res. 948 de 2026 cambió la
  estructura del RIPS. (En la primera versión de esta
  nota se llamó P-185. Ese número lo tomó el mismo día otro chat, para otro
  pendiente, y este pasó al siguiente libre.)
- **La guía en Word** (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`) no se volvió a
  generar: tiene los capítulos de antes. La guía en `.md` sí está al día.

#### LO QUE SIGUE

- **6 · Consultar:** Normatividad, Contratos y tarifas (con la Malla contractual) y
  Soportes.
- Después, **7 · Informes.**

#### CHANGELOG

- **El motor:**
  - `app/services/validador_rips.py` (nuevo): leer el archivo (`leer`), la
    estructura (`revisar_estructura`, `donde_esta`), lo que no puede ser
    (`revisar_coherencia`) y todo junto (`revisar`). Devuelve `RevisionRips`.
  - `app/api/routers/validador_rips.py` (nuevo): `POST /validador-rips/revisar`,
    para gestor o superior. Montada en `app/main.py`.
  - `app/services/preauditoria_concurrente.py`: `es_a_mano`, `resumen` con
    `a_mano`, y `evaluar(..., momento=)`.
  - `app/services/preauditoria_reglas_duras.py`: `Contexto.momento`, los
    repetidos por `ItemFactura.usuario`, y `texto_del_item`.
  - `app/services/preauditoria_contrato.py` y `preauditoria_rips.py`: cada línea
    lleva a su paciente cuando la factura trae varios.
  - `app/api/routers/pre_auditoria.py`: las personas, de gestor para arriba; los
    errores, sin lo que se mandó.
  - `app/services/validador_adres_service.py`: el FURIPS vacío, el Excel al
    terminar (`ESTADO_ARMANDO`), `_los_que_sobran`, `ruta_para_guardar`,
    `informe_de_autorizaciones` (`SinRips`), `descartar_trabajo` y el ZIP.
  - `app/api/routers/validador_adres.py`: `descartados`, quién validó, la carpeta
    que no se queda si la subida se rechaza, y las cabeceras `X-Rips-Leidos` y
    `X-Rips-No-Leidos`.
- **Las herramientas:**
  - `tools/adres/validar_furips.py`: `generar_excel` lleva la cuenta del renglón y
    reutiliza el formato; `relativo_a`.
  - `tools/autorizaciones_rips.py`: `analizar`, `informe_de`, `parece_cuv`, los
    motivos en claro, `relativo_a` y las subcarpetas en orden.
  - `tools/validar_json_rips.py`: los textos de los hallazgos, con sus tildes.
- **La pantalla:**
  - `static/v2/v2-validadores.js` (nuevo): las dos pestañas. Sale de
    `static/v2/v2-pantallas.js`.
  - `static/v2/v2-base.js`: `sinConsulta` y `propia` en los dos renglones del menú;
    `api(..., {blob})` devuelve también `cabecera()`.
  - `static/v2/v2.css`, `static/v2.html`, `static/index.html` y
    `static/preauditoria.html`.
- **Documentos:** la guía (1.2, 4.3 y 4.19) y su imagen `24-validador-rips.png`;
  el registro (PN-28 y P-187); `docs/ARQUITECTURA_V3_PILAR2_PREAUDITORIA.md`.
- **Pruebas nuevas (145, con las 2 de la corrección de la resolución):**
  - `tests/test_services/test_lo_que_salio_en_la_prueba_de_validadores.py` (80);
  - `tests/test_api/test_lo_que_salio_en_la_prueba_de_validadores_api.py` (36);
  - `tests/test_tools/test_lo_que_salio_en_la_prueba_de_validadores_herramientas.py`
    (16);
  - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_validadores.py` (13, tres
    de ellas en un navegador de verdad).
- **Prueba de antes que se ajustó a propósito:** `test_una_sola_pagina.py`
  (consulta ve dos pantallas menos y el renglón del menú).
