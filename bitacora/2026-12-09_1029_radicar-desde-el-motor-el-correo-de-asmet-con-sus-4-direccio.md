### radicar desde el motor: el correo de ASMET con sus 4 direcciones (09-12)

**09-12-2026.** Yesid empezó a radicar desde el motor sus pendientes de la entrega del
30-11. La primera fue la HUS0000565486, de ASMET SALUD: $ 166.600, escrito LISTO, vence el
15-12 y el margen de Cartera es el 11-12. Antes de enviarla mostró el correo con que
Cartera le contestó a ASMET el 05-10-2026 (GI-19-5557-2026), y preguntó si las direcciones
eran las mismas que tiene el motor.

No eran las mismas. Ese correo fue a cuatro direcciones, y el motor tenía dos:
- notificacionglosasydevoluciones@asmetsalud.com y enfermero20@caresolutions.com.co sí
  estaban;
- popayan@asmetsalud.com y bogota@asmetsalud.com no. En la ficha de Cartera están
  partidas con espacios («POPAYAN@ASM ETSALU D.COM», «BOGOTA@ASM ETSALU D.COM»), y el
  motor no adivina una dirección partida.

Lo que se hizo:
- ASMET SALUD pasó a la plantilla del correo (`app/data/correo_de_respuesta_de_glosas.json`),
  como FAMISANAR, SANITAS y SALUD MIA. Lleva las cuatro direcciones sin casillas, y el
  asunto y el texto del correo del 05-10 con el GI del gestor. Del texto se quitó «objetada
  en el mes de SEPTIEMBRE/2026», porque el mes cambia con cada glosa.
- Las pruebas que usaban a ASMET como ejemplo del correo armado con la ficha ahora usan a
  CAPITAL SALUD.
- En `docs/DECISIONES_DEL_AUDITOR.md` quedó la decisión PN-98 y una nota en P-264. La
  guía (3.2) dice cuáles entidades van sin casillas.
- Mientras corría la batería entró a la principal el PR #1457 (OpenCode, G-73). Ese día
  Yesid decidió, para P-264: «Cartera revisa las ocho direcciones antes del primer envío
  real. No se manda nada "como está"». Desde entonces las direcciones de la ficha solo
  sirven para la prueba al buzón. ASMET sí sale de verdad, porque ya está en la plantilla
  con el correo de Cartera. Se juntó la principal y se resolvieron los choques en la guía,
  en DECISIONES y en una prueba.

**Radicada desde el motor el 09-12-2026, a las 11:06.** Se fusionó el PR #1459 y el motor
del PC se actualizó. La HUS0000565486 salió con «Enviar a ASMET SALUD» y el GI-33-5826-2026:
- de glosasydevoluciones@hus.gov.co a las cuatro direcciones;
- asunto «NOTIFICACION RESPUESTA GLOSA INICIAL GI-33-5826-2026 ASMET SALUD EPS SAS»;
- adjunto HUS0000565486.pdf;
- Gmail contestó 200 OK (SENT).

La carpeta del GI que mandó Yesid trae la constancia, el .eml y el PDF. Claude la revisó, y
el PDF del GI trae la carátula y los dos folios: $ 166.600 objetado, $ 0 aceptado. El zip no
se sube al repo, porque trae el nombre del paciente.

**El robot de DUSAKAWI (SIE), el mismo 09-12.** La siguiente era la HUS0000566059 de la
Asociación de Cabildos (DUSAKAWI EPS-I, $ 140.500, extemporánea), que se contesta en su
plataforma SIE. Claude le dijo a Yesid que la subiera allá, y él contestó: «no, la idea es
que se radique todo desde el motor como ya se habia quedado claro en la bitacora» (G-63).
SIE no se alcanza desde la nube, así que Yesid grabó en el PC el camino hasta el
formulario y pegó la grabación: «la idea es ir colocando la observacion en todos los campos
luego darle enviar». Con eso se hizo el robot (`tools/radicar_glosas_dusakawi.py`), que se
lanza desde «Marcar radicada», con su «🧪 Ensayo sin guardar»:
- entra con el NIT del hospital y el usuario y la clave guardados en el PC
  (`DUSAKAWI_USER`, `DUSAKAWI_PASSWORD`);
- abre «Respuesta Glosa 1», busca la factura sin los ceros (HUS566059) con el filtro en «No»
  y la edita;
