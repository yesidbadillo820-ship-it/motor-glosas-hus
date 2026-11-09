### La entrada única, segunda entrega: MUTUAL SER factura por factura (06-11, noche)

**Lo que pidió Yesid el 06-11-2026**, para la tarjeta de MUTUAL:
- «Cargar archivos. Seleccionar facturas. Ejecutar la revisión previa.
  Identificar glosas bloqueadas. Identificar glosas que sí pueden responderse.
  Identificar códigos sin texto. Comparar con DGH. Preparar respuestas. Solicitar
  autorización. Ejecutar el envío autorizado. Guardar evidencia. Generar reporte
  final»;
- los 9 estados de cada factura: «Preparado, En revisión, Pendiente de
  autorización, En ejecución, Enviado, Enviado parcialmente, Bloqueado por el
  portal, Error, Pendiente de comprobación»;
- «No declares enviada una factura sin evidencia verificable»;
- y, al seguir: «sigue con todo y no me des el pr hasta que no tengas todo en
  verde y todo completo».

**Lo que hace ahora.** En el resultado de cada proceso de «Subir Excel», debajo de
«Por entidad», salen las facturas de MUTUAL del libro, cada una con:
- las glosas de la lista y los conceptos de DGH;
- el valor y el vence;
- **su estado en el portal**;
- qué pasa;
- el botón «Enviar…».

Se puede hacer esto:

1. **Revisión previa de las escogidas** (hasta 30). El robot de siempre abre cada
   factura en Zona Ser y la lee **sin llenar ni enviar nada**:
   - qué glosas se pueden contestar;
   - cuáles bloquea el portal, con su aviso;
   - qué códigos no tienen texto;
   - si DGH cuadra en valor.

   Si no se da el Excel de los textos, el robot baja del motor el libro que se
   subió. Ese libro no trae los textos, así que la factura queda «En revisión,
   faltan los textos».
2. **Enviar…, de a una factura.** Se abre una ventana que dice qué va a pasar y
   pide:
   - el Excel de los textos, en el PC;
   - la carpeta de los PDF de soporte;
   - el código.

   El botón de enviar **no se prende hasta que se marca «Autorizo el envío de la
   HUS… a MUTUAL SER»**. «Enviar sin Nota de Ajuste» es otra casilla, **solo para
   esa factura** (P-174). Queda en el historial del proceso y en el de la factura:
   quién autorizó, la fecha y la hora, y si autorizó enviar sin la nota.
3. **Mientras el robot trabaja**, la fila dice en qué va: «En cola», lo último que
   dijo el robot. La pantalla pregunta cada 4 segundos y, al terminar, pone al día
   el historial.
4. **Al terminar**, el robot le dice al motor cómo quedó cada factura: uno de los 9
   estados, con su explicación. Lo que encontró va al buzón.
   - **Enviada solo con la foto del aviso del portal.** Si el aviso no sale, o si
     llega «enviada» sin la foto, queda «Pendiente de comprobación».
   - **La foto, en PDF, se sube al motor** y se baja desde la fila de la factura.
5. **Si el robot se cae o se cancela:**
   - lo que se estaba enviando queda «Pendiente de comprobación» (no se sabe si
     salió);
   - pero si se canceló cuando todavía estaba en la cola, el robot nunca empezó: la
     factura vuelve a como estaba y no queda autorizada (la historia sí lo guarda);
   - lo que se estaba revisando vuelve a como estaba;
   - si fue una caída, queda en el buzón como corrección de código.
6. **El reporte en Excel** del proceso trae la hoja ENVIOS: cada factura con su
   estado, su evidencia y quién autorizó.

Lo mismo vale si el robot se lanza desde su tarjeta, en «Automatización»: el
estado de cada factura se anota igual.

