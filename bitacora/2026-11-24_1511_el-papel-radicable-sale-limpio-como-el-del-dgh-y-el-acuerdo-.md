### El papel que se radica sale limpio, como el del DGH, y el Acuerdo 03 de 2018 leído (24-11) (Claude Code)

**PROTEGER (HUS0000574344) ya sale del motor.** Yesid fusionó el #1272, corrió el
autodespliegue y volvió a analizar.
- El primer PDF (14:37) todavía era de la IA. El análisis corrió antes de que el
  motor se reiniciara: el registro del autodespliegue dice «deploy aplicado» a las
  14:38.
- El segundo (14:53) trae el escrito del motor: «Texto fijo del área, sin IA», con
  las cifras, sin el «18300» y sin el contrato.

**El papel limpio.** Con ese PDF en la mano, y como modelo el trámite de objeción
que saca el DGH (HUS550157), Yesid: «cosas que no pueden salir porque debe salir
un texto limpio tipo como el que saca DGH pero mas optimizado mejor preparado
visualemente».

Del papel que se radica (el PDF de cada concepto y el consolidado) se fue:
- la nota del gestor, «Texto fijo del área, sin IA. Verificar antes de radicar
  ante la EPS»;
- en el pie, «Generado por IA GLOSAS SINAC SC — verificar antes de radicar» y
  «Glosa interna #… Documento generado el… hora Colombia»;
- en la portada del consolidado, «Generado por IA… verificar y firmar antes de
  radicar»;
- la columna «Marco legal» de cada soporte, con las condiciones que se anota el
  motor («… si el servicio es anterior al 01-04-2026, cuando la derogó la Res.
  2335/2023»);
- las etiquetas de la pantalla («PROTEGER EPS S.A.S.», «TA TARIFA») y el título
  «ARGUMENTACIÓN JURÍDICA», sueltos encima del escrito;
- la tabla del código, el valor y la respuesta, que repetía la ficha, y el zip
  con el nombre dos veces.

Lo que lleva ahora, de arriba abajo:
- la ficha: entidad, factura, paciente, radicado y consecutivo (GL-…);
- el detalle como el del DGH: concepto de la objeción (con su descripción del
  catálogo), concepto de la respuesta, servicio, valor objetado y valor
  aceptado. Con varias causales lleva un renglón de total;
- la respuesta del hospital, entera;
- contrato y tarifa;
- el fundamento normativo, numerado;
- la relación de soportes, con el nombre de cada documento;
- la firma y los correos.

En pantalla todo lo de antes se sigue viendo: es para el gestor.

La regla del 21-09 («siempre y cuando el documento resultante contenga
absolutamente todos los campos, normativas y requisitos legales obligatorios»)
se cumple:
- la relación de soportes y el fundamento normativo siguen en el papel;
- lo que salió, el marco legal de cada soporte, no es un requisito para radicar,
  y es justo lo que Yesid marcó.

**El Acuerdo 03 de 2018 y la Resolución 450 de 2024, leídos.** Yesid: «rspecto a ese
acuerdo es de hace 6 años casi verificar si hay uno nuevo». Subió el acuerdo
escaneado (5 páginas) y la 450 (3 páginas, dos copias iguales).
- El parágrafo primero del art. 1 dice: «Los servicios de la Unidad de Quemados
  serán facturados a la tarifa establecida en el Decreto 2423 de 1996 (SOAT)…
  vigente, más el 15%».
- **El ajuste anual con el salario mínimo es el art. 4 del propio acuerdo.** El
  escrito se lo atribuía a la «Resolución 159 de 2018». Según el parágrafo 1 de la
  450, la 159 es el listado de las tarifas institucionales (Anexo 01).
- El art. 3 dice que en la atención inicial de urgencias no rige el +15 %, sino
  el SOAT vigente. Es lo mismo que dice el escrito.
- El considerando 5 transcribe el art. 1 del Decreto 887 de 2001: el SOAT es
  obligatorio en tránsito, catástrofes y atención inicial de urgencias; «en las
  demás prestaciones de servicios de salud sólo se utilizarán como tarifas de
  referencia».
