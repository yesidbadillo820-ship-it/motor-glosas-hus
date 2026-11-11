### Los diez arreglos de «6 · Consultar»: Tarifas y normas, Contratos, Malla y Soportes (11-11)

**Lo que pidió Yesid el 11-11-2026:** «dale, arregle los diez y siga con Informes», con
la salida de los dos comandos del PC. Son los diez puntos de la evaluación de ese día
(`bitacora/2026-11-11_1106_prueba-y-error-de-consultar.md`), cada uno con el arreglo
que ahí se propuso. Va anotado como **PN-29**.

**Lo que mostraron sus dos comandos.**
- En la raíz de `\\Prime\radicacion_2026` hay tres carpetas que no son de los meses y
  que **las crea el motor**: `contratos` (24-08-2026), `soportes_mesa` (08-09-2026) y
  `recepcion` (03-11-2026). O sea que la cuenta con la que corre el motor **sí puede
  escribir** en el servidor de radicación. Era lo que no se sabía.
- No hay carpetas `FACTURA_HUS…`: nadie ha subido un ZIP de soportes por la pantalla.
- En «MALLAS DE CONTRATACION» el archivo más nuevo es del 06-03-2026. **En el servidor
  no hay una malla más nueva** que la del motor, que es del 28-07-2026.

**Los diez arreglos.**

1. **Lo que se sube por la pantalla ya no se guarda en el servidor del hospital.**
   - El ZIP de soportes va a la carpeta propia del motor. En el PC es
     `C:\motor-glosas\repo\data\soportes`.
   - El índice lee las dos carpetas: la del servidor y la del motor.
   - Lo subido aparece al buscar de una vez. Ya no hay que rehacer el índice.
   - El índice que el PC ya tiene guardado sigue sirviendo. No hay que volver a
     recorrer el servidor, que son horas.
2. **«Subir PDF del contrato» quedó apagado.** Mandaba el contrato completo a la IA sin
   dar antes la cuenta. MG-13 dice que eso va después. Las cláusulas que ya estaban
   cargadas se siguen viendo y usando.
3. **La malla dice de qué fecha es.**
   - Arriba: «Según la malla de Contratación del 28-07-2026 (hace 106 días)».
   - Los ocho contratos que vencieron después de esa fecha van aparte, con «confirme
     con Contratación si hubo prórroga». Los otros siete sí salen como vencidos.
   - Nuevo: «¿Qué contrato regía el día de la atención?». Se escoge el pagador y la
     fecha.
   - Las tarjetas ya no se llaman «Contratos vigentes». Son «Contratos cargados en el
     motor», y cada una dice lo que la malla sabe de ese pagador.
   - Las fechas van como en el resto de la página: 28-07-2026.
4. **El buscador de material de osteosíntesis.**
   - Tiene una columna con el juego al que pertenece el material.
   - Dice «Se muestran 20 de 24» y deja ver todos.
   - Pide la entidad antes de armar el párrafo. Solo dice «le fue comunicada por
     correo» si esa entidad recibió el correo del 10-03-2026. La pantalla dice cuál de
     los dos casos es.
   - Si el motor falla, lo dice. Antes decía «Sin resultados.».
5. **La biblioteca de normas busca en las normas que usa el escrito de una glosa.**
   - Son 151 normas y 51 artículos con su texto. La lista de 132 sin verificar se
     retiró (era P-119).
   - A «¿Cuál es el plazo para responder una glosa?» ahora contesta primero el
     artículo 57 de la Ley 1438, con su texto y para qué sirve.
   - Cada resultado dice si la norma rige. Si no, quién la derogó y desde cuándo.
   - Si se pregunta por una norma o un artículo que el motor no tiene, lo dice. No
     inventa.
   - El usuario de solo consulta ya puede buscar.
6. **El botón se llama «Tarifas y normas»,** con dos pestañas: «Liquidador de tarifas»
   y «Normas».
7. **Cada rol ve solo lo que puede usar.**
   - El gestor y el de solo consulta ven los datos del contrato, pero no los pueden
     cambiar ni guardar. Tampoco ven «Importar» ni «Archivar».
   - Al de solo consulta ya no le sale el aviso rojo al abrir «Contratos y tarifas».
     En Soportes busca y abre, y no ve «Volver a armar el índice» ni «Subir un .zip».
