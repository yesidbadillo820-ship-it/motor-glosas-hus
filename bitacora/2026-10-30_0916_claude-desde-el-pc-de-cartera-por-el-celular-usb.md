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

**Lo que se cortó y cómo se arregló (30-10, 9:24 a 9:30).** Con el celular como salida principal, el Diagnóstico del motor mostró dos cosas:
- «Soportes Indexer» y «Volumen de Datos» en rojo: «[WinError 1265] El sistema no puede ponerse en contacto con un controlador de dominio… `\\Prime\radicacion_2026`». El motor corre con otra cuenta, y esa dejó de encontrar el servidor del hospital. Desde la cuenta de Yesid, `Test-Path` sí daba `True`, así que esa prueba no basta.
- «Anthropic: vertex.json was not found»: en el `.env` estaba `IA_RUTA_CLAUDE=vertex`, y Google negó la cuota de Vertex.

El arreglo, en PowerShell **como administrador** (lo corrió Yesid; funcionó con la cuenta de administrador del PC):
```
$idx = (Get-NetAdapter -Name "Ethernet 2").ifIndex
$gw  = (Get-NetIPConfiguration -InterfaceAlias "Ethernet 2").IPv4DefaultGateway.NextHop
Set-NetIPInterface -InterfaceIndex $idx -InterfaceMetric 50
New-NetRoute -DestinationPrefix "160.79.104.10/32" -InterfaceIndex $idx -NextHop $gw -RouteMetric 1 -PolicyStore ActiveStore
ipconfig /flushdns
```
Quedó así:
- el cable con prioridad 35 y el celular con 50, de modo que todo vuelve a salir por el cable;
- solo 160.79.104.10 (`api.anthropic.com`) sale por el celular.

**La ruta se borra al reiniciar el PC; la prioridad 50 del celular se queda.** Después de reiniciar, se vuelve a correr solo el renglón `New-NetRoute`, con sus dos líneas de antes (`$idx` y `$gw`).

En el `.env` hay que dejar `IA_RUTA_CLAUDE=directo` y reiniciar la ventana del motor (MotorGlosasServidor). No se reinicia el PC, porque se borraría la ruta.

#### PENDIENTE
- Confirmar en el Diagnóstico, con el motor reiniciado, que «Soportes Indexer», «Volumen de Datos» y «Anthropic» quedan en verde.
- Gemini se quedó sin saldo («prepayment credits are depleted», HTTP 402). Mientras no se recargue, el OCR de los PDF escaneados no funciona. Lo decide Yesid.
- Conectar el PC del hospital a otra red puede ir contra las normas de Sistemas: lo decide Yesid. La solución de fondo sigue siendo que Sistemas abra `api.anthropic.com` para 172.17.80.22.
