# El quality gate encendido, con red (F6 del plan único)

**Qué es.** El quality gate revisa el escrito que escribe la IA antes de entregarlo:
mira que la glosa traiga lo necesario, pide el escrito, lo revisa y, si no pasa sus
revisiones, lo vuelve a pedir, hasta tres veces. Está en el motor desde junio de 2026:
- para el escrito principal, apagado, detrás de la bandera `QUALITY_GATE_ENABLED`;
- en las glosas de varios códigos, cada sección adicional ya pasa por él siempre.

El plan: «encender QUALITY_GATE_ENABLED con red: primero en el PC, una semana, con el
costo medido. Ningún dictamen puede quedar peor; si el refinamiento falla, sale NO LISTO
con el motivo.»

Yesid (PU-10, 01-12-2026): «se enciende primero una semana solo en el PC, con la bandera
y su reversa a mano, y se miran los números antes de dejarlo fijo. Si algo se pone rojo
sin motivo, se apaga y se anota.»

## Lo que cambió con F6 (02-12-2026)

1. **Si el gate no aprueba el escrito, sale NO LISTO con el motivo.** Hasta hoy, cuando
   ninguna versión pasaba sus revisiones, el «mejor intento» salía como un escrito más.
   Ahora lleva el recuadro rojo «⛔ EL QUALITY GATE NO APROBÓ ESTE ESCRITO», que dice lo
   que no pasó, y el motor no deja radicarlo.
   - En varios códigos, la sección que no pasó lleva el mismo aviso, y todo el escrito
     queda NO LISTO.
   - El recuadro nunca llega al papel que se le manda a la entidad.
   - **Solo con la bandera encendida.** Apagada, todo sigue como antes: las secciones de
     varios códigos con el aviso «REVISAR ESTE BLOQUE», que no frena.
2. **Cada corrida del gate queda guardada** en la tabla `quality_gate_runs`. Se guardan
   el estado, el puntaje, los intentos, lo que falló, cuánto tardó y quién la pidió
   («analizar» o «varios códigos»).
   - Antes no la guardaba nadie: el tablero del gate y la consulta E de la línea base
     daban cero.
   - Se guarda desde el despliegue, con la bandera o sin ella, porque las secciones de
     varios códigos ya pasaban por el gate. Por eso, en la medición de cierre (F14), la
     consulta E ya no dará cero aunque la bandera esté apagada.
   - Las repeticiones de glosas grabadas no se guardan, porque no son corridas de verdad.
3. **La reversa a mano:** un archivo que apaga el gate sin reiniciar el motor (abajo).
4. **La medición de la semana:** `tools\MEDIR_QUALITY_GATE.cmd` (abajo).

## Lo que decidió Yesid el 09-12-2026 (P-295 c, G-73)

> «P-295: c). El gate sigue revisando y solo el caso de verdad difícil va a Claude (PN-44).
> Mientras se construye, la bandera se queda encendida, con tope de gasto de Anthropic en
> US$ 50 al mes. Que la medición diga en qué glosa salió cada cita frenada.»

Cómo quedó en el motor:

1. **El gate sigue revisando todo, pero ya no escoge la IA.** Escribe la de siempre (Groq),
   en los tres intentos. A Claude va solo lo que iba sin la bandera: lo que el análisis
   marca como caso difícil (`routing_complejidad`: desde $ 10 millones, dos soportes o más
   con $ 5 millones o más, tres códigos o más, un texto de más de 4.000 letras o una
   palabra como «trasplante» o «tutela») y lo que el administrador pide con «IA de pago»
   (`quality_gate_adapter.modelos_del_gate`).
2. **Tope de US$ 50 al mes para Claude** (`app/services/gasto_de_claude.py`). Antes de cada
   llamada se suma lo gastado desde el primer día del mes, en hora de Bogotá. Con el tope
   alcanzado, la llamada no sale: el análisis sigue con la IA gratis, y «IA de pago» no se
   lanza y lo dice. Diagnóstico → «Gasto de la IA» muestra cuánto va del mes. El tope se
   cambia con `TOPE_CLAUDE_USD_MES` en el `.env` (con 0 no sale ninguna llamada).
   Desde ese día queda anotada **toda** llamada a Claude con lo que costó, no solo la
   principal del análisis: la suma del mes es la de verdad.
