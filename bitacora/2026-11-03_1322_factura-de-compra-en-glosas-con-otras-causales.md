### Factura de compra en glosas con otras causales (03-11)

Yesid probó en el PC, ya con las Fases 1 a 4 fusionadas (#1051 y #1052). Las
fichas se ven bien:
- la HUS0000569920 dice que todavía no hay escrito y saca los soportes de
  todas las causales (HEV, EPI, HAM y FEV);
- la HUS0000570417 muestra las Res. 100 y 194 con Ver y Bajar. Los archivos se
  encontraron en la carpeta, así que la cuenta del motor sí llega al servidor
  de cartera.

Pero el escrito de la HUS0000569605 seguía mal en la sección SO4201: citaba la
Res. 194 en vez de la 100, «SOAT PLENO» y una interconsulta 39140. La causa: las
dos facturas reales traen, además de los SO4201, un renglón **TA0301**, y el
texto del 17-09 exigía que **todos** los renglones de la glosa fueran de
factura de compra. Con un TA0301, la sección SO4201 la escribía la IA.

**Ahora:** en una glosa con varias causales, la sección de una causal cuyos
renglones echan todos de menos la factura de compra la escribe el motor con el
texto del 17-09 (`respuesta_para_el_codigo`). Las otras causales las sigue
escribiendo la IA. Los avisos que dejan el escrito NO LISTO (la cantidad por
confirmar, el acto de Costos que falta, lo que la entidad pide y el texto no
contesta) van dentro de esa sección, con las mismas frases del dictamen
principal: `avisos_del_texto`, una sola copia para los dos.

Probado con el motor completo: TA0301 más dos SO4201 da una sección SO4201 con
la Res. 100 de 2026 y el precio de cada código, sin llamar a la IA.

#### PENDIENTE

- **La sección TA0301 de la HUS0000569605 también salió mal:** «LA ENTIDAD
  RECLAMA FACTURA DE COMPRA NO», el valor de otro renglón y el servicio
  «URGENCIAS 730102». Eso es de la parte que escribe la IA en una glosa
  mezclada: tomó cosas de los renglones SO4201. Hay que revisarlo aparte.
- Las glosas ya escritas no cambian solas. Hay que rehacerlas con «Volver a
  escribirlo en Analizar».

#### CHANGELOG

- `app/services/factura_de_compra.py`: `respuesta_para_el_codigo`,
  `avisos_del_texto`, `_todos_le_tocan` y `_respuesta_de_renglones` (sale de
  `respuesta_para_el_motor`).
- `app/services/multi_codigo.py`: `_seccion_de_factura_de_compra`;
  `generar_secciones_adicionales` recibe `fecha_del_anexo` y `fecha_limite`.
- `app/services/glosa_service.py`: los avisos del texto del 17-09 salen de
  `avisos_del_texto`, y las fechas pasan a las secciones.
- `tests/test_services/test_la_factura_de_compra_en_el_lote.py`: 5 pruebas
  nuevas.
