# Mesa de pruebas — probar el motor como si fuéramos la EPS

**Para qué.** En vez de suponer si el motor contesta bien, se toman glosas de
verdad, se lee el dictamen poniéndose en los zapatos de la entidad y se
decide: si el escrito convence, **LEVANTADA**; si no, **RATIFICADA** con la
razón anotada.

**Por qué importa más allá de la prueba.** El motor aprende SOLO de las glosas
que tienen veredicto: el «precedente interno» del puntaje de confianza y el
banco de argumentos ganadores que se le muestran a la IA leen de ahí. Al
09-09-2026 había **0 de 397** glosas marcadas — el motor no tenía de dónde
aprender por más glosas que le entraran.

Corre en el **PC del motor** (`C:\motor-glosas\repo`), con la **sesión normal
del auditor** — no hace falta «Ejecutar como administrador». Solo lee, salvo
que se le pida marcar expresamente.

## El ciclo, en tres pasos

### 1. Traer el siguiente lote

```
venv\Scripts\python.exe tools\mesa_de_pruebas.py --siguientes 5
```

Saca las cinco glosas sin veredicto que más plata valen, cada una con lo que
dijo la EPS, lo que contestó el motor, la confianza, el modelo de IA que la
redactó y **si el servicio tiene tarifa pactada cargada**. Se copia y se pega
en el chat para revisarlas juntas.

**Qué NO trae, y por qué.** Solo salen las glosas que el motor **analizó de
verdad**. Quedan fuera dos familias que no sirven para juzgarlo:

- **Las que nadie ha analizado.** Entraron por importación y su «dictamen» dice
  *«Glosa importada desde recepción · Pendiente de análisis»*. Es un aviso de
  que falta trabajarlas, no una respuesta.
- **Las contestadas con plantilla** (extemporaneidad, los textos del área).
  Son válidas y son muchas, pero no las escribió ninguna IA: revisarlas mide si
  un formato quedó completo, no si el motor argumenta bien.

Se aprendió midiendo: de las 3.028 glosas de la base, **las cinco que más plata
valían eran las cinco inservibles** — tres sin analizar y dos de plantilla.

Filtros:

| | |
|---|---|
| `--causal TA` | solo una familia: TA, FA, SO, AU, CO, CL |
| `--eps COOSALUD` | solo esa entidad (basta un pedazo del nombre) |
| `--desde-valor 1000000` | solo de un millón para arriba |
| `--largo 5000` | ver más texto del dictamen (por defecto 2.500) |
| `--incluir-texto-fijo` | también las de plantilla |
| `--incluir-sin-analizar` | también las que nadie ha analizado |

El texto sale **sin las etiquetas HTML** con que se pinta en pantalla, y los
renglones que el portal repite una vez por unidad del servicio se muestran una
sola vez, diciendo cuántas veces venían.

### 2. Marcar el veredicto

```
venv\Scripts\python.exe tools\mesa_de_pruebas.py --levantar 12,15,18 ^
    --recuperado 146400

venv\Scripts\python.exe tools\mesa_de_pruebas.py --ratificar 14 ^
    --nota "no cita el contrato"
```

`--recuperado` anota la plata que entró. **Sin él la glosa queda LEVANTADA
pero sin valor**, y la pantalla de plata recuperada la lista como «levantada
sin valor»: el programa no supone que sea el objetado, porque eso sería
inventarse plata que nadie confirmó.

Cada marca queda en la bitácora de auditoría con el antes, el después y la
razón.

### 2.bis Devolver un veredicto (`--deshacer`)

> **Lo que hay que saber antes de marcar.** El veredicto de la mesa se escribe
> en la base **de producción**, en los mismos campos que usa una decisión real
> de la EPS. Para el resto del motor, una `RATIFICADA` marcada acá pesa lo
> mismo que una que mandó la entidad: la pantalla **«Mi día» la da por
> cerrada** y el **tablero de gerencia, el ranking de gestores y la búsqueda de
> precedentes la cuentan como decidida**. (El reloj de vencimientos sí sigue
> corriendo: `RATIFICADA` no lo detiene.)
>
> Por eso, marque cuando esté decidido. Y si se marcó de más, se devuelve:

```
venv\Scripts\python.exe tools\mesa_de_pruebas.py --deshacer 2761,1709,1715
```

Devuelve cada glosa al estado que tenía **antes** de que la mesa la marcara,
despinta el sello de la EPS (`decision_eps` y su fecha), borra la nota que
escribió la mesa y devuelve la plata que se hubiera anotado.

**No adivina nada.** Se abstiene —y lo dice en pantalla— en tres casos:

| Dice | Por qué |
|---|---|
| «no la marcó la mesa» | no hay movimiento con su firma en la bitácora de auditoría |
| «alguien la cambió después» | el estado de hoy no es el que dejó la marca; pisarlo sería borrar trabajo de otro |
| «ya se había devuelto» | esa marca ya se deshizo una vez |

Todo queda anotado: cada devolución deja su propio renglón en la bitácora de
auditoría, con el antes y el después.

### 3. Ver qué tarifas faltan y cargarlas

```
venv\Scripts\python.exe tools\mesa_de_pruebas.py --tarifas
venv\Scripts\python.exe tools\mesa_de_pruebas.py --tarifas --excel
```

Muestra, de las glosas pendientes, cuáles tienen tarifa pactada cargada y
cuáles no, ordenado por la plata que representa cada código. Con `--excel`
saca los archivos para llenar la columna VALOR y subirlos en la pantalla
**Tarifas** del motor.

**Va un archivo por entidad, a propósito.** El cargue de tarifas le pone la
misma EPS a todo el archivo: si fueran juntas, la tarifa de MUTUAL quedaría
guardada bajo COOSALUD y el motor defendería facturas con una tarifa ajena sin
que nada avisara. Por lo mismo el archivo lleva **una sola hoja**: una segunda
hoja con el valor *glosado* la leería también el cargue y la tomaría por el
valor *pactado*, que es justo lo contrario.
