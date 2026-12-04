### Medifolios frente al motor de glosas (01-12)

**El pedido.** Yesid pegó la calculadora de precios de Medifolios y mandó las capturas de
su página de módulos: «ANALIZA TAMBIEN ESTAS PAGINAS CON ESTA INFORMACION», «AYUDAME A
MIRAR QUE PODRIAMOS IMPLEMENTAR EN EL MOTOR DE GLOSAS Y QUE YA TENEMOS AL DIA DE HOY».

**De dónde sale.** Lo de Medifolios, de su propia página (medifolios.net/Modulos.php y
las páginas de cada módulo, leídas el 01-12-2026), no de haberlo usado. Lo del motor, del
código de ese día (menú de la página nueva y rutas del motor).

**En resumen.** Medifolios es un programa para manejar toda una IPS: historia clínica,
agenda, facturación y lo demás. El motor es solo para glosas y su radicación. En glosas,
el motor ya hace más de lo que Medifolios dice hacer.

**Lo que tienen los dos.**

- Cargue de glosas por Excel; la IA propone y redacta; causales de la Res. 2284; aceptar
  total o parcial; reportes.
- La IA revisa el contrato y la tarifa.
- Si falta un soporte, lo dice.
- Radicación con soportes; revisión del RIPS; auditoría antes de radicar; agentes de IA.
- Edades de cartera: en el motor, por el saldo de DGH (de 0-30 a más de 180 días), en una
  pantalla de la página de siempre.

**Lo que el motor tiene y Medifolios no dice tener.**

- Vencimientos y extemporaneidad.
- Agenda de las mesas de conciliación.
- Robots que suben la respuesta a cada portal (COOSALUD, SIMED, Zona Ser, FOMAG, GENESIS,
  ADRES, Nueva EPS).
- El archivo de OBJECIONES para DGH.
- Cada cita de una norma, cotejada con el texto oficial.
- El soporte, nombrado con su archivo y su página.
- La respuesta enviada desde el correo del hospital, con la evidencia del envío.
- Glosas ADRES y FURIPS.

**Lo que se le podría copiar.** Es la lista que se le dio a Yesid, en orden de lo que más
sirve:

1. La entrada con fotos que van pasando: se hizo el mismo día (PN-95).
2. «¿Olvidó su clave?» en la entrada: hoy no está.
3. El reporte de la Circular 030 por entidad. Medifolios lo saca en el formato de la
   Supersalud; el motor solo la menciona en conciliaciones. Necesita el export de cartera
   de DGH.
4. Las causas raíz para el hospital: qué servicio genera más glosas y por qué.
5. El riesgo de glosa antes de radicar, con el historial de cada entidad. Ya existe un
   cálculo de riesgo de ratificación, pero hoy no se muestra al analizar.
6. El archivo de notas crédito para DGH con lo aceptado. Medifolios genera la nota al
   aceptar; el motor solo anota el número, la fecha y el valor.
7. Que la IA explique cada error del RIPS y cómo corregirlo.

**Lo que no aplica**, porque lo hace DGH o es clínico: historia clínica, agenda,
admisiones, laboratorio, imagenología, hospitalización, telemedicina, nómina,
inventarios, pagos a proveedores, CRM, encuestas, eventos adversos, plataformas de
pacientes y de empresas, las interfaces con LIS, RIS, contabilidad y SIIGO, y el
Reporte 202.

El WhatsApp de Medifolios es para citas. El motor tiene un esqueleto de WhatsApp sin
activar (`app/services/bot_mensajeria.py`). Cada mensaje cuesta, y por ahí no deben
viajar datos de pacientes.

**Precios de referencia** (calculadora de Medifolios, 2026, por año): Glosas $568.784,
Radicación $355.490, Cartera $213.294, RIPS $142.196, Auditoría de HC con IA $213.294.
Licencia base: $477.687, con 2 accesos a la vez. Cada acceso adicional: $384.062. Sirven
si SINAC quisiera vender el motor a otras IPS; esa decisión es de Yesid.

**Avance (01-12, tarde).** El 2 quedó hecho y fusionado ese mismo día (PR #1359). Yesid:
«sigue con el 3». Antes de construir el reporte de la Circular 030 se leyó el texto
oficial, y se encontraron tres cosas:

- **La Circular 030 de 2013 está suspendida hasta el 28-02-2027** por la Circular
  Externa Conjunta 34 del 22-10-2026 (MinSalud y Supersalud, instrucción quinta). Según
  el normograma de la Supersalud:
  - no hay mesas de saneamiento de jul-sep ni de oct-dic de 2026;
  - las IPS no cargan los Anexos 1 y 2 trimestrales de esos dos periodos;
  - después, los Anexos 1 y 2 de jul-dic 2026 y ene-mar 2027 vencen el 30-04-2027, y las
    mesas, el 30-05-2027;
  - el seguimiento a los compromisos de pago ya firmados sigue.

  Fuente: normograma.supersalud.gov.co, `circular_minsaludps_0030_2013` y
  `circular_minsaludps_0034_2026`.
- **Lo que reporta una IPS es el Anexo Técnico 2.** El archivo se llama
  `SAC165FIPSAAAAMMDDNI` más el NIT en 12 posiciones, en `.txt`. Lleva:
  - un registro de control (tipo 1, 7 campos);
  - un registro por factura (tipo 2, 21 campos).

  Entre los campos de factura están la fecha de radicación, la de devolución, los pagos
  aplicados, la glosa aceptada, si la glosa fue respondida, el saldo, el cobro jurídico y
  su etapa. Se carga por PISIS (SISPRO), firmado digitalmente.
- **El motor solo tiene el saldo de las facturas glosadas** (columna
  `facturacartera.saldo` del export de recepción de DGH). Para el Anexo 2 hacen falta
  todas las facturas pendientes de pago: sale de la cartera de DGH.

#### PENDIENTE

- **El 3 (Circular 030):** antes de construirlo, que Yesid diga:
  - si hoy el archivo del Anexo 2 lo arma DGH o el área de cartera, y con qué. Si DGH ya
    lo genera, el motor solo agregaría lo de glosas;
  - si se hace ya para el cargue del 30-04-2027 o se deja para después;
  - en caso de hacerlo, que mande una muestra del export de cartera de DGH.
- El catálogo de normas del motor (`app/services/normativa_completa.py`) da la Circular
  030 como vigente sin decir que está suspendida hasta el 28-02-2027. Se corrige con el
  próximo cambio de código.

#### LO QUE SIGUE

- El 3 cuando Yesid conteste, o el 4, 5, 6 o 7 si prefiere otro.

#### CHANGELOG

- Sin cambios de código: es un análisis.
