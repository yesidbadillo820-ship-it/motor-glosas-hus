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

**El #1573 (Fase 7 del agente) lo fusionó Yesid a las 2:19 p. m.** (commit `ce79943a6`).

**Prueba 2, hecha (18-12, en la tarde).** Yesid corrió `.\tools\POR_VENCER.cmd --gestor YESID`:
- **No le vence nada en los próximos 10 días hábiles.** Las 4.388 suyas que siguen contra el
  reloj ya pasaron su plazo.
- **4.384 son viejas** y solo se cuentan: 3.999 de COOSALUD ($ 13.141.963.175), 349 del
  Dispensario y 30 de la Clínica Chicamocha. Lo más probable, sin comprobar, es que sean lotes
  contestados por fuera del motor (VCO y SIMED) que nunca se marcaron. Inflan Inicio y
  POR_VENCER. Decidir qué se hace con ellas le toca a Yesid.
- **4 vencieron en los últimos 10 días hábiles** ($ 20.147.303). Cruzadas con lo que se halló
  en el disco el 17-12 (`bitacora/2026-12-17_1116_…`):

| Factura | Entidad | Valor | En el motor | Lo que hay en el disco | Qué es |
|---|---|---|---|---|---|
| HUS0000576726 | FAMISANAR | $ 87.100 | LISTO, respondida, 6 de 6 | constancia del correo del 02-12, 2:30 p. m., en `GI-33-5803-2026\SOPORTES` | los nombres son los que deja «Marcar radicada», y el motor la sigue contando: **es lo primero que se prueba** (sin comprobar si es falla o un envío anterior al control de envíos) |
| HUS0000570942 | SEGUROS DEL ESTADO | $ 12.654.362 | LISTO, 136 de 136 | PDF del 01-12 | no se sabe si se subió a SIS |
| HUS0000572027 | MUTUAL SER | $ 3.986.934 | LISTO, 0 de 32 | el robot del 06-11 dejó «error» y «sin_confirmacion» | lo probable es que no haya quedado |
| HUS0000580908 | CAPRESOCA | $ 3.418.907 | sin escrito, 0 de 42 | nada | falta todo |

«0 de 32» en la de MUTUAL SER no quiere decir que salga vacía: el escrito está en la factura
y no en cada renglón, y en ese caso el robot y el MASIVO ponen el escrito de la factura en
todos los renglones (`respuesta_del_concepto.escritos_de_los_renglones`).

**Prueba 2, segunda parte (18-12).** `POR_VENCER.cmd --factura` con las 4 y las 2 de ayer:
- **La HUS0000578311 y la HUS0000582761 sí quedaron radicadas desde el motor el 17-12**:
  la 578311 por correo con el GI-33-5882-2026, y la 582761 por el robot del SIMED con el
  GI-33-5881-2026 (radicado SIMED-582761). La duda de ayer quedó cerrada.
- **La HUS0000576726 tiene el envío del 02-12 en el control de envíos** (GI-33-5803-2026,
  evidencia en el disco) **y una glosa que sigue contra el reloj**. Es una falla del motor.
- **La HUS0000572027 tiene dos glosas contra el reloj**: una de Karen Ortiz (venció el 03-11,
  sin escrito) y la de Yesid (venció el 16-12, LISTO).
- La HUS0000570942 no tiene ningún envío en el motor, y la HUS0000580908 sigue sin escrito.

**Prueba 3: la primera falla real, encontrada y arreglada (P-343).** Un comando de solo
lectura mostró las fichas de cada factura en la base del PC:
- **HUS0000576726: 8 fichas.**
  - La 12028 es la del libro de Cartera. Entró a la 1:20 p. m. del 02-12, con el
    consecutivo 198691, 6 conceptos y la recepción del 12-11. Sigue RESPONDIDA y LISTO.
  - La 12030 la hizo «Analizar glosa» a la 1:22 p. m., con la factura entera: los mismos
    $ 87.100, la misma recepción y sin consecutivo. De ella salió el correo de las 2:30 p. m.,
    y solo ella quedó RADICADA_EN_EPS.
  - Las 12038 a 12043 son las copias ocultas de «Analizar todos», una por concepto.
  - La glosa trae tres códigos (CO0601, CO0701 y TA0801), y «Analizar glosa» solo
    reutiliza una ficha cuando hay uno (`analizar.fila_que_se_puede_reutilizar`). Por eso
    salió aparte. El correo cerró solo la ficha desde la que salió.
