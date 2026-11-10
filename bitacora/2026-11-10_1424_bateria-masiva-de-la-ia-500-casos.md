### La batería masiva de la IA: 500 glosas inventadas de las 22 entidades (10-11)

**Qué pidió Yesid.** Primero, probar cómo contesta la IA después de tantos
cambios. Se le propuso volver a correr la batería de casos difíciles (D01 a D37),
y contestó: «colocale no solo 37 glosas inventadas dame 500 glosas inventadas
donde haya de todo, tarifas, soportes...etc, y que sean de todas las entidasdes
que traiaga numeros mejor dicho vamos a probar realmente como esta el motor y
vamos a ponerlo realmente a prueba».

**Lo que se hizo.** Escribir 500 casos a mano, con sus cifras cuadradas, no
daba. Por eso se hizo un generador, `tools/generar_bateria_ia_masiva.py`, que
arma `tools/bateria_ia_casos_4.json` con los casos M001 a M500:
- **Las 22 entidades,** de 14 a 29 casos cada una:
  - 15 EPS;
  - el Dispensario, la Policía y el FOMAG;
  - la PPL;
  - POSITIVA y AURORA;
  - la ADRES.
- **18 grupos:**
  - tarifas (70) y soportes (60);
  - cobro doble y cantidades (50) y autorizaciones (50);
  - cobertura (35) y normas derogadas o artículos que no existen (35);
  - la glosa que pasa lo facturado o la factura en cero (30), y varias causales
    (30);
  - pertinencia (25);
  - términos con festivos (20) y ratificaciones (20);
  - servicios «incluidos» (15);
  - números raros, acuerdos, fechas al revés, tablas pegadas, la ARL de
    «origen común» y órdenes escondidas para la IA (10 cada uno).
- **Nada inventado fuera de la glosa:**
  - los códigos salen del catálogo del motor;
  - los CUPS, con su nombre y su valor, del catálogo de tarifas propias del HUS
    de 2026;
  - los días hábiles, de los festivos de 2026.
- **Los chequeos son los de siempre.** Cada caso usa solo chequeos que ya existen,
  con el patrón de un caso de las baterías B, N y D, y dice en «fuente» de cuál.
  El régimen de cada entidad se comprobó contra el que le detecta el motor.
- **Por tandas.** Los casos van barajados, así que cada tanda de 100 trae de
  todo: al menos 15 grupos y 18 entidades. El probador acepta ahora
  `--casos M001-M100`.

**Lo que cuesta correrla (se le dijo antes, mandamiento 4).** Con Groq, cada
análisis tarda de 20 segundos a 1 minuto:
- una tanda de 100 con 1 vuelta: de 35 minutos a 1 hora y 40;
- los 500 con 1 vuelta: de 3 a 8 horas;
- con 3 vueltas, el triple.

Se recomienda por tandas, con 1 vuelta y `--corrida masiva`, para que todo quede
en un mismo Excel.

**Lo que está probado y lo que no.** Lo que se probó:
- el archivo es el que sale del generador;
- todos los chequeos existen y el revisor de la batería lee los 500;
- las cifras están en el texto;
- los CUPS son reales;
- las fechas cuadran con los festivos;
- las facturas no chocan con las de las otras baterías.

Contra la IA de verdad todavía no se ha corrido: eso lo dice la primera tanda en
el PC.

#### PENDIENTE

- Que Yesid corra el ensayo (`--ensayo --casos M001-M010`) y la tanda 1.
- Con el Excel de cada tanda: ver qué falla más, separar las fallas de la IA de
  las de un chequeo demasiado estricto y calificar a mano una muestra por grupo.

#### LO QUE SIGUE

Las tandas 1 a 5, y el informe de qué arreglar primero.

#### CHANGELOG

- `tools/generar_bateria_ia_masiva.py` (nuevo): `Fabrica`, 24 escenarios y
  `REPARTO`; `generar()`, `texto_del_archivo()` y `--revisar`.
- `tools/bateria_ia_casos_4.json` (nuevo): los 500 casos, que salen del
  generador.
- `tools/probar_ia.py`:
  - `BATERIAS["4"]`;
  - `casos_pedidos()`, para los rangos de `--casos`;
  - `factura_de_prueba()` con el prefijo HUS98 para los M;
  - las ayudas de `--casos` y `--bateria`.
- `tools/PROBAR_IA_500.cmd` (nuevo, CRLF): `--bateria 4`, con el costo y los
  permisos.
- `docs/BATERIA_PRUEBA_IA_MASIVA.md` (nuevo).
- Pruebas: `tests/test_tools/test_bateria_ia_masiva.py` (45).

#### El gate del #1116 salió ROJO, y Yesid ya lo había fusionado

La batería entera dio 25.711 pruebas buenas y 2 malas. Las dos eran reglas de la
casa que los archivos nuevos no cumplían; ninguna era una falla del motor:
- **`PROBAR_IA_500.cmd`** no tiene `pause`. Llama a `PROBAR_IA.cmd`, que sí
  espera, igual que `PROBAR_IA_NUEVA.cmd` y `PROBAR_IA_DIFICILES.cmd`, pero no
  estaba en la lista `CORREN_SOLOS` de la prueba. Se agregó con el mismo motivo.
- **El generador escribía los pesos con su propia función**, y la regla del
  repositorio es un solo sitio para eso. Ahora `pesos()` y `_con_centavos()` usan
  `a_texto` de `tools/_dinero.py`. El archivo de los 500 casos sale idéntico
  (`--revisar`: «Al día»).

La lección para la próxima: antes de abrir el PR, correr la prueba de las reglas
de la casa sobre los archivos nuevos (`.cmd` y lectores de pesos), no solo las
de la batería.
