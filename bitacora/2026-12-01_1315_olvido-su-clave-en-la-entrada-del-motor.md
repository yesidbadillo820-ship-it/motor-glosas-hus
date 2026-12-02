### «¿Olvidó su clave?» en la entrada del motor (01-12)

**El pedido.** En el análisis de Medifolios
(`bitacora/2026-12-01_1203_medifolios-frente-al-motor-de-glosas.md`), el punto 2 de lo
que se le podía copiar era el enlace «¿Olvidó su clave?» de la entrada, que el motor no
tenía. Yesid: «sigue con el 2».

**Cómo se decidió hacerlo (sin preguntar, por el registro).** Medifolios manda un enlace
por correo para que la persona cambie su clave sola. En el motor eso choca con dos cosas
ya escritas:

- las claves las pone administración con «Clave», en Usuarios (PN-33);
- el buzón del hospital es, por ahora, solo para la respuesta de la glosa (PN-85, Yesid:
  «por ahora solo nos vamos a enfocar en que envie la respuesta de la glosa»).

Por eso se hizo así, y se le avisó a Yesid en una línea: si quiere el enlace por correo,
se cambia.

**Lo que se hizo (PN-96).**

- **En la entrada,** debajo de «Ingresar», el enlace «¿Olvidó su clave?». Abre «Pedir una
  clave nueva»: la persona escribe su correo (pasa solo el que ya había escrito) y
  oprime «Pedir clave nueva». El motor contesta siempre lo mismo: «Listo. Si el correo
  tiene una cuenta activa en el motor, administración ya tiene el aviso…». Así, por aquí
  nadie averigua qué correos tienen cuenta. «Volver a ingresar» la devuelve a la entrada.
- **Lo que anota el motor:** el pedido en la cuenta, y en «Auditoría» con la IP. Solo si
  la cuenta está activa: una desactivada no se reactiva por aquí. Si la misma persona
  oprime varias veces, el pedido no se repite antes de 30 minutos. La ruta tiene además
  un límite de 5 intentos por minuto.
- **Lo que ve administración** (quien pone las claves):
  - una cifra roja en «Configuración» del menú, «1 pide clave»;
  - en «Configuración › Usuarios», la marca «Pidió clave nueva · fecha» en esa cuenta;
  - arriba de la lista, cuántas cuentas pidieron clave.

  Con «Clave» le pone una nueva, y al entrar con ella la página le pide cambiarla por una
  suya (eso ya existía). La marca se quita sola al poner la clave, y también si la persona
  se acuerda y la cambia ella misma.
- **La base del PC** recibe sola la columna nueva al arrancar el motor. No se borra nada.

**Cómo se probó.**

- `tests/test_api/test_olvide_mi_clave.py`, con 22 pruebas: qué se anota y qué no; los 30
  minutos; que la respuesta es la misma exista o no el correo; el límite de intentos; que
  solo administración ve los pedidos; y que el pedido se quita al poner o cambiar la
  clave, dejando la obligación de cambiarla al entrar.
- `tests/test_frontend/test_olvide_mi_clave_en_la_entrada.py`, con 12 pruebas. En
  Chromium: el ir y volver, el correo incompleto (no se manda), el pedido que llega, el
  límite de intentos y la red caída, dichos en claro.
- Las dos listas de seguridad del motor:
  - `test_matriz_permisos.py` la acepta como ruta pública;
  - `test_puertas_conectadas.py` la tiene entre las que no piden usuario, con su razón.
    Es la tercera de tres permitidas.

**Fusionado el 01-12 en el PR #1359.** En GitHub, «Tests (pytest)» y «CI OK» salieron en
rojo porque no arrancaron: «recent account payments have failed or your spending limit
needs to be increased». Se volvió a correr una vez y salió igual. Los 4 grupos de pruebas,
Lint y pip-audit pasaron, y el semáforo local había salido VERDE con 35.042 pruebas.

#### PENDIENTE

- Actualizar el motor del PC. En PowerShell, en sesión normal, sin administrador y sin
  bots corriendo: `cd C:\motor-glosas\repo` y
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`. Después, Ctrl+F5 en la
  entrada.
- La cuenta de GitHub: la sección «Billing & plans» tiene un pago fallido o llegó al
  límite de gasto. Mientras siga así, GitHub no corre todas sus revisiones. Lo ve Yesid.
- Probarlo una vez en el PC: pedir una clave con el correo de una cuenta de prueba, ver la
  cifra roja en «Configuración», ponerle la clave con «Clave» y entrar con ella.

#### LO QUE SIGUE

- Lo que escoja Yesid de los puntos 3 a 7 del análisis de Medifolios.
- Si quiere el enlace por correo, como Medifolios: usaría el buzón del hospital (PN-85).
  Hace falta que lo diga.

#### CHANGELOG

- Nuevo: `app/services/clave_olvidada.py` (`pedir_clave_nueva`, `atendido`, `pendientes`,
  `fecha_del_pedido`).
- `app/models/db.py`: `UsuarioRecord.clave_pedida_en`. `app/arranque/ciclo.py`: su
  migración.
- `app/models/schemas.py`: `PedidoDeClaveNueva`, `RespuestaPedidoDeClave`,
  `PedidoDeClavePendiente`, `PedidosDeClave`.
- `app/api/routers/auth_router.py`: `POST /auth/olvide-mi-clave` (pública, 5 por minuto);
  `cambiar-password` deja el pedido atendido.
- `app/api/routers/usuarios.py`: `GET /usuarios/pedidos-de-clave` (solo administración);
  la lista trae `clave_pedida_en`; `PATCH /{id}/password` deja el pedido atendido.
- `static/v2.html`, `static/v2/v2-base.js`, `static/v2/v2.css`: el enlace, el formulario
  y la cifra de «Configuración».
- `static/index.html`: la marca en la lista de Usuarios.
- Pruebas nuevas: `tests/test_api/test_olvide_mi_clave.py` y
  `tests/test_frontend/test_olvide_mi_clave_en_la_entrada.py`.
  `tests/test_frontend/test_puertas_conectadas.py`: la ruta nueva entre las que no piden
  usuario.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-96.
