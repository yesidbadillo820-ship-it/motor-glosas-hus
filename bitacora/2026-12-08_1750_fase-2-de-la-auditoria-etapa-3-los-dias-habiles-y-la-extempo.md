### La Fase 2 de la auditoría, etapa 3: los días hábiles y la extemporaneidad de `analizar` en su función (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3i). Una etapa por PR, como pide el plan.

**Lo que se hizo.**

- Los 97 renglones que cuentan los días hábiles, deciden la extemporaneidad y leen lo que el
  hospital acepta en el texto quedaron tal cual en `GlosaService._contar_los_dias`.
- `analizar` recibe de vuelta siete valores con los mismos nombres.
- Se escogió esta etapa, y no la que sigue a la 2, porque es la más limpia: no escribe en
  `self`, no se lee con `locals()` y ninguna prueba busca su texto. La que sigue a la 2 (la
  entidad, los códigos y el valor) queda para otra etapa.

**Cómo se probó.**

- Los 97 renglones, comparados con el original renglón por renglón: idénticos.
- La red de la etapa (los 112 archivos que llaman a `analizar`, los que leen su texto y los
  de sus temas): 11.215 pruebas, pasan.
- Se dañó a propósito cada uno de los siete valores que devuelve la etapa. La red notó cinco;
  los otros dos (dos avisos del final del escrito) no tenían prueba, y con las dos nuevas
  quedan siete de siete.
- Batería completa: **VERDE** en `61cea2de3` (la punta, encima del #1451): 38.355 pruebas y
  los 347 casos del juego dorado. La cobertura de `glosa_service.py` subió de 87,82 % a
  88,03 %, y el piso de la Fase 1.3 subió de 87,50 % a 87,70 %. Tardó 25 minutos.

#### PENDIENTE
- Tres pruebas dependen del reloj y fallan cuando la máquina está cargada, aunque el código
  esté bien. Se vio en las baterías del 08-12:
  - la de los botones (`test_cada_boton_tiene_manejador.py`) tarda 13,7 s y su tope es 20 s;
  - la del lote (`test_el_lote_como_tablero.py`) espera solo 20 milésimas;
  - la del robot de Mutual Ser (`test_responder_glosas_mutual_ser.py`) depende del ritmo del
    portal falso.

  No se cambiaron: lo decide Yesid. Mientras tanto, la batería se corre sin nada al lado.
- Las siguientes etapas: la entidad, los códigos y el valor (entre la 2 y la 3), el final de
  `analizar` y el bloque gigante del medio, por partes.

#### LO QUE SIGUE
- La siguiente etapa de la Fase 2, si Yesid quiere que siga (P-311, punto 7).

#### CHANGELOG
- `app/services/glosa_service.py`: `_LosDias` y `GlosaService._contar_los_dias` (97
  renglones de `analizar`, tal cual).
- `tests/test_services/test_la_etapa_3_de_analizar_entrega_sus_avisos.py` (nueva): los dos
  avisos del final del escrito.
