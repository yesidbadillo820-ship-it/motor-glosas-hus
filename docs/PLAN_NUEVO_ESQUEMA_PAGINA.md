# Plan: el nuevo esquema de trabajo de la página — bandeja, calendario de conciliaciones y aspecto de las maquetas

Escrito el 29-10-2026 a pedido de Yesid, auditor de Cartera del HUS:

> «Arma el plan del nuevo esquema de trabajo de la página: la bandeja con la
> ficha completa y el PDF del soporte, el calendario de conciliaciones y el
> aspecto visual de las maquetas»

**De dónde sale.**
- La nota `bitacora/2026-10-29_1016_rediseno-visual-y-calendario-de-conciliaciones.md`.
  Ahí está lo que Yesid trajo esa mañana a otro chat: las 10 maquetas de
  Google Stitch (`idea_para_mejorar_version.docx`) y el Excel
  `CRONOGRAMA_DE_CONCILIACIONES_2026.xlsx`.
- La lectura del código del motor el 29-10-2026, en la versión `83e8854b` de
  la rama `motor-glosas`. Cada dato del código dice en qué archivo y en qué
  renglón está (anexo A). Lo que no se pudo comprobar dice «sin comprobar».

**Cómo se usa.**
- Cada chat que trabaje en esto toma el siguiente paso sin hacer de la
  sección 5.
- Cuando el paso queda hecho **y probado** (la verificación local en VERDE,
  las fotos y el caso real del PC), se marca en el anexo B con la fecha y la
  evidencia, y se anota en el archivo de `bitacora/` de ese chat.
- Lo que decide Yesid está en la sección 9. Ningún chat lo decide por él: se
  hace lo de «mientras tanto» y se le avisa.

---

## 1. En diez líneas

1. **No es solo cambiar colores: es otra forma de trabajar.** El gestor va a
   tener la glosa entera en una sola pantalla: la ficha del caso, el escrito
   ya armado y el PDF del soporte, para verlo, bajarlo y volver a subirlo al
   portal de la entidad.
2. **Se construye en una página aparte, `/v2`, pantalla por pantalla.** La
   página de hoy no se toca. Cada pantalla nueva se compara con su maqueta en
   fotos y Yesid la aprueba en el PC antes de seguir.
3. **El orden que se recomienda:** el armazón (menú y barra de arriba), luego
   el calendario de conciliaciones, luego la bandeja, luego las demás
   pantallas y, por último, cambiar de página, solo cuando él lo ordene.
4. **El calendario va antes que la bandeja por tres razones.**
   - Hoy se está perdiendo información. El Excel no guarda la hora, el
     enlace, el valor, el estado ni el acta de ninguna mesa.
   - Noviembre y diciembre están vacíos: si el calendario entra ya, las mesas
     nuevas se anotan completas desde la primera.
   - No depende del disco Y:, así que se termina y se prueba entero sin el PC.
5. **La bandeja ya tiene casi todo lo que necesita.** El motor guarda lo que
   pide la maqueta y ya tiene una forma segura de mostrar el PDF del soporte
   desde Y:.
6. **A la bandeja le faltan tres datos:**
   - si el escrito salió LISTO o NO LISTO, que hoy no se guarda;
   - el documento del paciente;
   - lo facturado por servicio.

   El primero se empieza a guardar. Los otros dos se leen del RIPS o salen
   «sin dato», sin suponerlos.
7. **Ninguna pantalla nueva llama a la IA.** La bandeja muestra lo que el
   motor ya escribió. Costo en IA de pago: cero.
8. **De las maquetas no se copia lo inventado:**
   - los sellos de entidades públicas;
   - los porcentajes de éxito;
   - normas derogadas;
   - botones que no hacen nada;
   - escoger el rol al entrar.
9. **Se arregló un error de hoy que estorbaba a la bandeja.** La ficha que
   abre una glosa respondía con error del servidor cuando la glosa importada
   traía la columna «radicado» llena. Se arregló el 29-10, en la misma
   solicitud de cambio de este plan; falta comprobarlo con una glosa real
   (sección 3.5).
10. **Yesid decide nueve cosas** (P-144 a P-152, sección 9). Ninguna frena el
    arranque: mientras tanto se hace lo propuesto y se le avisa.

### Palabras de este plan

| Palabra | Qué quiere decir aquí |
|---|---|
| Maqueta | Dibujo de una pantalla hecho en Google Stitch, sin funcionar |
| `/v2` | La página nueva, que vive al lado de la de hoy hasta que Yesid la apruebe |
| Armazón | El menú de la izquierda y la barra de arriba, iguales en todas las pantallas |
| Bandeja | La pantalla con la lista de glosas a la izquierda y la ficha de la glosa escogida a la derecha |
| Ficha | Todo lo de una glosa en un solo panel |
| Mesa programada | Una conciliación anotada en el calendario. Puede no tener acta todavía |
| Acta | La mesa que se trabaja renglón por renglón en la pantalla «Conciliación» de hoy |
| Índice de soportes | La lista de los PDF de cada factura que el motor arma recorriendo Y: |
| Verificación local | `tools\VERIFICAR.cmd` o `bash scripts/verificar.sh`, que dice VERDE o ROJO |

---

## 2. Lo que pidió Yesid (sus palabras, 29-10-2026)

- Sobre el aspecto: «la idea no es solo colocar por colocar es el apartado
  visual todo como se ve […] la estructura es mas completa mas detallada trae
  todo y no deja nada».
- Sobre la bandeja: «saca el concepto arma y de una vez deja el soporte listo
  para ver y descargar».
- Y también: «no es solo rediseño visual […] esto es un esquema totalmente
  diferente mas completo ya que trae hasta el nombre del usuario el tipo de
  procedimiento y hasta el pdf de soporte para volver a subirlo a la
  entidad».
