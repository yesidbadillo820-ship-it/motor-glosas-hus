### Las preguntas abiertas del motor, delegadas por Yesid: P-125 a P-139 (28-10)

**El pedido.** Yesid, 28-10-2026: «despues de ya 1030 PR ya creo que estas preguntas las tienes muy claras y ya sabes que debes actuar, corregir, anexar y demas». Se refería a P-125 a P-139 y al choque de MG-01 con MG-03. Claude escogió en cada una la opción que no inventa nada y no deja pasar lo que la entidad pueda usar en contra. Está anotado en DECISIONES, MG-16, y cada pregunta quedó marcada «Resuelta el 28-10-2026». Se hizo directo, sin revisiones de muchos agentes.

**Lo que cambió en el motor:**
- **P-132 y P-53, la carga de la prueba.** El escrito que le atribuye a la Res. 2284 algo que su texto no dice sigue quedando NO LISTO. Para que el motor no lo enseñe, la frase que le da a la IA ya no dice «la carga de la EPS de especificar y probar su objeción (Res. 2284/2023 Anexo Técnico 1)»: el Anexo Técnico 1 es la lista de soportes y la 2284 no habla de probar. Ahora dice «el deber de la EPS de especificar su objeción con una causal del Manual Único de Glosas (Res. 2284/2023)». Con el documento ya precisado, no queda carga: solo se ofrece el documento. Estaba en dos sitios del prompt; se corrigieron los dos.
- **P-133, el aviso del valor bajo.** Ya no sale en las glosas de tarifa (TA), donde lo objetado suele ser la diferencia.
- **P-134, los errores formales.** El texto fijo de Salud Total (FACTURACIÓN) y la respuesta sugerida del conciliador ya no dicen «los errores formales son subsanables y no constituyen causal de glosa»: ninguna norma lo dice.
- **P-135, el recuadro sin fecha.** Sin ninguna fecha del servicio, el recuadro dice «NO DETERMINADO» también con el contrato de hoy vigente, aunque la IA haya escrito el contrato y su tarifa.
- **P-137, el corrector de erratas.** Salieron las dos correcciones que escogían la palabra: «DISCUERNE», que podía ser «DISPONE» o «DISCIERNE», y «SUJETIVA AL…», que podía ser «SUJETA» o «SUBJETIVA».
- **P-138, la SO-G01 y la SO-G09:**
  - de la SO-G01 del banco se quitaron la frase «… EN FOLIO/SECCIÓN DISTINTA A LA REVISADA» y la sentencia «CSJ — SC-1990 DE 2024»;
  - ningún ejemplo que las traiga se le sirve a la IA, venga de donde venga, así que la SO-G09 (que se funda en esa sentencia) no sale;
  - al arrancar, la SO-G01 vieja de la base del PC se cambia por la del archivo.
- **P-139, el PDE.** En la tabla del papel se llama «Evidencia del envío del trámite respectivo», como en el Anexo Técnico 2 de la Res. 2284.
- **P-128, la ubicación sin buscar en Y:.** En una glosa que no busca en Y: (una CL de estancia), la frase con la forma de P-117 («… OBRA EN EL ARCHIVO X.PDF, PÁGINA n») deja el escrito NO LISTO sin tocarle el texto. El aviso dice que en esa glosa el motor no busca en Y: y no la comprobó. Un folio suelto («FOLIO 25 DE LA HISTORIA») no cuenta.

**Lo que quedó como estaba, ya decidido:**
- **P-125, P-126, P-127 y P-130:** qué y cuánto se lee de Y:.
- **P-129:** el folio que da la evidencia forense del propio motor vale sin frenarse.
- **P-131:** MG-12 vale también con el contrato vigente sin fecha.
- **P-136:** lo que cuenta como condicional en el cobro doble.
- **MG-01 contra MG-03:**
  - en el cobro doble y en las cantidades, decir que la EPS no lo probó es negarlo;
  - en lo demás rige MG-03.

**El primer VERIFICAR salió ROJO, con 5 fallas.** Eran pruebas que vigilaban lo de antes: «la carga de la EPS de probar su objeción» (P-132) y la guarda del recuadro sin fecha (P-135). Se pusieron al día con lo decidido.

**Yesid contestó después las dos que quedaban (28-10-2026):**
- **P-45**, «¿la fecha de radicación vale como fecha del servicio?»: «no».
- **P-140**, «¿se corrige con el texto oficial la cita del art. 8 de la Ley 1751 en la plantilla CO-G05?»: «si es necesario claro».

