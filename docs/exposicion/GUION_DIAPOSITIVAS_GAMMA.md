# Motor de Glosas HUS

- El puesto de trabajo digital del área de Cartera y Auditoría de Cuentas Médicas
- ESE Hospital Universitario de Santander · SINAC SC SAS
- Noviembre de 2026

---

# El problema

- Las entidades objetan (glosan) las facturas del hospital por tarifas, soportes, autorizaciones, cobertura o pertinencia médica.
- El plazo para contestar es corto: una glosa sin contestar a tiempo se entiende aceptada, y la plata se pierde.
- Son miles de objeciones al mes, de decenas de entidades, cada una con su portal y su formato.
- Antes, todo era a mano: el Excel renglón por renglón, los días hábiles con calendario, los contratos en carpetas y el portal glosa por glosa.

---

# Qué es el Motor de Glosas

Recibe las objeciones de las entidades, prepara la defensa con datos comprobados y deja todo listo para el ERP del hospital y los portales, sin quitarle al auditor la última palabra.

1. Recibe las glosas desde los libros de Cartera.
2. Las revisa con reglas automáticas: plazos, valores y códigos.
3. Prepara la respuesta con el contrato, la tarifa, la norma y el soporte.
4. Arma los archivos para Dinámica Gerencial y para los portales.
5. Opera robots, factura por factura y con autorización.
6. Acompaña la conciliación hasta el acta.
7. Deja rastro de quién hizo qué, con evidencia.

---

# El camino de una glosa

- Llega la glosa y se carga el libro de Cartera.
- Las reglas automáticas detectan lo vencido y lo que no cuadra, y lo mandan al buzón de incidencias.
- El motor reúne el contexto: contrato, tarifa, norma y soporte.
- La IA redacta; el motor limpia, frena y califica el escrito: LISTO o NO LISTO.
- El auditor revisa, corrige y aprueba.
- Se arman los archivos y, con autorización humana, el robot los lleva al portal.
- Queda la evidencia, el seguimiento hasta la conciliación y el historial.

---

# La IA, vigilada: «la IA redacta, Python decide»

- Las cifras, las fechas, los plazos, las tarifas y los códigos los pone el motor, con programas que se pueden probar.
- La IA solo redacta con los datos que el motor le entrega. Groq es el principal y Claude el respaldo.
- Lo que la IA escribe se revisa con reglas: citas, folios, soportes, cifras y entidad. Lo que no se puede comprobar se frena.
- Decidir si una glosa se defiende o se acepta es siempre de una persona.

---

# La medición honesta (28-10-2026)

- Se calificaron a mano 78 escritos de la IA: sacaron el 73 % de los puntos.
- El 18 % se podía radicar sin tocar, el 41 % con un retoque menor, y el 41 % no se podía radicar.
- Por eso, todo escrito lo revisa una persona antes de radicarlo.
- En noviembre hubo arreglos, pero falta una nueva medición calificada a mano.

---

# Qué hace solo el motor y qué decide una persona

- **Automático:** leer el libro de Cartera, contar días hábiles, cuadrar valores, buscar el contrato y el soporte, calificar el escrito y armar el archivo de OBJECIONES para DGH.
- **Asistido:** redactar el escrito de defensa; el motor propone y la persona revisa.
- **Solo con autorización humana:**
  - defender o aceptar una glosa;
  - enviar respuestas a una entidad, factura por factura;
  - el número del oficio;
  - firmar el acta de conciliación.

---

# Lo que ya está en uso

- Bandeja de glosas con vencimientos: 15 días hábiles para contestar y aviso de críticas a 3 días.
- Archivos de OBJECIONES para DGH en 15 entidades, con lotes reales.
- Robots de COOSALUD, SIMED y SIIFA, con cargues reales y su evidencia.
- Conciliación: la mesa y el acta en Excel y PDF; 130 actas unidas.
- Pre-auditoría SINAC, informe de lo radicado, glosas ADRES y validador FURIPS.
- 25.451 pruebas automáticas que pasan antes de cada cambio.
- En el PC de Cartera (09-11-2026) hay 7.738 glosas registradas en la base.

---

# Lo que falta validar y lo experimental

- **Construido y probado, pero falta su prueba en la operación:**
  - subir el libro de Cartera con el buzón de incidencias;
  - MUTUAL SER factura por factura;
  - el robot de Dinámica Gerencial (versión piloto).
- **Experimental, no es capacidad actual:**
  - piloto automático;
  - radicación autónoma;
  - pre-auditoría antes de facturar;
  - asistente conversacional y multiagente.
- Pruebas automáticas en verde no son lo mismo que uso real: eso lo da la operación del día a día.

---

# El valor y hacia dónde va

- **Para el hospital:** menos glosas perdidas por plazo, respuestas con soporte y norma verificable, y archivos que el ERP no rechaza.
- **Para el auditor:** menos trabajo mecánico y más tiempo para decidir.
- **Para la dirección:** trazabilidad de quién autorizó cada envío y cada decisión.
- **Lo que sigue:**
  - que el escrito lo arme el motor con datos comprobados, y la IA solo pula la redacción;
  - llevar el modelo de MUTUAL SER (revisión previa, autorización por factura, estados y evidencia) a todas las entidades.
- **La meta:** pasar de responder glosas a prevenirlas.
