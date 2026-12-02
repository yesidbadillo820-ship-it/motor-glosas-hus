### Fase 2, segunda parte: el mapa de defensa de CO, CL y FA (02-12)

**El pedido.** Yesid subió de vuelta el documento de la primera parte y dijo: «dale, sigue
con CO, CL y FA». El documento era igual al que saca la herramienta, así que en el PC
funciona.

**La plata.** Sale de la misma medición del 30-09:

| Familia | Conceptos | Valor |
|---|---|---|
| CO cobertura | 520 | $40.903.920 |
| CL pertinencia clínica | 31 | $22.264.675 |
| FA facturación | 84 | $19.607.695 |

Son el 10 % de la plata con código. Con TA, SO y AU, las seis familias suman toda la plata
con código ($821.362.965), y una prueba lo comprueba.

**Qué se hizo.**

- Los tres mapas, con las mismas piezas de la primera parte, en
  `app/services/mapa_de_defensa.py`. Traen 36 citas literales más (75 en total) y 33
  hallazgos más (60 en total).
- El documento para validar ahora sale con las familias que se pidan, y solo con sus
  preguntas. El de CO, CL y FA tiene 30 hojas.

**Lo que encontró en el motor.** Va a Jurídica en la P-290:

- **Accidentes de tránsito (CO4601).** El módulo CO dice «SOAT primero; agotado el tope, el
  ADRES; y solo después la EPS».
  - El art. 2.6.1.4.2.3 del Decreto 780 pone al ADRES después de la aseguradora solo en el
    rango diferencial (motos, taxis, buses…).
  - En los demás vehículos asegurados, pasado el tope de la aseguradora paga la EPS.
- **Exclusiones.** El módulo CO dice que son «taxativas», con el art. 15 de la Ley 1751. El
  artículo trae los criterios y no tiene esa palabra.
- **Guías de práctica clínica.** El módulo CL dice que son recomendativas, con la Sentencia
  T-121 de 2015. La ficha verificada dice que esa sentencia no trata de las guías.
- **Conciliación.** El módulo CL cierra pidiendo «conciliación de auditoría médica
  conjunta» con el art. 23 del Decreto 4747.
  - Ese artículo no dice eso, y no se compiló en el Decreto 780.
  - La conciliación está en el art. 57 de la Ley 1438.
- **CL-G10.** La plantilla dice que el acto médico «solo puede ser revisado y contradicho
  por otro médico». Ninguna norma cargada lo dice.
- **Intereses de mora (FA-G09).** La plantilla los cobra con el art. 884 del Código de
  Comercio. El Decreto 780 remite a la tasa de los impuestos de la DIAN (Ley 1438, art. 56).
- **FA-G01 a FA-G03.**
  - Citan la Res. 2275 de 2023, derogada desde el 14-05-2026.
  - Citan la Res. 2335 para el RIPS. Según su ficha, esa resolución trata de los acuerdos
    de voluntades.

**Lo que se corrigió sin preguntar, por la regla «No inventar».** El art. 57 de la Ley 1438
da 20 días hábiles para glosar, 15 para responder y 10 para decidir.

- **Las plantillas FA-G05 y FA-G06.** La FA-G05 decía 30, 15 y 30. La FA-G06 citaba el
  artículo entre comillas con «TREINTA (30)».
  - Las dos le llegan a la IA como ejemplo en las glosas FA de términos y de radicación.
  - Al arrancar, el motor cambia las viejas de la base del PC.
  - Un escrito viejo que repita el plazo errado ya no se usa de ejemplo.
- **El chat.** La respuesta rápida sobre el art. 57 decía «30 días hábiles para que la EPS
  responda» y «opera el silencio positivo», que va contra MG-07. Ahora da los tres plazos y
  la frase de la conciliación y la Superintendencia.
- **El resumen de la Ley 1438** en `app/services/normativa.py` decía 30 días. Ahora dice 20.

**Cómo se probó.**

