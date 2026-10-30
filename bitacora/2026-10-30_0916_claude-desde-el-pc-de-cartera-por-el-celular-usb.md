### Claude desde el PC de cartera, por el celular conectado por USB (30-10)

**El problema.** La red del hospital corta `api.anthropic.com`: da «ECONNRESET» en OpenCode y `codigo=000` en `curl`. Ver la bitácora `2026-10-20_1131_…`. Por eso no se podían usar los créditos de Anthropic: 14,33 US$ más 200 de una promoción que vence el 23-11-2026. Yesid: «NECESTITO APROVECXHAR ESOS TOKEN DE CLAUDE».

**Lo que se probó y funcionó (30-10, con la salida de Yesid):**
- El PC no tiene Wi-Fi, solo cable.
- El celular de Yesid, conectado a un Wi-Fi, se conectó al PC por cable USB con «Anclaje USB». En el PC apareció la red «Ethernet 2», como «red pública», con la IP 10.82.16.195.
- `curl --interface 10.82.16.195 … /v1/models` dio `codigo=401`: por el celular sí se llega a Anthropic.
- **Sin hacer nada más, Windows tomó al celular como salida a internet,** porque su métrica es 25 y la del cable 35. Después de eso:
  - `curl` sin `--interface` dio `codigo=401`;
  - `Find-NetRoute` para 160.79.104.10 (`api.anthropic.com`) sale por «Ethernet 2»;
  - Y: y Z: siguen respondiendo (`Test-Path` dio `True`).
- La ruta solo para Anthropic, con `New-NetRoute` en una sesión normal, dio «Acceso denegado». Para hacerla así hay que abrir PowerShell como administrador. Hoy no fue necesario.

**Cómo se usa:**
1. Conectar el celular por USB y activar «Anclaje USB».
2. Comprobar en PowerShell (sesión normal): `curl.exe -sS -o NUL -w "codigo=%{http_code}`n" https://api.anthropic.com/v1/models` debe dar 401.
3. Usar OpenCode con Claude, mejor Sonnet porque rinde más el saldo. El motor también puede usar Claude: en Diagnóstico → Actualizar debe salir «API key OK».

Al desconectar el celular todo vuelve por el cable.

#### PENDIENTE
- Mientras el celular está conectado, **todo el internet del PC sale por el celular**, no solo Claude. Falta comprobar que el túnel de Cloudflare del motor y el DGH siguen bien así.
- Si algo se corta, hay que hacer la ruta solo para Anthropic, como administrador:

  ```
  New-NetRoute -DestinationPrefix "160.79.104.10/32" -InterfaceIndex <el de Ethernet 2> -NextHop <puerta del celular> -PolicyStore ActiveStore
  ```

  Y subirle la métrica al celular: `Set-NetIPInterface -InterfaceAlias "Ethernet 2" -InterfaceMetric 50`.
- Conectar el PC del hospital a otra red puede ir contra las normas de Sistemas: lo decide Yesid. La solución de fondo sigue siendo que Sistemas abra `api.anthropic.com` para 172.17.80.22.
