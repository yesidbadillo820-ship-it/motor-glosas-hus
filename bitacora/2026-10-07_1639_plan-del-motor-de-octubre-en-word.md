### El plan del motor de octubre, en Word (07-10)

**Lo que pidió Yesid:** «quiero otro plan detallado para mejorar e implementar
el motor como el que le pedí chats atrás, ojalá en un Word».

**Lo que se hizo:**
- **`docs/PLAN_MOTOR_OCTUBRE_2026.md` y su Word**, armados con
  `tools/md_a_word.py`. Reemplazan el plan del 30-09
  (`docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`), que queda como historia.
- **Cómo se armó:**
  - cinco lectores revisaron el estado real del motor:
    - el plan del 30-09 paso por paso contra el código;
    - todos los pendientes de la bitácora;
    - las cifras del código;
    - las baterías y las corridas reales;
    - el PC y la pantalla;
  - uno lo escribió;
  - dos lo revisaron en contra: cifras rastreables y completitud;
  - se aplicaron las 55 correcciones, 8 de ellas ajustadas al comprobarlas.
- **Lo principal:**
  - el motor ya casi no deja pasar un escrito malo como bueno, pero el escrito
    sigue saliendo malo;
  - la regla «no se agrega una red sin retirar otra» no se cumplió: las
    reescrituras pasaron de 204 a 237 y los patrones de 207 a 250 en veinte
    días;
  - la Fase 1 cierra las salidas del NO LISTO;
  - las fases siguientes miden gratis, leen sin IA y sacan los hechos con
    folio; luego el motor escribe familia por familia y la IA solo pule.
- **Las decisiones de Yesid:**
  - 36 esperan, en la sección 9, cada una con su propuesta;
  - 14 ya tomadas, que el motor respeta (9.0).
- **El Word se mandó por el chat.** Después se le agregó la sección 2.5, con lo
  que mostraron las respuestas reales del DGH, y dos decisiones más (D36 y
  D37).

**La rama:** el #920 ya estaba fusionado y el sistema no deja mover la rama a
la fuerza (`--force-with-lease`). Yesid dijo «la que mejor creas pertinente»,
así que los cambios siguen encima de lo ya fusionado, en la misma rama. En el
próximo PR, GitHub muestra solo lo nuevo.

#### PENDIENTE

- **Las decisiones del grupo A del plan (D1 a D5).** Yesid ya pidió el 07-10
  «implementar todas las mejoras necesarias para que ya se deje de salir
  respuestas con NO LISTO»: eso se está trabajando.

#### LO QUE SIGUE

- Ir marcando cada paso del plan con fecha y evidencia a medida que queda hecho
  y probado.

#### CHANGELOG

- `docs/PLAN_MOTOR_OCTUBRE_2026.md` y `docs/PLAN_MOTOR_OCTUBRE_2026.docx`
  (nuevos).