- en cada renglón pone «Glosa 996 (GI = 0)» y la observación, que es el escrito en un solo
  renglón;
- avisa al motor, sube el PDF en «Soportes Adicionales» con el tipo «Detalles de cargos» y
  oprime «Enviar».
- Hoy solo radica la extemporánea (RE9502), con el mismo escrito en todos los renglones. Lo
  demás queda para una persona (P-313).
- El motor ya le da a un robot la extemporánea en todos los renglones aunque sean de varios
  códigos (CO-04). La de Cabildos trae FA0601, TA0201 y TA5701, y antes eso la frenaba.

**Lo que no cuadró:** la grabación traía el usuario y la clave de SIE. No se repitieron ni
se guardaron. Se le pidió a Yesid cambiar la clave, guardarla solo en el PC y borrar la
grabación. Además, el escrito de la HUS0000566059 que pegó dice «35 días hábiles», y el
control de Cartera (fila 1722) dice 34: es la misma diferencia de un día que la de ASMET.

**El primer ensayo en el PC, el mismo 09-12.** Se fusionó el PR #1463. El primer intento
paró porque faltaba guardar la clave de SIE; en el segundo, el usuario quedó vacío, y la guía
ahora no deja que quede así. Con los dos guardados, el robot entró a SIE y paró antes de
llenar nada: los 13 renglones del motor no traían el mismo escrito. Yesid había contestado
los conceptos en «Analizar» (el párrafo ya dice 34 días), y cada concepto trae el cuadro de
su renglón además del párrafo. Él: «que sea solo con la observacion de la extemporanedad».
Con el PDF radicable que mandó se comprobó que los 5 conceptos traen el mismo párrafo. Desde
ahí el robot escribe solo ese párrafo en los 13 campos, y si los días no coinciden, no envía.

**El segundo ensayo, a las 13:45.** Con el PR #1466 en el PC, el robot entró a SIE y no
encontró la factura con el filtro en «No». En la grabación, Yesid había puesto ese filtro,
pero después oprimió «Limpiar» y buscó solo la factura, y así la encontró. Ahora el robot
hace eso mismo, y si no la encuentra deja el pantallazo de la búsqueda.

**Las pantallas de SIE, la misma tarde.** SIE tampoco mostraba la factura con el filtro
en blanco. Buscándola con «Respondida = Sí» sí salió, y Yesid pegó lo que se ve al abrirla:
- los dos estados dicen «Notificado», está el botón «Enviar» y SIE da plazo hasta el
  16-12-2026;
- los 13 renglones muestran «Glosa 996 (GI = 0)», con la observación vacía;
- «Soportes Adicionales» no tiene archivos, así que el PDF de la grabación (que decía 35
  días) no quedó;
- en «Trazabilidad», la «Fecha Respuesta IPS Glosa 1» está vacía: no se ha enviado nada.

Claude cree que algo de la grabación (escoger «Glosa 996» en el primer renglón) la dejó
como «Respondida = Sí», pero no está comprobado. Con eso, el robot:
- si no la encuentra pendiente, la busca con «Respondida = Sí»;
- antes de escribir, mira «Trazabilidad»: si ya hay fecha de respuesta, no envía otra vez,
  y tampoco si la factura salió como respondida y no pudo leer esa pestaña;
- después de «Enviar», da la glosa por radicada solo si «Trazabilidad» trae la fecha, con
  el pantallazo de esa pestaña. El aviso de SIE solo cuenta si la pestaña no se puede leer.

**El tercer ensayo y la entrada, a las 3:10 p. m.** Con el PR #1469 en el PC, el ensayo
tampoco encontró la factura, ni con «Respondida = Sí». Yesid: «TOCA REVISAR QUE EL ROBOT SI
ESTE ENTRANDO A LA PAGINA CON LA CREDENCIALES QUE SON PORQUE CUANDO UNO ENTRA DIRECTO Y
QUIERE CARGAR ASI LA FACTURA NO SALE». Mandó el pantallazo del robot y los suyos:
- el del robot tenía «Respondida = Si», «No existen datos para mostrar» y «Error no
  manejado». Yesid: «ES EL ERROR QUE SALE CUANDO ENTRA DIRECTO SIN COLOCAR PRIMERO LAS
  CREDENCIALES QUE SON»;
