### G-73 grupo B, lote 3: las mías, el registro de actividad, la papelera, lo radicado y lo urgente (09-12)

Del grupo B del informe, Yesid escribió el 09-12-2026: «B: confirmo todas». Este lote
hace seis puntos, cada uno con su prueba. Rama `opencode/g73-grupo-b-lote-3`, PR en
borrador contra `motor-glosas`. P-270, el Excel ordenado de la pre-auditoría, va en un
lote aparte: es grande (los bloques, las hojas nuevas y «CÓMO LEER»), y el chat del
27-11 que lo armó dejó sus guiones fuera del repositorio.

**P-182 · «Las mías / Todas» en lo que vence.** «Lo que vence» y «Glosas en riesgo» de
«Radicación y plazos», y la pestaña «Vencimientos», le mostraban al gestor todo el
hospital. Ahora siguen la regla de la Bandeja (P-237):
- el gestor ve sus glosas y las de su equipo, aunque pida «todas»;
- coordinación y administración escogen «Las mías» o «Todas», y la pantalla abre en
  «Todas», como antes;
- debajo de «Lo que vence» dice de quién se cuenta, y el aviso del Inicio dice «En sus
  glosas» o «En el hospital».

**P-305 · La campana con «Las mías».** Las críticas, las vencidas y las listas para
enviar de la campana contaban «mías» con lo de antes: el correo del gestor y el estado
PENDIENTE. Ahora cuentan con la misma regla de la Bandeja, sin las copias ocultas.

**P-184 · Radicar facturas nuevas: el envío y las urgentes primero.** La pantalla, el
Excel del paso 1 y la lista para el radicador dicen de qué envío es cada factura. Las
LISTAS a las que les quedan 3 días hábiles o menos para los 22:
- salen primero, en amarillo y con los días que les quedan;
- arriba, un aviso dice cuántas son.

Dentro de cada grupo, el orden va por envío.

**P-192 · MUTUAL: la factura enviada completa deja radicadas sus glosas.** Cuando el robot
de «Subir Excel» deja una factura «Enviada», con la foto del aviso del portal, sus glosas
quedan radicadas ante la entidad con esa fecha:
- salen del reloj de los plazos;
- cuentan en «contestadas a tiempo»;
- cada una queda en el registro de actividad, con la foto.

«Enviada parcialmente» no las toca. A la que ya estaba radicada se le deja su fecha, y
la cerrada o la copia oculta no se toca. Las glosas de todas las facturas del resultado
se buscan de una vez, no una consulta por factura.

**P-198 · «Registro de actividad».** El botón «Auditoría» se llama ahora «Registro de
actividad», en el menú, en la página nueva y en la guía, porque se confundía con la
auditoría de cuentas médicas. Sigue solo para coordinación y administración, y el
archivo de datos (JSON), solo para administración. Desde hoy se anotan las entradas, en
la clase nueva «Entradas al motor»:
- quién entró, y desde qué equipo;
- cada intento que falla: la clave que no es o el código de la doble clave que no sirvió;
- el correo que no es de ninguna cuenta, sin guardar lo que se escribió, porque puede
  ser una clave puesta en la casilla del correo.

Si anotar falla, la entrada no se cae.

**P-201 · Papelera.** «Borrar para siempre» es solo de administración. Coordinación sigue
restaurando, y el botón ya no le sale. Las radicadas o decididas se avisan y se dejan
borrar, y el plazo sigue en 30 días, como confirmó Yesid.

#### PENDIENTE
- **P-270, el Excel ordenado de la pre-auditoría:** va en su propio lote.
- **Las glosas de MUTUAL enviadas antes de hoy siguen sin fecha de radicado.** Lo de P-192
  vale de aquí en adelante, y no se inventan las fechas viejas.
- **Las entradas también empiezan hoy.** Las de antes no quedaron en ninguna parte.
- **Coordinación ya no ve «Borrar para siempre».** Si en el PC alguien de coordinación lo
  usaba, ahora tiene que pedírselo a administración.

#### LO QUE SIGUE
- **En el PC**, con una cuenta de gestor:
  - abrir «Radicación y plazos» y «Vencimientos»: deben salir solo sus glosas;
  - con coordinación, probar «Las mías / Todas».
- **En el «Registro de actividad»**, mirar «Entradas al motor» después de entrar.
- **El primer envío de MUTUAL** con la factura «Enviada»: mirar que sus glosas queden
  radicadas.
- **Grupo B:** P-270, y después los grupos R y E.

#### CHANGELOG
- **P-182.**
  - `app/api/routers/alertas.py`: `/alertas/vencimientos` toma `alcance` y aplica
    `bandeja_glosas._de_quien`; devuelve `alcance` y `puede_ver_todas`.
  - `static/index.html`: los botones de Vencimientos y «En sus glosas / En el hospital».
  - `static/v2/v2-pantallas.js`: `deQuienEsLoQueVence`, `botonesDeQuien` y `loQueVence`
    en «Radicación y plazos»; `static/v2/v2.css`: `.pl-de-quien`.
- **P-305.** `app/services/notificaciones_usuario.py`: `_de_quien` con la regla de la
  Bandeja y sin las copias ocultas.
- **P-184.**
  - `app/services/radicar_facturas.py`: `envio`, `DIAS_DE_AVISO`, `dias_que_le_quedan`,
    `quedan` y `urgente`, el orden y `urgentes` en los totales, y las columnas y el
    amarillo del Excel.
  - `app/services/armar_paquete.py`: la columna «Envío» en la lista.
  - `static/v2/v2-radicar-facturas.js` y `static/v2/v2.css`.
- **P-192.** `app/services/envios_factura.py`: `ENVIADA_COMPLETA`,
  `FACTURAS_POR_CONSULTA` y `_dejar_radicadas_sus_glosas`, llamada una vez al final de
  `aplicar_resultado`, que devuelve `glosas_radicadas`.
- **P-198.**
  - `app/services/registro_actividad.py`: la clase «entradas», `ACCION_ENTRO` y
    `ACCION_ENTRADA_FALLIDA`.
  - `app/api/routers/auth_router.py`: `_anotar_la_entrada`.
  - El nombre del botón en `static/index.html`, `static/v2/v2-base.js` y
    `static/v2/v2-bandeja.js`.
- **P-201.**
  - `app/api/routers/papelera.py`: la purga con `get_admin`.
  - `static/index.html`: `esDeAdministracion()`.
- **Pruebas nuevas:**
  - `tests/test_api/test_las_entradas_quedan_anotadas.py`;
  - `tests/test_services/test_las_urgentes_van_primero.py`;
  - `TestLasMiasOTodas` en `tests/test_api/test_vencimientos_api.py`;
  - `TestDeQuienEsLoQueVence` en
    `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_radicacion_y_plazos.py`;
  - `TestEnviadaCompletaDejaRadicadasSusGlosas` en
    `tests/test_services/test_envios_factura.py`;
  - `TestLaCampanaConLasMias` en `tests/test_services/test_notificaciones_usuario.py`;
  - la papelera por rol en `tests/test_api/test_papelera_permisos.py` y en
    `tests/test_frontend/test_papelera_los_arreglos_en_la_pantalla.py`.
- **Las pruebas que fijaban lo de antes,** ajustadas: los totales con `urgentes`, las
  columnas de la lista, «Registro de actividad», la papelera por rol y la clase
  «entradas».
- **Docs:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.3, 3.4, 4.8, 4.16, 4.22 y el
  envío de MUTUAL).
