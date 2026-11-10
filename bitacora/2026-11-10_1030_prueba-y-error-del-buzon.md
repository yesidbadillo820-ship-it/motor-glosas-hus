### Prueba y error del Buzón (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, mientras tanto sigue con el siguiente
botón». Es el tercero de la prueba y error del menú, después de Inicio y Subir Excel
(`2026-11-09_1451_prueba-y-error-inicio.md`, `2026-11-09_1524_prueba-y-error-subir-excel.md`).

**Qué hace.** Es la lista de los problemas que encuentran los bots, **una fila por
causa**, no un aviso por cada caso. Cada fila dice:
- quién la arregla: el archivo (el dato vino mal), una persona o el motor;
- su gravedad;
- qué hacer;
- los casos con su evidencia (hoja y fila del libro).

Tiene su seguimiento: **En revisión → Resuelta → Verificada** sola, si un proceso
posterior ya no lo encuentra. Si vuelve a salir, se reabre sola. También se puede
**Descartar** o **volver tarea de mejora**. Hoy lo alimentan dos bots: la revisión del
Libro de Cartera (Subir Excel) y el robot de MUTUAL.

**Quién lo ve.** Coordinación y administración. El gestor no lo tiene en el menú; si
entra por el enlace, la pantalla le dice «El buzón lo trabaja la coordinación», y la
ruta le contesta 403.

**Nota: 6 de 10. Se queda**, pero solo para lo que tiene una causa que arreglar.
- **Lo bueno:** el mecanismo funciona, y la prueba en vivo lo comprobó.
- **Lo que le baja la nota:** tres de sus cinco filas son avisos de plazo que ya están en
  otras pantallas, y solo lo alimentan dos bots.

**La prueba en vivo.** Se hizo en la copia de prueba, todo ficticio, con las 5
incidencias que dejó el libro ficticio del 09-11.
- **Rápido:**
  - abre en 0,14 s;
  - los casos de una incidencia salen en 0,14 s;
  - cada botón responde entre 0,08 y 0,24 s;
  - la página no dio ningún error.
- **La nota es obligatoria.** «Resuelta…», «Descartar…» y la tarea no dejan pasar la
  nota vacía ni con menos de 4 letras.
- **Hace lo que promete.** Se volvió a subir el mismo libro, pero sin facturas glosadas
  por el total. Pasó esto:
  - la resuelta que seguía saliendo (vencidas) **se reabrió sola**, con su nota;
  - la resuelta que ya no salía (glosa por el total) **pasó sola a Verificada**;
  - la descartada siguió descartada;
  - la tarea siguió en revisión.
- El enlace desde «Subir Excel» (`#/buzon?id=N`) abre la incidencia marcada y con sus
  casos abiertos.
- Con el libro subido otra vez, los casos ya salen con la regla única del #1109: «Se
  venció hace 2 día(s) hábil(es)…» y «recibida el 15/10/2026; VENCE de Cartera
  03/11/2026».

**Lo que no cuadraba y se arregló** (no hacía falta preguntar: son defectos):
1. **La hora salía 5 horas corrida.**
   - **Antes:** con el reloj de Bogotá en las 10:19 a. m., el Buzón decía «03:19 p.
     m.», y el seguimiento, «15:19». Lo mismo pasaba en el historial de «Subir Excel»
     y en su reporte en Excel. Es el error que se arregló el 24-10 en la línea de
     tiempo (`a_utc(...).isoformat()`). Estas dos pantallas son del 06-11 y quedaron
     por fuera.
   - **Ahora:** la pantalla recibe la hora con su zona, y el seguimiento y el reporte
     se escriben con la hora de Bogotá. Comprobado en vivo: dice 10:19 a. m.
   - **Ojo:** las notas que ya estaban escritas en el PC (del 06-11 a hoy) siguen con
     la hora UTC, 5 horas de más. Las nuevas salen bien.
2. **La pantalla vieja «Sugerencias» (Administración) borraba el seguimiento.**
   - **Antes:** esa pantalla muestra las mismas filas de los bots. Al marcar una
     «Resuelta» con nota desde ahí, la nota reemplazaba todo el historial. En la prueba
     quedó solo «listo».
   - **Ahora:** la nota se suma al seguimiento, con quién y cuándo.
3. **«Descartar…» promete «si sigue apareciendo, queda anotado», y no lo anotaba.**
   - **Ahora** lo anota en un solo renglón, que se pone al día en cada proceso: «Sigue
     apareciendo aunque está descartada: 2 veces, la última en el proceso PRC-…». Vale
     también para el robot de MUTUAL.
4. **«En revisión» no dejaba quién ni cuándo.** Ahora sí, como los demás botones.

**Lo que no cuadra y queda para decidir o para después:**
- **Tres de las cinco filas son avisos de plazo**: vencidas, vencen hoy y críticas.
  - Cambian cada día, no tienen una causa que arreglar, y ya están en Inicio y en
    Vencimientos.
  - Marcarlas «Resuelta» no sirve: al siguiente libro se reabren, como pasó en la
    prueba.
  - «Volverla tarea de mejora» no tiene sentido para un plazo.
  - Si alguien las descarta, no vuelven a salir en la vista normal, aunque mañana
    haya 500.
  - Lo propone Claude: sacarlas del Buzón y dejarlas en Inicio y Vencimientos.
- **El equipo no tiene cómo reportar desde el menú nuevo.** El Buzón dice «lo que
  reportó el equipo», pero el botón «Reportar un fallo» solo existe en la página vieja,
  y escondido.
- **Dos pantallas para la misma tabla**: el Buzón y «Sugerencias» de Administración.
  En «Sugerencias» la nota no es obligatoria.
- **El menú no avisa** cuando llega algo nuevo. La ruta del contador
  (`GET /buzon/resumen`) existe, pero nadie la usa.
- **La tarjeta «Para el código» confunde:** dice «0» y debajo «1 ya son tarea de
  mejora», porque la tarea venía de una fila «para una persona».
- **Solo dos bots le mandan algo.** COOSALUD, SIMED, DGH y los demás no.

#### PENDIENTE

- **Decisiones de Yesid:**
  - si los avisos de plazo salen del Buzón;
  - si «Sugerencias» de Administración se junta con el Buzón;
  - si se pone el botón «Reportar un fallo» en el menú nuevo;
  - si el menú muestra cuántas incidencias hay abiertas.
- **En el PC, cuando se fusione:** abrir el Buzón y ver que la hora de cada fila sea
  la del momento.

#### LO QUE SIGUE

- El siguiente botón del menú: **Bandeja de glosas** (2 · Responder).

#### CHANGELOG

- **Cambian:**
  - `app/services/buzon.py`:
    - `_fecha`, ahora en la hora de Bogotá;
    - `_iso` y `anotar_cambio`, nuevas;
    - `_anotar_sigue_descartada`, nueva, la usan `registrar` y `registrar_por_factura`;
    - `cambiar_estado` siempre anota;
    - `como_dict` manda la hora con su zona.
  - `app/api/routers/sugerencias.py`: `admin_triagear_sugerencia` suma la nota con
    `buzon.anotar_cambio` en vez de reemplazarla.
  - `app/services/procesos_entrada.py`: `_iso` en el proceso y su historial, y en el
    reporte «Fecha (hora de Bogotá)».
- **Pruebas:**
  - `tests/test_services/test_buzon.py`: cinco nuevas;
  - `tests/test_api/test_entrada_unica_api.py`: dos nuevas.
- **Documentos:**
  - `docs/ENTRADA_UNICA.md`;
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (4.2 Buzón y 4.23 Sugerencias).
