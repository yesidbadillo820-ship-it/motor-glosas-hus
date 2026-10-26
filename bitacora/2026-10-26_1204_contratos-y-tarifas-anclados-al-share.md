### Contratos y tarifas: una sola pantalla, anclada a las carpetas del share (26-10)

**Lo que pidió Yesid.** Unir las pantallas «Contratos» y «Tarifas» y que tomen la información de las carpetas oficiales de coordinación: «ASI EVITAMOS TENER ESAS DOS OPCIONES POR SEPARADO… Y EL MOTOR TENDRIA LOS ARGUMENTOS VALIDOS Y REALES DE TODO». Pidió cambiar `Z:` por `\\Prime\servidor_cartera_glosas`, para que sirva en todos los PC. Sus decisiones quedaron en `docs/DECISIONES_DEL_AUDITOR.md`, **MG-13**:
- manda el share;
- el motor propone y el coordinador confirma;
- la IA va después;
- la primera fase es «Gratis, sin IA.».

**Pieza 1: el motor lee las carpetas y propone.**
- Recorre `\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\7. CONTRATOS Y MINUTAS`, una carpeta por EPS, incluida `CONTRATOS VIGENCIA ANTERIOR`.
- **Solo lee los nombres, los tamaños y las fechas: no abre ningún archivo.** No entra a «17. SOPORTES TRAMITE INICIAL», porque puede traer datos de pacientes.
- A cada archivo le pone su tipo por el nombre: contrato, otrosí, tarifario, anexo tarifario, acta, carta de intención, propuesta, malla, correo, imagen o comprimido.
- Por EPS, propone el contrato vigente, sus otrosíes y su tarifario. Para escoger usa los números de contrato de la malla del motor. Si la malla no tiene números para esa EPS, propone lo más nuevo.
- Guarda la lectura 10 minutos, para no recorrer el share en cada clic. El botón «Volver a leer el share» la repite cuando se quiera.
- Se probó con el inventario real de 1.545 archivos que mandó Yesid. Acierta en estas:
  - COOSALUD (contrato 68001C00060340-24);
  - SALUD MÍA, contributivo y subsidiado;
  - PPL (contrato IPS-001B-2022 y 6 otrosíes);
  - Dispensario (contrato 440);
  - FAMISANAR 2026;
  - COMPENSAR (CSS009-2024);
  - Policía oncología.

**Pieza 2: una sola pantalla, y el coordinador confirma.**
- En el menú queda un solo botón: **«Contratos y tarifas»**. Los enlaces viejos a «Tarifas» llevan a la misma pantalla.
- Arriba está la tarjeta **«Contratos y tarifas del share»**: cada EPS con lo propuesto y un botón **Confirmar**. Lo ya confirmado dice quién lo confirmó y tiene un botón **Quitar**. Si falta, la EPS dice «⚠ sin contrato confirmado».
- **Solo coordinación o administración confirman y quitan.** Cada confirmación queda en la auditoría del motor, con usuario y hora. El auditor ve la tarjeta, pero en vez de los botones dice «lo confirma coordinación». Aunque alguien llame al motor directamente, el motor igual se lo niega.
- Solo se puede confirmar un archivo que esté de verdad en esa carpeta del share:
  - el tarifario tiene que ser Excel;
  - el contrato o el otrosí tiene que ser PDF, Word o TIFF.
- Abajo sigue **«Tarifas: carga manual»**, para lo que todavía no está en el share.
- **Ojo: confirmar todavía no cambia ningún dictamen.** Por ahora solo queda anotado cuál es el documento bueno. El tarifario confirmado se empieza a usar en la pieza 3.

**Revisión en el navegador** (motor de prueba con el árbol del inventario real):
- La tarjeta mostró «17 EPS en el share · 17 sin contrato confirmado».
- Al confirmar COOSALUD con el botón bajó a 16.
- La página no dio ningún error.
- La captura destapó un defecto que las pruebas no veían: la carga manual quedaba por fuera del área que se desplaza, y eso aplastaba la tarjeta del share a 42 píxeles de alto. Se arregló, y una prueba nueva lo cuida.

