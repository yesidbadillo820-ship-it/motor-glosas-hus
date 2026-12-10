# Las facturas de PENDIENTES en Horus (FOMAG), cruzadas con el motor

**Para qué sirve:** saber cuáles de las facturas que Horus muestra en la pestaña
PENDIENTES están en el motor, en qué van y qué falta para contestarlas.

**De dónde sale:** Yesid, 09-12-2026, al contestar el informe de decisiones pendientes
(G-73): «P-262: a). Liste las 117 con el robot (solo lee) y crúcelas con el motor». El
27-11 la pestaña tenía 117 facturas. Las de la primera hoja llevaban más de 100 días en
rojo, y nadie sabía cuáles estaban en el motor.

**No cambia nada:** el robot solo lee Horus, y la base del motor se abre en solo
lectura.

## Cómo se corre

En el PC del motor, en PowerShell normal y **sin administrador**.

**1. El robot pasa la pestaña PENDIENTES a un CSV.** Con `--con-cabeza` se abre el
navegador, porque Horus pide el captcha a mano: el robot llena el correo y la clave, y
usted resuelve el captcha y oprime INGRESAR. Las claves son las de siempre
(`FOMAG_USER` y `FOMAG_PASSWORD`).

```
cd C:\motor-glosas\repo
venv\Scripts\python.exe tools\responder_glosas_fomag.py --tab PENDIENTES --listar --con-cabeza --reporte "D:\USUARIO CARTERA\Documents\FOMAG\PENDIENTES_HORUS.csv"
```

**2. Se cruza el CSV con el motor:**

```
.\tools\CRUZAR_PENDIENTES_HORUS.cmd "D:\USUARIO CARTERA\Documents\FOMAG\PENDIENTES_HORUS.csv"
```

En pantalla sale el resumen. El Excel `CRUCE_PENDIENTES_HORUS_<DDMMAAAA>.xlsx` queda en
la misma carpeta del CSV (con `--salida "<carpeta>"`, en otra).

## Lo que dice el Excel

Tiene tres hojas:

- **RESUMEN:** cuántas facturas hay en cada caso, y qué sigue en cada uno;
- **CRUCE:** una fila por factura de Horus;
- **NO ESTAN EN EL MOTOR.**

Cada factura cae en uno de cinco casos, en el orden en que se trabajan:

| Caso | Qué sigue |
|---|---|
| No está en el motor | Cargar la glosa al motor («Importar recepción») para contestarla. |
| Falta analizar en el motor | Analizar las glosas de esa factura. |
| Tiene un escrito NO LISTO | Revisar el escrito antes de radicar. |
| Lista para radicar en Horus | Radicar con «🤖 Radicar en Horus». |
| El motor la dio por radicada | Horus la sigue mostrando en PENDIENTES: mirar si la respuesta quedó en Horus. |

Por cada factura, la hoja CRUCE dice también:

- el valor de Horus, el objetado en el motor y si cuadran;
- la entidad con que está en el motor, y avisa si no dice FOMAG;
- las glosas del motor, con su número interno, código, estado, escrito y la fecha de
  radicado.

## Reglas del cruce

- **La misma factura con o sin ceros:** HUS511575 (Horus) y HUS0000511575 (motor) son
  la misma.
- **Las copias ocultas no cuentan.** Son las de la caja de conceptos
  (`DUPLICADA_OCULTA`).
- **Cuándo está radicada.** Una glosa está radicada cuando el robot o «Marcar radicada»
  la dejaron en `RADICADA_EN_EPS`, o cuando tiene fecha de radicado. El estado
  «RADICADA» no cuenta: es el de toda glosa que llega.
- **Una factura con varias glosas** cae en lo que falta primero: «sin analizar» antes
  que «NO LISTO», y «NO LISTO» antes que «lista».

## Lo que no hace

- No contesta ni radica nada en Horus. Para eso está «🤖 Radicar en Horus», con su
  piloto.
- No carga glosas al motor.
- No decide nada: dice qué falta.

Programa: `tools/cruzar_pendientes_horus.py`. Prueba:
`tests/test_tools/test_cruzar_pendientes_horus.py`.
