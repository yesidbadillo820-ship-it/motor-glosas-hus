# La evidencia por ítem (F2 del plan único)

**Qué es.** Cada ítem de una glosa (cada renglón de `conceptos_glosa`) lleva un
**sello** que dice si su escrito tiene la prueba a la vista:

- **Verificado con soporte:**
  - en las causales que se defienden con la historia clínica, cada soporte que pide la
    glosa se halló en un PDF radicado, con archivo y página, y el escrito lo cita;
  - en tarifas y cobertura, la prueba es lo que cita: el escrito cita al menos una norma
    o una cláusula, y la revisión de citas dice que existe.
- **Refutado:** la revisión de citas halló que el escrito cita algo que no está en lo que
  se leyó: un folio, una frase entre comillas, un artículo o una norma.
- **No verificado:** todo lo demás, con el motivo. Por ejemplo, un soporte no se halló,
  los PDF no se pudieron leer o el escrito no dice dónde está la prueba.

Lo pide el plan único (F2): «cada concepto del dictamen con su sello: verificado con
soporte, no verificado o refutado, guardado por ítem». Yesid aprobó las seis propuestas
el 02-12-2026: «sí a las seis» (registro, PU-32). Es la base del indicador 3 de la línea
base: «ítems con evidencia citada», meta ≥ 90 %.

## Cómo se arma

- **Sin IA.** Lo arma el motor al guardar el veredicto de cada análisis
  (`veredicto_guardado.sello_de_la_evidencia`), con dos cosas que el análisis ya trae:
  - la revisión de citas, hecha contra lo que se leyó de los PDF;
  - los soportes que pide la glosa, con el archivo y la página donde se hallaron.

  No hace ninguna llamada a la IA, y una prueba lo comprueba.
- **No cambia el escrito ni frena nada.** Los frenos de siempre (el NO LISTO) siguen
  igual: «no se agrega una red nueva sin retirar otra».
- **Qué refuta.** Cinco hallazgos de la revisión de citas, cuando son graves (severidad
  ALTA):
  - el folio inventado;
  - la frase que no es literal;
  - lo atribuido a un artículo que no trata de eso;
  - la norma que no existe;
  - el artículo que no existe usado como fundamento.

  Los hallazgos de un soporte que no se leyó dejan el ítem «no verificado». *Lo propuso
  Claude.*
- **Qué causales piden la historia clínica.** Todas, menos las de tarifas (TA) y
  cobertura (CO): la misma regla de la ficha de la Bandeja
  (`catalogo_glosas.pide_la_prueba_clinica`).

## Dónde se guarda

- **En la glosa del análisis** (`historial.veredicto_sello`), junto al veredicto de
  siempre.
- **En su ítem** (`conceptos_glosa.sello_*`), cuando el escrito pasa al concepto
  (`respuesta_del_concepto.pasar_al_concepto`). También pasa cuando se re-analiza y el
  escrito sale igual.
- **Con la huella del escrito calificado.** Si el escrito cambia después (editado a mano,
  refinado, restaurado), el sello deja de valer y la ficha dice **«El escrito cambió»**.
- **Los ítems viejos quedan «sin sello».** Son los de antes del 02-12-2026 y los que no
  salieron de un análisis, como un texto fijo. No se adivinan: sin el análisis no se
  pueden mirar los folios contra los PDF.

## Dónde se ve

En la ficha de la glosa, en la Bandeja de la página nueva, en «Lo que glosa la entidad».
Cada concepto lleva su chapa:

| Chapa | Qué dice |
|---|---|
| Verificado con soporte | lo hallado: documento, archivo y página |
| No verificado | el motivo |
| Refutado | lo citado que no está, hasta tres |
| El escrito cambió | el sello era de otro escrito |
| Sin sello | escrito de antes de F2, o que no salió de un análisis |

**El sello nunca va en el papel que se radica:** es de trabajo interno.

## El antes y el después: la repetición de las glosas grabadas

El plan pide «antes y después con las 10 glosas grabadas y el costo en ai_calls dicho
con número».

La repetición (`tools\REPETIR_GLOSAS_GRABADAS.cmd`) vuelve a pasar las glosas grabadas por
el código de hoy, sin llamar a la IA. Desde F2, su resumen trae un bloque más, **«Sello
de la evidencia (F2)»**, con dos cuentas de cada sello hechas con la misma regla: la del
escrito grabado y la del escrito de hoy. Antes del 02-12-2026 el motor no guardaba ningún
sello: el «antes» de F2 es cero.

En el PC, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\REPETIR_GLOSAS_GRABADAS.cmd --ultimas 10
```

**El costo.** La repetición no llama a la IA, así que de ahí no sale el costo. El sello
tampoco hace llamadas de más: el costo por glosa en `ai_calls` es el mismo de antes de F2.

## Las glosas sin ningún ítem

La línea base de F0 (cuadre 2) contó **1.035 glosas sin ningún ítem**. No entran en el
indicador 3, que se mide sobre los ítems.

`tools\GLOSAS_SIN_ITEMS.cmd` dice por dónde entró cada una. Abre la base en solo lectura y
no crea ni cambia nada. Cada glosa va en el primer grupo cuya señal trae:

1. **DEVOLUCION:** marcada como devolución ('1', 'S' o 'Y').
2. **RECEPCION_DGH:** trae su consecutivo del DGH (hoja I/R de la recepción).
3. **RECEPCION_LIBRO:** trae la hoja, el técnico o el tipo de la recepción, sin
   consecutivo del DGH.
4. **TEXTO_SUELTO:** solo trae el texto original. Entró por «Analizar» o por un Excel sin
   las columnas de la recepción.
5. **SIN_SENAL:** no trae ninguna de esas señales.

El grupo es una lectura de esas señales, no una certeza: por eso cada fila trae también
las señales, una por una. Los archivos no llevan nombres, cédulas ni facturas.

En el PC, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\GLOSAS_SIN_ITEMS.cmd
.\tools\GLOSAS_SIN_ITEMS.cmd --guardar --salida "D:\USUARIO CARTERA\Documents\GLOSAS SIN ITEMS"
```

El primero solo muestra el conteo. El segundo deja el CSV y el JSON en esa carpeta.

## Las pruebas

- `tests/test_services/test_el_sello_de_la_evidencia.py`: la regla de las tres marcas, y
  que el sello no llama a la IA.
- `tests/test_services/test_el_sello_pasa_al_item.py`:
  - el sello en la glosa del análisis y en su ítem, con la huella;
  - el escrito que cambia;
  - el re-análisis;
  - el oyente;
  - los ítems sin sello.
- `tests/test_api/test_el_sello_sale_en_la_ficha.py`: la ficha trae el sello de cada ítem.
- `tests/test_frontend/test_el_sello_se_ve_en_cada_concepto.py`: la chapa en la pantalla.
- `tests/test_services/test_la_repeticion_cuenta_el_sello.py`: el antes y el después de la
  repetición.
- `tests/test_tools/test_glosas_sin_items.py`:
  - son las mismas glosas del cuadre 2 de F0;
  - cada una va en su grupo;
  - la base, en solo lectura;
  - sin datos personales.
- `tests/test_models/test_migracion_sello_evidencia.py`: las columnas nuevas llegan a la
  base del PC.
