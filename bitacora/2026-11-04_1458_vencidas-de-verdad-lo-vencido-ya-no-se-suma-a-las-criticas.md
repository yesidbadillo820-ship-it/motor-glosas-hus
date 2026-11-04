### «Vencidas» de verdad: lo vencido ya no se suma a las críticas (04-11)

Yesid lo pidió el 04-11-2026: «Corrección de "Vencidas": Recuerda que tienes
pendiente un PR aparte para arreglar el cálculo global de las vencidas, para que
no sigan sumándose por error a las críticas, ya que nunca bajan de 0».

**Qué pasaba.**
- El motor cuenta los días hábiles que le quedan a cada glosa: 20 desde la
  recepción.
- La cuenta no bajaba de 0, y Vencimientos solo llama VENCIDA a la glosa que
  está por debajo de 0.
- Por eso, en «Radicación y plazos» salía «Vencidas 0» y todo lo vencido se iba
  a «Críticas 3.903». La barra de la izquierda decía «3903 por vencer».
- Las pantallas viejas ya estaban hechas para números negativos («Vencida hace
  5d», «Vence HOY»). El tope en 0 lo puso el cálculo, y eso las apagó.

**Lo que cambió.**
- **Los días bajan de 0:**
  - 0 es el último día, y todavía es a tiempo. Es la misma cuenta de la
    extemporaneidad del motor: más de 20 días es extemporánea;
  - −3 es «vencida hace 3 días hábiles».
- **Vencimientos** («Radicación y plazos» → «Lo que vence», y la página
  clásica):
  - «Vencidas» cuenta las vencidas;
  - «Críticas», solo las de 0 a 2 días;
  - la columna «Días» dice «Vencida hace 12» o «Vence hoy».
- **La bandeja:**
  - tiene una pestaña nueva, «Vencidas»;
  - «Vencen en ≤ 2 días» ya no las trae;
  - cada glosa dice «Vencida hace N días» o «Vence hoy», no «0 días».
- **Inicio:**
  - «N glosas ya se vencieron», con enlace a esa pestaña, va aparte de «N vencen
    en 2 días hábiles o menos»;
  - la tarjeta dice «Además, N ya vencidas».
- **La barra de la izquierda** dice «N vencidas» si las hay; si no, «N por
  vencer».
- **El saludo de la mañana** (`/vida/saludo`):
  - dice «🚨 N vencidas» aparte de «⏰ N por vencer»;
  - no dice «sin pendientes» si hay vencidas.

  Lo atrapó la batería completa: al separar las vencidas, el saludo dejó de
  contarlas, y una glosa vencida hace 45 días salía como «sin pendientes».
  Contra eso estaba hecha esa prueba.
- **«Mis glosas»** (página clásica):
  - «VENCIDA» solo por debajo de 0. Con 0 dice «Vence hoy», en rojo y no en
    negro;
  - el saludo cuenta las de 0 días entre las urgentes. Antes el 0 se volvía 999
    y quedaban por fuera.
- **El informe de gestión:** la glosa contestada el día 20 cuenta «a tiempo».
  Antes salía fuera de tiempo.
- **Lo que no cambia:**
  - cuántos días son: siguen 20 (P-95 sigue pendiente; CO-03 dice 15);
  - los correos: el aviso de vencimientos sigue apagado (P-03), y el botón
    «Notificar» de coordinación solo simula, salvo que se le diga otra cosa.

**Ojo, lo que se va a ver** (mandamiento 8). Las cifras cambian de golpe: las
glosas viejas que no se han radicado en la EPS pasan de «Críticas» a «Vencidas».
Eso incluye las RESPONDIDAS sin radicar (regla del 30-10). No se vencieron hoy:
ya lo estaban. Vencidas más Críticas debería dar lo mismo que antes daban solo
las Críticas.

#### PENDIENTE

- **Probar en el PC** después de fusionar (sesión normal):
  - «Radicación y plazos» → «Lo que vence»: «Vencidas» ya no está en 0;
  - la suma de Vencidas y Críticas da lo mismo que antes daban las Críticas
    (3.903 el 04-11, si no ha entrado nada nuevo);
  - en la bandeja, la pestaña «Vencidas» da la misma cifra.
- «Lo urgente de hoy» (el asistente) cuenta como críticas las de 0 a 3 días, y
  Vencimientos las de 0 a 2. No se tocó, porque no era parte del arreglo. Se
  iguala si Yesid quiere.
- P-95: ¿el plazo es de 20 o de 15 días?

#### LO QUE SIGUE

- Los paquetes por entidad (fase 2 de la radicación).

#### CHANGELOG

- `app/services/vencimiento_dinamico.py`: `dias_restantes_hoy` sin tope en 0.
- `app/services/bandeja_glosas.py`:
  - `_vencidas()` es nueva;
  - `_por_vencer()` ya no trae las vencidas;
  - `lista(…, vencidas=)`;
  - `resumen()` cuenta las vencidas aparte.
- `app/api/routers/bandeja_glosas.py`: `?vencidas=true`.
- `app/api/routers/glosas.py` («Mis glosas»): VENCIDA por debajo de 0, «Vence
  hoy» y rojo con 0.
- `app/services/informe_gestion.py`: «a tiempo» hasta el día 20, incluido.
- `app/api/routers/vida.py`: `/vida/saludo` trae `vencidas`, y `sin_pendientes`
  pide que no haya ni vencidas ni por vencer.
- Pantallas:
  - `static/v2/v2-bandeja.js`: la pestaña «Vencidas» y `plazo()`;
  - `static/v2/v2-inicio.js`;
  - `static/v2/v2-base.js`: la barra de la izquierda;
  - `static/v2/v2-pantallas.js`: `diasQueQuedan`;
  - `static/index.html`: el saludo de «Mis glosas» y el de la mañana.
- Pruebas:
  - nuevas: `tests/test_frontend/test_las_vencidas_van_aparte.py` (corre las
    funciones con Node) y `tests/test_services/test_informe_gestion_a_tiempo.py`;
  - ajustadas las que dejaban fijado el tope en 0: `test_vencimiento_dinamico`,
    `test_motor_vencimientos`, `test_bandeja_de_glosas`, `test_mis_glosas_tope`,
    `test_lo_urgente_de_hoy_habla_claro` y `test_vida`.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-23.
