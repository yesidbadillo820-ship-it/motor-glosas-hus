### Prueba y error de «6 · Consultar»: Normatividad, Contratos y tarifas, Malla y Soportes (11-11)

**Lo que pidió Yesid el 11-11-2026:** «dale, arregle los diez y siga con Consultar».
Los diez de Validadores van en el PR #1131. Esto es lo segundo: el grupo «6 ·
Consultar» del menú, que tiene cuatro pantallas. **Es solo la evaluación: no se cambió
nada del motor.**

**Cómo se probó, y su límite.**
- En la copia de prueba, como gestor, coordinación, administración y usuario de solo
  consulta. Por las rutas del motor y en el navegador (unos 80 pasos).
- Con datos **ficticios**:
  - una carpeta que hace de servidor de radicación, con cuatro facturas (HUS900001 a
    HUS900004), una de ellas radicada en dos envíos, y cinco archivos ZIP: bueno, con
    archivos que no se aceptan, vacío, que no es un ZIP y sin el número de la factura;
  - una carpeta que hace de servidor de contratos, con tres entidades inventadas;
  - tarifas inventadas, en archivos CSV buenos y malos.
- **Con volumen:** 40.000 archivos de soportes y 22.000 tarifas, todos inventados.
- **Los casos difíciles:** el archivo equivocado, el campo vacío, el texto raro, la
  fecha al revés, el porcentaje absurdo y el motor que no contesta.
- **Sin IA.** La copia no tiene claves: no se gastó nada.
- **Lo que no se pudo probar aquí:**
  - con el servidor de verdad (`\\Prime`), ni si el motor tiene permiso de escribir en
    él;
  - por el túnel;
  - con las claves de la IA.
- **Ojo:** la malla, el anexo de material de osteosíntesis y las tarjetas de «Contratos
  vigentes» salen del código del motor. Son datos reales del hospital, también en la
  copia de prueba.
- Al terminar, la base de la copia quedó como estaba. Se borraron el contrato y las
  tarifas inventadas, y las 172 anotaciones de auditoría de la prueba.

**Qué hace cada una.**
- **Normatividad (Res. 2284).** Son dos cosas en una pantalla:
  - un **liquidador de tarifas**: se escribe el CUPS, el código SOAT o el nombre, y da
    la tarifa SOAT de 2026 y de 2025, la propia del HUS y la pactada, con la cuenta y la
    página de la circular;
  - una **biblioteca de normas**: se escribe una pregunta y contesta con una lista de
    normas.
- **Contratos y tarifas.**
  - lo que hay en la carpeta de contratos del servidor de cartera, por entidad. El
    motor propone el contrato, el otrosí y el tarifario, y coordinación los confirma
    (MG-13);
  - los datos del contrato que cita el escrito (número, NIT, SECOP);
  - las tarjetas de «Contratos vigentes»;
  - la carga de tarifas a mano (Excel o CSV), y la del PDF del contrato para que la IA
    saque las cláusulas.
- **Malla contractual** (pestaña de la anterior). Qué contrato tiene cada pagador y
  hasta cuándo. Trae además un buscador del precio del material de osteosíntesis, con
  el párrafo de defensa listo para copiar.
- **Soportes.** El índice de los PDF que se radicaron con cada factura. Deja buscar por
  factura, rehacer el índice y subir un ZIP de soportes.

**Nota (la pone Claude): 6 de 10. Las cuatro se quedan.**

| Pantalla | Nota | Por qué |
|---|---|---|
| Normatividad | 7 | El liquidador es lo mejor del grupo (9): cada cifra trae su cuenta y su fuente. La biblioteca no contesta lo que se le pregunta (4). |
| Contratos y tarifas | 6 | La parte del servidor está bien hecha (8). Lo demás es de antes: le ofrece a cada rol botones que no puede usar, y uno gasta IA sin avisar. |
| Malla contractual | 6 | Sirve, pero es la de julio y se presenta como de hoy. El buscador de material confunde. |
| Soportes | 6 | Buscar funciona y es rápido. El resto es de cuando el motor estaba en la nube, y «Subir ZIP» escribe en la carpeta oficial. |