3. **En qué glosa salió cada cita frenada.** `MEDIR_QUALITY_GATE.cmd` lo dice debajo de la
   lista de citas inválidas: factura, código, entidad y número de grabación. Las
   grabaciones de antes del 09-12 solo traen las citas que dejaron el escrito NO LISTO.

## Lo que mostró la medición del 10-12-2026 y lo que se arregló ese día

Yesid corrió `MEDIR_QUALITY_GATE.cmd --desde 2026-12-02 --hasta 2026-12-07` el 10-12: 346
análisis (277 con la bandera), 142 NO LISTO (41,0 %), 104 de ellos puestos por el gate, 73
llamadas a Claude por US$ 7,00 y 322 corridas del gate (191 aprobadas y 131 no). Al leer los
motivos salieron tres cosas que no estaban bien:

1. **La lista de «citas que el gate dio por inválidas» mezclaba frenos con avisos.** Las tres
   primeras (la Resolución 2275 de 2023, 12 veces; la 3047 de 2008, 11; la 4331 de 2012, 11)
   eran avisos de norma derogada («con problemas medios»): bajan el puntaje y no dejaron
   ningún escrito NO LISTO. La medición ya no las cuenta como frenos: van en su propia lista.
   Lo que sí frena es lo «GRAVE»: por ejemplo, la 2284/2023 cuando el escrito le atribuye algo
   que su texto oficial no trae.
2. **23 de los 104 NO LISTO del gate nombraban un código, no una norma** («código 730102»,
   «CÓDIGO FMQ5413»). El gate frenaba el escrito porque llamaba CUPS a un código que no está
   en el catálogo; *después* la red de los CUPS (`_neutralizar_cups_sin_respaldo`) le quitaba
   esa palabra, y el escrito seguía NO LISTO por algo que ya no tenía. La misma red le cambiaba
   el texto al recuadro. **Desde el 10-12 el freno se vuelve a mirar sobre el texto final**
   (`quality_gate_adapter.frenos_sobre_el_texto_final`, al final de `analizar`): lo que el
   texto final ya no trae deja de frenar, y el auditor lo lee en «lo que corrigió el motor».
   Lo que el motor no arregla sigue frenando, con el motivo al día. Un freno que no se puede
   leer se queda como estaba. Lo mismo con «Refinar» y al recalificar lo LISTO viejo: si el
   escrito nuevo ya no trae la cita que el gate objetó, el freno sale (antes se quedaba
   siempre, marcado «sin revisar»). Con «Corregir a mano», la respuesta de DGH y
   `tools/pegar_escritos_en_el_motor.py`, el recuadro sale siempre desde el mismo 10-12
   (HUS0000580254, `sin_el_recuadro_no_aprobado`), porque el texto es de una persona y el
   gate revisa lo que escribe la IA; ahí lo de arriba solo alcanza la nota de una sección de
   varios códigos. Es la quinta vez de la misma regla: el sello tiene que hablar del texto
   final.
3. **El gate no recibía el texto de la glosa** y frenaba como cita falsa el escrito que la
   copiaba entre comillas, cuando el resto del motor ya lo aceptaba por la decisión P-66 de
   Yesid (09-12-2026: «citarla tal cual no es inventar»). Desde el 10-12 la recibe. Lo que no
   está ni en la glosa ni en la norma sigue siendo cita falsa.

La medición dice ahora cuántos NO LISTO lo fueron **solo** por un código que el motor ya
había corregido. Son los que con el arreglo habrían salido sin el freno.

## Qué glosas mandaba el gate a Claude hasta el 09-12-2026 (lo vio Claude el 07-12-2026)

Esta guía no lo decía cuando se encendió la bandera, el 02-12. Con el gate encendido, la IA
no la escogía el motor como siempre: la escogía el gate (`ia_router.enrutar`), y la glosa
que él llama «compleja» iba primero a Claude, que es la IA de pago:

- **toda** la glosa de FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la Policía, el
  Dispensario y las demás de las Fuerzas Militares, valga lo que valga;
- la de las demás entidades si vale $ 1 millón o más, si es ratificada o extemporánea, si
  trae dos códigos o más, si no trae código o si su texto pasa de 800 letras.

Sin el gate, a Claude va solo lo que el motor llama crítico (`routing_complejidad`): desde
$ 10 millones, dos soportes o más con $ 5 millones o más, tres códigos o más, un texto de
más de 4.000 letras o una palabra como «trasplante» o «tutela». Y lo que el administrador
mande con «IA de pago» en «Analizar glosa».

