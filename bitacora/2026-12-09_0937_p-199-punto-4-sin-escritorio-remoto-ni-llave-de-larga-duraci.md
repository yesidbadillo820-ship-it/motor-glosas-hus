### P-199 punto 4: sin escritorio remoto ni llave de larga duración (09-12)

Yesid lo decidió el 09-12-2026 al contestar el informe de decisiones pendientes (G-73):
«P-199: … (4) quite el escritorio remoto y la llave de larga duración». Rama
`opencode/p199-sin-escritorio-remoto-ni-llave-larga`, PR en borrador contra `motor-glosas`.

**La llave de larga duración.** Era la tarjeta «Llave para el programa de soportes» de
Diagnóstico: le daba a administración una llave de hasta 730 días que entraba al motor
como otra cuenta y sin clave. La usaba el programa que subía los soportes al motor de la
nube (`tools/jumpbox_sync.py`). Ahora:
- la tarjeta y lo que la generaba ya no están, y el motor ya no tiene la ruta;
- una llave que se haya dado antes ya no entra, aunque no haya vencido ni se haya
  desactivado su cuenta. La rechazan las dos puertas que leen la sesión, con el mismo
  control.

**El escritorio remoto (RustDesk).** Cada quien podía anotar el número de su PC, y
coordinación tenía un botón «🖥️ Conectar» en la lista de cuentas para entrar a ese PC.
Se fueron el botón, «Configurar RustDesk» de la búsqueda rápida y las dos rutas. El
número ya no sale en «Mi cuenta» ni en la lista de cuentas.

**Lo que no se tocó, a propósito:**
- las dos columnas del número del escritorio remoto se quedan en la base, vacías y sin
  que nada las lea: no se borra ningún dato. En el PC estaban vacías en las 24 cuentas
  (P-199, punto 6 del registro);
- el registro de actividad sigue sabiendo leer «Generó una llave de larga duración» y
  «Abrió el escritorio remoto», para lo que haya quedado de antes;
- la sesión normal (480 minutos) sigue igual.

Pruebas: las de la llave ahora comprueban que la ruta no está y que una llave de antes no
entra. Las de las cuentas comprueban que el escritorio remoto no está ni en el motor ni en
la página. Las 10 fallan con el código de antes y pasan con el arreglo.

#### PENDIENTE
- **El programa de soportes (`tools/jumpbox_sync.py`) ya no puede entrar con una llave
  larga.** Si está corriendo en algún PC, se cae al vencer su sesión. Es muy probable
  que ya no se use: era el puente con el motor de la nube (Fly.io), y hoy el motor corre
  en el PC de cartera. No se comprobó: Claude no ve los PC. Si se usa, Yesid decide
  qué se hace.
- Marcar la casilla «P-199 (4)» de `PROYECTO.md` cuando se fusionen este PR y el de G-73.
  La casilla nace en el PR de G-73, y se dejó así para que los dos no choquen.

#### LO QUE SIGUE
- Después de fusionar: en el PC, Diagnóstico ya no muestra la tarjeta de la llave, y
  Configuración → Usuarios ya no tiene «🖥️ Conectar».
- Seguir con el grupo A de G-73: P-295 (el gate sin Claude salvo el caso difícil, con
  tope de US$ 50 al mes) y P-262 (las 117 de PENDIENTES de Horus, cruzadas con el motor).

#### CHANGELOG
- `app/api/routers/auth_router.py`: fuera `POST /auth/token-integracion` y
  `DIAS_MAXIMOS_DE_LA_LLAVE`.
- `app/auth.py`: `token_sigue_vigente` devuelve `False` para `tipo == "integracion"`.
  Lo llaman `app/api/deps.py` (`get_usuario_actual`) y `app/core/por_detras.py`.
- `app/api/routers/usuarios.py`: fuera `POST /usuarios/yo/rustdesk` y
  `GET /usuarios/{id}/rustdesk-link`, y `rustdesk_id`/`rustdesk_etiqueta` de `/usuarios/yo`
  y de `GET /usuarios/`.
- `static/index.html`: fuera la tarjeta `admin-token-card`, `generarTokenIntegracion`,
  `copiarTokenIntegracion`, el botón «Conectar» de `cuentaFila`, la acción `remoto`,
  `conectarRustdesk`, `configurarMiRustdesk` y la entrada de la paleta.
- Pruebas: `test_auth_token_integracion.py` reescrita; ajustadas
  `test_las_cuentas_tienen_reglas.py`, `test_configuracion_lo_peligroso.py`,
  `test_la_sesion_se_cierra_de_verdad.py`, `test_configuracion_los_arreglos_en_la_pantalla.py`,
  `test_matriz_permisos.py`, `test_la_lista_de_usuarios_no_es_de_todos.py` y
  `test_puertas_conectadas.py`.
- Documentos: `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, `docs/SETUP_SOPORTES.md` y
  `tools/README_jumpbox.md`.
- Sin cambio en la base: no hay migración de Alembic.
