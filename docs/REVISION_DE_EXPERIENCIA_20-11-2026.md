# Revisión de experiencia de uso del Motor de Glosas (20-11-2026)

**Qué es.** Una revisión de solo lectura de la página única del motor: navegación,
flujo de trabajo, claridad de la IA, estados de carga, textos, accesibilidad y
rendimiento con unas 7.000 glosas abiertas. Trae 44 hallazgos (F-01 a F-44), 15
cambios priorizados y lo que no se debe tocar.

**De dónde salió.** Yesid la pegó en el chat el 20-11-2026 con esta orden:
«vamos a trabajar este fin de semana con esto para que el lunes ya empezar con
toda». El texto de abajo va **tal cual** lo pegó. Quien la escribió leyó el código
de antes de los cambios de ese mismo día (PN-63 a PN-66): lo que cambió después va
al final, en «Estado al 20-11-2026».

**Cómo se usa.** Cada cambio que se haga se marca al final, con su fecha y su PR.
Lo que choca con una decisión ya tomada no se hace sin que Yesid decida (está en
la misma sección final).

---

SINAC · Motor de Glosas — E.S.E. HUS

Fecha: 20 de noviembre de 2026 Alcance: página única / (shell static/v2.html),
pantallas propias de static/v2/ y pantallas heredadas que se muestran embebidas.
Contexto de uso: auditores de glosas con ~7.000 glosas abiertas; flujo real:
subir libro de cartera → clasificación del motor → triage (Bandeja y Buzón) →
analizar y verificar soportes → redactar y radicar → conciliar. Naturaleza:
revisión de solo lectura. No se modificó ningún archivo, ni se ejecutó la
aplicación. Todo lo que sigue sale de leer el código y los textos que ve el
usuario.

## 1. Mapa de pantallas y archivos

La app es hoy una sola página (/) con un menú lateral por etapas y un contenedor
que cambia de pantalla. La mayoría de las pantallas propias están en static/v2/;
las que todavía no se migraron se cargan dentro de un iframe con la página
clásica escondida detrás (static/index.html).

| Pantalla | Ruta | Frontend | Backend / lógica |
|---|---|---|---|
| Ingreso y armazón (menú, cabecera, rutas) | / · #/inicio | static/v2.html (login, layout) · static/v2/v2-base.js (sesión, MENU, FAMILIAS, rutas, avisos, formatos) · static/v2/v2.css · static/sinac-ds.css | app/api/routers/auth_router.py (POST /token), app/api/deps.py (roles, 403/428) |
| Inicio | #/inicio | static/v2/v2-inicio.js (tarjetas, embudo, normas, caso del mes, “lo que vence primero”, mesas, validaciones) | /bandeja-glosas/resumen y /bandeja-glosas (app/api/routers/bandeja_glosas.py, app/services/bandeja_glosas.py); /inicio/cifras-del-mes (app/api/routers/inicio_del_mes.py, app/services/inicio_del_mes.py); /agenda-conciliaciones |
| Subir Excel (entrada única) | #/entrada | static/v2/v2-entrada.js → mostrarEntrada(), subir(), seguir(), pintarResultado(), accionesHtml() | app/api/routers/entrada_unica.py; app/services/entrada_unica.py, procesos_entrada.py, envios_factura.py; importación: POST /glosas/importar-recepcion |
| Buzón (incidencias y reportes) | #/buzon · #/admin-sugerencias | static/v2/v2-entrada.js → mostrarBuzon(), cargarBuzon(), tarjetaIncidencia(), accion() | app/api/routers/buzon.py; app/services/buzon.py; app/api/routers/sugerencias.py (Mis reportes) |
| Bandeja de glosas | #/bandeja | static/v2/v2-bandeja.js (lista, pestañas, ficha, soportes, acciones) | app/api/routers/bandeja_glosas.py; app/services/bandeja_glosas.py; veredicto_guardado; índice de soportes (/bandeja-glosas/{id}/soportes, /soportes-auto/archivo) |
| Analizar glosa | #/analizar | Heredada: static/index.html (#p-analizar) dentro de iframe; puente static/v2/v2-embebidas.js + static/embebida.js | app/api/routers/analizar.py y servicios de análisis |
| Conciliaciones | #/conciliacion | Heredada en iframe (static/index.html) + static/conciliacion-calendario.* | app/api/routers/conciliacion.py, agenda_conciliaciones.py |
| Radicar respuestas (portales, por entidad, automatización) | #/radicar, #/radicar-entidades, #/automatizacion | #/radicar-entidades: static/v2/v2-radicacion.js; las otras, heredadas | app/api/routers/radicacion.py, bots.py, automatizaciones.py |
| Objeciones DGH / Glosas ADRES | #/objeciones-dgh, #/glosas-adres | Heredadas en iframe | app/api/routers/objeciones_dgh.py, glosas_adres.py |
| Vencimientos / Mis glosas / Historial | #/vencimientos, #/mis-glosas, #/historial | Heredadas en iframe (pestañas de la familia «Bandeja») | app/api/routers/mi_dia.py, usuarios.py, glosas.py |
| Facturas nuevas (pre-auditoría, radicar facturas, validadores) | #/preauditoria, #/radicar-facturas, #/validador, #/validador-adres | v2-radicar-facturas.js, v2-validadores.js; pre-auditoría y pre-auditoría previa, heredadas | app/api/routers/preauditoria.py, radicar_facturas.py, validador*.py |
| Consultar (tarifas, normas, contratos, malla, soportes) | #/consulta-normativa, #/normas, #/contratos, #/malla, #/soportes | Heredadas en iframe | consulta_normativa.py, contratos.py, malla.py, soportes.py |
| Informes | #/informes, #/mando, #/dashboard | v2-pantallas.js (informes y plazos propios); mando y tablero, heredados | app/api/routers/informes.py, dashboard_ejecutivo.py |
| Administración | #/mi-cuenta, #/usuarios, #/audit, #/papelera, #/expediente, #/diagnostico | Mixtas: cuenta y sugerencias propias; el resto, heredadas | usuarios.py, audit.py, papelera.py |
| En prueba | #/pre-auditoria, #/salud-total | Heredadas | pre_auditoria.py, salud_total.py |

