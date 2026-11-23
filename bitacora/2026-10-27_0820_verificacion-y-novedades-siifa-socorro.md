### Verificación del cargue y novedades de SIIFA — Socorro (27-10, OpenCode)

*(Rescatada el 23-11-2026: estaba sin subir en la copia `D:\motor-glosas\opencode`. El texto
es el de OpenCode, sin cambios. Las 303 glosas de Sanitas que deja pendientes se cargaron el
03-11: `bitacora/2026-11-03_1129_siifa-socorro-cargue-03-11.md`.)*

**Qué se hizo.**

1. **Verificación del cargue del 23 de octubre.** Se le preguntó a SIIFA, factura por factura,
   por las 661 glosas de `CARGAR_SOCORRO_23OCT.xlsx` (223 facturas). Resultado: **661 REGISTRADA,
   0 con diferencias, 0 sin respuesta, 0 que no aparezcan**. El código y la fecha (23-10-2026)
   coinciden en las 661. Valor respondido: **$37.593.626**.
   - Hoja de verificación: `D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\verificacion_socorro_26oct.xlsx`.
   - Constancias: `...\SOCORRO\EVIDENCIAS_26OCT\`, 223 PDF, una por factura.
   - No se sobrescribió la verificación del 23 de octubre.

2. **La bajada completa del informe no es viable hoy.** La consulta completa se cortó a los
   2.250 registros y el bot pasó solo a bajar mes por mes, a **26 segundos por página**
   (1.442 páginas: más de 10 horas). Se detuvo. El portal devuelve «The read operation timed out»
   a ratos, igual que el 22 de octubre.

3. **Novedades por fecha: sí sirve y es rápido.** El filtro por fecha de creación del portal
   responde bien. Se bajaron dos cortes:
   - creados del 22 al 26 de octubre: **17 glosas**, 5 facturas, **$1.280.725**;
   - creados del 26 al 27 de octubre: **108 glosas**, 39 facturas, **$3.221.299**;
   - sin repetidas entre los dos: **125 glosas**, todas de **SANITAS** (NIT 800251440),
     todas GLOSA (ninguna devolución), **todas sin respuesta del HUS**.
   - Archivos: `...\SOCORRO\informe_NUEVOS_22A26OCT.xlsx` y `...\SOCORRO\informe_NUEVOS_26A27OCT.xlsx`.

   A las 08:22 del 27-10, la misma consulta (creados del 22 al 31 de octubre) ya traía
   **303 glosas** de Sanitas, 107 facturas y **$7.190.224**: Sanitas siguió subiendo
   durante la mañana. Se dejó el listado de revisión
   `...\SOCORRO\PENDIENTES_PARA_CARGUE_SOCORRO_27OCT.xlsx`, armado con
   `D:\USUARIO CARTERA\Documents\SIIFA\armar_pendientes_cargue.py`
   (hojas PENDIENTES, RESUMEN y LEEME; sin texto de respuesta, porque la clínica
   todavía no lo tiene).

4. **Un dato que no cuadra, dicho como es.** El portal pasó de **71.931** seguimientos el 21 de
   octubre a **72.088** el 26. Son **157** más, y solo **125** quedan explicadas por los cortes por
   fecha. Las otras 32 no se pueden ubicar sin la bajada completa. No se afirma una causa.

**Decisión del auditor (27-10-2026).** Yesid escogió el chequeo **por fecha** en vez de la bajada
completa. Su frase: «entonces por fecha». Se deja así: cada mañana se baja lo creado desde la
fecha del último chequeo, y para eso se usa
`py tools\siifa_reporte_seguimientos.py --ips SOCORRO --desde AAAA-MM-DD --salida ...`.

#### PENDIENTE

- Responder las **303 glosas nuevas de Sanitas** ($7.190.224), que están todas sin respuesta.
- No se ha armado el archivo de respuestas de esas 303: falta el texto de respuesta, que
  todavía no tiene la clínica.
- Del corte del 23 de octubre quedaron **264 pendientes** (`PENDIENTES_23OCT.xlsx`: 222 con
  formulación del 09-11, 31 de SURA y otras). No entran en el listado de las 303 y siguen
  esperando decisión del auditor.
- La bajada completa del histórico de Socorro queda sin hacer. Si algún día se necesita, se corre
  de noche y sin otros bots, aceptando que puede durar horas y que no se reanuda si se corta.

#### LO QUE SIGUE

- Armar `CARGAR_SOCORRO_<fecha>.xlsx` con las 125 glosas de Sanitas, en el mismo formato de
  11 columnas del cargue del 23 de octubre, para revisión del auditor antes de subir.
- Correr el chequeo por fecha cada mañana y anotar el corte en esta bitácora.

#### CHANGELOG

Sin cambios de código.