- con el enlace directo de «Respuesta Glosa 1» sale lo mismo, y en el menú ☰ el renglón
  del usuario está vacío;
- «Salir» lleva a «Sesión Cerrada», y su botón a la entrada de PRESTADORES
  (`loginIps.xhtml`: NIT, usuario y clave);
- ya adentro, la HUS566059 sale con el filtro en blanco: radicado 460794, notificada el
  23-11 a las 16:33, glosa $ 140.500 y «Envio Respuesta» vacío.

El robot entraba por `homeIps.xhtml`, la dirección de la ficha de Cartera, que abre sin
pedir la clave, y por eso nunca la escribía. Ahora entra siempre por `loginIps.xhtml` con la
clave. Si no se la pide, oprime «Salir» y vuelve a la entrada; si tampoco, no sigue. Si SIE
contesta «Error no manejado» al buscar, lo dice así. Lo de «solo sale con Respondida = Sí»
de más arriba no se confirmó: con la sesión abierta, sale con el filtro en blanco.

**El cuarto ensayo, a las 3:55 p. m.** Con el PR #1472 en el PC, el robot ya entró con la
clave («Entró a SIE con el usuario y la clave guardados en el PC»). Después, un clic se quedó
esperando 30 segundos («TimeoutError: Locator.click: Timeout 30000ms exceeded»), y el aviso
no decía cuál ni dejó pantallazo. Por el tiempo, lo más probable es que fuera el del menú
«Respuesta Glosa 1» (sin comprobar). Ahora:
- si el menú no se deja oprimir, el robot va directo a la página de «Respuesta Glosa 1»;
- si algo falla, el aviso dice en qué elemento y por qué, y deja el pantallazo «FALLO»;
- la ventana muestra cada paso: entró, abrió la página, cuántos resultados dio la búsqueda
  y si abrió la factura.
- el ensayo ya no exige ver «Importar» en «Soportes Adicionales». En lo que pegó Yesid esa
  pestaña solo traía «Seleccione» y «Ningún archivo seleccionado», y en su grabación
  «Importar» salió después de escoger el archivo: el ensayo habría parado ahí.

**El quinto ensayo, a las 4:41 p. m.: «Listo para el piloto».** Con el PR #1475 en el PC, el
agente mostró: «Entró a SIE con el usuario y la clave guardados en el PC», «Abrió «Respuesta
Glosa 1»», «Búsqueda de HUS566059: 1 resultado(s)», «Abrió la factura HUS566059 para
editarla», 13 renglones con su casilla y «Al volver a abrirla, SIE no tenía nada guardado».
El mismo registro dice cuál era el clic de las 3:55 p. m.: al volver a abrir la factura, el
menú «Respuesta Glosa 1» no está en el formulario de edición («waiting for
get_by_role("link", name="Respuesta Glosa 1")»). Ahora el robot va directo a la página. Se le
dijo a Yesid que ya puede oprimir «🤖 Radicar en SIE (DUSAKAWI)».

**El piloto, a las 4:43 p. m.: paró sin enviar nada.** Abrió la factura y, llenando el
renglón 2, se quedó 30 segundos esperando la «Glosa 996 (GI = 0)» del renglón 1
(«…:0:j_idt302:0:cmbTipoContrato_0»). SIE deja en la página el panel de cada desplegable que
se abrió, y el robot tomaba la primera opción con ese nombre; el ensayo solo llena el renglón
1, por eso no se vio. Paró antes del aviso: no se envió nada, y la radicación quedó fallida,
para volver a mandar. Ahora cada renglón escoge en su propio desplegable, y el aviso del
fallo trae el motivo de verdad.

**El segundo piloto, a las 5:17 p. m.: tampoco envió nada.** Llenó los renglones, avisó al
motor y en «Soportes Adicionales» se quedó esperando «Importar», que nunca salió. No oprimió
«Enviar»: la glosa quedó dudosa en el motor sin haberse enviado, y se le dijo a Yesid que la
marque «✕ No quedó». El pantallazo del fallo, que mandó Yesid, mostró vacío el cuadro de
«Seleccione»: el robot había puesto el PDF en la primera entrada de archivo de la página, no
en esa. Ahora lo escoge en el «Seleccione» que se ve, como una persona. El mismo pantallazo
mostró las cuatro respuestas del desplegable de SIE (Glosa 996, 997, 998 y 999), y quedaron
en P-313.

