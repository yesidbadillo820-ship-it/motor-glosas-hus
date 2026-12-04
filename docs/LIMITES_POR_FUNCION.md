# Los límites por función (F5 del plan único)

**Qué es.** La lista de lo que el motor hace por su cuenta, lo que solo hace cuando una
persona lo pide y lo que nunca hace. Vive en `app/data/limites_por_funcion.json`, y el
motor la consulta antes de actuar solo.

El plan: «una tabla de configuración con cada acción automática (adjuntar, dictar,
radicar, responder, enviar, cambiar código) en "se hace sola", "pregunta antes" o
"nunca". Un test falla si una acción nueva entra sin límite declarado.»

**La tabla dice lo que el motor hace hoy.** No cambió ninguna regla: cambiar un límite
es una decisión de Yesid (plan §7, «No cambiar reglas de negocio ni criterios legales sin
decisión escrita»).

## Las seis acciones

| Acción | Límite | Qué quiere decir |
|---|---|---|
| **adjuntar** | se hace sola | Busca y lee los soportes de la factura en el servidor de radicación para analizar la glosa. Solo lee: no mueve, no renombra y no borra nada. En tarifas y cobertura no lee los folios. |
| **dictar** | se hace sola | Escribe el escrito de respuesta, con la IA o con el texto fijo del área: en el lote que sigue a «Importar recepción» y en el pre-análisis de las 6 a. m., solo para las glosas sin escrito. Las de $0 no van a la IA, y las de $2.000.000 o más quedan para el gestor. El escrito queda guardado: no sale del motor sin una persona. |
| **responder** | pregunta antes | Dejar la glosa RESPONDIDA lo hace una persona: «Marcar respondida» o «Liberar» un borrador del piloto automático. El piloto deja borradores; nunca la deja respondida solo (PN-80). Lo único que pasa solo: la glosa del libro queda RESPONDIDA cuando todos sus conceptos ya tienen respuesta, porque cada una la dio alguien en «Analizar» (PN-82). |
| **enviar** | pregunta antes | La respuesta va a la entidad por correo solo desde «Marcar radicada», con las direcciones a la vista: una persona da el clic y confirma si quedó. Los correos internos (el resumen a los gestores y el Excel-respuesta) no son la respuesta a la entidad. |
| **radicar** | pregunta antes | El robot del portal (Horus de FOMAG, el FTPS de Salud Total…) lo lanza una persona desde «Marcar radicada». Antes de un cargue masivo va un piloto de una factura y la orden de Yesid. |
| **cambiar_codigo** | nunca | El motor no cambia por su cuenta el código de glosa ni el de respuesta de un escrito ya guardado. El código de respuesta sale con el escrito, y después solo cambia si una persona vuelve a analizar o corrige a mano. |

## Las tareas que arrancan con el motor y no tocan glosas

- **La limpieza de las 3 a. m.** Borra la caché de la IA de más de 30 días, el registro
  de llamadas a la IA de más de 90 días y lo que lleva más de 30 días en la papelera, que
  es lo que la papelera promete («restaurable por 30 días»).
- **El índice de los soportes, a las 2 a. m.** Lo vuelve a armar leyendo el servidor:
  solo lee.
- **La revisión de los modelos de Groq.** Mira cuáles están vivos.
- **El resumen ejecutivo por correo.** Se quitó en mayo de 2026: quedó vacío.
- **La programación del pre-análisis de las 6 a. m.** Lo que hace está en «dictar».

## Qué pasa si se cambia un límite

- **«dictar» en «pregunta antes» o «nunca».** El lote de la recepción y el pre-análisis
  de las 6 a. m. no escriben nada y lo dicen en el registro del motor: «No se hizo:
  «dictar» está en «pregunta antes» en la tabla de límites».
- **Si la tabla no se puede leer** (borrada o dañada), las tareas automáticas no actúan:
  un límite que no se sabe no se da por permitido.
- Lo que una persona pide con un clic («Marcar respondida», «Enviar a…», el robot) no
  depende de esta tabla: es la persona la que decide en ese momento.

## La prueba que la cuida

`tests/test_services/test_limites_por_funcion.py` falla si:

- el código consulta una acción que la tabla no declara;
- arranca con el motor una tarea automática nueva que la tabla no nombra, como acción o
  como tarea que no toca glosas;
- la tabla nombra un lugar del código que ya no existe;
- con «dictar» fuera de «se hace sola», el lote o el pre-análisis escriben igual;
- esta guía deja de nombrar una acción o su límite.
