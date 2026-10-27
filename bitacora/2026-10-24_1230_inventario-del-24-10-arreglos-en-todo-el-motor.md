### Inventario del 24-10: arreglos en todo el motor (24-10)

Yesid pidió «seguir con la implementación de mejoras a nivel de todo» y
mejorar el motor por dentro y en pantalla. Se trabajó sobre el inventario con
evidencia del 24-10: cada punto se comprobó antes de tocarlo, con una prueba
que fallaba con el código de antes y pasa con el de ahora. Son 23 cambios
pequeños, cada uno con su commit. Ninguno cambia una cifra que mande la
entidad ni decide algo que le toque a Yesid.

**Conciliación y mesa**
- **El acta espera lo último que se escribió.** Con la red lenta, el acta
  (Excel, PDF y optimizada) podía salir sin el último valor escrito, mientras
  la pantalla decía «Guardado.». Ahora la descarga y el cierre esperan los
  guardados en camino. Si algo no se guardó, no se descarga y se dice.
- **«Abrir mesa» pasó de 20,7 s a 2,6 s.** Con la hoja del 22-10 (11.239
  renglones) y un historial de 30.000 glosas, el motor hacía 22.367 consultas.
  Ahora pregunta una vez por cada pareja factura-código: 553 consultas. Es muy
  probable que esto sea lo que en el PC pasaba de los 100 s, pero falta
  comprobarlo allá (ver PENDIENTE).
- **Cómo se ve la pantalla:**
  - a 1366 px, las columnas de ítem y factura quedan fijas al recorrer la
    tabla;
  - en modo oscuro, las tarjetas ya no quedan blancas;
  - los botones secundarios se distinguen de los principales.
- **El cierre de otra persona.** Si otra persona ya la había cerrado, ahora se
  dice «Esta mesa ya estaba cerrada… No se cambió nada». Antes salía «Mesa
  cerrada. Se guardaron 0 tipificación(es)», como si el cierre fuera propio.
- **Los soportes de la mesa entran por pedazos.** Se escriben de a 1 MB y se
  cortan a los 50 MB mientras llegan. Antes el archivo se cargaba entero en la
  memoria del motor antes de mirar el tope.
- **Pruebas nuevas para las tres descargas del acta.** Ahora se prueba qué
  pasa si falta la plantilla y si el armado falla. Si un despliegue pierde la
  plantilla, la batería lo nota antes que la audiencia.

**Mis glosas**
- **Ya no se esconden glosas sin responder.** La lista tiene un tope de 200.
  Con 231 asignadas, 15 sin responder quedaban por fuera, sin ningún aviso.
  Ahora las abiertas van primero y la pantalla avisa si no se ven todas.
- **El color y los días son los de hoy**, igual que en Vencimientos. Antes
  eran los del día de la importación: una glosa de hace 32 días seguía en
  verde, con 15 días. El aviso rojo de «vencen en 24 h» también la cuenta.
- **El número del menú se lee.** «99+» quedaba gris sobre rojo.
- **«Respondidas» muestra las mismas que cuenta.** Antes decía 86 y mostraba
  54.
- **Una vista que no trae nada lo dice**, con un botón para quitarla.

**Historial**
- **Filtro de estado completo.** Ofrece «Sin responder», «Requiere soportes»,
  «Ratificada» y «Conciliada», y la tabla tiene columna de estado.
- **Filtros visibles.** Si la tabla queda vacía por los filtros, lo dice y
  ofrece «Quitar todos los filtros».
- **Los días son los de Colombia.** Lo guardado después de las 7 p. m. caía en
  el día siguiente, también en el Excel que va a radicación.

**Expediente de la glosa**
- **La mesa de conciliación se ve.** El expediente, el Centro Documental y el
  asistente IA muestran las mesas por las que pasó la glosa: número del acta,
  fecha, si está cerrada y lo que quedó en su renglón (acepta IPS, levanta
  EPS, ratificado). Antes solo leían la tabla vieja de conciliaciones, y una
  glosa ya conciliada parecía no haber ido nunca a la mesa.
- **Las horas ya no salen 5 horas corridas.** Pasaba en la línea de tiempo,
  las versiones, los comentarios y el paquete de evidencia: un evento de las
  11:37 a. m. salía a las 4:37 p. m.
- **El acta vieja baja con su extensión.** Antes bajaba como «Acta 710», sin
  extensión. Ahora es `acta-conciliacion-710.html`, con la nota de cómo
  guardarla en PDF (Ctrl+P).

**Recepción, cargues y bots**
- **Recepción sin la columna VALOR GLOSA.** Si el valor viene con otro nombre
  («VALOR GLOSA INICIAL», «VR GLOSA»), la pantalla lo dice y esas glosas no se
  mandan a la IA. Antes entraban todas en $0 y se pagaba un dictamen por cada
  una. Cada fila con el valor negativo o en $0 deja un aviso con su factura.
- **OBJECIONES de FAMISANAR, SAVIA y SALUD TOTAL.** La factura y el valor se
  leen solo por el nombre de la columna. Antes, si la entidad metía una
  columna nueva, el archivo salía con el número de OTRA columna y las reglas
  pasaban en verde.
