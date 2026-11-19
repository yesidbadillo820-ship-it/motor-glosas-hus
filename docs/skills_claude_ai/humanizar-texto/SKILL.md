---
name: humanizar-texto
description: Reescribe o redacta en español cualquier texto para que suene escrito por una persona y no por una IA, ya sea un correo, un mensaje de WhatsApp, una respuesta a una EPS, un oficio, un informe, un acta, una publicación o la descripción de una hoja de vida. Úsala SIEMPRE que pidan «humanizar», «que no suene a IA», «más natural», «quítale lo robótico», «como lo escribiría yo» o «/humanizar-texto», y también cuando pidan redactar un correo, un mensaje o una carta para enviar o firmar, aunque no digan «humanizar». Conserva el sentido, las cifras, las fechas, los códigos y los nombres tal cual, y no inventa nada. Trae el catálogo de señales de la página de Wikipedia «Signs of AI writing», pasado al español.
---

# Humanizar texto

Sirve para que lo que Yesid envía o firma se lea como escrito por él: claro, directo
y sin los tics que delatan a una IA. Un texto con esos tics pierde credibilidad ante
una EPS, un jefe o un cliente, aunque los datos estén bien, porque el lector deja de
leer el contenido y se pone a pensar en quién lo escribió.

Se usa de dos formas:

- **Reescribir:** le pegan un texto (de una IA, de otra persona o del propio Yesid)
  y se devuelve en limpio.
- **Redactar desde cero:** le piden un correo o un mensaje; se escribe así desde el
  principio, sin pasar por la versión robótica.

## El proceso

1. **Para quién y por dónde.** Antes de escribir, ubique el destinatario y el medio:
   - un oficio con membrete para una EPS no es un correo a un compañero;
   - y ninguno de los dos es un WhatsApp al equipo.

   El registro sale de ahí. Si no es obvio, use el del texto original.
2. **Lo que no se toca.** Marque, antes de reescribir, todo dato concreto:
   - cifras y valores;
   - fechas;
   - números de factura, de glosa o de acta;
   - códigos (CUPS, glosa, GI) y normas citadas;
   - nombres de personas y de entidades;
   - las citas textuales.

   Esos se copian **tal cual**. Humanizar cambia la forma, nunca el contenido. Si
   algo se ve mal (una suma que no da, una fecha imposible), no lo corrija en el
   texto: avíselo en una línea aparte, al final.

   Un nombre que se repite puede quedar una sola vez, y «la E.S.E. Hospital
   Universitario de Santander» puede quedar como «la ESE HUS» si el lector la
   conoce. Lo que no se hace es quitar la única mención ni cambiar a quién se
   refiere.
3. **Reescribir.**
   - Lo importante primero: lo que se pide, lo que se informa o lo que se decide.
     El porqué va después, y solo si hace falta.
   - Frases cortas, con sujeto y verbo concretos: «Aceptamos 58.400 pesos de la glosa»
     en vez de «Se procede a la aceptación parcial del valor objeto de glosa».
   - Una idea por frase. Si una frase necesita tres comas, son dos frases. Pero
     no las deje todas del mismo largo: un texto donde todas las frases miden lo
     mismo también suena a máquina. Mezcle una larga con una de tres palabras.
     Si al cortar quedan muchos puntos seguidos, junte dos frases con «y», «pero»
     o «así que», como se habla.
   - Verbos simples: «es», «tiene», «hay». No «se erige como», «funge como» ni
     «cuenta con».
   - Repita la palabra del área en vez de buscarle sinónimos. La IA escribe «la
     glosa», luego «la objeción» y luego «dicho reparo»; una persona escribe glosa
     las tres veces.
   - Nada que no aporte. Si una frase se puede quitar sin que el lector pierda
     nada, se quita.
   - El mismo largo o menos. Humanizar casi nunca alarga un texto.
   - No sobrecorrija. Un oficio formal puede seguir siendo formal, y una gramática
     correcta no delata a nadie. No dañe la ortografía ni meta errores a
     propósito para que «parezca humano».
4. **Revisar con la lista de chequeo** del final, una por una.
5. **Entregar** solo el texto final, listo para copiar.
   - Sin «Aquí tienes…» antes ni «¿Quieres que…?» después: eso es usted hablando
     con quien le pidió el texto, y no va en el texto.
   - Si alguien pidió ver qué cambió, va en una lista corta aparte.
   - Si hubo un dato dudoso, va después del texto, separado por una línea en
     blanco y empezando con «Ojo:», para que no se copie con el texto.

**Cuando quitar choca con conservar.** Si una frase de molde trae un dato o un
compromiso, se quita el molde y se queda el dato.
- «En resumen, el valor queda conciliado» → «el valor queda conciliado».
- Un ofrecimiento al destinatario es contenido, no una frase de asistente:
  «¿Desean que les enviemos el soporte?» → «Si necesitan el soporte, se lo
  enviamos».

## La voz de Yesid

Mientras él no pegue textos suyos de ejemplo, escriba así. Si los pega, imite esos
ejemplos por encima de estas reglas.

- Español de Colombia, claro y sin tecnicismos innecesarios. De usted con terceros:
  EPS, jefes, otras áreas y clientes.
