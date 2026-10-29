# Prompts para Google Stitch: el rediseño del Motor de Glosas IA

Los escribió Claude el 29-10-2026, por pedido de Yesid: «como le podriamos pedir a
https://stitch.withgoogle.com […] algo especifico algo que se pueda tomar como
ejemplos de mejora y diseño mil veces premium». Las maquetas que salgan son ejemplos
de diseño, no el programa: el contenido real lo pone el motor (bitácora
`2026-10-29_1016_rediseno-visual-y-calendario-de-conciliaciones.md`).

## Cómo usarlos

1. En Stitch, pegue primero el **prompt 0** (el sistema de diseño). Así todas las
   pantallas salen con el mismo estilo.
2. Después pida **una pantalla por mensaje** (prompts 1 a 9), en el mismo proyecto.
   Si se piden todas juntas, cada una sale más pobre.
3. Para corregir, pida **un solo cambio por mensaje**: «deja todo igual y solo cambia
   la tabla a densidad compacta». Si se pide todo de nuevo, se pierde lo que ya estaba
   bien.
4. Puede adjuntar como referencia las maquetas del Word (`idea_para_mejorar_version.docx`).
5. Cuando una pantalla le guste, expórtela (HTML o Figma) y súbala al chat.

---

## Prompt 0 — El sistema de diseño (pegar primero)

```
Diseña el sistema visual de "Motor de Glosas IA", una aplicación web profesional de la
E.S.E. Hospital Universitario de Santander (Bucaramanga, Colombia), desarrollada por
SINAC SC SAS. La usan auditores de cuentas médicas y gestores de cartera para contestar
las glosas (objeciones de pago) que las EPS y aseguradoras le hacen a las facturas del
hospital. Toda la interfaz va en español de Colombia.

Nivel de calidad: software empresarial premium, al nivel de Linear, Stripe Dashboard y
Vercel. Sobrio, preciso, sin adornos ni efectos llamativos. Mucha información bien
ordenada, con jerarquía clara: lo urgente salta a la vista y lo secundario se lee sin
estorbar.

Estructura fija de todas las pantallas:
- Menú lateral izquierdo, plegable, con estas secciones: Inicio, Bandeja de glosas,
  Analizar glosa, Conciliaciones, Objeciones DGH, Pre-auditoría, Contratos y tarifas,
  Informes, Normatividad, Configuración. Cada una con su ícono de línea y, cuando
  aplique, un contador (por ejemplo «12 por vencer»).
- Barra superior: buscador global (factura, radicado, paciente o CUPS), selector de
  entidad, campana de avisos, interruptor claro/oscuro y el usuario con su rol
  (Coordinador, Auditor o Consulta).
- Encabezado de cada pantalla: título, una línea que explica qué se hace ahí y las
  acciones principales a la derecha.

Estilo:
- Tipografía Inter. Las cifras van en números tabulares, alineados a la derecha.
- Paleta: azul marino institucional como color principal, verde salud para lo resuelto,
  ámbar para lo que requiere atención, rojo solo para lo vencido o bloqueado, y grises
  neutros para lo demás. Modo claro y modo oscuro.
- Retícula de 8 px, esquinas de 10 px, sombras muy suaves y bordes de 1 px.
- Íconos de línea al estilo Lucide.
- Etiquetas de estado tipo «píldora»:
  - LISTO PARA RADICAR (verde);
  - NO LISTO (rojo), con el motivo;
  - ANTES DE RADICAR, COMPLETE (ámbar);
  - EN CONCILIACIÓN (azul);
  - RADICADA (gris).
- Tablas con encabezado fijo, filtros arriba, densidad estándar o compacta, selección
  múltiple y paginación.
- Cada pantalla muestra los cuatro estados: cargando (esqueletos grises), vacío (con una
  frase que dice qué hacer), error (claro y entendible) y con datos.
- Accesible: contraste AA y textos de al menos 13 px.

Reglas de contenido (obligatorias):
- Moneda en pesos colombianos con punto de miles: $ 1.234.567.
- Fechas en formato dd-mm-aaaa.
- Códigos de glosa del Manual Único de la Resolución 2284 de 2023 (por ejemplo TA0201
  tarifas, SO0101 soportes, AU0101 autorizaciones, CO0101 cobertura, CL0101
  pertinencia, FA0201 facturación).
- Datos de ejemplo inventados, sin nombres de pacientes reales.
- NO pongas sellos ni certificaciones (SuperSalud, Minsalud, ISO), ni «porcentaje de
  éxito», ni «precisión del modelo», ni botones de firmar o responder por lote. El
  motor no promete resultados: dice si un escrito está LISTO o NO LISTO y por qué.

Entrega primero una hoja de estilo con colores, tipografía, botones, campos,
etiquetas, tarjetas de cifra y una tabla de ejemplo.
```

---

## Prompt 1 — Ingreso