8. **«Soportes» ya no habla de cuando el motor estaba en la nube.**
   - Se busca por factura, por envío o por entidad.
   - Los soportes de una factura salen agrupados por envío, con el mes y la entidad.
   - Cada archivo tiene su botón «Abrir».
   - El ZIP dice en claro qué guardó, a cuáles les puso la factura en el nombre y
     cuáles no guardó y por qué.
9. **La dirección que contesta sin haber entrado** ya no dice la ruta del servidor ni
   cuántas facturas tiene el índice. Solo dice si está bien o con problemas.
10. **Los menores.**
    - La tabla de tarifas dice «Se muestran 500 de 22.002».
    - El CSV de tarifas no carga una fila con la vigencia al revés, y dice cuál fue.
    - Los avisos nombran la casilla de la pantalla. Ya no dicen «nit_eps», «fecha ISO
      YYYY-MM-DD», «BadZipFile», «soft-delete», «Error 500» ni «Revise «pct»».
    - El saludo de Analizar ya no sale encima de estas pantallas, y lleva el punto de
      miles.
    - Los botones mal dibujados se arreglaron.

**Lo que salió al arreglar, que no estaba en la lista.**
- **Después de un reinicio del motor, lo subido ese día desaparecía del buscador** hasta
  la madrugada. Salió en la prueba en vivo. Se arregló: al arrancar, el motor mira su
  propia carpeta. El motor se reinicia varias veces al día por el autodespliegue.
- **Los campos del buscador de material iban uno debajo del otro,** con la fecha de
  lado a lado. Ahora van en un renglón.
- **Unas diez sentencias tienen el «ámbito» viejo** en las normas del motor. El 24-08 se les
  corrigió el título, la regla y a qué aplican, pero ese dato quedó como antes. La
  T-385 de 2023 dice «Defensa de prestadores frente a EPS» y es un caso de nacionalidad
  de una niña. La biblioteca ya no lo muestra. Lo usan también «las normas que más se
  citan» de Inicio y lo que se le entrega a la IA. **No se tocó:** cambia lo que recibe
  la IA y va en un cambio aparte (P-189).
- **De las 132 entradas de la lista retirada, 87 no están en las normas del escrito.**
  Son normas que nunca se verificaron y las tarjetas de los códigos de glosa y de
  respuesta. Ya no salen. Si hace falta alguna, se verifica y se carga (P-189).
- **A «plazo para formular una glosa» sale primero el artículo 23 del Decreto 4747 de
  2007,** que dice 30 días hábiles. Debajo de su texto, el motor avisa que el artículo
  57 de la Ley 1438 los bajó a 20 y prevalece. El 57 sale de segundo.

**Cómo se comprobó, y su límite.**
- **189 pruebas nuevas,** en cuatro archivos:
  - 31 de lo que se sube a mano, con carpetas de mentira que hacen de servidor;
  - 46 de la malla, el material, las tarifas y los datos del contrato;
  - 69 de la biblioteca de normas;
  - 43 de la pantalla, que ejecutan el propio código de la página.
- **Se quitó cada arreglo, uno por uno, y alguna prueba se puso roja:** 16 de 16.
- **En vivo, en la copia de prueba,** con los cuatro roles y datos ficticios: por las
  rutas del motor y en el navegador. Sin un solo error de la página.
- **Sin IA.** La copia no tiene claves: no se gastó nada.
- **Batería local (`bash scripts/verificar.sh`): VERDE.** Formato y errores en
  orden, el juego dorado completo (297) y 26.877 pruebas pasaron, 55 se
  saltaron y ninguna falló, en 13 minutos.
- **Lo que no se pudo probar aquí:**
  - con el servidor de verdad (`\\Prime`);
  - por el túnel;
  - con el índice real del PC, de 473.581 archivos.

**Para comprobarlo en el PC,** cuando el cambio esté fusionado y el autodespliegue lo
haya traído. Sesión normal, sin permisos de administrador:

1. Abrir **6 · Consultar → Soportes.** La tarjeta «Índice de soportes» debe decir «El
   motor lo alcanza» y, abajo, «Lo que se sube por esta pantalla se guarda en la
   carpeta del motor (C:\motor-glosas\repo\data\soportes), no en el servidor».
   Las cifras del índice deben ser las de siempre, sin rehacerlo.
2. **Piloto de un solo archivo:** subir un ZIP con un PDF de una factura y buscarla.
3. Volver a correr el primer comando. No debe salir ninguna carpeta nueva:

```
cd C:\motor-glosas\repo
Get-ChildItem "\\Prime\radicacion_2026" -Directory | Where-Object { $_.Name -notmatch 'SOPORTES RADICACION' } | Select-Object Name, LastWriteTime
```