Revisando lo que viene después de «Importar», se arreglaron dos cosas más antes del tercer
piloto: el tipo del soporte se escribe letra por letra, como en la grabación, y si al
oprimir «Enviar» SIE pregunta en cualquier cuadro, el robot contesta que sí y deja el
pantallazo «PREGUNTA».

**Radicada en SIE el 10-12-2026, a las 8:19 a. m., con el GI-33-5829-2026.** El tercer
piloto llenó los 13 renglones, subió el PDF y oprimió «Enviar». SIE no dio ningún aviso y
volvió a la búsqueda; el robot la dejó dudosa porque «Trazabilidad» no traía la fecha. Los
pantallazos que mandó Yesid lo aclararon: en la búsqueda, la columna «Envio Respuesta» decía
«2026/12/10 00:00» (el día antes estaba vacía), y la pestaña «Trazabilidad» trae vacíos
todos sus campos, hasta la fecha de radicación. Yesid: «pero el del primer pantallazo es la
evidencia que necesitamos que si ya esta la respuesta». La marcó «Sí quedó» con ese
pantallazo. La carpeta del GI que mandó trae el PDF de 13 páginas (carátula: $ 140.500
objetado, $ 0 aceptado; los 5 conceptos con RE9502 y 34 días hábiles; la relación de
soportes; y el pantallazo de SIE) y, en SOPORTES, el PDF radicable y el mismo pantallazo. El
zip no se sube al repo, porque trae el nombre del paciente.

Desde ahí, lo que dice si la respuesta salió es «Envio Respuesta»: antes de escribir, para
no enviar dos veces, y después de «Enviar», para dejarla radicada sola con el pantallazo de
la búsqueda. Se quitó la lectura de «Trazabilidad».

Lo que se vio en la pantalla de la HUS0000565486 (para la próxima sesión):
- tiene un solo escrito para toda la factura; los 5 renglones no tienen respuesta propia;
- el motor la marca extemporánea: ASMET glosó el 23-11, 31 días hábiles después de la
  radicación del 06-10, y tenía 20, hasta el 05-11. Claude volvió a contar los días con
  los festivos del 12-10, el 02-11 y el 16-11, y cuadra;
- no tiene código de respuesta: lo pone el motor cuando la respuesta se escribe en
  «Analizar glosa».

#### PENDIENTE
- Anotar el GI-33-5829-2026 de la HUS0000566059 (Cabildos, radicada en SIE el 10-12) en el
  control de Cartera y en el registro de GI de Yesid.
- Fusionar el arreglo de «Envio Respuesta» y actualizar el motor del PC, para que la próxima
  de DUSAKAWI quede radicada sola.
- Que Yesid cambie la clave de SIE, que llegó al chat en la grabación, y la vuelva a
  guardar en el PC (el comando está en `tools/README_radicar_glosas_dusakawi.md`).
- Que Cartera cambie en la ficha la dirección de DUSAKAWI: `homeIps.xhtml` abre sin sesión;
  la entrada es `…/sie_dusakawi/loginIps.xhtml` (P-314).
- De dónde sale la diferencia de un día en los escritos de extemporánea: ASMET dice 32 y
  Cartera 31; Cabildos dice 35 y Cartera 34.
- CAPRESOCA 580908 tampoco tiene robot: va igual.
- Anotar el GI-33-5826-2026 de la HUS0000565486 en el control de Cartera y en el registro
  de GI de Yesid.
- El escrito de la HUS0000565486, ya enviado, dice «32 días hábiles». El control de Cartera
  (11_NOVIEMBRE.xlsx, hoja INICIAL, fila 1723) dice 31 en «DIAS RADICACION VS RECEPCION»:
  radicada el 06-10 y notificada el 23-11. La tarjeta de plazos de la Bandeja también dice
  31. Es la cuenta que manda, según CO-04. Las dos cuentas del motor dan 31 entre el 06-10
  y el 23-11 (`festivos_colombia` y la lista de `extemporaneidad_texto`), así que el
  escrito contó hasta el 24-11. Falta ver de dónde sacó esa fecha. No cambia la defensa,
  porque las dos cuentas pasan de 20.
