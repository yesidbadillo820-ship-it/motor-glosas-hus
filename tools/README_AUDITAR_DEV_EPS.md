# AUDITAR_DEV_EPS — audita las devoluciones de Nueva EPS (DGH vs RIPS vs soportes)

> **Servicio por servicio (24-11-2026):** para saber si cada autorización del
> PDE cubre el código y la cantidad que cobra el RIPS (el caso de los 5 días de
> estancia con dos autorizaciones), está `cruzar_autorizaciones_eps.py`. Ver
> `README_CRUZAR_AUTORIZACIONES_EPS.md`. Usa el buscador y el OCR de este bot.

## Formato 2026 (desde el 06-10-2026)

El Excel de devoluciones de NUEVA EPS cambió. Después de **FACTURA DGH**
trae tres bloques, con su título en la fila de arriba, y una columna suelta:

| Bloque | Columnas | De dónde sale |
|---|---|---|
| **SOPORTES FEV (FACTURA)** | TIPO · NUMERO DE DOCUMENTO · NOMBRE DEL PACIENTE | `FEV_<nit>_<factura>.pdf`: todos los documentos del paciente que traiga la factura, y su nombre |
| **SOPORTES PDE (AUTORIZACION)** | TIPO · NUMERO DE DOCUMENTO · Nº AUTORIZACION | `PDE_<nit>_<factura>.pdf`: el paciente y **todas** las autorizaciones (últimos 9 dígitos) |
| **RIPS - JSON** | TIPO · NUMERO DE DOCUMENTO · Nº AUTORIZACION | `Rips_<factura>.json`: lo que se envió, tal cual (incluido `null`) |
| **AFILIACION POR SAT** | una columna | El PDE, cuando la afiliación se tramitó en SAT (Mi Seguridad Social): «PROCESO EXITOSO» y su número |

- **Todo sale de la carpeta de radicación** (`\\Prime\radicacion_2026`),
  porque es lo que se le envió a la EPS. Se busca primero en el mes de
  radicación y en el de la factura. Cuando una factura aparece en dos
  envíos, gana el que dice la columna ENVIO del Excel.
- **Varios valores en una celda van separados por `||`.**
- Las columnas se ubican **por sus títulos**, no por su posición. El formato
  viejo escribía por posición: con este Excel habría puesto el RIPS donde va
  el FEV.
- **No toca** el bloque FACTURA DGH ni el Excel original (escribe
  `*_AUDITADO.xlsx`).
- **Colores:** en rojo lo que no cuadra (documento del FEV o del PDE distinto
  al del JSON, el mismo número con otro tipo de documento, autorizaciones
  distintas); en amarillo, el JSON con alguna autorización en `null`.
- **`?` en un TIPO:** el documento está, pero el bot no reconoció su tipo. Se
  mira en el PDF (FUENTES lo dice).
- **Lo que el bot no supo leer se dice en FUENTES** («en el FEV no se halló
  el documento del paciente», «en el PDE no se halló ninguna autorización»),
  y al final la ventana dice cuántos fueron: un número alto quiere decir que
  hay una forma de factura o de PDE que el bot todavía no conoce.
- **Hojas nuevas:**
  - **FUENTES:** de qué carpeta y de qué archivo salió cada dato, y lo que no
    cuadra, en palabras;
  - **DETALLE:** todos los usuarios y servicios del JSON;
  - **LEEME:** cómo se lee el archivo.
- **Prueba primero:** al arrancar pregunta cuántas facturas. Escriba `10`,
  revise ese Excel y después corra todas (Enter). Lo ya leído se guarda en
  `*_cache_lectura.json`: volver a correrlo no relee los PDF, y un corte a la
  mitad no pierde lo hecho. Ese archivo se puede borrar: el bot vuelve a
  leer todo.
- **El caché guarda el texto de cada PDF, no lo que el bot concluye de él.**
  El paciente, las autorizaciones y el SAT se vuelven a sacar del texto en
  cada corrida, en segundos. Así, si mañana se corrige cómo se lee una
  factura, no hay que repetir el OCR.

- **Lee varias facturas a la vez:** una por núcleo del PC, sin pasar de 4.
  Los soportes de la radicación están escaneados, y casi todas las páginas
  se leen con OCR, de 3 a 5 segundos cada una. Una por una, la primera
  corrida real (06-10, 1.569 facturas) calculaba 2½ horas. Medido con OCR de
  verdad sobre 24 PDF escaneados: 18,1 s una por una y 6,6 s con tres a la vez.