- Sobre el calendario: «colocar un calendario en conciliaciones pero grande
  dinamico donde coloquen los datos de la conciliacion y hasta el link para
  no perder nada».
- Sobre cómo se arma el cronograma: «se van armando mes a mes cada vez que
  sale una concilicion no es como que se tenga toda la programacion a
  definida».

**Las 10 maquetas** cubren:
- el ingreso;
- Inicio;
- la bandeja de glosas con su panel de detalle;
- la pre-auditoría y los RIPS;
- la radicación y los plazos;
- el validador RIPS;
- los informes.

**La bandeja de la maqueta trae, en una sola pantalla:**
- **a la izquierda**, la lista de glosas, con la factura, el radicado, la
  entidad y su NIT, el paciente, el servicio, el código y el valor;
- **a la derecha**, la ficha:
  - el paciente y su documento;
  - la entidad;
  - el procedimiento y la fecha de la glosa;
  - lo facturado y lo glosado;
  - el motivo de la entidad, entre comillas;
  - el escrito armado, con sus normas;
  - el PDF del soporte.

**El cronograma de hoy** es un Excel con una hoja por mes. En cada día hay
un renglón por mesa, escrito a mano: «ENTIDAD - tipo - responsable».
- Tiene 145 mesas de enero a octubre de 2026.
- Por tipo:
  - glosas: 68;
  - SOAT: 17;
  - cartera: 15;
  - devoluciones: 8;
  - covid: 3;
  - circular 030: 1;
  - sin tipo escrito: 33.
- Octubre tiene 1. Noviembre y diciembre, ninguna.
- Ninguna tiene hora, enlace, valor, estado ni acta.
- La fecha del lunes de cada semana sale de una fórmula. Una celda no trae
  fecha, y hay un cuadro de «Notas» por mes.

---

## 3. Lo que ya tiene el motor y lo que le falta (comprobado el 29-10)

### 3.1 La página de hoy

- **Es un solo archivo de 37.189 renglones** (`static/index.html`).
  - El menú de la izquierda ya existe desde el 31-08.
  - Cada pantalla es un bloque que se muestra o se oculta.
  - No hay direcciones por pantalla: la página solo lee el `#` de la
    dirección al abrir.
- **Ya hay una segunda página con su propio armazón**, la Pre-auditoría
  (`/preauditoria`).
  - Comparte la sesión con la principal: lee la clave de entrada que guarda
    el navegador.
  - Carga el sistema de diseño, los temas de temporada y la recarga sola.
  - Es el modelo para `/v2`.
- **Los temas de temporada (MP-12) y la recarga sola (MP-14) valen para
  todas las páginas.** Una prueba exige que cada página cargue
  `version-nueva.js` en la cabeza (03-12-2026: menos la landing comercial,
  `glosas-a-tiempo.html`, que la lee un visitante y no se recarga sola). Las
  hojas de los disfraces van en un molde (`<template id="hojas-de-disfraz">`) y
  `temas-festivos.js` pone solo la de la temporada (03-12-2026). Los disfraces
  se pegan a nombres fijos:
  - la cabecera `#app > header`;
  - el menú `.sidebar-nav .sn-item`;
  - `.btn-primary`;
  - `.empty-state`;
  - `.stat-card-value`.

  Si `/v2` usa esos mismos nombres, Halloween y Navidad se le ven sin tocar
  los archivos de los temas.
- **La página no baja librerías de internet** desde el 06-10: Chart.js y
  SheetJS se sirven desde `static/vendor/`. Las letras sí vienen de Google;
  sin internet, la página usa las del equipo.
- **Los roles los da la cuenta:** SUPER_ADMIN, COORDINADOR, AUDITOR (los
  gestores) y VIEWER. El menú se acomoda al rol, pero quien manda es el
  servidor.

### 3.2 La ficha de la glosa: qué hay y qué falta

| Lo que pide la maqueta | Dónde está hoy | Qué falta |
|---|---|---|
| Factura, radicado | `historial.factura`, `numero_radicado` | Nada (el radicado está vacío en las ratificadas) |
| Entidad y NIT | `historial.eps`, `tercero_nombre`, `tercero_nit` | Nada (el NIT viene de las hojas I/R; si falta, «sin dato») |
| Paciente | `historial.paciente` | Respetar la regla de hoy: el gestor ve el nombre solo en lo suyo o lo sin asignar, y el VIEWER nunca |
| Documento del paciente | **No se guarda** (solo en el ADRES) | Leerlo del RIPS de la factura en Y: al abrir la ficha, sin guardarlo |
| Procedimiento (CUPS y descripción) | `conceptos_glosa.cups_codigo`, `cups_descripcion`; `historial.cups_servicio` | Nada |
| Código de la glosa | `conceptos_glosa.codigo_glosa` (por concepto) | Nada |
| Fecha de la glosa | `historial.fecha_objecion_eps`; si no, `fecha_recepcion` | Decir cuál de las dos se muestra |
| Facturado | `historial.valor_factura`: **la factura completa**, y solo si vino en las hojas I/R | Por servicio no existe. Nunca se pinta lo objetado como facturado (lección del 17-09) |
| Glosado, aceptado | `historial.valor_objetado`, `valor_aceptado`; `conceptos_glosa.valor_objetado` | Nada |
| Motivo de la entidad | `conceptos_glosa.observacion_eps` (por concepto); `historial.texto_glosa_original` | Nada |
| Escrito con sus normas | `historial.dictamen`; las normas salen con `normativa.extraer_citas` | Nada |
| LISTO / NO LISTO y sus motivos | **Solo existe mientras se analiza**: no se guarda | Guardarlo al analizar (paso 3.1) |
| Confianza | `historial.confianza_score`, `confianza_nivel` (las glosas viejas, vacías) | Nada |
| Soporte citado (archivo y página) | Lo calcula «Analizar» (MP-13), pero no se guarda | Guardarlo con el veredicto (paso 3.1) |
| Días que quedan, vencimiento | `historial.fecha_vencimiento`; los días vivos los calcula el motor | Nada |
| Responsable | `historial.responsable`, `gestor_nombre`, `auditor_email` | Nada |

