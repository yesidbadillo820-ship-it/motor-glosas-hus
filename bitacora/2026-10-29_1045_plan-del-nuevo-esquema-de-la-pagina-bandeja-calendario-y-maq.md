### El plan del nuevo esquema de la página: bandeja, calendario de conciliaciones y aspecto de las maquetas (29-10)

**El pedido.** Yesid, 29-10-2026: «Arma el plan del nuevo esquema de trabajo de la página: la bandeja con la ficha completa y el PDF del soporte, el calendario de conciliaciones y el aspecto visual de las maquetas (bitácora 2026-10-29_1016)».

**Lo que se entregó.**
- `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, el plan que siguen los chats que lo construyan. Trae lo que hay y lo que falta, las cinco etapas, lo que no se copia de las maquetas, la seguridad, el costo, las decisiones de Yesid y una lista de avance con casillas.
- `docs/PLAN_NUEVO_ESQUEMA_PAGINA.docx`, el mismo plan en Word con el membrete de SINAC (G-36), 24 hojas. Se armó con el script de la habilidad `oficios-sinac`, sin tocar la plantilla.
- Nueve preguntas para Yesid, **P-144 a P-152**, en la sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`. Todas las propuso Claude, y ninguna frena el arranque.
- **La nota de las 10:16** había quedado en la rama de otro chat sin solicitud de cambio, y se habría perdido. Se trajo a esta rama fusionando esa rama, para que no choque si ese chat le agrega algo.

**Lo que dice el plan, en corto.**
- **Dónde y cómo se construye:** una página aparte, `/v2`, pantalla por pantalla, sin tocar la de hoy. Cada pantalla va con la foto de su maqueta al lado y la aprobación de Yesid en el PC.
- **El orden:**
  1. el armazón e Inicio;
  2. el calendario de conciliaciones;
  3. la bandeja;
  4. las demás pantallas;
  5. el cambio de página, solo con su orden.
- **El calendario va antes que la bandeja:** hoy se pierden la hora y el enlace de cada mesa, noviembre está vacío y el calendario no depende de Y:.
- **Costo en IA de pago: cero.** Son unos seis a ocho chats, uno por etapa.

**Lo que se comprobó en el código (versión `83e8854b`), y que corrige la nota de las 10:16.**
- **El PDF del soporte de Y: ya se ve y se baja de forma segura desde el 03-09** (`/soportes-auto/archivo`). Solo entrega un archivo que el índice conoce para esa factura, y cada apertura queda en la auditoría. La nota decía que solo se bajaban los soportes subidos a una mesa. La bandeja usa esa ruta tal cual.
- **El motor sí tiene una tabla de mesas:** la del acta (`mesas_conciliacion`, desde el 06-10). Pero no tiene hora, enlace, tipo, responsable ni el estado «programada», y solo nace cuando se carga la hoja de trabajo. Por eso el calendario necesita su propia tabla, que después se une al acta. La conclusión de la nota se mantiene.
- **No hay calendario en ninguna parte del motor.**
- **El LISTO / NO LISTO no se guarda:** solo existe mientras se analiza. Ya lo había dicho la nota del 06-10. El plan lo guarda como un dato (paso 3.1), sin red nueva.
- **El documento del paciente no se guarda** (solo en el ADRES). Se leería del RIPS al abrir la ficha.
- **Lo facturado** solo existe para la factura completa, y solo si vino en las hojas I/R.

**Dos cosas que no cuadran (se le avisan a Yesid).**
- **`GET /glosas/{id}` responde con error del servidor si la glosa importada trae la columna RADICADO llena.** El esquema pide un diccionario y la base guarda texto. Comprobado con el esquema; falta ver si las hojas reales de recepción traen esa columna. Esa ruta es la que usan «Responder» en Mis glosas y la vista dividida. Es el paso 3.0 del plan, y Yesid pidió arreglarlo en este mismo chat: quedó hecho, con su nota aparte (`bitacora/2026-10-29_1049_ficha-de-la-glosa-con-radicado.md`).
- **`GET /glosas/{id}` entrega el nombre del paciente a cualquiera con sesión.** Las listas sí aplican la regla de quién lo ve (`_paciente_visible`). La bandeja nueva aplica la regla.

**Cómo se hizo.**
- Tres revisiones del código en paralelo: las pantallas, los datos de la glosa con los soportes, y las conciliaciones.
- Cada dato que entra al plan se comprobó otra vez a mano, con su archivo y su renglón (anexo A del plan).

#### PENDIENTE
- **P-144 a P-152** (sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`): si arranca el plan y en qué orden, y lo demás que decide Yesid.
- **Las maquetas no están en el repositorio.** El docx de Stitch se perdió con el chat de las 10:16 (G-04). El paso 0.1 dice cómo se consiguen una sola vez.

#### LO QUE SIGUE
- En un chat nuevo, que sale más barato: la etapa 1 del plan (`docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`), es decir, las maquetas guardadas, el armazón `/v2` e Inicio.
- Después, la etapa 2: el calendario y la carga de las 145 mesas del Excel.

#### CHANGELOG
- **Nuevo:**
  - `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`;
  - `docs/PLAN_NUEVO_ESQUEMA_PAGINA.docx`, armado con `.claude/skills/oficios-sinac/scripts/armar_oficio.py`.
- **En `docs/DECISIONES_DEL_AUDITOR.md`:** la subsección «Página nueva (`/v2`)» de la sección 7, con P-144 a P-152.
- **Traído de otra rama:** `bitacora/2026-10-29_1016_rediseno-visual-y-calendario-de-conciliaciones.md`, fusionando la rama `claude/fix-import-audit-issues-xRJw7`.
- El arreglo de la ficha (paso 3.0) va en su propia nota.
