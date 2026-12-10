# Guía: informe masivo y bot de respuestas SIIFA

Dos scripts nuevos para la plataforma **SIIFA** (Ministerio de Salud —
módulo de Seguimiento de facturas), distinta de COOSALUD/SIMED/DGH. Contexto
completo de la plataforma, roles y plazos en `docs/CONTEXTO_SIIFA.md`.

A diferencia de los bots COOSALUD/SIMED (Playwright, porque esos portales no
tienen API), **SIIFA sí publica una API oficial de interoperabilidad**, así
que estos dos scripts hablan HTTP directo — no abren navegador, no dependen
de que cambie un botón en la pantalla.

| Script | Para qué |
|---|---|
| `tools/siifa_reporte_seguimientos.py` | Trae **todas** las glosas/devoluciones del HUS registradas en SIIFA (los 2.579+ registros de `Listar seguimientos`) y arma un Excel — resuelve "verlas en un informe masivo". |
| `tools/responder_glosas_siifa.py` | Lee un Excel tipificado y carga cada respuesta en SIIFA por API — resuelve "un bot que ayude a cargar las respuestas". |

---

> **La forma fácil, sin escribir comandos:** doble clic en
> `tools\CARGAR_SIIFA.cmd`. Hace todo el flujo desde un menú (bajar el
> informe, armar los archivos, piloto de 1 glosa, cargue y reintentos), e
> instala solo lo que falte. El paso a paso escrito está en
> `docs/CARGUE_SIIFA_PASO_A_PASO.md`. Lo de abajo son los comandos sueltos.

## 0) Antes de la primera corrida

### Las CINCO IPS

El auditor administra cinco prestadores, cada uno con su propio usuario del
portal (el ISABU entró el 24-11-2026). Cada uno tiene su carpeta y sus
credenciales, y **se pueden trabajar todos al mismo tiempo** en ventanas
distintas.

| Nombre corto | Entidad | NIT | Carpeta |
|---|---|---|---|
| `HUS` | E.S.E. Hospital Universitario de Santander | 900006037 | `...\SIIFA\HUS` |
| `SOCORRO` | Clínica Socorro | 900190045 | `...\SIIFA\SOCORRO` |
| `GIRON` | Clínica Girón | 890203242 | `...\SIIFA\GIRON` |
| `GUANE` | Clínica Guane | 804006936 | `...\SIIFA\GUANE` |
| `ISABU` | E.S.E. Instituto de Salud de Bucaramanga | 800084206 | `...\SIIFA\ISABU` |

Todas las herramientas reciben `--ips`:

```powershell
py tools\siifa_reporte_seguimientos.py --ips SOCORRO `
  --salida "D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\informe_seguimientos.xlsx"
```

> **La guarda que protege el trabajo.** Antes de bajar o escribir nada, la
> herramienta le pregunta al token de SIIFA a qué NIT pertenece y lo compara
> con la IPS que se pidió. Si no coinciden **se detiene sin hacer nada** y
> dice de quién son las credenciales que encontró. Con cuatro ventanas
> abiertas, esto es lo que impide cargar las respuestas de una entidad en
> otra — un error que no se puede deshacer.

Para agregar una IPS nueva se añade en `tools/siifa_perfiles.py` (ahí no hay
ni un usuario ni una clave: sólo el NIT y el NOMBRE de las variables).

### Instalar dependencias (una sola vez)

```powershell
py -m pip install httpx openpyxl
```

### Credenciales — SIEMPRE por variable de entorno, nunca en el código

**Una pareja por IPS**, porque cada una tiene su usuario en el portal:

```powershell
setx SIIFA_USER_HUS "..."        ;  setx SIIFA_PASSWORD_HUS "..."
setx SIIFA_USER_SOCORRO "..."    ;  setx SIIFA_PASSWORD_SOCORRO "..."
setx SIIFA_USER_GIRON "..."      ;  setx SIIFA_PASSWORD_GIRON "..."
setx SIIFA_USER_GUANE "..."      ;  setx SIIFA_PASSWORD_GUANE "..."
```

Cerrar y volver a abrir PowerShell para que las tome.

### Direcciones de SIIFA (ya vienen configuradas, no hay que tocar nada)

| Servicio | URL |
|---|---|
| Seguridad (login) | `https://siifa.sispro.gov.co/siifa-seguridad` |
| Factura / Seguimiento | `https://siifa.sispro.gov.co/siifa-factura` |

