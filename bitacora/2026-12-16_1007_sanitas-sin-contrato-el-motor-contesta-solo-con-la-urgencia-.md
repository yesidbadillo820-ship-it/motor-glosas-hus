### SANITAS sin contrato: el motor contesta solo, con la urgencia del RIPS (16-12) (Claude Code)

Yesid, el 16-12-2026, después de corregir a mano los escritos de la HUS0000585496:
«imaginemos un escenario donde tenga que responder 1000 glosas y cada glosa traiga de a
10 items por glosas y que el motor me ponga a corregir a mano, cuanto tiempo me estaria
echando». Con lo que pasó en esa factura (8 correcciones por 22 renglones), 10.000
renglones serían unas 3.600 correcciones: 180 horas.

**Lo que se hizo:**
- **El motor escribe solo, sin la IA, la respuesta a la prestación «no contratada».**
  - Aplica cuando la glosa es una «Glosa Calculada» de SANITAS cuya validación dice
    «NO SE ENCUENTRA CONTRATADA», «NO EXISTE CONVENIO» o «NO ESTÁ VIGENTE EN EL MODELO»,
    y el RIPS de la factura trae una atención de urgencias.
  - Es el texto que se le dio a Yesid ese día para «Corregir a mano», con los datos de
    cada renglón:
    - Ley 100 de 1993, art. 168: la atención inicial de urgencias es obligatoria, «no
      requiere contrato ni orden previa» y la paga la EPS;
    - Decreto 780 de 2016, art. 2.5.3.2.2;
    - Decreto 780 de 2016, art. 2.5.3.6.1: sin acuerdo, el manual SOAT es obligatorio en
      la atención inicial de urgencias.
  - Los renglones iguales van juntos, con su suma.
  - Sale LISTO, sin llamar a la IA y sin costo.
- **Lo que no se puede saber del RIPS va en «Revise».** El código de la causa de la
  atención del RIPS no se pudo comprobar en una fuente oficial, y la Res. 2275 de 2023 la
  derogó la Res. 948 de 2026. Por eso el motor no decide si fue un accidente de tránsito.
  La nota dice de qué archivo salió la urgencia y pide confirmarlo en la epicrisis antes de
  radicar.
- **Sin la urgencia en el RIPS, escribe la IA**, con la objeción ya bien leída (el arreglo
  del freno de la «Glosa Calculada», en la rama de abajo).
- **MG-05 ampliada, por decisión de Yesid** (está en el registro, debajo de MG-05). Antes
  de tocar nada se le preguntó, porque su regla del 13-10 solo deja citar el art. 168
  cuando la entidad nombra la urgencia. Escogió «Ampliar MG-05». Ahora la urgencia del
  RIPS cuenta, con una sola regla para el prompt y para la red:
  - en una glosa AU, la IA recibe el art. 168 con su texto;
  - la red ya no lo quita del escrito.
- **El RIPS dice si hubo urgencias.** `FechasAtencion` trae la urgencia y su fecha.
  `tipo_atencion` sigue diciendo HOSPITALIZACION cuando hubo las dos.
- **Lo que la prueba del motor completo encontró y se arregló en el texto fijo:**
  - con «S.A.S», la red de las oraciones partidas borraba «.S ANOTA…»: ahora la entidad
    va por su nombre corto («SANITAS»);
  - «con fecha de atención 10/10/2026» lo marcaba la red clínica como dato sin respaldo;
  - «como consta en el RIPS radicado» lo frenaba el freno de soportes por falta de folio.
  - Las dos frases salieron del texto: de dónde salió la urgencia lo dice «Revise».

#### PENDIENTE
- **Probarlo en el PC con la HUS0000585496 real**, cuando estén fusionadas esta rama y la
  del freno, volviendo a analizar la factura:
  - comprobar que el RIPS trae la atención de urgencias;
  - contar cuántos escritos quedan NO LISTO.
- **La epicrisis:** la decisión de Yesid dice «el RIPS o la epicrisis». El motor solo lee
  el RIPS; leer la vía de ingreso en la epicrisis queda por hacer.
- **SO2103 (autorización en el RIPS):** el prompt de las SO no le ofrece el art. 168 a la
  IA, aunque el RIPS traiga la urgencia. Va con el pedido de Yesid de que las glosas de
  soportes lean los soportes.
- **Otras entidades:** solo se reconocen las tres validaciones de SANITAS que se vieron.
  Si otra entidad escribe «no contratado» con otras palabras, sigue la IA.

#### LO QUE SIGUE
- El pedido de Yesid del 16-12 sobre las glosas de soportes: buscar en los archivos lo que
  la entidad dice que falta y decir «no está en ningún archivo» cuando no se encuentre.
- E1 del plan del lote: pegar la lista de facturas del Excel en la Bandeja.

#### CHANGELOG
- `app/services/sin_contrato_por_urgencias.py` (nuevo):
  - `validacion_sin_contrato`, `le_toca`, `nombre_corto`;
  - `escrito`: devuelve `argumento`, `servicio`, `normas`, `tipo` y `correccion`, o None
    sin la urgencia del RIPS.
- `app/services/rips_fechas_atencion.py`: `FechasAtencion.urgencias` y
  `inicio_urgencias`; `_las_urgencias`.
- `app/services/glosa_service.py`:
  - `_escrito_sin_contrato`, llamado después del escrito de cobertura (G-60), en
    `_los_escritos_fijos_del_motor`;
  - el escrito fijo lleva su tipo y su nota (`CO_SIN_CONTRATO_URGENCIAS`: defender todo,
    sin suavizar el tono, con su servicio y sus normas);
  - `_rips_servicio` pasa a las etapas 9 y 10, al camino de la IA y a la limpieza de
    las citas;
  - `_neutralizar_art_168_fuera_de_contexto(…, urgencia_del_rips=)`.
- `app/services/glosa_ia_prompts.py`:
  - `el_art_168_viene_al_caso(…, urgencia_del_rips=)`;
  - `build_user_prompt(…, urgencia_del_rips=)`, que llega a `_el_pedido_la_entidad_y_los_conceptos`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-05 ampliada (16-12-2026).
- `tests/test_services/test_la_prestacion_no_contratada_por_urgencias.py` (nueva, 30
  pruebas): el escrito, cuándo no sale, que pase los frenos, el RIPS con urgencias, el
  motor completo sin llamar a la IA, y MG-05 ampliada en el prompt y en la red.