- `test_el_mapa_de_defensa.py` comprueba que:
  - cada cita está, letra por letra, en su artículo;
  - cada hallazgo está en el texto del motor;
  - las seis familias suman la plata con código;
  - cada mapa con un hallazgo «sin sustento» tiene su pregunta.
- `test_mapa_de_defensa_para_validar.py` comprueba que el documento de CO, CL y FA trae sus
  tres mapas y solo las siete preguntas de la P-290.
- `test_el_plazo_del_art_57_en_el_banco.py` (nueva, 16 pruebas) comprueba que:
  - las plantillas dicen lo del art. 57, y la cita de la FA-G06 es literal;
  - la vieja no se usa de ejemplo. Como control, con el plazo bien sí se usa;
  - el chat y el resumen dan los plazos del art. 57.

  Sin la corrección, 3 de esas pruebas fallan.
- El documento se revisó en imagen: el texto no tapa el logo ni el pie.
- Batería: **VERDE**, 35.825 pruebas pasaron y 193 se saltaron, en 16 min 48 s.

**El número de la pregunta.** Se anotó primero como P-289. Mientras el PR esperaba, la P-289
de la línea base llegó primero a la rama principal, y esta pasó a la P-290. El documento
para validar se volvió a sacar con el número nuevo.

**El documento que salió vacío en el PC.** Yesid sacó el de CO, CL y FA en el PC antes de que
se fusionara este cambio. Con el código de antes, la herramienta pasó por alto las familias
que no conocía y sacó un documento sin mapas, con el asunto cortado. Ahora dice cuáles no
existen y no saca nada. El documento completo se le mandó por el chat.

#### PENDIENTE

- **P-284, Yesid:** a quién se le entregan los dos documentos para validar.
- **P-290, Jurídica:** las siete preguntas. La P-288 sigue igual.
- **Probar con un caso real** cada mapa validado. Cada uno cuesta una llamada a la IA, y se
  pide permiso antes.
- **Dos detalles del documento**, que no cambian el contenido:
  - el título «8. Lo que hoy le dice el motor a la IA» puede quedar solo al pie de una hoja;
  - la firma pasa sola a la última hoja.

#### LO QUE SIGUE

- Cargar los artículos que piden los mapas, entre otros:
  - Ley 1751, arts. 6, 10 y 14;
  - Ley 100, art. 164;
  - Ley 23 de 1981, art. 17;
  - Decreto 2423, art. 91;
  - Código General del Proceso, arts. 167 y 176;
  - Decreto-ley 1281 de 2002, art. 4.
- Con lo que conteste Jurídica:
  - corregir los módulos y las plantillas;
  - conectar a la IA el primer mapa validado.

#### CHANGELOG

- **`app/services/mapa_de_defensa.py`:**
  - los mapas de CO, CL y FA;
  - `PREGUNTAS` dice de qué mapa y de qué registro sale cada una (`preguntas_de`);
  - `PLATA_CON_CODIGO_30_09`.
- **`tools/mapa_de_defensa_para_validar.py`:**
  - la plata y las preguntas según las familias pedidas;
  - los módulos CO, CL y FA;
  - la frase de dónde se cotejó cada texto;
  - si se le pide una familia que no tiene mapa, avisa y no saca nada.
- **El plazo del art. 57:**
  - `data/plantillas_hus_base.json`: la FA-G05 y la FA-G06;
  - `app/services/few_shot_gold.py`: dos frases retiradas del banco (los 30 días);
  - `app/arranque/ciclo.py`: el comentario;
  - `app/api/routers/chat_glosa.py`: la respuesta rápida;
  - `app/services/normativa.py`: el resumen de la Ley 1438.
- **Pruebas:**
  - `tests/test_services/test_el_plazo_del_art_57_en_el_banco.py`, nueva;
  - `test_el_mapa_de_defensa.py` y `test_mapa_de_defensa_para_validar.py`, con las familias
    nuevas.
- **Documentos:**
  - DECISIONES: MG-36, P-284 y la P-290 nueva;
  - PLAN_NORMATIVA: secciones 9, 10, 14 y 15;
  - PROYECTO.
