# Motor de Glosas HUS

- Presentación para directivos
- ESE Hospital Universitario de Santander · Cartera y Auditoría de Cuentas Médicas
- SINAC SC SAS · Noviembre de 2026

---

# En una diapositiva

- **Qué es:** el puesto de trabajo digital del área de glosas. Recibe las objeciones de las entidades, prepara la defensa con datos comprobados y deja listo lo que se carga en el ERP y en los portales.
- **Cómo está hoy:** la recepción, la bandeja, los plazos, los archivos para DGH, la conciliación y tres robots de portal se usan con casos reales.
- **Lo que hay que saber:** el escrito que redacta la IA todavía necesita la revisión de una persona antes de radicarse.
- **El valor:** menos plata perdida por plazos y por archivos mal armados, y el auditor dedicado a decidir, no a copiar y pegar.

---

# El problema

- Las entidades objetan (glosan) las facturas del hospital por tarifas, soportes, autorizaciones, cobertura o pertinencia médica.
- El hospital tiene un plazo corto para contestar, con argumentos y soportes.
- Son miles de objeciones al mes, de decenas de entidades, cada una con su portal y su formato.
- Antes, todo era a mano:
  - el Excel de Cartera renglón por renglón;
  - los días hábiles con calendario;
  - el contrato y la tarifa en carpetas;
  - el archivo del ERP con BUSCARV;
  - el portal de cada entidad glosa por glosa.

---

# Lo que cuesta equivocarse

- **Una glosa sin contestar a tiempo se entiende aceptada**, y la plata se pierde.
- **Un archivo mal armado** lo rechaza entero el ERP del hospital.
- **Una respuesta con una norma inventada** le da a la entidad el argumento para ratificar la glosa.
- Por eso el motor no solo escribe: cuenta los plazos, cuadra los valores y frena lo que no se puede comprobar.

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

# Los procesos que cubre

- **Recepción de glosas:** lee el libro de Cartera, reparte por gestor y avisa por correo.
- **Respuesta a glosas:** el escrito de defensa con contrato, tarifa, norma y soporte, marcado LISTO o NO LISTO.
- **Plazos:** días hábiles con los festivos de Colombia y aviso de lo crítico.
- **Objeciones para DGH:** el archivo que se carga en el ERP, con las reglas fijas del área.
- **Portales de las entidades:** robots para COOSALUD, SIMED, MUTUAL SER, FOMAG y SIIFA.
- **Conciliación:** la mesa, el acta en Excel y PDF, y el calendario de mesas.
- **Pre-auditoría, radicación, ADRES y FURIPS, informes y control.**

---

# Cómo trabaja: el camino de una glosa

- Llega la glosa y se carga el libro de Cartera.
- Las reglas automáticas detectan lo vencido y lo que no cuadra, y lo mandan al buzón de incidencias.
- El motor reúne el contexto: contrato, tarifa, norma y soporte.
- La IA redacta; el motor limpia, frena y califica el escrito: LISTO o NO LISTO.
- El auditor revisa, corrige y aprueba.
- Se arman los archivos y, con autorización humana, el robot los lleva al portal.
- Queda la evidencia, el seguimiento hasta la conciliación y el historial.

---

# Quién lo usa

- **Gestores de glosas:** trabajan su bandeja, aprueban los escritos, arman los archivos y lanzan los robots con su piloto.
- **Coordinación de Cartera:** además, reparte el trabajo, ve el buzón de incidencias y los tableros, y lleva la conciliación.
- **Administración:** usuarios, configuración y diagnóstico.
- **Consulta:** solo mira la bandeja y los informes.
- **Pre-auditoría:** revisa las facturas antes de radicarlas.
- Cada persona entra con su cuenta, y cada acción queda a su nombre.

---

# Qué hace solo y qué decide una persona

- **Automático:** leer el libro de Cartera, contar días hábiles, cuadrar valores, buscar el contrato y el soporte, calificar el escrito y armar el archivo de OBJECIONES.
- **Asistido:** redactar el escrito de defensa; el motor propone y la persona revisa.
- **Solo con autorización humana:**
  - defender o aceptar una glosa;
  - enviar respuestas a una entidad, factura por factura;
  - el número del oficio;
  - firmar el acta de conciliación.

---

# La inteligencia artificial, con reglas

- **El principio:** «la IA redacta, Python decide».
  - Las cifras, las fechas, los plazos, las tarifas y los códigos los pone el motor.
  - La IA solo redacta con los datos que el motor le entrega.
- **Los controles:** cada cita se coteja con el texto de la norma, y no se afirma un soporte que no se vio. Lo que no se puede comprobar se frena y sale NO LISTO.
- **Los proveedores:**
  - Groq, gratuito, es el principal;
  - Claude, de pago, es el respaldo;
  - Gemini lee los PDF escaneados cuando Claude no puede, y hoy está sin crédito.
- **La regla del gasto:** no se invierte más en IA de pago hasta que el motor funcione al 100 %.

---

# La medición honesta (28-10-2026)

- Se calificaron a mano 78 escritos de la IA: sacaron el 73 % de los puntos.
- El 18 % se podía radicar sin tocar, el 41 % con un retoque menor y el 41 % no se podía radicar.
- Lo que más falla: atribuirle a una norma lo que no dice, afirmar sin prueba, cifras de tarifa que no cuadran y no contestar la causal.
- **La regla vigente:** todo escrito lo revisa una persona antes de radicarlo.
- En noviembre hubo arreglos, pero falta una nueva medición calificada a mano.

