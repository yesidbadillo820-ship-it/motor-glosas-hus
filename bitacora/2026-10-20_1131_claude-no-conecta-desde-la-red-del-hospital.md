### Claude no conecta desde la red del hospital, y no es por créditos (20-10)

Yesid mostró que en la consola de Anthropic tiene saldo (14,33 US$ más una
promoción de 200 US$ que vence el 23-11-2026) y que el Diagnóstico del motor
dice que Claude no responde («No se pudo hacer ping: [WinError 10054]…»). Su
pregunta: «tengo créditos pero en la plataforma no me salen», y después «si ya
tenemos configurados los tokens y antes los tomaba perfecto, ¿cómo va a decir
que es la red del hospital?».

**Lo que se comprobó, con pruebas suyas:**

- Desde el PC de cartera, en la red del hospital, la conexión con
  `api.anthropic.com` por el puerto 443 se abre (`Test-NetConnection` →
  `TcpTestSucceeded : True`), pero apenas empieza la conexión segura, alguien
  la corta: `curl: (35) Recv failure: Connection was reset`, `codigo=000`. No
  llega a contestar Anthropic, ni siquiera para decir «clave mala» o «sin
  saldo».
- Desde ese mismo PC, Groq sí contesta (`codigo=401`, que es lo normal sin
  clave). La red sale a internet; lo que corta es solo el dominio de
  Anthropic.
- Desde el celular, con datos móviles y fuera de la red del hospital, la
  misma dirección contesta normal:
  `authentication_error … "x-api-key header is required"`. Anthropic y su
  dominio funcionan.
- Es el mismo resultado que quedó en la bitácora del 28-09.
- Se repitió `curl` y dio lo mismo (`codigo=000`). El PC no tiene proxy:
  `netsh winhttp show proxy` → «Acceso directo (sin servidor proxy)», y en
  la configuración de Internet `ProxyEnable 0`, sin servidor ni script de
  configuración. Así que no hay un proxy del hospital por el que el motor
  pueda salir sin pedirle nada a Sistemas.

**Conclusión:** lo corta el filtro o cortafuegos del hospital, por el nombre
del dominio. No son los créditos ni la clave: con un problema de saldo o de
clave, Anthropic contestaría con un mensaje, y aquí la conexión se corta antes
de que conteste. Que antes funcionara no lo contradice: la regla del filtro
puede haber cambiado después.

#### PENDIENTE

- **Lo hace Sistemas del HUS:** dejar pasar `api.anthropic.com` por HTTPS
  (puerto 443) para el PC de cartera (IP 172.17.80.22), como excepción del
  filtro web y sin inspección SSL. Sirven de prueba el pantallazo del celular y
  las salidas de `curl` del PC.
- Mientras tanto, el motor sigue con Groq para los casos complejos (MP-05).

#### LO QUE SIGUE

- Cuando Sistemas lo abra, en el PC (sesión normal):
  `curl.exe -sS -o NUL -w "codigo=%{http_code}`n" https://api.anthropic.com/v1/models`
  debe dar `codigo=401`. Luego, en el motor: Diagnóstico → Actualizar debe
  decir «API key OK».
- Si dice «Sin créditos», la clave del `.env` es de otra organización distinta
  a la que tiene el saldo; se cambia por una clave de esa organización (sin
  pegarla en el chat).
- La promoción de 200 US$ vence el 23-11-2026.

#### CHANGELOG

- Sin cambios de código. Solo diagnóstico.
