### Resoluciones del hospital en la ficha de la glosa (03-11)

Fase 4 del plan de mejora del 03-11. Yesid: «en la parte donde dice soporte que
necesita la glosa se deberian colocar esos soportes que te digo que estan en la
ruta y hablan de que no es necesario enviar la hoja de compra de estos
materiales y en su defecto colocar tambien el pdf con los valores de estos
materiales de osteosintesis». Pasó el listado de la carpeta de resoluciones
del servidor de cartera: 515 archivos. Las rutas viejas de 2018-2019 pasan las
260 letras de Windows y no se listaron.

**Lo que quedó:**
- En «Los soportes que necesita esta glosa» aparece **«Resoluciones del
  hospital para adjuntar»**, con Ver y Bajar.
- Por ahora salen las dos resoluciones de material de osteosíntesis:
  - **Res. 100 de 2026:** la resolución, el Anexo 09 con los precios y el
    correo de notificación a las entidades;
  - **Res. 194 de 2025:** la resolución, el manual tarifario MAOS y el correo
    guardado en su carpeta.
- Salen cuando la glosa tiene material de osteosíntesis (código FMO). Va
  primero la que rige hoy. Si la factura se radicó antes del 07-03-2026, solo
  sale la 194.
- Cada resolución dice su vigencia («para servicios desde el 07/03/2026»).
  Las fechas salen del mismo lugar de donde el motor saca los precios
  (`maos`), no se escribieron dos veces.
- Los archivos se abren con los mismos candados de las respuestas enviadas:
  - la ruta no viene de la pantalla;
  - solo se abre lo del catálogo y si es de esa glosa;
  - queda en la auditoría (`VER_RESOLUCION_HUS`);
  - se abre con la forma larga de la ruta, porque la del Anexo 09 dentro de
    `\\Prime` pasa de 260 letras.
- Si un archivo no está en la carpeta, la ficha lo dice.
- La ruta quedó anotada en G-10 de las decisiones.

#### PENDIENTE

- **Lo que dicen las resoluciones no se ha leído.** Para que el escrito cite
  que el hospital no está obligado a enviar la factura de compra, primero hay
  que leer el texto. Yesid tiene que subir:
  - la Res. 100 de 2026 y su CORREO.pdf;
  - la Res. 288 de 2025 (insumos y medicamentos, posible acto de Costos de
    los FMQ, P-24);
  - la Res. 283 de 2026 (tarifas de agosto, P-24).
- **Insumos FMQ:** la Res. 288 de 2025 entra al catálogo cuando se sepa desde
  cuándo rige.
- **Probarlo en el PC:** confirmar que la cuenta del motor llega a la carpeta
  de resoluciones (Ver en la ficha de una glosa con FMO).

#### LO QUE SIGUE

- Leer las resoluciones que suba Yesid. Con lo que digan, el escrito de
  factura de compra puede citarlas y el corchete del acto de Costos puede
  llenarse solo.

#### CHANGELOG

- `app/services/resoluciones_hus.py` (nuevo): `CATALOGO`, `raiz`,
  `normas_para`, `ruta_del_archivo` y `para_la_ficha`.
- `app/services/bandeja_glosas.py`: `normas_del_hospital`; `soportes_de_la_glosa`
  la agrega.
- `app/api/routers/bandeja_glosas.py`: `NormaOut`, `NormaArchivoOut`,
  `SoportesOut.normas_del_hospital` y `GET /bandeja-glosas/{id}/norma`.
- `static/v2/v2-bandeja.js`: `pintarNormas`, `urlNorma`, `verEnVisor` (el visor
  de los soportes, para cualquier archivo). `static/v2/v2.css`: sus estilos.
- Pruebas: `tests/test_services/test_resoluciones_hus.py` (10) y 2 en
  `tests/test_api/test_bandeja_de_glosas.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-10, la carpeta de resoluciones.
