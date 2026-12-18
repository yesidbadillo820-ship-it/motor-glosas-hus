### Informe del 1 al 18-12 y empezar con pruebas (18-12)

**Qué pidió Yesid.** El 18-12, después de fusionar el #1572, desplegarlo con `YA` y correr la
medición del registro: «quiero un informe de todo lo que e pedido y de lo que se ha realizado
bien detallado y que mejoras han dado al motor que a servido y que sigue igual y vamos a
empezar con pruebas porque me dices siempre ya esta y mando a radicar una eps y ese dia me
toca hacer mil PR porque nada quedo listo». Antes había escrito: «para mi esta exactamente
igual».

**Lo que se entregó.** `INFORME_MOTOR_GLOSAS_18122026.docx`, 7 hojas con el membrete de SINAC
(habilidad `oficios-sinac`). Sale de las 258 notas de la bitácora de diciembre, de los PR
fusionados, del registro de decisiones y de la medición del PC. Trae:

1. La respuesta corta. En diciembre se fusionaron 210 PR en 13 días hábiles (33 el 09-12 y
   25 el 10-12). Casi todo se dio por «listo» con la batería, que usa datos armados, y no con
   un caso real en el PC. Por eso el día de radicar salían las fallas.
2. Lo de hoy: la lentitud (#1572), el folio que era fecha, el agente de IA (fases 0 a 7 y
   el primer lote real: 8 de 13 frenados) y el CI de GitHub.
3. Lo radicado desde el motor en diciembre (10 facturas, con su GI y su canal), lo que falló
   el día de radicar y las dos sin constancia de radicación en el motor (578311 FAMISANAR y
   582761 Dispensario).
4. Lo que sirvió, probado con un caso real en el PC.
5. Lo que se entregó y nunca se probó con un caso real (14 cosas, con su PR y lo que falta).
6. Lo que sigue igual.
7. El plan de pruebas, con la regla nueva (G-82) y los comandos de las dos primeras.

**La medición del PC (18-12, 2:0x p. m.).** Todos los «QueuePool limit of size 5 overflow 10»
son de antes del despliegue (10:39, 11:52 y de 1:08 a 1:10 p. m.). El motor nuevo arrancó a
las 2:00; el vigía de 5 s anotó un solo aviso, a las 2:01, durante el reinicio. Falta la
misma medición después de un día de trabajo.

**La regla nueva, en el registro como G-82.** La frase es de Yesid; lo que quiere decir en
la práctica lo propuso Claude en el informe:
- no se dice «listo» sin una prueba con un caso real en el PC, y el caso que pasa se graba en
  el juego dorado;
- antes de radicar una entidad, el día anterior se hace un ensayo general;
- lo que falle va en un solo PR con su prueba, y se vuelve a probar con el mismo caso.

#### PENDIENTE

- **Prueba 1 (19-12):** la medición de `[CONEXIONES]`, `QueuePool` y `[VIGIA]` después de 2 o
  3 horas de trabajo. No debe salir ningún «QueuePool», y si sale «[CONEXIONES]» debe decir
  «de 40».
- **Prueba 2:** `.\tools\POR_VENCER.cmd --gestor YESID` para escoger la próxima entidad. De ahí
  salen el ensayo general, el lote pequeño del agente y el robot en ensayo (pruebas 3 a 5).
- Confirmar si la HUS0000578311 (FAMISANAR) y la HUS0000582761 (Dispensario) se radicaron por
  fuera del motor. Si se radicaron, marcarlas en el motor; si no, van primero.
- El #1573 (Fase 7 del agente), en verde, por fusionar.
- Las decisiones P-341 y P-342 del agente.

#### LO QUE SIGUE

- Las pruebas del punto 7 del informe, una por una y con casos reales. Cada arreglo que salga
  de ellas va en un solo PR, con su prueba, sobre esta rama
  (`opencode/pruebas-con-casos-reales`).

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: G-82 (sección 1), con la frase de Yesid del 18-12 y lo
  que propuso Claude marcado como tal.
- Sin cambios de código. La nota viaja con el siguiente cambio de código de esta rama.
