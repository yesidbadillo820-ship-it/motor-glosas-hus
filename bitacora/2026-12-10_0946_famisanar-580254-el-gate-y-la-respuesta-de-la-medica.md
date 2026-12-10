### FAMISANAR 580254: el gate y la respuesta de la médica (10-12)

Yesid pegó la pantalla de la glosa #10124: HUS0000580254, FAMISANAR, $ 13.576.765,
136 renglones. Esta factura sale por correo desde el motor. Después mandó el PDF del
trámite de DGH, con este mensaje: «esta fue la respuesta que le dio la médica».

**Cómo estaba en el motor:**
- 123 renglones tenían respuesta y 13 no, por $ 7.936.080 en total:
  - SO5801: $ 5.251.600 (la pleurectomía);
  - los 2 del SO0101: $ 2.237.200;
  - TA0201: $ 435.000;
  - TA0101, los 2 del TA0601, TA0701, los 4 del TA0801 y un CO0701 de $ 1.200.
- El CL0101 tenía el escrito de la IA y no el de la médica (MG-26). Son 3 renglones por
  $ 2.237.200. Ese escrito tenía dos problemas:
  - traía el recuadro «⛔ EL QUALITY GATE NO APROBÓ ESTE ESCRITO … «DE LA LEY E…»», que
    lo deja NO LISTO;
  - llamaba «monitoreo post-quirúrgico» a los días 13 y 14 de septiembre, cuando la
    cirugía fue el 15.

**El trámite de la médica** (trámite 198701 y objeción 199099 de DGH, hecho el 09-12):
- dice $ 0 aceptado en los 136 renglones;
- solo trae texto en los 3 del CL0101: el mismo texto en los tres, de 1.862 caracteres.
  Contesta lo de la inoportunidad con lo clínico de esos dos días;
- la primera línea dice «13Y 14 DE OCTUBRE DEL 2026». La glosa y el resto del texto
  dicen septiembre;
- está «Registrado» y no «Confirmado». Por eso «📋 Respuesta de DGH» no lo pega (esa
  regla la propuso Claude el 01-12). Se pega con «✍ Corregir a mano».

**Dos fallas del motor:**
1. **Ley con número tomada por cita colgante.** La revisión de referencias colgantes del
   gate esperaba el número justo después de «LEY». Así, «DE LA LEY ESTATUTARIA 1751 DE
   2015» contaba como cita sin número. Pasaba lo mismo con:
   - «DECRETO NÚMERO 780» y «RESOLUCIÓN NÚMERO 2808», como en los textos oficiales del
     corpus;
   - «CIRCULAR EXTERNA 047», «RESOLUCIÓN No. 2284» y «DECRETO LEY 1281»;
   - «el acuerdo de voluntades», que es el contrato.

   Con eso, el gate pedía el escrito tres veces y lo dejaba NO LISTO.
2. **El recuadro se quedaba al pegar a mano.** «Corregir a mano», «📋 Respuesta de DGH»
   y `pegar_escritos_en_el_motor.py` no quitaban ese recuadro. El texto de la médica
   seguía NO LISTO aunque el escrito de la IA ya no estuviera.
   - Se comprobó fuera del repositorio, con el texto de la médica y la objeción de
     FAMISANAR: sin el arreglo, NO LISTO por el gate; con el arreglo, LISTO y sin
     motivos.

Las dos se arreglaron (PU-10: «si algo se pone rojo sin motivo, se apaga y se anota»).
Se arregló la revisión, en vez de apagar el gate, y el arreglo queda anotado en
DECISIONES.

**Lo que se le dijo a Yesid:**
1. «⚡ Analizar todos (136)» ya. El motor deja los 123 como están y escribe los 13 que
   faltan.
2. Con el PR fusionado y el motor al día: abrir el CL0101 y pegar el texto de la médica
   con «✍ Corregir a mano».
   - No antes de actualizar: el recuadro se quedaría, y al pegarlo otra vez el motor
     diría «no cambió».
   - Si está de acuerdo, el mismo texto va en los 2 renglones del SO0101.
3. Volver a analizar el que salga con el recuadro rojo.
4. Revisar el SO5801.
5. Marcar la factura respondida y radicar por correo con su GI.

#### PENDIENTE
- **Yesid:**
  - actualizar el motor y pegar el texto de la médica en el CL0101;
  - decidir si los 2 renglones del SO0101 llevan el mismo texto;
  - revisar el SO5801 ($ 5.251.600), que la médica dejó en $ 0 sin texto;
  - marcar la factura respondida y radicarla por correo con su GI;
  - si quiere, cambiar «OCTUBRE» por «SEPTIEMBRE» en el texto de la médica.
- **FAMISANAR objetó dos veces los mismos días 13 y 14.** Su texto dice $ 1.118.600: lo
  objetó con CL0101 por $ 2.237.200 y otra vez con SO0101 por $ 2.237.200. Si eso se
  usa como argumento lo decide Yesid.
- **Cuatro renglones CO quedaron con el texto general de la IA** y no con el texto fijo
  de la Res. 2765: las jeringas de $ 4.200, $ 8.000 y $ 5.000, y la dipirona de $ 600.
  No frena.
- **Un caso que el arreglo no cubre.** Si alguien pegó el texto antes de actualizar el
  motor y lo vuelve a pegar igual, «Corregir a mano» contesta «no cambió» y el recuadro
  se queda. Basta con cambiar una letra del texto.

#### LO QUE SIGUE
- Radicar la 580254.
- Después, FOMAG 585876 con el robot de Horus, haciendo primero el ensayo.
- Luego CAPRESOCA 580908 y las del 14-12: FAMISANAR 585335 y SANITAS 585496.

#### CHANGELOG
- `app/services/quality_gate/post_validator.py`: `_PAT_REFERENCIA_COLGANTE` acepta
  palabras entre la norma y su número:
  - ESTATUTARIA, ORGÁNICA, LEY, ÚNICO, REGLAMENTARIO, LEGISLATIVO, EXTERNA y CONJUNTA,
    hasta tres seguidas;
  - y NÚMERO, Nro., No. o N.°.

  Tampoco cuenta «acuerdo de voluntades» ni «acuerdo contractual». Las colgantes de
  verdad («EL ART. EN ESTE SENTIDO») se siguen marcando.
- `app/services/quality_gate_adapter.py`: función nueva `sin_el_recuadro_no_aprobado`,
  que quita el recuadro de `recuadro_no_aprobado`. El aviso de una sección de varios
  códigos (`nota_de_seccion_no_aprobada`) no se toca.
- `app/services/escrito_a_mano.py`: `dictamen_con_el_escrito` quita ese recuadro cuando
  una persona cambia el escrito. Por ahí pasan «Corregir a mano», «Respuesta de DGH» y
  `pegar_escritos_en_el_motor.py`.
- `tests/test_services/test_el_gate_y_la_ley_estatutaria.py` (nuevo, 24 pruebas):
  - la parte de ley del escrito real del CL0101;
  - las citas de los textos oficiales;
  - las colgantes de verdad;
  - el recuadro que se quita y el aviso de sección que se queda;
  - el renglón que queda LISTO al pegar el texto.

  Sin el arreglo del recuadro, las dos últimas fallan. Comprobado.
- Batería (`bash scripts/verificar.sh`): VERDE, con 39.196 pruebas pasadas y 263
  saltadas, en 26 min 30 s.
  - La cobertura de `glosa_service.py` quedó en 88,10 %, con un piso de 87,70 %, igual
    que en la batería anterior. El piso no se subió porque la subida no viene de este
    cambio.
