# Agente de bots — el que corre en el PC los bots del Centro de Automatización

El **Centro de Automatización** de la plataforma tiene 32 bots que no pueden
correr en el servidor, porque necesitan el share del hospital (`\\172.16.32.83`,
`\\Prime`), el disco D:, Dinámica Gerencial o un portal con la sesión del
auditor. Esos bots los corre **este agente**, en un PC del HUS:

```
[Pantalla: «Ejecutar…» → formulario → «Encolar»]
        │  (la plataforma guarda el trabajo en la cola)
        ▼
[Agente en el PC del HUS]  pregunta cada 10 s si hay trabajo,
        │                  corre el bot con los datos del formulario,
        │                  muestra en su ventana lo que el bot va diciendo
        ▼
[Tarjeta del bot]  «CORRIENDO» con el avance → TERMINADO o ERROR con el motivo
```

## Cómo se abre

En el PC del HUS: **doble clic en `C:\motor-glosas\repo\tools\AGENTE_BOTS.cmd`**.
**Sesión normal, sin «Ejecutar como administrador».** Deje la ventana abierta
mientras se usen los bots: si se cierra, lo que se encole queda esperando.

No hay que configurar nada si en ese PC ya funciona el agente de lotes
(`AgenteLotes.pyw`): usa la misma URL y la misma llave. En el PC donde corre
el motor ni eso: lee la llave del `.env` del motor y le habla directo, sin
pasar por internet.

**La llave (desde la tarde del 07-10-2026).** El agente reúne todas las
llaves que hay en el PC —la de la orden `--token`, la variable de Windows
`AGENTE_LOTES_TOKEN`, la de `agente_lotes.json` y la del `.env` del motor—, las
prueba con una consulta que no cambia nada y se queda con la que el motor
reconoce. En la ventana dice de dónde la tomó y cuáles no sirven. Así pasó
en PCSINAC07: la llave guardada no era la del motor, y la buena estaba en su
`.env`.

## También sube los Excel de respuestas (desde el 07-10-2026)

En «Radicar en portales» → **«📤 Subir Excel de respuestas al portal»** se
sube el Excel de respuestas de COOSALUD o del SIMED del Dispensario. Este
mismo agente lo toma, corre el robot del portal y va dejando en la pantalla
cómo quedó cada factura («Ver facturas»). Ya no hace falta tener abierta
también la ventana del Agente de Lotes (`AgenteLotes.pyw`).

- **Piloto primero.** La casilla «Piloto» viene marcada: el robot sube solo
  la factura más chica. Se revisa en el portal y luego, en la misma tarjeta,
  «Ya revisé…» y **«▶▶ Subir el resto del Excel»** (no hay que volver a
  subir el archivo).
- **Uno a la vez.** Mientras sube un Excel, el agente no toma otros trabajos
  de la cola; el letrero dice «▶ Ahora: Subiendo al portal…» y lo que se
  encole espera a que termine.
- **Un agente viejo nunca recibe un piloto.** Uno abierto antes de esta
  actualización no sabría que es un piloto y subiría todas las facturas; por
  eso el motor no se lo entrega, y el piloto espera a que se reabra la
  ventana.
- **SIMED va solo con el texto.** Por esta vía viaja el Excel, no la carpeta
  de PDF de trámite: el robot carga la respuesta y la fecha, sin adjuntar
  PDF. Si la respuesta debe llevarlos, se carga como siempre, con la carpeta
  de soportes.
- Las opciones del robot (carpeta de trabajo, índice de soportes, cerrar
  residuales, navegador visible) son las mismas que se guardaron en la
  ventana del Agente de Lotes. La carpeta de trabajo, si no hay nada
  guardado, es `lotes_agente` en la carpeta del usuario: ahí queda el Excel,
  el reporte, el registro y los pantallazos de cada lote.
- Si en ese PC sigue abierto el Agente de Lotes y se quiere que solo él suba
  los Excel: `AGENTE_BOTS.cmd --sin-lotes`. Si quedan los dos abiertos no
  pasa nada: el motor entrega cada lote a uno solo.

## El letrero de la pantalla

Arriba de las tarjetas de bots hay un letrero que dice si hay quién los corra:

| Letrero | Qué quiere decir | Qué hacer |
|---|---|---|
| 🟢 Agente conectado en PCSINAC07 (hace 5 s) | Hay un PC escuchando. | Nada: lo que se encole corre ahí. |
| ⚠ …es de una versión anterior | Esa ventana se abrió antes de la última actualización. | Cerrar la ventana del agente y abrirla de nuevo. |
| ▶ Ahora: Subiendo al portal el lote #N… | El agente está subiendo un Excel de respuestas. | Nada: lo demás espera a que termine. |
| 🟠 Ningún PC está escuchando la cola | No hay agente abierto (o se cerró). | Abrir `AGENTE_BOTS.cmd` en el PC del HUS. |
| ⛔ El servidor no deja entrar a ningún agente | Falta `AGENTE_LOTES_TOKEN` en el `.env` del motor. | Agregar el renglón `AGENTE_LOTES_TOKEN=<una clave larga inventada>` y reiniciar el motor. |
| 🔑 Hay un agente intentando conectarse con una llave que el motor no reconoce | Hay un agente abierto, pero con otra llave: no corre ningún bot. | Cerrar la ventana del agente y abrirla de nuevo (el agente actualizado elige solo la llave buena). Si sigue, la llave del motor es `AGENTE_LOTES_TOKEN` de su `.env`. |
| 🔑 La llave del agente es la de ejemplo | El `.env` tiene la llave que trae `.env.example`. | Cambiarla por una propia (en el `.env` y donde la use el agente). |