Están confirmadas contra el servidor real de SIIFA. Sólo si algún día el
Ministerio las cambia habría que sobrescribirlas con `setx SIIFA_AUTH_URL ...`
y `setx SIIFA_BASE_URL ...`.

### Si algo no funciona: primero el diagnóstico

```powershell
py tools\siifa_reporte_seguimientos.py --diagnostico
```

Revisa en orden: (1) si hay conexión con SIIFA, (2) si el usuario y la
contraseña sirven, (3) si la consulta responde y cuántos registros hay. Dice
exactamente en qué paso está el problema, sin bajar nada.

### Ir a la carpeta del repo

```powershell
cd C:\motor-glosas\repo
```

Se corre desde la copia del Motor de Glosas (G-09 de
`docs/DECISIONES_DEL_AUDITOR.md`: así desde el 15-09, y el auditor lo repitió
el 14-10-2026). El
autodespliegue (`tools/autodeploy_motor_local.cmd`) la pone al día sola:
revisa cada 5 minutos y, si alguien está usando la página del motor, espera
hasta una hora. Por eso ahí **no** se hace `git pull` ni `git switch`. Además,
el autodespliegue hace `git reset --hard`, así que lo que se guarde dentro de
esa carpeta se puede perder: los informes y cargues van siempre a
`D:\USUARIO CARTERA\Documents\SIIFA\…`.

Para saber si ya llegó un arreglo recién subido:

```powershell
git -C C:\motor-glosas\repo log -1 --format="%cd %h %s" --date=short
```

Si hace falta ya y todavía no llegó, se fuerza la actualización, con la sesión
normal y sin bots corriendo (G-09 de `docs/DECISIONES_DEL_AUDITOR.md`):

```powershell
C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA
```

Antes esta guía decía `cd C:\temp-notas` y `git pull`. Las copias que se
encontraron el 14-10 en `D:\temp-notas` y en `D:\USUARIO CARTERA\Downloads`
son de julio a septiembre. No traen los arreglos del 30-09: con ellas, una
descarga cortada se guardaría como completa.

---

## 1) Informe masivo de las glosas (`siifa_reporte_seguimientos.py`)

### Todo lo que haya (glosas + devoluciones)

```powershell
py tools\siifa_reporte_seguimientos.py `
  --salida "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx"
```

### Solo lo pendiente por responder (para priorizar el trabajo del día)

```powershell
py tools\siifa_reporte_seguimientos.py `
  --tipo GLOSA --sin-respuesta `
  --salida "D:\USUARIO CARTERA\Documents\SIIFA\glosas_pendientes.xlsx"
```

### Una sola factura

```powershell
py tools\siifa_reporte_seguimientos.py `
  --factura HUS532426 `
  --salida "D:\USUARIO CARTERA\Documents\SIIFA\HUS532426.xlsx"
