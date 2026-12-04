### Fase 2 de la normativa: el mapa de defensa de TA, SO, AU y los plazos (02-12)

**El pedido.** Yesid, sobre el plan de normativa (MG-36): «dale, arranca la fase 2».

**Por dónde se empezó.** El plan dice «empezando por las que más plata mueven». La plata
ya estaba medida: el 30-09 Yesid corrió `tools\CONTAR_GLOSAS_POR_FAMILIA.cmd` (90 días).
Entre las glosas con código:

| Familia | Conceptos | Valor |
|---|---|---|
| TA tarifas | 2.078 | $314.467.912 |
| SO soportes | 121 | $250.865.304 |
| AU autorizaciones | 428 | $173.253.459 |

Esas tres son el 90 % de la plata con código. Se armó también el mapa de los **plazos**,
que es de todas las familias.

**Qué es un mapa.** Para cada familia, las seis piezas del plan:

1. qué tiene que probar la entidad;
2. la defensa jurídica, con el texto literal de cada artículo;
3. la defensa administrativa;
4. la defensa clínica;
5. la respuesta a lo que alega la entidad y a su ratificación;
6. cuándo conviene aceptar, que siempre lo decide el auditor.

Y dos cosas más:

- lo que el motor le dice **hoy** a la IA en esa familia, revisado contra el texto de la
  norma;
- los artículos que faltaría cargar para comprobar el resto.

Están como dato en `app/services/mapa_de_defensa.py`. Son 39 citas literales.

**Lo que encontró en el motor.** 27 hallazgos. Los de fondo, que cambian lo que se le
dice a la entidad, van a Jurídica (P-288):

- **La aceptación tácita de la factura.** El art. 2.5.3.4.4.3 del Decreto 780 dice que, si
  la entidad glosa fuera de plazo o no se pronuncia a tiempo sobre la respuesta, la factura
  queda aceptada tácitamente. El texto fijo de la glosa extemporánea (RE9502) ya lo afirma,
  pero apoyado solo en el art. 57 de la Ley 1438. Y el prompt general (regla 8.undecies) le
  prohíbe a la IA decirlo.
- **Autorizaciones.** El módulo AU defiende la falta de respuesta de la entidad como
  «silencio administrativo positivo», con la Res. 2284. Lo que dice la norma está en la Res.
  2335 de 2023: si la entidad no contesta a tiempo, «no podrá formular glosa» por servicio no
  autorizado. Para los servicios posteriores a la urgencia, el art. 2.5.3.2.7 del Decreto 780
  dice «se entenderá como autorizado».
- **Tarifas.**
  - El módulo TA dice que el manual SOAT «opera en ausencia de pacto». El art. 2.5.3.6.1 del
    780 solo lo hace obligatorio en urgencias, tránsito y eventos catastróficos; para lo
    demás es referencia.
  - El prompt general cita la Ley 80 (art. 27, «en los contratos estatales») para el
    equilibrio económico, y las ESE contratan por el derecho privado.
  - La UVB de 2026 aparece con dos fuentes distintas.
- **Soportes.**
  - El módulo SO pide citar el art. 177 de la Ley 100, que dice qué es una EPS.
  - Las plantillas SO-G01, SO-G02 y SO-G04 citan la Res. 3047 de 2008, derogada desde el
    01-04-2026.
- **No hay plantillas AU** en el banco: las de autorización están en SO y CO.

**El documento para validar.** Sale de los mismos datos, con el membrete de SINAC:
`tools/mapa_de_defensa_para_validar.py`. Trae:

- cada mapa con el texto literal de sus artículos;
- un espacio de validación al final de cada mapa;
- las seis preguntas de la P-288.

Es de 26 hojas. Quien firma y a quién va quedaron entre corchetes, porque no se saben
(P-284).

**Lo que no se hizo, a propósito.** Ningún mapa le llega a la IA. Primero lo valida Jurídica
en lo legal y la médica auditora en lo clínico (P-284), y se prueba con un caso real, que
cuesta una llamada a la IA. Tampoco se tocó ningún texto del motor: las correcciones esperan
a Jurídica.

**Cómo se probó.**

- 191 pruebas nuevas en `tests/test_services/test_el_mapa_de_defensa.py`:
  - cada cita está, letra por letra, en su artículo, y la norma rige;
  - cada hallazgo apunta a un texto que de verdad está en el motor; si alguien lo corrige,
    la prueba avisa para marcar el hallazgo como resuelto;
  - ningún mapa le llega a la IA.
- 17 pruebas nuevas en `tests/test_tools/test_mapa_de_defensa_para_validar.py`: el documento
  dice lo mismo que los datos y el Word sale con el membrete.
- El documento se revisó convertido a imagen: el texto no tapa el logo ni el pie.
- Batería: **VERDE**, 35.594 pruebas pasaron y 193 se saltaron, en 14 min 34 s.

#### PENDIENTE

- **P-284, Yesid:** a quién se le entrega el documento para validar (Jurídica del HUS o el
  abogado de SINAC, y la médica auditora), y quién firma la carta.
- **P-288, Jurídica:** las seis preguntas. Mientras no conteste, el motor sigue como está.
- **Probar con un caso real** cada mapa validado: una glosa real por familia, con IA (cuesta
  una llamada cada una). Se pide permiso antes.

#### LO QUE SIGUE

- Seguir la Fase 2 con CO, CL y FA, que son las que siguen en plata.
- Cargar los artículos que los mapas piden y no están: Ley 1751 art. 14, Ley 715 art. 67,
  Ley 100 art. 195, Res. 1995 arts. 11 y 17, entre otros.
- Cuando un mapa esté validado: conectarlo a la IA y grabar su caso real en el juego dorado.

#### CHANGELOG

- `app/services/mapa_de_defensa.py` (nuevo): los mapas de TA, SO, AU y los plazos, como
  dato, con `la_cita_es_literal`, `esta_en` y las preguntas de la P-288.
- `tools/mapa_de_defensa_para_validar.py` (nuevo): el documento para validar, con el
  membrete de `.claude/skills/oficios-sinac`.
- **Pruebas nuevas:** `tests/test_services/test_el_mapa_de_defensa.py` y
  `tests/test_tools/test_mapa_de_defensa_para_validar.py`.
- **Documentos:**
  - `docs/DECISIONES_DEL_AUDITOR.md`: MG-36, P-284 y la P-288 nueva;
  - `docs/PLAN_NORMATIVA_DEL_MOTOR.md`: la sección 14, la fila de la Fase 2 y el punto 8 de
    la sección 10;
  - `PROYECTO.md`: la Fase 2, y el #1369 fusionado.
