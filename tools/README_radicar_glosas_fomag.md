# Robot de FOMAG en Horus: radicar la respuesta desde el motor

**Qué es.** El robot que contesta en Horus (horus2.horus-health.com, el portal de
FOMAG) las glosas que ya están listas en el motor. El gestor no entra a Horus ni
pega nada a mano: así lo pidió Yesid el 27-11-2026 (G-59): «desde el motor hacer
todo».

**Dónde está.** En el motor: «Radicar respuestas a glosas» → «Robots en portales»
→ tarjeta **FOMAG (Horus)**. El robot es `tools/radicar_glosas_fomag.py`, y lo
corre el agente de bots del PC de cartera.

---

## 1. Una sola vez: la clave de FOMAG en el PC

El robot lee la clave del usuario de Windows: `FOMAG_USER` y `FOMAG_PASSWORD`.
**Nunca se escribe en el chat ni en un archivo del repositorio.** Se guarda en
PowerShell normal, sin administrador. Este comando la pide sin mostrarla y no la
deja en el historial:

```powershell
cd C:\motor-glosas\repo
[Environment]::SetEnvironmentVariable("FOMAG_USER", "1098612385@fomag.com", "User")
$s = Read-Host "Clave de FOMAG (no se ve al escribirla)" -AsSecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
[Environment]::SetEnvironmentVariable("FOMAG_PASSWORD", [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b), "User")
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b); Remove-Variable s, b
if ([Environment]::GetEnvironmentVariable("FOMAG_PASSWORD", "User")) { "Clave guardada" } else { "No quedo guardada" }
```

Ya se hizo el 27-11-2026, y salió «Clave guardada». Si la clave cambia, se repite.
El robot la encuentra aunque el agente de bots se haya abierto antes, porque la
lee del registro de Windows.

## 2. Lo que hace en cada factura

1. Entra a Horus: Cuentas médicas → Auditoría → «Facturas prestador» → **PENDIENTES**.
2. Busca la factura **sin los ceros** (HUS0000580849 → HUS580849) y abre
   «RESPUESTA GLOSA» de la fila exacta, no de una que la contenga, como
   HUS5808490.
3. Antes de escribir nada, comprueba:
   - que cada renglón de Horus sea uno del motor (código de glosa, valor y servicio);
   - que ninguno esté contestado ya con otro código de respuesta;
   - que cada renglón tenga su escrito y su código;
   - que el escrito quepa.

   Si algo no cuadra, **no escribe nada**: la glosa pasa a «La radica una persona»,
   con el motivo.