- **HUS0000572027: no es la misma falla.**
  - La 6330 es la inicial: consecutivo 196125, recibida el 09-10, de Karen Ortiz,
    RESPONDIDA y sin escrito.
  - La 10120 es la ratificada: consecutivo 199035, recibida el 24-11, LISTO con el texto
    fijo.
  - Son dos vueltas de la misma factura. La ratificada llegó con otro consecutivo, y la
    importación hizo una ficha nueva. Lo que falta radicar es la ratificada. Si la inicial
    debe dejar de correr es una decisión de Yesid (P-344, sección 7).

**El arreglo.**
- Cuando una ficha queda radicada, las otras fichas de la misma glosa quedan radicadas con
  ella (`app/services/fichas_de_la_misma_glosa.py`). Son las de la misma factura, la misma
  recepción y el mismo valor, cuando una de las dos es la ficha suelta de «Analizar glosa».
- Llevan el mismo número, la fecha, quién la radicó, una observación que empieza con
  «Radicada junto con la glosa N» y su renglón en la auditoría.
- La inicial y la ratificada nunca se juntan, ni dos glosas del libro. Si la ficha suelta se
  parece a dos glosas del libro, no se cierra ninguna. Lo que ya estaba así se corrige solo
  al arrancar el motor.
- El control de envíos muestra el envío una sola vez. No cambia escritos, plata ni
  veredictos.

**Cómo se probó.**
- 26 pruebas con la forma real de las dos facturas: sus números, fechas, valores y los 6
  conceptos con sus copias, sin datos del paciente.
- Sin el arreglo fallan 8, las que deben fallar; con el arreglo pasan las 26.
- Pasan las 1.276 pruebas que ya había de radicar, el control de envíos, POR_VENCER y el
  arranque.

**Prueba 3, vuelta a probar en el PC con el mismo caso: pasó (18-12).**
- Yesid fusionó el #1574 a las 3:37 p. m. y lo instaló con `autodeploy_motor_local.cmd YA`.
  El registro del autodespliegue dice «codigo nuevo detectado: 774aac3 — aplicando…» a las
  3:38:05 y «deploy aplicado» a las 3:38:16. `/sistema/version` dio el commit 774aac3, con el
  proceso arrancado a las 3:38:20.
- Al arrancar, `data\servidor.log` anotó a las 3:38:24 p. m.: «[RADICACION] 1 ficha(s) en
  juego cuya misma glosa ya se había radicado en otra ficha quedan radicadas con ella:
  [12028]». En toda la base había **una sola** ficha así, y fue la de la HUS0000576726.
- El primer POR_VENCER salió igual que antes: corrió segundos antes de que el motor
  terminara de arrancar. El segundo dijo «YA ESTÁ RADICADA» una sola vez, el 02/12, con el
  GI-33-5803-2026, por «Correo, desde el motor», con la evidencia en el disco y sin el «OJO».
- Las 8 revisiones del CI de GitHub sobre el commit de la fusión (774aac3) salieron en verde.
- **De paso, una falla de un comando mío.** El primero que di para ver el registro del motor
  buscaba en `servidor.log` y `servidor.alterno.log` a la vez. Con `-Last 12`, las líneas
  viejas del alterno (04-09) taparon las de hoy. Para mirar el registro del motor se busca
  solo en `data\servidor.log`.

#### PENDIENTE

- **HUS0000572027 (MUTUAL SER):** radicar la ratificada (10120) en Zona Ser y en DGH. La
  inicial de Karen espera P-344.
