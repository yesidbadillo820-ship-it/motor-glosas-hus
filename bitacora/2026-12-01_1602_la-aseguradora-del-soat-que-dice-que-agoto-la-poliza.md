### La aseguradora del SOAT que dice que ya agotó la póliza: el escrito lo arma el motor (01-12)

**Qué pasó.** Yesid tenía tres facturas que vencían hoy, del libro del 17-11
(`GLOSAS_Y_DEVOLUCIONES_17_NOVIEMBRE.xlsx`):

| Factura | Entidad | Glosado | Cómo se radica |
|---|---|---|---|
| HUS0000573099 | POSITIVA (ARL) | $ 66.792.617 | portal positivacuida, soportes cifrados con el programa de POSITIVA (ficha de Cartera) |
| HUS0000570942 | SEGUROS DEL ESTADO S.A SOAT UVB | $ 12.654.362 | portal SIS: el Excel de la plataforma con la respuesta, más los soportes |
| HUS0000568991 | DISPENSARIO MÉDICO BUCARAMANGA | $ 1.700 | SIMED, con el robot desde «Radicar respuestas a glosas» |

El papel de SEGUROS DEL ESTADO salió mal. La glosa es una sola (CO4601 en los 136
renglones): la aseguradora dice que ya les pagó a otras instituciones todo el valor
asegurado de la póliza ($ 13.103.611 para 2025) y por eso no paga. El escrito:
- defendía que el servicio está en el plan de beneficios con cargo a la UPC (Res. 2718 de
  2024, Ley 1751). Eso es para una EPS: el SOAT no se paga con la UPC;
- le ofrecía a la aseguradora «el certificado de agotamiento», que es de ella misma;
- traía un párrafo de la barra de carbono del Anexo 9 a $ 422.600, como si la entidad
  objetara un precio (y en la factura esa barra va por $ 274.600);
- cerraba pidiéndole «el tope que considera no agotado» y recordándole que, agotado el
  tope, paga la ADRES. Eso es justo lo que ella dice.

Además, la pantalla de Analizar decía «Valor objetado: $ 5.000.000» (el PDF sí traía los
$ 12.654.362) y le pedía al gestor cambiar el código 13170 por un CUPS.

Para radicarlo hoy, Claude le dio a Yesid dos escritos para «✍ Corregir a mano»:
- el A, si en SIS la objeción no trae la lista de pagos;
- el B, si la trae.

Los dos se pasaron por los mismos frenos del motor y salieron LISTO. Después Yesid pidió
arreglar el motor: «Haz esta tarea aquí: “Corregir la respuesta a la glosa de agotamiento
SOAT”».

**Las causas, una por una.**
- La regla de la CO4601 (02-09, el Caso 6 de COOSALUD) está hecha para una EPS que glosa
  porque el hospital no agotó el SOAT. No distinguía cuando la glosa la pone la propia
  aseguradora diciendo que sí lo agotó.
- «VALOR asegurado» contaba como «la glosa discute el precio», y eso pegaba el párrafo de
  osteosíntesis del Anexo 9.
- El lector del valor objetado leía los «multiplicadores» («$ 850 millones») antes que el
  rótulo «Valor objetado». La «PENICILINA G SODICA AMP X 5 MILLONES U.I.» de la lista de
  servicios salía como $ 5.000.000.
- En el grupo de «⚡ Analizar todos» no hay un solo renglón, y el motor solo perdonaba el
  código SOAT del renglón. El 13170 (osteosíntesis de clavícula, manual SOAT) salía con
  «cámbielo».

**Qué se hizo (lo propuso Claude; quedó como MG-36).**
- **Caso P.** Cuando el pagador es la aseguradora del SOAT y la glosa dice que la póliza se
  agotó, el escrito lo arma el motor, sin la IA, como el caso del tope no agotado (M). Se
  reconoce con dos datos:
  - el pagador es una compañía de seguros (la regla de MG-30) cuyo nombre o plan dice
    SOAT;
  - la glosa habla del agotamiento del valor asegurado o de la cobertura, sin negarlo
    justo antes. «NO ACREDITA EL AGOTAMIENTO» es el reclamo de una EPS, al revés.

  El escrito cuenta lo que dice la aseguradora, con su cifra si la trae, y cita el Decreto
  780 de 2016. Le pide la relación detallada de los pagos (institución, fecha, valor y
  número de reclamación) y el certificado, pide el levantamiento y, si persiste la
  diferencia, la mesa. Va con RE9901 y la acción REVISAR. El recuadro «LO DECIDE EL
  AUDITOR» sale en pantalla y no en el papel. Dice qué mirar en el portal y que, si el
  agotamiento es cierto, lo que falta ya no lo paga la aseguradora sino quien sigue en el
  orden del Decreto 780 (la ADRES y después la EPS). Desde el motor no se acepta nada
  (MG-25).
