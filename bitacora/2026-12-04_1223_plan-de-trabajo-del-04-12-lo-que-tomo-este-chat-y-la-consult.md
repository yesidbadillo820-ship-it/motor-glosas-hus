### Plan de trabajo del 04-12: lo que tomó este chat y la consulta por factura (04-12)

**04-12-2026.** Yesid subió `PLAN_DE_TRABAJO_PENDIENTES_04122026.docx`: el plan que junta
los 17 informes de pendientes de los chats. Pegó otra vez la medición de «Analizar todos»
del 01-12 y dijo: «quiero que sigas con todo y de paso ejecuta todo lo del plan de
trabajo».

**1. La medición que pegó es la de la mañana.** El bloque C trae los mismos números: 239
análisis, 18,1 s por escrito y el reintento en 203 de ellos (85 %). El PC todavía corre la
versión anterior, porque el PR #1420 no se ha fusionado. Con el #1420 salen tres cosas
nuevas: «Por qué se le pidió escribir otra vez», «lo demás, por tipo de glosa» y «Los
tramos seguidos». Con eso se escoge el arreglo de velocidad (P-309).

**2. De la parte 7 del plan («Lo que hace Claude»), qué se hizo aquí y qué no.** Antes de
tocar nada se leyeron las notas del 04-12 de los otros chats, en sus ramas sin fusionar.

