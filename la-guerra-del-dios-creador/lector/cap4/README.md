# Capítulo 4 «El Primer Frente» — con arte de verdad (en curso)

**Qué es.** El capítulo 4 de *La Guerra del Dios Creador*, el que cierra el Arco 1. Se arma igual
que los capítulos 2 y 3 (`../cap2/`, `../cap3/`): 14 páginas de manga con 42 viñetas dibujadas con
IA (Animagine XL 4.0, en tinta, blanco y negro) y su versión viva, con movimiento y sonido, sin
voces.

Es el primer capítulo de acción fuera de Fortaleza Cero: Alejandro, Juana, Leónidas y Catalina
salen hasta el Velo del Edén, frenan a una patrulla del ejército de bronce de los dioses en un paso
estrecho, y Zeus declara la guerra abierta.

## Estado (13-10-2026)

- **Indicaciones de las 42 viñetas, listas** (`vinetas_cap4.json`, escritas por
  `generador/gen_cap4.py`). Seis son viñetas clave de `biblia-visual/animagine/vinetas-clave.json`.
- **Caras de referencia:** Alejandro, Juana, Catalina, Nerea y Tobías llevan las de los capítulos 1
  y 2; Espartaco y Leónidas, las de su presentación en el capítulo 3. Zeus aparece por primera vez:
  su primer plano (14.2) es su cara para 14.1 y 14.3, que se dibujan después (tanda b).
- **Mapas de composición** para las viñetas de grupo (`generador/mapas/`): la fortaleza con los
  cuatro racimos (1.1), los cuatro que parten (4.1), los soldados en fila india (9.2), la retirada
  (11.2) y los cuatro junto al mojón (13.3).
- **El dibujo empezó el 12-10-2026 a las 16:40:** la tanda a son 120 candidatas, unas 42 horas.
  Después vienen la tanda b (Zeus) y los reintentos.
- **Escogidas hasta ahora** (13-10, 06:50): 1.3, 2.1, 2.2, 2.3, 3.2, 3.3, 4.1, 4.2, 4.3 y 14.2. Las
  de 4.1 y 4.2 son provisionales: tienen reintento. Van a reintento 1.1, 1.2, 3.1, 4.1 y 4.2
  (`generador/reintentos_cap4.py`, tanda c, que se dibuja al final). La razón de cada una está en
  `decisiones_vinetas.json`.
- **Adelantado mientras se dibuja:**
  - las ocho onomatopeyas, a pincel (`maqueta/sfx_cap4.json`, de `maqueta/taller/sfx_cap4.py`);
  - el retoque del mapa de Tobías en la piel (`generador/acabado/mapa_piel.py`), probado sobre una
    piel de prueba; se aplica cuando salga el reintento de 1.2;
  - el armador de la maqueta (`maqueta/taller/armar_maqueta_cap4.py`), con las páginas 1 a 4. Con
    `--parcial` deja pasar las páginas que faltan. Las cuatro dan 0 avisos en
    `componer.py --revisar`; en la 1 y la 3 quedan recuadros grises donde falta la imagen;
  - la puesta en escena de la versión viva (`viva/puesta_en_escena.py`): qué golpes sacuden fuerte,
    los sonidos y el viento de fondo; los efectos de cada viñeta se agregan a medida que se escogen.
- **Falta:** escoger el resto de las viñetas, las páginas 5 a 14, la versión viva y sus pruebas.

## Qué hay en esta carpeta

- `vinetas_cap4.json`: las 42 viñetas, con la indicación para la IA, la resolución y lo que muestra
  cada una.
- `generador/`:
  - `gen_cap4.py` escribe `vinetas_cap4.json` y las tandas a y b; arriba explica de dónde sale cada
    cosa y qué lecciones de los capítulos anteriores aplica;
  - `trabajos_cap4_a.json` es lo que se está dibujando;
  - `decidir.py` anota cada escogencia en `decisiones_vinetas.json`;
  - `reintentos_cap4.py` escribe la tanda c, con los reintentos;
  - `refs_cap4.json` guarda la cara de Zeus (de 14.2) para 14.1 y 14.3;
  - `mapas/` tiene los mapas de composición (`prim.py` es el módulo común; cada `mapa_*.py` arma
    uno y el webp es el resultado);
  - `acabado/mapa_piel.py` dibuja a carbón el mapa de 1.2 sobre la piel.
- `decisiones_vinetas.json`: por viñeta, qué versiones se vieron, cuál se escogió y por qué.
- `viva/`: `puesta_en_escena.py` (lo propio de la versión viva de este capítulo) y `sonidos/`.
- `maqueta/`:
  - `taller/armar_maqueta_cap4.py` escribe `maqueta.json` (todavía a medias);
  - `taller/sfx_cap4.py` dibuja las onomatopeyas a pincel en `sfx_cap4.json`;
  - `taller/sincronizar_escogidas.py` y `taller/cuadricula.py`, como en el capítulo 3.

Los programas apuntan a las carpetas del taller de la sesión de Claude: están aquí para que se vea
cómo se hace cada viñeta, igual que en los capítulos 2 y 3.
