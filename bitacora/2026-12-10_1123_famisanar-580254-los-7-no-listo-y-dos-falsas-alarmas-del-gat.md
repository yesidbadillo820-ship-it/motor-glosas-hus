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

**Lo que se cerró por comando en el PC (10-12, tarde).** Yesid preguntó: «sin la
necesidad de corregir a mano se podria dejar esto por medio de comandos?». Se usó
`tools/pegar_escritos_en_el_motor.py`, que guarda igual que «✍ Corregir a mano». Cada
bloque de PowerShell armaba el archivo de escritos fuera del repositorio, en
`D:\USUARIO CARTERA\Documents\ESCRITOS MOTOR\HUS0000580254`, hacía el ensayo y después
guardaba. Con eso iban consultas de solo lectura a la base del motor y a los archivos del
contrato en el share (`7. CONTRATOS Y MINUTAS\FAMISANAR`).
- **SO0101, los 2 renglones:** el texto de la médica, tal cual. Guardado y LISTO.
- **TA0101 ($ 800):** guardado y LISTO en la tercera versión. Las dos primeras tenían
  errores de Claude:
  - la primera decía «SOAT UVB −5 %» sin la cuenta;
  - la segunda decía «valor fijo pactado».

  El anexo 3.0 firmado (abril y agosto, página 20) pacta el 129A01 a SOAT UVB vigente
  −5 %. La cuenta del motor da lo facturado:
  - 48,61 UVB × $ 12.110 = $ 588.667,1, que a la centena es $ 588.700;
  - menos 5 %: $ 559.265, que a la centena es $ 559.300 por día.

  Los $ 100 por día de FAMISANAR coinciden con aplicar el 5 % antes de llevar la tarifa
  a la centena.
- **TA0701 ($ 900): FAMISANAR tiene razón.** Los dos anexos 3.1 firmados (abril y
  agosto, página 2, renglón 33) pactan la hidrocortisona P19940721-13 a $ 3.900. Se
  facturó a $ 4.200: son 3 unidades de $ 300.
  - El texto B que se le había dado decía que $ 4.200 era lo pactado. No se usó.
- **TA0601 ($ 8.680):** el FMQ0164 (91010114 para FAMISANAR) no está en los anexos 3.2
  de abril ni de agosto. Los dos traen otros equipos de macrogoteo: el FMQ4059 a $ 7.800
  y el FMQ4057 a $ 10.300.
  - FAMISANAR liquida a $ 2.160 («tarifa −5 %») contra $ 6.500 facturado.
  - En las cláusulas del contrato (páginas 1 a 33 del PDF de agosto) no aparecen «−5 %»,
    «tarifa propia» ni «no pactado». La página 7 remite a los anexos de servicios y de
    medicamentos y al «Acta de Negociación», que no está en el share.
  - En junio y julio FAMISANAR glosó el mismo equipo por cobertura (CO0601), no por
    tarifa: HUS0000515054 y HUS0000527405, en «COBERTURA MEDICAMENTOS INSUMOS.xlsx».
  - Se guardó una defensa en los 2 renglones, LISTO. No dice que $ 6.500 sea lo pactado.
    Dice que el equipo no está en el anexo 3.2 y le pide a FAMISANAR el soporte de los
    $ 2.160: de qué tarifa sale y en qué cláusula se pactó. Defenderlo o aceptarlo lo
    decidía Yesid; él corrió el comando.
- **Por qué el motor no hizo la cuenta de esos dos:** en «Contratos y tarifas» hay 6.660
  tarifas de FAMISANAR, pero ninguna de medicamentos ni de suministros. Los anexos 3.1 y
  3.2 no están cargados. La habitación sí está: sale de «PROPUESTA 2026 BASE FINAL
  FAMISANAR.xlsx» y cuadra con el anexo firmado.

#### PENDIENTE
- **Yesid (margen de Cartera: 11-12):**
  - TA0701 y SO5801: los decidió el 10-12, con sus palabras: «todo se defiende». Se le
    entregó un solo bloque de PowerShell (`escritos_580254_ta0701_so5801.json`, ensayo y
    después guardar) con las dos defensas, que aquí pasaron los frenos sin avisos:
    - TA0701: no dice que $ 4.200 sea lo pactado. Dice que el hospital verificará la
      liquidación contra el anexo 3.1 y lo lleva a la mesa de conciliación;
    - SO5801: el texto de la IA sin la frase de la epicrisis, y con «la entidad no
      señala la norma, la cláusula ni el manual».
  - Falta que lo corra y que confirme que los dos quedaron en LISTO;
  - si está de acuerdo, cambiar «13Y 14 DE OCTUBRE» por «13 Y 14 DE SEPTIEMBRE» en el
    texto de la médica: en los 3 CL0101 y en los 2 SO0101. El resto del texto y la
    glosa dicen septiembre. Los 2 SO0101 se guardaron con el texto tal cual;
  - radicar por correo con su GI.
- **Lo vio Claude, sin arreglar:** los anexos 3.1 (medicamentos) y 3.2 (suministros) de
  FAMISANAR no están cargados en «Contratos y tarifas». En el share están en «1. Anexos 3
  Servicios, medicamentos y dispositivos.xlsx», con tres hojas. Sin ellos, el motor no
  hace la cuenta de una glosa de tarifa de un medicamento o un insumo. Por eso la IA
  escribió en el TA0701 que lo facturado «coincide con lo pactado», y el anexo dice otra
  cosa.
- **Lo vio Claude, sin revisar:** el TA0701 salió sin el aviso «COMPLETE LA CUENTA DE
  TARIFA ANTES DE RADICAR», aunque el motor no tenía el valor pactado de esa hidrocortisona.
  Falta ver si ese aviso mira solo los CUPS y no los CUM.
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
