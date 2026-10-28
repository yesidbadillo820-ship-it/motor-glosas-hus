### Plantillas de soportes: cada causal con su documento y sin normas derogadas (28-10)

**De dónde salió.** Yesid probó «Analizar glosa» con tres glosas de soportes del Dispensario (GL-6847 a GL-6849). Las facturas fueron la HUS0000568218 y la HUS0000568235, con textos que armó Claude a partir del lote del 26-10. Lo de MP-13 salió bien: el soporte quedó nombrado con el mismo archivo y la misma página que el bot (DQX página 3, PDX página 10, DQX página 3), y en el tercero el freno dejó NO LISTO la ubicación que inventó la IA, sin tocar el texto. Pero los tres escritos quedaron NO LISTO por el resto:

1. **Copiaban de la base del PC la SO-G01 y la SO-G02 viejas.** Citaban la Res. 3047 de 2008, la 4331 de 2012 y la 2275 de 2023, ya derogadas para una atención del 10-09-2026, y el revisor de citas las frenaba con razón. La corrección que se hace al arrancar solo alcanza las filas con el título exacto y sin la norma vigente. Claude comprobó además que la SO-G01, la SO-G02 y la SO-G04 del propio repositorio todavía nombran la 3047, y el revisor también las frena.
2. **A toda glosa de soportes le llegaba primero la SO-G01** («historia clínica integral»), porque el banco se sirve por usos. Le llegaba también a la fluoroscopia (SO0801) y a la osteotomía (SO5801). El recuadro decía que la SO0801 «exige la historia clínica y la epicrisis», y a la IA se le mandaba nombrar la HEV y la EPI.

Yesid, 28-10-2026: «dale, arregla el 1 y el 2». Está anotado en DECISIONES, MG-14.

**Lo que cambió:**
- **No se le sirve a la IA ninguna plantilla ni ejemplo que el revisor de citas frenaría** por citar una norma ya derogada el primer día del servicio. Vale para el banco, las plantillas aprendidas y los escritos viejos. Sin la fecha, como antes.
- **Cada plantilla de soportes se sirve solo si la glosa habla de su documento:**
  - apoyo diagnóstico: la SO-G08;
  - lo quirúrgico: la SO-G04;
  - medicamentos: la SO-G07;
  - historia clínica: la SO-G01 y la SO-G10.

  Si ninguna aplica, la IA escribe con las reglas de soportes del prompt.
- **Lo que exige cada causal es el documento que ella nombra.** Se usan los nombres del Anexo Técnico 2 de la Res. 2284/2023, y después va la historia clínica: SO06, SO07, SO08, SO37, SO39, SO40, SO41 y SO58. La SO34 (epicrisis) se queda con la regla de la familia, que ya pide la epicrisis y lee la historia cuando falta. Lo dicen el recuadro, la orden a la IA de nombrar el soporte y el orden en que el auditor forense lee los PDF.
- **El índice de soportes reconoce el DQX y el RAN**, que antes salían «otro», y corrige solo el índice que ya estaba guardado en el PC.

**Con las tres glosas de Yesid (base de prueba con el banco del repositorio, atención del 10-09-2026):**
- la SO0801 recibe la SO-G08;
- la SO0701 recibe la SO-G07;
- la SO5801 no recibe ninguna, porque la SO-G04 cita la 3047; con una atención de 2025, sí la recibe.

#### PENDIENTE
- **P-138 (para Yesid):** la SO-G01 dice que el soporte está «en folio o sección distinta a la revisada» y cita la sentencia «CSJ SC-1990 de 2024», que el motor no puede comprobar. La misma sentencia es el fundamento de la SO-G09. ¿Se quitan o se dejan? Mientras tanto, solo se sirven cuando la glosa habla de lo suyo.
- **P-139:** la tabla de soportes del papel llama al PDE «Soporte de estancia». El Anexo Técnico 2 lo llama «Evidencia del envío del trámite respectivo». Visto, sin tocar.
- **Visto, sin tocar:** la SO-G04, la SO-G07, la SO-G08 y la SO-G10 afirman lo que dicen los documentos («ESTÁ SUSCRITA POR EL CIRUJANO… CONTIENE TÉCNICA OPERATORIA», «LOS MEDICAMENTOS FACTURADOS COINCIDEN EXACTAMENTE», «REPOSAN EN EL SISTEMA»). Con soportes en Y: se sirven igual. Es texto del banco que aprobó Yesid: va con P-138.

#### LO QUE SIGUE
- Fusionar. Después, que Yesid vuelva a analizar las mismas glosas, HUS0000568218 (objeciones 5 y 19) y HUS0000568235 (objeción 1), y mire que el escrito ya no cite la 3047, la 4331 ni la 2275, y que no hable de la historia clínica en la fluoroscopia.
- Volver a correr `tools\PROBAR_IA_NUEVA.cmd` y calificar igual que la batería del 28-10 (73 de 100), para medir.

#### CHANGELOG
- `app/services/few_shot_gold.py`:
  - `obtener_ejemplos_gold(…, primer_dia_del_servicio=)`;
  - `_cita_una_norma_derogada`, que usa `citation_verifier.verificar_citas`;
  - las SO-G01 a SO-G10 en `_LA_PLANTILLA_APLICA_SI`.
- `app/services/glosa_service.py`:
  - le pasa `_primera_del_rips` a la escogencia;
  - nombres de los documentos nuevos en `_falta_el_soporte_de_la_causal` y en la tabla de soportes (`descripcion_quirurgica`, `registro_anestesia`).
- `app/services/catalogo_glosas.py`: SO06, SO07, SO08, SO37, SO39, SO40, SO41 y SO58 en `SOPORTE_QUE_PIDE_LA_CAUSAL`.
- `app/services/soportes_autodiscovery_service.py`: DQX y RAN en `TIPOS_SOPORTE`, y la reclasificación de lo guardado como «otro» al cargar el índice.
- Nombres de `pdx`, `otros_procedimientos` y `comprobante_recibido_cobro` en `app/api/routers/analizar.py` y `app/services/anexos_soportes.py`.
- Prueba nueva: `tests/test_services/test_las_plantillas_de_soportes_por_causal.py`, con 20 casos. Con el código de antes fallan 18; las 2 que pasan son de control.
- Dos pruebas de guarda que vigilaban la regla vieja («a toda SO, las tres más usadas») pasan a vigilar la de MG-14: `test_bateria_9c39ebc3_bancota.py` (y una nueva, `test_las_de_soportes_van_con_su_documento`) y `test_las_plantillas_que_afirman_soportes.py` (`test_con_soportes_va_la_de_su_documento`).
- El primer VERIFICAR salió ROJO (16 fallas): a la SO3401 se le había quitado la historia clínica de respaldo, y las pruebas de lectura de soportes vigilan que se lea cuando falta la epicrisis. Se dejó como estaba.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-14, P-138 y P-139 (eran P-131 y P-132; el arreglo del dictamen del mismo día ya usaba esos números).