- Las otras 10 de la lista A (ver LO QUE SIGUE), y las de las listas B y C:
  - **B, ya radicadas por fuera del motor y sin marcar:**
    - POSITIVA 573099 (GI 5794, NO LISTO: va por «Marcar radicada» con motivo);
    - SEGUROS DEL ESTADO 570942 (5795);
    - MUNDIAL 570786 (5780);
    - BOLÍVAR 220099 (5781);
    - PPL 577048 (5782);
    - SANITAS 570465 (5785);
    - FAMISANAR 577354 (5803);
    - Dispensario 582761 y 583503 (5796).
  - **C, sin GI:** SURA 574652 y las parciales del Dispensario 574667 y 574679.
- Que Cartera corrija en RADICAR FACTURAS ENTIDADES.xlsx las dos direcciones partidas de
  ASMET.
- Si el correo de ASMET debe llevar el mes de la glosa («objetada en el mes de …»): lo
  decide Yesid (PN-98).

#### LO QUE SIGUE
La lista A, por margen de Cartera (el plazo del motor va entre paréntesis):
- **11-12 (15-12):**
  - ASMET 565486, por correo;
  - ~~Cabildos 566059~~ radicada el 10-12 con el robot de SIE (GI-33-5829-2026), y
    CAPRESOCA 580908, con el suyo, que falta hacer (G-63). Según la ficha, CAPRESOCA también es SIE
    (`prestadores.capresoca.gov.co/app_sie/loginIps.xhtml`): puede que le sirva el mismo
    robot con su dirección (sin comprobar);
  - FAMISANAR 580254, por correo;
  - FOMAG 585876, con el robot de Horus. Es el piloto: primero «🧪 Ensayo sin guardar».
- **14-12 (16-12):**
  - FAMISANAR 585335, por correo;
  - SANITAS 585496, por correo con su Excel.
- **15-12 (17-12):**
  - FAMISANAR 578311, por correo;
  - SALUD MIA 586304 y 586319, en su plataforma; si no deja, por correo.
- **MUTUAL SER 572027:** Cartera dice 03-12 y el motor 16-12, así que una de las dos
  fechas de recepción está mal. Va con su robot de Zona Ser y el Excel.

Las tres de FAMISANAR pueden ir en un solo correo («Radicar respuestas», pestaña «Por
entidad»).

#### CHANGELOG
- `app/data/correo_de_respuesta_de_glosas.json`: la entrada de ASMET SALUD (NIT 900935126,
  nombre propio «ASMET»), con el correo del 05-10-2026 (GI-19-5557-2026). Va con
  `origen` «PLANTILLA» y sin `por_confirmar`, así que la ventana no le pone casillas ni
  pide confirmar las direcciones. No cambió nada del código.
- `tests/test_services/test_el_correo_de_asmet.py` (nuevo, 9 pruebas):
  - las cuatro direcciones, por el nombre o por el NIT;
  - el asunto y el texto, sin el mes del 05-10;
  - el envío a las cuatro sin pedir confirmación;
  - la prueba al buzón;
  - el paquete de varias facturas en un solo correo.
- `tests/test_services/test_el_correo_de_todas_las_entidades.py`,
  `tests/test_frontend/test_marcar_radicada_por_su_canal.py` y
  `tests/test_frontend/navegador/motor_de_la_bandeja.py`: el ejemplo del correo armado con
  la ficha es CAPITAL SALUD (NIT 900298372, tres direcciones), en vez de ASMET.
- `docs/DECISIONES_DEL_AUDITOR.md` (PN-98 y la nota en P-264) y
  `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2).
- Merge de `origin/motor-glosas` (#1457). Con lo de G-73, el envío de verdad con
  `origen` «FICHA» da 409 aunque el gestor confirme. Las pruebas de la ficha (CAPITAL
  SALUD) siguen esperando ese 409, y las de ASMET (plantilla) esperan el 200.
- **El robot de DUSAKAWI (SIE):**
  - `tools/radicar_glosas_dusakawi.py` (nuevo) y `tools/README_radicar_glosas_dusakawi.md`;
  - `tools/radicador_comun.py`: `variable_de_windows`, que era de FOMAG
    (`tools/radicar_glosas_fomag.py` la usa con el nombre de antes);
  - `app/services/radicacion_eps.py`: DUSAKAWI en `PORTALES_AUTOMATIZABLES`,
    `PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`, `_PISTAS_PORTAL` y `BOT_DEL_PORTAL`;
  - `app/services/robot_desde_la_ventana.py`: «SIE (DUSAKAWI)» y lo que hace la persona;
  - `app/services/bots_hus.py`: `dusakawi-radicar`, con el ensayo;
  - `app/services/respuesta_del_concepto.py`: la extemporánea (RE9502) va a todos los
    conceptos aunque sean de varios códigos (CO-04);
  - `static/index.html`: DUSAKAWI en «Radicar en portales»;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py` (nuevo, 36 pruebas). Ocho de ellas
    corren el robot en un navegador contra un SIE imitado con los campos de la grabación.
    Necesitan Playwright para Python: en el PC sí lo hay; en el contenedor se saltan, y aquí
    se corrieron aparte, con Playwright 1.63.0 instalado en el scratchpad;
  - `tests/test_api/test_bots_corren_de_verdad.py`: 43 robots de cola;
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2), `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`
    y `docs/DECISIONES_DEL_AUDITOR.md` (G-63 y P-313).
