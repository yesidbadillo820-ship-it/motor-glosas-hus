### FAMISANAR 580254: los 7 NO LISTO y dos falsas alarmas del gate (10-12)

Yesid corrió «⚡ Analizar todos (136)» en la glosa #10124 (HUS0000580254, FAMISANAR,
$ 13.576.765) y pegó la pantalla. Quedaron 136 de 136 con dictamen: 129 LISTO y 7 NO
LISTO. Los 3 renglones del CL0101 ya estaban LISTO con el texto de la médica.

**Por qué estaba frenado cada uno y qué se le dijo:**
1. **SO0101 #1613087 y #1613088** ($ 559.300 y $ 1.677.900). El aviso era «Responde a
   otra cosa»: el escrito de la IA hablaba de la epicrisis, y la glosa objeta la
   inoportunidad de la decorticación. Se le dijo que pegue con «✍ Corregir a mano» el
   mismo texto de la médica del CL0101.
   - Se probó con los frenos del motor, fuera del repositorio: con ese texto el renglón
     queda LISTO.
2. **TA0101 #1613090 ($ 800).** Solo lo frenaba una falsa alarma del gate: el contrato
   S-13-1-03-1-04958 tomado por inventado. Se le dio el texto corregido. Se le quitaron
   dos frases:
   - que el 129A01S1 «está en el Anexo tarifario 2026», que el motor no puede confirmar;
   - una mención a «la jurisprudencia aplicable» que no nombra ninguna.
3. **TA0701 #1613094 ($ 900).** Además de la falsa alarma, tenía errores de verdad:
   - «$ 4,200» con coma;
   - una cita cortada («EN EL ART. EN CUANTO A LA OBJECIÓN TARIFARIA»);
   - «la entidad aplicó el descuento del 5 %». FAMISANAR no dice eso y la cuenta no da:
     el 5 % de $ 4.200 son $ 210, no $ 900.

   Se le dio el texto corregido. Antes de guardarlo, Yesid revisa en «Contratos y
   tarifas» el valor fijo pactado de la hidrocortisona. Si es menor de $ 4.200, FAMISANAR
   tiene razón.
4. **TA0601 #1613092 y #1613093** ($ 6.500 y $ 2.180). Además de la falsa alarma del
   contrato y de la del art. 871 (abajo), el texto tenía dos errores:
   - decía que el macrogoteo se cobra a SOAT UVB −5 %. El contrato paga los suministros a
     valor fijo (catálogo del motor, Anexo 3.2);
   - decía «reconoce el valor facturado de $ 8.680», y esa es la suma objetada.

   Se le dio el texto corregido con dos [corchetes] para llenar: el valor unitario de la
   FEV y el valor fijo pactado. Sin esas cifras el freno «la respuesta de tarifa no trae
   una sola cifra» lo deja NO LISTO, con razón.
5. **SO5801 #1613089 ($ 5.251.600).** Lo decide Yesid. En la tabla de homologación del
   motor (`app/data/cups_soat_homologacion.json.gz`), la decorticación (CUPS 345302) y la
   pleurectomía (CUPS 345102) por toracoscopia son el mismo código SOAT 6120. Su
   descripción dice «PLEURECTOMÍA; INCLUYE DECORTICACIÓN PULMONAR Y/O RESECCIÓN DE BULAS».
   Eso respalda a FAMISANAR, y el escrito de la IA no lo contesta: solo dice que la
   descripción quirúrgica los lista por separado.
   - Si la acepta: «✓ Aceptar 100%».
   - Si la defiende: la explicación del cirujano o de la médica va con «✍ Corregir a
     mano», sin la frase de «la epicrisis, página 1», que el motor no encontró en Y:.

   Se probó que sin esa frase el renglón ya no se frena.

Los tres textos corregidos (TA0101, TA0701 y TA0601) quedaron en el chat. Se armaron
solo con lo que traía el escrito de la IA, sin agregar hechos nuevos. Los tres nombran el
contrato con guiones, S-13-1-03-1-04958, también en el párrafo de tarifa del motor.

**Las dos falsas alarmas del gate** (PU-10: «si algo se pone rojo sin motivo, se apaga y
se anota»). No se apagó el gate: se arreglaron las dos revisiones.
1. **El contrato de FAMISANAR tomado por inventado.** La revisión buscaba el número
   solamente en el texto de la glosa. El contrato viene del catálogo del motor, que se le
   pasa a la IA en el prompt. Desde hoy no cuenta como inventado el contrato que el
   catálogo le da a la misma entidad, con o sin guiones («S13103104958» es como lo
   escribe el párrafo de tarifa). El de otra entidad y el que no está en el catálogo se
   siguen frenando.
