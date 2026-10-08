# Sonidos grabados del capítulo 1: de dónde salen

El 07-10-2026 el autor escogió de oído estas grabaciones en el probador de sonidos. Para cada
onomatopeya comparó el sonido que fabrica el motor (`../src/sfx.min.js`) con tres grabaciones
reales. TUM sigue con el motor, porque el autor prefirió el sonido actual. El HAH de la página 4
no suena, porque sería una voz.

Todas tienen licencia **CC0** («Creative Commons 0»): sus autores las regalaron al dominio público.
Se pueden usar, cambiar y publicar sin pedir permiso ni pagar, también con fines comerciales. CC0
no obliga a dar crédito, pero aquí se nombra a cada autor para agradecerle.

- **Cómo se comprobó la licencia:** en Freesound, en la página de cada sonido, el 07-10-2026. En
  los paquetes de Kenney, en el `License.txt` que viene dentro de cada zip.
- **Texto de la licencia:** <https://creativecommons.org/publicdomain/zero/1.0/deed.es>

| Archivo | Dónde suena | Original | Autor | Fuente |
|---|---|---|---|---|
| `viento_1.mp3` | De fondo, en bucle | «Wind blowing into some cactus spine, on the top of the mountain, in the desert of Atacama (Chile).» | felix.blume | <https://freesound.org/people/felix.blume/sounds/156414/> |
| `fwooom_2.mp3` | FWOOOM, pág. 3 | «Flame Burst» (descargas de CO₂) | magnuswaker | <https://freesound.org/people/magnuswaker/sounds/592572/> |
| `golpe_sordo_1.mp3` | ¡GRAAAAH!, pág. 7 | `impactPunch_heavy_000.ogg`, del paquete «Impact Sounds» | Kenney | <https://kenney.nl/assets/impact-sounds> |
| `vmmmmm_2.mp3` | VMMMMM, pág. 13 | «distorted Hum.wav» | LimitSnap_Creations | <https://freesound.org/people/LimitSnap_Creations/sounds/317326/> |
| `kachik_3.mp3` | KACHIK, pág. 13 | `metalClick.ogg`, del paquete «RPG Audio» | Kenney | <https://kenney.nl/assets/rpg-audio> |
| `zsh_3_a.mp3`, `zsh_3_b.mp3`, `zsh_3_c.mp3` | Los tres ZSH, pág. 14 | «steps on sandy ground 360.wav» (tres pasos distintos) | pillonoise | <https://freesound.org/people/pillonoise/sounds/160774/> |

## Qué se les hizo

No se les cambió el sonido. Solo:
- se recortó el tramo útil y el silencio del principio, para que cada golpe arranque en los
  primeros 2 ms;
- se pusieron fundidos cortos, para que no chasquee al empezar ni al terminar;
- se igualó el volumen;
- se aplicó un filtro que quita solo el retumbo más grave, que no se oye.

Además, a dos se les hizo algo más:
- **El viento:** se le hizo un empalme, para que dé la vuelta en bucle sin salto.
- **VMMMMM:** se le dio forma de crecida. El original es un zumbido parejo.

En el lector, `construir.py` les pone una ganancia (`GRABACIONES` y `AMBIENTE`, en `puesta_en_escena.py`) para que cada una
suene igual de fuerte que el sonido del motor al que reemplaza. Esa ganancia se midió pasando los
dos sonidos por la misma cadena del motor (`../pruebas/medir_volumen.py`).

## Lo que no está comprobado

- Si los sonidos de Kenney son grabados o sintetizados.
- VMMMMM es un sonido diseñado en estudio, no una grabación natural. Se dijo así al autor antes de
  que escogiera.
- Si Safari respeta el relleno del mp3. Si no lo respeta, el bucle del viento podría tener un hueco
  de unos 25 ms en la vuelta. Chrome y Firefox sí lo respetan.