**Lo que se vio el 07-12-2026**, de 7:56 a 11:20 (`MEDIR_TIEMPOS_DE_ANALIZAR.cmd` en el
PC): de los 35 escritos que hizo la IA, Claude escribió 22, casi todos de FAMISANAR. Cada
llamada tardó 35,5 s en promedio, y cada análisis 1 min 27 s. El 01-12, sin el gate, Groq
tardaba 8,8 s por llamada. Desde ese día la medición de tiempos dice, con la bandera
encendida, cuántos escribió Claude.

- **Cuánta plata va en la semana** lo dice `tools\MEDIR_QUALITY_GATE.cmd` (abajo). Se puede
  correr antes de cerrarla, porque solo lee.
- **Para parar el gasto ya,** el archivo de la reversa apaga el gate sin reiniciar (abajo).
- **Lo decide Yesid** (P-295 y G-24). Mientras tanto la bandera sigue como él la dejó.

**La medición de la semana, corrida por Yesid el 07-12-2026** (`MEDIR_QUALITY_GATE.cmd
--desde 2026-12-02 --hasta 2026-12-07`, frente al 26-11 a 01-12):

| | Antes (sin el gate) | Durante (con el gate) |
|---|---|---|
| Análisis grabados | 747 | 336 (267 con la bandera) |
| NO LISTO | 278 (37,2 %) | 137 (40,8 %) |
| NO LISTO puestos por el gate | 0 | 99 |
| Llamadas a la IA por análisis | 1,81 | 2,09 |
| Llamadas a Claude y sus dólares | 0 | 59, US$ 5,82 (unos 10 centavos cada una) |
| Segundos por análisis | 16,3 | 25,9 |
| Corridas del gate | 0 | 312: 186 aprobadas y 126 no |

- Lo que más falló en el gate: citas (169), citas truncadas (105), referencias colgantes
  (100), contratos inventados (59) y valores inventados (42).
- La medición decía «Llamadas a la IA (todas)» y eran solo las de Claude: la tabla de
  costos no anota a Groq, que es gratis. Desde ese día dice «Llamadas a Claude», y además
  qué citas dio el gate por inválidas. Con esas citas se ve si los NO LISTO del gate
  tenían razón (normas o artículos inventados) o si al corpus le falta una norma de
  verdad: es lo primero que pide P-295.
- *Cuenta gruesa de Claude, no medida:* a unos US$ 0,22 por análisis que escribe Claude
  (50 llamadas para 22 escritos el 07-12, a unos 10 centavos cada una), un día como el
  01-12 del Dispensario, con 149 análisis, costaría unos US$ 30 con el gate encendido.

Una prueba (`tests/test_tools/test_medir_tiempos_de_analizar.py`, `TestConElGate`)
comprueba que el gate ya no manda esas entidades a Claude (P-295): si alguien lo cambia, la
prueba avisa para cambiar esta guía.

## Cómo se enciende

En el PC del motor, en PowerShell normal y sin administrador, **antes de fusionar el PR**.
El despliegue reinicia el motor, y así lee la bandera:

```
cd C:\motor-glosas\repo
Add-Content -Path .\.env -Value "`r`nQUALITY_GATE_ENABLED=1"
```

Ese comando agrega una línea al final del `.env` sin leer el resto, como se hizo con la
bandera de F1. Si el PR ya se fusionó, la bandera entra con el siguiente despliegue.

## Cómo se apaga ya mismo, sin reiniciar

```
cd C:\motor-glosas\repo
Set-Content -Path .\data\quality_gate_apagado.txt -Value "Apagado el AAAA-MM-DD: el motivo"
```

Desde el siguiente análisis, el gate queda apagado:
- el escrito principal vuelve al camino de siempre;
- las secciones de varios códigos vuelven al aviso que no frena.

No hace falta reiniciar el motor, ni permisos de administrador, ni tocar el `.env`.

- **Para volver a encenderlo:** se borra ese archivo, con
  `Remove-Item .\data\quality_gate_apagado.txt`.
- **Para quitar la bandera del todo:** se agrega la línea `QUALITY_GATE_ENABLED=0` con el
  mismo `Add-Content` de arriba. El motor se queda con el último renglón, y el cambio entra
  con el siguiente despliegue.