- **El párrafo de la extemporánea (después del primer ensayo):**
  - `tools/radicar_glosas_dusakawi.py`: `parrafo_de_la_extemporanea`. La observación de
    SIE es solo el párrafo, el mismo en todos los renglones; si los días no coinciden, el
    robot no envía y lo dice;
  - `static/v2/v2-bandeja.js`: el error del robot ya no sale con «..»;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: 38 pruebas, con el párrafo que
    escribe el motor y el cuadro de cada concepto.
- **La búsqueda de SIE (después del segundo ensayo):** `tools/radicar_glosas_dusakawi.py`
  oprime «Limpiar» y busca solo la factura, sin tocar el filtro (se quitó `FILTRO`). Si no
  la encuentra, deja el pantallazo «BUSQUEDA». En el SIE imitado, el filtro en «No» esconde
  la factura, como en el PC. Hay 39 pruebas.
- **«Respondida = Sí» y «Trazabilidad» (después de ver las pantallas de SIE):**
  - `tools/radicar_glosas_dusakawi.py`: si la factura no sale pendiente, la busca con
    «Respondida = Sí» (`FILTRO_RESPONDIDA`). Lee la fecha de respuesta de «Trazabilidad»
    (`fecha_de_respuesta`, `respuesta_en_trazabilidad`) antes de escribir y después de
    «Enviar», y `por_que_no_se_envia` dice si para. Con la fecha después de enviar, el
    comprobante es el pantallazo «TRAZABILIDAD»;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: el SIE imitado trae el filtro
    «Respondida» y la pestaña «Trazabilidad». Hay 55 pruebas (18 en el navegador); las de
    `fecha_de_respuesta` y `por_que_no_se_envia` corren también en el contenedor, sin
    navegador;
  - `tools/README_radicar_glosas_dusakawi.md` (pasos 2, 3 y 9, y lo que todavía no hace),
    `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2) y `docs/DECISIONES_DEL_AUDITOR.md` (G-63 y
    P-313).
- **La entrada (después del tercer ensayo):**
  - `tools/radicar_glosas_dusakawi.py`: `URL_SIE` es la entrada de prestadores
    (`loginIps.xhtml`), no `homeIps.xhtml`. `entrar` siempre escribe la clave: si la
    entrada no la pide, va a «Salir» (`URL_SALIR`) y al botón de «Sesión Cerrada», y si
    tampoco, para con `SesionNoDisponible`. `_buscar` deja de esperar si SIE contesta un
    error («Error no manejado») y lo dice, sin pasarla por factura que no está;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: el SIE imitado abre sin pedir la
    clave (`directo`), trae «Sesión Cerrada» y contesta «Error no manejado» sin sesión.
    Hay 59 pruebas (21 en el navegador);
  - `tools/README_radicar_glosas_dusakawi.md` (pasos 1 y 2, la grabadora),
    `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2) y `docs/DECISIONES_DEL_AUDITOR.md` (G-63,
    P-313 y P-314).
