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

Lo que se vio en la pantalla de la HUS0000565486 (para la próxima sesión):
- tiene un solo escrito para toda la factura; los 5 renglones no tienen respuesta propia;
- el motor la marca extemporánea: ASMET glosó el 23-11, 31 días hábiles después de la
  radicación del 06-10, y tenía 20, hasta el 05-11. Claude volvió a contar los días con
  los festivos del 12-10, el 02-11 y el 16-11, y cuadra;
- no tiene código de respuesta: lo pone el motor cuando la respuesta se escribe en
  «Analizar glosa».

#### PENDIENTE
- **El robot de DUSAKAWI (SIE) para la HUS0000566059** (Cabildos, $ 140.500, extemporánea:
  34 días hábiles según el control de Cartera). Yesid: «no, la idea es que se radique todo
  desde el motor» (G-63). El portal (http://141.148.22.87:8080/sie_dusakawi/homeIps.xhtml)
  no se alcanza desde la nube. Se le pidió la grabadora hasta el formulario, sin llenar,
  sin adjuntar y sin guardar, con la grabación pausada mientras escribe la clave, y los
  pantallazos de cada pantalla. Después: el robot, su portal de mentira para las pruebas,
  el ensayo sin guardar y la de verdad desde «Marcar radicada».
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
  - Cabildos 566059 y CAPRESOCA 580908, a mano en su portal y luego «Marcar radicada»;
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
