### Bot del oro: la IA no arrancaba en el PC, y la pregunta de las entradas (20-11)

**La primera corrida real en el PC (20-11, 8:14 a. m.).** Yesid fusionó el PR
del bot y lo corrió en el PC de cartera. Las 10 fuentes bajaron bien, pero la
lectura salió armada por reglas, con el aviso «Groq contestó 403 con
openai/gpt-oss-20b». **La IA no funcionó.**

**La causa, comprobada aquí con llamadas de verdad.** El bot le hablaba a Groq
sin decir quién era, y Python entonces se presenta con su nombre por defecto
(«Python-urllib»). El escudo de Cloudflare que protege a Groq rechaza ese
nombre con «403, error code: 1010» antes de mirar la clave. Con el código viejo
salía exactamente «Groq contestó 403»; con el arreglo, la petición pasa el
escudo y llega a la clave. Es lo contrario de FRED, que corta la conexión si el
programa SÍ se presenta.

**Por qué las pruebas no lo vieron:** simulaban a Groq, y la simulación no
tiene escudo. Es el mandamiento 12 tal cual: la prueba armada probó la lógica;
solo el caso real mostró que no encajaba con la realidad.

**El arreglo.** El bot se presenta ante Groq como «mercados-oro/1.0». Si Groq
vuelve a fallar, el aviso dice qué pasó con **cada** modelo y por qué (escudo
de Cloudflare, cupo gratis agotado…); antes solo se veía el último. Tres
pruebas nuevas, una de ellas sobre la petición que de verdad sale.

**La pregunta: «qué operaciones se podrían colocar buscando un punto bueno de
entrada y salida probabilístico».** Se midió con el motor de las estrategias y
el histórico real hasta el 19-11-2026 (detalle en `docs/GUIA_BOT_ORO.md`,
sección 9):

- **La salida cambia cuántas veces se gana, no cuánto.** Con stop de 1 ATR y
  objetivo de 2 ATR, entrando cualquier día desde 2009, la compra toca primero
  el objetivo el 37,6 % de las veces y la venta el 29,6 %; el azar daría 33,3 %.
  Por operación: +0,15 % las compras y −0,15 % las ventas. La diferencia es que
  el oro subió en esos años, no mérito de la entrada.
- **Días como hoy (RSI de 27, bajo la media de 190):** 26 episodios desde el
  año 2000. A 20 sesiones el oro subió en promedio 1,9 % (68 % de las veces)
  contra 0,9 % de un día cualquiera (57 %). Insinúa un rebote, pero el margen
  (−0,3 % a +4,1 %) incluye lo normal: no se puede afirmar. Solo con el RSI bajo
  30 son 29 episodios y +2,2 %, con el mismo veredicto.
- **Caídas de más de 25 % desde el máximo:** la de 2008 se recuperó en 5 meses;
  la de 2013 tardó 7 años. La de ahora cruzó el −25 % el 29-10-2026.
- **El riesgo de hoy:** con un ATR de 94,89 USD, un stop de 1,5 ATR (142 USD por
  onza) con el lote mínimo arriesga el 14 % de una cuenta de 1.000 USD. Para no
  pasar del 1 % hacen falta unos 14.200 USD.

No se le dio una orden de «compre en X, venda en Y»: los datos no la sostienen,
y la decisión con plata es de él (G-47).

#### PENDIENTE

- Que Yesid confirme si quiere el «planificador» en el bot: él escribe su
  entrada, su stop y su objetivo (en dólares o en ATR) y el bot le dice con qué
  frecuencia se tocó primero el objetivo en la historia, el resultado con costos,
  cuántos lotes para arriesgar el 1 % y la pérdida máxima. Y una sección fija de
  «qué pasó después de días como hoy». Se le propuso; no se ha hecho.

#### LO QUE SIGUE

- Cuando se fusione este arreglo, volver a correr `tools\ORO.cmd` en el PC: la
  lectura debe decir «(IA: openai/gpt-oss-120b)». Si dice otra cosa, el aviso ya
  dice qué pasó con cada modelo.

#### CHANGELOG

- `mercados/oro/ia.py`: `AGENTE = "mercados-oro/1.0"` en la cabecera
  `User-Agent` de cada llamada a Groq; `_explicar()` traduce cada error
  (403 con código 1010 de Cloudflare, 429 de cupo) y el motivo lista todos los
  modelos que fallaron.
- `tests/test_mercados/test_oro_ia.py`: 3 pruebas nuevas (la identificación en
  las cabeceras, en la petición real que arma `urllib`, y el motivo por modelo).
- `docs/GUIA_BOT_ORO.md`: el caso de Groq en la sección 4, y la sección 9 nueva
  con el análisis de entradas y salidas.
- `app/services/factura_del_concepto_dgh.py`: **solo formato**. Llegó sin
  formatear a la rama principal con el #1216 (otro chat), y el gate local salía
  ROJO en «Formato» para cualquier rama. ruff 0.16.0 (la versión fijada en el CI)
  y 0.16.9 dejan el mismo archivo: el cuerpo de una función de una línea entre
  paréntesis. No cambia lo que hace.
