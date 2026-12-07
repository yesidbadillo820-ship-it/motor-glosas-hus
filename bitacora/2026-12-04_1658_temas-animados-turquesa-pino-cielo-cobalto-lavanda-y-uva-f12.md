### Temas animados: Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva (F12) (04-12)

**04-12-2026.** Es del frente del Motor de Glosas: F12 del plan único. Sigue a Océano, Índigo
y Grafito (nota `2026-12-04_1551_…`), porque Yesid mandó seguir sin parar (G-71). El piloto,
Azul noche, ya lo fusionó él (#1429).

**Qué se hizo.** Los seis temas de F12, cada uno con la línea que le puso el plan (punto 6)
y dibujado a mano:

| Tema | Se reconoce por | Fondo | Barra de arriba | Micro |
|---|---|---|---|---|
| Turquesa | Agua de cenote | Cae una gota y abre tres anillos en perspectiva, uno detrás del otro | Dos gotas abren su anillo en el borde de abajo | El botón de la barra se encoge al oprimirlo |
| Pino | Un bosque a plumilla | Tres pinos de tres pisos, la bruma en dos bandas que se cruzan y tres pares de agujas que caen girando | Dos pinos chicos a cada lado y la bruma | El botón del renglón se corre un punto |
| Cielo | Un día claro | El sol con su halo de rayos, que respira y gira un poco, y dos nubes que derivan | El sol asoma por arriba y dos nubecitas pasan por abajo | El enlace de la tarjeta se corre un punto |
| Cobalto | Una tarjeta de circuito | El chip y tres pistas a 45 grados que se encienden en orden | Dos pistas que se encienden por turnos | El botón secundario se hunde al oprimirlo |
| Lavanda | Un manojo de lavanda | Tres espigas que se mecen y tres pétalos que flotan y giran | Una espiga chica a cada lado y un pétalo | El renglón del menú se encoge al oprimirlo |
| Uva | Un racimo en tinta | El racimo con su hoja y su zarcillo; el brillo de los granos se enciende por turnos y en el mosto revientan burbujas | La parra por arriba con un racimo chico a cada lado | El botón principal sube un punto |

**Las fichas, medidas** (las imprime `python tools/temas_animados.py`):

| Tema | En claro | En oscuro | Piezas animadas | Tipos de animación | Pesa |
|---|---|---|---|---|---|
| Turquesa | Fondo `#cdfefe` (se distingue 15); la letra más justa da 7,05 a 1 | Fondo `#02271c` (22); 4,58 a 1 | 6 | 2 | 1.314 |
| Pino | Fondo `#e1faf1` (**9, tenue**); 7,06 a 1 | Fondo `#072719` (23); 4,57 a 1 | 6 | 2 | 1.552 |
| Cielo | Fondo `#dff8fe` (**8, tenue**); 4,58 a 1 | Fondo `#02204d` (27); 4,56 a 1 | 6 | 2 | 1.336 |
| Cobalto | Fondo `#d3d5fd` (22); 4,56 a 1 | Fondo `#020661` (56); 7,06 a 1 | 5 | 1 | 1.012 |
| Lavanda | Fondo `#e5d1fa` (23); 4,60 a 1 | Fondo `#100950` (45); 7,10 a 1 | 6 | 2 | 1.377 |
| Uva | Fondo `#f3ccf8` (27); 4,59 a 1 | Fondo `#240740` (35); 7,10 a 1 | 5 | 2 | 1.505 |

Qué NO se mueve: los pinos, el chip, el racimo y su hoja, el sol (se mueve su halo) y los
tallos de la barra. En «Quieto» se ven igual, quietos: los tres anillos de Turquesa quedan
uno dentro del otro, y la gota, las agujas, los pétalos y las burbujas no salen.

**Las diez cabeceras, seguidas.** El plan pide mirarlas una debajo de la otra y rehacer una
si dos se confunden. Claude las miró en claro y en oscuro y no encontró dos que se
confundan. Falta el ojo de Yesid. Las capturas van fuera del repositorio.

**Lo que se aprendió dibujando:**

- En la barra de arriba, el buscador y los botones tapan el medio: lo que se ve es la
  franja de arriba y la de abajo. Las firmas de F12 van ahí.
- En «Inicio», lo de más arriba del fondo queda debajo de la barra de pestañas. El racimo
  de Uva, el sol de Cielo y los anillos de Turquesa se bajaron para que se vean enteros.

**Dos cambios del motor, de paso,** para que quepan los 16 en 30 KB: cada tema escribe
sus tonos en un solo renglón (el claro y el oscuro juntos), y el JavaScript sale sin
comentarios y con la lista de temas como pares (fondo y barra). Con F12, los dos archivos
pesan 21.490, y a cada uno de los 6 que faltan le quedan 1.418.

**Cómo se probó:** las pruebas de los temas corren solas para cada tema. Una nueva, en el
navegador, pone los diez temas uno por uno y mide que se muevan sus dos capas, sin pasar
de 24 piezas, y que cada capa tenga su tono en claro y en oscuro. **Sin comprobar:** en el
PC, con el ojo de Yesid.

#### PENDIENTE
- Que Yesid mire los seis en el PC.
- Decidir las capas tenues en claro: Grafito, Pino y Cielo (P-292).
- Medir Café con el tope de saturación cuando se haga (F13).

#### LO QUE SIGUE
- F13: Orquídea, Rosa, Café de Santander, Arena, Pizarra y Acero, el botón «Pausar el
  movimiento» y la página de prueba.

#### CHANGELOG
- `tools/temas_animados.py`: Turquesa, Pino, Cielo, Cobalto, Lavanda y Uva en `ANIMADOS`;
  `_elipse`, `_poligono` y `_pino`; Pino y Cielo en `TENUES`; un solo renglón de tonos por
  tema y la hoja común que escoge el oscuro; el JavaScript sin comentarios y con los temas
  como pares.
- `static/temas-animados.css` y `static/temas-animados.js` (generados).
- `docs/TEMAS_ANIMADOS.md`, `docs/DECISIONES_DEL_AUDITOR.md` (PU-31) y `PROYECTO.md`.
- Pruebas: `tests/test_frontend/test_temas_animados.py` (las figuras nuevas, el tono oscuro
  en un renglón, y los diez temas en el navegador).
