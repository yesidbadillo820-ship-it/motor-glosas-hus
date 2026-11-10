### La maqueta del menú por etapas (09-11)

**Lo que pidió Yesid el 09-11-2026**, con la foto del menú: «ayudame a dar una idea de como
podemos optimizar esta parte ya que siento que es muchas rutas muchas cosas y avaces llegan a
confundir, pero todo lo que esta hay sirve o lo acabamos de añadir y aun no hemos probado si
sirve o no como la parte de radicar a entidades tanto glosa como servicios». Después de la
propuesta: «hazme primero la maqueta del menú para verla».

**1. La propuesta (en el chat).** Ordenar el menú por las etapas del trabajo:
- recibir, responder, enviar, cerrar, facturas nuevas, consultar e informes;
- abajo, plegados, «Administración» y «En prueba».

Ninguna pantalla se borra y cada rol sigue viendo las mismas. Va en dos fases:
- **fase 1:** los mismos botones, con nombres nuevos, por etapas y con la etiqueta «En prueba»;
- **fase 2:** las pantallas repetidas, juntas como pestañas.

**2. La maqueta:** https://claude.ai/artifact/87nVbafyR1bm5UWC3US3am (privada, de Yesid).
- Pone lado a lado el menú de hoy y el propuesto. Se puede ver con los cuatro roles
  (gestor, coordinación, administración y consulta) y con cada fase.
- Al tocar una entrada dice qué es, qué cambia, qué pantallas de hoy junta y quién la ve.
- El menú de hoy sale de `static/v2.html` y de «Más herramientas» (`static/v2/v2-base.js`), con
  la misma regla de quién ve qué (`veLaHerramienta`). Los dibujos son los del menú.
- El estado de cada pantalla (en uso, en prueba, experimental) es el de la revisión de la
  exposición. «¿Se usa?» marca las cuatro de las que no se encontró si se usan.

**Las cuentas, rol por rol** (con esa regla):

| Rol | Hoy (arriba + Más herramientas) | Fase 2 (a la vista + plegadas) |
|---|---|---|
| Gestor | 28 (11 + 17) | 18 (16 + 2) |
| Coordinación | 34 (12 + 22) | 23 (17 + 6) |
| Administración | 36 (12 + 24) | 25 (17 + 8) |
| Consulta | 31 (11 + 20) | 20 (16 + 4) |

En el chat se dijo «unas 16». Contadas una por una, 16 son las que el gestor ve a la vista.

**Tres correcciones a la propuesta del chat, al revisar el código:**
- **«Radicación ante entidades» no es de facturas nuevas.** Cuenta por entidad las glosas
  abiertas y las LISTAS para radicar, el canal y el libro de radicación
  (`app/services/radicacion_entidades.py`). En el chat se había puesto como paso 3 de «Radicar
  facturas».
  - En la maqueta va en «3 · Enviar», junto con «Radicar en portales» y «Automatización», en
    una entrada llamada «Radicar respuestas a glosas».
  - Así se lee al lado de «Radicar facturas nuevas», que es lo que confundía.
- **MUTUAL factura por factura no está en «Radicar en portales».** Está dentro del proceso de
  «Subir Excel» (`static/v2/v2-entrada.js`).
- **«Plata recuperada» no está en el menú nuevo.** Solo está en la página de siempre, para
  coordinación. Por eso no se puso como pestaña de Informes.

#### PENDIENTE

- **Resuelto el mismo día.** Yesid vio la maqueta y dijo: «dale, arranca con la fase 1,
  me gusta y sigue con todas las demas implementaciones» (PN-26). Lo que se hizo está en
  `2026-11-09_1327_menu-por-etapas-las-dos-fases-el-contador-y-el-numero-rojo.md`.
  Lo de abajo era la pregunta de antes, y queda como constancia.
- **De Yesid:** mirar la maqueta y decidir.
  1. Si se hace la fase 1, también la 2 o ninguna.
  2. Los nombres nuevos: «Radicar respuestas a glosas», «Radicar facturas nuevas»,
     «Pre-auditoría antes de facturar» y «Validadores».
  3. El número rojo de la bandeja («4490 vencidas»): dejarlo así, o contar solo las que vencen
     en 3 días hábiles o menos.
  4. Si se usan Salud Total, Tablero, Papelera y Expediente.
- El menú de arriba lo escogió él (PN-19 y PN-20), así que nada se toca hasta que diga.

#### LO QUE SIGUE

- **Con su respuesta, la fase 1** se hace en `static/v2.html` y `static/v2/v2-base.js`. Hay que
  cuidar dos pruebas:
  - la de los dibujos del menú
    (`tests/test_frontend/test_el_menu_v2_no_repite_iconos_y_lleva_nieve.py`), porque los
    grupos plegables de la maqueta usan dos dibujos nuevos;
  - la que compara con `AUDITOR_TABS_PERMITIDAS` de `static/index.html`.
- **Lo propuso Claude, falta que Yesid decida:** un contador que guarde qué pantalla abre cada
  rol, para decidir con datos qué baja a «En prueba».

#### CHANGELOG

- No se tocó código. La maqueta vive en el lienzo de claude.ai, no en el repositorio.
- **Nuevo:** esta nota de bitácora.
