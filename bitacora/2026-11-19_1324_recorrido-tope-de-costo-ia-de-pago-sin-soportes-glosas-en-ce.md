### Recorrido: tope de costo, IA de pago sin soportes, glosas en $0 y OBJECIONES (19-11)

**Lo que pidió Yesid el 19-11-2026:** «sigamos con lo que falta del recorrido», otra
vez, después de la tanda de la tarde (nota `2026-11-19_1219_…`, PR #1205). Quedaban
cuatro preguntas abiertas que tocan el recorrido. Las contestó en la ventana:

| Pregunta | Escogió | Qué cambió |
|---|---|---|
| P-231: la Importación masiva por encima del tope de costo | «Dejar procesar con confirmación» | PN-56 |
| P-226: la IA de pago en una factura sin soportes | «Sí, que no se lance» | PN-57 |
| P-112, segundo punto: el rescate y «Retomar la IA» con glosas en $0 | «Sí, saltarlas» | PN-58 |
| P-111: OBJECIONES con renglones negativos o en $0 | «Aclararlos antes de subir» | PN-59 |

La del tope nació como P-230. Ese mismo día otra sesión tomó ese número para Guane /
Comparta, y esta pasó a P-231 (en el registro, el código, la prueba y esta nota).

**1. La Importación masiva por encima del tope de costo (PN-56).** El botón rojo sale
encendido y, antes de empezar, pregunta si acepta el costo en dólares (el estimado y
el tope). El motor también lo exige: sin esa confirmación no procesa ninguna fila.

**2. La IA de pago sin soportes que leer (PN-57).** Si el servidor contesta pero la
factura no tiene ningún soporte guardado, y no se adjuntó ningún PDF, la IA de pago no
se lanza y el aviso dice que no se gastó nada. Vale en «Analizar» y en «Re-analizar».
Solo frena con «no tiene»: con el índice armándose, sin poder mirar o sin el número de
la factura, no frena.
- Se ajustó en el camino: la primera versión frenaba también sin número de factura, y
  el motor a veces lo saca del texto de la glosa. Se dejó solo con factura.

**3. Las glosas en $0 no van a la IA (PN-58).** Ni el rescate de las 6 a. m. ni
«Retomar la IA» mandan una glosa en $0 (o sin valor). Queda con su letrero.

**4. OBJECIONES con renglones negativos o en $0 (PN-59).** La pantalla los lista en
«Por aclarar con la entidad» (factura, glosa, servicio y valor), y el archivo para DGH
y el ZIP salen apagados hasta marcar «Ya los aclaré con la entidad: van así». El motor
también lo exige y anota en «Auditoría» quién lo marcó. El respaldo (CRUCE) se baja
siempre. El archivo no se cambia (regla 5).

**Cómo se comprobó.**
- 48 pruebas nuevas: 6 y 6 del tope de costo, 15 de la IA de pago, 5 de las glosas en
  $0, 9 y 7 de OBJECIONES.
- Se pusieron al día pruebas viejas que suponían lo de antes, sin tapar ningún error:
  tres de la IA de pago y dos de «Re-analizar» (ahora su factura tiene soportes), las
  glosas de prueba de «Retomar la IA» (ahora tienen su valor) y el texto del aviso de
  renglones negativos.
- Sin comprobar con lo real: todo con datos armados. En el PC se verá con el próximo
  lote de OBJECIONES y la próxima importación.

#### PENDIENTE

- **En el PC (Yesid):** fusionar el PR de esta tanda (el #1205 ya está fusionado) y
  correr la herramienta de la fecha real (guion en el chat); los pasos 7, 9, 10 y 11
  con lo real.
- Los bots de consola de OBJECIONES (`tools/organizar_objeciones_*.py`) no frenan los
  renglones negativos: el freno es de la pantalla. Si Yesid los usa, se les pone.
- Siguen abiertas, sin tocar el recorrido de frente: P-114, P-210 (punto 2) y P-227.
- El Word de la guía no se regeneró.

#### LO QUE SIGUE

- Lo que mande Yesid del PC, paso por paso.

#### CHANGELOG

- `app/api/routers/glosas.py`: `costo_del_lote`, `sin_confirmar_el_costo` y
  `confirmar_costo` en la Importación masiva.
- `app/api/routers/analizar.py`: `_la_factura_no_tiene_soportes` y el freno en
  `_fijar_preferencia_ia` (con la factura desde las tres rutas).
- `app/services/ia_auditora_proactiva.py`: `con_su_valor`; `lotes_recepcion.py` la usa.
- `app/services/objeciones_dgh_service.py`: `renglones_por_aclarar`, `sin_aclarar` y
  `por_aclarar` en el resultado; `app/api/routers/objeciones_dgh.py`: el freno de las
  descargas (`?aclarado=1`) y la nota `OBJECIONES_ACLARADAS`.
- `app/services/registro_actividad.py`: el nombre en claro de la acción nueva.
- `static/index.html`: `imPreguntaDelCosto`, `objPorAclarar`, `objMarcarAclarado` y
  los estilos `.obj-por-aclarar`.
- Guía (resumen, 3.5, 3.8, 3.10 y 4.21) y registro (PN-56 a PN-59 y sus notas).
- Pruebas nuevas: `tests/test_api/test_importacion_masiva_tope_de_costo.py`,
  `tests/test_frontend/test_importacion_masiva_tope_de_costo_pantalla.py`,
  `tests/test_services/test_la_ia_de_pago_sin_soportes_de_la_factura.py`,
  `tests/test_services/test_las_glosas_en_cero_no_van_a_la_ia.py`,
  `tests/test_api/test_objeciones_negativas_se_aclaran_antes.py` y
  `tests/test_frontend/test_objeciones_negativas_pantalla.py`.