**El buzón, factura por factura.** El robot mira pocas facturas por corrida. Por
eso, lo que encuentra en una factura se suma a la incidencia, sin borrar lo de las
otras. Lo que vuelve a mirar y ya no está se quita, y una incidencia que se queda
sin casos queda verificada. Una regla que no se miró en esa factura no prueba nada.
Por ejemplo, la revisión no pulsa ENVIAR, así que no dice si el portal sigue
pidiendo la nota.

**Lo que enseñó un caso real y cambió una regla del robot.** Con la HUS554729
(06-11), el portal traía 49 glosas y DGH 67 renglones, por el mismo $7.883.928: DGH
parte algunos conceptos en más renglones.
- Ahora DGH y el portal se comparan **por valor**, código por código.
- El número de renglones se dice aparte, sin contarlo como diferencia.
- Lo que no cuadra en valor (la 572544, por $906.086) va al buzón para que lo
  arregle el archivo.

Qué se hace con eso lo decide Yesid: quedó como P-176 en el registro. Es una
propuesta de Claude, no una decisión de él.

**Lo que se comprobó con datos reales, sin tocar el portal:**
- El robot lee bien los tres libros reales de Cartera (20-10, 26-10 y 03-11). Toma
  la hoja I (el export de DGH) y no la D, de devoluciones.
  - En el del 26-10, la 554729 da 67 conceptos por $7.883.928: lo mismo que se
    comprobó en el portal el 05-11.
  - El valor de cada concepto sale de `ListadoConceptos.ValorObjecion`. La
    columna `ValorObjecion` suelta viene en 0.
- **En el navegador, de punta a punta,** con el libro real del 26-10, sobre un
  motor de prueba:
  - salieron las 6 facturas de MUTUAL;
  - la revisión previa de la 555612 la corrió el robot de verdad contra la copia
    falsa del portal de las pruebas, que tiene una glosa bloqueada. Quedó: «En
    revisión: 2 glosas se pueden contestar y 1 está bloqueada. Faltan los
    textos»;
  - el envío autorizado, también contra la copia, quedó «Enviada parcialmente»;
  - el PDF del aviso se bajó del motor;
  - el buzón recibió «Glosas que el portal no deja contestar» y «DGH y el portal
    no tienen las mismas glosas»;
  - el historial dice quién pidió la revisión, quién autorizó el envío y qué hizo
    el robot;
  - la página no dio ningún error.
- **Ojo: el portal de verdad no se tocó.** La primera corrida real es la de
  Yesid, con su piloto.
- **La batería local salió VERDE** sobre el código de este PR (`c5720f4b`): 25.451
  pruebas, en 12 min 36 s.

#### PENDIENTE

- **De Yesid, en el PC** (después del autodespliegue):
  1. abrir el Chrome del robot con `tools\ABRIR_CHROME_ZONASER.cmd`, en sesión
     normal, y entrar a Zona Ser por el menú;
  2. subir en «Subir Excel» el libro de Cartera más reciente;
  3. pedir la revisión previa de **una** factura de MUTUAL, que solo lee;
  4. si sale bien, el envío de una factura con su autorización.
- **P-176:** ¿Cartera registra en DGH las glosas que faltan (las TA de la 572027,
  la 572544 y la 572525, y la AU0101 del 105M01) o se deja DGH como está?
- Siguen abiertas las del día:
  - la 513550 (defender o aceptar) y la FA1305 de la 562049;
  - el destino y quien firma el GI-33-5679 (P-175);
  - la búsqueda de la ficha (FICHA_AMBIGUA);
  - «Sugerencias» en «Más herramientas»;
  - la evidencia de la 569939 y la 572027;
  - el PDF del correo de FAMISANAR.

#### LO QUE SIGUE

- **Los textos de las respuestas desde el motor.** Hoy salen del Excel del auditor
  (el MASIVO con la OBSERVACION). Los escritos de la bandeja no están hechos para
  el campo de 1.000 caracteres del portal. Hace falta una forma segura de
  pasarlos, que no invente nada.