```

### Si la descarga se corta, el informe NO sale como completo

Desde el 30-09-2026 el informe se compara contra el total que anuncia SIIFA.
Si el recorrido termina antes de llegar —una página vacía, el tope de
consultas, un mes que no cayó en el rango—, el Excel se guarda como
`…_PARCIAL.xlsx` y no pisa el bueno. Bajando por meses, el recorrido llega
hasta el **31 de diciembre** del año, para no dejar por fuera lo que una EPS
registró con fecha futura.

**Si SIIFA deja de contestar, el bot para** (desde el 14-10-2026). Cada
consulta que se cae gasta unos 3 minutos. Cuando se caen 6 seguidas, sin
ninguna buena en medio, ya no es un mes pesado: es SIIFA que no está
contestando. El bot guarda lo que alcanzó a bajar y dice desde qué fecha
repetir (`--por-meses --desde … --hasta …`). Antes seguía partiendo cada mes
en pedazos. El 14-10, con Socorro de enero a abril, gastó horas, dejó 53
períodos fallidos y trajo 176 registros.

### Qué dice la hoja RESUMEN del informe

Es **todo** lo que SIIFA tiene registrado de la IPS, respondido y sin
responder; no es solo lo del mes. Lo pendiente es la columna «Sin respuesta».
El valor de una **devolución** se cuenta **una vez por factura**, porque en
SIIFA cada renglón de una devolución trae el valor de la factura entera.
Antes del 14-10-2026 se sumaba renglón por renglón. En Socorro eso daba
$3.487 millones por las devoluciones de SANITAS, que son 224 facturas por
$102 millones (DHMB1105004 venía en 171 renglones).

### Ver todo lo que SIIFA manda de una factura (no guarda nada)

```powershell
py tools\siifa_reporte_seguimientos.py --ips SOCORRO `
  --factura DHMB1195168 --ver-campos
```

Muestra en pantalla cada seguimiento de esa factura **tal cual lo manda
SIIFA**, campo por campo. Sirve para saber si la plataforma trae algo que el
informe todavía no recoge —por ejemplo, la decisión final de la EPS sobre una
subsanación— antes de agregarlo al informe. No escribe nada, ni en SIIFA ni en
el disco.

El Excel trae la hoja **SEGUIMIENTOS** (una fila por glosa, con
`id_seguimiento_factura_glosa` — ese id es el que necesita el bot de
respuestas más abajo) y una hoja **RESUMEN** con totales por EPS y valor
glosado. Las filas sin respuesta quedan resaltadas.

### Qué llegó NUEVO desde la última revisión (`siifa_novedades.py`)

El portal muestra el total («Mostrando 2611 a 2620 de **2620** registros») pero
no dice cuáles son nuevos: buscarlos a mano son 175 páginas de a diez. Esto lo
responde de una: **qué entidad, qué factura, glosa o devolución, por cuánto y
con qué causal.**

```powershell
# 1) Guardar el informe que ya se tenía y bajar el de hoy
Move-Item "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx" `
          "D:\USUARIO CARTERA\Documents\SIIFA\informe_ANTERIOR.xlsx" -Force

py tools\siifa_reporte_seguimientos.py `
  --salida "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx"

# 2) Comparar los dos
py tools\siifa_novedades.py `
  --nuevo    "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx" `
  --anterior "D:\USUARIO CARTERA\Documents\SIIFA\informe_ANTERIOR.xlsx"
```

Muestra el resumen en pantalla y deja `NOVEDADES_SIIFA.xlsx` al lado, con las
devoluciones resaltadas (se responden por otra puerta). En el bot de doble
clic es la **opción [N]**, que hace los dos pasos sola.

Si no se tiene el informe anterior a la mano, se corre solo con `--nuevo`: en
ese caso lista lo que está **sin responder**, que —estando el corte anterior
cargado al 100%— es justamente lo que acaba de entrar.

> **Ojo con el valor de las devoluciones:** SIIFA repite el valor de la
> factura en cada línea de la devolución. Este informe lo cuenta **una sola
> vez por factura**; sumarlas daría $24.917 millones donde hay $111 millones.

### En qué va cada glosa y qué se vence (`siifa_estado_tramite.py`)

El panel «Avance de auditoría» del portal muestra las cinco etapas del trámite
para **una** factura. Esto las muestra para todas, y sobre todo dice **qué
tiene que hacer el hospital y cuándo se vence**.

```powershell
py tools\siifa_estado_tramite.py `
  --informe "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx" `
  --salida  "D:\USUARIO CARTERA\Documents\SIIFA\ESTADO_TRAMITE.xlsx"
```

En el bot de doble clic es la **opción [E]**. Muestra en pantalla:

- el conteo y el valor de cada etapa,
- **lo que le toca al hospital**, de mayor a menor valor, con su vencimiento,
- **las glosas levantadas** (lo que la EPS le dio al hospital: plata recuperada),
- **la EPS en mora**, cuando respondimos y no ha decidido dentro de su plazo.

> **Las que el hospital aceptó van aparte.** Una glosa respondida con
> `RE9702` (o una devolución con `RE9701`) quedó aceptada: la EPS no tiene
> nada que decidir y esa plata no se pelea más. Salen en su propio renglón,
> «Aceptada por el hospital — cerrada», y nunca en «esperando a la EPS» ni en
> «la EPS en mora».

> **Lo más importante: la etapa 4.** Cuando la EPS reitera una glosa, al
> hospital le quedan **7 días hábiles** para subsanar y nadie avisa. Una
> glosa reiterada que no se subsana queda en firme. El informe de SIIFA **no
> trae la fecha de la reiteración**, así que el semáforo no puede decir cuándo
> vence: la marca «Subsanar YA». Antes contaba los 7 días desde la respuesta
> del hospital y casi todas salían «VENCIDA» aunque la EPS hubiera reiterado
> la víspera (30-09-2026).

> **Devoluciones que la EPS no reiteró.** El informe sólo dice «se entiende
> INJUSTIFICADA (art. 6.3)» si el hospital respondió **a tiempo** (5 días
> hábiles, art. 6.2) y con un código de devolución que no la acepta (RE9601,
> o RE9501 sin importar la fecha). Si la respuesta figura tarde o con un
> código de glosa, lo dice y pide revisarla, en vez de cantar una victoria.

> **Glosas con fecha futura.** Si la EPS registró la glosa con una fecha que
> todavía no llega (SANITAS en Socorro, día y mes invertidos), el semáforo lo
> dice así —«formulada con fecha futura, error de la EPS»— en vez de mostrar
> un plazo corriendo que el hospital no puede cumplir.

La hoja RESUMEN termina con un **TOTAL** que cuenta cada devolución una sola
vez: no sume la columna de arriba, porque una devolución con líneas en dos
etapas sale entera en cada renglón.

Los días hábiles se cuentan de lunes a viernes sin descontar festivos, así que
el aviso llega un poco antes de lo estricto — nunca después.

### Subsanar lo que la EPS reiteró (`siifa_armar_subsanacion.py`)

**Etapa 4 del trámite, y la que más rápido se vence: 7 días hábiles.** La EPS
miró la respuesta del hospital y no levantó la glosa. Hay que insistir, y
nadie avisa que el reloj arrancó.

```powershell
py tools\siifa_armar_subsanacion.py `
  --informe "D:\USUARIO CARTERA\Documents\SIIFA\informe_seguimientos.xlsx" `
  --salida  "D:\USUARIO CARTERA\Documents\SIIFA\SUBSANACION.xlsx"

# Piloto de 1 (regla del repo) — OJO con --accion
py tools\responder_glosas_siifa.py `
  --excel "D:\USUARIO CARTERA\Documents\SIIFA\SUBSANACION.xlsx" `
  --accion reiteracion-respuesta --piloto 1 `
  --reporte "D:\USUARIO CARTERA\Documents\SIIFA\piloto_subsanacion.csv"