#### PENDIENTE

- **Que Yesid confirme lo que propuso Claude en PN-29.** Los diez se hicieron como se
  propusieron en la evaluación.
- **P-188, punto 3:** pedirle a Contratación la malla nueva. En el servidor no está.
- **P-189, tres cosas que se vieron y no se tocaron:**
  1. las carpetas `soportes_mesa`, `recepcion` y `contratos`, que el motor tiene
     dentro del servidor de radicación (RF-11 ya dice que son de manejo interno);
  2. las 87 entradas de la lista retirada;
  3. el «ámbito» viejo de diez sentencias.
- **Probarlo en el PC,** con los tres pasos de arriba.
- **La guía en Word** no se volvió a generar. La de `docs/` sí está al día.

#### LO QUE SIGUE

- **7 · Informes:** la evaluación de Gestión, Mando ejecutivo y Tablero.

#### CHANGELOG

- **Lo subido a mano:** `carpeta_de_lo_subido()`, `SoportesIndexer.raices_extra`,
  `indexar_subidos()` y `_releer_lo_subido()` en
  `app/services/soportes_autodiscovery_service.py`. La clave «raiz» del índice guardado
  no cambió. `app/api/routers/soportes.py`: ZIP con `renombrados`, `facturas`,
  `a_la_vista` y `por_que`; `/archivo` con `env` y `mes`; `/healthz` sin ruta ni
  cuentas.
- **Contratos:** `carpeta_de_los_pdf()` y `clausulas_con_ia_encendidas()`
  (`CONTRATOS_CLAUSULAS_IA`, apagada por defecto; la ruta contesta 409). `GET
  /contratos/` trae `malla` por contrato. `GET /contratos/share` y `GET
  /contratos/{eps}/metadatos` para cualquier usuario con sesión; el de solo consulta
  no fuerza la relectura del share.
- **Malla:** `vencio_despues_de_la_malla()` y `lo_que_dice_de()` en
  `app/services/malla_contractual.py`; `estado_vigencia()` suma `dias_de_la_malla`,
  `vencidos_despues_de_la_malla` y la marca en cada vencido.
- **Material:** `coincidencias_por_texto()` en `app/services/maos.py`. `/maos/buscar`
  con `total`, `limite` y `eps`; `/maos/defensa/{codigo}` con `eps`, `comunicada` y
  `por_que_no`. Sin `eps`, el párrafo no afirma el correo.
- **Normas:** nuevo `app/services/biblioteca_normas.py`. `app/api/routers/
  consulta_normativa.py` se rehízo sobre él, con respuestas tipadas; `POST
  /consulta-normativa` es para cualquier usuario con sesión. `CATALOGO_NORMAS` se
  retiró.
- **Tarifas:** `GET /tarifas-contratadas` con el encabezado `X-Total-Count`; el CSV
  rechaza la vigencia al revés; avisos en claro, también en
  `app/services/tarifas_excel_parser.py`.
- **Avisos:** `app/core/errores_para_el_auditor.py` nombra la casilla y el tope en
  los datos fuera de rango.
- **Pantalla:** `static/index.html` (paneles `p-soportes`, `p-contratos`, `p-malla`,
  `p-normas` nuevo y `p-consulta-normativa`; `fmtDia`, `quePasoConElPedido`,
  `irAPanel` abre un panel sin botón; el saludo espera a Analizar).
  `static/v2/v2-base.js` (pantalla `normas`, familia «Tarifas y normas», dibujo
  «libro») y `static/v2/v2-embebidas.js`. `static/sinac-analizar-pro.js`: el dictamen
  lleva a «Normas» con la norma buscada.
- **Pruebas nuevas:** `tests/test_api/test_lo_subido_a_mano_no_va_al_servidor.py`,
  `tests/test_api/test_consultar_malla_material_y_tarifas.py`,
  `tests/test_services/test_biblioteca_normas.py` y
  `tests/test_frontend/test_consultar_los_arreglos_en_la_pantalla.py`.
- **Pruebas que cambiaron con la regla:** las del ZIP, la biblioteca, la matriz de
  permisos (cajón 4, «solo consulta»), el share, los datos del contrato, el menú por
  etapas y el liquidador.
- **Guía:** secciones 1.2, 3.11, 4.4, 4.11 y 4.20, y la figura 18.
- **Registro:** PN-29, P-119, P-188 y P-189.