- Los avisos de MuPDF «cmsOpenProfileFromMem failed» ya no salen en la ventana.
  Son un perfil de color dañado dentro del PDF y el texto se lee igual.
- **Memoria:** cuántos PDF lee a la vez depende de los núcleos y de la memoria
  disponible (700 MB por lector, sacados de lo que se midió en el PC del HUS);
  la ventana lo dice. La hoja va al OCR en gris y con un tope de 2.500 píxeles
  por lado: un escaneo que declara la hoja gigante gastaba 1,2 GB por sí solo,
  y el 06-10 el PC se quedó sin memoria («MemoryError»).
- **Lo que falla no se guarda:** si el OCR de una hoja falla o un PDF no abre,
  esa lectura se usa en la corrida, FUENTES lo dice, y la próxima corrida la
  vuelve a intentar (solo esas).
- **El Excel que propone al arrancar** es el más reciente junto al `.cmd`,
  primero el de NUEVA EPS; nunca el `_AUDITADO`.

### Cómo se lee la factura (FEV) del DGH

Se vio por primera vez en la corrida real del 06-10-2026, donde el lector
anterior (que buscaba «CC 123…») dejó vacío el bloque FEV de las 1.569
facturas. La factura del DGH escribe al paciente así:

```
Paciente 63000222                       (con capa de texto: un dato por renglón)
NOMBRE COMPLETO DEL PACIENTE
Tipo Subsidiado
Tipo Doc
...
CédulaCiudadanía

Paciente 1098000111 | NOMBRE COMPLETO DEL PACIENTE Tipo Subsidiado   (escaneada, con OCR)
Tipo Doc CédulaCiudadania Fecha Nac ...
```

- El **número** es el que sigue a «Paciente»; el **nombre**, lo que sigue en
  ese renglón o en el de abajo; el **tipo**, la palabra del DGH pasada a su
  sigla (`CédulaCiudadanía` → `CC`).
- **Comprobado con facturas reales solo la cédula de ciudadanía.** Las demás
  (`TarjetaIdentidad` → TI, `RegistroCivil` → RC, `CertificadoNacidoVivo` →
  CN…) siguen la misma forma, pero falta verlas en una factura real.
- Una factura de otra forma se sigue leyendo como antes (el documento con su
  tipo, «CC 123…»).

### El OCR y el idioma español

Al arrancar, la ventana dice con qué idioma lee el OCR. Si dice **«El OCR lee
en inglés»**, a Tesseract le falta el español: en los PDF escaneados las
tildes y la Ñ salen cambiadas («Autorizacién», «Afios» por «Años»), y los
nombres con Ñ o tilde pueden quedar mal escritos. El bot ya tolera esos
cambios para encontrar las autorizaciones y el tipo de documento, pero el
nombre sale como lo leyó el OCR.

Lo más probable es que venga del propio bot: cuando Tesseract no está, el
`.cmd` lo instala en silencio, y así el instalador deja solo el inglés (no
comprobado en el PC del HUS).

Para leer en español se pone el archivo del idioma, `spa.traineddata` (del
repositorio `tesseract-ocr/tessdata` en GitHub), en la carpeta `tessdata` de
Tesseract:

- `C:\Program Files\Tesseract-OCR\tessdata` — ahí hace falta administrador;
- `%LOCALAPPDATA%\Programs\Tesseract-OCR\tessdata` — si el bot lo instaló
  para el usuario; ahí no.

Al arrancar, la ventana del bot dice si ya lee con español. **Ojo con el
costo:** después de instalarlo, la siguiente corrida vuelve a pasar el OCR de
todos los escaneados, porque lo leído en inglés deja de usarse.

Lo que sigue abajo es el **formato viejo**, que funciona igual que antes.

---

Automatiza la guía de auditoría del HUS: por cada factura del Excel de
devoluciones, cruza **tres fuentes** y deja el hallazgo por escrito.

```
FACTURA DGH            RIPS - JSON              SOPORTES AUTORIZACION
(factura/soportes)     (Rips_<FAC>.json)        (OPF_*.pdf / PDE_*.pdf)
  TIPO, DOCUMENTO        TIPO, DOCUMENTO          Nº AUTORIZACION
  NOMBRE, SERVICIO       Nº AUTORIZACION          TIPO, DOCUMENTO
                                     -> OBSERVACION (diferencias)
```

El hallazgo típico es el de **recién nacidos**: el JSON trae un documento
provisional (RC largo, p. ej. `99000011122233`) distinto al de la factura y
los soportes (`1099000123`). El bot lo marca:
`OK - DIFERENCIA DEL NUMERO DE DOCUMENTO DGH VS JSON`.

