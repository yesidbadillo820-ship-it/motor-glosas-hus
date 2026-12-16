### COOSALUD v9: la sede en la lista nueva de Cargar paquete (15-12)

**15-12-2026.** El robot de radicación de COOSALUD dejó de radicar a las 12:57.
Yesid corría las 16 facturas de LORENA (`E:\LORENA\ENV-240996-OK`, copiadas a
`D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 15-12-2026\COOSALUD\LORENA\ENV-240996`).
El piloto HUS594401 se radicó bien a las 12:55 (RAD-479433). Las tres siguientes,
HUS594408, HUS594432 y HUS594982, fallaron en 2 o 3 segundos con «no veo la sede
680010079201 en Cargar paquete». Ninguna de las tres se envió: el robot para antes de
escoger los archivos.

La causa la mostraron sus fotos. El portal puso en «Sede (código de habilitación)»
una lista con dos sedes, la 680010079201 (HOSPITAL UNIVERSITARIO DE SANTANDER) y la
680010079203 (Unidad Ambulatoria de Rehabilitación), y no deja ninguna escogida. Hasta
ese momento salía escogida sola la única sede que había, y el robot solo comprobaba que
estuviera. Yesid: «COLOCARON AHORA UNA NUEVA OPCION ENTONCES MODIFICAR EL BOT PARA QUE
SELECCIONE LA QUE DEBE Y RADIQUE».

Lo que hace ahora el robot (v9):
- abre la lista, escoge la sede de la factura y lo comprueba en el panel «Envío»;
- la sede de cada factura es la de su RIPS: el `codPrestador` de los servicios, que es
  el código de habilitación de la sede. Si el RIPS no lo trae, va a la 680010079201,
  como todo lo que se radicó hasta el 15-12;
- espera hasta 30 segundos a que la página pinte la lista. Antes miraba una sola vez, al
  instante;
- antes de oprimir «Enviar paquete» vuelve a mirar la sede. Si quedó otra, no envía;
- no adivina. La factura cuyo RIPS trae servicios de las dos sedes, o de una sede que la
  lista no ofrece, queda en REVISAR con su «Qué hacer». Los dos informes, el de errores
  y el de REVISAR, ya entienden esos mensajes;
- si el envío lleva varias facturas (opción 4, por ENV) y son de sedes distintas, las
  manda de a una.

Se probó contra la réplica del portal, que ahora tiene la lista igual a la de las
fotos: pinta la lista 1,5 segundos tarde, y trae el botón «i» de ayuda al lado. También
se probó la lista hecha con `<select>`, la factura de la sede 680010079203 y la lista
que no trae la sede pedida (en ese caso no se manda nada).

Además salió otra cosa: el PC de cartera **no se actualiza solo desde antes del
14-12**. En `C:\motor-glosas\repo` no estaba `tools\informe_errores_coosalud.py`, que
llegó con la v8 ese día. O sea, el robot que corre allá es la v7. Se le pidió a Yesid
el final de `C:\motor-glosas\repo\data\autodeploy.log` para ver por qué, y correr
`autodeploy_motor_local.cmd YA` sin bots corriendo.

#### PENDIENTE
- Que Yesid confirme que la sede se escoja con el RIPS (CO-44, lo propuso Claude). Lo
  normal es que todas las del HUS digan 680010079201 y salgan igual que siempre.
- Comprobar con el piloto real de la v9 que la lista del portal se abre y se escoge como
  en la réplica. Es un caso real: si no se abre, el robot deja la foto `..._sin_sede.png`
  en `CAPTURAS`, y con ella se ajusta.
- El PC no se actualiza solo (no tenía la v8): leer las últimas líneas de
  `C:\motor-glosas\repo\data\autodeploy.log`.
- Las tres que fallaron (HUS594408, HUS594432 y HUS594982) y las 12 que seguían de
  LORENA ENV-240996: radicarlas con la v9.

#### LO QUE SIGUE
- Fusionar el PR con la verificación en VERDE. En el PC, sin bots corriendo y en una
  sesión normal: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`. Después,
  el mismo comando de LORENA:
  `py -3 tools\radicar_coosalud_portal.py --modo todo --carpeta "D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 15-12-2026\COOSALUD\LORENA\ENV-240996"`.

#### CHANGELOG
- `tools/radicar_coosalud_portal.py` (v9):
  - `SEDES_PORTAL`, `ESPERA_SEDE_S`, `RE_COD_SEDE` y `RE_SEDE_ELEGIDA`, que lee el panel
    Envío;
  - `Factura.sede`, `sedes_del_rips()` y `sede_del_rips()`. Se llaman desde
    `revisar_contenido()`, en la rama del RIPS;
  - `_asegurar_sede(sede)` lo intenta hasta 30 s, con `_elegir_sede()`: primero un
    `<select>`; si no, la lista que se abre con un clic, con `_abridores_sede()`,
    `_renglones_visibles()` y `_cerrar_lista()`;
  - `enviar()` no envía si el panel muestra otra sede;
  - `procesar_paquete()` manda de a una las facturas de sedes distintas.
- `tools/informe_errores_coosalud.py`: tres reglas nuevas, para el RIPS de dos sedes, el
  RIPS de una sede que el portal no ofrece y la sede que cambió antes de enviar.
- `tools/lista_revisar_coosalud.py`: dos «Qué hacer» nuevos.
- `tests/test_tools/replica_portal_coosalud.py`: `sede_ui` («texto», «lista» o
  «select»), `sede_tarde_ms` y `sedes`. El envío guarda la sede escogida.
- `tests/test_tools/test_radicar_coosalud_portal.py`: `TestSedeDelRips` y
  `TestV9LaListaDeSedes`, tres corridas contra la réplica.
- `tools/LEEME_radicar_coosalud.txt` y CO-44 en `docs/DECISIONES_DEL_AUDITOR.md`.