---

# Robots en los portales

- **Con cargues reales y evidencia:** COOSALUD, SIMED (Dispensario) y SIIFA, que es la API del Ministerio.
- **MUTUAL SER:** primeros envíos reales en noviembre. Ya está construido el envío factura por factura, con revisión previa y autorización; falta su primera corrida en el PC.
- **Dinámica Gerencial:** robot en versión piloto. **FOMAG:** sin uso registrado.
- **Las reglas de todos los robots:**
  - primero un piloto de una factura;
  - nada se envía sin autorización;
  - las claves de los portales nunca viajan en la cola;
  - lo que el robot hace queda con su evidencia.

---

# Seguridad y control

- Cada usuario entra con su cuenta, y la sesión dura 8 horas.
- Cuatro roles: cada función dice quién puede usarla.
- El doble factor está disponible para las cuentas sensibles; falta activarlo.
- Las claves de los portales no se guardan en el código ni se muestran en pantalla.
- Queda el registro de quién hizo qué, el historial de cada factura y la foto del aviso de cada envío.
- 25.451 pruebas automáticas deben pasar antes de aceptar cualquier cambio.

---

# Lo que ya está en uso

- Bandeja de glosas con vencimientos: 15 días hábiles para contestar y aviso de críticas a 3 días.
- Archivos de OBJECIONES para DGH en 15 entidades, con lotes reales.
- Robots de COOSALUD, SIMED y SIIFA.
- Conciliación: la mesa y el acta en Excel y PDF; 130 actas unidas.
- Pre-auditoría SINAC con su oficio de devolución.
- Informe de lo radicado, glosas ADRES y validador FURIPS.
- En el PC de Cartera (09-11-2026) hay 7.738 glosas registradas en la base y 27 usuarios creados.

---

# Lo que falta validar y lo experimental

- **Construido y probado, pero falta su prueba en la operación:**
  - subir el libro de Cartera con el buzón de incidencias;
  - MUTUAL SER factura por factura;
  - el robot de Dinámica Gerencial;
  - el liquidador de tarifas y la carga de los contratos.
- **Experimental, no es capacidad actual:**
  - piloto automático;
  - radicación autónoma;
  - pre-auditoría antes de facturar;
  - asistente conversacional y multiagente.
- Las pruebas automáticas dicen que el código hace lo que se escribió. Que sirva en la operación lo dice el uso real.

---

# El producto en cifras

- **Siete meses de trabajo:** desde el 07-04-2026. La numeración de los cambios llega al #1100.
- **Funciones del servidor:** 969, en 90 grupos.
- **Lógica del negocio:** 214 servicios.
- **Herramientas:** 180, con 39 bots administrados desde la página.
- **Pruebas:** 25.451, que se corren en cada cambio.
- **Memoria escrita:** las reglas que fijó el auditor y la bitácora de cada día de trabajo.

---

# Los riesgos y cómo se manejan

- **El escrito de la IA no es confiable sin revisión:** revisión humana obligatoria, frenos automáticos y el plan de que el motor arme el escrito con datos.
- **Un solo PC:** hay respaldos de la base y arranque automático. Se recomienda una copia fuera del PC.
- **IA gratuita que cambia sin aviso:** el catálogo de modelos se revisa solo y Claude queda de respaldo.
- **La lectura de PDF escaneados sin respaldo:** Gemini se quedó sin crédito.
- **El conocimiento en pocas personas:** el registro de decisiones, la bitácora y esta documentación.

---

# Hacia dónde va

- **Un escrito confiable:** que lo arme el motor por piezas, con datos comprobados, y que la IA solo pule la redacción.
- **Todas las entidades como MUTUAL SER:** revisión previa, autorización por factura, estados y evidencia. La siguiente es COOSALUD.
- **Un expediente único por factura**, desde la factura hasta el acta.
- **Prevenir en vez de responder:** conectar la pre-auditoría con el sistema del hospital, antes de facturar.
- **Otros hospitales:** hoy no está listo. Requiere decisiones de negocio y un servidor propio.

---

# Lo que se recomienda decidir

- **Una copia del motor fuera del PC de Cartera**, para no depender de un solo equipo.
- **Activar el doble factor** en las cuentas sensibles.
- **Tiempo del equipo auditor para una nueva medición calificada a mano** del escrito de la IA.
- **Si se recarga o no el crédito de Gemini**, que lee los PDF escaneados cuando Claude no puede.
- **Si el motor se lleva a otros hospitales**, con lo que eso implica de inversión y servidor propio.

---

# Conclusión

- **Para el hospital:** menos glosas perdidas por plazo, respuestas con soporte y norma verificable, y archivos que el ERP no rechaza.
- **Para el auditor:** menos trabajo mecánico y más tiempo para decidir.
- **Para la dirección:** trazabilidad de quién autorizó cada envío y cada decisión.
- **Lo que hay que tener presente:** la IA ayuda, pero el escrito lo revisa una persona.
- **La meta:** pasar de responder glosas a prevenirlas. Es la diferencia entre pelear la plata durante meses y no perderla.