## Cómo se usa

1. Copia **`AUDITAR_DEV_EPS.cmd`** a una carpeta y pon **junto a él el Excel**
   de devoluciones (`NUEVA_EPS_DEV.xlsx`, con el bloque FACTURA DGH ya lleno).
2. **Doble clic**.
3. Te pide, con valores por defecto:
   - el **Excel** (lo detecta solo si dice "DEV"),
   - la **carpeta de facturas/JSON** (por defecto la red del HUS
     `\\172.16.32.83\factura_electronica_net22`),
   - la **carpeta de soportes** (por defecto `Y:\`).

   > ⚡ **Para que sea más rápido**: en la carpeta de soportes, en vez de `Y:\`
   > (todo el disco), puedes poner la carpeta del mes, p. ej.
   > `Y:\7. JULIO 2026 - SOPORTES RADICACION`. El bot ya va **directo** a la
   > carpeta de cada factura y **poda** los envíos/facturas que no son del lote,
   > así que no recorre todo el disco; darle la carpeta del mes lo hace aún más
   > veloz. Va mostrando el progreso, así que **nunca se queda "colgado"**.
4. Queda **`NUEVA_EPS_DEV_AUDITADO.xlsx`** junto al original:
   - los bloques RIPS-JSON y SOPORTES llenos y la **OBSERVACIÓN** en color
     (verde = OK, rojo = diferencia, amarillo = revisar / sin datos),
   - dos columnas al final con la **RUTA DEL JSON** y la **RUTA DE LOS
     SOPORTES** de cada factura, para ir directo a los archivos,
   - una hoja **DETALLE** con TODOS los usuarios y servicios de cada factura.

Al terminar, en la ventana negra muestra **cuántos JSON y cuántos soportes**
encontró; si no halla soportes, imprime un **diagnóstico** con ejemplos de los
PDF que sí vio en esa ruta (para saber si la carpeta es la correcta).

## Qué compara y de dónde

- **RIPS - JSON**: del `Rips_<FAC>.json` — tipo y documento del usuario y el
  número de autorización de cada servicio **tal cual viene**; si el campo
  `numAutorizacion` está en **`null`**, se reporta `null` (no se oculta).
- **SOPORTES AUTORIZACIÓN**: de los PDF `OPF_*` y `PDE_*` — se extraen **TODAS**
  las autorizaciones (un PDE puede traer varias, una por servicio), cada una
  reducida a sus **últimos 9 dígitos** (`(POS) 5251-313608762` → `313608762`),
  más el tipo y documento del paciente (ignora NIT del hospital y prestador).
- **OBSERVACIÓN**: `OK` cuando las autorizaciones del JSON coinciden con las del
  soporte (por sus últimos 9 dígitos); avisa si el JSON trae alguna en `null`,
  y marca las que están en uno y no en el otro.
- **VALIDACIÓN SAT (PDE)**: en el PDE (el soporte que siempre se revisa), si la
  autorización se tramitó en **SAT / Mi Seguridad Social**, mira dentro y
  confirma que el proceso quedó **"Proceso exitoso"**, con su número de
  novedad. Si no aparece esa confirmación, lo marca para revisar.
- **OCR automático**: los PDF que son **solo imagen** (escaneados, sin texto)
  se leen con OCR (Tesseract) para poder sacar de ellos la autorización, el
  documento y la validación SAT. El motor de OCR se instala solo la primera
  vez; si no se puede, los PDF con texto se leen igual.
- **FACTURA DGH**: nombre, documento y servicio del paciente tomados de los
  soportes (lista de chequeo / autorización).
- **OBSERVACIÓN**: `OK` cuando la autorización coincide; marca la diferencia
  de documento DGH vs JSON, autorización distinta, o falta de datos.

## Detalles útiles

- **Solo lee**: no modifica el Excel original (escribe una copia `_AUDITADO`),
  ni los JSON ni los soportes.
- **Tolerante**: una factura sin JSON o sin soportes no detiene el resto; se
  marca en la observación.
- **Empareja bien**: busca por número de factura sin confundir `HUS999392`
  con `HUS9993921`.
- **Instala solo** Python, `openpyxl` y el lector de PDF (`pymupdf`) la primera
  vez, sin administrador.

## Opciones avanzadas (línea de comandos)

```powershell
py tools\auditar_devoluciones_eps.py NUEVA_EPS_DEV.xlsx
py tools\auditar_devoluciones_eps.py DEV.xlsx --facturas-base "\\172.16.32.83\factura_electronica_net22" --soportes-base "Y:\" --salida DEV_AUDITADO.xlsx
```
