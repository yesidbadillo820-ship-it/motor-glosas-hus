### La medición de «Analizar» lee las grabaciones del motor (04-12)

**04-12-2026.** Yesid fusionó y desplegó el #1412, corrió en el PC
`.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` y pegó lo que salió.

**Lo que salió en el PC:**

- Bloque A (los análisis hechos con la versión nueva): ninguno.
- Bloque B (los de antes): solo 2 análisis, uno del 03-12 a las 11:30 y otro del 04-12 a
  las 07:39. Tardaron 3,8 segundos en promedio, y el más largo, 7,2.
- El informe no traía ninguna llamada a la IA con su duración.

**Lo que eso quiere decir:**

- El lote de POSITIVA del 01-12 (163 análisis, 1,6 minutos cada uno) ya no estaba en el
  registro del motor. El motor borra ese registro al arrancar cuando pasa de 5 MB.
- Muy probable, sin comprobar: desde el despliegue no se había analizado ninguna glosa,
  y por eso el bloque A salió vacío.
- Con 2 análisis de 3,8 segundos no se puede decidir nada.

**Dónde sí están los números del lote.** El motor guarda cada análisis que termina bien
desde el 28-09-2026, para poder repetirlo sin pagar la IA. Ese archivo está en el PC
(`C:\motor-glosas\repo\data\grabaciones_glosas.db`) y guarda 120 días. De cada análisis
tiene cuánto tardó escribir el escrito, y cada llamada a la IA con su papel, el modelo
que contestó y lo que tardó.

**Lo que se hizo.** El mismo comando lee ahora ese archivo y agrega un bloque C al
informe. Dice:

1. Cuánto tardó escribir cada escrito.
2. Cuántas llamadas a la IA hizo cada análisis, y de qué papel: la principal, el
   reintento por defectos (la IA escribe otra vez porque el primer escrito no pasó una
   regla del motor) y el refinamiento (una más cuando el escrito sacó menos de 70 puntos).
3. Cuánto tardó cada llamada, cuáles no contestaron y por qué (sin conexión, límite de
   uso, sin saldo, clave rechazada).
4. Cuáles respuestas ya tenía guardadas el motor y no se volvieron a pedir. Las reconoce
   porque contestaron en menos de medio segundo, y no las mete en los promedios.
5. Qué modelo contestó. Si aparece uno que no es el de siempre, el de siempre no contestó
   y el motor pasó al siguiente de su lista.
6. Cuántos análisis hubo por entidad y por tipo de glosa (TA, SO, FA…), con lo que tardó
   cada tipo.
7. Los lotes más grandes: cuánto duró cada uno de reloj, cuánto fue escribir y cuánto fue
   lo demás (leer los soportes, el mapa de folios, guardar y la página).

Otros arreglos del comando, por lo que se vio en el PC:

- Se le puede pedir un día: `--desde 2026-12-01 --hasta 2026-12-01`.
- Dice de cuándo a cuándo va el registro, para que se sepa hasta dónde alcanza.
- Dice qué modelo escribió, aunque el registro no traiga la duración de las llamadas.
- Ya no deja un paréntesis vacío en «Los más lentos».

**Lo que el comando no hace:** no abre la base del motor, no llama a la IA y no cambia
nada. Las grabaciones se abren en solo lectura, y solo se leen las de los días pedidos.
No saca facturas, pacientes ni lo que se le mandó a la IA: segundos, cuentas, el nombre
de la entidad y el tipo de glosa (TA, SO…).

**Lo que el bloque C no puede decir:**

- Un análisis que falló no quedó grabado. Si en el lote hubo glosas que no se pudieron
  escribir, ahí no salen.
- El mapa de folios es una llamada a la IA que se hace antes de escribir. Su tiempo queda
  dentro de «lo demás», no aparte.

**Medido aquí, no en el PC.** Con una IA de mentira que contesta al instante, lo que el
motor hace por su cuenta en cada análisis tardó entre 0,1 y 0,2 segundos. Eso apunta a
que el tiempo del PC se va en leer los soportes, en el mapa de folios y en las llamadas a
la IA. Cuánto en cada cosa lo dice el bloque C.

**Cómo se probó:**

- 68 pruebas del comando; 44 son nuevas.
- Las grabaciones de las pruebas las escribe la grabadora de verdad del motor, con datos
  inventados. Así, si la grabadora cambia de forma, la prueba falla aquí y no en el PC.
- Se deshizo cada arreglo, de ocho maneras, y las pruebas lo notaron las ocho veces.
- La batería completa, al cierre.
- **Sin comprobar:** con el archivo de grabaciones del PC. Eso solo se sabe corriéndolo
  allá.

#### PENDIENTE
- **En el PC, después de fusionar** (PowerShell normal, sin administrador):
  - `cd C:\motor-glosas\repo`
  - `.\tools\autodeploy_motor_local.cmd YA`
  - `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01`
  - pegar en el chat el bloque C: es el lote de POSITIVA.
- Con esos números se escoge el siguiente arreglo de velocidad (P-309): varios análisis a
  la vez, el mapa de folios una vez por factura, las glosas de tarifa sin IA o menos
  reintentos.
- **Visto de paso, sin tocar:**
  - la tarjeta de «Analizar» ofrece «✅ Marcar factura como RESPONDIDA» en una glosa que
    ya está radicada. El motor no deja hacer ese cambio, así que el botón solo confunde;
  - «Re-analizar» no deja el renglón de tiempos en el registro.

#### LO QUE SIGUE
- Leer el bloque C del lote de POSITIVA y escoger el arreglo.
- Siguen sin tocar los cinco pendientes del motor que piden el caso real (nota del 03-12
  a las 15:56).

#### CHANGELOG
- `tools/medir_tiempos_de_analizar.py`: `leer_grabaciones` (solo lectura, solo los días
  pedidos), `lotes_de`, `bloque_de_grabaciones`, `motivo_del_fallo`, `tramo` (`--desde` y
  `--hasta`), y en `leer_registro` el modelo que escribió y de cuándo a cuándo va el
  registro.
- `tools/MEDIR_TIEMPOS_DE_ANALIZAR.cmd`: el encabezado dice de dónde lee.
- `docs/TIEMPOS_DE_ANALIZAR.md`: el bloque C y lo que no puede decir.
- `docs/DECISIONES_DEL_AUDITOR.md`: en P-309, lo que salió en el PC el 04-12.
- `tests/test_tools/test_medir_tiempos_de_analizar.py`: 44 pruebas más.