```
Pantalla de ingreso del Motor de Glosas IA, con el sistema de diseño ya definido.
- Mitad izquierda: el nombre del producto, la línea «E.S.E. Hospital Universitario de
  Santander · Desarrollado por SINAC SC SAS» y tres frases de lo que hace: «Escritos de
  respuesta con normas verificadas», «Cada escrito dice si está listo para radicar y
  por qué» y «Soportes ubicados con su archivo y su página».
- Mitad derecha: una tarjeta con correo institucional, contraseña (con el botón de
  mostrar), el enlace «¿Olvidó su contraseña?» y el botón «Ingresar».
- El rol NO se escoge al entrar: lo da la cuenta.
- Sin sellos, sin cifras de éxito. Versión clara y versión oscura.
```

## Prompt 2 — Inicio (el tablero del día)

```
Pantalla «Inicio» del Motor de Glosas IA: lo que el auditor tiene que atender hoy.
- Arriba, cuatro tarjetas de cifra:
  - glosas abiertas (cantidad y valor);
  - por vencer en 48 horas;
  - listas para radicar;
  - en conciliación esta semana.
  Cada tarjeta lleva una línea de detalle y se puede pulsar para ir a la lista.
- Tabla «Lo que vence primero», con estas columnas:
  - factura y radicado;
  - entidad;
  - código de glosa y su causal;
  - valor objetado;
  - días hábiles que quedan, como píldora: roja hoy, ámbar 1 a 2 días, gris los demás;
  - estado del escrito;
  - botón «Abrir».
- A la derecha:
  - «Mesas de conciliación de esta semana», en tarjetas con entidad, día, hora, enlace
    de la reunión y responsable;
  - «Escritos que el motor dejó NO LISTO», con el motivo de cada uno.
- Abajo, un gráfico de barras horizontales «Valor glosado por entidad», con lo
  objetado, lo aceptado y lo que sigue en trámite.
```

## Prompt 3 — Bandeja de glosas (la pantalla principal)

```
Pantalla «Bandeja de glosas» del Motor de Glosas IA: todo el caso en una sola pantalla,
sin cambiar de página.

Arriba hay pestañas con contador: «Todas», «Vencen en 48 h», «Asignadas a mí», «Listas
para radicar», «NO LISTO» y «En conciliación». Debajo, los filtros: entidad, grupo de
causal (tarifas, soportes, autorizaciones, cobertura, pertinencia, facturación), estado,
rango de fechas y rango de valor.

Columna izquierda (60 %): la tabla de glosas, con casilla de selección y estas columnas:
- factura y radicado;
- entidad y su NIT;
- paciente (nombre y documento con los últimos dígitos ocultos) y servicio;
- código de glosa;
- valor objetado;
- días que quedan;
- estado.
La fila escogida queda resaltada.

Columna derecha (40 %), la ficha del caso escogido, de arriba abajo:
1. Encabezado: factura, paciente, documento, entidad, procedimiento (CUPS y nombre) y
   fecha de la glosa.
2. Tres cifras: valor facturado, valor objetado y valor aceptado.
3. El motivo de la entidad, copiado entre comillas, con su código y su causal.
4. El estado del escrito: píldora «LISTO PARA RADICAR» o «NO LISTO», con la lista de
   motivos («Afirma la tarifa del contrato sin la fecha del servicio», «No pide el
   levantamiento de la glosa»…) y lo que hay que completar antes de radicar.
5. «Fundamentos», en fichas pequeñas: cada norma citada con su artículo y una marca de
   «verificada en el corpus».
6. «Escrito de respuesta»: el texto completo en un recuadro de lectura, con los botones
   Copiar, Volver a generar y Descargar en Word.
7. «Soportes de esta factura»: cada PDF con su nombre de archivo, el tipo de soporte
   (historia clínica, epicrisis, descripción quirúrgica…) y la página donde está lo que
   pide la glosa, con los botones Ver y Descargar. Un visor de PDF se abre en un panel
   lateral.
8. Al pie: «Marcar como radicada», «Enviar a conciliación» y «Asignar a otro auditor».
```

## Prompt 4 — Analizar glosa

```
Pantalla «Analizar glosa» del Motor de Glosas IA: el auditor pega la glosa y el motor
arma la respuesta.

Primer paso, un formulario en tarjetas:
- entidad;
- etapa (respuesta inicial o ratificación);
- número de factura;
- fecha de radicación;
- fecha de recepción;
- un área grande para pegar el texto de la glosa (puede traer varios códigos);
- un campo «Valor aceptado»;
- el botón «Analizar».
Mientras trabaja, una barra de pasos: leyendo la glosa, buscando soportes, revisando el
contrato, escribiendo, revisando citas.

Segundo paso, el resultado en dos columnas:
- A la izquierda, el recuadro del caso:
  - código y causal;
  - contrato y tarifa (o «NO DETERMINADO, falta la fecha del servicio»);
  - la liquidación con sus cifras;
  - los soportes encontrados, con su archivo y su página.
- A la derecha:
  - el escrito de respuesta;
  - encima, la píldora LISTO o NO LISTO con sus motivos;
  - debajo, «Revisión de citas», con cada norma y su resultado (verificada, derogada,
    no existe).
- Acciones: Copiar, Descargar Word, Guardar en la bandeja.
```

