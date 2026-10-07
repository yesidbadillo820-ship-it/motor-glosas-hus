# Probador de sonidos del capítulo 1 (07-10-2026)

**Para qué se hizo.** El autor revisó la versión viva y dijo que «algunos sonidos suenan raros».
Todos salían del motor `../src/sfx.min.js`, que los fabrica con fórmulas. Claude no puede oír, así
que no escogió por él:
- se buscaron 3 grabaciones reales de uso libre (CC0) por sonido;
- se armó una página para compararlas de oído con el sonido del motor;
- el autor escogió en esa página.

Publicada en <https://claude.ai/artifact/Jb4SxQEe5ijfAxa7GdNU6E> (privada, solo la cuenta del
autor). Lo que marcó quedó en la base de datos de la página, en la colección `elecciones`.

## Qué escogió

En `elecciones_autor.json`:

| Sonido | Escogió |
|---|---|
| Viento de fondo | grabación 1 |
| FWOOOM | grabación 2 |
| TUM | el sonido del motor |
| ¡GRAAAAH! | grabación 1 |
| VMMMMM | grabación 2 |
| KACHIK | grabación 3 |
| ZSH | grabación 3 |

Las escogidas están en `../sonidos/`, con sus créditos (`../sonidos/CREDITOS.md`), y las toca el
lector.

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `catalogo.json` | Las 21 candidatas, en 27 archivos: cada candidata de ZSH trae 3 pasos. Por cada una: fuente, autor, licencia, qué se le hizo, volumen y por qué se escogió. Al final están las 21 descartadas y el motivo. |
| `CREDITOS_todas_las_candidatas.md` | Créditos de las 21, en español claro. |
| `elecciones_autor.json` | Lo que escogió el autor. |
| `plantilla.html` y `armar_probador.py` | La página del probador y el script que la arma con el catálogo. |
| `medir.js` y `medir.py` | Igualan el volumen de las opciones de cada ficha, pasándolas por la cadena del motor, para que la comparación sea pareja. |

## Para rehacerlo

Los mp3 de las candidatas que no se escogieron no están en el repositorio. Siguen en la página
publicada, y su origen está en `catalogo.json`.

`armar_probador.py` se corrió en la carpeta temporal de la sesión, y las rutas de arriba del
archivo apuntan allá. Para volver a armarlo hay que hacer dos cosas:
- poner los mp3 en una carpeta `sonidos/listos/`;
- cambiar esas rutas.