- **Todo contesta rápido.** Abrir cada pantalla, 0,6 a 0,8 s. Liquidar, 0,1 s. Buscar
  una factura, menos de 0,1 s. Sin un solo error de la página en toda la prueba.
- **Con volumen no se cae:**
  - 40.000 archivos se indexan en 2,6 s, en disco local. Mientras tanto las otras
    pantallas siguen contestando en milésimas;
  - 20.000 tarifas entran en 6,7 s.

**Lo que no cuadra, y el arreglo que propone Claude.**

1. **Dos botones guardan archivos dentro de la carpeta oficial de soportes.**
   - **«Subir paquete .zip», de Soportes.** Lo que trae el ZIP queda en la misma
     carpeta que el motor recorre para armar el índice. En el PC esa carpeta es
     `\\Prime\radicacion_2026`.
     - En la prueba quedaron en la raíz, al lado de los meses, las carpetas
       `FACTURA_HUS900050`, `FACTURA_HUS900051` y `documentos`.
     - Con la casilla «Subcarpeta», el gestor puede dejarlos dentro del mes y la entidad
       que escriba. Quedó así: `10. OCTUBRE 2026 - SOPORTES RADICACION/EPS FICTICIA
       DOS/FACTURA_HUS900050/…`.
   - **«Subir PDF del contrato», de Contratos y tarifas.** Guarda el PDF en una carpeta
     `contratos` dentro de esa misma carpeta. En la prueba:
     `…/radicacion/contratos/EPS_FICTICIA_UNO.pdf`.
   - **Por qué pasa.** Hasta el 20-08 el ZIP caía en una carpeta que el índice no
     miraba, y lo subido nunca aparecía. Ese día se arregló haciendo que la subida use
     la misma carpeta del índice. En el PC esa carpeta es el servidor
     (`config\soportes_root.txt`). La bitácora de ese día no dice que se haya hablado
     de que así se escribe en el servidor.
   - **Lo que no sé:** si la cuenta de Windows con la que corre el motor puede escribir
     en `\\Prime`. Si no puede, los dos botones fallan; si puede, dejan carpetas sueltas
     en el servidor. Abajo va un comando, que solo lee, para verlo.
   - *Arreglo:* que lo subido a mano vaya a una carpeta propia del motor, fuera de
     `\\Prime`, y que el índice lea las dos. *(Decide Yesid, P-188: eso, o quitar el
     botón del ZIP, porque el motor ya lee el servidor directo.)*

2. **«Subir PDF del contrato» manda el contrato completo a la IA sin dar antes la
   cuenta.**
   - MG-13 dice que la IA para las cláusulas va después, solo sobre los contratos
     confirmados, y que antes se le da la cuenta exacta. De la primera fase, Yesid
     dijo: «Gratis, sin IA.»
   - El botón sigue ahí para coordinación. La pantalla dice «Costo: ~$0.10-0.30 USD por
     contrato» y promete una «defensa inatacable».
   - En la copia no había clave y contestó: «ANTHROPIC_API_KEY no está configurada en el
     servidor». No se gastó nada.
   - *Arreglo (decide Yesid, P-188):* apagar el botón hasta la fase de las cláusulas. O
     dejarlo solo para el contrato ya confirmado, con un aviso del costo antes de
     enviar.

3. **La malla es del 28 de julio y la pantalla la presenta como de hoy.**
   - Dice: «Malla oficial al 2026-07-28 · 25 contratos · revisada el 2026-11-11». Ese
     «revisada el» es la fecha del día: nadie la revisó hoy.
   - Hoy marca **15 de 25 como «Vencidos — ya no protegen la facturación»**. Ocho de
     esos quince vencieron después del 28-07, y la malla no tiene cómo saber si se
     prorrogaron.
   - **Las dos pestañas se contradicen.** «Contratos vigentes 13», de la otra pestaña,
     trae como vigentes a ocho pagadores que la malla da por vencidos: AURORA,
     COMPENSAR, DISPENSARIO MEDICO, NUEVA EPS, POLICIA NACIONAL, PPL, SALUD MIA y
     SUMIMEDICAL. Una de las trece tarjetas es «OTRA / SIN DEFINIR», que no es un
     contrato.
   - Ya había tres preguntas abiertas por pagadores sueltos (P-06, P-31 y P-44). Lo
     nuevo es el conjunto.
   - *Arreglo:*
     - que diga «según la malla del 28-07-2026, de hace 106 días»;
     - que a los que vencieron después de esa fecha les ponga «venció después de la
       malla: confirme si hubo prórroga», y no «ya no protegen»;
     - que el título de las tarjetas sea «Contratos cargados», con lo que dice la malla
       de cada uno.
   - *(Decide Yesid, P-188: pedirle a Contratación la malla nueva. Abajo va el comando
     para ver si ya está en el servidor.)*

