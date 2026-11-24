### PROTEGER en vivo: lo que la IA escribía con el SOAT pleno (24-11) (Claude Code)

**De dónde salió.** Es la primera de las 15 facturas del 17-11, la HUS0000574344
(PROTEGER, TA0101, sin contrato). Yesid la corrió en el PC con «Analizar todos»
después del autodespliegue con el PR #1262, dejando «⚖ Defender» en los 3
conceptos. Tardó unos **10 minutos** los 3 conceptos (Groq, gpt-oss-120b).

**Lo que hizo bien el motor:**
- la factura sale una sola vez en la Bandeja, con la entidad y el NIT correctos;
- los 3 conceptos salieron NO LISTO con el recuadro nuevo «LA ENTIDAD YA RECONOCE
  LA TARIFA SOAT PLENA: LO DECIDE EL AUDITOR». El arreglo del PR #1262 funcionó en
  el caso real;
- no deja marcarla respondida mientras esté NO LISTO.

**Lo que hizo mal** (sin el texto fijo, escribió la IA):
- «aplicada con tarifa supletoria SOAT pleno». Falso: el HUS cobró $ 1.553.800 el
  día y el SOAT pleno es $ 1.216.300. Se lo decía el propio motor: la calculadora
  del prompt de tarifas trae «Sin contrato pactado: aplica SOAT PLENO… cualquier
  descuento de la EPS es UNILATERAL»;
- «no existe contrato» y, en la misma frase, «modificación unilateral del
  contrato», con los arts. 1602 del C.C. y 871 del C.Co.;
- el recuadro del papel decía «Tarifa aplicada: SOAT PLENO». Esa casilla la
  llena la IA y nadie la revisaba en este caso;
- el párrafo que pega el motor (no la IA) decía «a falta de pacto se liquidan a
  tarifa SOAT plena» y «la entidad tampoco señala la norma de la que saldría el
  tope». Lo primero le da la razón a PROTEGER, y lo segundo es falso: la glosa dice
  «manual tarifario UVB pleno».

Yesid: «no vamos aceptar nada, sigue con los arreglos pertinentes».

**Lo que se arregló** (rama `claude/fix-import-audit-issues-xRJw7`):
- **La regla del caso para la IA** (`soat_pleno_reconocido.regla_para_la_ia`). Es
  un dato, como la del cobro doble: va al final del prompt del sistema y manda
  sobre la calculadora. Le dice:
  - que no escriba que se facturó a SOAT pleno, ni que hubo descuento, ni que la
    entidad no dio la norma o el desglose;
  - que sin contrato no invoque los arts. 1602 y 871, ni la buena fe contractual,
    ni una modificación unilateral del contrato;
  - que la diferencia solo se sostiene con la tarifa propia del hospital. Si no la
    tiene, no la inventa: escribe que el hospital la aportará y pide la mesa de
    conciliación.
- **La casilla del papel:** si dice SOAT o UVB en este caso, se deja vacía, y el
  motor anota la corrección.
- **El párrafo del tope:** en este caso no va.

**Comprobado:** `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py`
tiene ahora 33 pruebas.
- Con la IA de mentira llenando `<tarifa>` con «SOAT PLENO», como la de verdad:
  - la IA recibe la regla;
  - con un SOAT −20 % no la recibe;
  - la casilla del papel queda vacía;
  - el párrafo del tope no sale.
- Con el arreglo apagado, las tres pruebas que lo cuidan fallan.
- Las 3.017 pruebas de los archivos que tocan el párrafo de tarifa, las reglas
  del caso o las marcas de NO LISTO, más el juego dorado.

#### PENDIENTE
- **Para defender PROTEGER falta la tarifa del 106M02** ($ 1.553.800 el día). No
  está en las resoluciones 054, 124 ni 283 de 2026 (ni en sus Excel). Hay que
  preguntarle a Facturación de dónde sale. Con la resolución y el valor, se carga
  en el catálogo y el motor la cita; mientras tanto el escrito sigue NO LISTO,
  como debe ser.
- **«Falta la factura electrónica»** (P-250; se anotó como P-248, número que otra sesión usó el mismo día): en la carpeta están el XML de la
  factura (`ad0900…xml`) y el ZIP de la DIAN (`900006037_HUS574344.zip`, 14 MB),
  y el mismo escrito los pone en la lista de soportes aportados. El motor solo
  cuenta como factura el PDF `FEV_`. Lo decide Yesid.
- **El asistente de la derecha** dice «Probabilidad 91 % — alta probabilidad de
  levantamiento» con 0 casos parecidos de esa entidad y ese código, al lado de
  «Riesgo ALTO» y del NO LISTO. A un gestor nuevo eso lo confunde.
- **El tiempo:** 3 conceptos en 10 minutos. A ese ritmo, FAMISANAR (66 + 44) tarda
  unas 6 horas y SALUD TOTAL contributivo (1.328) unos 3 días. Antes de esas hay
  que analizar una sola vez los renglones con la misma glosa.
- La pantalla «Contrato y tarifa» sigue diciendo «Tarifa aplicada: SOAT PLENO»
  (es lo que el motor aplicaría sin contrato, no lo que se cobró). No va al papel.

#### LO QUE SIGUE
- Que Yesid fusione el PR, corra el autodespliegue y vuelva a analizar la
  HUS0000574344 con «⚖ Defender».
- Conseguir la tarifa del 106M02 con Facturación.

#### CHANGELOG
- `app/services/soat_pleno_reconocido.py`: `TITULO_DE_LA_REGLA` y
  `regla_para_la_ia()`.
- `app/services/glosa_service.py`:
  - `GlosaService.analizar` pega la regla al prompt del sistema, después de la del
    hecho sin historia clínica;
  - antes de `_generar_dictamen_html` deja vacía la casilla `tarifa_ia` si dice
    SOAT o UVB en este caso;
  - `_parrafo_tarifario_determinista` devuelve "" en la rama sin contrato cuando
    la entidad ya paga el SOAT pleno.
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py`: la clase
  `TestLoQueSalioEnLaCorridaReal`.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo de Yesid bajo P-247, y P-250 (antes P-248).
