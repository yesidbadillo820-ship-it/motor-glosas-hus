# Robot de DUSAKAWI EPS-I (plataforma SIE)

`tools/radicar_glosas_dusakawi.py` radica en SIE, la plataforma de DUSAKAWI EPS-I
(Asociación de Cabildos Indígenas del Cesar y Guajira), la respuesta de una glosa que
ya está lista en el motor. Se lanza desde la ventana de **«Marcar radicada»** de la
Bandeja, como el de Horus (FOMAG) y el del SIMED.

Lo pidió Yesid el 09-12-2026, con la HUS0000566059: «no, la idea es que se radique todo
desde el motor como ya se habia quedado claro en la bitacora» (G-63). Los pasos salen
de la grabación que hizo ese día en SIE, y de lo que dijo con ella: «la idea es ir
colocando la observacion en todos los campos luego darle enviar».

## 1. La clave de SIE, en el PC

El robot entra con el NIT del hospital (900006037) y el usuario y la clave de SIE. Se
guardan una sola vez en el PC del motor, en el usuario de Windows. Nunca pasan por el
chat ni por el repositorio. En PowerShell, con sesión normal, sin administrador:

```powershell
cd C:\motor-glosas\repo
do { $u = (Read-Host "Usuario de DUSAKAWI (el de SIE)").Trim() } while (-not $u)
[Environment]::SetEnvironmentVariable("DUSAKAWI_USER", $u, "User")
$s = Read-Host "Clave de DUSAKAWI (no se ve al escribirla)" -AsSecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
[Environment]::SetEnvironmentVariable("DUSAKAWI_PASSWORD", [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b), "User")
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b); Remove-Variable s, b, u
if ([Environment]::GetEnvironmentVariable("DUSAKAWI_USER", "User")) { "Usuario guardado" } else { "Falta el usuario" }
if ([Environment]::GetEnvironmentVariable("DUSAKAWI_PASSWORD", "User")) { "Clave guardada" } else { "No quedo guardada" }
```

Las líneas se pegan una por una. En la pregunta del usuario se escribe el usuario con que
se entra a SIE: si se oprime Enter sin escribirlo, la vuelve a hacer. El 09-12-2026 quedó
vacío así, y el robot paró con «no está guardada la clave». Si la clave cambia, se repite. El robot la lee del registro de Windows: la encuentra
aunque el agente de bots se haya abierto antes. Si DUSAKAWI le diera al hospital otro
NIT de entrada, se guarda igual en `DUSAKAWI_NIT`.

## 2. Lo que hace en cada factura

