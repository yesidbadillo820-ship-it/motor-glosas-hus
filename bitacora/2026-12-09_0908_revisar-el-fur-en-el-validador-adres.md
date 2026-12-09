### Revisar el FUR y el FUR de servicios en el Validador ADRES (09-12)

**Fecha:** 09-12-2026.

**Por qué.** Yesid no encontró la pantalla del prevalidador del ADRES, donde iba a
subir el Excel del piloto de la HUS593343. Claude propuso revisarlo en el motor, y él
dijo: «si hagalo porque no encontre esa pantalla de prevalidador» (AD-31).

**Lo que se hizo.**
- En la página «Validadores», pestaña «ADRES (FURIPS)», hay un cuadro nuevo: **Revisar
  el FUR y el FUR de servicios (Excel)**. Se escoge el FUR, el de servicios o los dos,
  y se oprime **Revisar**. En unos segundos dice «Sin reparos en lo que se pudo
  revisar», «Con avisos» o «Con errores». Cada hallazgo dice dónde está (la columna y
  las filas), qué pasa y cómo se arregla. No guarda nada.
- Lo que revisa:
  - la forma de los dos: la hoja, los títulos de la plantilla en su orden, renglones
    vacíos en medio;
  - el FUR: el NIT y la factura, las fechas (que sean fechas, que no sean del futuro,
    la póliza al derecho) y la hora;
  - el de servicios: cantidades, que cantidad por unitario dé el total, que lo
    reclamado no pase de lo facturado, el SOAT de la tabla oficial (AD-30), una sola
    factura;
  - entre los dos, la misma factura y el mismo NIT;
  - con el RIPS de net22, si el motor lo alcanza: que sume lo mismo y que los CUPS
    estén en él.
- Lo que no revisa, y lo dice en «No se revisó»: los valores permitidos de cada campo
  del FUR. El motor no tiene ese diccionario y no se inventa (P-312).
- Si al validador de los FURIPS en TXT le llega un Excel, ahora dice que se revisa en
  el cuadro nuevo (fue lo que le salió a Yesid en la pantalla).
- **Probado con las dos plantillas que subió Yesid el 07-12-2026:** «Sin reparos»,
  factura HUS593343, 20 servicios, $702.000, 0 errores y 0 avisos. El cruce con el
  RIPS no se pudo probar aquí: el contenedor no alcanza net22, y el cuadro lo dijo en
  «No se revisó».

#### PENDIENTE

- Probarlo en el PC con un caso real (mandamiento 12): el FUR y el FUR de servicios de
  la HUS593343. Ver si el cruce con el RIPS de net22 corre o dice por qué no.
- El diccionario oficial del FUR, para revisar los valores de cada campo (P-312, lo
  consigue Yesid).
- Sigue pendiente subir el Excel al prevalidador del ADRES, si aparece esa pantalla
  (`bitacora/2026-12-07_1101_plantillas-furips-a-json.md`).

#### LO QUE SIGUE

- Con lo que salga en el PC, se ajusta lo que no cuadre. Si el cruce con el RIPS dice
  que no alcanza el servidor, se mira la ruta de `config\facturacion_electronica_root.txt`
  y los permisos de la cuenta del motor.

#### CHANGELOG

- `app/services/prevalidador_fur.py` (nuevo): la revisión. Reglas de las dos
  plantillas, de las fechas, de las cuentas, del SOAT (`cups_soat_service`) y el cruce
  con el RIPS (`rips_localizador.localizar_en`, 13 meses atrás). Devuelve el veredicto,
  los hallazgos y las listas de lo revisado y lo no revisado.
- `app/models/schemas.py`: `HallazgoFurOut` y `RevisionFurOut`.
- `app/api/routers/validador_adres.py`: `POST /validador-adres/fur` (sesión de gestor o
  más; solo `.xlsx` de hasta 5 MB; un Excel que no abre da 400 con su porqué). En
  `/validar`, si lo descartado es un `.xlsx`, el aviso dice dónde se revisa.
- `app/services/validador_adres_service.py`: el mismo aviso cuando no hay FURIPS1.
- `static/v2/v2-validadores.js`: el cuadro, con su estado de carga, su error y el
  resultado que sigue al volver a la pestaña; la página no se recarga mientras revisa.
- Pruebas nuevas: `tests/test_services/test_prevalidador_fur.py` (23),
  `tests/test_api/test_prevalidador_fur_api.py` (7) y
  `tests/test_frontend/test_la_pantalla_revisa_el_fur.py` (5; una en un navegador de
  verdad, con el motor de prueba contestando). Se pusieron al día dos pruebas del
  navegador de «Validadores» (los cuadros de la pestaña y los campos del gestor).
- Documentos: la guía de uso (4.19 y la tabla de lo nuevo), `tools/adres/README.md`, y
  en `docs/DECISIONES_DEL_AUDITOR.md` AD-31 y P-312.