4. **El buscador de material de osteosíntesis no deja saber cuál precio es el del
   material que se glosó.**
   - **La prueba:** «tornillo cortical 3.5» tiene 24 coincidencias. La pantalla muestra
     las 20 más baratas y no dice que hay más.
   - «TORNILLO CORTICAL AUTOPERFORANTE DE 3.5 MM» sale **16 veces, de $ 38.800 a
     $ 226.100**. Lo que cambia es el juego al que pertenece (por ejemplo, «placa para
     fractura de clavícula, set completo en titanio»). El motor lo sabe y la tabla no lo
     muestra.
   - En todo el anexo, 114 de las 952 descripciones se repiten con precios distintos.
   - **El párrafo de «Defensa» dice siempre** que la resolución le fue comunicada «A SU
     ENTIDAD POR CORREO ELECTRÓNICO EL 10 DE MARZO DE 2026». El motor tiene desde el
     03-11 la lista de quiénes recibieron ese correo. De los 21 pagadores de la malla,
     12 no están: COOSALUD, PPL y SALUD MIA, entre otros. En el escrito de una glosa el
     motor ya lo cuida. En esta pantalla no, porque no se le dice para qué entidad es.
   - **Si el motor falla, la pantalla dice «Sin resultados.»** Pasa igual si se busca
     con una sola letra. Parece que el material no está en el anexo.
   - Tres avisos están escritos de «vos»: «Probá con menos palabras», «Verificá el
     código» y «Seleccionalo a mano».
   - *Arreglo:* una columna con el juego; decir «20 de 24» y dejar ver todos; pedir la
     entidad antes de armar el párrafo; decir el error cuando lo hay; y pasar los avisos
     a «usted».

5. **La biblioteca de normas no contesta lo que se le pregunta, y tiene datos que el
   propio motor sabe que están mal.**
   - **La prueba:** a «¿Cuál es el plazo para responder una glosa?» contesta con la Ley
     1438 en general y siete tarjetas «Código de Glosa TA, SO, AU…». El artículo 57, que
     es el que lo dice (20 y 15 días hábiles), no sale. Pasa igual con el ejemplo que
     trae el propio cuadro («plazo para formular una glosa») y con «extemporaneidad de
     la glosa».
   - Cada resultado es un nombre, un título y unas palabras clave. No trae el texto de
     la norma.
   - **La Res. 2284 de 2023**, la que le da el nombre al botón, figura como «Manual
     Único de Glosas, Devoluciones y Objetivos». El nombre verificado en el motor es
     «Manual Único de Devoluciones, Glosas y Respuestas».
   - **Nueve entradas figuran como vigentes** y, en las normas que usa el escrito, el
     motor las tiene como no vigentes: las Res. 3047 de 2008 (y sus anexos 5 y 6), 416
     de 2009, 2275 de 2023, 2003 de 2014 (y su artículo 7), 5269 de 2017 y 5159 de
     2015.
   - La Res. 2292 de 2021 aparece como «Actualización del Manual de Tarifas SOAT
     2022». En las normas que usa el escrito es la de los servicios financiados con la
     UPC, y está derogada.
   - **Esto es P-119**, abierta desde el 27-10: retirar la lista y buscar en las normas
     verificadas del motor (151 normas, 51 artículos con su texto), o dejarla con el
     aviso. La pantalla sí avisa que la lista no está verificada.
   - *Lo propone Claude:* la primera. Con esta prueba ya hay con qué decidir.
   - **Al usuario de solo consulta, «Consultar» le contesta «Error 403».** El
     liquidador y «Ver todas las normas» sí le funcionan. *Arreglo:* dejarlo buscar, que
     es solo leer.