1. Entra por la entrada de **PRESTADORES** de SIE
   (http://141.148.22.87:8080/sie_dusakawi/loginIps.xhtml) con el NIT, el usuario y la
   clave. **Siempre con la clave.** La dirección de la ficha de Cartera, `homeIps.xhtml`,
   abre «Respuesta Glosa 1» sin pedirla y sin sesión: ahí toda búsqueda da «No existen
   datos para mostrar» y «Error no manejado». Por eso fallaron los ensayos del 09-12-2026.
   Yesid lo explicó así: «ES EL ERROR QUE SALE CUANDO ENTRA DIRECTO SIN COLOCAR PRIMERO
   LAS CREDENCIALES QUE SON». Si la entrada no pide la clave, el robot oprime «Salir»
   («Sesión Cerrada») y vuelve a la entrada; si tampoco la pide, no sigue.
2. Abre **«Respuesta Glosa 1»** desde el menú; si el menú no se deja oprimir, va directo
   a su página, que con la sesión abierta muestra la búsqueda. Oprime **«Limpiar»**,
   escribe la factura **sin los
   ceros** (HUS0000566059 → HUS566059), oprime **«Buscar»** y después **«Haga [clic] para
   editar»** (el lápiz de la fila). Primero la busca sin tocar el filtro: con la sesión
   abierta, la HUS566059 salió así el 09-12-2026. Si no sale, la busca otra vez con
   **«Respondida = Sí»**. Si SIE no la muestra de ninguna de las dos formas, o muestra más
   de una, no sigue, y deja el pantallazo de la búsqueda. Si SIE contesta con un error
   («Error no manejado»), para ahí y lo dice: no se envió nada y se puede volver a mandar.
3. Mira la columna **«Envio Respuesta»** de la fila de la factura en la búsqueda. Si
   tiene fecha, la respuesta ya salió: no envía otra vez, y la glosa queda para una
   persona. Tampoco sigue si la factura salió con «Respondida = Sí» y no pudo leer esa
   columna. (La pestaña «Trazabilidad» no sirve para esto: trae vacíos todos sus campos,
   hasta la fecha de radicación.)
4. Cuenta los renglones de SIE. Tienen que ser tantos como los del motor.
5. En **cada renglón** escoge la respuesta en el desplegable de ese renglón (SIE deja en
   la página los paneles de los que ya se usaron) y escribe la observación: **solo el párrafo
   de la extemporaneidad** («ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA… GLOSASYDEVOLUCIONES@
   HUS.GOV.CO.»), el mismo en todos, sin el cuadro de cada concepto. Lo pidió Yesid el
   09-12-2026: «que sea solo con la observacion de la extemporanedad». Después lee lo que
   quedó escrito: si SIE lo cortó, no sigue.
6. Avisa al motor. Desde aquí, lo que falle deja la glosa **dudosa**.
7. En **«Soportes Adicionales»** escoge el PDF radicable en **«Seleccione»**, el de esa
   pestaña, como una persona: lo oprime y escoge el archivo en el cuadro que se abre. Oprime
   **«Importar»**, que sale después de escoger el archivo, marca el archivo y le pone el
   tipo **«Detalles de cargos»** (escribe «det» letra por letra, para que salga la lista).
8. Vuelve a **«Cuentas Médica»**, revisa que cada observación siga escrita y oprime
   **«Enviar»**. Si SIE pregunta si está seguro, en cualquier cuadro que se vea, dice que
   sí («Sí», «Aceptar» o «Confirmar») y antes deja el pantallazo `…_PREGUNTA_….png`.
9. Después de «Enviar», SIE vuelve a la búsqueda sin ningún aviso, y la columna
   **«Envio Respuesta»** de la factura trae la fecha del envío (el 10-12-2026, con la
   HUS566059: «2026/12/10 00:00»). Si la trae, quedó: la glosa queda radicada con el GI y
   su carpeta, y el comprobante es el pantallazo `…_ENVIO_….png` de esa búsqueda. Si la
   trae vacía, no quedó, diga lo que diga el aviso de SIE, y la glosa queda dudosa. Solo si
   no puede leer la columna, se guía por el aviso. La dudosa se resuelve en la misma
   ventana con **«✔ Sí quedó»** o **«✖ No quedó»**.

## 3. Lo que todavía no hace

- **Otra respuesta que no sea la extemporánea.** Hoy sabe una: RE9502 → «Glosa 996
  (GI = 0)», la que escogió Yesid en la grabación. Con otro código no adivina la opción
  de SIE: la glosa queda para una persona, con el motivo.
- **Plata aceptada.** «Glosa 996 (GI = 0)» no acepta nada.
- **Párrafos distintos por renglón.** En SIE va la misma observación en todos los
  renglones (CO-04: la extemporánea va igual a todas las glosas de la factura). Si los
  conceptos del motor dicen días distintos, o alguno no trae el párrafo, el robot no
  envía y dice cuál.
- **El aviso de SIE al enviar.** En el primer envío de verdad (10-12-2026) SIE no dio
  ninguno: volvió a la búsqueda con la fecha en «Envio Respuesta». El aviso solo cuenta
  cuando esa columna no se puede leer: si dice que se guardó, se envió, se registró o se
  radicó, o «con éxito».
- **Si SIE guarda la respuesta apenas se escoge.** Después de la grabación, la HUS566059
  mostraba «Glosa 996 (GI = 0)» en los 13 renglones, sin haberse enviado. No se sabe si
  fue por la opción que se escogió en la grabación o si SIE la muestra así de entrada. El
  ensayo también escoge la del primer renglón; si la factura sale después como
  «Respondida = Sí», el robot la encuentra igual.

## 4. Primero el ensayo, después el piloto

Desde la ventana de «Marcar radicada»: **«🧪 Ensayo sin guardar»** y, después,
**«🤖 Radicar en SIE (DUSAKAWI)»**. El agente de bots tiene que estar abierto en el PC
(`tools\AGENTE_BOTS.cmd`, sesión normal).

El ensayo hace los pasos 1 a 5 en el **primer** renglón, mira que en «Soportes
Adicionales» se vea «Seleccione», y sale sin escoger ni subir nada y
sin oprimir «Enviar». No busca «Importar», porque sale después de escoger el archivo. Deja un pantallazo y un archivo con la observación entera. Después vuelve a
abrir la factura para comprobar que SIE no guardó la observación que escribió. Si
«Envio Respuesta» ya tiene fecha, el ensayo para ahí y lo dice.

En la ventana del agente se ve cada paso: «Entró a SIE…», «Abrió «Respuesta Glosa 1»»,
«Búsqueda de HUS566059: 1 resultado(s)», «Abrió la factura…». Si algo falla, el aviso dice
en qué elemento se quedó y por qué (lo que contesta el navegador, por ejemplo «element is
outside of the viewport»), y deja el pantallazo `DUSAKAWI_<factura>_FALLO_….png` en
`C:\motor-glosas\repo\data\evidencias_radicacion`.

Desde la consola del PC, lo mismo:

```powershell
cd C:\motor-glosas\repo
py tools\radicar_glosas_dusakawi.py --ensayo --factura HUS0000566059
```

## 5. Si SIE cambia: la grabadora

Los campos de SIE tienen nombres que JSF numera por su lugar en la pantalla
(`j_idt80`, `tabInvoice:j_idt192:…:j_idt333`). Si SIE cambia la pantalla, cambian, y el
ensayo lo dice antes de radicar nada. Para volver a enseñarle, se graba otra vez el
camino hasta el formulario, **sin llenar, sin adjuntar y sin guardar**. En PowerShell,
con sesión normal, sin administrador y sin robots corriendo:

```powershell
cd C:\motor-glosas\repo
New-Item -ItemType Directory -Force "D:\USUARIO CARTERA\Documents\SIIFA\DUSAKAWI" | Out-Null
py -m playwright codegen --target python -o "D:\USUARIO CARTERA\Documents\SIIFA\DUSAKAWI\grabacion_dusakawi.py" "http://141.148.22.87:8080/sie_dusakawi/loginIps.xhtml"
```

- En la ventana de la grabadora («Playwright Inspector») se oprime el botón rojo
  **Record** para pausarla **antes** de escribir el usuario y la clave, y se vuelve a
  oprimir después de entrar.
- **Si la clave quedó grabada**, el archivo la trae en un renglón `.fill("…")`. Se
  borra ese renglón antes de mandarlo, y después se borra el archivo. El 09-12-2026 la
  clave llegó al chat así, y se recomendó cambiarla.