Dato clave del mapa: conviven dos interfaces. El menú y las pantallas nuevas usan
v2.css/sinac-ds.css; Analizar, Conciliación, Mis glosas, Vencimientos, Historial,
Radicar, Objeciones DGH, Contratos, Normas y Administración siguen siendo la
página clásica dentro de un marco. Eso explica buena parte de las
inconsistencias de los puntos 6 y 7.

## 2. Arquitectura de información y navegación

Hoy el menú tiene 7 etapas + 2 grupos plegados, y colapsa familias en pestañas
(FAMILIAS en static/v2/v2-base.js). Con esa colapsación, coordinación ve ~23
entradas de primer nivel y el gestor ~19. Sigue siendo un menú de configuración
de producto, no un menú de trabajo diario: el auditor tiene que saber en qué
etapa vive cada cosa para encontrarla.

### Hallazgos

**F-01 · Alto · Navegación · static/v2/v2-base.js (MENU y FAMILIAS)** Qué está
mal: hay tres caminos para el mismo trabajo y nombres que no lo dicen.

- Cargar datos: «Subir Excel» (#/entrada), «Importar recepción»
  (#/importar-recepcion) e «Importación masiva» (#/importacion-masiva) son tres
  pantallas de la misma tarea; en el menú quedan colapsadas como «Libro de
  Cartera», que no es el nombre de ninguna.
- Radicar respuestas: «Radicar respuestas en portales», «Radicar respuestas por
  entidad» y «Automatización» conviven con «Objeciones DGH» y «Glosas ADRES».
- Plazos: «Vencimientos» (pestaña de Responder) y «Radicación y plazos» (etapa
  Cerrar) miden lo mismo.

Cambio concreto: dejar una entrada por trabajo, con pasos internos:

- Entrada (Subir libro → revisión → importar → ver lo importado).
- Bandeja con vistas guardadas (Abiertas, Vencidas, Por vencer, Ratificadas,
  Cerradas) y «Vencimientos» como vista, no como pantalla.
- Radicar como un solo centro con pestañas «Por entidad», «Portales» y «Robots».
- Buzón de incidencias junto a Entrada (o como campana), no en otra etapa.
- Sacar «Analizar glosa» del menú: es una acción sobre una glosa, no un destino
  vacío. Objetivo: ≤ 12 entradas de primer nivel para el gestor.

**F-02 · Alto · Navegación · static/v2/v2-base.js (pintarMenu, ETAPAS)** Qué está
mal: las etapas están numeradas 1–7, pero el orden real del trabajo no es el que
se recorre: el auditor entra por Inicio, salta a Bandeja, vuelve a Inicio, y las
pantallas que más usa (Bandeja, Analizar) están en la etapa 2 mientras
«Radicación y plazos» está en la 4. La numeración sugiere un proceso lineal que
la app no obliga a seguir.

Cambio concreto: quitar los números o convertirlos en un indicador de progreso
solo dentro de la ficha de una glosa (Recibida → Analizada → Respondida →
Radicada → Conciliada). El menú, sin números, agrupado por verbo.

**F-03 · Medio · Navegación · static/v2/v2-base.js (MUDADAS) y
static/v2/v2-embebidas.js** Qué está mal: los enlaces viejos y las pantallas
heredadas siguen vivos por dentro. El usuario puede acabar en una pantalla
clásica con su propio menú y su propio aspecto, sin señal clara de que sigue
dentro del motor. La «vuelta» depende del botón Atrás del navegador.

Cambio concreto: mientras exista el iframe, añadir una barra de contexto
explícita («Está en Analizar glosa · Volver a la bandeja») y asegurar que cada
pantalla heredada recibe el estado de vuelta (glosa, pestaña y filtros). A medio
plazo, migrar Analizar; es la pantalla que rompe el flujo.

**F-04 · Medio · Navegación · static/v2.html (barra superior)** Qué está mal: el
buscador global promete «Buscar por factura, radicado o paciente…», pero no dice
dónde busca ni qué pasa al enviar; y la entidad de la barra filtra Inicio y
Bandeja, pero no Informes ni Conciliaciones, sin indicarlo. El usuario cree que
el filtro es global.

Cambio concreto: etiquetar el alcance («Buscar en la bandeja») y mostrar un chip
persistente «Filtrando por: SANITAS ✕» en toda pantalla donde el filtro aplique.
Si una pantalla no lo respeta, decirlo.

## 3. Recorrido del flujo completo: dónde se pierde el usuario

| Paso | Qué ve hoy | Dónde se pierde |
|---|---|---|
| 1. Subir el libro | Zona de arrastre + barra de avance con sondeo cada 1,5 s | Si se recarga o se sale, el resultado no vuelve: fuera del ?proceso= la pantalla queda vacía |
| 2. Revisión del motor | Pasos, cifras, incidencias, entidades, robots y acciones, en una sola página larga | La acción que importa («Importar a la bandeja») queda debajo de dos tablas largas |
| 3. Importar | Ventana de autorización | Solo aparece si el archivo sigue en memoria; tras recargar, hay que volver a subirlo |
| 4. Ver lo importado | Aviso: «su avance está en Importar recepción» | Esa pantalla es solo de coordinación; un gestor que importó no puede verla, y la Bandeja no filtra por proceso |
| 5. Triage en Bandeja | Lista de 30 por página, 10 pestañas, filtros causal/entidad/búsqueda | No hay filtro por responsable ni «sin asignar», ni asignación en bloque, ni «siguiente glosa» |
| 6. Abrir una glosa | Panel derecho con veredicto, caso, valores, conceptos, soportes, escrito y acciones | Mucho scroll antes de llegar a los soportes; el estado de la lista no se conserva al volver |
| 7. Analizar y verificar | Se abre otra interfaz (clásica) dentro de un iframe | Cambia el aspecto, se pierde el filtro y el contexto; volver exige Atrás |
| 8. Redactar y radicar | «Marcar respondida» y «Marcar radicada» son acciones separadas en la ficha | Se puede marcar radicada sin escrito ni respuesta; y radicar también vive en otras tres pantallas |
| 9. Conciliar | «Mesa de conciliación ↗» abre Conciliaciones con la entidad | No hay retorno ni constancia en la glosa de lo que pasó en la mesa |

### Hallazgos

**F-05 · Bloqueante · Subir Excel / Importar · static/v2/v2-entrada.js
(accionesHtml, importarABandeja)** Qué está mal: la autorización para cargar a la
bandeja depende de una variable en memoria (subido.archivo). Si el auditor
recarga, cierra la pestaña, o abre el proceso desde «Procesos anteriores», la
pantalla dice: «Para importarlo, vuelva a subir el libro en esta pantalla». Es
decir, el paso más importante del flujo se pierde por recargar, y obliga a subir
de nuevo un archivo que el motor ya tiene.

Cambio concreto: guardar el archivo (o su ruta temporal) en el servidor y
permitir «Importar a la bandeja» desde el proceso guardado, con su autorización
y su auditoría. El botón debe estar en la cabecera del resultado, no al final.

**F-06 · Alto · Subir Excel / Importar · static/v2/v2-entrada.js
(importarABandeja)** Qué está mal: tras importar, el aviso manda a «Importar
recepción», que en el menú es quien: 'coord'. El gestor que subió y autorizó el
libro no puede entrar a ver el avance.

Cambio concreto: devolver al proceso el identificador de importación y mostrar
el avance en la misma pantalla; añadir un enlace «Ver estas glosas en la
bandeja» con un filtro por proceso (#/bandeja?proceso=…). Si el rol no puede ver
una pantalla, no mandarlo a ella.

**F-07 · Alto · Bandeja · static/v2/v2-bandeja.js (fijarDireccion, mostrar)** Qué
está mal: la dirección solo guarda q y glosa. Pestaña, causal, entidad, alcance y
página viven en memoria: al recargar, al volver de Analizar o al compartir el
enlace, el usuario aterriza en «Abiertas» página 1. Con 7.000 glosas, eso es
volver a empezar el triage.

Cambio concreto: serializar todo el estado en la URL
(#/bandeja?pestana=vencidas&causal=TA&entidad=…&pagina=3&glosa=…) y restaurar la
posición de la lista al volver. Es el cambio de menor esfuerzo con mayor efecto
en el trabajo diario.

**F-08 · Alto · Bandeja · static/v2/v2-bandeja.js (filtros, pintarLista)** Qué
está mal: no hay forma de trabajar una cola: no se filtra por responsable, no hay
«sin asignar», no se asigna en bloque, no hay «siguiente glosa» tras responder y
no hay atajos de teclado. Para 7.000 glosas el gestor hace clic, vuelve, busca,
clic.

Cambio concreto: añadir a la barra de filtros «Responsable» (incluido «Sin
asignar») y una acción de asignación en bloque; en la ficha, «Guardar y pasar a
la siguiente»; teclado j/k para moverse y Enter para abrir.

**F-09 · Alto · Bandeja / Analizar · static/v2/v2-embebidas.js,
static/index.html** Qué está mal: el paso central —analizar y verificar
soportes— ocurre en otra interfaz. El usuario sale de la bandeja, cambia de
tipografía, de menú y de comportamiento, y al volver perdió el estado (F-07). Es
la mayor fractura del flujo.

Cambio concreto: migrar la ficha de análisis al armazón nuevo, o como mínimo:
misma cabecera y mismos estilos, botón «Volver a la bandeja» que restaure filtros
y glosa, y un aviso de contexto. No reescribir aún la lógica de análisis.

**F-10 · Alto · Bandeja (ficha) · static/v2/v2-bandeja.js (accionesDe)** Qué está
mal: «Marcar radicada» aparece siempre que el usuario puede editar, aunque no
haya escrito ni se haya marcado respondida. Permite registrar una radicación sin
respuesta y deja el dato sucio para conciliación y auditoría.

Cambio concreto: mostrar «Marcar radicada» solo si hay escrito y la glosa está
respondida (o pedir confirmación explícita con motivo). Añadir en la ficha una
línea de estado del trámite: Recibida → Analizada → Respondida → Radicada.

**F-11 · Medio · Radicar · menú y static/v2/v2-radicacion.js + heredadas** Qué
está mal: radicar se hace desde cuatro sitios (por entidad, portales,
automatización, «Marcar radicada» en la ficha) sin un registro único visible de
qué se radicó, cuándo y con qué número.

Cambio concreto: un solo «Radicar respuestas» con pestañas por canal y, al
terminar, escritura del radicado en la glosa. La ficha debería mostrar el
histórico de radicaciones, no solo el último número.

**F-12 · Medio · Conciliaciones · static/v2/v2-bandeja.js (conciliacion) +
pantalla heredada** Qué está mal: el botón abre Conciliaciones con la entidad,
pero no vuelve ni deja constancia en la glosa. El auditor tiene que recordar qué
glosas llevó a la mesa.

Cambio concreto: pasar también glosa y, al cerrar la mesa, ofrecer «Volver a
esta glosa»; mostrar en la ficha el resultado de la mesa (fecha, estado, valor).

## 4. Claridad de la IA: ¿se entiende qué hizo el motor y por qué?

Lo que ya está bien y conviene conservar: el veredicto es lo primero de la
ficha, con color y sello («Listo para radicar», «No listo», «El escrito cambió»,
«Sin calificar»); los motivos de bloqueo se listan; y hay una advertencia honesta
cuando la calificación se hizo en lote, sin IA, diciendo qué se revisó y qué no.
Es el mejor rasgo de producto de la app.

**F-13 · Alto · Bandeja (ficha) · static/v2/v2-bandeja.js (pintarFicha) y
app/services/bandeja_glosas.py (ficha)** Qué está mal: el veredicto dice qué
concluyó el motor, pero no qué revisó. «Listo para radicar» no enumera los puntos
que pasó (soportes, folios, citas de normas, valores, código de respuesta). El
auditor tiene que confiar o abrir otra pantalla. Cambio concreto: dentro de la
banda del veredicto, un bloque plegable «Qué revisó el motor» con 5–7
comprobaciones y su resultado (✔/✘/sin dato), y la fecha de la última
calificación. Mismo componente en la ficha y en Inicio.

**F-14 · Alto · Bandeja / Inicio · static/v2/v2-bandeja.js,
static/v2/v2-inicio.js** Qué está mal: la «Confianza 82 % · alto» aparece sin
definición. No se explica de qué está hecha ni cómo se usa para decidir. Para un
auditor, un porcentaje sin criterio es ruido o, peor, una falsa garantía. Cambio
concreto: añadir un «¿Qué es?» junto al porcentaje, con los factores que pesan
(cláusula, precedente, soportes, citas, cálculo) y una frase de uso: «sirve para
priorizar la revisión, no para decidir si se radica». Decisión de producto
pendiente: si el número no cambia ninguna acción, esconderlo hasta que la
cambie.

**F-15 · Medio · Bandeja (clasificación) · static/v2/v2-bandeja.js («El caso» /
«Lo que glosa la entidad»)** Qué está mal: la ficha muestra el código (TA0201),
el nombre de la causal y la cita de la entidad, pero nunca dice por qué el motor
la clasificó en esa familia. El usuario ve el resultado de la clasificación, no
su sustento. Cambio concreto: añadir «Por qué se clasificó así» con 1–3 viñetas:
código y concepto de la glosa, documento o servicio que la respalda, y qué falto
o coincidió. Sin jerga: «La entidad cobra un servicio que el contrato no cubre».

**F-16 · Medio · Inicio / Bandeja · static/v2/v2-inicio.js («Validaciones
pendientes»), static/v2/v2-bandeja.js** Qué está mal: cuando el motor no guardó
el motivo, la interfaz escribe «El motor no guardó el motivo: ábrala para verlo»
o «El motor no guardó el motivo: ábrala en Analizar». Es un fallo interno contado
como si fuera una instrucción. Cambio concreto: mostrar «No se pudo leer el
motivo. Vuelva a calificarla» con un botón que dispare la calificación; y
registrar el fallo para el equipo, sin exponerlo como texto principal.

**F-17 · Medio · Subir Excel (resultado) · static/v2/v2-entrada.js** Qué está mal:
el resultado explica muy bien lo que hizo (Recibido → Reconocido → Revisado → Al
buzón → Reporte) y luego mezcla 6 tarjetas, una tabla de incidencias, una de
entidades, tablas de robots por factura y el historial. La IA queda bien
contada; lo que sigue, no. Cambio concreto: conservar la línea de pasos y
resumir en tres preguntas: «¿Qué encontré?», «¿Qué necesita tu autorización?»,
«¿Qué sigue?». Las tablas, plegadas por defecto; la autorización, siempre
visible.

**F-18 · Bajo · Inicio · static/v2/v2-inicio.js (embudo, «El caso del mes»)** Qué
está mal: el lenguaje es claro, pero mezcla metáforas y tecnicismos: «El embudo
del dinero», «se sostuvo», «ratificada», «sin anotar». Cambio concreto: una línea
de ayuda por fila, en palabras del área, y un glosario corto accesible desde el
signo de interrogación. No cambiar los nombres de estado del motor.

## 5. Estados vacíos, de carga y de error

**F-19 · Medio · Global · static/v2/v2-base.js (V2.cargando, V2.error, V2.vacio)
y static/v2/v2.css** Qué está mal: hay tres lenguajes de carga distintos:
«Cargando…» plano del armazón, la rueda de V2.cargando() y textos sueltos como
«Leyendo las cifras…». No hay esqueletos: con agregados sobre 7.000 filas, Inicio
y Bandeja muestran huecos que colapsan y luego saltan. Cambio concreto: un solo
componente de carga (esqueleto con la forma del contenido + texto de estado
aria-live), usado en Inicio, Bandeja y Buzón. Mantener la rueda solo para
acciones puntuales.

**F-20 · Medio · Bandeja · static/v2/v2-bandeja.js (cargarCifras)** Qué está mal:
si falla el resumen, el error se traga (catch vacío): las pestañas se quedan sin
cifras y el usuario no sabe por qué. En el resto de la pantalla sí hay
«Reintentar». Cambio concreto: mostrar un aviso discreto sobre las pestañas («No
se pudieron leer las cifras · Reintentar») y no dejar el silencio.

**F-21 · Medio · Global · static/v2/v2-base.js (mensajeDe)** Qué está mal: los
errores de red y 500 están bien escritos, pero los 4xx muestran el detail del
backend tal cual; algunos detalles son técnicos o en inglés. Y el 500 dice «El
motor tuvo un problema…» sin código de referencia para soporte (solo la hora).
Cambio concreto: mapear los detail conocidos a frases del área; añadir un
identificador corto de error (request_id) copiable, no la hora.

**F-22 · Bajo · Subir Excel · static/v2/v2-entrada.js (subir)** Qué está mal: si
el archivo no es .xlsx, el único camino es volver a arrastrarlo; no hay botón
«Escoger otro» ni se conserva el nombre. El input se limpia siempre. Cambio
concreto: mostrar el error junto a la zona y un botón «Escoger otro archivo»;
conservar el nombre del último intento.

**F-23 · Bajo · Bandeja · static/v2/v2-bandeja.js (vacioDeLaLista)** Qué está mal:
el vacío es bueno (distingue «Todo al día» de «No hay glosas abiertas, hay N
ratificadas»), pero cuando hay filtros activos no ofrece limpiarlos. Cambio
concreto: añadir «Quitar los filtros» en el estado vacío con filtros.

## 6. Consistencia de textos, formato de cifras y fechas

**F-24 · Alto · Global (pestaña del navegador / PWA) · static/v2.html (<title>)**
Qué está mal: el título es «Motor de Glosas — página nueva». Es lo que se ve en
la pestaña, en el historial, en el acceso del celular y al guardar como
aplicación. Cambio concreto: «SINAC · Motor de Glosas — E.S.E. HUS», y dejar que
cada pantalla lo complete como ya hace v2-base.js.

**F-25 · Medio · Varias · static/v2.html, static/v2/v2-entrada.js,
static/v2/v2-base.js** Qué está mal: el producto habla de sí mismo como si el
usuario conociera versiones anteriores: «las mismas de la página de siempre»,
«la importación de recepción de siempre», «la regla de Vencimientos». Para quien
entra hoy, «la página de siempre» no existe. Cambio concreto: nombrar la función,
no su historia: «con su correo y clave del motor», «con la importación de
recepción», «con la regla de plazos del hospital».

**F-26 · Medio · Entrada · static/v2/v2-base.js (MENU/FAMILIAS) +
static/v2/v2-entrada.js** Qué está mal: la misma tarea tiene cuatro nombres:
«Subir Excel» (menú y pantalla), «Libro de Cartera» (pestaña), «Entrada única»
(miga) y «Carga única» (comentarios). Además, «Subir Excel» describe el archivo,
no el trabajo. Cambio concreto: un solo nombre: Entrada de cartera, con pasos
«Subir libro», «Revisión», «Importar». El archivo se describe aparte («libro
GLOSAS_Y_DEVOLUCIONES»).

**F-27 · Medio · Bandeja · static/v2/v2-bandeja.js (tabla de Inicio y ficha)** Qué
está mal: el mismo dato se llama «Glosado», «Valor objetado» y «En disputa»; la
columna «Escrito» muestra en realidad el veredicto del escrito; «Término» son
días hábiles restantes. Tres nombres para un concepto y un nombre que promete
otra cosa. Cambio concreto: «Valor glosado» (una vez) y «En disputa» solo para el
saldo abierto; «Estado del escrito» en la columna; «Días hábiles restantes» en la
cabecera, con el valor corto en la celda.

**F-28 · Medio · Inicio · static/v2/v2-inicio.js (enMillones) vs. V2.cop** Qué
está mal: en la misma pantalla conviven «$ 4.812 M» (embudo), «$ 4.812.345»
(tablas y tarjetas) y «COP» como sufijo solo en las tarjetas. El valor exacto del
embudo está únicamente en el title (solo ratón). Cambio concreto: una regla:
cifras completas en tablas y fichas; compactas solo en visualizaciones, con el
valor exacto visible al enfocar (no solo al pasar el ratón) y la unidad siempre
escrita.

**F-29 · Bajo · Varias · static/v2/v2-inicio.js, static/v2/v2-bandeja.js** Qué
está mal: el símbolo «≤» aparece en pestañas y tarjetas («Vencen en ≤ 3 días
hábiles»), y las fechas de rango se abrevian sin año («Del 17/11 al 23/11»).
Fuera de contexto, «≤» se lee mal y el rango sin año es ambiguo en enero. Cambio
concreto: «hasta 3 días hábiles» y «Del 17 al 23 de noviembre».

**F-30 · Bajo · Entrada / Buzón · static/v2/v2-entrada.js** Qué está mal:
conviven «gravedad ALTA» (valor crudo en el filtro), «Gravedad alta» (texto) y
«Alta» (etiqueta). Lo mismo con «no listo» / «No listo» / «NO_LISTO» en distintas
capas. Cambio concreto: un diccionario único de etiquetas legibles y usarlo
también en los <option> de los filtros.

## 7. Accesibilidad

**F-31 · Alto · Global · static/v2/v2.css (html { font-size: 14px } y escalas)**
Qué está mal: la raíz es de 14 px y muchas piezas usan fracciones por debajo de
0.8 rem. En la práctica: etiquetas de estado y plazos a 10 px
(.v2-estado-escrito, .v2-plazo), textos secundarios a 11 px (.v2-tenue,
.v2-datos dt), cabeceras de tabla a 11 px y el cuerpo de tabla a 12 px. Para un
área que escanea miles de filas durante horas, es el hallazgo de accesibilidad
con más impacto real. Cambio concreto: raíz a 16 px; cuerpo mínimo 14 px; tablas
13–14 px; metadatos 12 px como mínimo; subir el interlineado de las filas
densas. Verificar que la tabla de la bandeja sigue cabiendo (es la que más
columnas tiene).

**F-32 · Medio · Global · static/v2/v2.css (--text4: #757682)** Qué está mal:
--text4 sobre el fondo claro da 4,27:1, por debajo de 4,5:1 para texto normal;
se usa en textos pequeños (por ejemplo .sn-fuera). Los verdes y ámbar sobre sus
fondos quedan en 4,57 y 4,51: pasan por muy poco, y a 10 px el margen
desaparece. Cambio concreto: usar --text3 (6,19:1) para todo texto informativo;
reservar --text4 para elementos no esenciales. Oscurecer un punto el verde y el
ámbar de las etiquetas.

**F-33 · Alto · Bandeja / Entrada / Buzón · static/v2/v2-bandeja.js
(pintarLista), static/v2/v2-entrada.js (filas de procesos e incidencias)** Qué
está mal: el teclado no llega a varias acciones. En «Procesos anteriores», el
<tr> tiene onclick y onkeydown pero no es enfocable (le falta tabindex), así que
la tecla Enter nunca ocurre. Lo mismo con las filas de incidencias del
resultado, que solo son clicables con ratón. La lista de la bandeja sí usa
enlaces (bien), pero el resto del flujo no. Cambio concreto: convertir esas filas
en enlaces o botones reales, o añadir tabindex="0" + role="button" + manejo de
Enter/Espacio. Probar todo el flujo de subir e importar solo con teclado.

**F-34 · Medio · Global (ventanas) · static/v2/v2-base.js (V2.ventana)** Qué está
mal: la ventana enfoca el primer campo y cierra con Escape, pero no atrapa el
foco: con Tab se sale al fondo y se puede activar un botón de la pantalla de
atrás. Tampoco marca el resto como inerte. Cambio concreto: ciclo de foco dentro
del diálogo, inert/aria-hidden en el fondo y devolución del foco al abridor (esto
último ya está). Es un cambio acotado en un solo componente.

**F-35 · Medio · Bandeja / menú / pestañas · static/v2/v2-bandeja.js
(pintarPestanas), static/v2/v2-base.js (pintarMenu, pintarPestanas)** Qué está
mal: las pestañas usan role="tab" y aria-selected, pero no tienen aria-controls,
no hay navegación con flechas y todas quedan en el orden de tabulación. El menú
lateral tampoco responde a flechas. El menú de «Más acciones» usa role="menu" sin
navegación por flechas. Cambio concreto: patrón de pestañas con tabindex móvil y
flechas ←/→; en el menú de acciones, flechas ↑/↓ y foco inicial en el primer
ítem (el foco inicial ya existe).

**F-36 · Medio · Global · static/v2/v2.css (objetivos táctiles)** Qué está mal:
los botones de paginación miden 26×26 px, los botones pequeños 30 px y los de
fila 28 px. En un portátil con touch o en el celular, son difíciles de acertar;
además el paginador es la única forma de recorrer 234 páginas. Cambio concreto:
mínimo 36×36 en escritorio y 44×44 en pantallas táctiles para paginación,
acciones de fila y cierre de avisos.

**F-37 · Bajo · Global · static/v2.html** Qué está mal: no hay enlace «Saltar al
contenido» y el foco del menú recorre ~20 entradas antes de llegar al contenido
en cada cambio de pantalla (el main sí recibe foco al navegar, lo que ayuda, pero
no al entrar por primera vez). Cambio concreto: enlace de salto visible al
enfocar y aria-current ya presente en el menú.

**F-38 · Bajo · Tablas · static/v2/v2.css (.v2-tabla)** Qué está mal: las tablas
no tienen <caption> ni scope="col"; la cabecera fija (position: sticky) solo
funciona si el contenedor tiene altura y desplazamiento, y en Inicio el
.tbl-wrap no la tiene. En la práctica, la cabecera se pierde al bajar por la
tabla. Cambio concreto: scope="col", un caption oculto con el nombre de la tabla
y altura máxima con desplazamiento donde se quiera cabecera fija (o quitarla
donde no funciona).

## 8. Rendimiento de listas largas (7.000+ glosas)

Lo que ya está bien y no hay que romper: la bandeja pagina de 30 en 30
(por_pagina, tope 100), la consulta de la lista no hace N+1 (trae los conceptos
aparte), el CSV avisa que baja solo 100 y remite a Informes, y hay un contador
que descarta respuestas que llegan tarde.

**F-39 · Alto · Inicio / Bandeja · app/services/bandeja_glosas.py
(abiertas_y_plazos, resumen)** Qué está mal: cada llamada a
/bandeja-glosas/resumen hace varias consultas y, sobre todo, trae a Python todas
las glosas «en juego» para calcular los días hábiles una por una. Con ~7.000
abiertas, eso es un recorrido completo de la tabla por request. Y se llama en
Inicio, en cada cambio de filtro de la Bandeja (cargarCifras) y en otras
pantallas. Es el cuello de botella estructural. Cambio concreto: (1) cachear el
resumen 30–60 s por combinación de rol/alcance/entidad; (2) calcular los tres
grupos en SQL usando dias_restantes ya persistido, refrescado al importar y en
una tarea diaria; (3) si se necesita el cálculo exacto, precalcular una tabla de
vencimientos en lugar de recorrer filas en cada visita.

**F-40 · Medio · Bandeja · app/services/bandeja_glosas.py (lista)** Qué está mal:
el orden usa COALESCE(fecha_recepcion, fecha_radicacion_factura), que no tiene
índice, así que cada página ordena el conjunto filtrado completo. Además se
ejecutan count() y SUM(valor_objetado) por request y se pagina con OFFSET, que se
degrada en las últimas páginas (234 en el peor caso). Cambio concreto: persistir
una fecha_base_plazo y un índice compuesto por ella (o usar el índice existente
ix_historial_alertas con dias_restantes); sustituir OFFSET por paginación por
clave (id/fecha) y mantener el total en caché.

**F-41 · Medio · Bandeja / barra de búsqueda · app/services/bandeja_glosas.py
(q)** Qué está mal: la búsqueda usa LIKE '%texto%' sobre factura, radicado,
consecutivo y paciente. Ningún índice sirve para un comodín al inicio; con 7.000
filas se nota, y empeora al crecer. El usuario busca facturas completas, que sí
podrían ir por prefijo. Cambio concreto: índices de trigramas para búsqueda libre
(o búsqueda por prefijo sobre las columnas normalizadas que ya existen), y
mantener el debounce de 300 ms. Mostrar «buscando…» mientras corre.

**F-42 · Medio · Inicio · static/v2/v2-inicio.js (mostrar)** Qué está mal: Inicio
dispara cuatro peticiones independientes (resumen, lista, no listos, cifras del
mes) y cada una trae y pinta su bloque. En un equipo modesto, la pantalla se arma
a saltos y el usuario ve cifras que aparecen tarde y sin esqueleto. Cambio
concreto: una sola carga inicial con esqueleto por bloque y cache del servidor;
refrescar solo lo que cambió al volver de una acción (hoy se recarga todo).

**F-43 · Bajo · Bandeja (ficha) · static/v2/v2-bandeja.js (cargarSoportes)** Qué
está mal: cada selección consulta el índice de PDF en el servidor de radicación;
al recorrer glosas de la misma factura se repite. Si el servidor no responde, el
aviso llega después de varios segundos. Cambio concreto: cachear por factura
(memoria del navegador y cache corta en el servidor) y pedir los soportes de la
factura una vez por sesión de triage.

**F-44 · Bajo · Buzón · static/v2/v2-entrada.js (cargarBuzon) y
app/services/buzon.py (resumen)** Qué está mal: el resumen lee todas las
incidencias en Python y la lista pinta hasta 200 tarjetas completas. Hoy el
volumen es bajo, pero crecerá con cada regla nueva y no hay paginación. Cambio
concreto: contar con GROUP BY en SQL y paginar la lista (o cargar de 30 en 30)
cuando pase de ~50 elementos.

## Cierre 1 · Los 15 cambios priorizados

Ordenados por impacto en el trabajo diario y dependencia. «Esf.» = esfuerzo
aproximado (S/M/L).

| # | Cambio | Por qué primero | Pantallas | Esf. |
|---|---|---|---|---|
| 1 | Entrada única real: un asistente (subir → revisar → importar → ver lo importado) con el archivo guardado en servidor, sin depender de la memoria del navegador | Es el arranque del flujo y hoy se rompe al recargar (F-05, F-06) | Subir Excel | M |
| 2 | Estado de la Bandeja en la URL (pestaña, causal, entidad, responsable, página, glosa) y restauración al volver | Sin esto, cada vuelta de Analizar reinicia el triage (F-07) | Bandeja | S |
| 3 | Triage operativo: filtro «Sin asignar»/Responsable, asignación en bloque, «siguiente glosa», atajos j/k | Es lo que convierte una lista de 7.000 en una cola de trabajo (F-08) | Bandeja | M |
| 4 | Radicación coherente: ocultar «Marcar radicada» sin respuesta y unificar radicar en un solo centro | Evita datos sucios y duplicidad de canales (F-10, F-11) | Bandeja, Radicar | M |
| 5 | Veredicto explicable: «Qué revisó el motor» + «por qué se clasificó así» + definición de la confianza | Es la confianza en la IA; hoy pide fe (F-13, F-14, F-15) | Bandeja, Inicio | M |
| 6 | Menú por trabajo: una entrada por tarea, ≤12 para el gestor; Buzón junto a Entrada; «Analizar» como acción | Reduce la desorientación de origen (F-01, F-02) | Menú | M |
| 7 | Analizar dentro del armazón (o contexto visible y retorno con estado) | Es la fractura más visible del flujo (F-03, F-09) | Analizar | L |
| 8 | Resumen con cache + cálculo en SQL, y no recalcularlo en cada tecla | Sostiene Inicio y Bandeja con 7.000 filas (F-39) | Inicio, Bandeja | M |
| 9 | Orden y paginación con índice (fecha_base_plazo / dias_restantes, sin OFFSET profundo) | Segunda mitad del rendimiento de la lista (F-40) | Bandeja | M |
| 10 | Tipografía legible: raíz 16 px, nada bajo 12 px, tablas 13–14 px | Impacto directo en fatiga y errores de lectura (F-31, F-32) | Global | S |
| 11 | Teclado y foco: filas enfocables, foco atrapado en ventanas, flechas en pestañas/menús, objetivos 36–44 px | Requisito de accesibilidad y velocidad de expertos (F-33 a F-36) | Global | M |
| 12 | Un solo lenguaje de carga y error: esqueletos, reintento visible, sin catch mudos, error con referencia | Hoy hay tres cargas y un fallo silencioso (F-19, F-20, F-21) | Global | S |
| 13 | Pasada de textos: título, «página de siempre», nombres de entrada/radicación, etiquetas de tabla | Coherencia y credibilidad del producto (F-24 a F-27) | Global | S |
| 14 | Búsqueda por prefijo/trigramas y estado «buscando» | La búsqueda es la vía rápida al caso (F-41) | Bandeja | M |
| 15 | Formato único de cifras y fechas (completas en tablas, compactas solo en gráficos, valor accesible) | Cierra la inconsistencia visible (F-28, F-29, F-30) | Global | S |

Sugerencia de secuencia: 1 → 2 → 3 → 4 (flujo y triage), luego 5 → 6 (comprensión
y navegación), luego 8 → 9 → 14 (rendimiento), y 10 → 11 → 12 → 13 → 15 en
paralelo como pasada de sistema de diseño.

## Cierre 2 · Qué NO tocar

- La banda del veredicto y sus cuatro estados. Es lo mejor resuelto del
  producto; los cambios propuestos la amplían, no la reemplazan.
- Las notas de «de dónde sale esta cifra» (atributos title/fuente). Son la
  defensa del motor ante una auditoría; no son ruido.
- Las reglas de privacidad del paciente (nombre solo para su gestor y
  coordinación; documento con últimos 4 dígitos, Ley 1581/2012). Ningún rediseño
  las relaja.
- Los estados y su semántica (LISTO, NO_LISTO, ESCRITO_CAMBIO, SIN_CALIFICAR,
  RATIFICADA, etc.). Se pueden renombrar etiquetas, nunca valores ni
  transiciones.
- La regla de plazos y días hábiles (vencimiento_dinamico, umbral crítico). Un
  cambio de presentación no debe tocar el cálculo.
- Los dos candados del CSV (sin nombre de paciente, apóstrofo ante fórmulas) y el
  tope de 100 con aviso.
- La importación y el análisis que ya funcionan dentro de las pantallas
  heredadas. Se migra la cáscara, no la lógica, en esta fase.
- La visibilidad del menú por rol. La propuesta de reducir entradas no debe
  ampliar permisos ni mostrar pantallas que el motor niega.
- La auditoría y las confirmaciones de acciones destructivas (eliminar con
  motivo, ventana de autorización de envíos).
- Los nombres de la norma («Res. 2284/2023», códigos de glosa, «RIPS», «DGH»).
  Son el idioma del área y de la entidad; se explican, no se traducen.
- Las pruebas de frontend de tests/test_frontend/: fijan textos, orden del menú e
  iconos. Cualquier cambio de etiquetas debe actualizarlas en el mismo trabajo.
- Los temas de temporada y el modo oscuro. Se mantienen; la pasada de
  accesibilidad debe verificar contraste en ambos.

## Cierre 3 · Textos y etiquetas a corregir

| Dónde | Texto actual | Texto propuesto |
|---|---|---|
| Pestaña del navegador (static/v2.html) | «Motor de Glosas — página nueva» | «SINAC · Motor de Glosas — E.S.E. HUS» |
| Ingreso | «Con su correo y su clave del motor, las mismas de la página de siempre.» | «Con su correo y su clave del motor.» |
| Menú / pantalla | «Subir Excel» | «Entrada de cartera» |
| Pestaña de la familia | «Libro de Cartera» | «Subir libro» |
| Miga | «Entrada única» | «Entrada de cartera» |
| Menú | «Buzón» | «Buzón de incidencias» |
| Menú | «Analizar glosa» | (quitarlo del menú; botón «Analizar» en la ficha) |
| Menú | «Radicación y plazos» | «Plazos y vencimientos» (o eliminarlo y dejar la vista en Bandeja) |
| Menú | «Bandeja de glosas» | «Bandeja» (la palabra «glosas» ya está en el producto) |
| Pestaña | «Vencen en ≤ 3 días» | «Vencen pronto (3 días)» / «Hasta 3 días hábiles» |
| Columna de la lista | «Término» | «Días hábiles restantes» |
| Columna de la lista | «Escrito» (muestra el veredicto) | «Estado del escrito» |
| Ficha | «Glosado» / «Valor objetado» / «En disputa» | «Valor glosado» y «Saldo en disputa» |
| Ficha (sin motivo guardado) | «El motor no guardó el motivo: ábrala para verlo.» | «No se pudo leer el motivo. Vuelva a calificarla.» |
| Inicio (tarjeta) | «Vencen en ≤ N días hábiles» | «Vencen en N días hábiles o menos» |
| Inicio (rango de mesas) | «Del 17/11 al 23/11» | «Del 17 al 23 de noviembre» |
| Resultado de subida | «El libro pasa de 15 MB, el tope de la importación.» | «El libro supera los 15 MB; la importación no lo admite.» |
| Resultado de subida | «Para importarlo, vuelva a subir el libro en esta pantalla.» | «Importar desde este proceso» (con el archivo ya guardado) |
| Buzón (filtro) | «Gravedad: todas» + opciones «ALTA/MEDIA/BAJA» | «Gravedad» + «Alta / Media / Baja» |
| Ventana de envío | «El robot entra a Zona Ser en el Chrome del robot…» | «El robot entra a Zona Ser en el navegador del PC de cartera…» |
| Ficha (confianza) | «Confianza 82 % · alto» | «Confianza 82 % (alto) · ¿qué es?» |
| Ficha (veredicto) | «El motor calificó el escrito y no le ve bloqueo para radicar.» | «Revisó 7 puntos y no encontró bloqueos. Ver el detalle.» |

## Visto bueno

Este documento no cambia el producto: ordena lo que hay y propone. El siguiente
paso recomendado es un plan de ejecución en tres entregas:

1. Flujo y triage (cambios 1–4): recuperar el trabajo perdido al recargar y
   hacer la bandeja operable con 7.000 filas.
2. Comprensión y navegación (cambios 5–7): explicar el veredicto y reducir
   destinos.
3. Sistema y rendimiento (cambios 8–15): tipografía, teclado, estados, textos y
   consultas.

Cada entrega debe actualizar las pruebas de tests/test_frontend/ que fijan textos
y orden del menú. Nada de esto se implementó todavía.

---

## Estado al 20-11-2026 (lo agregó Claude)

### Lo que cambió el mismo día, después de que se escribió la revisión

- **Salud Total ya no está en «En prueba»** (PN-64): va con las demás de
  «3 · Enviar». La fila «En prueba» del mapa queda solo con la pre-auditoría antes
  de facturar.
- **El gestor ya no tiene «Subir Excel» ni «Informes»** (PN-63): ni en el menú ni
  en las rutas. F-05, F-06, F-17 y F-22 quedan para coordinación y
  administración. El caso de F-06 («un gestor que importó no puede ver el
  avance») ya no se da: el gestor no importa.
- **«Radicar respuestas a glosas» tiene una primera pestaña «Qué hacer»**
  (PN-66): el estado del robot en palabras, lo pendiente en orden y lo ya
  radicado, cada gestor con sus facturas (PN-65). Es parte de F-11 y del cambio 4:
  el registro único de qué se radicó, cuándo y con qué número es el libro de
  radicación, y ahora se ve ahí. Lo que falta del cambio 4 es F-10 («Marcar
  radicada» en la ficha) y escribir en la ficha el histórico de radicaciones.
- Esa pestaña ya trae `<caption>` oculto y `scope="col"` en sus tablas (F-38) y
  letra de 14 px o más en lo que se lee (F-31), sin tocar el resto de la página.

### Lo que choca con decisiones ya tomadas (P-236: decide Yesid antes de hacerlo)

- **F-01, F-02 y el cambio 6 (menú por trabajo, ≤ 12 entradas, sin números,
  «Analizar» fuera del menú):** el menú por etapas numeradas es PN-26
  («dale, arranca con la fase 1, me gusta…», 09-11-2026), y PN-04 dice que no se
  quitan botones que se usan.
- **F-26 y el Cierre 3 (renombrar «Subir Excel», «Bandeja de glosas», «Buzón»,
  «Radicación y plazos»):** los nombres del menú los fijó PN-26. Un cambio de
  nombre también obliga a cambiar las pruebas de `tests/test_frontend/` y la
  guía de uso en el mismo trabajo.
- **F-31 (raíz de 14 a 16 px en toda la página):** cambia el tamaño de todas las
  pantallas a la vez, también las que ya se probaron una por una con Yesid. Se
  propone hacerlo por pantalla, empezando por la Bandeja, y mirar que la tabla
  siga cabiendo a 1366 px.
- **F-14 (esconder la «Confianza» si no cambia ninguna acción):** la misma
  revisión lo deja como «decisión de producto pendiente».

### Plan propuesto para el fin de semana (PN-67; el orden lo propuso Claude)

1. **Entrega 1, cambios 1 a 4**, en este orden: 2 (el estado de la Bandeja en la
   dirección, esfuerzo S), 4 (F-10), 3 (triage) y 1 (la entrada con el archivo
   guardado en el servidor, solo coordinación desde PN-63).
2. Cada cambio con su prueba, su batería VERDE y su PR, como siempre.
3. Lo que choca con decisiones ya tomadas (arriba) no se toca hasta que Yesid
   diga.