6. **El nombre del botón no dice lo que hay adentro.**
   - «Normatividad (Res. 2284)» abre un «Liquidador de tarifas SOAT y tarifas propias
     del HUS». La biblioteca está más abajo.
   - Quien necesite liquidar una tarifa no la va a buscar en «Normatividad».
   - *Arreglo (decide Yesid, P-188):* llamarlo «Tarifas y normas», con dos pestañas:
     «Liquidador de tarifas» y «Normas».

7. **A cada rol se le ofrecen botones que no puede usar.**
   - **El gestor, en «Contratos y tarifas»:**
     - llena los datos del contrato y, al guardar, le salen dos avisos: «Solo
       COORDINADOR o SUPER_ADMIN pueden editar metadatos» y otro con la dirección
       interna de la ruta;
     - «Importar Excel», «Importar CSV» y «✕ Archivar» le contestan «Se requiere rol
       COORDINADOR o superior».
   - **El de solo consulta:**
     - «Contratos y tarifas» le abre con un aviso rojo: «No se pudo leer el share: Se
       requiere rol AUDITOR o superior»;
     - en «Soportes» ve «Reindexar ahora» y «Subir y extraer», y los dos le contestan
       error.
   - La parte del servidor de contratos ya lo hace bien: al gestor no le muestra el
     botón y le dice «lo confirma coordinación».
   - *Arreglo:* lo mismo en el resto de la pantalla y en Soportes. *(Decide Yesid,
     P-188: si consulta sigue viendo estas dos pantallas. Claude propone que sí, pero
     solo lo que se lee.)*

8. **«Soportes» sigue contando la historia de cuando el motor estaba en la nube.**
   - El último cuadro dice: «El motor corre en Render (cloud)… Plan A — Mount CIFS…
     Plan B — Jump-box agent ⭐ recomendado… Variables: MOTOR_URL, MOTOR_TOKEN». El
     botón «Setup paso a paso» abre GitHub. Hoy el motor corre en el PC de cartera y lee
     el servidor directo (G-09 y G-10).
   - Palabras que no son del área: «Raíz accesible», «Último build», «El scheduler
     corre cada 24h a las 2 AM», «Indexador».
   - **Solo se puede buscar por el número de la factura.** El motor ya sabe buscar por
     envío («ENV-…») y por entidad, y la pantalla no lo ofrece.
   - **La tabla muestra la ruta completa, pero no deja abrir el archivo.** La ruta para
     abrirlo ya existe y deja registro de quién lo abrió: es la que usa Analizar glosa.
   - Una factura radicada en dos envíos sale como 14 archivos revueltos. El envío y el
     mes solo se ven dentro de la ruta.
   - **El ZIP:**
     - vacío, contesta «✅ Extraccion completa: 0 guardados»;
     - con archivos que no llevan el número de la factura en el nombre, dice
       «guardados», y esos archivos nunca van a aparecer al buscar;
     - los rechazos salen así: «extension_no_permitida», «path_invalido»;
     - lo subido no aparece al buscar hasta que alguien oprima «Reindexar ahora». La
       pantalla sí ofrece ese botón al terminar.
   - Los botones «Reindexar ahora» y «Buscar» se ven mal dibujados: cuadrados, con el
     texto pegado al borde, al lado de «Actualizar», que sí se ve bien. Le pasa igual
     al botón «Consultar» de la biblioteca de normas.
   - *Arreglo:* quitar el cuadro de «Cómo conectar»; decir «Índice de soportes»,
     «Última vez que se armó» y «Volver a armar el índice»; buscar también por envío y
     por entidad; una columna con el envío y el mes; un botón «Abrir» por archivo; y
     avisos del ZIP en claro.

9. **Una dirección del motor contesta sin haber entrado.**
   - `/soportes-auto/healthz` le dice, a cualquiera que la abra, la ruta del servidor de
     soportes y cuántas facturas y archivos tiene el índice. No trae pacientes ni
     claves.
   - El motor se ve desde afuera por el túnel.
   - *Arreglo:* que sin sesión diga solo si está bien o con problemas, y que el detalle
     lo vea quien ya entró.