## Los avisos de la ventana del agente

| Aviso | Qué quiere decir |
|---|---|
| `✓ Conectado. Esperando trabajos…` | Todo bien. |
| `→ Subiendo al portal el lote #N de COOSALUD (…)` / `→ Piloto: subiendo al portal solo la factura …` | Tomó un Excel de «Radicar en portales». Debajo dice la carpeta donde quedan el reporte, el registro y los pantallazos. |
| `Cloudflare está bloqueando al agente (error 1010)` | El cortafuegos del dominio frena al agente antes de llegar al motor. Desde el 07-10-2026 el agente se presenta como navegador y pasa; si vuelve a salir, en Cloudflare: Security → Bots → apagar Bot Fight Mode, o una regla WAF que deje pasar `/bots/trabajos/*`. |
| `El motor no reconoce la llave de: …` | Una de las llaves guardadas en el PC (la variable de Windows o la del agente de lotes) no es la que usa el motor. El agente prueba todas y se queda con la buena; ese aviso dice cuál hay que actualizar. |
| `El motor no reconoce ninguna de las llaves de este PC` | Ninguna sirve. La del motor es `AGENTE_LOTES_TOKEN` de su `.env` (o la de las variables de la cuenta de Windows con la que arranca el motor). El agente vuelve a probar cada minuto. |
| `No hay respuesta del motor (URLError: … getaddrinfo failed)` | El agente le hablaba al motor por internet y el PC se quedó sin red o sin nombres (DNS). Desde el 17-12-2026, si nadie le dio una dirección (`MOTOR_GLOSAS_URL`), el agente mira enseguida si el motor contesta en este mismo PC (`http://127.0.0.1:8080`) y sigue con él. También lo mira cada 2 minutos. Pasa cuando el agente se abrió mientras el motor se reiniciaba (autodespliegue `YA`). |
| `✓ El motor contesta en este mismo PC: sigo con http://127.0.0.1:8080 …` | Ya no depende de la red ni de internet para hablarle al motor. |
| `El motor no tiene llave para agentes` (503) | Falta `AGENTE_LOTES_TOKEN` en el `.env` del servidor. |
| `No hay respuesta del motor` | Motor reiniciando o sin red. El agente reintenta solo; no hay que cerrarlo. |

## Qué cambió el 07-10-2026 (por qué antes «no hacían nada»)

Los 31 bots decían «nunca ha corrido desde la plataforma». Había cuatro causas:

1. **Cloudflare cortaba al agente con 403.** Cada consulta rebotaba: el agente
   nunca llegó a la plataforma. Al agente de lotes le pasó lo mismo el
   17-07-2026 y se arregló presentándose como navegador; a este nunca se le
   había puesto. A los radicadores autónomos (COOSALUD, SIMED, Mutual Ser) se
   les puso lo mismo, porque también le hablan al motor.
2. **Los datos no llegaban al bot.** La pantalla tenía un solo cuadro de texto
   libre, y lo escrito viajaba en variables que ningún bot lee. Ahora cada bot
   tiene su formulario con los datos que de verdad pide (los mismos de su
   línea de órdenes), la plataforma los revisa al encolar y dice qué falta, y
   el agente se los pasa al bot tal cual. Una prueba compara cada dato del
   formulario contra el bot, para que no se desalineen.
3. **Un bot que pedía algo por teclado se quedaba esperando para siempre.**
   Ahora el bot no tiene teclado: si pide algo, termina de una vez y el error
   dice qué faltaba.
4. **La pantalla no sabía si había un PC escuchando.** Ahora cada consulta del
   agente deja su «latido» y el letrero lo muestra.

Además: el agente ya no se cierra si el motor no contesta, muestra en su
ventana lo que el bot va diciendo, avisa el avance a la tarjeta cada 15 s, y
detiene el bot si alguien lo cancela desde la pantalla.

## Para quien mantiene esto

- El catálogo de bots y sus formularios: `app/services/bots_hus.py`
  (`campos`, `al_menos_uno`, `excluyentes`, `limite_minutos`).
- La cola y el latido: `app/api/routers/bots.py` (tabla `agentes_pc`).
- El agente: `tools/agente_bots_hus.py`. Si cambia lo que el agente entiende,
  se sube `VERSION` aquí y `VERSION_AGENTE` en el catálogo (hay una prueba que
  exige que sean iguales), y la pantalla pide reabrir los agentes viejos.
- Pruebas: `tests/test_api/test_bots_corren_de_verdad.py` (incluye la cadena
  completa con un bot de verdad) y `tests/test_api/test_bots_administrados.py`.
