### El gestor con lo suyo, Salud Total y «Qué hacer» al radicar (PN-63 a PN-67) (20-11)

Yesid pidió, con capturas del menú de un gestor y de la pantalla de radicar, cinco
cosas: que el gestor no tenga «Subir Excel» ni «Informes» (y no solo escondidos), que
Salud Total opere como las demás entidades, que «Radicar respuestas a glosas» sea un
asistente por tareas con el estado real del robot en palabras, que cada gestor vea
solo las facturas que le asigna el Excel de asignaciones, y que la operación quede
ordenada sin armar un segundo sistema de radicación. «No afirmes que una funcionalidad
funciona si no la verificaste.» Quedó en el registro como PN-63 a PN-66.

**Lo que se hizo.**
- **El gestor sin «Subir Excel» ni «Informes» (PN-63).** No le salen en el menú, ni
  sus pestañas, ni en la paleta de atajos. Si llama las rutas a mano, el motor le
  contesta que esa función es de coordinación y administración. Coordinación,
  administración y consulta las conservan como estaban.
- **Tampoco escribiendo la dirección.** La prueba en vivo mostró que, si la gestora
  escribía `#/entrada` a mano, la página le pintaba «Subir Excel» (el motor sí le
  negaba todo). Ahora la página le dice el motivo y le ofrece «Ir al inicio», con
  todo lo que su menú no le da (también Usuarios, Auditoría y las demás de
  coordinación). La página de siempre tampoco le abre la Importación masiva.
- **Salud Total (PN-64).** Sale de «En prueba» y va en «3 · Enviar». En el libro de
  radicación ya sale con su nombre (antes «DESCONOCIDO»). Sigue sin robot, porque se
  radica por envío: queda para una persona. Nada de lo suyo se borró.
- **Cada gestor, solo sus facturas (PN-65).** La fuente es el libro de recepción (la
  columna GESTOR o RESPONSABLE), como ya funcionaba. La glosa es del gestor por su
  correo o, sin correo, por su nombre exacto: nunca por parecido, por equipo ni por
  la entidad. Va en las listas, los conteos, el libro, verificar, «Por entidad»,
  el robot, el «Centro de robots» y los Excel de respuestas, y no se abre cambiando
  la dirección ni los parámetros. El gestor ahora sí manda al libro sus respuestas.
  El robot que lanza un gestor radica solo lo suyo; lo de otro sigue en el libro.
- **El libro de recepción reporta lo que no cuadra:** renglones sin gestor, gestor
  que se parece a varios usuarios, factura con dos gestores. No asigna a ciegas, y
  cada cambio de gestor queda en «Auditoría».
- **«Qué hacer» (PN-66):** la primera pestaña de «Radicar respuestas a glosas». Dice
  cómo está el servicio y cada robot (disponible, trabajando, con tareas en turno,
  sin conexión, error en la última ejecución, última ejecución) y lo pendiente en
  orden: mirar el portal, lo que falló, lo que es a mano, lo listo para enviar y lo
  que está en la cola. Sin PC dice el texto de Yesid, de «usted» como toda la
  página: «El servicio de radicación automática no está disponible en este
  momento…». Lo técnico (el PC, el .cmd) solo
  lo ve coordinación, plegado. El letrero viejo también le habla claro al gestor.
- **Dos defectos que ya estaban, arreglados en su causa:** volver a mandar una
  radicación que falló reventaba con un error de la base (ahora reusa su misma
  fila, sin duplicar); y «✔ La radiqué a mano» siempre contestaba «no requiere
  verificación» (ahora la deja radicada con su número).
- **La revisión de experiencia** que Yesid pegó para el fin de semana quedó tal cual
  en `docs/REVISION_DE_EXPERIENCIA_20-11-2026.md`, con lo que ya cambió hoy y lo que
  choca con decisiones tomadas (PN-67, P-236). Su continuación (el plan por fases F0
  a F7) va en la parte 2 del mismo documento.

**Cómo se comprobó.**
- Pruebas nuevas: gestor sin «Subir Excel» ni «Informes» (53), cada gestor con lo
  suyo (33), el asistente y el robot (29) y Salud Total (17). Se ajustaron las
  pruebas viejas que suponían lo de antes.
- Las pruebas nuevas encontraron un defecto: un nombre con dos espacios seguidos
  («Ana  Perez») se leía distinto en la pantalla y en la consulta. Arreglado.
- En vivo, con el motor de verdad y una base de prueba aparte (ningún portal): la
  gestora vio solo lo suyo y nada técnico; «Volver a enviar», «Ya la radiqué» y
  «Enviar a radicación» funcionaron; coordinación vio todo y el detalle técnico; con
  un PC conectado el servicio salió «disponible».
- En vivo, cada rol escribiendo a mano la dirección: a la gestora, `#/entrada`,
  `#/informes`, `#/importacion-masiva` y `#/usuarios` le muestran el motivo, y lo
  suyo (Bandeja, «Qué hacer», Salud Total, Objeciones DGH) abre normal.
  Coordinación las abre todas. Las rutas, a mano: 403 para la gestora, 200 para
  coordinación.
- La batería completa (`bash scripts/verificar.sh`): **VERDE** sobre `7b62649c`, con
  31.632 pruebas que pasan y 58 saltadas (16 min 31 s). Las saltadas piden cosas
  que el contenedor no tiene (PowerShell, archivos del PC, el modelo del acta…).
