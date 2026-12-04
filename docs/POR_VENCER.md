# Lo que está por vencer en el motor, y por dónde se radica

**Qué es.** Un informe de solo lectura que dice qué facturas glosadas están vencidas o
por vencer, cómo va el escrito de cada una y por dónde se radica desde «Marcar radicada».
Lo saca `tools/por_vencer.py`; en el PC se corre con `tools\POR_VENCER.cmd`.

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

Salen las de ese gestor: lo ya vencido y lo que vence en 10 días hábiles o menos.

| Opción | Para qué |
|---|---|
| `--gestor YESID` | Solo las de esa persona. Sin la opción salen las de todos, con el gestor en cada renglón. |
| `--dias 5` | Hasta cuántos días hábiles. Por defecto, 10. Con `--dias -1`, solo lo ya vencido. |
| `--hoy 2026-12-09` | Cómo se vería ese día. También se puede escribir `09-12-2026`. |
| `--vencidas 50` | Cuántas de las ya vencidas se listan. Por defecto, las 15 que vencieron hace menos. |
| `--tope 1000` | Cuántas se leen como mucho. Por defecto, 400. |
| `--salida "D:\USUARIO CARTERA\Documents\POR VENCER.txt"` | Además deja el informe en ese archivo. Va fuera del repositorio. |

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
Entran las de: YESID PEREZ (13).
```

Si un pedazo de nombre coincide con dos personas, salen las dos y el informe lo avisa con
«OJO». Se corrige escribiendo el nombre completo entre comillas:
`--gestor "YESID PEREZ"`.

Si no coincide nadie, no lista ninguna factura: dice quiénes sí tienen y cuántas.

## Cómo se cuentan los días

- Son **días hábiles**, sin sábados, domingos ni festivos.
- **La cuenta del motor:** 15 días hábiles desde la recepción (o desde la radicación de la
  factura, si no tiene recepción). «hoy» quiere decir que hoy es el último día.
- **El VENCE del libro de Cartera**, cuando la glosa lo trae. Cartera cuenta desde el día
  en que llegó y no salta todos los festivos, así que su fecha suele ser uno o dos días
  antes.
- **Manda el que venza primero.** Cuando las dos fechas son distintas, el renglón trae las
  dos: «2 d · vence 09/12 por Cartera, 11/12 por el motor».
- Sin ninguna fecha, queda el plazo guardado en la glosa, y el renglón lo dice.

## Qué dice de cada factura

```
  2 d · vence 09/12 por Cartera, 11/12 por el motor · HUS0000… · FAMISANAR · $ 13.576.765
      escrito: LISTO · marcada respondida · 136 de 136 renglones contestados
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

**Por dónde sale** es lo mismo que arma la ventana de «Marcar radicada»:

| Dice | Sale con un botón de la ventana |
|---|---|
| correo desde el motor (con el Excel, si es SANITAS) | Sí |
| robot de Horus o del SIMED, desde «Marcar radicada» | Sí |
| «Subir a Salud Total», desde «Marcar radicada» | Sí |
| en su plataforma; por correo desde el motor si la plataforma no deja | No |
| robot con el Excel, desde «Radicar respuestas» (COOSALUD, Mutual Ser) | No |
| a mano en su portal | No |
| GENESIS: su robot todavía corre aparte | No |

## El orden

Arriba va la cuenta de cada tramo. Después, las facturas:

1. las que vencen hoy;
2. las de 1 a 3 días hábiles;
3. las de 4 días hábiles o más;
4. las ya vencidas, empezando por las que vencieron hace menos.

Al final, el resumen: cuántas salen con un botón de «Marcar radicada», cuántas se radican
a mano, cómo van los escritos y por dónde salen.

Lo vencido hace mucho no tapa lo que está por vencer: de lo vencido se listan 15, y el
informe dice cuántas más hay. Si hay más facturas que el tope, se quedan por fuera las
vencidas hace más tiempo, y el informe también lo dice.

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