Quedaron anotadas en DECISIONES. No alcanzaron a aplicarse: Yesid pidió parar al llegar al 70 % del consumo semanal.

#### PENDIENTE
- **Aplicar P-45.** Se empezó en una copia aparte, sin subir nada. El cambio es corto:
  1. en `glosa_service._fecha_del_servicio`, el RIPS va primero y la radicación o la recepción solo cuando no hay RIPS;
  2. en `analizar`, `_fecha_servicio_cierta = _fecha_servicio if _rips_servicio is not None else None`, que se pasa como segundo dato a las dos llamadas de `con_la_fecha_que_falta` (la del segundo intento y la del recuadro);
  3. la nota de «Revisado» dice «La fecha del servicio la tomé del RIPS del expediente: …», y no «no venía en el formulario».

  Con eso fallan 20 pruebas que usan la radicación como «con la fecha». Hay que pasarlas al RIPS de mentira (`SimpleNamespace(fecha_ingreso=datetime(...), primera_fecha=...)` en `gs._fechas_del_rips`), revisando una por una que no se esconda un error. Son: `test_multi_codigo.py`, `test_revision_j_soat_pct.py`, `test_sin_fecha_no_se_afirma_el_contrato*.py`, `test_la_cuenta_soat_con_la_tabla_oficial.py`, `test_bateria_b5dd_citas.py`, `test_la_fecha_del_servicio_sale_del_rips.py`, `test_plantilla_uvb_y_aviso_anexos.py`, `test_prueba_a_mano_28_10_afirmar_sin_prueba.py` y `test_la_prueba_a_mano_del_28_10_papel_y_textos.py`.

  Ojo: en el PC, sin el RIPS del expediente, van a subir los NO LISTO de las glosas de contrato y de tarifa. Es lo que Yesid decidió, pero hay que decírselo.
- **Aplicar P-140:**
  - la cita de la CO-G05 en `data/plantillas_hus_base.json`, con el texto oficial que ya está copiado en DECISIONES;
  - la corrección en sitio de la CO-G05 vieja en `app/main.py`;
  - después, el art. 8 al corpus (`normativa_completa.py`, «LEY 1751 DE 2015»), comprobando que no frene la paráfrasis «prohíbe fragmentar la atención».

#### LO QUE SIGUE
- Fusionar y volver a analizar en el PC una glosa de Salud Total por facturación, una SO del Dispensario y la glosa de tarifa del caso 2 de la prueba a mano (para ver que ya no sale el aviso del valor bajo).

#### CHANGELOG
- `app/services/glosa_ia_prompts.py`: `_FALLBACK_CON_LA_CARGA`, la rama con el documento precisado y la regla 2 del aviso de expediente vacío.
- `app/api/routers/analizar.py`: el aviso del valor bajo, sin las TA.
- `app/services/salud_total_service.py` (FACTURACION) y `app/services/conciliador_ia.py` (la respuesta sugerida de FA).
- `app/services/glosa_service.py`:
  - la casilla sin fecha (P-135);
  - el nombre del PDE (P-139);
  - el freno de ubicaciones en una glosa que no busca en Y: (P-128).
- `app/services/ubicacion_soportes.py`: `ubicaciones_sin_buscar` y `aviso_de_ubicaciones(…, sin_buscar=)`.
- `app/services/palabras_mal_escritas.py`: fuera DISCUERNE y SUJETIVA.
- P-138:
  - `app/services/few_shot_gold.py`: `FRASES_RETIRADAS_DEL_BANCO`;
  - `app/main.py`: la corrección en sitio de la SO-G01;
  - `data/plantillas_hus_base.json`: la SO-G01 sin la frase ni la sentencia.
- Pruebas:
  - nueva: `tests/test_services/test_lo_que_delego_yesid_28_10.py`, con 11 casos;
  - en `test_la_prueba_a_mano_del_28_10_papel_y_textos.py`, una más (P-135);
  - puestas al día con lo decidido: `test_bateria_9c39ebc3_prompt_datos.py`, `test_bateria_9c39ebc3_regla.py`, `test_lo_que_mostraron_los_verificadores_28_10.py` y `test_preview_avisa_el_valor_bajo.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-16, y P-53 y P-125 a P-139 marcadas resueltas.