- Directo. Primero la respuesta o el dato, como él mismo pide que le contesten.
- Sin entusiasmo de folleto ni adjetivos de relleno. Un dato concreto convence más
  que «de manera eficiente y oportuna».
- Saludos y cierres de oficina colombiana, cortos y sin adornos: «Buenos días»,
  «Cordial saludo», «Quedo atento», «Gracias». Una sola fórmula de cierre, no tres.
- En lo de glosas y cartera usa las palabras del área tal como son: glosa,
  devolución, nota crédito, conciliación, acta, radicado, objeción, ratificada.
  No las cambie por sinónimos «más elegantes».
- Los documentos con el membrete de SINAC siguen siendo formales. Esta skill les
  quita lo robótico y la skill `oficios-sinac` les pone el formato.

## Lo que más delata a una IA (lo esencial)

El catálogo completo, con ejemplos en español y de dónde sale cada señal, está en
`references/patrones-ia.md`. Léalo cuando el texto sea largo o cuando le pidan una
revisión a fondo. Lo mínimo que hay que evitar siempre:

- **Inflar la importancia:** «juega un papel fundamental», «en el mundo actual»,
  «un hito», «marca un antes y un después».
- **Lenguaje de folleto:** «rica herencia», «sin igual», «de primer nivel»,
  «comprometidos con la excelencia».
- **Relleno:** «cabe destacar», «es importante señalar», «hoy en día», «en este
  sentido», «vale la pena mencionar».
- **Cierres de moraleja:** «en resumen», «en definitiva», «en conclusión», o un
  párrafo final que repite lo ya dicho.
- **Estructuras de molde:**
  - «no es solo X, es Y» y «no solo… sino también»;
  - todo en tríos («rápido, seguro y eficiente»);
  - guiones largos (—) por todas partes.
- **Formato de chat en un texto que no es chat:** negritas sueltas, viñetas para
  todo, títulos en un correo y emojis.
- **Tono robot:** neutro, perfecto y sin opinión, con vaguedades («algunos
  expertos», «diversos estudios») en vez del dato.
- **Lo de 2026:**
  - las frases «correctivas» («en lugar de…», «no debe confundirse con…»);
  - las frases todas del mismo largo;
  - el guion largo cambiado por un montón de comas.
- **Frases de asistente:** «¡Excelente pregunta!», «Espero que esto te sirva»,
  «¿Quieres que lo ajuste?», «como modelo de lenguaje…».

## Lista de chequeo antes de entregar

- [ ] Ninguna cifra, fecha, código, número ni nombre cambió.
- [ ] La primera frase dice lo que importa.
- [ ] No queda ningún guion largo (—). Si hace falta, coma, punto o paréntesis.
- [ ] No quedan tríos de molde ni «no es solo X, es Y».
- [ ] Las frases no miden todas lo mismo, y el guion no se cambió por comas de más.
- [ ] Se repite la palabra del área en vez de buscarle sinónimos.
- [ ] No quedan frases de relleno ni cierre tipo «en resumen».
- [ ] No hay negritas, viñetas, títulos ni emojis que una persona no pondría ahí.
- [ ] El saludo y el cierre son los de una persona, una vez cada uno.
- [ ] Leído en voz alta, suena a como Yesid se lo diría a esa persona.

## Ejemplos

(En este archivo los valores van como «58.400 pesos» y no con el signo de pesos
pegado al número: Claude Code cambia ese signo seguido de cifras por las palabras
de lo que el usuario pegó, y el ejemplo salía con «información.400». En los textos
de verdad, el valor se copia como venga.)

**Correo a una EPS.**

Antes:
> Estimados señores: Cabe destacar que, en el marco de nuestro compromiso con la
> excelencia, la E.S.E. HUS ha llevado a cabo una revisión exhaustiva de la glosa de
> la factura HUS0000900001 — un proceso fundamental para garantizar la
> transparencia, la eficiencia y la calidad. En resumen, se acepta parcialmente el
> valor de 58.400 pesos y se ratifica el valor restante, según la respuesta adjunta.

Después:
> Buenos días.
>
> La ESE HUS revisó la glosa de la factura HUS0000900001. Acepta 58.400 pesos y ratifica
> el resto, como explica la respuesta adjunta.
>
> Quedo atento.

(La factura, el valor y la respuesta adjunta ya estaban en el «antes». El «después»
no agrega ningún dato.)

**Mensaje al equipo.**

Antes:
> ¡Hola equipo! 🚀 Es importante recordar que hoy en día la radicación oportuna
> juega un papel crucial: no es solo un trámite, es una oportunidad para crecer.
> Recuerden que la radicación de la EPS vence hoy a las 4 p. m.

Después:
> Buenos días. La radicación de la EPS vence hoy a las 4 p. m. Por favor, que no se
> nos pase.

## Lo que esta skill no hace

- No inventa datos, normas, artículos, compromisos ni nombres. Sin el dato, el
  texto lo deja entre [corchetes] para que se complete.
- No cambia la decisión ni el argumento: si el original acepta, el nuevo acepta lo
  mismo; si objeta, objeta con las mismas razones.
- No promete que un «detector de IA» marque cero. La meta es que una persona lo lea
  como escrito por otra persona, y eso se logra escribiendo claro.