2. **El art. 871 del Código de Comercio tomado por cita cortada.** «SEGÚN LA LEY, LA
   COSTUMBRE O LA EQUIDAD NATURAL» iba entre comillas, copiado de la norma. Desde hoy lo
   que va entre comillas no cuenta como cita colgante. Lo de afuera se sigue revisando.

Se pasaron por el gate arreglado los escritos reales de la factura, tal como salieron:
- SO5801, TA0101 y TA0601 quedan aprobados;
- el TA0701 se sigue frenando por su cita cortada de verdad, como debe ser.

#### PENDIENTE
- **Yesid (margen de Cartera: 11-12):**
  - corregir los 6 renglones con «✍ Corregir a mano»;
  - en «Contratos y tarifas», mirar el valor fijo pactado de la hidrocortisona y del
    macrogoteo, y llenar las dos cifras del TA0601;
  - decidir el SO5801;
  - si está de acuerdo, cambiar «13Y 14 DE OCTUBRE» por «13 Y 14 DE SEPTIEMBRE» en el
    texto de la médica: en los 3 CL0101 y en los 2 SO0101. El resto del texto y la
    glosa dicen septiembre;
  - radicar por correo con su GI.
- **Lo vio Claude, sin arreglar:** el párrafo de tarifa del motor escribe el contrato
  sin guiones (S13103104958) y la IA lo escribe con guiones (S-13-1-03-1-04958). Así, el
  mismo escrito nombra el contrato de dos maneras. Para el auditor de la entidad pueden
  parecer dos contratos distintos.
- **Lo vio Claude, sin arreglar:** en «Lo que el motor leyó en la glosa» sale CUPS
  199099, que es el consecutivo de DGH. Solo se ve en pantalla; cada renglón tiene su
  propio código.
- **Lo propuso Claude, decide Yesid:** cuando la entidad objeta «procedimiento incluido
  en el principal», el motor podría mirar la homologación SOAT. Si los dos CUPS caen en
  el mismo código SOAT y su descripción dice que lo incluye, avisaría en vez de escribir
  una defensa que no lo contesta, como pasó en el SO5801.

#### LO QUE SIGUE
- Radicar la 580254.
- Después, FOMAG 585876 con el robot de Horus, haciendo primero el ensayo.
- Luego CAPRESOCA 580908 y las del 14-12: FAMISANAR 585335 y SANITAS 585496.

#### CHANGELOG
- `app/services/quality_gate/post_validator.py`:
  - `check_contratos_no_fabricados` recibe `eps`. No marca el contrato que el catálogo
    (`contratos_de_la_entidad`) le da a esa entidad, comparado sin signos.
    `post_validar_dictamen` le pasa la EPS;
  - `check_referencias_colgantes` no mira lo que va entre comillas («», “” o "")
    (`_sin_lo_citado`).
- `app/services/glosa_ia_prompts.py`: funciones nuevas `numero_sin_signos` y
  `contratos_de_la_entidad`, sobre el mismo catálogo de `contratos_ajenos_citados`.
- `tests/test_services/test_el_gate_y_el_contrato_de_la_entidad.py` (nuevo, 20 pruebas),
  con pedazos de los escritos reales de la factura:
  - el contrato de la misma entidad, con y sin guiones;
  - el de otra entidad, el que no está en el catálogo y el que se revisa sin la entidad;
  - el art. 871 entre comillas de las tres clases;
  - la colgante de verdad del TA0701;
  - los dos arreglos juntos en `post_validar_dictamen`.

  Sin el arreglo del gate fallan 10. Comprobado.
- Batería (`bash scripts/verificar.sh`): VERDE dos veces.
  - Sobre el arreglo solo: 39.216 pruebas pasadas y 263 saltadas, en 26 min 52 s.
  - Después de juntar la principal, que traía el #1493 (el freno del gate sobre el texto
    final, también al corregir a mano): 39.359 pruebas pasadas y 263 saltadas, en 27 min
    8 s. Con la principal ya juntada, los textos corregidos que se le dieron a Yesid
    siguen quedando LISTO con los frenos de «Corregir a mano».
  - La cobertura de `glosa_service.py` quedó en 88,07 %, con un piso de 87,70 %.
