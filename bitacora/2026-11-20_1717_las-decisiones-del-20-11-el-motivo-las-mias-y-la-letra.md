### Las decisiones del 20-11: el motivo, «Las mías» y la letra (20-11)

Yesid dijo «sigue con todo» y contestó las tres preguntas que dejó abiertas la
revisión de experiencia del 20-11:
- P-238: «Pedir el motivo (Recomendado)»;
- P-237: «Estricta, con el equipo (Recomendado)»;
- P-236: «Empezar por la Bandeja (Recomendado)» y «Dejar menú y nombres
  (Recomendado)».

Quedaron en el registro como PN-69, PN-70 y PN-71.

**«Marcar radicada» sin respuesta pide el motivo (PN-69).**
- El botón sigue para todos los que pueden editar. Lo radicado a mano, con una
  respuesta escrita por fuera del motor, solo entra por ahí.
- Si la glosa no tiene respuesta en el motor (ni escrito, ni la marca de
  respondida), la ventana muestra un aviso y pide el motivo. Sin el motivo no se
  registra nada.
- El motivo queda en «Auditoría» y en la observación de la radicación.
- El motor también lo exige. Si alguien borró el escrito mientras la ventana
  estaba abierta, el campo del motivo sale ahí mismo.
- La página de siempre («Mis glosas») también lo pregunta.

**«Las mías» con la regla estricta, y con el equipo (PN-70).**
- La Bandeja, «Mis glosas» y «Mi día» cuentan como del gestor:
  - las glosas de su correo o del de alguien de su equipo;
  - si la glosa no tiene correo, las que traen exactamente su nombre o el de
    alguien de su equipo.
- Ya no cuentan los parecidos. Con ellos, «gestor@…» veía las de «OTRA GESTORA».
- **De paso salió un defecto, comprobado en la base de prueba.** La regla de
  «Radicar respuestas» (PN-65) no reconocía ni el nombre idéntico de un gestor
  con tilde o eñe: la base de datos deja «MARÍA» en «marÍa». Quedó arreglado
  para las dos pantallas.

**La letra de la Bandeja pasa de 14 a 15 px (PN-71).**
- Crece en la lista, en la ficha, en las pestañas y en sus ventanas.
- El menú, la barra de arriba y las demás pantallas siguen igual.
- Las que sigan se cambian una por una, con la misma pieza.
- Se miró en una captura: nada se corta ni se sale por los lados.

**Cómo se comprobó.** Cada cosa tiene sus pruebas, y con el código de antes esas
pruebas fallan:
- el motivo: 17 pruebas en el motor y 9 en el navegador, en la Bandeja y en la
  página de siempre;
- «Las mías»: 17 pruebas, en las tres pantallas, más la de las tildes;
- la letra: 8 pruebas que la miden en el navegador.

La batería completa va en el PR.

#### PENDIENTE
- **En el PC:** que algún gestor diga si con «Las mías» estricta le falta alguna
  glosa que sí era suya. La regla vieja también contaba un gestor cuyo nombre
  contenía el del usuario: «ANA PEREZ GOMEZ» le salía a «Ana Perez». La estricta
  ya no se la muestra; esa glosa la ve coordinación, que la asigna. No se midió
  con los datos reales, porque desde aquí no se ve la base del PC.
- **Abierto de P-236:** el punto 4, esconder la «Confianza» (F-14).
- **Visto de paso, sin tocar:**
  - la ruta `/glosas/facturas-pendientes` tiene su propia copia de la regla
    vieja, pero ninguna pantalla ni prueba la llama;
  - en la Bandeja, quién puede ver el nombre del paciente compara el nombre con
    el lower() de la base. Con tildes falla del lado cerrado: muestra menos,
    nunca más.

#### LO QUE SIGUE
- De F3: la selección múltiple para reasignar y calificar, los botones
  repetidos de la ficha y «Eliminar» con confirmación y «Deshacer».
- F1, pantalla por pantalla: la que siga después de la Bandeja.
- F4: la entrada única con el archivo guardado en el servidor.

#### CHANGELOG
- **El motivo:**
  - `app/services/bandeja_glosas.py`: `tiene_respuesta` (y `_con_respuesta`,
    para la ficha, que ya tiene el escrito); `caso.con_respuesta`.
  - `app/api/routers/glosas.py`: `motivo_sin_respuesta`; sin respuesta y sin
    motivo, 409.
  - `app/api/routers/bandeja_glosas.py`: `CasoOut.con_respuesta`.
  - `static/v2/v2-bandeja.js` y `static/v2/v2.css`: el aviso y el motivo en la
    ventana. `formulario` toma la caja del error de `role="alert"`, para no pisar
    un aviso del cuerpo.
  - `static/index.html` (`marcarRadicadaUI`): con el 409 pregunta el motivo y
    vuelve a enviar.
- **«Las mías»:**
  - `app/services/asignacion_de_facturas.py`: `condicion_de` (una regla para
    las dos) y `nombres_tal_como_estan`, que compara el nombre en Python;
    `condicion_del_gestor` pide la sesión; `ids_suyos` y `facturas_suyas` arman
    la condición una vez.
  - `app/repositories/glosa_repository.py`: `_condiciones_de_gestor`, con los
    correos y los nombres del equipo.
- **La letra:** `static/v2/v2.css` (`--letra` en los 264 tamaños en rem, y
  `.bj-letra`) y `static/v2/v2-bandeja.js` (la Bandeja y sus ventanas).
- **Pruebas nuevas:**
  - `tests/test_api/test_las_mias_son_las_suyas.py`;
  - `tests/test_frontend/test_marcar_radicada_pide_el_motivo.py`;
  - `tests/test_frontend/test_la_bandeja_con_letra_de_15.py`.

  Más casos en `test_marcar_radicada.py`, `test_bandeja_de_glosas.py` y
  `test_el_gestor_ve_solo_sus_facturas.py`.
- **Documentos:** la guía (3.2, la tabla de botones de la ficha y 4.6), el
  registro (PN-69 a PN-71, P-236 a P-238 contestadas y PN-67) y la revisión
  del 20-11 («Cómo va»).