**Cosas que no cuadran en las carpetas** (se le dijeron a Yesid en el chat; no se tocó nada del share):
- El contrato 2026 de Policía solo está dentro de un `.zip`. El motor no abre comprimidos, así que no lo puede proponer.
- La malla más nueva está guardada en la carpeta de SEGUROS MUNDIAL.
- La malla del 28-07 que usa el motor no aparece en las carpetas.
- El «CONTRATO 319» está en PRECIMED y también en NUEVA EPS.
- Nuevas en la revisión de hoy:
  - En ASMET SALUD, lo más nuevo es de 2020, y es lo que el motor propone. La pantalla muestra el año para que coordinación decida.
  - En FAMISANAR hay dos archivos con el mismo nombre, «CONTRATO FIRMADO FAMISANAR 2026.pdf», uno en «ABRIL 2026» y otro en «AGOSTO 2026». La pantalla los distingue por la carpeta.

#### PENDIENTE
- **Probarlo en el PC con el share de verdad**, después de fusionar:
  - abrir «Contratos y tarifas» y que la tarjeta diga «N EPS en el share»;
  - si dice «El motor no alcanza la carpeta», revisar con qué cuenta corre el motor. Tiene que ser `cartera`: el 09-10 se comprobó que la cuenta `esehus\cpimiento` no ve `\\Prime`.
- **Pieza 3:** leer los Excel de tarifas «TARIFAS ESE HUS 2025- <EPS>.xlsx» y las resoluciones del HUS (054, 124 y 283, y RESOLUCIONES CONSOLIDADAS). Así el tarifario que confirme coordinación se carga solo, y la pantalla avisa en qué difiere de lo cargado a mano. **Falta que Yesid suba las 4 muestras**; el comando para copiarlas ya se le dio en el chat.
- **La IA para las cláusulas**, solo sobre los contratos confirmados y después de la pieza 3. Antes se le da a Yesid la cuenta exacta de lo que cuesta.

#### LO QUE SIGUE
- Con las 4 muestras de Yesid: hacer la pieza 3, probada primero con esos archivos reales.
- En el PC: que coordinación confirme EPS por EPS. Primero las que más glosan por tarifa.

#### CHANGELOG
- `app/services/contratos_share.py` (nuevo): recorre el share y clasifica los documentos por nombre (`recorrer`, `recorrer_con_memoria`, `tipo_de_documento`). También propone, con los números de la malla (`numeros_de_la_malla`, `proponer`), y confirma o quita (`confirmar`, `quitar`, `confirmados_por_pagador`). La raíz se cambia con la variable `CONTRATOS_SHARE_ROOT`.
- `app/models/db.py`: tabla nueva `contratos_share_confirmados`, que se crea sola al arrancar.
- `app/api/routers/contratos.py`: tres rutas nuevas. Las dos que confirman y quitan quedan en la auditoría.
  - `GET /contratos/share`, para auditor o más;
  - `POST /contratos/share/confirmar`, para coordinador o admin;
  - `DELETE /contratos/share/confirmados/{id}`, para coordinador o admin.
- `static/index.html`: un solo botón en el menú, con la tarjeta del share arriba. Tarifas (`#p-tarifas`) quedó dentro de `contratos-area`, que es la que se desplaza. `tab('tarifas')` lleva a contratos. Los botones mandan índices, nunca rutas, para que un nombre de archivo raro no rompa la pantalla. Solo se le muestran a `SUPER_ADMIN` y `COORDINADOR` (`_sharePuedeConfirmar`).
- Pruebas:
  - `tests/test_services/test_contratos_share.py`;
  - `tests/test_frontend/test_contratos_y_tarifas_una_pantalla.py`, que comprueba que tarifas cuelgue del área que se desplaza y que el auditor no reciba botones.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-13.
