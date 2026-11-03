# UNIR_ACTAS — las actas de conciliación en un solo Excel

Junta muchas actas de conciliación —cada una en su propia carpeta, como vienen
del portal— en **una sola tabla**, para poder filtrar, sumar y revisar todo de
una vez en lugar de abrir acta por acta.

Nació el 03-11-2026 con el paquete de **130 actas** (`RAD 1024 DE 2025`,
`RAD 1098 DE 2024`…) de la Secretaría.

---

## Cómo se usa

**Con doble clic (lo más fácil):** arrastre la carpeta de las actas encima de
`tools\UNIR_ACTAS.cmd`. Si le da doble clic a secas, le pide la ruta.
Sesión normal, **sin** «ejecutar como administrador».

**Desde PowerShell:**

```powershell
cd C:\motor-glosas\repo
py tools\unir_actas_conciliacion.py "D:\USUARIO CARTERA\Documents\ACTAS_130\130 actas"
```

El consolidado queda en esa misma carpeta como `ACTAS_UNIDAS_<DDMMAAAA>.xlsx`.
Con `--salida "D:\...\loquesea.xlsx"` se manda a otro lado. Guárdelo **fuera**
del repositorio: el autodespliegue borra lo que quede dentro.

| Opción | Efecto |
|---|---|
| `--simulacro` | Solo revisa y reporta: no escribe ningún archivo. Sirve para ver qué va a pasar antes de correrlo de verdad. |
| `--salida RUTA` | Dónde dejar el consolidado (por defecto, la carpeta de las actas). |
| `--forzar` | Apila también las actas cuyo encabezado no coincide con el del acta modelo. **Ojo:** si las columnas no son las mismas, los datos quedan corridos. |
| `--sin-revisar-formulas` | No revisa si hay fórmulas guardadas sin resultado. Acelera la corrida (es la revisión que hace que cada acta se lea dos veces). |

130 actas con unas 2.800 filas se procesan en **unos pocos segundos**.

---

## Qué sale

Un solo Excel con tres hojas:

**`ACTAS`** — el encabezado del acta tal cual viene (bandas de colores, celdas
combinadas y anchos de columna) con **tres columnas nuevas adelante**:

| Columna | Qué dice |
|---|---|
| `RADICADO` | El nombre de la carpeta del acta (`RAD 1098 DE 2024`). |
| `ARCHIVO` | El nombre del Excel del que salió la fila. |
| `FILA_ORIGEN` | El renglón exacto de ese Excel. |

Con esas tres, cualquier número del consolidado se puede devolver a su acta y a
su renglón sin buscar a mano. Los títulos quedan congelados, así que al bajar
siempre se ve de qué acta es cada fila.

**`ORIGEN`** — una línea por acta: cuántas filas aportó y entre qué renglones
del consolidado quedaron.

**`REVISAR`** — solo aparece si hubo algo que mirar (ver abajo).

**El orden es por año y número de radicado**: primero las de 2024 y después las
de 2025, cada grupo de menor a mayor. Es el mismo orden del PDF que arma
`UNIR_PDFS` con las actas, así que los dos se pueden revisar uno al lado del
otro.

---

## Lo que el bot NO hace

- **No suma nada.** No agrega totales ni subtotales: los números son los de las
  actas.
- **No borra ninguna fila.** Ni las de TOTAL, ni las que parezcan repetidas.
- **No cambia ningún valor.** Los montos siguen siendo números y las fechas
  siguen siendo fechas, así que el consolidado se puede sumar y filtrar de una.

---

## Lo que avisa en la hoja REVISAR

| Qué pasó | Qué hace el bot |
|---|---|
| **Un acta tiene otras columnas** (otro nombre, u otra cantidad) | **No la apila.** Apilar columnas corridas dañaría los números. Dice exactamente qué columna difiere y qué debería decir. Con `--forzar` se apila igual y queda el aviso. |
| **Una casilla con fórmula sin resultado guardado** | Esa casilla sale **vacía**: Excel no dejó el número guardado y el bot no se lo inventa. Se cuenta y se dice en qué actas. Se arregla abriendo esa acta en Excel y volviéndola a guardar. |
| **Una fila cuyo CONSECUTIVO no es un número** (un renglón de TOTAL, una nota al pie) | **Se apila igual** —no se borra nada— pero queda marcada, para que usted decida si debe entrar en la suma. |
| **Un acta sin filas de datos** | Se reporta. No se descarta en silencio. |
| **Un Excel que no es un acta** (no tiene la columna `CONSECUTIVO`) | Se reporta y la corrida sigue con las demás. |
| **Un archivo dañado o protegido** | Se reporta y la corrida sigue con las demás. |

**Primero corra con `--simulacro`.** Le muestra todo lo anterior sin escribir
nada; si sale limpio, vuelve a correrlo sin la opción.

---

## Detalles que conviene saber

- **El acta modelo es la primera que traiga datos** (la de radicado más
  antiguo). De ella sale el encabezado del consolidado y contra ella se comparan
  las demás.
- **El encabezado se reconoce solo:** el bot busca la celda que dice
  `CONSECUTIVO` en los primeros 40 renglones; todo lo que esté encima es
  encabezado, y los datos arrancan en el primer renglón que traiga un número en
  esa columna. Da igual si un acta trae un renglón de título de más arriba.
- **Si un acta trae celdas combinadas entre varias filas de datos** (una
  observación que abarca tres renglones, por ejemplo), el valor queda en la
  primera fila y las otras dos salen vacías. Así lo guarda Excel por dentro:
  el consolidado es fiel al archivo, no le inventa el dato a las otras dos.
- **El propio consolidado no se vuelve a leer** si se corre otra vez sobre la
  misma carpeta: no se duplica.
- **Los `.xlsx` que no se quieran dentro** (un resumen suelto, una copia) se
  sacan de la carpeta antes de correrlo, o aparecerán en `REVISAR`.
