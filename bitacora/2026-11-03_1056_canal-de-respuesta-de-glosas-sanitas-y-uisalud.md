### Por dónde se contestan las glosas de SANITAS y de UISALUD (03-11)

**Lo que preguntó Yesid** (urgente, la primera vence el mismo 03-11): por qué
plataforma o a qué correo, y en qué formato, se contestan las glosas de dos
entidades del HUS. Gestor: Yesid Pérez.

| Factura | Entidad | Radicado | Valor | Notificada | Vence |
|---|---|---|---|---|---|
| HUS0000552338 | U220201 SANITAS EPS subsidiado | 196601 | $155.100 | 22-10 | 03-11 |
| HUS0000554623 | U220201 SANITAS EPS subsidiado | 196671 | $295.800 | 23-10 | 04-11 |
| HUS0000550157 | C240101 UISALUD (UIS) | 196675 | $207.300 | 23-10 | 04-11 |

**Lo que ya dice el repositorio (sin haber visto todavía las unidades de red):**

- **SANITAS, en la ficha de entidades del hospital**
  (`tools/suite_cartera_hus/config/entidades.json`, que salió de
  `RADICAR_FACTURAS_ENTIDADES.xlsx`, actualizada el 10-07-2026):
  - glosas: **CORREO**, a `glosas@colsanitas.com` y
    `glosascuentasmedicas@colsanitas.com`. La observación dice: «al responder
    la glosa ante la entidad, tener en cuenta el archivo de notificacion de la
    glosa»;
  - devoluciones: plataforma PRED WEB,
    `https://predweb.iq-online.net.co/ATF_Site/`. Es para devoluciones, no
    para glosas;
  - la ficha de SUMIMEDICAL dice «ENVIAR EN EL FORMATO DE NOTIFICACION (COMO
    SANITAS Y COMPENSAR)». Que la respuesta de SANITAS vaya en su mismo
    formato de notificación es lo que se deduce de ahí; **no está
    comprobado**.
- **SANITAS en SIIFA, en el HUS:** sí registra glosas del HUS ahí. En lo
  pendiente de SIIFA del HUS del 28-09 había 23 de SANITAS (`BITACORA.md`,
  «HUS, 28-09»), y en el del 28-10 la HUS524626
  (`bitacora/2026-10-28_1525_…`). Las dos veces se armaron para cargar con la
  respuesta que el hospital dio en Dinámica: el código, el texto y la fecha.
  Lo de Socorro con RE9901 fue otra IPS.
- **UISALUD:** en la ficha se llama solo «UIS», sin NIT, en estado
  «POR_ARMAR». Tiene radicación por correo (`sisalud@uis.edu.co`,
  `laudiari@uis.edu.co`; contacto Sonia Stella Serrano, (607) 6344000 ext.
  2282) y devoluciones por correo (`salud@uis.edu.co`,
  `facturacion.uisalud@uis.edu.co`). **El canal de glosas está vacío.** No
  hay nada más de UISALUD en el repositorio ni en las ramas de OpenCode.

**Lo que se le entregó:** dos comandos de PowerShell, sesión normal, de solo
lectura.
1. El bot de SIIFA con `--factura … --ver-campos` para las tres facturas.
   Dice si cada una está registrada en SIIFA, sin guardar ni subir nada.
2. Un buscador que se escribe en `D:\USUARIO CARTERA\Documents` y deja el
   informe `BUSQUEDA_CANAL_GLOSAS_03112026.txt`. Busca en:
   - las notificaciones 2026 de Z:, por factura y por radicado, más los
     correos dentro de los .msg;
   - las respuestas ya enviadas de 2025 y 2026 (GI-GR-DEV), en las carpetas
     de SANITAS y UIS, con el papel que prueba el envío y las tres facturas;
   - los nombres de carpeta de Y: y de las otras unidades de \\Prime, hasta 3
     niveles;
   - la ficha `RADICAR_FACTURAS_ENTIDADES.xlsx`.

   Se probó con carpetas de ensayo; con las de verdad, todavía no.

#### PENDIENTE
- Que Yesid corra los dos comandos y pegue la salida. Con eso se confirma:
  - si las tres facturas están en SIIFA;
  - el correo o la plataforma con su prueba (la ruta);
  - un ejemplo de respuesta anterior a cada entidad.
- UISALUD: si no aparece nada en Z: ni en Y:, preguntarle a la entidad por
  el correo de radicación que ya está en la ficha, antes de que venza (04-11).
- Cuando él confirme el canal, anotarlo en `docs/DECISIONES_DEL_AUDITOR.md`
  (sección 5.5) y completar la ficha de «UIS» en `entidades.json`.

#### LO QUE SIGUE
- Con la salida de los comandos, la respuesta de las tres glosas por el canal
  que salga, empezando por la HUS0000552338, que vence el 03-11.
