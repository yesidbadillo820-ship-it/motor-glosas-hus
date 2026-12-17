### SANITAS: la observación pegada y el renglón con otro código (+ envío del GI-33-5785-2026) (17-12) (Claude Code)

**Lo que pasó en el PC (17-12-2026, de 4:00 a 4:45 p. m.):**
- Yesid pegó en el motor la respuesta de DGH de la HUS0000581265 con
  `tools\pegar_escritos_en_el_motor.py ... --aplicar`. Se guardaron los textos, pero 8 de
  los 9 grupos siguieron NO LISTO con «Responde a otra cosa». Pidió: «QUE SALGA LISTO».
- **Por qué no salía LISTO:**
  - en el CL0801 y en tres SO0801, SANITAS escribe la objeción con todas las palabras
    pegadas («seobjetatacdetorax…»). El freno la tomaba como una sola palabra de más de
    cien letras, y ningún escrito podía nombrarla. Ese era un error del motor;
  - en los CO2301, SANITAS objeta «prestación no se encuentra contratada» y «no está
    vigente en el modelo del prestador», y el texto de DGH habla del plan de beneficios.
    Ahí el freno tenía razón. Sin la urgencia en el RIPS, el texto fijo de urgencias del
    motor no aplica.
- **El envío.** Con el Excel original, el motor no lo llenaba por dos razones:
  - la toracostomía viene como SO2103 en SANITAS y como SO0801 en DGH y en el motor;
  - la HUS0000585496 trae cada servicio dos veces, una por validación de SANITAS, y en la
    Bandeja es un solo renglón por el doble del valor. El motor dijo «14 renglón(es) sin
    una respuesta segura».

  Para no esperar el arreglo, se le entregó a Yesid el 900006037.xlsx con los 56
  renglones ya contestados:
  - los 17 de la 581265, con la respuesta de DGH (no acepta $ 5.241.000);
  - los 39 de la 585496, con los 9 escritos del PDF del motor de esa factura. Se cuadró
    concepto por concepto contra el PDF: no acepta $ 18.992.698.

  Con «Enviar igual a SANITAS», el correo salió a las 4:32 p. m. a las tres direcciones de
  SANITAS, con HUS0000581265.pdf, HUS0000585496.pdf y el Excel. Se comprobó en la carpeta
  del GI que subió Yesid: el Excel que salió es idéntico al que se subió, y las dos
  facturas quedaron radicadas con el GI-33-5785-2026.
- **El GI.** El GI-33-5785-2026 ya se había usado el 30-11-2026 a las 2:36 p. m. en el correo
  a SANITAS de la HUS0000570465. Por eso la carpeta del GI trae también los soportes de esa
  factura. Se le avisó a Yesid, que respondió: «que salga con ese mismo». No se le puso al
  motor el aviso de GI repetido.
- **SALUD MIA (HUS0000586304 y HUS0000586319, AU0202, vencen el 17-12):** las dos estaban NO
  LISTO, con citas que el motor no encuentra en sus fuentes (Res. 2335 de 2023 y una
  cláusula del contrato) y con el contrato afirmado sin la fecha del servicio. Se le
  entregaron dos escritos para `pegar_escritos_en_el_motor.py`. Contestan la autorización
  anulada con la cláusula novena, parágrafo cuarto, y el mayor valor con la cláusula octava
  (condicionada, sin la fecha del servicio). Las cláusulas salen de
  `data/clausulas_contrato_base.json`, dichas con sus palabras y sin comillas. Las cuatro
  pruebas del freno pasaron aquí. Falta la salida del PC.
- **Lo que no cuadra en el PC:** el servidor de soportes contesta «Expiró la contraseña para
  esta cuenta», y el de facturación electrónica `\\172.16.32.83\factura_electronica_net22`
  dice que el usuario o la clave no son correctos. Sin eso, el análisis no lee la historia
  ni el RIPS.

**Lo que se arregló en el motor (en el PR #1561):**
- **La observación pegada.** El freno «Responde a otra cosa» ya no parte en palabras la
  observación que viene sin espacios. Mira cuáles palabras propias del escrito están
  dentro de ella: de cinco letras o más, sin las de relleno ni las de la causal y el
  servicio. Con tres basta, o con dos si la observación es corta. El aviso dice cuáles
  nombró y cuántas faltan, y la IA recibe que la observación viene pegada.

  Con la respuesta de DGH de la 581265, el CL sigue NO LISTO con 2 de 3 (TORACOSTOMIA y
  CERRADA). Los SO siguen NO LISTO porque solo dicen que hay soporte, y SANITAS objeta que
  la imagen no la interpretó el médico tratante.
- **El renglón con otro código.** Para SANITAS, si la Bandeja no tiene ningún renglón con
  el código del Excel, se busca el del mismo servicio y el mismo valor. Si hay uno solo,
  va con su respuesta y «Revisar qué va» lo avisa. Si hay dos, no se escoge. Salud Total
  sigue igual.
- **La factura del Excel que está en la Bandeja sale con su PDF**, aunque el Excel ya
  traiga contestados sus renglones, como salieron las dos el 17-12. El #1561 la dejaba
  por fuera del correo.

#### PENDIENTE
- **La HUS0000585496 con el Excel original.** El motor no supo a qué renglón de la Bandeja
  iba cada uno de 14 renglones del Excel. SANITAS trae cada servicio dos veces, por las dos
  validaciones, y en la Bandeja es uno solo por el doble del valor. Hay que ver con
  «🔎 Revisar qué va» (con el Excel original) qué dice cada renglón, antes de arreglar el
  cruce. Hoy no se arregla a ciegas.
- Que Sistemas renueve la clave de la cuenta del servidor de soportes y la del servidor de
  facturación electrónica.
- SALUD MIA: la salida de `pegar_escritos_en_el_motor.py` de las dos y el envío por correo.

#### LO QUE SIGUE
- El cruce de la 585496: con lo que diga «Revisar qué va», cruzar el renglón del Excel con
  el de la Bandeja por el servicio cuando la Bandeja trae la suma de dos validaciones.

#### CHANGELOG
- `app/services/lo_que_pide_la_entidad.py`: `_pegada`, `_por_observacion_pegada` y
  `_las_del_escrito_en_la_pegada`. `claves_que_nombra`, `el_escrito_contesta` y
  `por_que_no_contesta` atienden la observación pegada, y `_lo_que_le_preguntaron` se lo
  dice a la IA.
- `app/services/salud_total_desde_la_bandeja.py`: `Registro.nota`,
  `_el_del_mismo_servicio_y_valor` y `responder(..., por_el_servicio=False)`.
- `app/services/sanitas_desde_la_bandeja.py`: `armar` cruza con `por_el_servicio=True` y
  pone la nota en `avisos`. `facturas_del_excel` vuelve a ser la de antes, sin
  `por_contestar`.
- `app/services/envio_de_la_respuesta.py`: `_con_las_otras_del_excel` agrega la factura de
  la Bandeja aunque el Excel ya la traiga contestada.
- Pruebas nuevas:
  - `tests/test_services/test_la_observacion_pegada_de_sanitas.py` (10);
  - `tests/test_services/test_sanitas_el_renglon_con_otro_codigo.py` (7).

  En `test_sanitas_dos_facturas_en_un_excel.py`, la factura de la Bandeja sale con su PDF.
- `docs/DECISIONES_DEL_AUDITOR.md` (PN-99, «lo propuso Claude») y
  `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (SANITAS).
