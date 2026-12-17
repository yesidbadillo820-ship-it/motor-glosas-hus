### Auditoría, Fase 2, etapa 4: la entidad, los códigos y el valor de analizar (10-12)

Yesid, el 10-12: «sigue y no te detengas, completa todo el plan». Del plan, lo que se puede
hacer desde la nube es la Fase 2 de su auditoría: partir `analizar` en pedazos, sin cambiar
lo que hace, una etapa por PR. Las etapas 1, 2 y 3 se fusionaron el 09-12 (#1449, #1450 y
#1452).

Lo que se hizo:

- **La etapa 4.** Son los 260 renglones que la etapa 3 había dejado entre ella y la etapa 2.
  Se mudaron tal cual a `GlosaService._la_entidad_y_los_codigos`. Hacen esto:
  - la entidad corregida por el texto;
  - los ejemplos que no se le sirven a una ARL o a un régimen propio;
  - los códigos de la glosa y los subconceptos;
  - el valor de cada causal;
  - de dónde sale el CUPS, las unidades y el código SOAT de la entidad;
  - y el «sin glosa no hay dictamen».

  Comparados renglón por renglón con el original: idénticos. `analizar` pasa de 9.197 a
  8.961 renglones (con el #1493 ya fusionado).
- **Las dos trampas de esta etapa,** que la etapa 3 había dejado anotadas: el tramo escribe
  en `self` y trae `import` dentro. Se revisaron con el árbol de Python y no cambian nada
  (detalle en `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3j).
- **Una prueba que buscaba una marca en el texto de `analizar`** («[SUBCONCEPTOS]») ahora
  la busca en la etapa. Además mira que la etapa vaya antes de elegir el camino, que es lo
  que cuida.
- **La red de la etapa:** 291 archivos y 9.126 pruebas, que pasan. La primera red, armada
  como la de la etapa 3, se quedó corta (177 archivos): le faltaban los 114 que llaman a
  `analizar` a través de las rutas de la página. Desde aquí cada red los lleva.
- **Los daños a propósito:** se dañó, uno por uno, cada uno de los 11 valores que devuelve
  la etapa, y la red notó los 11. No hizo falta una prueba nueva.
- **La batería completa:** VERDE. 39.490 pruebas pasan y 112 se saltan, en 27 min 36 s;
  el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,11 % y el piso
  subió de 87,70 % a 87,80 %.
- **Tablero:** quedaron marcadas o al día cosas que ya estaban hechas:
  - F6: la semana se cerró y Yesid decidió P-295 c) (#1460, fusionado el 09-12);
  - la Fase 1 de la auditoría, fusionada el 09-12 (#1445);
  - la Fase 3: fusionada el 09-12 (#1446); queda solo encender la CSP, porque los 480
    minutos se quedan (P-311, (3));
  - la Fase 4: 4.1 y 4.3 fusionadas el 09-12 (#1447 y #1451), y la base del PC comparada
    el 10-12, «IGUAL AL MODELO». 4.2 y 4.4 siguen esperando el PC;
  - la Fase 5, fusionada el 09-12 (#1448), sigue sin fecha de cierre.
- **Lo que decía el #1493 de «Corregir a mano», al día.** Yesid fusionó el #1493 el 10-12
  a las 11:35. Ese mismo día otra sesión había fusionado el #1496 (HUS0000580254): con
  «Corregir a mano», la respuesta de DGH o `pegar_escritos_en_el_motor.py`, el recuadro
  del gate sale siempre, porque el texto es de una persona. Git no vio choque y las dos
  cosas encajan: el recuadro sale primero, y lo del #1493 queda para «Refinar», la nota de
  una sección de varios códigos y la recalificación de lo LISTO viejo. Pero la guía del
  gate, su bitácora, un comentario y dos pruebas decían «Corregir a mano». Quedaron al día,
  sin cambiar código: las dos pruebas ahora se llaman «refinado».

#### PENDIENTE

- Lo que sigue de la Fase 2: el final de `analizar` (el armado del escrito) y el bloque
  gigante del medio, por partes, una etapa por PR.

#### LO QUE SIGUE

- La etapa 5 de la Fase 2: el final de `analizar`.

#### CHANGELOG

- `app/services/glosa_service.py`: nuevo `_la_entidad_y_los_codigos` (la etapa 4) y su
  resultado `_LaEntidadYLosCodigos`. `analizar` la llama en el mismo punto.
- `tests/test_services/test_subobjeciones_en_todos_los_caminos.py`: la marca se busca en la
  etapa, y se mira que la etapa vaya antes del texto fijo.
- `tests/golden/piso_de_cobertura.json`: el piso de `glosa_service.py` sube a 87,80 %.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3j y el punto 7 de la sección 4.
- `PROYECTO.md`: la Fase 2 con la etapa 4, y F6, la Fase 1, la 3, la 4 y la 5 al día; el
  renglón de P-295 dice que el #1493 se fusionó.
- Lo del #1493, sin cambiar código:
  - `app/services/escrito_cambiado.py`: el comentario del freno dice qué camino le queda;
  - `tests/test_services/test_el_freno_del_gate_habla_del_texto_final.py`: dos pruebas
    renombradas («refinado») y el encabezado de su sección;
  - `docs/QUALITY_GATE_F6.md` y la bitácora del #1493: «Corregir a mano» al día con el
    #1496.
