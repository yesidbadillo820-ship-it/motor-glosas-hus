# Lo que está por vencer en el motor, y por dónde se radica

**Qué es.** Un informe de solo lectura que dice qué facturas glosadas están por vencer o
vencieron hace poco, cómo va el escrito de cada una y por dónde se radica desde «Marcar
radicada». Lo saca `tools/por_vencer.py`; en el PC se corre con `tools\POR_VENCER.cmd`.

**Por qué existe.** Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer
y cómo está en el motor para radicarlas desde allá», y «pero solo las mías, las de Yesid»
(G-70). Desde la nube no se ve el motor del PC: este comando saca la lista allá, para
leerla o pegarla en el chat.

## Cómo se corre

En el PC del motor, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\POR_VENCER.cmd --gestor YESID
```

Salen las de ese gestor: lo que vence en 10 días hábiles o menos, y lo que venció en los
últimos 10.

| Opción | Para qué |
|---|---|
| `--gestor YESID` | Solo las de esa persona. Sin la opción salen las de todos, con el gestor en cada renglón. |
| `--entidad COOSALUD` | Solo las de las entidades que tengan eso en el nombre, una por una. |
| `--dias 5` | Hasta cuántos días hábiles hacia adelante. Por defecto, 10. |
| `--atras 3` | De lo ya vencido, cuántos días hábiles hacia atrás salen en detalle. Por defecto, 10. |
| `--hoy 2026-12-09` | Cómo se vería ese día. También se puede escribir `09-12-2026`. |
| `--todas` | Lo vencido, factura por factura, aunque una entidad tenga muchas. |
| `--tope 5000` | Cuántas se leen como mucho. Por defecto, 3.000. |
| `--salida "D:\USUARIO CARTERA\Documents\POR VENCER.txt"` | Además deja el informe en ese archivo. Va fuera del repositorio. |
| `--factura HUS0000570942 HUS0000573099` | Otra consulta: cómo está en el motor cada una de esas facturas, aunque ya no corra. Ver «Cómo está una factura». |

## Cuáles salen

Las que **siguen contra el reloj**, con la misma regla de Vencimientos y de Inicio:

- no están radicadas en la entidad ni resueltas (levantadas, aceptadas, conciliadas,
  anuladas);
- no son copias ocultas;
- **la respondida que todavía no se radica sí sale**: su plazo sigue corriendo, y es la
  que está lista para salir. La vista «abiertas» de la Bandeja no la muestra.

## De quién es cada factura

Es la regla del motor (PN-65): manda el correo asignado y, si la glosa no tiene correo,
el GESTOR del libro de Cartera.

Lo que se escribe en `--gestor` se busca, sin mayúsculas ni tildes, en tres sitios: el
GESTOR guardado, el nombre del usuario del motor que tiene ese correo y el correo. El
informe dice siempre a quiénes incluyó:

```
Entran las de: YESID PEREZ (4.401).
```

Si un pedazo de nombre coincide con dos personas, salen las dos y el informe lo avisa con
«OJO». Se corrige escribiendo el nombre completo entre comillas:
`--gestor "YESID PEREZ"`.

Si no coincide nadie, no lista ninguna factura: dice quiénes sí tienen y cuántas.

## Cómo se cuentan los días

- Son **días hábiles**, sin sábados, domingos ni festivos.
- **Manda la cuenta del motor:** 15 días hábiles desde la recepción del DGH (o desde la
  radicación de la factura, si no tiene recepción). «hoy» quiere decir que hoy es el
  último día.
- **El VENCE del libro de Cartera es el margen:** la fecha para radicar. Suele caer dos
  días hábiles antes, porque el libro cuenta desde antes.
- Lo decidió Yesid el 02-12-2026 (P-293): «Manda el DGH. El 9/12 [del libro] queda como
  margen: la respuesta se radica antes de esa fecha».
- **Una factura con el margen dentro de los días pedidos entra en el informe,** aunque al
  motor le queden más. Si el margen ya pasó y el plazo del motor no, el renglón lo dice:
  «hoy · vence 04/12 · margen de Cartera 02/12, ya pasó».
- **Si las dos fechas se llevan más de 3 días hábiles, el renglón lleva un «OJO».** Una
  de las dos fechas de recepción está mal, y hay que mirarla en el DGH.
- Sin fecha de recepción, queda el plazo guardado en la glosa, y el renglón lo dice.

## Qué dice de cada factura

```
  6 d · vence 15/12 · margen de Cartera 11/12 · HUS0000… · FAMISANAR · $ 13.576.765
      escrito: sin escrito · renglones con respuesta: 0 de 136
      sale por: correo desde el motor
