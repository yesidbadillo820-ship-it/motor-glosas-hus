# Capítulo 4 «El Primer Frente» — con arte de verdad (en curso)

**Qué es.** El capítulo 4 de *La Guerra del Dios Creador*, el que cierra el Arco 1. Se arma igual
que los capítulos 2 y 3 (`../cap2/`, `../cap3/`): 14 páginas de manga con 42 viñetas dibujadas con
IA (Animagine XL 4.0, en tinta, blanco y negro) y su versión viva, con movimiento y sonido, sin
voces.

Es el primer capítulo de acción fuera de Fortaleza Cero: Alejandro, Juana, Leónidas y Catalina
salen hasta el Velo del Edén, frenan a una patrulla del ejército de bronce de los dioses en un paso
estrecho, y Zeus declara la guerra abierta.

## Estado (12-10-2026)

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
- **Falta:** escoger las viñetas, la maqueta, las páginas, la versión viva y sus pruebas.

## Qué hay en esta carpeta

- `vinetas_cap4.json`: las 42 viñetas, con la indicación para la IA, la resolución y lo que muestra
  cada una.
- `generador/`:
  - `gen_cap4.py` escribe `vinetas_cap4.json` y las tandas a y b; arriba explica de dónde sale cada
    cosa y qué lecciones de los capítulos anteriores aplica;
  - `trabajos_cap4_a.json` es lo que se está dibujando;
  - `decidir.py` anota cada escogencia en `decisiones_vinetas.json`;
  - `mapas/` tiene los mapas de composición (`prim.py` es el módulo común; cada `mapa_*.py` arma
    uno y el webp es el resultado).

Los programas apuntan a las carpetas del taller de la sesión de Claude: están aquí para que se vea
cómo se hace cada viñeta, igual que en los capítulos 2 y 3.
