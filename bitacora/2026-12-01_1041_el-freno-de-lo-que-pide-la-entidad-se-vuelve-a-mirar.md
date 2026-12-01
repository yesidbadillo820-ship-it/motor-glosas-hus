### «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» se vuelve a mirar cuando cambia el escrito (01-12)

**Lo que pasó.** En la HUS0000577048 (PPL), a las 10:12 a. m., el motor del hospital
todavía tenía el «Analizar todos» viejo. Este pasó por la IA el CL0101 de $ 2.027.620
antes de que Yesid lo detuviera, y le cambió la respuesta de la médica.
- El escrito de la IA contestaba otra cosa. El análisis le puso el recuadro «EL ESCRITO NO
  HABLA DE LO QUE LA ENTIDAD PIDIÓ», porque nombraba 1 de 14 palabras de la objeción.
- Con el código nuevo, Yesid volvió a poner la respuesta de la médica con «📋 Respuesta de
  DGH» (trámite 197774). El renglón quedó NO LISTO, con el motivo «Responde a otra cosa:
  no contesta lo que la entidad objeta».
- **La causa.** La revisión del escrito cambiado (`escrito_cambiado.revisar`) no volvía a
  mirar ese recuadro. Se quedaba el de la IA, aunque el escrito ya fuera el de la médica.
  Le pasaba igual a «✍ Corregir a mano».
- Con la misma regla del análisis (`lo_que_pide_la_entidad`), el texto de la médica sí
  contesta: nombra la UCI, el 26 de septiembre, la evolución y la hospitalización.

**Lo que se hizo.** El recuadro se vuelve a mirar, como los demás frenos que ya se miraban
de nuevo el 26 y el 30 de noviembre.
- Si el escrito nuevo contesta lo que objeta la entidad, el recuadro sale.
- Si no, vuelve, con lo que falta ahora.
- Se mira solo si el escrito de antes ya lo tenía: el análisis lo pone solo en una
  defensa que escribió la IA.
- Si la glosa no guarda su texto, no se sabe qué objetó la entidad, y el recuadro de antes
  se queda como estaba.
- El aviso del texto de factura de compra tiene el mismo título y es otro freno: no se
  toca. Por eso el recuadro se encuentra por una frase que solo él tiene
  (`glosa_service.MARCA_NO_CONTESTA`).
- El consejo del recuadro decía «Use "Refinar con IA"», un botón que salió de la pantalla
  esta mañana (MG-33). Ahora dice «✍ Corregir a mano» y, en una CL, «📋 Respuesta de DGH».

**Prueba.**
- `tests/test_services/test_lo_que_pide_la_entidad_se_vuelve_a_mirar.py`: 5 pruebas, con
  textos inventados que tienen la forma del caso real. Sin el arreglo, 2 fallan: el
  escrito de la médica quedaba NO LISTO.
- **Caso real:** la objeción y la respuesta de la médica del CL0101 de $ 2.027.620,
  pasadas por la revisión con el recuadro de la IA. Queda sin motivos, o sea LISTO.

#### PENDIENTE
- **El CL0101 de $ 2.027.620 de la HUS0000577048 sigue NO LISTO en el motor del hospital**
  hasta que llegue este arreglo. Después hay que subir otra vez el trámite 197774 con
  «📋 Respuesta de DGH»: el ensayo dirá «Ya la tenía: se vuelve a revisar → LISTO», y se
  oprime «Guardar».
- **`_x000D_` en el encabezado de los escritos.** Los escritos de esa factura que se
  hicieron antes del 01-12 dicen «N° Radicado: VCO-FIDUPREVISORA-2024-R1-18931_x000D_». La
  limpieza del #1334 arregló el radicado guardado en la glosa, pero no los escritos ya
  hechos con él. Ese encabezado va en el PDF que se le entrega a la entidad.
- Lo que no pudo volver a mirar: en un escrito corregido a mano puede quedar la frase con
  que el motor nombra los soportes (MP-13). Esa frase trae palabras de la objeción, y la
  revisión no la distingue del resto, porque no tiene el párrafo que puso el análisis.

#### LO QUE SIGUE
- Quitar el `_x000D_` de los escritos ya hechos o del PDF, si Yesid está de acuerdo.

#### CHANGELOG
- `app/services/glosa_service.py`: `MARCA_NO_CONTESTA` y `recuadro_no_contesta(por_que)`,
  que el análisis usa en vez del HTML suelto.
- `app/services/escrito_cambiado.py`:
  - `_marcas_que_se_vuelven_a_mirar()` trae `MARCA_NO_CONTESTA`;
  - `revisar()` vuelve a mirar el recuadro con `lo_que_echa_de_menos` y
    `el_escrito_contesta`, y no lo cuenta «sin revisar».
- `tests/test_services/test_lo_que_pide_la_entidad_se_vuelve_a_mirar.py` (nuevo).