## Prompt 5 — Conciliaciones con calendario

```
Pantalla «Conciliaciones» del Motor de Glosas IA, con un calendario grande y dinámico.
- Vista principal: el calendario del mes, con vistas de semana y de día. Cada mesa es
  una tarjeta de color según su tipo (Glosas, Devoluciones, Cartera, SOAT, Circular
  030), con la entidad, la hora y las iniciales del responsable. Un día con varias
  mesas muestra «+2 más».
- Botón «Nueva mesa». Abre un panel lateral con:
  - entidad;
  - tipo de mesa;
  - fecha y hora de inicio y fin;
  - modalidad (presencial o virtual);
  - enlace de la reunión (Teams o Meet), con el botón «Unirse»;
  - lugar;
  - responsable del hospital;
  - delegados de la entidad;
  - facturas y valor a conciliar;
  - observaciones;
  - adjuntos.
- Al pulsar una mesa, su ficha muestra:
  - el estado (agendada, realizada, pendiente de acta, cerrada);
  - el valor conciliado;
  - el número de acta;
  - los botones «Generar acta» y «Descargar acta en PDF».
- A la derecha, la lista «Próximas mesas» y la lista «Mesas sin acta».
- Las mesas se agregan una por una, a medida que salen: no hay que planear el año.
```

## Prompt 6 — Objeciones DGH

```
Pantalla «Objeciones DGH» del Motor de Glosas IA: armar el archivo de objeciones que se
carga a Dinámica Gerencial.

Un asistente de tres pasos, con barra de avance:
1. Cargar: arrastrar el lote de glosas de la entidad y el export del DGH.
2. Cruce: una tabla con cada renglón y el servicio que el motor le asignó, con la
   confianza (alta, media, baja) en píldoras. Un contador dice «N renglones para
   revisar».
3. Revisar y descargar:
   - la hoja REVISAR, con lo que quedó sin cruce o en confianza baja, para que el
     auditor escoja el servicio de esa misma factura en un desplegable;
   - una lista de verificación con las reglas fijas, cada una con su marca verde:
     «CTNCENCOS vacía», «Ninguna celda de servicio vacía», «Código de glosa limpio» y
     «100 % de los renglones, valores sin cambiar»;
   - dos botones: «Descargar OBJECIONES (16 columnas)» y «Descargar CRUCE (respaldo)».
```

## Prompt 7 — Pre-auditoría

```
Pantalla «Pre-auditoría» del Motor de Glosas IA: revisar las facturas antes de
radicarlas, para que no las glosen.
- Arriba, una zona para cargar el lote de facturas y sus RIPS (JSON, Resolución 2275 de
  2023).
- Tarjetas con lo que encontró: sin observaciones, con advertencias y con errores que
  causarían devolución o glosa.
- Una tabla de hallazgos, con estas columnas:
  - factura;
  - paciente (con el documento oculto);
  - servicio;
  - qué encontró (por ejemplo «falta la autorización», «el soporte no trae la firma»,
    «el CUPS no está en el contrato»);
  - la causal que evitaría;
  - el valor en riesgo;
  - la gravedad.
- Un panel de detalle con el soporte y la página.
- Botones «Descargar informe en Excel» y «Marcar como corregida».
```

## Prompt 8 — Contratos y tarifas

```
Pantalla «Contratos y tarifas» del Motor de Glosas IA.
- A la izquierda, la lista de entidades, cada una con su contrato vigente, sus fechas
  de inicio y fin y una píldora (vigente, por vencer, vencido).
- Al escoger una entidad, a la derecha:
  - la ficha del contrato: número, modalidad, base tarifaria (por ejemplo «SOAT menos
    15 %»), otrosíes con sus fechas y los documentos PDF con Ver y Descargar;
  - la tabla de tarifas pactadas: CUPS, descripción, valor pactado, valor SOAT del año
    y la diferencia.
- Una calculadora «Liquidar un servicio»: escoger el CUPS, la fecha del servicio y la
  cantidad. Muestra la cuenta paso a paso, con la norma o la cláusula que la sustenta.
```

## Prompt 9 — Informes

```
Pantalla «Informes» del Motor de Glosas IA.
- Filtros arriba: periodo, entidad, auditor, causal y estado.
- Cuatro tarjetas de cifra:
  - valor glosado;
  - valor contestado;
  - valor aceptado;
  - valor recuperado.
  Cada una con su comparación contra el periodo anterior.
- Gráficos:
  - barras horizontales por entidad: objetado, aceptado y recuperado;
  - una dona por grupo de causal;
  - una línea de tiempo de glosas recibidas contra contestadas.
- Una tabla por auditor: glosas atendidas, días promedio de respuesta, escritos NO
  LISTO corregidos y valor gestionado.
- Botones «Exportar a Excel» y «Exportar a PDF». Cada cifra se puede pulsar para ver
  las facturas que la forman.
```
