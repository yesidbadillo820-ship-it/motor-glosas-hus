### Pre-auditoría: el envío del ADRES ya no tiene tope de 3 cargas (29-10)

**Qué pidió Yesid:** pegó la lista de envíos cargados de un oficio y dijo:
«tengo estas facturas en el apartado de auditoria pero no me deja cargarlas
mas de 3 veces y necesito cargalas nuevamente».

**Qué tenía el motor:** dos topes distintos.
- **Una factura se devuelve máximo 3 veces.** Para pasarlo existe la excepción
  de coordinación.
- **Un mismo envío se carga en máximo 3 oficios**: el original y dos recargas
  (`MAX_OFICIOS_POR_ENVIO`).

**Lo que se miró en su base**, con un comando que solo lee, corrido por él en
el PC:
- Son **60 envíos del ADRES**, de una factura cada uno, todos cargados en los
  **mismos tres oficios**: FHUS-AS-I01655-26, FHUT-AS-I01730-26 y
  FHUS-AS-I01763-26.
- **Los 60 están frenados por el tope de 3 cargas por envío.** Ninguno llegó
  al tope de 3 devoluciones: la mayoría tiene 1 o 2.
- 59 facturas están SUBSANADA (radicadas tras subsanar) y una
  (HUS0000533592) está NUEVAMENTE_DEVUELTA.
- Es el paquete completo que el ADRES devuelve, el caso de su decisión AD-15.
- **Ojo:** el segundo oficio dice **FHUT**, no FHUS. Se le avisó por si fue un
  error al escribirlo.

**Lo que decidió:** a la pregunta de cómo resolverlo escogió «ADRES sin tope de
cargas (Recomendado)». Quedó en `docs/DECISIONES_DEL_AUDITOR.md`, junto a la
AD-15.

**Lo que se hizo:**
- **El envío del ADRES no tiene tope de cargas**
  (`envio_sin_tope_de_cargas`). Se vuelve a cargar cada vez que el ADRES
  devuelva el paquete.
  - Cuenta como del ADRES solo si todas sus facturas en la fuente lo son. Un
    envío mezclado se queda con el tope; eso lo propuso Claude.
  - Vale en la carga y en el segundo recuento, el que corre cuando dos
    personas cargan a la vez.
- **El tope de 3 devoluciones por factura sigue igual**, y las demás entidades
  siguen con 3 cargas por envío.
- **Vista previa del envío en la pantalla:**
  - ya no dice «máximo 3» para el ADRES;
  - dice «carga N; el ADRES no tiene tope de cargas por envío».
- **Otro aviso que ya estaba mal:** con un paquete del ADRES de facturas ya
  radicadas, la vista previa decía «cargarlo aquí no moverá ninguna factura»,
  y sí las movía (AD-15). Ahora dice cuántas facturas vuelven a entrar.

**Comprobado:**
- Tres pruebas nuevas en `tests/test_api/test_preauditoria.py`, y las tres
  fallan con el código anterior:
  - el paquete del ADRES entra una cuarta y una quinta vez;
  - la factura igual no se puede devolver una cuarta vez;
  - un envío mezclado sigue con el tope.
- La prueba vieja del tope de 3 (de AXA) sigue pasando.

#### PENDIENTE

- Que Yesid vuelva a cargar los 60 envíos con el motor actualizado y confirme.
  Es la prueba con el caso real.
- Ver si el oficio «FHUT-AS-I01730-26» está mal escrito (¿FHUS?).

#### LO QUE SIGUE

- Después de fusionar el PR, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo) y volver a escribir
  los envíos en el oficio nuevo.

#### CHANGELOG

- `app/services/preauditoria_service.py`:
  - `envio_sin_tope_de_cargas(src)`, nueva;
  - `escribir_envio` lee la fuente antes del tope y salta el tope (en la carga
    y en el segundo recuento) si el envío es del ADRES;
  - la vista previa devuelve `sin_tope_de_cargas`.
- `static/preauditoria.html`: vista previa sin el «máximo 3» para el ADRES, y
  el aviso de recarga cuenta también las del ADRES que vuelven.
- `app/models/db.py`: comentario de `EnvioCargadoRecord`.
- `tests/test_api/test_preauditoria.py`: clase
  `TestElAdresNoTieneTopeDeCargas`.
