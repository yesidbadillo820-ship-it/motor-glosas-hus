### El disco C: se volvió a llenar, y lo que Freebuff mandó a la papelera (10-11)

**Qué pasó.** Yesid mandó una foto del PC del motor con **4,90 GB libres de
110 GB** en C: («ayudame a limpiar espacio»). El 06-11 había quedado en 10,22 GB.
Se midió primero y no se borró nada a ciegas (G-11).

**Lo que se puede limpiar sin riesgo:**
- la caché de Chrome, 6,57 GB;
- la caché de Edge, 0,78 GB;
- los temporales de más de 7 días, 1,16 GB;
- las pruebas de la IA (`data\pruebas_ia`), 0,77 GB, para pasarlas a D:.

El comando de limpieza no liberó nada: Chrome estaba abierto, y su caché se deja,
y el comando largo se partió al pegarlo en la consola. Quedó en 4,72 GB. La
lección: con este PC, comandos cortos, y antes ver si los navegadores están
cerrados.

**Lo que más pesa en C:** el conteo completo revisó 908.137 archivos en 6 minutos.

| Dónde | GB | Nota |
|---|---|---|
| `C:\Users\cartera\AppData\Local` | 31,71 | creció 6,36 desde el 05-11; unos 19 GB todavía no se sabe de qué son |
| `C:\Windows\WinSxS` | 18 | es de Windows: solo se achica con el DISM |
| Microsoft Office | 4,44 | |
| `pagefile.sys` | 4 | fijo desde el 06-11 (G-11) |
| `C:\motor-glosas\repo` | 3,39 | `data` pesa 2,6 y creció 1,59; de eso, 0,77 son las pruebas de la IA |
| Copilot | 1,41 | creció 0,78 |
| ESET | 2,05 | programa 1,36 y datos 0,69 |

Hay cosas que el motor no usa:
- `.cache\opencode`, 0,85 GB;
- `.cache\puppeteer`, 0,66 GB;
- `aplicacion-glosas\football-predictor`, 0,66 GB;
- `.rustup`, 0,54 GB;
- `C:\dev`, 0,49 GB;
- `C:\SamFwTool`, 0,08 GB.

**Y de pronto quedó en 14,19 GB libres,** al final del conteo; la foto siguiente
dice 14,1. **No se sabe qué liberó esos 9,5 GB.** El conteo sumó 99,2 GB, pero
Windows decía al final 96,78 GB usados: algo se borró mientras se contaba. No fue
Freebuff, que trabajó en D:. Puede haber sido Windows mismo, que al quedarse sin
espacio borra puntos de restauración viejos o los restos de una actualización,
pero eso no está comprobado.

#### Lo que hizo Freebuff en D:

Yesid usó Freebuff, otra IA que no es Claude ni OpenCode, en las Descargas del
disco D:. Mandó a la papelera **462 archivos** `.exe`, `.zip`, `.bin` y `.7z`, que
suman **4,01 GB**. Entre ellos había archivos de trabajo:
- `SOPORTES.zip`, de 251 MB;
- `motor-glosas.zip`;
- más de 200 `.zip`.

En la papelera ya había 13 cosas de antes (unos 343 MB). Entre ellas, PDF de
COOSALUD de `D:\USUARIO CARTERA\Documents\COOSALUD 9-11-2026`.

Eso fue en D:, que tiene 717 GB libres, así que no ayuda en nada a C:. Se le
recomendó **no vaciar la papelera** y restaurar los `.zip`.

**Dos cosas que no cuadran (mandamiento 8):**
- Entre lo borrado había herramientas para desbloquear teléfonos (SamFwTool,
  AndroidUtility, firmware). En el PC del hospital son un riesgo de virus, y
  `C:\SamFwTool` sigue en C:.
- La configuración de Claude que usa Freebuff trae un «TU-PROJECT-ID» de
  ejemplo, que no sale de este repositorio.

#### PENDIENTE

- **Yesid:** no vaciar la papelera. Restaurar los `.zip` de trabajo y, si hacen
  falta, los PDF de COOSALUD del 9-11.
- **Opcional, para que C: no se vuelva a llenar:**
  - con Chrome y Edge cerrados, correr el comando de la caché y los temporales:
    son unos 8,5 GB más;
  - el desglose de `AppData\Local`, que solo mide, para saber qué son los
    19 GB.
- **Decisiones de Yesid:**
  - desinstalar Copilot;
  - pasar a D:, o borrar, lo que el motor no usa;
  - quitar SamFwTool y las demás herramientas de teléfonos.
- **`data\pruebas_ia` no se mueve mientras corra la batería masiva:** su
  carpeta `masiva_b4` es de las 2:50 p. m.
- **El DISM con administrador**, pendiente desde el 06-11 (WinSxS pesa 18 GB).

#### LO QUE SIGUE

Si C: vuelve a bajar de 10 GB: primero el desglose de `AppData\Local`, que solo
mide, y después se decide qué borrar.

#### CHANGELOG

Sin cambios de código.
