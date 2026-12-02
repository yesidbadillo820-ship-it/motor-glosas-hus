### red del PC de cartera: diagnóstico del wifi (02-12)

Yesid pidió «conectate a mi router y encuentra todo lo que esta haciendo lento a mi wifi». Claude en la
nube no ve la red ni el router, así que se le entregó en el chat un diagnóstico que solo lee, para pegar en
PowerShell normal (sin administrador). Mira:

- la conexión Wi-Fi;
- las redes vecinas y sus canales;
- el router y el DNS;
- el tiempo de respuesta;
- lo que el PC baja y sube por detrás;
- los programas con conexiones abiertas;
- la velocidad real contra Cloudflare, y si el internet se «atasca» cuando está ocupado;
- los equipos que el PC ha visto.

No lee las claves del Wi-Fi ni escanea la red.

Antes de entregarlo se probó con respuestas simuladas de Windows: en español, en inglés y sin permiso de
ubicación. La prueba de velocidad se corrió de verdad. Ahí salió que Cloudflare no entrega un archivo de
100 MB exactos (responde 403), así que la descarga quedó en máximo 90 MB.

Yesid lo corrió a las 13:11 en el PC de cartera (`C:\motor-glosas\repo`, Windows 11 Pro 10.0.26300,
PowerShell 5.1). Resultado:

- **Ese PC no tiene Wi-Fi**: va por cable a la red del hospital (IP 172.17.80.22, router 172.17.80.1,
  DNS 172.16.32.70 y 8.8.8.8).
- **Router**: responde en 1 ms, sin perder ninguna de 20 pruebas.
- **DNS**: 35 ms el del hospital y 39 ms el de Google.
- **Velocidad**: 89,4 Mbps de bajada y 86,8 de subida.
- **Consumo por detrás**: casi nada (0,16 Mbps bajando, 0,10 subiendo).
- **Programas con conexiones abiertas**: Chrome 25, Excel 5, ESET 3, bun 3, Claude 2, AnyDesk 1 y
  cloudflared 4.
  - cloudflared es el túnel del motor (`tools/tunel_motor_local.cmd`); 4 conexiones es lo normal.
  - bun es muy probablemente OpenCode, sin comprobar.
- **1.1.1.1 no respondió**, ni al ping ni como DNS, aunque internet sí funciona: lo bloquea la red del
  hospital. Solo se comprobó con 1.1.1.1.
  - Por eso no se pudo medir si el internet se atasca cuando está ocupado.
  - Ojo si algún bot usa ping o 1.1.1.1 para saber si hay internet: en el hospital fallaría.
- **Tope de 100 Mbps**: 89 y 87, casi iguales y por debajo de 94, es el techo típico de un cable
  o un puerto que trabaja a 100 Mbps. Se comprobó a las 14:56 (abajo).

A las 14:56 Yesid corrió `Get-NetAdapter -Physical | Format-Table Name, InterfaceDescription, Status,
LinkSpeed -AutoSize`. La tarjeta de red, una Intel I219-V que da hasta 1.000 Mbps, está conectada a
**100 Mbps**.

- La columna salió cortada («100...») porque la ventana era angosta. En esa tarjeta solo puede ser
  100 Mbps: si fuera de 1.000, Windows escribe «1 Gbps», que sí cabía.
- Eso explica los 89 y 87 Mbps: es el techo del cable, no del internet.
- Por el mismo cable pasan las carpetas del hospital (`Y:`, `Z:`, `\\Prime`). Copiar un archivo grande
  de ahí tampoco pasa de unos 11 MB por segundo.

En ese mismo rato corrió `tools\autodeploy_motor_local.cmd YA` para traer el #1389 (el arreglo del cono
del oro). No mostró nada en pantalla, y es lo normal: ese bot escribe solo en `data\autodeploy.log`.

#### PENDIENTE

- Que Yesid diga de qué Wi-Fi hablaba: el internet de ese PC, el Wi-Fi de su casa o el del hospital.
- Saber si el tope de 100 Mbps viene de un ajuste de la tarjeta o del cableado. Se mira con
  `Get-NetAdapterAdvancedProperty -Name Ethernet -RegistryKeyword '*SpeedDuplex' | Format-List DisplayName, DisplayValue`.
  - Si dice «Auto Negotiation» (o «Negociación automática»), el tope está en el cable, en la toma de
    la pared o en el puerto del switch, y lo arregla Sistemas.
  - El gigabit usa los 8 hilos del cable; los 100 Mbps, solo 4. Con un hilo malo en el cable, en la
    toma o en el puerto, la conexión baja sola a 100. Es lo más común, sin comprobar.
  - Si dice «100 Mbps Full Duplex», alguien lo dejó fijo en la tarjeta.

#### LO QUE SIGUE

- Si es el Wi-Fi de la casa: correr el mismo diagnóstico en un computador de la casa conectado por Wi-Fi
  y analizarlo.
- Si es el del hospital: el router es de Sistemas. El diagnóstico corrido desde un portátil conectado a ese
  Wi-Fi les sirve de soporte.
- El guion del diagnóstico solo quedó en el chat. Si se va a volver a usar, guardarlo como bot de doble
  clic en `tools/`, con su prueba.
- Si Yesid lo pide, la solicitud a Sistemas para revisar el cable, la toma y el puerto del PC de
  cartera, en Word con el membrete de SINAC (habilidad oficios-sinac).
