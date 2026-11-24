### Bot del oro: el banco de 1.172 estrategias y el reto de fondeo (20-11)

**Lo que pidió Yesid.** «Busques en internet al menos 1000 estrategias que
realicen trader profesionales al día de hoy y de esas 1000 cuáles tienen una
rentabilidad superior al 60 % y cómo la podríamos implementar en pruebas y luego
en al menos una cuenta de fondeo».

Antes de gastar el cupo se le explicó que las rentabilidades publicadas en
internet las pone quien vende el curso o la cuenta, y que no se pueden
comprobar. También, que si se prueban 1.000 a la vez unas 50 salen «buenas» por
suerte. Escogió la opción recomendada: **«Medir 1.000+ aquí»**.

Se hicieron 14 búsquedas para documentar cada familia con su fuente (los
estudios de Moskowitz, Brock, Faber, Sullivan, Bajgrowicz, Bailey; las reglas de
las Tortugas, Connors, Crabel y Williams; las reglas de FTMO; las tasas de
aprobación de los retos y la Superfinanciera).

**El banco** (`py -m mercados.oro banco`). Son 16 familias con 1.172
variantes, medidas con la historia real del oro:

- se escoge con 2009-2019 y se comprueba desde 2020;
- con costos y contra la deriva (lo que daba estar comprado esos días);
- con la corrección por probar tantas;
- y contra velas barajadas, donde no hay nada que encontrar.

Lo que dio, con el histórico hasta el 19-11-2026:

- **Ninguna variante pasa la corrección** (ni Bonferroni ni falsos
  descubrimientos), y ninguna se sostiene desde 2020. La mayor ventaja, t 2,74,
  es del mismo tamaño que la de las velas barajadas (2,43, 2,02 y 2,31).
- **162 variantes aciertan el 60 % o más** (146 lo mantienen desde 2020). En
  las velas barajadas también: 128, 143 y 113. Un 60 % de aciertos, solo, no
  dice nada.
- **Ninguna da 60 % al año.** Con apalancamiento, las cinco de mayor ventaja
  tampoco llegan: lo más es 27 % a 40 % al año con 8 a 20 veces el capital, y
  caídas de la cuenta de 74 % a 92 %.

**El reto de fondeo** (`py -m mercados.oro fondeo <variante>`). Corre el reto
con las operaciones de la variante, arrancando cada semana desde 2020.

Reglas por defecto, las del reto de dos fases de FTMO:

- meta de 10 % y luego de 5 %;
- pérdida máxima de 5 % en el día y de 10 % en total, contando lo flotante.

Al lado sale lo mismo con velas barajadas. Resultados:

- Con el plazo de 30 y 60 días, ninguna estrategia diaria pasa arriesgando 0,5 %
  o 1 % por operación.
- Sin límite de tiempo, las Tortugas (55 y 20 sesiones) con 1 % pasan en el 35 %
  de los arranques, pero tardan unos 43 meses. Y no es mérito de la regla: su
  ventaja sobre la deriva desde 2020 es −1,8 % al año; pasan porque el oro subió.

Ninguna de estas cifras es una recomendación de comprar un reto: es plata, y es
decisión de Yesid (G-47).

**Un defecto que se encontró y se corrigió (mandamiento 2).** La primera corrida
le dio a la ruptura de Larry Williams 41 % al año con un t de 11. Se comprobó
que era falso: en un paseo al azar con caminos de verdad dentro del día daba
60 % al año, y ahí no hay nada que ganar.

La causa: los días en que se tocaban las dos órdenes (compra y venta), el motor
escogía un lado sin saber cuál se tocó primero. Ahora cuenta el que peor termina
el día, igual que con el stop y el objetivo. Quedó una prueba que corre unas 200
variantes de todas las familias sobre un paseo al azar y exige que ninguna pase
la corrección.

**La corrida real en el PC (20-11, tarde).** Con el banco ya fusionado (#1223),
Yesid corrió `py -m mercados.oro banco` y `py -m mercados.oro fondeo
DON-55-20-intradia-ambos-s2` en el PC de cartera. Le dio **exactamente lo mismo**
que en la nube, con los datos hasta el 19-11-2026:

- en el banco, 0 variantes pasan la corrección; en las velas barajadas, 128,
  143 y 113 aciertan el 60 %; la mayor t es 2,74;
- en el reto, 34,7 % y 42,8 meses.

El bot es repetible (mandamiento 12).

En su salida se vio que la tabla del reto confundía: en la fila de 0,5 % decía
42,1 en «pasa fase 1» y 100,0 en «sin terminar», como si sumaran más de 100.
«Pasa fase 1» cuenta también a los que no alcanzaron a terminar la fase 2. Ahora
esa columna va aparte, al final, y el encabezado dice que las tres primeras
suman 100.

#### PENDIENTE

- Las estrategias de una hora o de minutos (scalping, «smart money», ruptura de
  Londres) no se pueden medir con velas diarias. Hace falta que Yesid exporte de
  MetaTrader el histórico del XAUUSD en M15 o H1; con eso se puede armar la
  versión intradía del banco.
- Si quiere seguir con una cuenta de fondeo: primero una cuenta demo (sin plata)
  con la variante que escoja, para comparar con lo que dice el banco. La firma y
  el reto los escoge él.

#### LO QUE SIGUE

- Ya se corrió en el PC (ver arriba). Para repetirlo: `py -m mercados.oro banco`
  (sesión normal, sin elevación); deja `banco_oro.csv` en
  `D:\USUARIO CARTERA\Documents\ORO dd-mm-aaaa`. Para una variante:
  `py -m mercados.oro fondeo <nombre>`, con el nombre tal como sale en el CSV.
- Si Yesid quiere seguir: la cuenta demo, el banco intradía con su histórico de
  MetaTrader, o el «planificador». Ninguno está pedido todavía.

#### CHANGELOG

- `mercados/oro/banco.py` (nuevo):
  - `Mercado` (indicadores en memoria) y `Reglas`;
  - `simular()`: una posición a la vez, órdenes a la apertura o stop, stop
    móvil, y las dos órdenes tocadas el mismo día cuentan la que peor termina;
  - `resumen()` (ventaja sobre la deriva y su t) y `calificar()` (Bonferroni y
    Benjamini-Hochberg);
  - `barajar()`, `al_azar()` y `apalancamiento_para()`;
  - las 16 familias.
- `mercados/oro/fondeo.py` (nuevo): `ReglasFondeo`, `fase()` (pasa, pérdida
  diaria, pérdida total, tiempo o sin terminar; lo flotante cuenta) y `reto()`
  (sobre todos los arranques).
- `mercados/oro/indicadores.py`: `estocastico()`, `dmi()`, `sar()` y
  `rango_estrecho()`.
- `mercados/oro/cli.py`: comandos `banco` (consola y CSV para el Excel de
  Colombia) y `fondeo`. `mercados/oro/informe.py`: `texto_banco()`,
  `texto_fondeo()` y `csv_del_banco()`.
- Pruebas:
  - `test_oro_banco.py` (nuevo): el motor a mano, las dos órdenes, no mirar el
    futuro, la auditoría en un paseo al azar, la calificación y el barajado;
  - `test_oro_fondeo.py` (nuevo);
  - indicadores nuevos y los dos comandos en `test_oro_cli_y_web.py`.
- `docs/GUIA_BOT_ORO.md`: la sección 10 nueva.