Si algo se pone rojo sin motivo, se apaga con el archivo y se anota qué pasó (PU-10).

## Qué se mira después de la semana

```
cd C:\motor-glosas\repo
.\tools\MEDIR_QUALITY_GATE.cmd --desde AAAA-MM-DD --hasta AAAA-MM-DD
```

`--desde` y `--hasta` son el primer y el último día con la bandera. El programa los pone
al lado de los mismos días de antes. Con `--guardar --salida "D:\...\QUALITY GATE"` deja
además el CSV y el JSON. Solo lee, y no saca nombres. Desde el 09-12-2026 (P-295) nombra la
factura, el código y la entidad de las glosas donde salió cada cita frenada.

| Lo que muestra | De dónde sale |
|---|---|
| Análisis, cuántos con la bandera, cuántos NO LISTO y cuántos NO LISTO por el gate | Las grabaciones de los análisis (`data\grabaciones_glosas.db`) |
| Llamadas a la IA por análisis y segundos por análisis | Las mismas grabaciones |
| Llamadas a Claude y sus dólares, en total y divididos por los análisis | La tabla de costos de la IA (`ai_calls`), que solo anota a Claude: Groq es gratis y no queda ahí. Desde el 09-12-2026 anota toda llamada a Claude; antes, solo la principal del análisis |
| Corridas del gate: aprobadas, no aprobadas, puntaje, intentos, quién las pidió y lo que más falla | La tabla `quality_gate_runs` |
| Las citas que el gate dio por inválidas, las que frenan, de la que más sale (desde el 07-12-2026) | Los motivos guardados de esas corridas. Solo lo que tiene forma de norma, hasta tres por motivo |
| Los códigos que el escrito llamaba CUPS y no están en el catálogo (desde el 10-12-2026) | Los mismos motivos («CUPS 730102») |
| Las citas que el gate solo avisó, sin frenar (desde el 10-12-2026) | Los mismos motivos («con problemas medios»): por ejemplo, una norma derogada |
| NO LISTO solo por un código que el motor ya corrigió (desde el 10-12-2026) | Los recuadros del freno de las grabaciones: todo lo que no pasó era un código que la red de los CUPS ya había rotulado |
| En qué glosa salió cada cita frenada (desde el 09-12-2026) | Las grabaciones de los análisis: factura, código, entidad y número de grabación |

**«Ningún dictamen puede quedar peor».** Un escrito NO LISTO por el gate no queda peor:
antes habría salido LISTO sin pasar las revisiones del gate, y ahora se detiene con su
motivo. Los demás frenos del motor siguen iguales con la bandera o sin ella. Lo que sí
cuesta más es la plata: cada versión que el gate vuelve a pedir es otra llamada a la IA,
y hasta el 09-12-2026 el gate mandaba a Claude las glosas que dice arriba. Desde ese día va
a Claude solo el caso difícil, con el tope de US$ 50 al mes (P-295).

**La bandera se queda:** lo decidió Yesid el 09-12-2026 con estos números (P-295 c), con el
tope de US$ 50 al mes para Claude.

## Lo que no hace

- No cambia ningún escrito: solo frena y dice por qué. Desde el 10-12-2026 el freno se
  decide con el escrito que de verdad se entrega, después de las redes del motor.
- No toca los textos fijos del motor ni las glosas en $0, que no van a la IA.
- No decide si la bandera se queda: eso lo decide Yesid (P-295).

## La prueba que lo cuida

- `tests/test_services/test_quality_gate_f6.py`: el NO LISTO con la bandera (principal y
  varios códigos), todo como antes sin ella, el papel sin el recuadro, la reversa con el
  archivo, la corrida guardada (pero no la de una repetición) y el análisis que sigue si
  la base falla.
- `tests/test_tools/test_medir_quality_gate.py`: cada número sale de su tramo en hora de
  Bogotá; sin grabaciones lo dice; la base queda igual y no salen datos personales; los
  avisos van aparte de los frenos, los CUPS aparte de las normas, y una cita es un solo grupo.
- `tests/test_services/test_el_freno_del_gate_habla_del_texto_final.py` (10-12-2026): el
  freno se quita cuando el texto final ya no trae lo que objetó el gate (en el código
  principal y en la sección de varios códigos), se queda con lo que el motor no arregla, y
  el gate no frena la glosa citada tal cual (P-66).
