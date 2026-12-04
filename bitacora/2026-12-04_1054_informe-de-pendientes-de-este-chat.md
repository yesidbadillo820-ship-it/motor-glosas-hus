### Informe de pendientes de este chat, en Word (04-12)

**04-12-2026.** Yesid pidió: «generame un word con esta informacion de lo que hace
falta y pendiente de los pedidos que te e echo pero a la hora aun no se realizan».

Se le entregó en el chat `INFORME_PENDIENTES_CHAT_04122026.docx`: 11 páginas, con el
membrete de SINAC (habilidad oficios-sinac). No está en el repositorio, como los demás
entregables.

**Qué cubre.** Los pedidos de este chat, del 29-10 al 04-12-2026. Cada punto se comparó
con las notas más nuevas de otros chats en `origin/motor-glosas` (hasta las del 04-12),
para no poner algo que otro chat ya hubiera cerrado. Los pendientes propios de otros
chats no entran: solo los de las salidas que se pegaron aquí. Se le ofreció juntarlos.

**Lo que dice el informe, por frente:**
1. **PPL en SIAIS:**
   - contestar la HUS0000577320;
   - la foto de evidencia y la marca de radicada de la HUS0000577048;
   - que el robot marque en el motor lo que contesta (G-59);
   - radicar en SIAIS desde el motor, como pidió el 01-12 (sin empezar);
   - completar MG-26.
2. **EMSSANAR, conciliación del 01-12-2025:**
   - el cierre en DGH: las notas crédito por $ 25.361.596 y el cobro de $ 5.259.161;
   - si el acta vuelve: las cuatro casillas «◄» y el PDF para firmar.
3. **SALUD MIA, nota crédito de la HUS570980:** la carta a la mesa de ayuda de SAGIS y su
   respuesta. La meta era el 12-11 y no hay constancia de ninguna de las dos.
4. **SIA del ADRES:** el piloto del bot de estado de las reclamaciones.
5. **Paquete 31142:** si el ADRES exige RIPS y CUV (40 facturas sin RIPS y 68 sin CUV).
6. **Pago 1863:** nada; queda una revisión opcional.
7. **Página nueva del motor:**
   - 14 decisiones abiertas: de P-145 a P-159, menos P-152 y P-154, más la de «Lo que
     vence primero»;
   - `tools\DIAGNOSTICO_RATIFICADAS.cmd`, que no se ha corrido;
   - los posibles fallos de seguridad del 29-10, sin comprobar.

Lo más urgente, según propuso Claude en el informe:
1. contestar la HUS0000577320;
2. marcar radicada la HUS0000577048;
3. la carta a SAGIS;
4. el cierre en DGH de EMSSANAR.

**Lo que se corrigió al revisar contra las fuentes:**
- **El destinatario.** Va como «YESID PÉREZ», como sale en el motor y en la bitácora.
  «BADILLO» solo aparece en el usuario de GitHub, y no se usó.
- **La cita de G-59.** Se tomó del registro (24-11-2026), no de memoria.
- **«Radicación anotada».** En la nota del 04-12 quiere decir que hay constancia de que se
  radicó en el portal, no que esté marcada en el motor. La misma nota pone en esa lista la
  HUS0000568991 y dice que falta marcarla. Por eso la marca de la HUS0000577048 sigue
  pendiente, entre corchetes.
- **La nota del paquete 31142** decía «Nada de este frente», pero en el chat quedó abierta
  la pregunta de los RIPS y CUV. Se le agregó.
- **La nota del SAGIS** pide primero mandar la carta, así que el informe la pone como
  pendiente.

**Lo visto de paso.** `armar_oficio.py` reparte el ancho de una tabla por igual entre sus
columnas. Con una columna corta (N.°, Código, Fecha), el texto largo queda en una tira
angosta: la primera versión del informe salió de 14 páginas, con los comandos partidos.
Para listas de tareas sirven más los puntos con «Quién» y «Cómo se cierra».
- *Lo propuso Claude:* que el script reparta el ancho según el texto de cada columna. No se
  hizo.

#### PENDIENTE
- Yesid: decir si quiere el mismo informe con los pendientes de todos los chats. Por
  ejemplo, las cinco facturas sin constancia de radicación de la nota del 04-12.
- Lo de cada frente está en el informe y en la nota de cada frente.

#### LO QUE SIGUE
- Lo más urgente del informe: contestar la HUS0000577320 en SIAIS, con la respuesta de la
  médica del trámite de DGH.

#### CHANGELOG
- Sin cambios de código. El Word se armó con
  `.claude/skills/oficios-sinac/scripts/armar_oficio.py`, sin tocar la plantilla.
- Se completaron dos notas de este mismo chat:
  - `2026-11-19_1201_paquete-31142-solo-las-facturas-del-excel.md`: la pregunta de los RIPS
    y CUV pasó a PENDIENTE;
  - `2026-12-03_0927_conciliacion-emssanar-del-01-12-2025.md`: remite a la nota del acta
    de SINAC que armó otro chat el 03-12.
