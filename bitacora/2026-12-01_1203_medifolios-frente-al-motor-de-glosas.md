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

#### PENDIENTE

- Que Yesid escoja por cuál de los puntos 2 a 7 se sigue.

#### LO QUE SIGUE

- El punto que escoja Yesid.

#### CHANGELOG

- Sin cambios de código: es un análisis.