- **Prueba 1 (19-12):** la medición de `[CONEXIONES]`, `QueuePool` y `[VIGIA]` después de 2 o
  3 horas de trabajo. No debe salir ningún «QueuePool», y si sale «[CONEXIONES]» debe decir
  «de 40».
- **Prueba 4, con la HUS0000580908 (CAPRESOCA):** el agente responde la entidad completa,
  ahora que la Fase 7 está en el PC.
- **La HUS0000570942 (SEGUROS DEL ESTADO):** Yesid, 18-12: «la 570942 sí la subí a SIS el
  01-12». Su GI es el GI-33-5795-2026: el 09-12 dijo «5795 seguros»
  (`bitacora/2026-12-09_0939_los-gi-de-yesid-en-el-control-de-noviembre.md`). Falta
  marcarla en el motor con «Ya las radiqué: marcarlas con un GI» (pestaña «Por entidad» de
  «Radicar respuestas a glosas»): ese GI, la fecha 01/12/2026 y la evidencia de SIS. Después,
  `POR_VENCER.cmd --factura HUS0000570942` debe decir «YA ESTÁ RADICADA».
- **Sigue sin arreglo la causa de fondo:** «Analizar glosa» de una factura de varios códigos
  hace una ficha aparte aunque la del libro ya esté en el motor. Con P-343 ya no deja la
  glosa corriendo. Las dos fichas sí se siguen sumando en las cuentas de plata hasta que
  una se oculte. Eso toca el contrato congelado de «Analizar» (Fase 1.2), y va aparte, con
  su prueba.
- Las decisiones P-341, P-342, P-343 y P-344.
- **El repositorio está público.** `gh api repos/yesidbadillo820-ship-it/motor-glosas-hus` dio
  `visibility=public` el 18-12 a las 7:20 p. m. Otro chat lo había visto a las 2:35 p. m. y lo
  anotó como «P-343» en su rama `claude/eager-turing-28bgth` (commit `aaf5bbe8f`), sin
  fusionar. Si sigue público lo decide Yesid. **Choque de números:** en motor-glosas, P-343
  ya es lo de las fichas de la misma glosa (#1574, fusionado a las 3:37 p. m.). Cuando esa
  rama se fusione, su punto pasa al número libre siguiente (P-345), como la P-340 que pasó a
  P-342 el 18-12.
- **Informe de la tarde del 18-12** (pedido a las 7:19 p. m.): entregado en Word con el
  membrete, 6 páginas, hora por hora. Las horas salen del registro de la conversación, de
  los commits y de los PR.

#### LO QUE SIGUE

- Las pruebas del punto 7 del informe, una por una y con casos reales. Cada arreglo que salga
  de ellas va en un solo PR, con su prueba, sobre esta rama
  (`opencode/pruebas-con-casos-reales`).

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`:
  - G-82 (sección 1), con la frase de Yesid del 18-12 y lo que propuso Claude marcado como
    tal;
  - P-343 y P-344 en la sección 7.
- `app/services/fichas_de_la_misma_glosa.py` (nuevo). Qué fichas son la misma glosa
  (`son_la_misma`), cuáles se cierran (`_las_que_cierra`, sin adivinar), y:
  - `cerrar_las_de_la_misma_glosa`, para las radicaciones de ahora;
  - `corregir_las_que_ya_salieron`, para el arranque: cruza primero, sin los escritos, las
    facturas con una ficha radicada y una en juego;
  - `con_cual`, que lee la observación.
- `app/services/radicacion_eps.py`: `dejar_radicada` y `confirmar_radicada` llaman a
  `_con_sus_fichas`, aparte y después de radicar. Si falla, la glosa sigue radicada y se dice
  en el registro.
- `app/arranque/ciclo.py`: el arranque corre `corregir_las_que_ya_salieron`, después de
  `corregir_las_marcadas_a_mano`.
- `app/services/control_de_envios.py`: la ficha radicada junto con otra no se repite. Si la
  otra no sale en la lista, lleva su canal y su GI.
- `tests/test_services/test_fichas_de_la_misma_glosa.py`: 26 pruebas.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `docs/POR_VENCER.md`: lo nuevo, con el caso real.