4. En cada renglón pone:

   | Casilla de Horus, en este orden | Lo que pone el robot |
   |---|---|
   | Cod. rta1 | el código de respuesta del motor (RE9901, RE9602…) |
   | Detalle rta1 prestador (lápiz) | el escrito, igual al de «Copiar texto», sin los avisos internos |
   | Vr. inicial acepta prestador | lo aceptado: $ 0 (MG-25) |
   | Vr. inicial no acepta prestador | lo objetado menos lo aceptado |
   | ✓ | guarda el renglón: sale «Respuesta a glosa guardada con éxito!», el renglón queda bloqueado y el ✓ pasa a ser «Reiniciar glosa», que el robot **nunca** oprime |
   | Archivo | el PDF radicable de la factura (`HUS0000580849.pdf`), **después del ✓ y cuando el renglón ya quedó guardado**: sale «Adjunto cargado con éxito!» |

   El orden es el que hizo Yesid el 27-11-2026 con la grabadora abierta. Antes del ✓,
   Horus no recibe el PDF («Aun no existe una respuesta!») y borra lo escrito en el
   renglón: así se cayó el piloto (trabajo #51).

   Después del ✓, el robot espera hasta 30 segundos a que el ✓ pase a «Reiniciar
   glosa» y a que se quite «Procesando Información». Solo entonces sube el PDF. Si
   Horus todavía contesta «Aun no existe una respuesta!», espera y lo vuelve a subir,
   hasta 3 veces. Así se cayó la HUS0000585876 el 16-12-2026, a las 15:58: el robot
   subió el PDF mientras Horus seguía «Procesando», y el renglón quedó guardado sin el
   PDF.

   Cada reintento sube una copia del PDF, con el mismo nombre, desde otra carpeta
   (`reintento_2`, `reintento_3`). Desde el 17-12-2026 es así porque el mismo archivo
   otra vez no le llega a Horus: el navegador no lo cuenta como un cambio. Con la
   HUS0000585876 (trabajo #73), el segundo intento no hizo nada, el robot creyó que no
   hubo aviso y siguió.

   **Sin «Adjunto cargado con éxito!» no se oprime GUARDAR RESPUESTA** (desde el
   17-12-2026). Antes el robot seguía, y la HUS0000585876 salió de PENDIENTES, con lo más
   probable sin su PDF. Ahora queda dudosa, con el pantallazo. Un «Aun no existe una
   respuesta!» que se queda en la pantalla también cuenta como que Horus no lo recibió.

   **Si el renglón ya está guardado** (de una corrida anterior que no terminó), el robot
   compara lo guardado con lo del motor: el código, lo aceptado, lo no aceptado y el
   escrito. Si todo es lo del motor, sigue desde ahí: sube el PDF y oprime GUARDAR
   RESPUESTA, sin reiniciar el renglón ni escribir encima. Si algo es distinto, para
   sin tocar nada.

   Ojo: el 17-12-2026, con la HUS0000585876, Horus no recibió el PDF de un renglón
   guardado el día anterior («Aun no existe una respuesta!»). Si vuelve a pasar, el
   robot para sin oprimir GUARDAR RESPUESTA, y el ensayo lo advierte antes.

   Si la casilla «Cod. rta1» del renglón guardado no deja leer el código (la columna
   es angosta), el robot sigue solo si lo guardado es el escrito del motor, con su
   plata, y el cuadro del escrito dice «CÓDIGO RESPUESTA: RE9901». Horus no guarda un
   renglón sin código, y el robot solo oprime el ✓ con el del motor. Lo deja dicho en
   la consola.
5. Toma el pantallazo del formulario lleno y oprime **GUARDAR RESPUESTA**. Tiene que
   salir «Respuesta guardada con éxito.», y Horus vuelve a la lista. Después el robot
   vuelve a buscar la factura en PENDIENTES. Solo si ya no está, la da por radicada.
6. El motor deja la glosa **radicada**, con el pantallazo de prueba y el número de
   la cuenta en Horus (por ejemplo, FOMAG-17590465).

## 3. El captcha

Horus pide «No soy un robot». El robot guarda la sesión en su navegador
(`%USERPROFILE%\.fomag_horus_profile`), así que lo pide más o menos una vez al día.
Cuando lo pide:

- se abre la ventana de Horus con el usuario y la clave ya escritos;
- **usted marca «No soy un robot» y oprime INGRESAR**;
- el robot espera 4 minutos y sigue solo.

Si nadie lo marca, la glosa queda en «La radica una persona». Se vuelve a mandar
cuando haya alguien: en la ventana de «Marcar radicada», otra vez **«🤖 Radicar en
Horus»**. El robot la devuelve a la cola (desde el 27-11-2026). Lo mismo vale para las
de FOMAG que entraron al libro antes del 27-11, cuando FOMAG no tenía robot.

## 4. Primero el ensayo, después el piloto

1. **Ensayo** («🧪 Ensayo sin guardar», con la factura): el robot llena el
   formulario como lo haría de verdad y **sale sin guardar**. Deja en
   `data\evidencias_radicacion\`:
   - `ENSAYO_FOMAG_<factura>_….png`: cómo quedaría;
   - `ENSAYO_FOMAG_<factura>_lo_que_va.txt`: lo que va en cada renglón, con el
     escrito entero;
   - `ENSAYO_FOMAG_<factura>_al_volver_….png`: la factura abierta otra vez, para
     comprobar que Horus no guardó nada.
2. **Piloto** («▶ Radicar 1 de piloto»): una sola factura de verdad. Mírela en
   Horus.
3. **Varias** («Radicar más…»), solo con la casilla «Ya revisé en el portal…».

A mano, en el PC (PowerShell normal, sin administrador):

```powershell
cd C:\motor-glosas\repo
py tools\radicar_glosas_fomag.py --ensayo --factura HUS0000580849
py tools\radicar_glosas_fomag.py
py tools\radicar_glosas_fomag.py --limite 20 --piloto-ok
```

En orden: el ensayo, el piloto (1 factura) y varias. Para varias, primero revise
el piloto en Horus.

Necesita el agente de bots abierto (`tools\AGENTE_BOTS.cmd`) o la llave
`AGENTE_LOTES_TOKEN` en el PC, que es la misma del motor.

### Desde la ventana de «Marcar radicada» (27-11-2026, G-63)

En la Bandeja, la ventana de «Marcar radicada» de una glosa de FOMAG trae el
robot: se escribe el GI y se oprime **«🤖 Radicar en Horus»** (o **«🧪 Ensayo sin
guardar»**). El robot corre solo con esa glosa, aunque haya otras en el libro, y
la ventana dice cómo va. Cuando Horus confirma, la glosa queda radicada con el GI
y la carpeta del GI lleva el pantallazo de Horus y el PDF que subió el robot.
Necesita lo mismo: el agente de bots abierto en el PC (sesión normal, sin
administrador) y una persona para el captcha.

## 5. Si algo sale mal

| Lo que dice el motor | Qué pasó | Qué se hace |
|---|---|---|
| «La radica una persona: … no está en PENDIENTES» | La factura ya se contestó, o está en RATIFICADAS. | Mirarla en Horus. |
| «… no está entre los del motor» / «… que Horus no muestra» | Los renglones de Horus y los del motor no cuadran. | Revisar la factura en el motor. |
| «… no tiene respuesta en el motor» | A un concepto le falta el escrito. | Analizarlo en el motor. |
| «… el motor no tiene su código de respuesta» | Ni la respuesta guardada, ni los textos fijos, ni el cuadro del escrito dicen el código RE. Desde el 27-11-2026 el robot lo lee también del cuadro del escrito. | Volver a analizar el concepto. |
| «Su estado es BORRADOR, y solo se radica lo que está RESPONDIDA» | La glosa no se ha marcado respondida. | En la ventana de «Marcar radicada», «✔ Marcar respondida» (el ensayo no lo necesita). |
| «El escrito tiene N letras y Horus recibe M» | El escrito no cabe en el cuadro de Horus. | Acortarlo con «✍ Corregir a mano». |
| «Horus pidió "No soy un robot" y nadie lo marcó» | Faltó la persona del captcha. | En la ventana de «Marcar radicada», otra vez «🤖 Radicar en Horus», y marcar la casilla. |
| «El renglón … tiene el código y el valor de N del motor, pero ninguno es su servicio» | El motor tiene varios conceptos que cuadran por código y valor, y ninguno es ese servicio. | Revisar los conceptos en el motor. El robot no adivina. |
| «No se envió nada: …» | Falló antes del primer ✓. | Se puede volver a mandar. |
| «Se envió y no se pudo confirmar: …» (en la ventana, «⚠️ No se sabe si quedó») | El robot oprimió el ✓ y Horus no confirmó. Desde el 27-11-2026 el motivo trae lo que decía Horus y la ruta del pantallazo (`FOMAG_<factura>_fallo_….png`). La consola dice cómo quedó el renglón: el código, y si el ✓ y «Archivo» se apagaron. | Mirar la factura en Horus y resolverla en «Radicar respuestas» → «Mire el portal»: «Sí quedó» o «No quedó». Nunca se reintenta sola. |
| «No vi que Horus recibiera el PDF del renglón («Adjunto cargado con éxito!»), y no se oprimió GUARDAR RESPUESTA» | Horus no dijo nada del PDF. Hasta el 16-12-2026 el robot seguía; desde el 17-12-2026 la respuesta no sale sin ese aviso. La consola dice lo que muestra la casilla «Archivo», y el motivo trae el pantallazo. | Mirar la factura en Horus y resolverla en «Radicar respuestas». |
| «Horus no recibió el PDF del renglón …, que ya venía guardado de una corrida anterior, y no se oprimió GUARDAR RESPUESTA» | Horus contestó «Aun no existe una respuesta!» al PDF de un renglón guardado en otra corrida (así pasó con la HUS0000585876 el 17-12-2026). El robot no reinicia el renglón ni manda la respuesta sin su PDF. | Mirar la factura en Horus. |
| «Horus no recibió el PDF del renglón después del ✓, y no se oprimió GUARDAR RESPUESTA» | El renglón quedó guardado, pero Horus dijo que no al PDF. La respuesta no salió. | Mirar Horus y resolverla en «Radicar respuestas». |
| «El renglón ya está guardado en Horus: en vez del ✓ está «Reiniciar glosa»» | El robot llegó a un renglón ya guardado. No lo toca: oprimir «Reiniciar glosa» borraría la respuesta. | Mirar la factura en Horus. |
| En la consola: «el renglón … ya está guardado en Horus con la respuesta del motor: sigo con el PDF» | Una corrida anterior guardó el renglón y no alcanzó a subir el PDF (así quedó la HUS0000585876 el 16-12-2026). | Nada: el robot sube el PDF y oprime GUARDAR RESPUESTA. |
| En la consola: «no pude leer el código de «Cod. rta1» del renglón … Lo guardado es el escrito del motor, con su plata, y el escrito dice CÓDIGO RESPUESTA: RE9901» | La casilla del código no dejó leerlo, pero todo lo demás es lo del motor. | Nada: el robot sigue. Si se quiere, mirar en Horus que el renglón diga RE9901. |
| «El renglón … ya está guardado en Horus con otra respuesta (…). El robot no escribe encima ni lo reinicia» | Lo guardado en Horus no es lo del motor: otro código, otra plata u otro escrito. Entre paréntesis dice qué no coincide. | Mirar la factura en Horus. |
| «Horus ya tiene N renglón(es) contestado(s) con otra respuesta» | Horus muestra el renglón contestado con un código distinto del que tiene el motor. | Mirar la factura en Horus. |
| «Horus dijo que guardó el renglón, pero el ✓ no pasó a «Reiniciar glosa» en 30 segundos» | Horus se quedó guardando. No se subió el PDF ni se oprimió GUARDAR RESPUESTA. | Mirar Horus y resolverla en «Radicar respuestas»: «Sí quedó» o «No quedó». |
| «Oprimí GUARDAR RESPUESTA y el formulario se cerró, pero Horus no dijo «Respuesta guardada con éxito.»» / «… y el formulario no se cerró» | Horus no confirmó la respuesta. | Mirar la factura en Horus y resolverla en «Radicar respuestas». |
| «Oprimí GUARDAR RESPUESTA y Horus dijo «Respuesta guardada con éxito.», pero la factura … sigue en PENDIENTES» | Horus dijo que la guardó, pero no la sacó de PENDIENTES. | Mirar la factura en Horus y resolverla en «Radicar respuestas». |
| «Sí quedó» en una dudosa que radicó una persona | Desde el 27-11-2026 la glosa dice «lo verificó …», no «Radicada por el robot». Si ya se había marcado radicada con su GI, no se repite la carpeta. | Nada: queda como fue. |

## 6. Si Horus cambia: la grabadora

El 27-11-2026 el robot no sabía en qué orden quería Horus el PDF. Yesid la radicó él con
la grabadora de Playwright abierta («que mire como lo hago yo paso a paso para que se le
quede grabado como seria»), y con eso se arregló el robot. Cuando un portal cambie y el
robot no pueda, se hace igual. En PowerShell normal, sin administrador, sin ningún robot
corriendo:

```powershell
cd C:\motor-glosas\repo
New-Item -ItemType Directory -Force "D:\USUARIO CARTERA\Documents\SIIFA\FOMAG" | Out-Null
py -m playwright codegen --target python --user-data-dir "$env:USERPROFILE\.fomag_horus_profile" -o "D:\USUARIO CARTERA\Documents\SIIFA\FOMAG\grabacion_horus.py" https://horus2.horus-health.com/cuentasMedicas/auditoria
```

- Se abre Horus con la sesión del robot y la ventana «Playwright Inspector», que anota
  cada clic y cada texto.
- Se hace la respuesta como siempre, y se le toma pantallazo a cada aviso de Horus.
- Al cerrar Horus, la grabación queda en el archivo de `-o`.
- **Si tocó escribir la clave, el archivo la trae** en un renglón `.fill("…")`. Se borra
  ese renglón antes de mandarlo, y después se borra el archivo. El 27-11 la clave llegó
  al chat así.

## 7. Lo que todavía no hace (P-261)

- **La carpeta del GI** (G-58) cuando radica el robot desde «Radicar respuestas».
  Desde la ventana de «Marcar radicada» ya la arma (G-63).
- **Más de 50 renglones** (la segunda hoja del formulario): la deja para una persona.
- **La ratificada** (pestaña RATIFICADAS): la sigue haciendo
  `responder_glosas_fomag.py`, con su texto fijo.

Arquitectura: `docs/ARQUITECTURA_V3_PILAR1_RPA.md`, §12.