- **El menú y los fallos (después del cuarto ensayo):**
  - `tools/radicar_glosas_dusakawi.py`: `ir_a_respuesta_glosa_1` (si el menú no se deja
    oprimir, `URL_RESPUESTA`), `_que_paso` (el elemento y el motivo del «Call log» de
    Playwright, en un renglón) y `_pantallazo_del_fallo`. `radicar` pasa los errores del
    navegador por ahí (`_radicar_en_sie`), y el ensayo también. Más renglones de avance en
    la ventana;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: el SIE imitado guarda la sesión
    entre páginas, trae la página de «Respuesta Glosa 1» y puede taparse después de entrar.
    «Importar» puede salir después de escoger el archivo. Hay 63 pruebas (24 en el navegador);
  - `hay_donde_subir_el_soporte` (el ensayo) ya no exige «Importar», que en SIE sale
    después de escoger el archivo;
  - `tools/README_radicar_glosas_dusakawi.md` (pasos 2 y 7, y el ensayo) y
    `docs/DECISIONES_DEL_AUDITOR.md` (G-63).
- **El desplegable de cada renglón (después del piloto):**
  - `tools/radicar_glosas_dusakawi.py`: `_opcion_del_menu` busca la opción en el panel del
    desplegable de ese renglón (id «<desplegable>_<n>»), no la primera de la página.
    `_que_paso` toma el último renglón del «Call log» que no es de esperar o reintentar;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: los desplegables del SIE imitado
    llevan id como los de PrimeFaces y pueden dejar su panel en la página
    (`paneles_quedan`). Con el robot de antes, esa prueba se queda esperando la opción del
    renglón 1, como el piloto. Hay 64 pruebas (25 en el navegador);
  - `tools/README_radicar_glosas_dusakawi.md` (paso 5) y `docs/DECISIONES_DEL_AUDITOR.md`
    (G-63).
- **«Seleccione» (después del segundo piloto):**
  - `tools/radicar_glosas_dusakawi.py`: `el_seleccione` (el de la grabación, el que se ve).
    `subir_el_soporte` lo oprime y escoge el PDF en el cuadro que se abre
    (`expect_file_chooser`); si no se abre, lo pone directo. El ensayo mira que se vea;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: el SIE imitado puede tener otra
    entrada de archivo antes, en otra pestaña (`otras_entradas_de_archivo`). Con el robot de
    antes, esa prueba se queda esperando «Importar», como el piloto. Hay 65 pruebas (26 en
    el navegador);
  - `tools/README_radicar_glosas_dusakawi.md` (paso 7 y el ensayo) y
    `docs/DECISIONES_DEL_AUDITOR.md` (G-63 y P-313).
- **El tipo del soporte y la pregunta de «Enviar» (antes del tercer piloto):**
  - `tools/radicar_glosas_dusakawi.py`: `subir_el_soporte` escribe «det» letra por letra
    (`press_sequentially`). `_si_pregunta_se_confirma` contesta en `.ui-confirm-dialog` o en
    cualquier `.ui-dialog` que se vea con «Sí», «Aceptar» o «Confirmar», deja el pantallazo
    «PREGUNTA» y devuelve lo que decía; si el envío no se confirma, el motivo lo trae.
    `ESPERA_PREGUNTA_MS` pasa de 3 a 5 segundos;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: el SIE imitado puede preguntar en un
    cuadro cualquiera (`pregunta`). Hay 66 pruebas (27 en el navegador);
  - `tools/README_radicar_glosas_dusakawi.md` (pasos 7 y 8) y
    `docs/DECISIONES_DEL_AUDITOR.md` (G-63).
- **«Envio Respuesta» (después del tercer piloto, que sí envió):**
  - `tools/radicar_glosas_dusakawi.py`: `envio_respuesta` lee la columna «Envio Respuesta»
    de la fila de la factura en la búsqueda. `buscar_la_factura` la devuelve con la forma en
    que salió, y `editar_la_factura` abre el lápiz; `abrir_la_factura` hace las dos.
    `por_que_no_se_envia` y `enviar` deciden con esa columna. Se quitaron
    `respuesta_en_trazabilidad` y `fecha_de_respuesta`;
  - `tests/test_tools/test_radicar_glosas_dusakawi.py`: en el SIE imitado, la búsqueda trae
    «Envio Respuesta» (`ya_enviada`, `envio_no_cambia`, `sin_columna_envio`) y, después de
    «Enviar», vuelve a la búsqueda como el de verdad. Hay 66 pruebas (28 en el navegador);
  - `tools/README_radicar_glosas_dusakawi.md` (pasos 3 y 9, lo que todavía no hace y el
    ensayo), `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2) y `docs/DECISIONES_DEL_AUDITOR.md`
    (G-63 y P-313).
