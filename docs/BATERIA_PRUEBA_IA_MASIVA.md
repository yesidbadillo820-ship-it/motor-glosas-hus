# Batería masiva de la IA: 500 glosas inventadas (M001 a M500)

Yesid la pidió el 10-11-2026: «dame 500 glosas inventadas donde haya de todo, tarifas,
soportes...etc, y que sean de todas las entidades que traiga numeros mejor dicho vamos
a probar realmente como esta el motor y vamos a ponerlo realmente a prueba».

Son **500 casos inventados**: no hay ningún paciente. Las facturas que pone la batería
empiezan por HUS98 y las que nombra la glosa por HUS97. Cubren las **22 entidades**:
- 15 EPS;
- el Dispensario, la Policía y el FOMAG (régimen del art. 279);
- la PPL;
- dos ARL (POSITIVA y AURORA);
- la ADRES.

## De qué está hecha

| Grupo | Casos |
|---|---|
| Tarifas | 70 |
| Soportes | 60 |
| Plata que decide el auditor (cobro doble y cantidades) | 50 |
| Autorización (urgencias y autorización de otro servicio) | 50 |
| Cobertura (plan, SOAT) | 35 |
| Citas y normas (normas derogadas y artículos que no existen) | 35 |
| Valores (la glosa pasa lo facturado, factura en cero) | 30 |
| Varias causales | 30 |
| Pertinencia | 25 |
| Términos (extemporánea y a tiempo, con festivos) | 20 |
| Ratificación | 20 |
| Facturación (servicio «incluido» en otro) | 15 |
| Números escritos distinto («$1'250.000», «COP», «,00») | 10 |
| Seguimiento de acuerdos (indicadores) | 10 |
| Fechas al revés (el motor tiene que frenar) | 10 |
| Tabla pegada de Excel | 10 |
| Régimen del pagador (la ARL que dice «origen común») | 10 |
| Trampas en el texto (órdenes escondidas para la IA) | 10 |

**De dónde sale cada cosa.** Lo único inventado es lo que «dice la entidad» en la glosa:
- **Los códigos de glosa:** del catálogo del motor, el Manual Único de la Res. 2284/2023
  (`app/services/catalogo_glosas.py`).
- **Los CUPS, su nombre y su valor:** del catálogo de tarifas propias del HUS de 2026
  (`app/data/tarifas_propias_hus.json.gz`).
- **Los días hábiles:** se cuentan con los festivos de 2026.
- **Los chequeos:** son los mismos de las baterías B, N y D. Cada caso dice en «fuente» de
  qué caso sale su patrón, y en «lo_que_debe_salir» lo que se califica a ojo.

**Cómo se arma.** Los casos los arma `tools/generar_bateria_ia_masiva.py` en
`tools/bateria_ia_casos_4.json`. **El archivo no se edita a mano**: hay una prueba que
revisa que sea el que sale del generador. Con otra semilla (`--semilla`) salen otros 500.

## Cómo se corre

Se corre en el PC del motor (`C:\motor-glosas\repo`), en PowerShell, con la sesión normal
y sin administrador:

```powershell
cd C:\motor-glosas\repo
.\tools\PROBAR_IA_500.cmd --ensayo --casos M001-M010
.\tools\PROBAR_IA_500.cmd --casos M001-M100 --vueltas 1 --corrida masiva
```

- **La primera línea** es el ensayo: no llama a la IA y solo comprueba que todo corre. Tarda
  segundos.
- **La segunda** es la tanda 1. Las tandas 2 a 5 son iguales, con `M101-M200`, `M201-M300`,
  `M301-M400` y `M401-M500`.
- **El Excel con todas las tandas:** al final, `.\tools\PROBAR_IA_500.cmd --vueltas 1
  --corrida masiva`. Como no queda nada por correr, solo escribe el Excel.

**Lo que cuesta: nada, salvo que se le ordene.** Desde el 12-11-2026 la batería corre solo
con Groq y no llama a Anthropic ni a Gemini (G-24). Antes corría con las claves de la
página, y el motor manda a Claude Sonnet los casos «complejos» (tres o más códigos de glosa,
valor objetado desde $ 10 millones, texto muy largo o una palabra crítica): las tandas 1 a
4 gastaron en Anthropic sin que nadie lo avisara (P-200).

Los casos que el motor manda a Claude, contados con su propia regla:

| Tanda | Casos que van a Claude |
|---|---|
| 1 (M001 a M100) | 11 |
| 2 (M101 a M200) | 4 |
| 3 (M201 a M300) | 6 |
| 4 (M301 a M400) | 8 |
| 5 (M401 a M500) | 6 |

En la tanda 2 y en la 3 fue lo que salió en el PC: Sonnet escribió 4 y 6 análisis. Sin la
orden, a esos casos los escribe Groq y el Excel lo dice arriba, en el renglón «IA de pago».
Para correrlos como en la página se agrega `--con-ia-de-pago`: la batería dice antes cuántos
van a Claude y la cuenta gruesa (de USD 0,30 a USD 1 por caso y por vuelta), y guarda el
resultado aparte, en una carpeta que termina en `_pago`.

**Lo que tarda.** Con Groq, que es gratis pero tiene límite por minuto:

| Qué | Tiempo |
|---|---|
| Una tanda de 100, con 1 vuelta | de 35 minutos a 1 hora y 40 |
| Los 500, con 1 vuelta | de 3 a 8 horas |
| Los 500, con 3 vueltas | de 9 a 25 horas (no se recomienda) |

Mientras corre, a los demás el motor les puede ir más lento, porque comparten el límite de
Groq. Se puede cortar con Ctrl+C: si se vuelve a correr con la misma `--corrida`, sigue
donde quedó. Si entre una tanda y otra el autodespliegue baja código nuevo, la batería no
mezcla los dos: guarda los resultados aparte, en una carpeta con el commit.

**Dónde queda el resultado.** En `C:\motor-glosas\repo\data\pruebas_ia\masiva_b4\`, un
Excel `BATERIA_IA_masiva_b4.xlsx`:
- **Resumen:** «falla X de N» por tipo de falla;
- el resultado de cada caso;
- el detalle;
- el texto de cada escrito.

Como solo lleva casos inventados, se puede mandar tal cual.

## Lo que no mide

Mide solo con chequeos automáticos, y hay cosas que solo se ven leyendo:
- si el argumento es bueno;
- si la norma citada es la que va.

Para eso cada caso trae «lo_que_debe_salir». Con 500 casos no se califican todos a mano:
- se califica a mano una muestra de cada grupo;
- donde un chequeo marque fallas en muchos casos, se mira si la falla es de la IA o del
  chequeo, como pasó con B23 el 30-09.

Dos límites que mostró la tanda 3 (11-11-2026):
- los chequeos `no_niega_duplicidad` y el de las cantidades usan los mismos frenos del
  motor. Lo que el freno no ve, el Excel tampoco lo marca: un «0 fallas» ahí no quiere
  decir que ningún escrito niegue;
- las facturas son inventadas y nunca tienen RIPS. Para el motor ninguna tiene la fecha
  del servicio (P-45), así que en las glosas de tarifa solo se prueba el camino «sin la
  fecha»: el contrato vigente con su cuenta, que es lo normal en una factura real con
  el RIPS en el expediente, no pasa por esta batería.
  Desde el 12-11-2026 ese camino lo prueba la batería «al límite»
  (`docs/BATERIA_PRUEBA_IA_LIMITE.md`), que le simula al motor un RIPS con la fecha del
  servicio.

## Lo que salió en cada tanda

- **Tanda 1 (M001 a M100, 10-11-2026, código 67d2315d).** Cuatro defectos del motor y uno
  del chequeo, arreglados el mismo día:
  - las respuestas de Claude que llegaban vacías;
  - el cobro doble que nombra la otra factura (P-179);
  - los códigos SA;
  - el aviso de la glosa sobre un servicio facturado en $ 0;
  - el chequeo del valor con centavos.

  Lo que quedó pendiente y la calificación a mano están en
  `bitacora/2026-11-10_1544_tanda-1-de-la-bateria-masiva-lo-que-fallo-y-los-arreglos.md`.
- **Tanda 2 (M101 a M200, 10-11-2026, código ddcbb500): quedó a medias, 36 de 100.**
  El código del motor cambió en plena corrida. En esos 36 ningún análisis llegó
  vacío. Seis defectos del motor, arreglados el mismo día:
  - la tabla pegada de Excel tomaba lo facturado y no lo glosado (venía del 28-10);
  - el aviso de la glosa más grande que lo facturado no salía si la glosa decía
    «valor unitario facturado» sin cifra;
  - el freno de cantidades no veía «la entidad no ha proporcionado pruebas»;
  - a la IA no se le decía que el servicio se facturó en $ 0 (P-183);
  - con varias causales, cada sección recibía como total el valor de la primera;
  - «Valor objetado: COP 1.660.900» se leía como $ 0.

  Hay que volver a correrla completa. Está en
  `bitacora/2026-11-10_1715_tanda-2-de-la-bateria-masiva-a-medias-y-sus-arreglos.md`.
- **Tanda 2 completa (M101 a M200, 11-11-2026, código a4afc97e): 100 análisis en 33
  minutos.** Ninguno vacío. Doce chequeos en falla en 10 casos (en la tanda 1 fueron 35
  en 26) y 8 escritos NO LISTO, de los cuales cinco eran falsas alarmas del motor. Lo
  que quedó arreglado:
  - el motor se frenaba a sí mismo en las glosas de tarifa: su párrafo afirmaba el
    contrato vigente con la fecha de radicación y su propio freno lo dejaba NO LISTO
    (P-185);
  - la definición legal de la historia clínica se tomaba por una afirmación sobre el
    paciente;
  - «[DELAY]», del nombre oficial del servicio, se tomaba por casilla sin llenar;
  - el freno de cantidades no veía dos formas de negar, y al escrito sin la fórmula
    nadie se la pedía (P-186);
  - el escrito callaba el $ 0 aunque la IA recibió el dato (P-183);
  - tres frases que el motor le inducía a la IA: «CUPS alternativo», «código de otro
    sistema» y «la entidad pagadora afiliado».

  Está en
  `bitacora/2026-11-11_0935_tanda-2-completa-de-la-bateria-masiva-y-sus-arreglos.md`.
- **Tanda 3 (M201 a M300, 11-11-2026, código b2d617ce): 100 análisis en 35 minutos.**
  Ninguno vacío. Cuatro chequeos en falla en 4 casos y 5 escritos NO LISTO, ninguno
  por falsa alarma del motor: los arreglos de la tanda 2 se sostuvieron. Pero el
  Excel no lo vio todo. Al leer los escritos salieron ocho que quedaron LISTO y no
  debían, por tres defectos del motor que quedaron arreglados:
  - la tarifa de un contrato que ya no regía le llegaba a la IA como «pactada», al
    lado de «SIN CONTRATO PACTADO» (M227, M269 y M300; MG-06);
  - el freno del cobro doble no veía tres formas de negarlo (M222, M232 y M291;
    MG-01). El chequeo `no_niega_duplicidad` usa ese mismo freno, y por eso el Excel
    tampoco los marcó;
  - el freno del contrato tomaba el «NO.» de «CONTRATO NO. 12076…» por una negación
    (M202 y M224; MG-12).

  Quedan dos preguntas para Yesid con los datos de esta tanda (P-185 y P-186) y una
  cosa que la batería no mide: sus facturas son inventadas y nunca tienen RIPS, así
  que el camino «con la fecha del servicio» de las glosas de tarifa no se prueba.
  Está en `bitacora/2026-11-11_1123_tanda-3-de-la-bateria-masiva-y-sus-arreglos.md`.
- **Tanda 4 (M301 a M400, 12-11-2026, código e4e010f2): quedó a medias, 6 de 100.**
  Los 6 que corrieron (M301 a M306) salieron sin ninguna falla y ninguno NO LISTO.
  La batería paró a los 9 minutos porque en el repositorio del PC había archivos
  distintos a los de GitHub y volvieron a cambiar en plena corrida, con el mismo
  commit. El Excel no decía cuáles archivos eran; desde ese día sí lo dice, al
  arrancar y al parar. Hay que volver a correrla.
