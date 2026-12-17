### Auditoría, Fase 2, etapa 14: analizar queda como coordinador de 102 renglones (10-12)

Sigue la orden de Yesid del 10-12: «trabaja dia y noche sin parar que los PR los hago yo …
completame todo a mas tarde el sabado a las 6: pm». Es la última etapa de partir `analizar`
sin cambiar lo que hace (Fase 2 de su auditoría). Sale de la rama de la etapa 13.

Lo que se hizo:

- **`analizar` es ahora un coordinador.** Después de la etapa 13 ya no le quedaba ni una
  regla, pero seguía pasando de una etapa a otra, nombre por nombre, lo que cada una
  devolvía: 565 renglones. Ahora lo que se va sabiendo vive en un solo dict (`sabido`),
  cada etapa declara lo que toma (`_ENTRADAS_DE_LA_ETAPA_N`) y lo que devuelve se guarda
  ahí. `analizar` queda en **102 renglones**: la meta de la auditoría era menos de 300, y
  empezó con 9.327. Su explicación dice las doce etapas en el orden en que corren.
- **No cambia nada.** Un programa comparó, etapa por etapa, el `analizar` de la etapa 13
  con el nuevo: cada etapa recibe lo mismo, de la misma manera, y lo que devuelve se guarda
  con los mismos nombres. Lo que un camino no crea sigue sin existir. El resto del archivo
  quedó igual, renglón por renglón.
- **Una prueba nueva** (`test_analizar_es_un_coordinador.py`, 52 pruebas): que `analizar`
  siga corta y sin reglas, que llame las doce etapas en su orden, que cada etapa reciba
  exactamente lo que pide y nunca algo que todavía no existe. Se le hicieron cuatro daños a
  propósito y los notó todos.
- **Lo que queda, dicho claro:** la auditoría también pone como señal que la función más
  grande tenga menos de 300 renglones. Hoy la más grande es `_el_camino_de_la_ia` (4.152
  renglones); le siguen `_la_revision_de_las_citas` (1.984) y `_las_redes_del_final`
  (1.390). Partirlas es el mismo trabajo, por dentro de cada etapa.
- **La batería completa:** La batería completa, VERDE: 39.549 pruebas pasan y 112 se saltan, en 22 min 43 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,28 % (el piso de la Fase 1.3 sigue en 88,10 %).

#### PENDIENTE

- Partir por dentro las etapas grandes, empezando por `_el_camino_de_la_ia`, si Yesid lo
  quiere: es la señal de la sección 7 de la auditoría.
- Fusionar, en orden, los PR de las etapas 4 a 14 (los fusiona Yesid).

#### LO QUE SIGUE

- La Fase 2 quedó hecha. Lo que sigue del plan depende del PC o de Yesid: la Fase 4.2 y
  4.4 (medir con datos reales y decidir SQLite o PostgreSQL) y encender la CSP (Fase 3).

#### CHANGELOG

- `app/services/glosa_service.py`: `analizar` como coordinador; nuevas `_Entradas`,
  `_tomar`, `_guardar` y `_guardar_campos`, y las tablas `_ENTRADAS_DE_LA_ETAPA_N` y
  `_CAMPOS_DE_LA_ETAPA_N`.
- `tests/test_services/test_analizar_es_un_coordinador.py`: nueva.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3t y el punto 7 de la sección 4.
- `PROYECTO.md`: la Fase 2 marcada como hecha.