```

En el bot de doble clic es la **opción [S]**.

El escrito **no repite** la primera respuesta —la EPS ya la leyó y no la
aceptó—: deja constancia de que el hospital contestó y en qué fecha, señala
que la reiteración no aporta elemento nuevo, y conserva el argumento de fondo
de la causal.

**Tres formas de escribir la subsanación**, y la elige el prestador:

| Cómo | Qué sale |
|---|---|
| sin opciones | el motor redacta una subsanación por línea (lo de arriba) |
| `--texto plantilla.txt` | la **plantilla institucional**, igual para todas (así lo hace el HUS: `tools/plantillas/subsanacion_HUS.txt`) |
| `--repetir-respuesta` | cada glosa vuelve a radicar **su propia respuesta anterior**, con el mismo texto y el mismo código, cuando el prestador sostiene el mismo argumento |

Con `--repetir-respuesta`, una línea cuyo informe no traiga respuesta anterior
sale **sin código y marcada en REVISAR**: no se le inventa texto y el bot de
cargue la deja fuera. Las dos opciones no se combinan (escriben el mismo
campo).

> **Las devoluciones reiteradas salen aparte, en la hoja
> `DEVOLUCIONES_NO_CARGAR`, sin código ni texto.** CONFIRMADO con el manual
> oficial (Interoperabilidad Módulo 3 v1.0.2 y API v1.0.6): la subsanación de
> devoluciones **no existe** — el art. 6 de la Res. 2284/2023 termina el
> trámite en la reiteración de la EPS. Lo que sigue (refacturar, nota crédito
> o conciliación) va por fuera de SIIFA.

### Revisar el archivo ANTES de cargar (`siifa_revisar_antes_de_cargar.py`)

**Obligatorio cuando el archivo de respuestas lo llenó el auditor.** Un cargue
de 60.000 respuestas no se corrige sobre la marcha: lo que entra mal, entra
mal para siempre.

```powershell
py tools\siifa_revisar_antes_de_cargar.py --ips SOCORRO `
  --archivo "D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\respuestas.xlsx" `
  --salida  "D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\LISTO_PARA_CARGAR.xlsx"
```

Deja dos archivos: el de cargue (sólo lo que sube sin problemas) y
`..._REVISAR.xlsx` con lo que quedó fuera y **por qué**. Revisa:

| Qué mira | Por qué |
|---|---|
| Que el archivo sea de esa IPS | Cargarlo con las credenciales de otra no se deshace |
| Lo ya respondido en SIIFA | SIIFA no deja cambiar una respuesta enviada: volver a cargarla sale en ERROR («ya tiene un registro previo») |
| Textos de más de 1.500 caracteres | SIIFA los rechaza; se recortan y quedan marcados |
| Respuestas sin texto | Un código sin sustento no defiende nada |
| Código contra tipo | RE99xx es de glosa, RE95/96/97xx de devolución |
| Fecha anterior a la formulación, o formulación con fecha futura cuando la respuesta va sin fecha (el bot pone la del día) | SIIFA la rechaza. Pasó con 222 glosas de SANITAS en Socorro fechadas 09-11-2026: se cargan desde ese día |

Además, **el bot de cargue limpia el texto antes de mandarlo**: Excel guarda
el salto de línea como «_x000D_», y así lo entregaba el lector, escrito. En
pantalla no se ve, pero llegaba a SIIFA, que no deja corregirlo. Pasó con 89
de las 150 respuestas del HUS sacadas de Dinámica el 28-10. Ahora «_x000D_»
y los saltos de línea se vuelven un espacio
(`responder_glosas_siifa.limpiar_observacion`).

### El informe final del cargue (`siifa_informe_del_cargue.py`)

Después de cargar, se baja el informe otra vez y se cruza con los reportes:

```powershell
py tools\siifa_reporte_seguimientos.py --ips SOCORRO `
  --salida "D:\...\SOCORRO\informe_DESPUES.xlsx"

py tools\siifa_informe_del_cargue.py --ips SOCORRO `
  --informe "D:\...\SOCORRO\informe_DESPUES.xlsx" `
  --reporte "D:\...\SOCORRO\reporte_cargue.csv" `
  --salida  "D:\...\SOCORRO\INFORME_DEL_CARGUE.xlsx"