- **La ratificada** de esa aseguradora sigue por la IA (DS-13). Allí:
  - el prompt le dice a la IA que es la aseguradora y le prohíbe el plan de beneficios, la
    UPC, ofrecer el certificado y pedir el tope no agotado;
  - el párrafo que agrega el motor es el del Caso P;
  - la búsqueda de soportes (MP-13) ya no le dicta a la IA «EL HOSPITAL PONE A DISPOSICIÓN
    DE LA ENTIDAD EL CERTIFICADO DE AGOTAMIENTO DEL SOAT» (MG-02). De ahí salió esa frase
    en el papel de hoy. Si el certificado sí está en los PDF radicados, se nombra igual.
- «Valor asegurado» ya no es discutir el precio.
- Las unidades internacionales de un medicamento («5 MILLONES U.I.») ya no son plata.
- En el grupo, el código del manual SOAT de cualquiera de sus renglones ya no lleva el
  «cámbielo». Sigue sin llamarse CUPS.

**Pruebas.** 25 nuevas en
`tests/test_services/test_la_aseguradora_del_soat_dice_que_agoto_la_poliza.py`, con el
caso real como prueba sintética:
- incluyen el motor completo sin la IA, en la primera respuesta y en la ratificada;
- de las 22 primeras, con el código de antes fallan 19. Las otras 3 cuidan que lo que
  estaba bien no cambie: los «$ 850 millones», el aviso de un código que no es del manual
  SOAT y el párrafo de la EPS;
- la del certificado en la ratificada falla si se quita el arreglo;
- pasan las 3.089 pruebas que ya existían de estas piezas.

#### PENDIENTE

- **SEGUROS DEL ESTADO (HUS0000570942):** radicarlo hoy en SIS con el escrito A o B,
  pegado con «✍ Corregir a mano» y el fundamento normativo «DECRETO 780 DE 2016». Grabar en
  el juego dorado el PDF que se radique.
- **Dispensario (HUS0000568991):** revisar el escrito, que el motor calificó el 17-11,
  antes de los arreglos del contrato vencido, y radicarlo con el robot de SIMED.
- **POSITIVA (HUS0000573099):** «⚡ Analizar todos» corría desde las 3:20 p. m. (330
  renglones, 163 análisis). Al terminar: el «PDF radicable», revisar los más grandes
  (TA0101 de $ 33,7 millones, TA2901 de $ 20,8 millones) y radicar en el portal con el
  cifrador.
- La Bandeja decía que la de POSITIVA vence en «2 DÍAS» y el asistente de Analizar «Vence
  en 10 días», cuando la hoja de Cartera dice hoy.

#### LO QUE SIGUE

- Que Yesid confirme MG-36. El texto y el recuadro los propuso Claude.
- Revisar por qué la Bandeja y Analizar cuentan plazos distintos para POSITIVA.

#### CHANGELOG

- `app/services/reglas_casos_fno.py`:
  - Caso P: `es_la_aseguradora_del_soat`, `la_aseguradora_del_soat_dice_que_lo_agoto`,
    `peticion_a_la_aseguradora_del_soat`, `texto_soat_agotado_por_verificar` y
    `aviso_soat_agotado`;
  - el tipo `SOAT_AGOTADO_POR_VERIFICAR` en `TIPOS_POR_VERIFICAR` y en
    `dictamen_forzado_por_contradiccion`.
- `app/services/glosa_service.py`:
  - el tipo nuevo en `_mapa_accion` (REVISAR);
  - `_parrafo_cobertura_soat(…, agotado_por_la_aseguradora=)` y su llamada en el análisis;
  - `_RE_DISCUTE_EL_PRECIO` sin «VALOR ASEGURADO»;
  - `_extraer_valor` sin las unidades internacionales;
  - `_neutralizar_cups_sin_respaldo(…, codigos_de_la_glosa=)`, con los servicios del grupo
    (`factura_de_compra.renglones_del_grupo`).
- `app/services/glosa_ia_prompts.py`: el bloque del prompt para la aseguradora del SOAT.
- `app/services/ubicacion_soportes.py`: `sin_ofrecer`; en `glosa_service`, la búsqueda de
  soportes de la ratificada no ofrece el certificado de agotamiento a la aseguradora.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-36.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el recuadro nuevo en la lista de «… LO DECIDE EL
  AUDITOR».
- `tests/test_services/test_la_aseguradora_del_soat_dice_que_agoto_la_poliza.py`: nuevo.
