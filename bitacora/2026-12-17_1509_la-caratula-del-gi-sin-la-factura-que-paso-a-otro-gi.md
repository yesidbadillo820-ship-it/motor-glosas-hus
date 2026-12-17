### La carátula del GI ya no cuenta la factura que pasó a otro GI (17-12)

**Lo que pasó.**
- A las 2:57 p. m. el robot del SIMED radicó la HUS0000582761 del Dispensario con «Radicar
  igual» (G-79, PR #1558).
  - Contestó las 96 objeciones; el SIMED dijo «Registro de respuesta a glosa completado»
    (radicado SIMED-582761).
  - Quedó con el GI-33-5881-2026, y el motor armó su carpeta con el pantallazo y el PDF
    de la factura.
- Yesid subió la carpeta, y la carátula de `GI-33-5881-2026.pdf` no cuadraba.
  - Decía «2 facturas, 77 folios», pero su resumen traía 3 facturas y $ 17.802.013.
  - La tercera era la **HUS0000585876 de FOMAG** ($ 89.900, «FIDEICOMISOS PATRIMONIOS
    AUTONOMOS FIDUCIARIA LA PREVISORA S.A.»).
  - Esa factura había pasado esa mañana al GI-33-5883-2026 con `corregir_el_gi.py`.

**Por qué.**
- La carátula toma las facturas radicadas con el GI y también las que nombran el GI en la
  observación de la radicación («Carpeta del GI» lo anota ahí).
- La observación de la 585876 dice «GI corregido el 17-12-2026: la ventana tenía el
  GI-33-5881-2026». Por esa frase entraba al resumen del 5881.
- A la entidad no le llegó nada de esto: el SIMED recibió en cada objeción el PDF de la
  582761. El error estaba solo en el PDF de evidencia del GI.

**Lo que se hizo.**
- Si la glosa ya quedó radicada con **otro GI** como número de radicación, no entra en la
  carátula de un GI que solo nombra su observación: manda el número de su radicación
  (`carpeta_del_gi.es_de_otro_gi`).
- El número de un portal (SIMED-582761, HORUS-…, NG-…) no es un GI. Esa glosa sigue
  entrando por su observación, como hasta hoy.
- Herramienta nueva, `tools/rearmar_el_pdf_del_gi.py`, para el PDF que ya quedó en el PC:
  - vuelve a armar `<GI>.pdf` con lo que ya hay en SOPORTES;
  - sin `--aplicar` solo dice qué facturas dirá la carátula y qué archivos hay;
  - no mueve ni borra archivos: el PDF anterior queda como «<GI> (anterior …).pdf».

**De paso: el «no contestó en 30 segundos» de la 1:44 p. m.**
- Se midió en la nube con un motor de ensayo, preguntándole cada 0,1 s si contestaba.
- 12 análisis seguidos: la respuesta más lenta tardó 0,3 s.
- Un grupo como el CO0701 de la HUS0000578311 (413 renglones):
  - el análisis tardó 4,6 s, y la respuesta más lenta en ese rato, 0,94 s;
  - copiar la respuesta a los otros 412 renglones tardó 0,56 s.
- El motor no se queda sin contestar por analizar.
- Lo más probable es la red del PC, pero no está comprobado.
  - A las 2:13 p. m. el agente perdió el motor por la red: «getaddrinfo failed».
  - Si la página se abre por la dirección de internet, el mismo corte la deja esperando.
- El «denegó expresamente» de las 3:02 p. m. en el agente fue el motor reiniciándose:
  - a esa hora se fusionó el #1559 y el autodespliegue lo instaló;
  - el agente ya habla con el motor del mismo PC (#1558) y reintenta solo.

#### PENDIENTE
- En el PC, después de fusionar y del autodespliegue:
  `tools\rearmar_el_pdf_del_gi.py --gi GI-33-5881-2026`.
  - Primero sin `--aplicar`: debe nombrar solo la 582761 y la 583503.
  - Después lo mismo con `--aplicar`.
- Salud Mía 586304 y 586319: por correo, desde «Marcar radicada».
- SANITAS 585496: por correo, con su Excel.

#### LO QUE SIGUE
- Si la página se vuelve a quedar en «no contestó en 30 segundos», ver con qué dirección
  se abre la página en el PC del motor.

#### CHANGELOG
- `app/services/carpeta_del_gi.py`:
  - `es_de_otro_gi()` nueva;
  - `filas_del_gi` no cuenta la glosa radicada con otro GI.
- `tools/rearmar_el_pdf_del_gi.py` nueva.
- Pruebas:
  - `tests/test_services/test_la_caratula_lleva_lo_aceptado.py`: el caso de la 585876 y
    qué es «otro GI», 9 casos;
  - `tests/test_tools/test_rearmar_el_pdf_del_gi.py`: 6.
