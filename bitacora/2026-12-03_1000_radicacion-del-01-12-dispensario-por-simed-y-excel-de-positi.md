### Las tres facturas que vencían el 01-12: lo que se radicó y lo que quedó (anotado el 03-12)

**Qué pasó el 01-12.** Del libro del 17-11 vencían ese día tres facturas. La causa del
papel malo de SEGUROS DEL ESTADO y su arreglo (Caso P, MG-37) están en
`bitacora/2026-12-01_1602_la-aseguradora-del-soat-que-dice-que-agoto-la-poliza.md`. Esto
es lo demás:

- **Dispensario, HUS0000568991 ($ 1.700): quedó radicada en SIMED.** Se corrió
  `tools/responder_glosas_simed.py` con el Excel de la respuesta (hoja «Respuestas
  Glosa»). En el PC faltaba el navegador del robot y se instaló con
  `venv\Scripts\python.exe -m playwright install chromium`. El portal contestó «Registro
  de respuesta a glosa completado» (OK: 1, sin confirmar: 0). El pantallazo quedó en
  `D:\USUARIO CARTERA\Documents\SIMED 01-12-2026\HUS568991_20261201_162947.png`.
- **POSITIVA, HUS0000573099 ($ 66.792.617).** «⚡ Analizar todos» iba a 1,6 minutos por
  análisis, con 163 análisis para 330 renglones, y no alcanzaba a terminar antes de las 5.
  Yesid pidió «genereme rapido un excel para responder esa glosa», «bien argumenta
  tecnica, administrativa, asistencial y juridicamente». Se le entregó
  `RESPUESTAS_POSITIVA_HUS0000573099.xlsx`:
  - los 330 renglones, cada uno con su registro de la notificación y su respuesta;
  - RE9901, $ 0 aceptado;
  - una hoja «Resumen» con los totales por código, que cuadran con lo glosado.

  Los soportes van cifrados con el programa de POSITIVA, que Yesid tiene («yo tengo el
  descifrador desde hace tres años»).
- **SEGUROS DEL ESTADO, HUS0000570942 ($ 12.654.362).** Se le dieron los escritos A y B
  para «✍ Corregir a mano». No se supo si se radicó.

**Lo que dijo Yesid de la forma de trabajar (G-59).** «no me mande a subir nada a mano o
desde otra parte que no sea en la bandeja del motor». Por eso se pidió conectar SIMED al
botón «Marcar radicada» de la Bandeja, «desde principio a fin», y el PR cuando todo esté
hecho.

#### PENDIENTE

- **Dispensario:** en la Bandeja, ficha HUS0000568991, «Marcar radicada» con el
  pantallazo de arriba.
- **Conectar SIMED a la Bandeja** (radicar y marcar desde el motor): hecho el 03-12 en la
  rama `claude/invoice-audit-bot-qa2koy`, con el Caso P
  (`bitacora/2026-12-03_1016_simed-desde-marcar-radicada-de-la-bandeja.md`). Falta el
  ensayo y el piloto en el PC, después de fusionar.
- **POSITIVA y SEGUROS DEL ESTADO:** confirmar con Yesid si se radicaron y con qué. Grabar
  en el juego dorado los papeles que se hayan radicado (`tools/grabar_caso_real.py`).
- **La lentitud de «⚡ Analizar todos»** (unas 12 horas para 15 facturas, a ese ritmo). Se
  propusieron dos arreglos y falta que Yesid diga si van en el PR de SIMED:
  - varios análisis a la vez;
  - escribir sin la IA las glosas de tarifa que traen sus cifras, como el cobro doble
    (MG-21).
- La Bandeja decía que POSITIVA vencía en «2 DÍAS» y Analizar «en 10 días», cuando la hoja
  de Cartera decía ese mismo día.

#### LO QUE SIGUE

- El ensayo y el piloto de SIMED desde «Marcar radicada».