### 3.3 El PDF del soporte

- **Ya existe una forma segura de ver y bajar el PDF de Y:**, desde el 03-09.
  Es la que usan la vista dividida y la mesa de conciliación.
  - **La lista** de los soportes de una factura sale del índice de soportes
    (`/soportes-auto/factura/{numero}`).
  - **El archivo** se entrega con `/soportes-auto/archivo?factura=&nombre=`.
  - **La ruta del disco nunca viene del navegador.** El navegador manda la
    factura y el nombre del archivo. El motor solo entrega el archivo si ese
    nombre está en el índice de esa factura.
  - Cada lista y cada archivo abierto queda en la auditoría, con quién y
    cuándo.

  **La nota del 29-10 decía que no había: sí hay.** La bandeja la usa tal
  cual, sin ruta nueva.
- **Las respuestas que ya se le mandaron a la entidad**, en Z: (MC-16), se
  ven hoy solo desde una mesa de conciliación. Para la bandeja haría falta la
  misma entrada pero por glosa, con los mismos candados.
- **El PDF se baja con su nombre de la Res. 2284**, por ejemplo
  `EPI_900006037_HUS549506.PDF`. Es el nombre que exigen los portales para
  volver a subirlo.

### 3.4 Las conciliaciones

- **No hay calendario en ninguna parte del motor:** ni tabla, ni pantalla,
  ni librería.
- **El acta de hoy** (`mesas_conciliacion`) guarda:
  - la entidad, el número de acta y la fecha;
  - el estado: abierta, cerrada o eliminada.

  No guarda la hora, el enlace, el tipo (glosas, SOAT, cartera…), el
  responsable ni el estado «programada». Solo nace cuando se carga la hoja de
  trabajo con los renglones, o sea, el día de la mesa.
- **La conciliación vieja «por glosa»** (`conciliaciones`) tiene la fecha y
  la hora de la audiencia.
  - Va atada a una sola glosa.
  - Su pantalla se quitó el 06-10.
  - La consulta de próximas audiencias (`/admin/conciliaciones-proximas`)
    solo lee esa tabla, y nadie la llama desde la página.
- **Por eso el calendario necesita su propia tabla de mesas programadas.**
  Cada mesa programada se puede unir después a su acta. Las mesas de SOAT,
  cartera o devoluciones quizás nunca pasen por el acta.

### 3.5 Lo que no cuadra (se le avisa a Yesid)

1. **La ficha de hoy se caía con algunas glosas importadas.**
   - `GET /glosas/{id}` es lo que usan «Responder» en Mis glosas y la vista
     dividida.
   - Declaraba el campo `radicado_info` como un diccionario, pero la base lo
     guarda como texto. La importación de recepción escribe ahí la columna
     RADICADO de la hoja.
   - Comprobado: con cualquier texto en ese campo, la respuesta no pasaba la
     validación, y el motor contestaba con error del servidor
     (`ResponseValidationError`, 500).
   - **Arreglado el 29-10** (paso 3.0), en la misma solicitud de cambio de
     este plan: el campo pasa a texto. La prueba
     `tests/test_api/test_la_ficha_de_la_glosa_con_radicado.py` primero falló
     con el 500 y ahora pasa.
   - **Sin comprobar:** si las hojas reales de recepción traen esa columna, o
     sea, si a alguien se le estaba cayendo «Responder».
2. **La nota del 29-10 decía que solo se bajan los soportes subidos a una
   mesa.** Desde el 03-09 también se ven y se bajan los de Y: (sección 3.3).
3. **La nota decía que el motor no tiene tabla de mesas.** Tiene la del acta
   desde el 06-10. Lo que no tiene es una agenda, así que la conclusión de la
   nota se mantiene.
4. **La nota trae dos órdenes distintos.**
   - Uno pone la bandeja antes del calendario.
   - El otro, que escribió más tarde ese mismo chat, pone el calendario
     primero.

   Los dos los propuso Claude. Este plan sigue el segundo, por las razones
   del punto 4 de la sección 1.
5. **La ficha de hoy entrega el nombre del paciente sin la regla de las
   listas.**
   - Las listas de glosas aplican la regla de quién ve el nombre
     (`_paciente_visible`): el VIEWER nunca, y el gestor solo en lo suyo o en
     lo sin asignar.
   - `GET /glosas/{id}` lo entrega a cualquiera con sesión.
   - La bandeja nueva aplica la regla. Cambiar la ruta de hoy queda para su
     propio arreglo, porque «Analizar» la usa para cargar la glosa.

---

## 4. Las reglas de este trabajo

1. **La página de hoy no se toca** mientras dure el trabajo.
   - `/v2` vive en `static/v2.html`, con su código en `static/v2/`.
   - A `/v2` se entra escribiendo la dirección.
   - Las pantallas que todavía no estén en `/v2` abren la de hoy.
2. **Una pantalla por solicitud de cambio.** Cada una lleva:
   - la foto de la maqueta al lado de la foto de `/v2`, en claro, en oscuro y
     con el tema de temporada;
   - sus pruebas;
   - la verificación local en VERDE;
   - la nota de bitácora.
3. **Lo de siempre de toda pantalla:**
   - estado de carga;
   - error visible y en palabras del área;
   - estado vacío;
   - la plata con `SDS_FMT.cop` y las fechas en un solo formato;
   - contraste mínimo de 4,5 a 1 en claro y en oscuro.