- **OBJECIONES avisa los renglones en negativo o en $0.** No los quita ni los
  cambia: eso lo decide Yesid (P-111).
- **Un Excel mal armado ya no apaga el motor.** Con un VCO con el título
  cambiado o un reporte del ADRES con otro encabezado, el bot se despedía y
  cerraba el motor para todos. Ahora es un aviso que dice qué revisar.
- **Detallado del ADRES.**
  - La bitácora separada por comas o con los títulos en minúscula se lee.
  - Si no es la bitácora, se dice qué llegó y no se borra el detallado que ya
    tenía el paquete. Antes cargaba 0 renglones, en silencio, y borraba lo que
    había.
- **Lotes de COOSALUD y SIMED.** Una hoja en blanco o un archivo que no es
  Excel ya no dan «Internal Server Error»: se dice qué tiene el archivo.
- **Tarifas.** «Reemplazar» ya no deja a la EPS sin tarifas si falla el
  guardado: o entra el archivo nuevo completo, o quedan las de antes.

**Mensajes de error**
- **Dato rechazado.** Ya no sale «Error · [object Object]». Sale en español,
  por ejemplo: ««Observación» es muy largo: máximo 4000 caracteres.»
- **Error inesperado.** Ya no sale «Internal Server Error». Dice que revise si
  quedó hecho antes de repetirlo, con la hora para el chat.
- **Excel que no abre.** Ya no sale «File is not a zip file». Pasa con
  contraseña, con un .xls viejo o con una descarga a medias, y ahora se dice
  qué hacer: «Guardar como → Libro de Excel (.xlsx)».
- **Re-analizar, análisis caído y OBJECIONES.** Dicen qué pasó y qué hacer,
  sin el error de Python.

**Velocidad del motor**
- **Los indicadores del encabezado usan el índice de fecha.** Los pide cada
  pantalla abierta cada 30 s. Además, el mes es el de Colombia.
- **Dos índices nuevos.** Uno para el aviso de «factura ya cargada» y otro
  para el seguimiento del lote masivo. El motor los crea solo al arrancar, sin
  tocar datos.

Todo lo de arriba está probado con datos armados a propósito. Ninguno de estos
arreglos se ha corrido todavía contra un caso real en el PC (mandamiento 12).

**Revisión en contra y sus 17 arreglos (24 al 26-10)**

Antes de abrir el PR se revisó en contra toda la tanda. Seis revisores
trabajaron, uno por zona, y cada hallazgo lo confirmaron dos verificadores
independientes. Encontraron 17 defectos reales, casi todos de esta misma
tanda. Cinco hallazgos más se refutaron y no se tocaron.

**Lo que costó.** La revisión gastó 61 agentes y unos 6,8 millones de tokens
en 2 horas. Antes de lanzarla se anunciaron «20 a 30 agentes y 20 a 40
minutos»: fue unas tres veces más, y es muy probable que eso llevara la cuenta
de la organización a su tope mensual de gasto (mandamiento 4). Los arreglos se
cortaron por ese tope, y el 26-10 Yesid pidió: «haga los 17 arreglos uno por
uno, sin agentes». Se hicieron así, cada uno con la prueba que falla primero y
su propio commit.

**Mis glosas y el aviso rojo**
1. «Vencen en 24 h» contaba glosas ya respondidas, radicadas en la EPS o
   parcialmente aceptadas, y no cuadraba con la lista que abre su botón.
   Ahora los dos usan la misma regla.
2. El mismo aviso había pasado de 0,03 s a 4 s con 10.000 glosas viejas.
   Ahora tarda 0,01 s con 10.000 respondidas y 0,56 s con 10.000 abiertas.
3. Una respondida que la EPS ratificó o aceptó salía «⚡ VENCIDA».
4. Una glosa ya contestada volvía a Pendientes si su gemela respondida quedaba
   por fuera del tope de 200. Además, lo que el administrador escondió por
   duplicado ya no cuenta.
5. Con «Ver todas», las sin responder también van primero.
6. Una vista cuyas glosas esconde la pestaña lo dice, y ofrece «Ver las N de
   la vista».
7. La gráfica de tendencias del tablero cuenta por el mes de Colombia, igual
   que la tarjeta del mes.

**Mesa y expediente**
8. El acta y el cierre esperan a que se guarden las firmas.
9. El renglón que nadie decidió dice «sin decidir · pendiente $X» en el
   expediente y en la carpeta, con la misma regla de la mesa.
10. «La cerró otra persona» sale solo cuando de verdad fue otra persona.
11. Si la subida de un soporte falla después de guardar su renglón, el
    archivo no se borra.

**Avisos y registro**
12. El CSV de Historial usa el día de Colombia.
13. En SIMED, el aviso de hoja en blanco nombra la hoja que lee su robot.
14. ADRES: el aviso dice si el detallado quedó o si se borró al recargar el
    reporte.
15. Recepción: «entró en $0» ya no sale si la glosa conservó su valor.
16. El aviso de columna faltante de SAVIA llega completo a la pantalla
    Automatizaciones.