| Punto del plan | Qué pasó |
|---|---|
| Motor: `POR_VENCER` y la ventana de «Marcar radicada» | Hecho y fusionado (#1416). Las correcciones del caso real van en este mismo PR (rama `opencode/plan-de-trabajo-04-12`). |
| ADRES: el bot del trámite y el LEEME del 31126 | No se tocó. Ese mismo día el chat del ADRES le preguntó a Yesid si se hacían y él contestó «no» (nota `2026-12-04_1120`, rama `claude/gifted-euler-jlp8qi`). Quedan hasta que los pida. |
| COOSALUD: el bloque del control de noviembre (808 filas) | No se hizo aquí. Ese bloque escribe en el control de Z:. La lista de las 808 y el bloque de las 390, que sirve de modelo, están en el chat de COOSALUD y no en el repositorio. Sin ellos habría que adivinar las filas. |
| COOSALUD: el paso 6 del README («CORREGIR ERRORES DGH.bat») | No se tocó, y se avisa. Ver el punto 6. |
| SIIFA: las guías que todavía dicen `C:\temp-notas` | Hecho: 25 archivos. Ver el punto 5. |
| SIIFA: el informe que vuelve a bajar lo ya bajado | No se tocó. Es el bot que habla con SIIFA: solo se comprueba de verdad contra el portal, y los informes reales los tiene el chat de SIIFA. |
| SIIFA: los centavos de la hoja RESUMEN | No va en este PR; queda para el siguiente lote de este chat. Se miró de dónde sale: `valor_total` recorta cada valor a pesos enteros (`a_entero`) antes de sumar, y así se pierden los centavos de cada renglón. `a_entero` recorta a propósito, para los cargues del ERP, y no se toca: el arreglo es sumar los valores completos y recortar solo el total. |
| Oro: sumar el bot al mapa de proyectos | Va en la próxima juntada de la bitácora, que es un PR aparte. |

**3. Una tarea del plan ya estaba hecha.** El plan pone para hoy «borrar del `.env` del PC
el renglón `GLOSAS_CORREO_CLAVE=`». Yesid lo quitó el 27-11: el comando contestó «Quitada»
(nota `2026-11-27_0908`). Siguió saliendo como pendiente en las notas del 28-11 y del
30-11 por arrastre de Claude, y de ahí pasó a los informes y al plan. Se tacha.

Para comprobarlo sin mostrar la clave (PowerShell normal, sin administrador):

```
cd C:\motor-glosas\repo
if (Select-String -Path .env -Pattern '^\s*GLOSAS_CORREO_CLAVE\s*=' -Quiet) { 'SIGUE AHI' } else { 'No esta: ya quedo quitada' }
```

La clave de Horus sí sigue por cambiar. Después de cambiarla en Horus hay que guardarla
otra vez en el PC, con el comando del punto 1 de `tools\README_radicar_glosas_fomag.md`:
el robot la lee de ahí. Si no, el robot de FOMAG no entra.

**4. La consulta por factura: `POR_VENCER --factura`.**

- **Por qué.** El plan nombra 5 facturas «sin constancia de radicación» y otras que «ya se
  hicieron en el portal y falta dejar anotadas». El informe de `POR_VENCER` solo trae las
  que siguen contra el reloj: de una que ya no sale no dice si quedó radicada, ni con qué.
  En el caso real de la mañana no salieron la SANITAS HUS0000570465 ni la MUNDIAL
  HUS0000570786, y desde la nube no se pudo saber por qué.
- **Qué dice de cada factura que se le escriba:**

| Dice | Qué quiere decir |
|---|---|
| SIGUE CONTRA EL RELOJ | Sale con el mismo renglón del informe: los días, el margen, el escrito y por dónde se radica. |
| YA ESTÁ RADICADA | La fecha, el GI, por dónde salió y si el PDF del GI está en el disco. Es la cuenta del Excel de control de envíos. |
| YA NO CORRE | Quedó levantada, aceptada, conciliada, archivada o anulada. Dice cuál. |
| NO ESTÁ EN EL MOTOR | No hay glosa de esa factura. Si solo tiene copias ocultas, lo dice. |

- **No inventa.** Sin GI dice «sin GI anotado», y sin fecha, «sin fecha guardada».
- **El robot de «Subir Excel»** (MUTUAL SER) envía la factura y no marca la glosa. Esa
  factura sale a la vez como enviada y contra el reloj, con un «OJO»: si es la misma
  respuesta, falta «Marcar radicada».
- No filtra por gestor: cada renglón dice de quién es. Solo lee, y no saca el nombre del
  paciente.
- De paso, las filas del informe se arman en una sola función (`_las_filas`), que usan el
  informe y la consulta. El informe da lo mismo que antes.

**5. Las guías que mandaban a `C:\temp-notas`.** El repositorio está en
`C:\motor-glosas\repo` desde el 15-09 (G-09), y el PC se pone al día con el autodespliegue,
sin `git pull`. Se corrigieron 25 archivos:

- `README.md` y las dos guías del ICFES: la carpeta.
- `docs/CONTEXTO_COOSALUD.md`, `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` y
  `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: la carpeta y sin `git pull`. Las dos del
  Dispensario decían además que el PC estaba en una rama de trabajo: ahora dicen la
  principal y el autodespliegue, igual que la de COOSALUD.
- Cinco `tools/README_*.md` (conciliación e índice de soportes del Dispensario,
  objeciones del Dispensario, por factura y PDF, preauditar glosas del ADRES).
- El encabezado de 13 programas de `tools/` y el de `tools/lotes/preparar_acta869.ps1`.

No se cambió, a propósito:

- `C:\temp-notas\zonaser-chrome`. Es la carpeta del perfil de Chrome del robot de MUTUAL
  SER, con la sesión guardada. Es una carpeta de verdad en el PC: si se le cambia el
  nombre en la guía, el robot abre un Chrome sin sesión.
- Las entregas técnicas (`docs/ENTREGA_MODULO_*.md`) y
  `docs/diagnostico_lote_v2_pendientes/`: son la foto de su fecha.
- Las guías que ya explican el cambio (`tools/README_siifa.md`,
  `docs/CARGUE_SIIFA_PASO_A_PASO.md`, `CLAUDE.md`).

**6. Dos cosas que no cuadran, vistas de paso.**

- **El paso 6 del README de COOSALUD.** `CORREGIR ERRORES DGH.bat` es de julio y no lee
  el formato de errores que DGH devuelve hoy. Arreglarlo no es solo cambiarle la lectura:
  - hace falta un archivo de errores de hoy, y no hay ninguno en el repositorio;
  - ese bot, además de quitar las facturas «ya objetadas» (eso sí está en DGH-01), baja
    solo el valor de la glosa cuando DGH dice que pasa del valor del servicio. Desde
    entonces Yesid ha decidido esos errores caso por caso (por ejemplo, el 25-11:
    «corrigelo sin quitar servicios»). *Sin comprobar* si esa rebaja automática sigue
    valiendo.

  Por eso no se tocó. Lo ve el chat de COOSALUD con Yesid, con un archivo de errores real.
- **El PR #1421** (frente ADRES/FURIPS) escribe 14 renglones a mano en `BITACORA.md`. La
  regla es no hacerlo: si otro chat escribe ahí, el PR sale con conflictos. Es de otro
  chat y no se tocó.

**Cómo se probó:**

- 41 pruebas nuevas; con las que había, 149. Las de la consulta usan las clases de
  factura del plan, con datos inventados: una vencida sin radicar, una radicada por
  correo con su GI, una radicada a mano sin GI ni fecha, una que envió el robot de «Subir
  Excel», una levantada y una con solo copias ocultas.
- La misma factura escrita de cuatro maneras da lo mismo, y la 1570942 no se confunde con
  la 570942.
- La base queda igual, byte por byte, y no sale ningún dato personal.
- No hace una consulta por cada factura: con 3 y con 30 hace las mismas.
- Se deshizo cada regla nueva, de 38 maneras. Las pruebas notaron 37 a la primera. La
  que faltó: con `--factura`, el comando no respetaba «otro día como hoy» y ninguna
  prueba lo veía, porque todas usaban el día de hoy. Se le escribió su prueba, y ya la
  nota.
- La batería completa, al cierre. El resultado va en el PR.
- **Sin comprobar:** `--factura` en el PC, con la base de verdad. Es el caso real que
  falta.

#### PENDIENTE
- **Yesid, hoy:**
  - fusionar el #1420 y volver a correr la medición (sale lo nuevo del bloque C);
  - fusionar este PR y correr `POR_VENCER`, con el gestor y con las facturas;
  - cambiar la clave de Horus y guardarla otra vez en el PC.
- **En el PC, cuando este PR esté fusionado** (PowerShell normal, sin administrador):
  - `cd C:\motor-glosas\repo`
  - `.\tools\autodeploy_motor_local.cmd YA`
  - `.\tools\POR_VENCER.cmd --gestor YESID`
  - `.\tools\POR_VENCER.cmd --factura HUS0000570942 HUS0000573099 HUS0000570465 HUS0000570786 HUS0000220099 HUS0000572027 HUS0000568991 HUS0000577048 HUS0000568783 HUS0000566818 HUS0000577354 HUS0000576726`
  - pegar en el chat lo que salga de los dos. El segundo trae las 5 «sin constancia», la
    MUTUAL SER del 03-12, las 4 que el plan pide marcar radicadas el lunes y las 2 de
    FAMISANAR por enviar.
- **Lo propuso Claude y falta que Yesid lo confirme (P-310):** la consulta `--factura`, y
  que de una factura con algo radicado y una glosa corriendo se avise con «OJO».
- **Con Yesid y el chat de COOSALUD:** el paso 6 del README (`CORREGIR ERRORES DGH.bat`),
  con un archivo de errores de hoy.
- **Con los chats de su frente:** el bloque del control de noviembre (COOSALUD), el
  informe que vuelve a bajar (SIIFA), y lo del ADRES cuando él lo pida.

#### LO QUE SIGUE
- Con lo que salga de `--factura`, tachar del plan lo que ya esté radicado y decirle a
  Yesid cuáles faltan.
- Con el bloque C nuevo, corregir lo que se le pide a la IA para la regla que más hace
  reescribir.
- Los centavos de la hoja RESUMEN de SIIFA (`siifa_novedades.valor_total`): sumar los
  valores completos y recortar solo el total, con su prueba (los $38 del ISABU).
- El miércoles 09-12: cerrar la semana del quality gate (P-295) y el ensayo de «Radicar
  en SIMED» con la HUS0000582761.

#### CHANGELOG
- `app/services/por_vencer.py`: `como_estan`, `las_pedidas`, `DeLaFactura`, `Cerrada` y
  `_las_filas` (las filas del informe, en una función que usan los dos).
- `tools/por_vencer.py`: `--factura`, `facturas_escritas` y `de_las_facturas`.
- `tools/POR_VENCER.cmd` y `docs/POR_VENCER.md`.
- Pruebas: `tests/test_services/test_por_vencer.py` y `tests/test_tools/test_por_vencer.py`.
- Las 25 guías y encabezados del punto 5 (solo texto).
- `docs/DECISIONES_DEL_AUDITOR.md` (P-310) y `PROYECTO.md`.