- Ojo: la primera VERDE (sobre `10ce64f4`) se saltó unas 95 pruebas de navegador,
  porque faltaba Playwright para Python. Con Playwright, la batería encontró una
  prueba que había que pasar a la regla nueva: la de punta a punta de MUTUAL subía
  el libro a «Subir Excel» como gestor. Ahora lo sube coordinación.
- **El contenedor se reinició a mitad del trabajo y borró lo que no estaba subido.**
  Se repuso desde el registro de la sesión: lo de después de la compactación, con el
  mismo texto, paso por paso; lo de antes, con los archivos que quedaron a la vista y
  la descripción de cada cambio. Las pruebas confirmaron que quedó igual. Desde ahí
  se sube a la rama cada avance, para no volver a perder nada.

#### PENDIENTE
- **La sección 1 de la parte 2 dice que la bandeja ya recuerda su sitio en la
  dirección, y en el repositorio no está** (se revisaron las 203 ramas el 20-11 a
  las 11:45). Si se hizo en el PC y no se subió, hay que subirlo; si no, es lo
  primero de F0.
- **P-236:** lo de la revisión que choca con decisiones ya tomadas (el menú, los
  nombres, la letra de toda la página y la «Confianza»). Decide Yesid.
- **En el PC:** que coordinación suba el libro de recepción de siempre y mire el
  resumen nuevo (sin gestor, gestor parecido a varios, factura con dos gestores).
- **Que un gestor real entre a «Qué hacer»** y diga si se entiende. La prueba fue con
  datos de prueba.
- **Consulta, por la dirección:** el rol de consulta todavía abre, escribiéndolas a
  mano, las pantallas de trabajo que su menú no le da («Analizar glosa», «Radicar
  facturas nuevas»…). El motor le niega usarlas, pero la pantalla se pinta. En
  «Radicación y plazos» le sale «Armar sus paquetes», que lleva a una de ellas. No
  se tocó porque no se pidió. Si Yesid lo quiere, es la misma guarda del gestor.
- Lo de antes sigue: correr en el PC el lunes 23-11 lo de PN-61 y PN-62, P-233 (las
  690 sin factura) y las 4 de «otra factura» para Cartera.

#### LO QUE SIGUE
- La entrega 1 de la revisión, en el orden de PN-67: el estado de la Bandeja en la
  dirección (F-07), «Marcar radicada» solo con respuesta (F-10), el triage de la
  bandeja (F-08) y la entrada con el archivo guardado en el servidor (F-05).

#### CHANGELOG
- `app/api/deps.py`: `get_no_gestor`, `get_coordinador_o_admin_no_gestor` y el
  mensaje `NO_ES_DEL_GESTOR`. Rutas de `entrada_unica.py`, `glosas.py` (importación
  masiva) e `informes.py` con esas guardas.
- `app/services/asignacion_de_facturas.py` (nuevo): la regla, `filtrar`, `es_suya`,
  `ids_suyos`, `facturas_suyas`, `es_de_quien_lo_pidio`, `FacturasAjenas` y
  `validar_asignaciones`.
- `app/services/recepcion_service.py`: el resumen de asignaciones, los avisos, el
  cambio de gestor en el renglón repetido y la nota `ASIGNACION_DEL_LIBRO`.
- `app/services/radicacion_eps.py`: SALUD_TOTAL en `_PISTAS_PORTAL`; `listas` con
  usuario; `encolar` anota `RADICACION_ENCOLADA` y reabre la FALLIDA en su fila;
  `reclamar_una` toma lo del gestor que lanzó la corrida y anota la corrida;
  `resolver_verificacion` acepta HUMANO_REQUERIDO.
- `app/services/radicacion_entidades.py`: la regla estricta para el gestor.
- `app/services/radicacion_asistente.py` (nuevo) y `GET /radicacion/asistente`.
- `app/api/routers/radicacion.py`, `bots.py` y `lotes.py`, `app/services/
  lotes_service.py` y `registro_actividad.py` (dos etiquetas y una tabla).
- `static/v2/v2-radicar-tareas.js` (nuevo), `v2-base.js` (menú, familia, dibujo
  `tareas`), `v2.css`, `v2.html`, `v2-radicacion.js`, `index.html` (letreros y
  «Mandar al libro»), `sinac-ux.js` (paleta).
- `static/v2/v2-base.js`: `mostrarLaDeLaDireccion` aplica al gestor la regla del
  menú (`veLaHerramienta`) antes de pintar, y `noEsDelGestor` dice el motivo.
  `static/index.html`: `tab()` no le abre `importacion-masiva` al gestor.
- Pruebas: cuatro archivos nuevos y los viejos ajustados; `tests/
  asignaciones_de_prueba.py` (ayuda para asignar facturas en las pruebas).
  `tests/test_tools/test_mutual_ser_resultado_para_el_motor.py`: el libro lo sube
  coordinación (PN-63).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (1.2, 4.13, 4.14, 4.18 y la nueva 4.25),
  `docs/DECISIONES_DEL_AUDITOR.md` (PN-63 a PN-67, P-236) y
  `docs/REVISION_DE_EXPERIENCIA_20-11-2026.md`.