17. Un dato rechazado ya no deja copiado en el registro lo que mandó el
    usuario.

**Visto de paso.** El 26-10 la batería dio ROJO solo por la fecha: del 25 al
31 de octubre la pantalla se pinta de Halloween, y el botón principal quedaba
naranja con letra blanca (contraste 3,56; el mínimo es 4,5). Pasaba también
con el Día de la Madre, el Día del Trabajador, el tema de lanzamiento y el 20
de Julio, cuyo amarillo daba 1,92. Esos cinco temas llevan ahora un tono
fuerte para la letra y los botones. Una prueba nueva mira todos los temas a la
vez, no solo el del día en que corre la batería.

#### PENDIENTE
- **Medir «Abrir mesa» en el PC.** Con el historial de verdad, falta ver
  cuánto tarda ahora. Hace falta la salida del registro del motor que se le
  pidió el 23-10.
- **Cuatro preguntas para Yesid, anotadas en la sección 7 de
  `docs/DECISIONES_DEL_AUDITOR.md`:**
  - P-111: los renglones en negativo o en $0 de OBJECIONES;
  - P-112: la recepción sin la columna del valor, y si el rescate de las
    6 a. m. debe saltarse las glosas en $0;
  - P-113: si al cerrar la mesa la glosa pasa a CONCILIADA;
  - P-114: la caja de comentarios en «Analizar».
- **Siguen abiertas:** P-110 (las descripciones largas en el PDF del acta) y
  la revocación de la clave que se pegó en el chat el 23-10.
- **Del inventario, sin hacer:**
  - el aviso de «factura en cero» del cruce DGH: antes hay que mirar en un
    export real cuántos renglones vienen en $0;
  - Pre-auditoría carga unas 190.000 facturas para mostrar 50;
  - 46 índices repetidos: primero hay que mirar la base del PC.
- **Visto de paso, sin tocar:**
  - los avisos de recepción numeran la fila una menos que la real cuando el
    encabezado está en la fila 2;
  - otros bots de `tools/` todavía terminan con SystemExit si una pantalla
    los llama por fuera de los dos sitios ya cubiertos.

#### LO QUE SIGUE
- Que Yesid fusione el PR de esta tanda; el autodespliegue la deja en el PC.
- Con el PC al día, correr «Abrir mesa» con la hoja del 22-10 y mandar el
  tiempo y el registro del motor.
- Contestar P-111 a P-114.

#### CHANGELOG
Rama `claude/fix-import-audit-issues-xRJw7`, desde el merge del PR #1003
(bc37898):
- 24c6256 Conciliación: el acta espera lo último que se escribió (MESA_GUARDANDO).
- c600e44, 46d8b3e Mis glosas: abiertas primero, X-Total-Asignadas, contraste
  del número del menú, pestaña Respondidas, vista vacía.
- 5cf5cc1 Historial: estados, columna de estado, filtros, `_inicio_del_dia_en_utc`.
- 308e75c `mesa_conciliacion.abrir_con`: memo por pareja (clave, código).
- 13c5796 `app/core/errores_para_el_auditor.py` y manejadores 422/500 en `app/main.py`.
- e00228e `vencimiento_dinamico.dias_vivos` en mis-asignaciones y vencen-24h.
- b9a2d20, 28a30fb, 53258e8 (agentes en paralelo): columnas por nombre en
  OBJECIONES, tarifas en un solo guardado, SystemExit atrapado
  (`app/utils/salida_de_bot.py`).
- 966087f, f80a23f Expediente y Centro Documental leen `MesaLineaRecord.glosa_id`.
- 7c5fbc6, e0dd385 Recepción sin columna de valor; avisos escapados en
  `importar-recepcion.html`.
- f264560 `app/services/errores_de_archivo.py` (Excel que no abre).
- e8f3aaf `a_utc(...).isoformat()` en timeline, versiones, comentarios,
  paquete de evidencia y detalle del renglón de la mesa.
- f81d6e4 `lotes_service.parsear_excel`: StopIteration y BadZipFile → 400.
- caf4f67 `preauditoria_adres._filas_de_bitacora`.
- 313fdee `GlosaRepository.analytics` por rango de fechas de Bogotá.
- a732cbe, 27e03dc `ix_historial_factura_norm` e `ix_historial_numero_radicado`.
- 6da6740 Pruebas de las descargas del acta; aviso de cierre ajeno.
- 621ca24 `mesa_subir_soporte` usa `guardar_soporte_en_disco` + `registrar_soporte`.
- 74d68c8 `preauditoria_service.pendientes_de_facturacion_paginadas`: de 4,70 s a
  0,17 s con 193.025 facturas, con las mismas cifras.
- Revisión en contra, 17 arreglos (26-10): fb7d718, 0235948, 5372ab0, da29407,
  f2b254f, aac16e0, 2ef86a8, e96b4aa, a4d1b72, 64fed44, 579d5c4, e3a8ba5,
  f9ddd90, ecf1880, 2d8c16e, 50e67ff. El contraste de los temas va en abd2a42.