4. **Sin librerías de internet.** Lo que haga falta se guarda en
   `static/vendor/`, con su origen y su huella. El calendario se dibuja sin
   librería.
5. **Cada número que se muestre dice de dónde sale.** Al pasar el ratón,
   dice la fuente y la fecha del dato.
6. **El servidor solo recibe y responde; la lógica va en `app/services/`.**
   - Cada ruta nueva lleva su modelo de respuesta (Pydantic).
   - No se hacen consultas dentro de bucles.
   - Una pantalla nunca reconstruye el índice de Y: mientras alguien espera:
     usa `lookup(..., auto_rebuild=False)`.
7. **Las rutas que llame `/v2` tienen que existir.** Se suma `/v2` a la
   prueba `test_el_portal_no_llama_rutas_que_no_existen.py` y a las demás que
   llevan la lista de páginas.
8. **Primero con datos inventados, después con un caso real del PC**
   (mandamiento 12). Ningún paso se marca hecho sin el caso real.
9. **No se agrega ninguna red al escrito.** Este trabajo no toca lo que
   escribe el motor, ni las actas, ni los bots, ni el OBJECIONES.

---

## 5. Las etapas

**Lo que ordenó Yesid el 29-10-2026, ya con el plan escrito**
(`docs/DECISIONES_DEL_AUDITOR.md`, sección 5.10):
- PN-01: «arranca la etapa 1 del plan Y TODAS LAS DEMAS».
- PN-02: el aspecto es el de las maquetas de Google Stitch, que quedaron en
  `docs/diseno_stitch_2026-10-29/` (PR #1036): una carpeta por pantalla, con su
  foto y su HTML, y `DESIGN.md`. Las cifras y los textos los pone el motor.
- PN-03: «Al terminar cada etapa, para y muéstrame las fotos antes de seguir
  con la siguiente». Ninguna etapa empieza sin su visto bueno a la anterior.

### Etapa 0 — Lo que hay que tener a mano (una vez, sin código)

- **0.1 Las maquetas, guardadas en el repositorio.** El docx que Yesid subió
  al chat del 29-10 se perdió con ese chat (G-04).
  - El chat de la etapa 1 saca las 10 imágenes y las guarda en
    `docs/maquetas_v2/`, con un `LEEME.md` que dice qué es cada una.
  - Así no se le vuelve a pedir.
  - Antes de guardarlas se revisa que no traigan datos reales de pacientes
    (G-35). Si traen, no se suben: se describen.
  - **Cómo se consiguen:**
    - En una sesión local (la app de escritorio en el PC de cartera), el chat
      busca el archivo por su nombre exacto en
      `D:\USUARIO CARTERA\Downloads` y lo lee.
    - En la nube, se le da a Yesid el comando
      `Get-ChildItem "D:\USUARIO CARTERA" -Recurse -Filter "idea_para_mejorar_version.docx"`,
      con la sesión normal, y él sube el archivo que salga.
- **0.2 El cronograma no se sube al repositorio.** Trae nombres de personas
  del área. Las pruebas usan un Excel inventado con la misma forma:
  - una hoja por mes;
  - el lunes calculado con una fórmula;
  - una celda sin fecha;
  - el cuadro de «Notas».

  El Excel real se carga desde la pantalla del calendario, en el PC.

### Etapa 1 — El armazón `/v2` e Inicio

**Lo que se ve.**
- **El menú de la izquierda:**
  - Inicio;
  - Bandeja;
  - Calendario de conciliaciones;
  - Analizar glosa;
  - Mesa de conciliación;
  - Pre-auditoría;
  - Radicación y plazos;
  - Validador RIPS;
  - Informes.

  Lo que todavía no está en `/v2` lleva una flecha ↗ y abre la pantalla de
  hoy.
- **La barra de arriba:** el buscador de factura, el nombre y el rol de la
  cuenta, el modo oscuro y «Volver a la página de siempre».
- **Inicio:** tarjetas con cifras de verdad, cada una con su fuente.
  - Lo que vence hoy y esta semana (la misma fuente de Vencimientos).
  - Las glosas pendientes por estado (la misma fuente de Mi día).
  - El valor en disputa.
  - Las mesas de esta semana, que llegan con la etapa 2.

  Nada de porcentajes de éxito.

**Lo que se hace.**
- La ruta `/v2` en `app/api/routers/pwa.py`, igual que la de
  `/preauditoria`, con los encabezados de «no guardar copia».
- `static/v2.html` y `static/v2/`:
  - el armazón;
  - las ayudas comunes (la sesión, los avisos, los errores, el formato de la
    plata);
  - las rutas de pantalla con `#/inicio`, `#/bandeja`, `#/calendario`, que
    sí cambian al navegar y funcionan con «Atrás».
- **La sesión es la misma de hoy.** Sin sesión, `/v2` manda a `/` a entrar.
  El ingreso nuevo de la maqueta va en la etapa 4.
- Los temas de temporada y la recarga sola desde el primer día, usando los
  nombres de la sección 3.1.

**Cómo se prueba.**
- La página se sirve, y su JavaScript compila.
- Todas las rutas que llama existen.
- No baja nada de internet.
- Carga `version-nueva.js`.
- Fotos en claro, en oscuro, con `?festivo=halloween` y con
  `?festivo=navidad`, con el motor de prueba
  (`tests/test_frontend/navegador/motor_de_prueba.py`).

**El caso real.** Yesid entra a `/v2` en el PC después del autodespliegue y
compara Inicio con la maqueta.

**Tamaño:** un chat y una solicitud de cambio.

### Etapa 2 — El calendario de conciliaciones

> **29-10-2026, cambiado por Yesid (PN-12):** el calendario no va en una
> pantalla aparte de `/v2`, sino arriba en la pestaña «Conciliación» de la
> página de siempre, donde se arman las actas. Lo de abajo sigue valiendo
> para lo que se ve y lo que hace.

**Lo que se ve.**
- **El mes, grande.**
  - Siete columnas, con los festivos de Colombia marcados.
  - En cada día, una pastilla por mesa: «ENTIDAD · tipo · hora».
  - El color de la pastilla depende del tipo.
  - También hay vista de semana y de lista, y la lista es la que sale en el
    celular.
- **Un clic en un día vacío** abre el formulario corto:
  - la entidad, con sugerencias del catálogo y su NIT;
  - el tipo y el responsable;
  - la fecha y la hora;
  - si es virtual o presencial, y el enlace o el lugar;
  - el valor a conciliar, si se sabe;
  - las notas.
- **Un clic en una mesa** abre su panel con todo lo anterior y estas
  opciones:
  - **«Entrar a la reunión»**, que abre el enlace en otra pestaña;
  - **«Copiar enlace»**;
  - **cambiar el estado**: realizada, reprogramada o cancelada;
  - **el acta**: escoger el acta de la mesa entre las de la pantalla
    Conciliación, o ir a armarla;
  - **la historia de la mesa**: quién la anotó y quién la cambió.
- **Arriba:**
  - filtros por entidad, tipo y responsable;
  - «Hoy»;
  - flechas de mes;
  - las «Notas del mes»;
  - «Bajar en Excel».
- **En Inicio**, la tarjeta de las mesas de esta semana, con el botón para
  entrar a cada una.

**Lo que se hace.**
- **Una tabla nueva, `agenda_conciliaciones`.** Se crea sola al arrancar,
  como todas las tablas nuevas (`create_all`). Guarda:
  - la fecha, y la hora de inicio y de fin, aparte para que no se corran de
    zona horaria;
  - la entidad, el NIT, el tipo, el responsable y la modalidad;
  - el enlace, el lugar, el valor, el estado y las notas;
  - el acta unida, si la hay;
  - el origen (a mano o del Excel de 2026), con el renglón original;
  - si está «para revisar» y por qué;
  - quién la anotó y cuándo, quién la cambió, y quién la quitó y cuándo.
- **Las notas del mes**, en su propia tabla pequeña.
- **Las rutas**, con la lógica en `app/services/agenda_conciliaciones.py`:
  - la lista de un rango de fechas, con filtros;
  - anotar, cambiar, quitar y recuperar (quitar no borra, como MC-09);
  - cargar el Excel en dos pasos: vista previa y confirmar;
  - bajar en Excel con la forma del cronograma (una hoja por mes).
- **El enlace solo puede empezar con `http://` o `https://`**, y se muestra
  como texto, nunca como código.
- **Cargar las 145 del Excel.** Se lee con los valores guardados (las
  fórmulas del lunes) y cada renglón se parte en «ENTIDAD - tipo -
  responsable».
  - **Queda «para revisar», con el renglón original a la vista, lo que trae
    alguna duda:**
    - sin tipo;
    - sin fecha;
    - una entidad que no está en el catálogo;
    - un tipo que no se reconoce.
  - **La vista previa cuenta por tipo.** Las cifras tienen que dar las de la
    sección 2: 145 en total, 68 de glosas, 17 de SOAT, etc. Si no dan, dice
    cuáles sobran o faltan.
  - **Cargar el mismo Excel dos veces no duplica nada.**

**Cómo se prueba.**
- Con el Excel inventado:
  - las 145 y los tipos;
  - la celda sin fecha;
  - la fórmula del lunes;
  - las notas;
  - cargar dos veces.
- Los casos borde:
  - una mesa en un festivo;
  - la hora vacía;
  - un enlace con `javascript:`;
  - el fin antes del inicio;
  - una mesa quitada y recuperada;
  - el acta eliminada.
- Los permisos por rol.
- Fotos del mes lleno y vacío, en claro, en oscuro y con temporada.

**El caso real.**
- En el PC, Yesid carga el `CRONOGRAMA_DE_CONCILIACIONES_2026.xlsx` real y
  compara los totales.
- Anota la primera mesa de noviembre con su enlace.

**Tamaño:** un chat, una o dos solicitudes de cambio.

### Etapa 3 — La bandeja con la ficha completa y el PDF del soporte

**Paso 3.0 — Arreglar la ficha que se cae** (sección 3.5, punto 1).
- **Hecho en el código el 29-10**, a pedido de Yesid, en la misma solicitud de
  cambio de este plan: el campo pasa a ser texto, con la prueba que primero
  falló.
- Falta el caso real: abrir en el PC una glosa importada que traiga la columna
  RADICADO.

**Paso 3.1 — Guardar el veredicto.** Al analizar o re-analizar, el motor
guarda en la glosa:
- si salió LISTO o NO LISTO;
- los motivos;
- los soportes que citó, con su archivo y su página (MP-13);
- cuándo se calificó.

Es un **dato**, no una red: no cambia ningún escrito. Además destapa lo que
el 06-10 no se pudo hacer porque el veredicto no se guardaba:
- la tarjeta «Dictamen ya generado»;
- el menú de Mis glosas;
- el tablero por estados.

Las glosas analizadas antes de este paso dicen «sin calificar: vuelva a
analizar». No se adivina su veredicto desde el texto, porque esa lectura no
ve los hallazgos de la revisión de citas.

**Paso 3.2 — La lista (izquierda).**
- **Las columnas:**
  - factura y radicado;
  - entidad y NIT;
  - paciente, con la regla de quién ve el nombre;
  - servicio y código;
  - valor glosado;
  - días que quedan, con el color de siempre;
  - LISTO / NO LISTO / sin calificar.
- **Filtros:** entidad, estado, vence, responsable, veredicto, y la búsqueda
  por factura o paciente.
- **Las páginas se arman en el servidor.**
  - La lista no carga el escrito de cada glosa.
  - Los conceptos de la página salen en una sola consulta.
- **Una ruta nueva**, `/bandeja-glosas`. `/bandeja` ya la usa el lector de
  correos.

**Paso 3.3 — La ficha (derecha).**
- **El caso:**
  - paciente y documento;
  - entidad y NIT;
  - procedimiento (CUPS y descripción);
  - fecha de la glosa, diciendo de dónde sale;
  - etapa y responsable.
- **Los valores:**
  - **facturado**, con «factura completa, de la hoja I/R» o «sin dato»;
  - glosado, aceptado y en disputa.
- **El motivo de la entidad**, entre comillas, concepto por concepto.
- **El escrito**, con las normas que cita como etiquetas.
- **El veredicto:** LISTO o NO LISTO, sus motivos y la confianza.
- **Los soportes:**
  - la lista de los PDF de la factura en Y:, con «Ver» y «Bajar»;
  - el visor dentro de la ficha;
  - lo que el escrito cita, que abre el PDF en esa página.
- **Lo que ya se le mandó a la entidad** (Z:, MC-16), con la misma entrada
  pero por glosa y los mismos candados.
- **Las acciones que ya existen:**
  - copiar el escrito;
  - bajar el PDF del dictamen;
  - abrir en «Analizar» para re-analizar;
  - los comentarios del equipo.
- **El documento del paciente** se lee del RIPS de la factura al abrir la
  ficha, con el lector que ya existe. No se guarda. Si no hay RIPS, dice
  «sin dato».

**Cómo se prueba.**
- Los casos borde:
  - la factura sin PDF;
  - el PDF escaneado;
  - el índice armándose;
  - Y: que no contesta;
  - la glosa sin conceptos;
  - el valor en cero;
  - la fecha al revés;
  - la glosa ratificada sin radicado;
  - el VIEWER que no ve el nombre;
  - el gestor que no ve el nombre de una glosa ajena;
  - un nombre de archivo con `..`;
  - 500 glosas en la lista.
- El veredicto guardado tiene que ser igual al que se mostró al analizar,
  con el juego dorado y las glosas grabadas, sin llamar a la IA.

**El caso real.**
- En el PC, abrir tres glosas reales: una LISTO, una NO LISTO y una sin
  PDF.
- Ver el PDF de Y: y bajarlo con su nombre.
- Medir cuánto tarda en abrir desde \\Prime.

**Tamaño:** dos chats.
- Uno para el arreglo, el veredicto y las rutas.
- Otro para la pantalla.

Son tres o cuatro solicitudes de cambio.

### Etapa 4 — Las demás pantallas

Una por una, con su maqueta:
- pre-auditoría y RIPS;
- radicación y plazos;
- validador RIPS;
- informes;
- el ingreso.

El ingreso usa la misma entrada de hoy, con la doble verificación, y sin
escoger el rol.

Cada pantalla usa las rutas que ya tiene. Si una necesita algo nuevo, va
primero en su propia solicitud de cambio.

**Tamaño:** un chat por cada una o dos pantallas.

### Etapa 5 — El cambio de página

Solo cuando Yesid haya aprobado todas las pantallas, y **solo con su orden**
(P-152):
- `/` pasa a ser la página nueva;
- la de hoy queda un tiempo en otra dirección, por si algo falta.

---

## 6. Lo que no se copia de las maquetas, y por qué

| En la maqueta | Por qué no | Qué va en su lugar |
|---|---|---|
| Sellos de la SuperSalud y del Minsalud | El motor no es de esas entidades; poner su sello es usar su marca | El logo de SINAC |
| Porcentajes de «éxito» y de «precisión» | Nadie los mide: serían inventados (mandamiento 10) | LISTO / NO LISTO con sus motivos y la confianza que el motor sí calcula |
| Códigos de la Res. 3047 | Está derogada | Los códigos que el motor ya usa |
| Plazos atribuidos al Dec. 4747 | No se copia una norma sin revisar | Los plazos que el motor ya calcula |
| «Firmar por lote», «Respuesta masiva con IA», «Elevar a Supersalud» | No existen, y dos de ellos comprometen al hospital. Un botón que no hace nada engaña | Nada. Si Yesid los quiere, cada uno es un frente aparte, con su decisión |
| Escoger el rol al entrar | El rol lo da la cuenta | El rol de la cuenta, en la barra de arriba |

---

## 7. Datos de pacientes y seguridad

- **La ficha muestra datos del paciente.** Solo se ve con sesión, y con la
  regla de hoy (`_paciente_visible`):
  - administración y coordinación ven todo;
  - el gestor ve el nombre en lo suyo o en lo sin asignar;
  - el VIEWER nunca lo ve.
- **Cada PDF abierto o bajado queda en la auditoría**, como hoy. Las rutas
  nuevas que toquen datos de pacientes hacen lo mismo.
- **La ficha no le manda al navegador la ruta del disco.**
- **No entran al repositorio** el Excel del cronograma, los PDF ni nada con
  datos de pacientes (G-35). Las maquetas, solo si sus datos son inventados.
- **Un enlace de reunión puede traer la clave de la sala.** Por eso:
  - solo se ve con sesión;
  - no sale en el Excel que se baja, salvo que Yesid diga otra cosa (lo
    propuso Claude).

---

## 8. Costo y tiempo (dicho antes, G-24)

- **IA de pago: cero.** Ninguna pantalla nueva llama a la IA, y las pruebas
  tampoco.
- **Chats:** unos seis u ocho en total.
  - Etapas 0 y 1: uno.
  - Etapa 2: uno.
  - Etapa 3: dos.
  - Etapa 4: dos a cuatro.

  Cada uno termina con su solicitud de cambio en borrador. Un chat nuevo por
  etapa sale más barato que seguir en uno largo.
- **La verificación local**, antes de cada solicitud de cambio: menos de 4
  minutos en el PC y unos 8 en el contenedor.
- **En el PC, después de cada fusión,** se corre
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, con la sesión
  normal y sin bots corriendo.
  - Después se entra a `/v2`.
  - Lo único que toma tiempo de Yesid es mirar cada pantalla contra su
    maqueta.
- **Lo que no se sabe todavía:** cuánto tarda \\Prime en entregar un PDF de
  25 a 40 MB a la ficha. Se mide en el caso real de la etapa 3.

---

## 9. Lo que decide Yesid (sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`)

Todo esto lo propuso Claude. Mientras Yesid no diga otra cosa, se hace lo de
«mientras tanto».

| Código | La pregunta | Mientras tanto |
|---|---|---|
| P-144 | ¿Arranca el plan, y en qué orden? | Armazón, calendario, bandeja, las demás |
| P-145 | Calendario: ¿quién anota, cambia y quita mesas? | AUDITOR o más, como la mesa de hoy; el VIEWER solo mira. Quitar no borra |
| P-146 | Calendario: los tipos y los estados | Tipos: glosas, SOAT, cartera, devoluciones, covid, circular 030 y otro. Estados: programada, realizada, reprogramada y cancelada |
| P-147 | ¿El Excel del cronograma se sigue llevando? | El calendario es la fuente; «Bajar en Excel» lo da con la misma forma |
| P-148 | Las 33 mesas sin tipo y las demás dudosas del Excel: ¿quién las revisa? | Entran «para revisar», con su renglón original |
| P-149 | Bandeja: ¿qué ve cada uno al abrir? | El gestor, lo suyo pendiente, por vencimiento; coordinación, todo |
| P-150 | El PDF para volver a subir: ¿completo o solo la página citada? | Completo, tal como está en Y: y con su nombre, abierto en la página citada |
| P-151 | El documento del paciente: ¿se lee del RIPS al abrir la ficha? | Sí, sin guardarlo; si no hay RIPS, «sin dato» |
| P-152 | ¿Cuándo pasa `/v2` a ser la página principal? | Nunca sin su orden; la de hoy sigue |

---

## 10. Riesgos

- **Dos páginas a la vez.** Mientras dure, una mejora del negocio va en
  `app/services/` y la ven las dos. Si se pone solo en el JavaScript de una,
  la otra se queda atrás. Por eso `/v2` no copia la lógica de `index.html`:
  llama a las mismas rutas.
- **Y: lento o caído.** La ficha abre sin el PDF y dice por qué. Nunca se
  queda en blanco ni reconstruye el índice mientras el gestor espera.
- **El Excel escrito a mano.** Habrá renglones que no se puedan partir. Por
  eso existe «para revisar» y la vista previa con las cuentas.
- **Los temas de temporada.** Si `/v2` usa otros nombres, el disfraz no se
  le ve. Se prueba con fotos en cada etapa.
- **Otros chats trabajando en `index.html`.** `/v2` vive en archivos
  propios, así que no choca con ellos.

---

## Anexo A. Fuentes (archivo:renglón, versión `83e8854b`)

**Página y armazón**
- `static/index.html` — 37.189 renglones; menú `#sidebar-nav` :3242; pantallas `.panel`, cambio con `tab()` :10096; Mis glosas `#p-mis-glosas` :3985; Conciliación `#p-conciliacion` :5353.
- `app/api/routers/pwa.py` — `/` :45-47; `/preauditoria` :135; encabezados sin copia :38-42.
- `static/preauditoria.html` — segunda página con su armazón; sesión desde el navegador :365-368.
- `tests/test_frontend/test_la_pagina_se_recarga_sola.py:59-71` — toda página carga `version-nueva.js` en la cabeza (la landing no, desde el 03-12-2026).
- `static/temas-festivos.js` (`_ponerAdornosDelDisfraz` :275), `static/tema-halloween.css`, `static/tema-navidad.css`. Desde el 03-12-2026 solo se baja la hoja de la temporada (`tests/test_frontend/test_solo_el_disfraz_de_la_temporada.py`).
- `static/fuentes/` — las letras, servidas por el motor desde el 03-12-2026 (`tests/test_frontend/test_las_letras_son_del_motor.py`). Ninguna página las pide a Google Fonts.
- `static/v2/v2-base.js` — `api()`: las consultas de lectura se cortan a los 30 s y el aviso trae «Reintentar»; `v2.html`, el esqueleto mientras llega el JavaScript (`tests/test_frontend/test_la_pagina_no_espera_para_siempre.py`).
- `tests/test_frontend/test_el_motor_no_depende_de_internet.py`; `static/vendor/LEEME.md`.
- `tests/test_frontend/navegador/motor_de_prueba.py` — motor de prueba para las fotos.

**Glosa y ficha**
- `app/models/db.py` — `GlosaRecord` (`historial`) :23: `paciente` :29, `dictamen` :37, `confianza_score` :59, `fecha_objecion_eps` :105, `valor_factura` :107, `tercero_nit` :108; `ConceptoGlosaRecord` :157: `cups_codigo` :189, `cups_descripcion` :190, `observacion_eps` :195.
- `app/models/schemas.py` — `GlosaExpedienteOut` :592, `radicado_info` :635 (era `Optional[dict]` hasta el arreglo del 29-10); `GlosaResult.bloqueado_para_radicar` :326, `motivos_bloqueo` :327.
- `app/api/routers/glosas.py` — `_paciente_visible` :248; `/historial-paginado` :313; `/mis-asignaciones` :2525; `GET /{glosa_id:int}` :3685; `/{glosa_id}/conceptos` :4819.
- `app/services/recepcion_service.py:1469` y `:1584` — la importación escribe la columna RADICADO en `radicado_info`.
- `app/services/glosa_service.py:4608` — `_bloqueos_para_radicar`.
- `app/api/routers/analizar.py:2079` y `:3079` — dónde se guarda la confianza (ahí mismo se guardaría el veredicto).
- `bitacora/2026-10-06_1404_lo-no-listo-no-se-marca-respondido-y-el-naranja-se-lee.md:23` — «el motor no guarda si el escrito salió NO LISTO».
- `app/services/normativa.py:357` — `extraer_citas`.
- `app/services/rips_fechas_atencion.py:89` — lector del RIPS de la factura.
- `app/api/routers/bandeja.py` — `/bandeja` es el lector de correos.

**Soportes**
- `app/api/routers/soportes.py` — lista `/soportes-auto/factura/{numero}` :96; archivo `/soportes-auto/archivo` :148-217.
- `app/services/soportes_autodiscovery_service.py:841` — `lookup(factura, auto_rebuild=True)`.
- `app/services/ubicacion_soportes.py:1019` y `:1157` — archivo y página (MP-13).
- `app/services/respuestas_glosa_enviadas.py:132`, `:634` y `:715` — respuestas ya enviadas en Z: (MC-16); `app/api/routers/conciliacion.py:1455`.
- `static/healthtech.js:233` — vista dividida con el visor de PDF.

**Conciliaciones**
- `app/models/db.py` — `ConciliacionRecord` :540; `MesaConciliacionRecord` :1949; `COLUMNAS_NUEVAS_MESA` :2009; `MesaLineaRecord` :2039.
- `app/api/routers/conciliacion.py` — las rutas de la mesa; `app/services/mesa_conciliacion.py`.
- `app/api/routers/admin.py:3368` — `/admin/conciliaciones-proximas` (solo lee `conciliaciones`).
- `app/services/festivos_colombia.py` — los festivos para el calendario.
- `app/main.py:181` — `create_all` crea las tablas nuevas al arrancar.
- `app/api/deps.py:121-140` — los permisos por rol.

---

## Anexo B. Avance

Se marca solo lo hecho **y probado**, con fecha y evidencia.

- [x] 0.1 Maquetas en el repositorio — 29-10-2026: quedaron en
  `docs/diseno_stitch_2026-10-29/` con su `README.md` y `DESIGN.md` (PR #1036,
  las subió Yesid), no en `docs/maquetas_v2/`
- [ ] 1 Armazón `/v2` e Inicio (fotos + caso real) — 29-10-2026: hecho en el
  código con el diseño de Stitch, verificación local en VERDE y fotos con el
  motor de prueba (bitácora `2026-10-29_1242_…`). Falta el visto bueno de
  Yesid a las fotos (PN-03) y el caso real del PC
- [ ] 2 Calendario: tabla, rutas y pantalla — 29-10-2026: por orden de Yesid
  (PN-12) el calendario vive en la pestaña «Conciliación» de la página de
  siempre, con la forma de la maqueta (`static/conciliacion-calendario.js`);
  `/v2` ya no tiene calendario aparte. Falta el caso real del PC
- [ ] 2 Calendario: carga de las 145 del Excel real, con totales que cuadran
- [ ] 3.0 Ficha que se cae con `radicado_info` — arreglado en el código el 29-10 (`tests/test_api/test_la_ficha_de_la_glosa_con_radicado.py`); falta el caso real
- [ ] 3.1 Veredicto guardado al analizar
- [ ] 3.2 y 3.3 Bandeja: lista y ficha, con el PDF de Y: — 29-10-2026: rehecha
  en el código con lo que pidió Yesid al verla. Lleva todas las acciones de
  Mis glosas (PN-04) y solo el PDF que se necesita, sin repetidos (PN-05).
  Tiene fotos y la verificación local en VERDE (bitácora `2026-10-29_1408_…`).
  Falta su visto bueno y el caso real del PC
- [ ] 4 Pre-auditoría y RIPS — 29-10-2026: sin pantalla aparte en `/v2`
  (PN-13); sus cifras van arriba de `/preauditoria`. Rehacerla como la
  maqueta es P-156
- [ ] 4 Radicación y plazos — 29-10-2026: con lo radicado en Y: y en qué se
  convirtió (PN-11). Falta armar el informe real en el PC
- [ ] 4 Validador RIPS
- [ ] 4 Informes — 29-10-2026: hecho en el código con su maqueta. Tiene filtros,
  las cuatro cifras, entidad, causales, semanas y gestor, con el Excel. Las
  cifras salen de `GET /informes/gestion` (bitácora `2026-10-29_1737_…`).
  Falta el visto bueno de Yesid a las fotos y el caso real del PC
- [ ] 4 Ingreso — 29-10-2026: como la maqueta, con los logos (PN-14, PN-15)
- [ ] 5 Cambio de página (orden de Yesid) — 29-10-2026: la ordenó (PN-17). `/`
  es la nueva y la de siempre queda en `/clasica`; lo que el menú nuevo no
  trae está en «Más herramientas». Falta el caso real del PC. 30-10-2026 (PN-18):
  nada se sale; las pantallas de siempre y la importación de la recepción se
  abren dentro de la principal, en un marco (bitácora `2026-10-30_0907_…`).
  30-10-2026 (PN-20): una sola, y no más; `/clasica` e `/importar-recepcion`
  solas llevan a la principal, y Glosas ADRES y Normatividad suben al menú