10. **Menores.**
    - **Tarifas a mano:** con 22.002 tarifas la tabla muestra 500 y no lo dice.
      «22002» va sin el punto de miles.
    - **El CSV de tarifas acepta una vigencia al revés** (desde el 31-12 hasta el
      01-01). El Excel sí la rechaza. El liquidador después la marca.
    - **Avisos con palabras internas o en inglés:** «nit_eps contiene caracteres
      inválidos», «fecha ISO YYYY-MM-DD», «BadZipFile: File is not a zip file»,
      «soft-delete», «Failed to fetch», «Error 500», «Revise «pct»». El liquidador sí
      los dice en claro y con un botón «Reintentar».
    - **Textos de «tú» y promesas:** «Sube el PDF…», «completa los datos y guarda»,
      «Verifica que las columnas…», «defensa inatacable», «NUEVO», «RECOMENDADO».
    - **La malla escribe las fechas «2026-07-28».** El resto de la página, «28-07-2026».
    - **La malla no deja preguntar qué contrato regía un día dado.** El motor ya lo
      sabe contestar: es lo que usa el escrito de una glosa.
    - El saludo de Analizar («5040 vencidas · 151 por vencer», sin el punto de miles)
      sale la primera vez que se abre cualquiera de estas pantallas, y se queda unos
      nueve segundos encima de los botones de arriba.

**Lo que está bien y no hay que tocar.**
- **El liquidador.** Cada valor trae su cuenta, la circular y la página. Con un año
  que no tiene tabla lo dice («no verificado») y no inventa. Las cirugías salen con su
  desglose.
- **La parte del servidor de contratos.** No abre ningún archivo, deja por fuera la
  carpeta que puede traer datos de pacientes, y no deja confirmar un documento que no
  está en la carpeta de esa entidad.
- **El índice de soportes.** Entiende la factura con «HUS», sin «HUS», con ceros y en
  minúscula. No deja salirse de la carpeta ni con el nombre del archivo ni con el ZIP.

**Dos comandos, que solo leen, para ver en el PC lo de los puntos 1 y 3.** Sesión
normal, sin permisos de administrador:

```
cd C:\motor-glosas\repo
Get-ChildItem "\\Prime\radicacion_2026" -Directory | Where-Object { $_.Name -notmatch 'SOPORTES RADICACION' } | Select-Object Name, LastWriteTime
```

Si salen carpetas como `FACTURA_HUS…` o `contratos`, alguien ya subió algo desde la
página.

```
cd C:\motor-glosas\repo
Get-ChildItem "\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\2. NORMATIVIDAD\RESOLUCIONES HOSPITAL UNIVERSITARIO DE SANTANDER\MALLAS DE CONTRATACION" -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 10 LastWriteTime, FullName
```

Si el más nuevo es posterior al 28-07-2026, hay una malla más nueva que la del motor.

#### PENDIENTE

- **P-188, cinco decisiones de Yesid** (están en `docs/DECISIONES_DEL_AUDITOR.md`):
  1. a dónde va lo que se sube a mano, el ZIP de soportes y el PDF del contrato;
  2. si se apaga «Subir PDF del contrato», que gasta IA;
  3. pedir la malla nueva;
  4. el nombre del botón «Normatividad (Res. 2284)»;
  5. si el rol de consulta sigue viendo «Contratos y tarifas» y «Soportes».
- **P-119 sigue abierta:** la lista de normas de la biblioteca.
- **Los arreglos de los diez puntos:** no se hizo ninguno. Esperan la orden de Yesid.
- **Lo que hay que ver en el PC:** los dos comandos de arriba.

#### LO QUE SIGUE

- **Los arreglos de «Consultar»,** cuando Yesid diga cuáles.
- Después, **7 · Informes.**

#### CHANGELOG

- Sin cambios de código en esta evaluación.
- Durante la prueba salió un defecto de lo entregado ese mismo día en Validadores: el
  título nombraba una resolución derogada. Se corrigió en el PR #1131 y está anotado en
  `bitacora/2026-11-11_0917_prueba-y-error-de-validadores.md`.