- La Resolución 450 del 14-11-2024 no toca la Unidad de Quemados. Crea el 129A02 y
  el 130A02 (habitación múltiple) a 8,40 salarios diarios ($ 364.000 en 2024).
  - Cita el Acuerdo 03 de 2018 como el acuerdo vigente.
  - Su art. 4 repite el ajuste anual con el salario mínimo.
- El escrito ahora cita el art. 4 del acuerdo, el art. 4 de la 450 y el Decreto
  887. Escribe «ACUERDO 03» y no «ACUERDO No. 03», que en mayúsculas se leía «NO.».

**Lo que todavía puede cambiar la defensa: la Resolución 054 de 2026, que «unifica
las tarifas institucionales».**
- En el catálogo de 2026 del motor (Res. 054, 124 y 283), el 129A02 vale
  $ 438.400. Es 36,20 UVB × $ 12.110, no los 8,40 salarios mínimos de la 450
  ($ 490.300 en 2026). Puede que en 2026 el HUS haya pasado sus tarifas a UVB.
- Si es así, la tarifa de quemados de 2026 sería el SOAT en UVB más el 15 %, unos
  $ 1.398.700 el día, menos de los $ 1.553.800 que se facturaron. La propuesta del
  HUS a la Policía usa esa misma lectura ($ 1.399.090).
- Yesid copió la 054 (33 MB), la 124 y la 283 a sus Documentos. Falta que suba los
  recortes. No se radica PROTEGER sin leer la 054.

**Comprobado:**
- `test_el_papel_sale_limpio_como_el_del_dgh.py` (nueva): pasan sus 40 pruebas.
- La prueba en contra: con cada limpieza apagada, fallan sus pruebas.
  - sin quitar la nota, 2;
  - sin quitar las etiquetas, 1;
  - sin limpiar las filas de soportes, 7.
- Cinco pruebas que fijaban los avisos del pie cambian a propósito, con la frase de
  Yesid:
  - `test_dictamen_pdf_radicable`;
  - `test_un_solo_generador_de_documento`, que además pierde el «948/2026» del marco
    legal;
  - `test_el_consolidado_dice_lo_que_falta`;
  - `test_el_pdf_radicable_no_lleva_los_avisos_internos`;
  - `test_la_entidad_ya_paga_el_soat_pleno`.
- Las 1.352 pruebas que tocan el papel, el texto para la entidad, el DGH y el SOAT
  pleno pasan.

#### PENDIENTE
- **La Resolución 054 de 2026:** leerla antes de radicar PROTEGER. Si pasó las
  tarifas a UVB, la defensa del 100 % choca con el acto del propio hospital, y eso
  se le dice a Yesid antes de radicar.
- La norma de cada soporte. Si Yesid la quiere en el papel, va corta, sin las
  condiciones.
- «Copiar texto» todavía lleva la relación de soportes con el marco legal. Para las
  observaciones de GENESIS se pega solo la respuesta.

#### LO QUE SIGUE
- Yesid sube los recortes de la 054, la 124 y la 283 de 2026.
- Con la 054 leída: fusionar, autodespliegue y volver a analizar PROTEGER. Después,
  PDF limpio, GI del gestor, carpeta con la copia del acuerdo, GENESIS con $ 0,
  «Ya la radiqué» y DGH.

#### CHANGELOG
- `app/services/dictamen_pdf.py`:
  - `_contenido_del_papel()` y `_filas_del_detalle()`;
  - la ficha, el detalle como el del DGH, los datos del servicio, el fundamento y
    los soportes;
  - el pie y la portada, sin los avisos del gestor.
- `app/services/soat_pleno_reconocido.py`: el escrito, la regla y
  `NORMAS_DE_QUEMADOS` citan el art. 4 del acuerdo, el art. 4 de la Res. 450 de
  2024 y el Decreto 887; «ACUERDO 03» sin «No.».
- Pruebas: `test_el_papel_sale_limpio_como_el_del_dgh.py` (nueva) y las cinco que
  cambian a propósito.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-57.
