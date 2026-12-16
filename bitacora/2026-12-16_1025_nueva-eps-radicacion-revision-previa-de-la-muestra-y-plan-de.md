### NUEVA EPS, radicación en FACTRAMED: revisión previa de una muestra y plan del robot (16-12)

**16-12-2026.** Yesid pidió un robot de radicación para NUEVA EPS «igual que
coosalud», porque el portal FACTRAMED «no revisa los soportes y eso hace que se
radique con demasiados errores». Quiere que el robot lea los PDF (también los
escaneados), el RIPS y el JSON del Ministerio, que compruebe que cada servicio vaya
con la autorización de ese servicio, que cargue por envío, que saque el informe de
errores y de lo que se envía, y que después radique. Sus frases quedaron como
NE-12 a NE-15 en `docs/DECISIONES_DEL_AUDITOR.md`, sección 5.20.

Mandó la guía del portal (`RADICACION_NUEVA_EPS.docx`, 15 pantallazos, sin texto) y
una muestra: `ENV-241772-OK.zip`, con una factura, la HUS605398. Preguntó qué se
evidenciaba y si se podía radicar.

**El portal, según la guía.** Radicación → «Radicar JSON»:

1. Se suben los RIPS (.json) y los CUV (.json o .txt), varios a la vez.
2. Se oprime «Validar RIPS y FE».
3. Se abre el lote, que queda «PENDIENTE».
4. En «Subir soportes» se escoge la carpeta. El portal dice cuántos archivos
   quedaron correctos y cuántos con errores.
5. En «Cerrar radicación» se cierra el lote. Queda en firme y no admite más cargues.

Solo recibe facturas con atención desde el 01-09-2025. Tiene mantenimiento de 12:00 a
12:30 y de 5:00 a 5:30 p. m. El pantallazo de la entrada muestra el usuario del
portal: no se copió a ninguna parte (regla 6 y NE-05).

**Lo que se encontró en la muestra.** Se leyeron los 11 PDF; la CRC y 12 hojas del
PDE estaban escaneadas y se leyeron con OCR en español. Se leyeron también el RIPS y
el CUV. El detalle va en el Excel que se le entregó en el chat,
`REVISION_PREVIA_NUEVA_EPS_ENV-241772_16122026.xlsx`. No se sube al repositorio
porque tiene datos del paciente.

- **Bien:**
  - el mismo paciente en los 11 PDF (las otras cédulas que aparecen son de
    profesionales);
  - la factura y el RIPS suman lo mismo;
  - el CUV salió sin rechazos;
  - el régimen subsidiado coincide en todos los documentos;
  - la CRC está firmada y con huella;
  - las 4 autorizaciones que usa el RIPS existen en el PDE y son del servicio en que
    se usan.
- **Rojo:**
  1. **Estancia.** Se cobran 6 días y NUEVA EPS solo autorizó 1. Quedan sin
     autorización 3 días de habitación (129A02) y 2 de UCI intermedio (107M01), por
     $3.812.200, el 25 % de la factura. Los Anexo 3 de ingreso, de cambio de
     estancia y de egreso sí se mandaron por correo, y están en el PDE. Lo que no
     está es una respuesta de la EPS con número para esos días.
  2. **Se pidió una cosa y se cobra otra.** Se pidió UCI intensiva (110A01) y se
     cobra UCI intermedio (107M01).
  3. **El RIPS venía en .txt.** Adentro es JSON, pero el portal pide «.json».
- **Amarillo:**
  - dos autorizaciones del PDE de servicios que no se cobran: punción lumbar con
    sinovectomía, y examen de líquido cefalorraquídeo. Las pidió el HUS. En la
    historia solo aparece la punción de la anestesia raquídea;
  - cinco glucometrías con la misma fecha y hora en el RIPS (aviso RVC018 del
    Ministerio);
  - el aviso FED137 del CUV: el contrato no aparece en SIIFA.
- **Veredicto propuesto:** el portal muy probablemente la recibe, porque solo
  revisa la estructura. Aun así, no se radica así hasta que se decida la estancia.
  Decide Yesid.

**El cruce de autorizaciones que ya existe, probado con la muestra**
(`tools/cruzar_autorizaciones_eps.py`, sección 5.15):

- Con el RIPS en .txt, como venía, no lo encuentra. Dice «NO SE PUDO VERIFICAR: el
  paquete no trae el RIPS» y marca 6 falsos hallazgos.
- Con el RIPS renombrado a .json da 3 hallazgos:
  - la 129A02 sin autorización;
  - las dos autorizaciones que el RIPS no usa.

  No marca la UCI intermedio, porque el PDE no trae ninguna autorización para ese
  código (CA-01).
- Lista las solicitudes (Anexo 3) como si fueran autorizaciones sin número.
- En la 129A02 dice «autorizado con la …», sin aclarar que esa autorización era
  de un solo día.

#### PENDIENTE

- Que Yesid conteste:
  - P-327: el envío con facturas en rojo;
  - P-328: la estancia sin autorización;
  - P-329: el RIPS en .txt.
- [Saber si el portal acepta el RIPS en .txt.] Lo puede ver Yesid a mano con una
  factura.
- Los hallazgos de la HUS605398 les tocan a Autorizaciones (la respuesta de la EPS a
  los Anexo 3), a Auditoría médica (UCI intermedia o intensiva; la punción y el
  líquido cefalorraquídeo) y a Facturación (las fechas de las glucometrías).
- Nada de este frente se ha subido al portal.

#### LO QUE SIGUE

- **Fase 1, la revisión previa por envío, sin tocar el portal.**
  - Inventario del envío: cuántas facturas trae y qué archivos tiene cada una.
  - Lectura de cada PDF, con OCR en lo escaneado: el paciente, hojas de otro
    paciente y el total de la factura contra el del RIPS.
  - El cruce de autorizaciones, con lo que le falta:
    - que lea el `Rips_*.txt`;
    - que cuente los días de la estancia;
    - que lea aparte las solicitudes del Anexo 3.
  - Un Excel por envío, como el de la muestra.
- **Fase 2, el robot del portal (Playwright).**
  - Se prueba en una réplica local armada con los 15 pantallazos.
  - Primero se corre un piloto (G-31).
  - Cada persona entra a mano (NE-05).
  - Sube solo las facturas listas del envío.
  - Antes de cerrar el lote, comprueba que el portal diga cero errores y la misma
    cantidad de facturas.
  - Baja el certificado (NE-08).
  - No corre en las ventanas de mantenimiento.

#### CHANGELOG

- Sin cambios de código en el motor. Sección 5.20 (NE-12 a NE-15) y P-327 a P-329
  en `docs/DECISIONES_DEL_AUDITOR.md`.
- Ítem 10 del mapa: los scripts de un solo uso de la muestra no se suben, porque
  trabajan con datos reales. Quedaron en el espacio de trabajo de esta sesión:
  - `extraer_texto.py`: texto por página, con OCR donde no hay texto;
  - `informe_muestra.py`: el Excel de la revisión previa.
