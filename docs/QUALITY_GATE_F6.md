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
además el CSV y el JSON. Solo lee, y no saca nombres ni facturas.

| Lo que muestra | De dónde sale |
|---|---|
| Análisis, cuántos con la bandera, cuántos NO LISTO y cuántos NO LISTO por el gate | Las grabaciones de los análisis (`data\grabaciones_glosas.db`) |
| Llamadas a la IA por análisis y segundos por análisis | Las mismas grabaciones |
| Llamadas a la IA y dólares, en total y divididos por los análisis | La tabla de costos de la IA (`ai_calls`) |
| Corridas del gate: aprobadas, no aprobadas, puntaje, intentos, quién las pidió y lo que más falla | La tabla `quality_gate_runs` |

**«Ningún dictamen puede quedar peor».** Un escrito NO LISTO por el gate no queda peor:
antes habría salido LISTO sin pasar las revisiones del gate, y ahora se detiene con su
motivo. Los demás frenos del motor siguen iguales con la bandera o sin ella. Lo que sí
cuesta más es la plata: cada versión que el gate vuelve a pedir es otra llamada a la IA.
Eso es lo que mide la semana.

**Si la bandera se queda** lo decide Yesid con estos números (P-295).

## Lo que no hace

- No cambia ningún escrito: solo frena y dice por qué.
- No toca los textos fijos del motor ni las glosas en $0, que no van a la IA.
- No decide si la bandera se queda.

## La prueba que lo cuida

- `tests/test_services/test_quality_gate_f6.py`: el NO LISTO con la bandera (principal y
  varios códigos), todo como antes sin ella, el papel sin el recuadro, la reversa con el
  archivo, la corrida guardada (pero no la de una repetición) y el análisis que sigue si
  la base falla.
- `tests/test_tools/test_medir_quality_gate.py`: cada número sale de su tramo en hora de
  Bogotá; sin grabaciones lo dice; la base queda igual y no salen datos personales.
