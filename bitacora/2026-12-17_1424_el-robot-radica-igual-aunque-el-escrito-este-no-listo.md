### El robot del portal radica igual aunque el escrito esté NO LISTO, si el gestor lo decide (17-12)

**Lo que pasó.** A las 2:12 p. m. el ensayo del SIMED de la HUS0000582761 (Dispensario)
terminó bien: leyó las 96 objeciones, casó cada una con el escrito de su servicio, y la
#1 ($ 1.369.390, que no dijo su servicio) entró por la plata que le faltaba, al peso, al
110A01. Al oprimir «🤖 Radicar en SIMED (Dispensario)», la ventana dijo: «No se le pidió
al robot: El motor la dejó NO LISTO: Concepto 1 (CL0101): No se sabe a qué entidad se le
responde».

Esa misma mañana Yesid había fijado la regla para el correo (G-79, FAMISANAR
HUS0000578311): «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS VOY A ENVIAR». El correo ya
tenía su «Enviar igual a …», y el robot del portal no.

**Lo que se hizo.**
- La ventana de «Marcar radicada» trae **«🤖 Radicar igual en <portal>»** cuando el motor
  dejó la glosa NO LISTO. También aparece sola si el motor la frena por la calidad del
  escrito en el momento de pedirla.
- El motor frenaba dos veces: al pedirla y cuando el robot la toma. Si solo se quitaba el
  primer freno, la glosa caía en el segundo a «para una persona». Por eso la decisión del
  gestor viaja en el trabajo del robot, con el motivo que la frenaba, y vale en las dos
  revisiones. Solo vale para esa glosa y ese trabajo.
- Cuando el portal confirma, la glosa queda radicada con el GI, y la radicación dice «Se
  radicó con el escrito NO LISTO PARA RADICAR por decisión de <gestor> (G-79): <motivo>».
  La auditoría lo anota aparte.
- Lo que no se salta: que la glosa esté respondida, el borrador del piloto automático, y
  que cada renglón tenga su texto y su código (sin eso el robot no tiene qué escribir en
  el portal).
- **El agente de bots ya no pierde el motor cuando falla la red del PC.** A las 2:13 p. m.
  dijo «No hay respuesta del motor (… getaddrinfo failed)». Se había abierto mientras el
  motor se reiniciaba (autodespliegue `YA`), no lo encontró en el PC y siguió con la
  dirección de internet. Ahora, si nadie le dio una dirección, vuelve a mirar si el motor
  contesta en el mismo PC (`127.0.0.1:8080`) cuando falla una consulta, y cada 2 minutos.
  Si contesta, sigue con él. La versión del agente pasó a 2026-12-17.1: la pantalla de
  bots avisa si en el PC quedó abierto uno viejo.

**De paso, ya verificado.**
- FAMISANAR HUS0000578311 salió a las 14:01 desde el motor, con «Enviar igual».
  - Fue a 4 direcciones de famisanar.com.co, con el GI-33-5882-2026 y el PDF de 707 KB.
  - Gmail contestó 200 OK.
  - La constancia y el .eml están en la carpeta del GI, que Yesid subió al chat.
- La batería completa sobre el código ya fusionado (#1557) salió VERDE: 41.323 pruebas,
  30 min 13 s, cobertura 88,61 %.
- «El motor no contestó en 30 segundos» (Bandeja, 1:44 p. m.). Ese aviso sale cuando el
  motor está prendido pero no contesta; si está apagado, el aviso es «No hay conexión».
  - Se midió en la nube un motor de ensayo con 12 análisis seguidos.
  - Contestó siempre: la peor respuesta tardó 0,3 s.
  - Un análisis común no lo traba.
  - Falta medir un grupo grande de «Analizar todos», como los 413 renglones CO0701 de la
    578311 (ver PENDIENTE).

#### PENDIENTE
- HUS0000582761: en el PC, autodespliegue `YA` y agente de bots de nuevo; después «Marcar
  radicada» → GI-33-5881-2026 → «🤖 Radicar igual en SIMED (Dispensario)».
- Medir si copiar la respuesta a un grupo grande de «Analizar todos» (413 renglones)
  traba el motor. `copiar_al_grupo` corre dentro del único hilo del motor. La herramienta
  de medición está escrita (fuera del repositorio) y falta correrla.
- Salud Mía 586304 y 586319 por correo, y SANITAS 585496: con «Enviar igual» si salen NO
  LISTO.

#### LO QUE SIGUE
- Si la medición del grupo grande muestra que traba el motor, pasar `copiar_al_grupo` a
  un hilo aparte, con su prueba.

#### CHANGELOG
- `app/services/radicacion_eps.py`:
  - `motivo_no_radicable(..., aunque_no_listo=False)`;
  - `motivo_de_calidad()` nuevo: el veredicto NO LISTO y los escudos 13, 9 y 15;
  - `encolar(..., aunque_no_listo=False)`;
  - `reclamar_una` respeta la decisión de la corrida (`la_pidio_aunque_no_listo`).
- `app/services/robot_desde_la_ventana.py`:
  - `pedir_al_robot(..., aunque_no_listo=False)`: la corrida lleva `aunque_no_listo` y
    `motivo_no_listo`, y el freno de calidad sale con el motivo `NO_LISTO`;
  - `la_pidio_aunque_no_listo()`;
  - `al_confirmar_el_portal` anota G-79 en la radicación y en la auditoría
    (`RADICADA_NO_LISTA_POR_DECISION_DEL_GESTOR`).
- `app/api/routers/glosas.py`: `RadicarConElRobotInput.aunque_no_listo`.
- `static/v2/v2-bandeja.js`: el aviso y el botón «🤖 Radicar igual en …»
  (`data-robot="radicar-igual"`), el cuerpo `aunque_no_listo`, y el aviso se abre con el
  motivo `NO_LISTO`.
- `tools/agente_bots_hus.py`: `motor_al_que_hablar()` vuelve al motor de su propio PC.
  `VERSION` y `bots_hus.VERSION_AGENTE` pasan a 2026-12-17.1.
- Pruebas: `tests/test_services/test_radicar_igual_con_el_robot.py` (21).
- Docs:
  - `docs/DECISIONES_DEL_AUDITOR.md` (G-79 en el robot, lo propuso Claude);
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`;
  - `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`;
  - `tools/README_AGENTE_BOTS.md`.
