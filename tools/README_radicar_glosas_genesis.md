# Robot de PROTEGER EPS (portal GENESIS) desde el motor

`tools/radicar_glosas_genesis.py` radica en GENESIS, el portal de PROTEGER EPS (antes
CAJACOPI, NIT 901543211), la respuesta de una glosa que ya está lista en el motor. Se
lanza desde la ventana de **«Marcar radicada»** de la Bandeja, como el de Horus (FOMAG),
el del SIMED y el de SIE (DUSAKAWI).

El robot de consola (`tools/responder_glosas_genesis.py --radicar`) ya había radicado la
NG-454-68001 el 25-11-2026. Pero había que darle a mano la NG, el CUV y el .json, y
preguntaba en la consola antes de guardar. Yesid, 09-12-2026 (G-73, P-263): «Se
construye, como el de Horus». Este robot usa las mismas piezas del portal que aquel (las
del reconocimiento del 24-11-2026 y el piloto del 25-11), y toma del motor lo demás.

## 1. La sesión de GENESIS la abre una persona

El robot no tiene la clave de GENESIS, y no la pide. Usa el Chrome en el que una persona
entró a GENESIS con su usuario:

1. En el PC del motor, doble clic en `tools\ABRIR_CHROME_GENESIS.cmd` (sesión normal, sin
   administrador). Abre un Chrome aparte, sin cerrar los demás.
2. En ese Chrome, entre a GENESIS con su usuario y deje la pestaña abierta.
3. En el motor, «Marcar radicada» de la glosa → **«🧪 Ensayo sin guardar»** o
   **«🤖 Radicar en GENESIS (PROTEGER)»**.

Si ese Chrome no está abierto, o la pestaña no está en GENESIS, el robot no hace nada: la
glosa queda en «La radica una persona» con el porqué. Al terminar no cierra el Chrome.

## 2. Lo que hace en cada factura

1. **Busca la NG.** El motor no guarda el número de la NG. En «Notificación Glosa», el
   robot borra lo que haya quedado escrito en «Buscar en la tabla», pide la lista entera
   (GENESIS la muestra por páginas) y abre el detalle de cada NG pendiente hasta encontrar
   la factura. No escoge:
   - si la factura no está en ninguna NG;
   - si sale en dos NG;
   - si sale dos veces en la misma NG (dos glosas de la factura).
2. **Arma lo que va a subir**, con lo que le da el motor:
   - el escrito: el de los renglones del motor. Si los conceptos traen escritos
     distintos, no sigue: GENESIS tiene una sola casilla de Observaciones por servicio. El
     «$» va como «PESOS» y el «%» como «POR CIENTO», porque el 25-11 la casilla borró el
     «$»; el PDF los lleva con su signo;
   - lo aceptado: la suma de los renglones. Si pasa de lo objetado, no sigue;
   - el CUV y el .json del RIPS: el motor los busca en la misma carpeta, primero en el
     servidor de radicación (el índice de soportes) y, si ahí no están, en el de
     facturación electrónica (net22). Qué es cada archivo lo dice su nombre:
     `ResultadosDoker_…`, `ResultadosMSPS_…` o `…_CUV.json` es el del validador, y
     `Rips_HUS….json` o `HUS….json` es el RIPS. Si hay dos, o no están, el motor no
     escoge y dice qué encontró. El CUV lo lee el robot del archivo del validador;
   - el .zip, con el PDF radicable que baja del motor.
3. Abre **«Ver Detalle»** de la NG y **«Gestionar»** de la factura.
4. Antes de escribir nada, mira que GENESIS traiga **un solo servicio** y que su
   **VALOR GLOSA sea lo objetado en el motor**. Si no, no sigue.
5. Llena **«Gestionar Glosa»**: el valor aceptado, las Observaciones, el CUV, el .zip y el
   .json, y espera el visto verde de cada archivo. Después lee lo que quedó escrito: si
   GENESIS lo cambió, no sigue.
6. Avisa al motor. Desde aquí, lo que falle deja la glosa **dudosa**.
7. Oprime **«Guardar»**. A «¿Desea actualizar su correo…?» le dice Cancelar, y a
   «¿Guardar gestion realizada?», Continuar (así quedó en el piloto del 25-11).
8. Refresca la lista. Si la NG ya no está pendiente, quedó: la glosa queda radicada con
   el GI y su carpeta, y el comprobante es la foto de «_guardado». Si la NG sigue
   pendiente, la glosa queda dudosa, y se resuelve en la misma ventana con
   **«✔ Sí quedó»** o **«✖ No quedó»**.

Si algo falla antes de guardar, el robot toma la foto y **vuelve a cargar la página**:
el formulario no queda lleno en el Chrome de la persona, donde alguien podría oprimir
«Guardar» sin querer.

## 3. Lo que todavía no hace

- **Glosas de varios servicios en GENESIS.** La v1 llena la casilla de un solo servicio,
  como el robot de consola. Las demás quedan para una persona.
- **Escritos distintos por concepto.** Van a una persona: no se escoge un escrito.
- **La de PROTEGER cuyo nombre no dice PROTEGER.** El robot toma las glosas por el nombre
  de la entidad. Una que en el motor se llame, por ejemplo, «CAJACOPI EPS S.A.S.» se
  contesta en GENESIS, pero a mano: la ventana lo dice. «CAJACOPI» solo no se toma,
  porque también se llama así la caja de compensación.
- **Pedir toda la lista** se probó con una copia de GENESIS, no con el portal. El robot
  le pide a la página que muestre las NG en una sola página, y eso solo cambia la vista.
  Si GENESIS no lo deja, el robot mira la página que se ve. Si la factura no está ahí y
  GENESIS dice que hay más NG, lo dice. El ensayo en el PC dirá si funciona.

## 4. Primero el ensayo, después el piloto

Desde la ventana de «Marcar radicada»: **«🧪 Ensayo sin guardar»** y, después,
**«🤖 Radicar en GENESIS (PROTEGER)»**. El agente de bots tiene que estar abierto en el PC
(`tools\AGENTE_BOTS.cmd`, sesión normal), y el Chrome de GENESIS también, con la sesión
abierta.

El ensayo también se puede correr desde la consola (PowerShell, sesión normal, sin
administrador). Necesita la llave del agente en `AGENTE_LOTES_TOKEN`, como el agente de
bots:

```powershell
cd C:\motor-glosas\repo
venv\Scripts\python.exe tools\radicar_glosas_genesis.py --ensayo --factura HUS0000574344
```

Las fotos quedan en `data\evidencias_radicacion` (o en `--evidencias`). El piloto de
verdad es de **una** factura, con la orden de Yesid. Después se mira en GENESIS que quedó
bien, antes de mandar más.
