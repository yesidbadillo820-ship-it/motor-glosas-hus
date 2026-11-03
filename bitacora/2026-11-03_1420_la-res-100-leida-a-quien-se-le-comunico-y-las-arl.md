### La Res. 100 leída, a quién se le comunicó y las ARL (03-11)

Yesid subió la Res. 100 de 2026, su Anexo 09 y el CORREO.pdf de su carpeta.

**Lo que dice la Res. 100 de 2026** (leída completa, 2 páginas):
- **Considerando 4:** cita el art. 1 del Decreto 887 de 2001. Las tarifas
  SOAT del Decreto 2423 son obligatorias solo en accidentes de tránsito,
  eventos catastróficos y atención inicial de urgencias sin acuerdo; en lo
  demás son tarifas de referencia.
- **Considerando 5:** cita el art. 87 del Decreto 2423. Lo que no tiene tarifa
  asignada se reconoce por la tarifa de la institución.
- **Art. 1:** la lista de precios del Anexo 9. **Parágrafo:** el material que
  no está en el anexo se cobra a precio de venta = costo / (1 − 20 %).
- **Art. 2:** deroga el art. 1 de la Res. 194 de 2025 (su anexo 9).
- **Art. 6:** se comunica a las entidades. **Art. 7:** queda en firme desde el
  día siguiente a su publicación.
- **No dice nada de la factura de compra.** Que no es exigible sale de la norma
  nacional: numeral 2.8 del Anexo Técnico 1 de la Res. 1885 de 2024 y art. 21
  del Decreto 4747. Así lo cita ya el escrito.

**El correo.** Es el reenvío interno de la coordinación de glosas, y lleva
adentro el de contratacionsalud@hus.gov.co del 10-03-2026, 9:19 a. m., a las
entidades. Estaban:
- Nueva EPS, Compensar, Famisanar, Sanitas, Salud Total, Comfaoriente;
- Policía, Ejército/DMBUG, FOMAG/Fiduprevisora, UISALUD;
- Positiva, Seguros Bolívar, Sumimedical;
- la ADRES.

**No están COOSALUD ni Mutual Ser.** Desde la Fase 1 el texto vale para todas
las entidades y les decía a todas «LE FUE COMUNICADO A SU ENTIDAD POR CORREO
ELECTRÓNICO EL 10 DE MARZO». **Ahora esa frase sale solo para las que lo
recibieron**, en el texto de factura de compra y en el párrafo del Anexo 9 de
las glosas de tarifa (`maos.se_le_comunico`). Tampoco sale con la Res. 194: el
correo es de la 100.

**ARL (P-99, lo pidió Yesid: «revisar que dice la normativa respecto a las
entidades que son ARL»):**
- El Decreto 1771 de 1994, art. 3 (Decreto 1072 de 2015, art. 2.2.4.4.3), dice
  que la ARL le reembolsa a la EPS «a las mismas tarifas convenidas entre la
  EPS y la IPS», más el 10 % de comisión. No menciona el SOAT ni el Decreto
  2423, y regula el reembolso de la ARL a la EPS. Leído en el normograma de la
  Supersalud.
- No se encontró una norma que obligue a una ARL a pagarle a la IPS con tarifa
  SOAT cuando no hay contrato.
- Sin comprobar contra el decreto: un documento de Mapfre dice que el Decreto
  2423 no tarifa medicamentos ni insumos.
- **Propuesta de Claude, pendiente de que Yesid decida:** con un contrato SOAT
  −X %, el párrafo del Anexo 9 va solo si el contrato no fija un precio propio
  para el material, y el gestor lo confirma.

**Cómo rehacer sin correo:** solo mandan correo la importación del Excel de
recepción, el final del lote de la IA y las alertas de vencimiento.
«Escribirlo en Analizar» → «Analizar ahora» (o «Re-analizar con IA») no manda
correo. No volver a subir el Excel del 03-11.

#### PENDIENTE

- **P-99:** que Yesid decida con la propuesta de arriba.
- **Res. 194:** leer su correo («(432) Bandeja de entrada…»). Hasta entonces no
  se le dice a nadie que se le comunicó.
- **Res. 288 de 2025 y Res. 283 de 2026:** faltan.

#### CHANGELOG

- `app/services/maos.py`: `DESTINATARIOS_DEL_CORREO` y `se_le_comunico`;
  `defensa_para` y `parrafo_para_el_dictamen` reciben `eps`.
- `app/services/factura_de_compra.py`: `eps` en `respuesta_para_el_motor`,
  `respuesta_para_el_codigo` y `_respuesta_de_renglones`; `caso["comunicada"]`
  en `redactar` y `redactar_varios`.
- `app/services/multi_codigo.py` y `app/services/glosa_service.py`: pasan la
  entidad.
- `tests/test_services/test_a_quien_se_le_comunico_la_res_100.py`: 11 pruebas.
