### nueva eps verificar glosas del excel con los 8 puntos de la hoja2 (16-12)

**16-12-2026, lo que pidió Yesid.** Mandó el Excel `NUEVA_EPS_GLOSAS.xlsx` y 11 carpetas
de `\\Prime\radicacion_2026\`. Dijo: «necesito que me ayude con la verificacion de estas
facturas las cuales en el excel en la hoja 2 le coloque que debia hacer y esas son las
rutas donde esta la informacion». Quedó como NE-21 en `docs/DECISIONES_DEL_AUDITOR.md`,
con las 8 frases de la Hoja2 y las 11 carpetas tal cual.

**Lo que trae el Excel (solo se leyó la hoja FACTURAS):**

- 205 facturas: 149 del régimen subsidiado y 56 del contributivo.
- Vienen de 112 envíos, del 223697 al 239848.
- 184 se radicaron en noviembre.
- Suman $1.633.983.469.
- Trae las columnas FACTURA, FAC, REGIMEN, VALOR FACTURA, FECHA DE FACTURA, FECHA DE
  RADICACION y ENVIO.

**Lo que se hizo: una herramienta nueva, `tools/verificar_glosas_nueva_eps.py`,
versión «16-12-2026 (1)».** También es la opción 6 de `RADICAR_NUEVA_EPS.cmd`, y viaja
en el mismo ZIP del robot de radicación.

- Busca cada factura en las 11 carpetas de \\Prime. Empieza por la del mes con más
  facturas radicadas y por la carpeta ENV-… de su envío. Solo lee: no cambia nada en
  \\Prime ni en el Excel.
- Revisa cada factura igual que la revisión previa de la radicación: el RIPS, el CUV,
  cada PDF (lo escaneado, con OCR), el documento del paciente y el cruce de
  autorizaciones.
- Encima revisa los 8 puntos de la Hoja2, con una columna para cada uno:
  1. el número de autorización del PDE, el tipo de afiliado y el régimen;
  2. si hay afiliación por SAT y si dice «proceso exitoso»;
  3. si las autorizaciones del PDE son las del RIPS, con su código, y si el PDE es del
     paciente;
  4. los días de estancia que se cobran contra los autorizados;
  5. la atención domiciliaria contra la autorizada;
  6. los dispositivos (FMQ) contra los autorizados;
  7. qué tipos de soporte tiene cada factura;
  8. si lo que dice cada PDF concuerda con el tipo de su nombre.
- Deja un Excel en `D:\USUARIO CARTERA\Documents\VERIFICACION GLOSAS NUEVA EPS\`, con
  una fila por factura en el orden del Excel de Yesid. Cada fila sale en rojo, amarillo,
  verde o gris (gris: no se halló en \\Prime). Atrás van el detalle de cada hallazgo y
  un LEEME que explica cómo se revisó cada punto.
- Lo leído queda guardado. Si se corta, sigue donde iba, y una segunda corrida tarda
  minutos.
- *Lo propuso Claude:* cómo se revisa cada punto, lo que se agregó y lo que se quitó.
  Está en P-333 a P-336.

**Probado:**

- Con datos inventados: 36 pruebas nuevas, y 4 más de la revisión previa.
- Con los PDF reales de ENV-241772 (HUS605398) y de ENV-241710 (HUS600053 y
  HUS600029), en una copia de \\Prime armada aquí. El caso real se halló y salieron
  los 8 puntos. Ejemplo, la estancia: «129A02: cobra 4 día(s), el PDE autoriza 1 →
  DIFERENCIA de 3».
- Las 205 facturas no se han corrido: \\Prime solo se ve desde el PC del hospital.
- La verificación completa (`bash scripts/verificar.sh`) sobre el commit 47dcae5e salió
  **VERDE**: 41.078 pruebas pasaron y 95 se saltaron, en 28 minutos. La cobertura de
  `glosa_service.py` quedó en 88,59 %, sobre el piso de 88,30 %.
- Las revisiones de GitHub del PR #1544 no corrieron: la cuenta de GitHub Actions no
  tiene minutos, y la rama base sale igual. Quedó dicho en un comentario del PR.

#### PENDIENTE

- Yesid corre la opción 6 en el PC del robot: primero 3 facturas y después todas.
  La primera vez, las 205 pueden tardar de 1 a 3 horas.
- Después manda el Excel de la verificación para revisarlo.
- [Si el PC del robot, `C:\ROBOT NUEVA EPS RADICACION`, ve \\Prime]. Si no lo ve, se
  corre en el PC que sí.
- Decide Yesid: P-333 a P-336.
- Lo de la radicación sigue igual que en la nota de la (6). Falta:
  - el masivo de ENV-241710;
  - HUS600046;
  - P-330, P-331 y P-332.

#### LO QUE SIGUE

1. La prueba con 3 facturas, y que Yesid diga si el Excel le sirve así.
2. La corrida de las 205 y la revisión de su Excel: lo que salga en rojo y las que no
   se hallen en \\Prime.

#### CHANGELOG

- `tools/verificar_glosas_nueva_eps.py` (nuevo), versión «16-12-2026 (1)». Funciones
  principales:
  - `leer_excel` lee la hoja FACTURAS por sus títulos;
  - `ubicar` busca en \\Prime y guarda `indice_paquetes_prime.json`, que no depende
    del orden de las carpetas;
  - `elegir_paquete` escoge entre las carpetas donde está la factura;
  - `armar_factura` la arma;
  - `leer_todo` lee los PDF en paralelo, con caché;
  - `revisar_puntos` revisa los 8 puntos;
  - `escribir_excel` arma el Excel;
  - `construir_parser` arma las opciones del comando.
- `tools/revision_previa_nueva_eps.py`. El robot sigue en la versión (6). Cambios:
  - las llaves de la caché sin OCR llevan «-SIN-OCR», para no pisar las del OCR;
  - funciones nuevas: `leer_para_cache`, `Lector.precargar`, `Lector.ya_leido` y los
    `trabajo_*`;
  - `hojas_de_detalle` salió de `escribir_excel`;
  - `_hoja` recibe colores, y `_hoja_mirar` tiene un tope de imágenes.
- `tools/RADICAR_NUEVA_EPS.cmd` (CRLF): la opción 6, VERIFICAR GLOSAS. Pregunta el
  Excel y cuántas facturas; Salir pasó a ser la 7. Ahora revisa que esté
  `verificar_glosas_nueva_eps.py`.
- `tools/LEEME_radicar_nueva_eps.txt` (CRLF): la sección «VERIFICAR LAS GLOSAS DE UN
  EXCEL (opción 6)».
- Pruebas:
  - `tests/test_tools/test_verificar_glosas_nueva_eps.py`: 36, nuevas;
  - `tests/test_tools/test_revision_previa_nueva_eps.py`: 4 más;
  - `tests/test_tools/test_radicar_nueva_eps.py`: el lanzador y la guía, con la opción 6.
- `docs/DECISIONES_DEL_AUDITOR.md`: NE-21, y P-333 a P-336.
