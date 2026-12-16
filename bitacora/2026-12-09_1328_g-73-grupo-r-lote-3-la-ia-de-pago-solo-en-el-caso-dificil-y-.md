### G-73 grupo R, lote 3: la IA de pago solo en el caso difícil y la casilla de aseguradora por el NIT (09-12)

Tercer lote del grupo R del informe. Yesid escribió el 09-12-2026: «R: de acuerdo con
las 54. Hágalas con su prueba y en PR en borrador». Este lote hace P-85, P-87 y P-73.
Los dos primeros son de plata: dejan la IA de pago para el caso difícil, como pidió
Yesid el 18-11 (PN-44: «solo se debe aplicar el concepto de pago cuando sea un caso
super complicado»). Rama `opencode/g73-grupo-r-lote-3`, PR en borrador contra
`motor-glosas`, ya sobre la base que trae el P-295.

**Qué es el caso difícil.** El mismo de P-295 (fusionado hoy):
- lo que el administrador pide con «IA de pago»;
- lo que sube con «Lectura PDF avanzada»;
- la glosa que el motor marca difícil: desde $ 10 millones, dos soportes o más con
  $ 5 millones o más, tres códigos o más, un texto de más de 4.000 letras o una
  palabra como «trasplante» o «tutela».

**P-85 · Claude ya no entra de respaldo.** Cuando la IA que no se paga (Groq) no
contestaba, escribía Claude en «Automático» y en «Pensar a fondo», y eso se pagaba sin
que nadie lo escogiera. Ahora no:
- el caso difícil sigue yendo a Claude primero, como siempre;
- si el servidor tiene a Claude de principal (`PRIMARY_AI=anthropic`), lo escogió
  administración y sigue igual;
- el respaldo que no se paga (Gemini, si está) sigue;
- si Groq no contesta y no hay otro gratuito, el análisis no se guarda, y el mensaje
  dice por qué: «La IA de pago no entra de respaldo: solo escribe el caso complejo o la
  «IA de pago» que escoge el administrador (decisión del 09-12-2026, P-85)».

**P-87 · Los escaneados del servidor solo se leen con la IA de pago en el caso
difícil.** Los soportes escaneados del servidor de radicación se leían con Anthropic
o Gemini en cualquier glosa. Desde el 19-10 eso pasaba incluso con algo subido. Y el
auditor forense mandaba hasta 5 PDF del servidor a esa misma lectura. Ahora, en lo
corriente:
- se lee lo que el gestor sube y el texto que los PDF del servidor ya traen;
- lo que es escaneado no se manda a leer. «Revisado» lo dice con su nombre y qué
  hacer: subirlo, o pedir a administración el análisis con «IA de pago». La IA recibe
  la nota de que está en el expediente y no puede afirmar lo que dice;
- si ese mismo archivo ya se leyó antes, en un caso difícil, ese texto sí sirve: no se
  vuelve a pagar;
- el mapa de folios lo arma Groq con el texto que sí se leyó. Es el mismo respaldo de
  cuando los que leen el PDF no contestaban, y no se paga. Si del servidor no se leyó
  nada, no hay mapa: sin folios no se gasta ni esa llamada.

En el caso difícil todo queda como antes.

**Gemini se trató como de pago.** Así lo dice P-87 («se leen con la lectura de imágenes
de Anthropic o de Gemini, que se pagan cuando hay clave»), y así lo dejó G-24 («no le
mete un peso más a Gemini ni a Anthropic»). El código, en cambio, llama «gratis» a la
llave de Google del PC (la capa gratis del día). Si la del PC es gratis y Yesid quiere
que Gemini lea los escaneados en lo corriente, es un cambio pequeño. Queda en
PENDIENTE: no se decidió por él.

**P-73 · La casilla EPS / ASEGURADORA sale del NIT.** En «Datos del acta» de la mesa de
conciliación, la casilla «Tipo de entidad» decide la frase del acta (MC-15). La
sugerencia solo miraba SEGUROS o ASEGURADORA en la razón social: las ARL (ARL SURA, ARL
COLMENA, POSITIVA) y los nombres cortos (LA PREVISORA S.A., MAPFRE, MUNDIAL, BOLÍVAR, LA
EQUIDAD) quedaban como EPS, y el INSTITUTO DE SEGUROS SOCIALES salía ASEGURADORA. Ahora:
- manda el nombre que la ficha de entidades tiene para el NIT de la mesa, como en OT-13;
  si el NIT no está, la razón social;
- las dos con la regla única del motor para aseguradoras y ARL (MG-30), la misma que
  decide la extemporaneidad. Se lee sin tildes («BOLÍVAR»);
- la casilla dice de dónde salió («Según la ficha de entidades» o «Según la razón
  social»), y el gestor la sigue cambiando.