```

Dice cuántas quedaron **registradas de verdad en SIIFA**, con desglose por
entidad pagadora, tipo y causal — y sobre todo señala **las que el bot dio por
buenas pero SIIFA no tiene**, que son las peligrosas: se darían por
respondidas y su plazo sigue corriendo. `--reporte` se repite para juntar
varias tandas.

> Es distinto de `siifa_verificar_cargue.py`, que consulta **factura por
> factura** y saca constancias PDF: eso sirve para 17 facturas, no para
> 12.255. Este parte del informe masivo, una sola bajada.

### El balance de un corte (`siifa_balance.py`) — opción [B] del bot

Cierra el ciclo de un cargue respondiendo las cuatro preguntas de una vez:
qué estaba glosado **al corte** (la fecha del archivo con el que se armaron
las respuestas), qué de eso quedó **respondido** (separando lo que ya venía
respondido de antes), qué **sigue sin responder** (el plazo corre) y qué
**nuevo** ha glosado la EPS desde entonces.

```powershell
py tools\siifa_balance.py --ips SOCORRO `
  --corte "D:\...\SOCORRO\SIIFA_informe_seguimientos_SOCORRO.xlsx" `
  --hoy   "D:\...\SOCORRO\informe_DESPUES.xlsx"
```

Deja `BALANCE_SIIFA_<IPS>.xlsx` con el resumen (lo sin responder en rojo) y
tres hojas de detalle: `PENDIENTES` (viejo + nuevo sin responder), `NUEVAS`
y `YA_NO_ESTAN` (lo del corte que desapareció del informe: posible
reformulación de la EPS). Verifica que los dos archivos sean de la IPS
indicada antes de cruzar nada.

---

## 2) Bot de respuestas (`responder_glosas_siifa.py`)

### Paso 1 — ver los códigos de respuesta válidos

No necesita Excel, sirve para tipificar sabiendo qué códigos existen:

```powershell
py tools\responder_glosas_siifa.py --listar-catalogo
```

### Paso 2 — tipificar el Excel

Tomar el Excel de "pendientes" del paso anterior (o armar uno nuevo) y
completar dos columnas por cada glosa que se va a responder:

| Columna | Contenido |
|---|---|
| `ID_SEGUIMIENTO_FACTURA_GLOSA` | Viene del informe (columna `id_seguimiento_factura_glosa`). |
| `NUMERO_FACTURA` | Informativo, solo para el reporte. |
| `CODIGO_RESPUESTA` | Código de la tabla del paso 1 (ej. `RESP01`). |
| `OBSERVACION_RESPUESTA` | Texto de sustento. |
| `FECHA_RESPUESTA` | Opcional, AAAA-MM-DD (si se deja vacía usa la fecha de hoy). |

### Paso 3 — PILOTO de una sola glosa (regla del repo, obligatoria)

```powershell
py tools\responder_glosas_siifa.py `
  --excel "D:\USUARIO CARTERA\Downloads\respuestas_siifa.xlsx" `
  --solo-id 123456 `
  --reporte "D:\USUARIO CARTERA\Documents\SIIFA\piloto_siifa.csv"
```

Revisar el CSV: debe decir `OK`. Si dice `ERROR`, leer el detalle antes de
seguir (puede ser un código de respuesta que no está activo, o una fecha de
respuesta anterior a la fecha en que la EPS formuló la glosa — SIIFA lo
rechaza).

### Paso 4 — cargue completo

```powershell
py tools\responder_glosas_siifa.py `
  --excel "D:\USUARIO CARTERA\Downloads\respuestas_siifa.xlsx" `
  --reporte "D:\USUARIO CARTERA\Documents\SIIFA\reporte_siifa.csv"
```

### Paso 5 — si el cargue se cortó, o algo quedó en ERROR

**Si se cortó**, se lanza otra vez el mismo comando. El bot guarda aparte el
reporte que ya había (`..._anterior_<fecha>_<hora>.csv`, nunca lo pisa) y no
manda otra vez lo que ese reporte traía cargado, siempre que sea el mismo
archivo con las filas en el mismo orden. Si no lo es, o si es una subsanación
(`--accion reiteracion-respuesta`), lo guarda pero no lo salta solo: avisa y
dice con qué `--saltar-csv` relanzar. El detalle está en
`docs/CARGUE_SIIFA_PASO_A_PASO.md`, paso 6.

**Si quedó algo en ERROR**, el bot **no duplica** lo que ya quedó cargado:

```powershell
py tools\responder_glosas_siifa.py `
  --excel "D:\USUARIO CARTERA\Downloads\respuestas_siifa.xlsx" `
  --saltar-csv "D:\USUARIO CARTERA\Documents\SIIFA\reporte_siifa.csv" `
  --reporte "D:\USUARIO CARTERA\Documents\SIIFA\reporte_siifa_pass2.csv"
```

### Paso adicional — subsanación (glosa que la EPS reiteró, no levantó)

Mismo Excel/flujo, pero con `--accion reiteracion-respuesta`:

```powershell
py tools\responder_glosas_siifa.py `
  --excel "D:\USUARIO CARTERA\Downloads\subsanaciones_siifa.xlsx" `
  --accion reiteracion-respuesta `
  --reporte "D:\USUARIO CARTERA\Documents\SIIFA\reporte_subsanacion.csv"
```

---

## 3) Recordatorio importante — SIIFA no reemplaza el portal de la EPS

Responder en SIIFA **no es lo mismo** que responder en el portal propio de la
EPS (COOSALUD, etc.). Son trámites paralelos que hay que cumplir los dos:
según el manual funcional del módulo 3, cada actuación debe quedar en SIIFA
"preferiblemente por interoperabilidad o a más tardar durante las siguientes
48 horas hábiles". Ver los plazos completos del trámite de glosa en
`docs/CONTEXTO_SIIFA.md` §4.

## 3.bis) Si "se queda pensando" y no saca la información

| Lo que se ve | Qué pasa realmente | Estado |
|---|---|---|
| Arranca bien y de golpe **fallan todas** las páginas | El token de SIIFA venció (dura pocos minutos) | **Resuelto**: el cliente se re-autentica solo y sigue |
| Tarda muchísimo sin mostrar nada | Se reintentaba, con esperas largas, un error que nunca se iba a arreglar | **Resuelto**: sólo se reintenta lo reintentable |
| Trae filas pero **todas vacías** | La API devolvió los campos con otra capitalización | **Resuelto**: se aceptan las dos formas |
| Nunca termina | La API ignoraba el número de página → daba vueltas para siempre | **Resuelto**: se detecta y se corta |
| Falla al instante | Sin internet o el proxy del hospital bloquea | Revisar la red — el mensaje ahora lo dice claro |

**El error de eficiencia más caro:** `SeguimientoFactura/List` **ya trae** el
número de factura, el valor y la EPS de cada glosa. Pedir además
`/api/Factura/{id}` por cada seguimiento convierte 13 llamadas en más de
2.500 — es lo que hace que un proceso tarde horas en vez de un minuto. Estas
herramientas no lo hacen.

## 4) Estados del reporte CSV

| Estado | Significado |
|---|---|
| `OK` | Respuesta registrada en SIIFA. |
| `ERROR` | La API rechazó la respuesta — ver columna `detalle` (código HTTP y mensaje). |
| `YA_OK_PREVIO` | No se mandó porque ya estaba cargada: venía como `OK` o `YA_OK_PREVIO` en un reporte de `--saltar-csv`, o en el reporte que ya había con ese mismo nombre. Cuenta como cargada para el reintento, la verificación y el informe. |
| `YA_TENIA_RESPUESTA` | SIIFA la rechazó porque ese seguimiento ya tiene una respuesta, y no deja cambiarla («ya tiene un registro previo de respuesta y no se puede modificar»). **No es un error y no se reintenta.** No se sabe si la que quedó es la de este archivo —lo más común es que sí: entró, SIIFA se demoró en confirmar y al mandarla de nuevo contestó que ya la tenía— o la de alguien más. Se comprueba con `siifa_verificar_cargue.py --solo-ya-tenian`, que compara el código y la fecha y muestra el texto que quedó; el bot deja escrito el comando. Hasta el 07-12-2026 el bot la anotaba como `ERROR`; esos renglones viejos se reconocen por el mensaje. |

Qué quiere decir cada estado está escrito una sola vez, en `tools/siifa_estados.py`, y de ahí lo leen el bot, el verificador, el corrector y el informe del cargue.