```

**El escrito** dice lo mismo que la lista de la Bandeja:

| Dice | Qué quiere decir |
|---|---|
| sin escrito | Nadie la ha analizado, o lo guardado es el letrero de «pendiente». |
| sin calificar | Tiene escrito, o renglones contestados, y el motor no lo ha calificado. |
| LISTO | El motor lo calificó listo para radicar. |
| NO LISTO | El motor encontró algo que arreglar antes de radicar. |
| cambió después de calificarlo | El escrito de hoy no es el que se calificó. |

«Renglones con respuesta» son los renglones del DGH que ya tienen su propia respuesta. Una
factura puede tener un escrito LISTO y ningún renglón con respuesta: es un solo escrito
para toda la factura, y hay que abrirla para ver si contesta todos los renglones.

**Por dónde sale** es lo mismo que arma la ventana de «Marcar radicada»:

| Dice | Sale con un botón de la ventana |
|---|---|
| correo desde el motor (con el Excel, si es SANITAS) | Sí |
| robot de Horus, del SIMED, de SIE o de GENESIS, desde «Marcar radicada» | Sí |
| «Subir a Salud Total», desde «Marcar radicada» | Sí |
| en su plataforma; por correo desde el motor si la plataforma no deja | No |
| robot con el Excel, desde «Radicar respuestas» (COOSALUD, Mutual Ser) | No |
| a mano en su portal | No |
| a mano en GENESIS: el nombre de la entidad no dice PROTEGER | No |

## El orden

Arriba van las cuentas: lo que está por vencer, por tramo, y **todo** lo vencido, por
entidad. Después, las facturas:

1. las que vencen hoy;
2. las de 1 a 3 días hábiles;
3. las de 4 días hábiles o más;
4. las que vencieron en los últimos días, empezando por las que vencieron hace menos.

Con el mismo plazo, va primero la que tiene el margen de Cartera más cerca.

Al final, el resumen de lo que está por vencer: cuántas salen con un botón de «Marcar
radicada», cuántas se radican a mano, cómo van los escritos y cuántos renglones faltan.

## Lo vencido

- **Se cuenta todo,** por entidad, sin importar el tope ni los días hacia atrás.
- **En detalle salen las de los últimos 10 días hábiles** (`--atras`). Las de más atrás
  solo se cuentan.
- **La entidad que tiene más de 6 vencidas sale en un renglón,** con cuántas son, cuánta
  plata, entre qué fechas vencieron, cómo van sus escritos y por dónde salen. Así no tapa
  a las demás. Con `--entidad` o con `--todas` salen una por una.

Esto viene del primer caso real, el 04-12-2026: salieron 4.401 glosas contra el reloj a
nombre de un solo gestor. De las 388 vencidas que alcanzó a leer la primera versión, 381
eran de COOSALUD, que se contesta en VCO y en el motor nunca se cierra (P-300).

## Cómo está una factura (`--factura`)

El informe de arriba solo trae las que siguen contra el reloj. De una factura que ya no
sale no dice si quedó radicada, ni con qué. Para eso está esta consulta:

```
cd C:\motor-glosas\repo
.\tools\POR_VENCER.cmd --factura HUS0000570942 HUS0000570465 HUS0000572027
```

Las facturas van separadas por un espacio o una coma, y se pueden escribir completas
(`HUS0000570942`), sin los ceros (`HUS570942`) o solo con el número (`570942`). Salen en
el orden en que se escribieron. De cada una dice una de cuatro cosas:

| Dice | Qué quiere decir |
|---|---|
| SIGUE CONTRA EL RELOJ | Tiene una glosa sin radicar ni resolver. Sale con el mismo renglón del informe: los días, el margen, el escrito y por dónde se radica. |
| YA ESTÁ RADICADA | Sale la fecha, el GI, por dónde salió y si el PDF del GI está en el disco. Es la misma cuenta del Excel de control de envíos. |
| YA NO CORRE | Quedó cerrada de otra manera: levantada, aceptada, conciliada, archivada o anulada. Dice cuál. |
| NO ESTÁ EN EL MOTOR | No hay ninguna glosa de esa factura. Si solo tiene copias ocultas de la caja de conceptos, lo dice. |

Así se ve, con datos de ejemplo:

```
HUS0000… · YA ESTÁ RADICADA
  radicada el 30/11 · GI-33-…-2026 · Correo, desde el motor · SANITAS EPS · $ 2.000.000
      evidencia en el disco: SÍ
```

- **Lo que no está escrito sale vacío.** Si la radicación no tiene GI o no tiene fecha,
  dice «sin GI anotado» o «sin fecha guardada». No se inventa.
- **Lo que envió el robot de «Subir Excel»** (MUTUAL SER) sale como «enviada». Ese robot
  no marca la glosa, así que la factura puede salir a la vez como enviada y contra el
  reloj. En ese caso el informe lo avisa con «OJO»: si es la misma respuesta, falta
  «Marcar radicada» en la Bandeja.
- **Una factura con dos fichas de la misma glosa** (la del libro de Cartera y la de
  «Analizar glosa»): desde el 18-12-2026, cuando una se radica, la otra queda radicada con
  ella, y la factura sale una sola vez como radicada (P-343). Antes salía a la vez radicada
  y contra el reloj, con el «OJO»: así salió la HUS0000576726 el 18-12.
- **No filtra por gestor:** cada renglón dice de quién es la factura.
- Lo radicado por fuera del motor que nadie marcó no aparece como radicado: el motor no
  lo sabe.

Sirve para las facturas que el plan de trabajo del 04-12-2026 llama «sin constancia de
radicación» y para las que «ya se hicieron en el portal y falta dejar anotadas».

## Lo que no hace

- No cambia nada: la base se abre en solo lectura.
- No saca el nombre del paciente ni su documento. Saca facturas, entidades, gestores,
  valores y fechas.
- No dice si la respuesta está bien escrita: eso es el veredicto del motor y la lectura
  del gestor.
- No radica nada.

## Dónde está

- La cuenta: `app/services/por_vencer.py`.
- El comando: `tools/por_vencer.py` y `tools\POR_VENCER.cmd`.
- Las pruebas: `tests/test_services/test_por_vencer.py` y
  `tests/test_tools/test_por_vencer.py`.
