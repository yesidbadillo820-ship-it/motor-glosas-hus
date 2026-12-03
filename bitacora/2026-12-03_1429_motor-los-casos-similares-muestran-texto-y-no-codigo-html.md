### Motor: los «Casos similares» muestran el texto del dictamen, no su código HTML (03-12)

**Qué pasaba.** En «Analizar glosa», la tarjeta «Asistente IA» trae tres «Casos similares»
ya decididos, cada uno con el comienzo de su dictamen. En vez del dictamen se leía código:
«<div style="background:#ede9fe;border-left:4px solid…». Se vio en un pantallazo de Yesid
del 01-12-2026 (glosa #9447, POSITIVA). Yesid, 03-12-2026: «Haz esta tarea aquí: "Quitar
el código HTML de los 'Casos similares'"».

**La causa.** El dictamen se guarda con su formato (colores, tablas), que es código HTML.
El motor tomaba las primeras 160 letras de ese código, y esas letras eran puro formato:
en el dictamen de una glosa ratificada no alcanzaba a salir ni el título.

**Qué se hizo.**
- El extracto sale ahora del texto del dictamen: primero se le quita el formato y después
  se recorta. Para eso se usa lo que el motor ya tenía para pasar un dictamen a texto
  (`app/utils/html_a_texto.py`); no se escribió otro limpiador.
- El extracto empieza por el escrito. No lleva la tabla de cabecera (en un caso similar el
  código de la glosa es el mismo) ni los recuadros de avisos que son para el auditor.
- Se arregló igual el otro sitio que hacía lo mismo: la lista de «casos similares
  resueltos» (`/glosas/{id}/casos-similares-resueltos`).
- La pantalla no cambió: ya escribía «— sin dictamen» cuando el extracto viene vacío.

**Qué quedó comprobado y qué no.**
- Comprobado con el dictamen de una glosa ratificada, que es el del pantallazo: antes la
  prueba mostraba el mismo código que se veía en la pantalla, y ahora el extracto empieza
  por «RESPUESTA A GLOSA RATIFICADA EPS: … | Factura: …».
- Sin comprobar en la página de verdad: falta abrir una glosa en el motor ya actualizado y
  mirar la tarjeta.

**Lo que se vio de paso y NO se tocó** (no lo pidió nadie; lo propone Claude, decide Yesid).
- Lo que el motor le pasa a la IA como «precedentes» se recorta igual: primero corta 600
  letras del código y después le quita el formato (`app/services/rag_service.py` y
  `app/services/ia_tools.py`). A la IA le llega poco texto de cada precedente. No se ve en
  ninguna pantalla. Arreglarlo cambia lo que recibe la IA y sube un poco el gasto de cada
  análisis (unos 450 tokens más por glosa, a ojo), así que es una decisión aparte.
- La vista previa del historial de versiones también corta 300 letras del código. Ahí la
  pantalla le quita el formato, así que se lee bien, pero muestra pocas palabras.

#### PENDIENTE

- Mirar la tarjeta «Asistente IA» en el motor ya actualizado, con una glosa que tenga
  casos similares.
- Decidir si se arregla también lo que recibe la IA como precedentes (arriba).

#### LO QUE SIGUE

- Nada más de este frente, salvo lo que decida Yesid sobre los precedentes.

#### CHANGELOG

- `app/utils/html_a_texto.py`: `extracto_del_dictamen(html, largo)`.
- `app/api/routers/glosas.py`: `asistente_ficha` y `casos_similares_resueltos` usan esa
  función para `dictamen_extracto` (antes `d[:160]` y `d[:200]`).
- `tests/test_utils/test_extracto_del_dictamen.py` (nuevo), y una prueba más en
  `tests/test_api/test_asistente_ficha.py` y en
  `tests/test_api/test_casos_similares_resueltos.py`.
