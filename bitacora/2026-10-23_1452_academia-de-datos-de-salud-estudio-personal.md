### Academia de Datos de Salud: el curso de análisis de datos de Yesid (estudio personal) (22 y 23-10)

**Qué pidió Yesid.**
- El 22-10 pidió su hoja de vida a partir de todo lo trabajado en este repositorio, más su experiencia en salud y cuentas médicas.
- El 23-10 pidió un programa para aprender análisis de datos: Excel avanzado, SQL, Power BI, Python con pandas, estadística básica y comunicación.
- Después pidió que ese programa fuera interactivo: «tu eres la academia y me estas enseñando y dando todas las herramientas para aprenderlo».

Es un frente personal, como los módulos de estudio del punto 11 del mapa. No toca el motor.

**Lo que quedó hecho. Los tres son privados de Yesid y ninguno vive en el repositorio.**
- **Hoja de vida** (Claude Docs): https://claude.ai/artifact/ViD4pPRU88WsgrmbiyTsgw
  - Lleva el perfil, la experiencia en el HUS, el Motor de Glosas como proyecto destacado, las competencias y la normativa.
  - Lo que no está en el repositorio quedó entre corchetes: nombre completo, cédula, cargo, empleador, cargos anteriores, estudios y referencias. No se inventó nada.
- **Programa de estudio** (Claude Docs): https://claude.ai/artifact/D77CJbsecAQaVLZRrmdoJF
  - Son 20 semanas en 5 módulos, con un proyecto al cerrar cada uno, y las fuentes revisadas el 23-10.
  - El plan es de 8 horas a la semana, de lunes a viernes: 1,5 horas de lunes a jueves y 2 horas el viernes. Así lo dijo Yesid el 23-10: «8 horas a la semana de lunes a viernes».
- **La academia interactiva** (página): https://claude.ai/artifact/4BZiAbNz21MX2ubqiJPDG1
  - Son 100 clases (20 semanas de lunes a viernes) y 143 ejercicios.
  - Todos los ejercicios trabajan sobre la misma base inventada: 1.200 facturas, 426 glosas, 387 respuestas y 8 entidades con nombres inventados. Esa base sale siempre igual, porque se genera con una semilla fija.
  - Las respuestas numéricas se calculan con esa base, y las de SQL comparan el resultado de la consulta del alumno con el de una consulta modelo.
  - Lo que trae la página:
    - tres archivos de Excel para descargar: la semana 1, la base completa y una versión sucia a propósito;
    - un laboratorio SQL dentro de la página;
    - el botón «Pregúntele al profe»;
    - la revisión de respuestas escritas;
    - un simulacro de entrevista en tres modos;
    - un diario semanal y el mapa del curso con fechas. El curso empieza el lunes 26-10-2026.
  - El progreso se guarda en la base de datos del artefacto (colección `progreso`), así que Claude lo puede leer para saber en qué va.
- **Cómo se comprobó**
  - Corrieron sin error las 143 respuestas y las consultas modelo.
  - Los cruces entre los cálculos y SQL dan lo mismo.
  - Se revisó la página en Chromium: un ejercicio de Excel y uno de SQL calificados, 0 errores en consola y sin desborde a lo ancho en el celular.

**Ojo.**
- Los archivos fuente de la academia quedaron en la carpeta temporal de la sesión, no en el repositorio. Para cambiar la página se lee con `Artifact` (`action: "read"`) y se publica sobre la misma dirección.
- Los proyectos del portafolio se hacen con los datos inventados de la academia, nunca con datos del hospital.

#### PENDIENTE
- Completar la hoja de vida con los datos entre corchetes, que tiene que mandar Yesid.
- Portafolio web en GitHub Pages: desde la semana 4, cuando esté el proyecto 1, en un repositorio público aparte. El del motor sigue privado.

#### LO QUE SIGUE
- Yesid empieza el lunes 26-10 con la semana 1 (Excel: fórmulas). Si pregunta en qué va, se lee la colección `progreso` de la academia.
