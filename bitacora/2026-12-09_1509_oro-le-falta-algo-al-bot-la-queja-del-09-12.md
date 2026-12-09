### Oro: «le hace falta algo» al bot (la queja del 09-12) (09-12)

**Lo que dijo Yesid** (09-12, hacia las 15:00, después de la bajada de la Fed): «conozco bot de trading
automatico que sin programacion de una IA cara como ultra x20 de claude da mil veces mas rendimiento que
esta que hicimos que no nos dice nada y no tiene ese mismo analisis o entradas no se siento que le hace
falta algo».

**Lo que se le contestó.** Se contestó con lo que ya está medido en la guía del bot, sin opinar de
memoria:

- Oro PRO en 1 minuto, el script que él mira, no tiene ventaja medida (guía, sección 14).
  - Con el ADX perdió todos los años de 2009 a 2024.
  - Sin el ADX, como está hoy, desde 2020 pierde 0,063 R por operación después del spread.
  - Cuando se le quitó el ADX para que entrara más (01-12), entró 2,5 veces más y perdió el doble:
    −241 R contra −118 R.
  - El +957,87 del Probador en 63 operaciones es un buen tramo de unas semanas, no una regla que sirva.
- De las 1.172 estrategias del banco, ninguna pasó la prueba contra la suerte ni dio 60 % al año
  (sección 10).
- La única regla que ganó en años que no se usaron para buscarla es la Ruptura: +0,14 R por operación
  con los precios reales de 2021 a 2026, unos 700 USD al año con 7.000 y 1 % de riesgo (sección 17).
- Un bot que dé «mil veces más» casi siempre es una de tres cosas:
  - una prueba ajustada al pasado o con un error. Aquí mismo, la primera corrida le dio 41 % al año a la
    ruptura de Larry Williams, y era un error del programa;
  - una martingala o una rejilla, que gana poquito casi todos los días hasta un día como el de la Fed;
  - publicidad. La CFTC de EE. UU. advirtió en enero de 2024 que los bots que prometen ganancias
    exageradas o garantizadas son señal de fraude («AI Won't Turn Trading Bots into Money Machines»).
- **Lo que sí le falta**, según Claude:
  1. poner a correr OroBot en la demo, que opera solo la Ruptura y la Noche y avisa al celular. Está en
     la rama principal desde el 01-12, y en la bitácora no consta que se haya compilado (A1 del informe
     de pendientes del 04-12);
  2. que el tablero sepa cuándo hay noticias. El jueves 10-12 a las 08:30 sale la inflación de noviembre
     (IPC), según el calendario oficial del BLS, dentro del horario de Oro PRO;
  3. medir el bot que él conoce, con su nombre o su enlace.

**Después preguntó** si el robot se puede poner en el MetaTrader del celular. Se le contestó que no: la
app del celular no corre robots. Desde el celular recibe los avisos, ve la cuenta y cierra a mano. Para
que el robot siga con el PC apagado se alquila un servidor: el de MetaQuotes, desde unos 15 USD al mes,
u otro servidor Windows. Quedó escrito en la guía (sección 16), con sus fuentes y con lo que no se pudo
comprobar: si el de MetaQuotes acepta cuentas demo y si manda los avisos al celular.

#### PENDIENTE

- Que Yesid diga cuál es el bot que conoce (nombre o enlace).
  - Si tiene una cuenta real verificada (Myfxbook o una señal de MQL5), se revisan sus resultados.
  - Si sus reglas son públicas, se miden con 17 años y con los precios reales de Dukascopy.
- Que Yesid compile OroBot en la cuenta demo (guía, sección 16) y mande los archivos de
  `MQL5\Files\OroBot`.
- Que diga si se agrega al script el renglón de la próxima noticia, con las fechas oficiales de la Fed y
  del BLS, y una frase arriba del tablero con qué hacer ahora. Lo propuso Claude.
  - El filtro que no deja entrar antes de una noticia sigue siendo decisión suya, y antes se mide en 17
    años.

#### LO QUE SIGUE

- Con el nombre del bot, medirlo como se midieron las 1.172 estrategias y las de los videos.
- Si dice que sí al renglón de noticias:
  - sacar las fechas de 2026 y 2027 de los calendarios oficiales (la Fed y el BLS);
  - ponerlo en `oro_pro_estrategia.pine` y en `mapa.py`, con su caso en el banco;
  - entregar un solo script cuando todo pase (G-72).

#### CHANGELOG

- Esta nota y un párrafo de la guía (`docs/GUIA_BOT_ORO.md`, sección 16: el robot no corre en el
  celular, y qué servidor sirve). No cambió código.
