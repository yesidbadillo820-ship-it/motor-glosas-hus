### Claves de Nueva EPS escritas en el archivo de la Suite que va a GitHub (19-11)

**Cómo salió:** Yesid preguntó por qué el portal de Nueva EPS
(`neps.auditoriavco.com/cuentas/`) le decía «Usuario o contraseña inválidos, o
usuario inactivo».
- Lo más probable es el usuario de glosas y devoluciones. En su pantalla tenía un «es»
  que no está en el usuario anotado en la ficha de NUEVA EPS de la Suite Cartera. No se
  puede comprobar desde la nube. Aquí no se copia el usuario: la regla es no subir
  usuarios ni contraseñas.
- Además, el campo de la contraseña estaba pintado de azul: Chrome lo llenó solo, con
  una clave guardada.
- Se le dijo que no insista muchas veces, para que no se bloquee, y a quién llamar:
  Aranda de IQ Online, call center 601 254 1986, como lo trae la Suite.
- La dirección es la que tiene la Suite para las glosas de Nueva EPS: no es una página
  falsa.

**Lo que no cuadra (lo encontró Claude, sin que nadie preguntara):** en
`tools/suite_cartera_hus/config/entidades.json`, en la ficha de NUEVA EPS, el campo
`radicacion.link` trae, **en texto plano**:
- los usuarios y las contraseñas de 5 cuentas del portal;
- la del portal viejo, `solucionjb`.

Por qué es un problema:
- Ese archivo **se sube a GitHub**. El repositorio es privado, pero ahí están desde el
  11-11-2026 (PR #1131).
- La regla del proyecto es que las claves vivan solo en
  `config/entidades.credenciales.json`, que no se versiona.
- `herramientas/separar_credenciales.py` solo mueve los campos de contraseña
  (`CAMPOS_SECRETOS` de `nucleo/registro.py`), no lo que se pegó en «link».

Un conteo sin mostrar los valores encontró algo con forma de clave en otras 3 fichas:
AIC (devoluciones), SOS (devoluciones) y Clínica Materno Infantil San Luis (teléfono).
No se abrieron, y pueden no ser claves. Aquí no se copia ningún valor.

**Lo que se le propuso a Yesid (lo decide él; no ha contestado):**
- a) un cambio que saca esas claves del archivo que va a GitHub, con un comando para
  guardarlas antes en el archivo local del PC, así la Suite no las pierde;
- b) cambiar esas contraseñas en el portal, porque en el historial de GitHub van a
  seguir las de antes.

#### PENDIENTE

- La respuesta de Yesid a a) y b). Sin su visto bueno no se toca el archivo, porque la
  Suite del PC lo lee de ahí.
- Saber si con el usuario corregido entró al portal.

#### LO QUE SIGUE

- Si dice que sí a a): el cambio en el archivo versionado, el comando para pasar las
  claves al archivo local del PC y una prueba que no deje volver a subir una clave
  pegada en un campo de texto libre.