De paso, el INSTITUTO DE SEGUROS SOCIALES dejó de contar como aseguradora también para
la extemporaneidad. Era el seguro social público, no una compañía de seguros.

#### PENDIENTE
- **Gemini en lo corriente:** si la llave de Google del PC es de la capa gratis, ¿que
  lea los escaneados del servidor también en lo corriente? Hoy no, por P-87 y G-24.
- **HDI y SBS** salen ASEGURADORA porque su nombre en la ficha dice SEGUROS. Escritos
  solo «HDI» o «SBS», sin esa palabra, salen EPS: la regla única no los tiene.
- Lo que falta del grupo R: los del texto del dictamen, con la regla de las redes (P-49,
  P-54, P-56, P-59, P-61, P-63, P-66, P-67, P-70, P-71, P-173, P-141, P-101, P-121,
  P-211, P-189, P-55, P-86 y P-120), y P-100 y P-104 (el salario mínimo 2026, que hay
  que cotejar con el decreto publicado).

#### LO QUE SIGUE
- En el PC, después de fusionar:
  - analizar una glosa corriente con historia clínica escaneada en el servidor:
    «Revisado» debe decir que no se leyó y por qué, y Diagnóstico → «Gasto de la IA» no
    debe subir;
  - abrir una mesa de una ARL y mirar que la casilla diga «Según la ficha de entidades
    (ASEGURADORA)».
- Grupo E del informe.

#### CHANGELOG
- **P-85.** `app/services/glosa_service.py`, `_llamar_ia`: `_pago_permitido` (hay
  `modelo_override` o `PRIMARY_AI=anthropic`). Sin él, `_agregar_fallbacks` y la rama
  del proveedor desconocido no agregan a Anthropic. Si no queda nadie, sale
  `IANoDisponibleError` con la razón, y el mensaje de «ningún proveedor respondió»
  la lleva también. `app/services/preferencia_ia.py`: la nota de «Pensar a fondo».
- **P-87.**
  - `app/services/pdf_service.py`: `extraer_con_ocr(con_pago=False)` no llama a
    Anthropic ni a Gemini. Lo ya leído del mismo archivo sí sirve.
  - `app/api/routers/analizar.py`:
    - `_se_ve_dificil` es el detector de antes, sacado a una función, que ahora usan
      la captura de los PDF y P-87;
    - `_extraer_soportes_del_servidor(con_lectura_de_pago=...)`, con
      `_aviso_de_lo_que_no_se_pago` y `_LECTURA_SOLO_EN_EL_CASO_DIFICIL`;
    - en `_sumar_los_soportes_del_servidor`, `_con_lectura_de_pago` sale de «IA de
      pago», de `pdfs_raw` o del detector. Los PDF del servidor solo van al forense
      con ella; sin ella está `_forense_gratis`.
  - `app/services/auditor_forense.py`: `evidencia_para_dictamen(solo_gratis=True)` va
    directo al mapa de Groq.
- **P-73.**
  - `app/services/mesa_conciliacion.py`: `sugerencia_del_tipo_de_entidad(razon_social,
    nit)`. `tipo_de_entidad_sugerido` y `tipo_de_entidad` reciben el NIT, y
    `datos_del_tipo_de_entidad` devuelve `tipo_entidad_sugerido_por`. Se quitó
    `_PISTAS_DE_ASEGURADORA`.
  - `app/services/glosa_service.py`: «INSTITUTO DE SEGUROS SOCIALES» en
    `_NO_SON_ASEGURADORA_AUNQUE_LO_PAREZCAN`.
  - `static/index.html`: la casilla dice de dónde salió.
- **Guía:** la fila «Automático» (P-85 y P-87) y un párrafo en 3.7 (P-73).
- **Pruebas nuevas:**
  - en `test_groq_fallback_chain.py`, cinco de P-85;
  - `tests/test_api/test_la_lectura_de_pago_solo_en_el_caso_dificil.py` (12);
  - en `test_la_ia_lee_lo_que_exige_la_causal.py`, lo corriente sin pago;
  - en `test_revision_c_plata.py`, lo corriente sin los PDF del servidor;
  - `tests/test_services/test_la_casilla_de_aseguradora_por_el_nit.py` (25).
- **Pruebas ajustadas a lo que decidió Yesid:**
  - la que esperaba que Claude escribiera al agotarse Groq;
  - las que miran la lectura de pago del servidor y el forense con sus PDF, que ahora
    corren en el caso difícil (con `con_lectura_de_pago=True` o el caso marcado
    difícil);
  - los simuladores del OCR respetan `con_pago=False`, como el de verdad;
  - las dos de la mesa que cambiaban solo la razón social dejan el NIT fuera de la
    ficha.
