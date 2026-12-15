### Auditoría, Fase 2b, parte 4: las funciones grandes que pedían algo más (11-12)

Sigue las órdenes de Yesid del 10-12 («sigue y no te detengas, completa todo el plan»;
«completame todo a mas tarde el sabado a las 6: pm»). Sale de la rama de la parte 3, con
`motor-glosas` traída antes (merge normal, sin forzar nada). Se trajo hasta el #1512, sin el
#1514 (COOSALUD v7), que deja la batería en ROJO por una prueba ajena a esta parte (la arregla
el #1516). El 14-12, con lo fusionado hasta el #1520, GitHub marcó choques sin renglones en
conflicto (dos bases de fusión), y se trajo `motor-glosas` otra vez, ya con el #1514 y el #1516.

Lo que se hizo:

- **8 funciones más, en tramos** (las siete que pasaban de 300 y la portada del PDF
  consolidado, que tenía exactamente 300): `_procesar_filas_conceptos`, `_procesar_filas_hoja`, `_analizar_impl`, `lifespan`, `armar`, `_defectos_que_bloquean`, `_la_revision_del_escrito_de_la_ia`, `_portada_del_consolidado`. Juntas pasan de 5.355 a 1.774
  renglones. Cada tramo tiene, tal cual, los renglones que estaban en la función.
- **La herramienta aprendió cinco cosas:** partir métodos, funciones internas, dentro de un
  `try` y dentro de un ciclo, y respetar los `global`, los `await` y los `except X as e`.
  Dentro de un `try` se niega si un error a la mitad del tramo pudiera dejar algo distinto de
  como quedaba antes. Por eso se quedan donde estaban los contadores de la recepción, el número
  de factura que lee el `except` del OCR y lo que la revisión del escrito de la IA devuelve.
- **No cambia nada de lo que hacen.** Se probó primero con trece casos armados (siete que debe
  partir, seis que debe negarse) y al revés: obligada a partir donde se niega, el resultado
  cambia. Después, cada función rearmada quedó idéntica a la de antes, ninguna función interna
  cruza un corte, el alcance exacto da 0 errores y las pruebas de cada módulo pasan.
- **Las pruebas:**
  - ocho que leían el código como texto lo leen ahora con sus tramos (cuatro de
    `_analizar_impl` y cuatro del arranque);
  - las de la estructura de los tramos encuentran también los métodos y las funciones
    internas;
  - el texto del análisis incluye los tramos nuevos de `glosa_service`;
  - la del tope de 300 queda con ninguna: ninguna función de `app/` pasa de 300 renglones en su lista, y pide «menos de 300»: una de
    exactamente 300 también falla.
- **De paso se arreglaron dos defectos de la herramienta** (no del motor): los textos de varios
  renglones que se corrían, y cómo se recorría lo que sigue a un `try`.
- **La batería completa:** VERDE: 40.407 pruebas pasan y 110 se saltan, en 27 min 4 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,63 % (el piso de la Fase 1.3 sigue en 88,30 %)
- **La primera batería salió en ROJO** (19 de 40.287), y quedó resuelto: una prueba era de
  aquí (la del vigía del bucle, que leía el arranque desde «async def lifespan» hacia abajo) y
  las otras 18 venían de `motor-glosas`: 17 del robot de COOSALUD y de su informe necesitan
  `pypdf`, que faltaba en este equipo, y la del `.cmd` sin pausa del #1514.
- **La batería final de esta parte y la 3.4 juntas (14-12) salió en ROJO por una prueba ajena:**
  la de la lista de la Papelera tenía escrita la fecha del 12-11-2026, y la lista solo muestra
  lo borrado en los últimos 30 días. Desde el 12-12 a la 1:05 p. m. fallaba en todas las ramas,
  también en `motor-glosas`. Quedó con el arreglo del #1523 (chat de COOSALUD): el «hoy» de la
  papelera fijo en el día siguiente al borrado. El de aquí («ayer») se juntó con ese al
  fusionar el #1525 y se quitó el mismo 14-12 (`bitacora/2026-12-14_1218_…`).

#### PENDIENTE

- Nada de la Fase 2b.
- Que `pypdf` quede en `requirements-dev.txt` (lo propuso Claude): sin ella, en un equipo
  nuevo fallan 17 pruebas del robot de COOSALUD. El robot es del chat de COOSALUD; aquí solo
  se avisa.
- Fusionar, en orden, los PR de las etapas 8 a 14 y después los de la Fase 2b (los fusiona
  Yesid).

#### LO QUE SIGUE

- Lo que decida Yesid de la sección 4 de la guía de la auditoría.

#### CHANGELOG

- `app/api/routers/analizar.py`, `app/arranque/ciclo.py`, `app/services/dictamen_pdf.py`, `app/services/glosa_service.py`, `app/services/paquete_coosalud.py`, `app/services/recepcion_service.py`: 8 funciones partidas en tramos del mismo módulo.
- `tests/el_analisis.py`: `fuente_con_sus_tramos` también para métodos, `donde_esta`, y las
  8 en `TRAMOS_DE_LAS_FUNCIONES`.
- `tests/test_services/test_las_funciones_partidas_con_llamadas_escritas.py` y
  `test_las_funciones_del_modulo_partidas_en_tramos.py`: encuentran métodos.
- `tests/test_services/test_las_funciones_del_motor_no_pasan_de_300.py`: `TODAVIA_PASAN` al día.
- Ocho pruebas leen la función con sus tramos: `test_analisis_rag_ceguera.py`,
  `test_autopilot_resiliencia.py`, `test_medir_tiempos_de_analizar.py`,
  `test_el_motor_mira_el_servidor_de_soportes.py`, `test_arranque_y_salud.py`,
  `test_ronda_06ago.py`, `test_seed_clausulas_al_arranque.py` y
  `test_el_motor_trabado_se_levanta_solo.py`.
- `tests/el_analisis.py`: el texto y los árboles del análisis incluyen los tramos del módulo de
  `glosa_service`.
- `tests/test_tools/test_medir_tiempos_de_analizar.py`: el mensaje de la validación se mira en el
  árbol.
- `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`: la prueba de la lista
  (`test_trae_por_que_cuando_y_quien`) quedó con el arreglo del #1523; el «ayer» de aquí se
  quitó el 14-12.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3x.
- `PROYECTO.md`: la Fase 2b.
