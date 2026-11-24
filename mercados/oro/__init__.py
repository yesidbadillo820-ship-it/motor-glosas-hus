"""Bot de análisis del oro (XAU/USD).

Junta en un solo informe lo que de verdad mueve el precio del oro —las tasas
de interés reales, el dólar, el miedo en la bolsa, la inflación esperada, lo
que hacen los fondos especulativos— con datos públicos y gratuitos (FRED,
Yahoo, la CFTC), y **mide en la historia** si las reglas que repiten las guías
de trading se cumplen.

Lo que NO hace, y por qué:

- **No predice el precio** ni dice cuándo comprar o vender. Ni las guías ni la
  evidencia académica sostienen que eso se pueda hacer de forma fiable; un
  programa que lo prometiera estaría inventando, con la plata de usted detrás.
- **No opera solo.** No se conecta a ningún bróker. Analiza y prepara; las
  decisiones con dinero las toma una persona (G-47 del registro del auditor).

La IA (Groq, gratis) solo redacta la lectura en español a partir de los
números ya calculados aquí, y una guardia borra cualquier cifra que la IA
escriba y que no salga de los datos. Sin clave de IA, el bot funciona igual.

Uso: ``python -m mercados.oro analizar`` (guía: ``docs/GUIA_BOT_ORO.md``).
"""

#: Se repite en todas las salidas. No es un adorno legal: es la conclusión
#: honesta de lo que este programa puede y no puede decir.
ADVERTENCIA = (
    "Esto explica qué está pasando y mide lo que YA pasó; no predice el precio.\n"
    "No es asesoría de inversión ni una orden de comprar o vender. Con\n"
    "apalancamiento, un movimiento pequeño del oro puede borrar la cuenta."
)