- **Las devoluciones** (hoja DEVOLUCIONES y sus conceptos DE) en la entrada única.
- **Otro robot con estado por factura** (COOSALUD en VCO), con la misma estructura:
  `envios_factura.BOTS_CON_ESTADO` y el resultado con la forma del de MUTUAL.

#### CHANGELOG

- **El robot** (`tools/responder_glosas_mutual_ser.py`):
  - `--proceso N` (solo con `--revisar`) baja el libro del motor;
  - `leer_excel_respuestas(…, para_revisar=True)` lee la hoja I del libro de
    Cartera, sin textos, y no toma las hojas de devoluciones;
  - `estado_envio` lleva cada desenlace a uno de los 9 estados y a su regla del
    buzón (`REGLAS_ROBOT`, 12 reglas);
  - `resultado_para_el_motor` deja, por factura, las reglas que de verdad se
    miraron;
  - `informar_al_motor` hace POST al motor y deja la línea `RESULTADO_BOT`;
  - `libro_del_motor` y `subir_evidencia`;
  - DGH contra el portal, por valor;
  - la guarda del texto por código ya no frena la revisión, que no escribe.
- **La tarjeta** (`app/services/bots_hus.py`):
  - el campo `proceso`;
  - Excel o proceso, uno de los dos;
  - el proceso exige «Solo revisar antes»;
  - el mensaje de `requiere` dice «marque» para una casilla.
- **Nuevos:**
  - `app/services/envios_factura.py`: el estado por factura; al encolar, al
    terminar, al cancelar; la evidencia;
  - `app/services/cola_bots.py`: encolar, sacado de la ruta de Bots, con el mismo
    comportamiento;
  - la tabla `envios_factura`, que `create_all` crea sola.
- **Cambios en lo que ya existía:**
  - `buzon.registrar_por_factura`;
  - `procesos_entrada`:
    - guarda el libro en `data/entrada_unica/libros`, los últimos 50;
    - `envios`, `pedir_revision_previa` y `autorizar_envio`. La autorización se
      anota como `AUTORIZACION_ENVIO`, para no confundirla con la de cargar a la
      bandeja;
    - la hoja ENVIOS del reporte;
  - `entrada_unica`: `detalle_facturas` de las entidades con robot;
  - los ganchos de la cola en `app/api/routers/bots.py`: al encolar, terminar,
    cancelar y reintentar. Si fallan, no tumban la cola.
- **Rutas** (`app/api/routers/entrada_unica.py`):
  - la pantalla: `GET …/envios`, `POST …/revision-previa`, `POST …/enviar`,
    `GET /entrada-unica/envios/{id}` y `…/evidencia`;
  - el agente, con su llave: `GET /entrada-unica/agente/procesos/{id}/libro`,
    `POST …/agente/evidencias` y `POST …/agente/resultados`.
- **La pantalla:**
  - `static/v2/v2-entrada.js`: la sección de MUTUAL y la ventana de
    autorización;
  - `static/v2/v2.css`.
- **Pruebas nuevas:**
  - `tests/test_services/test_envios_factura.py`, 15;
  - `tests/test_api/test_entrada_unica_envios_api.py`, 12;
  - `tests/test_tools/test_mutual_ser_resultado_para_el_motor.py`, 12, con la de
    punta a punta;
  - 8 en `tests/test_frontend/test_la_entrada_unica_pantalla.py`.
- **Pruebas ajustadas:**
  - `test_el_reporte_en_excel`, por la hoja ENVIOS;
  - `tests/conftest.py`: `ENTRADA_UNICA_DIR` en la carpeta de prueba.
- **Documentos:**
  - `docs/ENTRADA_UNICA.md`: la sección de MUTUAL y la de las herramientas
    (punto 7: nada nuevo instalado, sin IA en las reglas, sin agentes, G-38);
  - `docs/CONTEXTO_MUTUAL_SER.md`;
  - `docs/DECISIONES_DEL_AUDITOR.md`: P-176 y una nota en P-174.
