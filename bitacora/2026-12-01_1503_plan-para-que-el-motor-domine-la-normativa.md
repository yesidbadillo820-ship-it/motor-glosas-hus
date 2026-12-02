### Plan para que el motor domine la normativa de salud (01-12)

**El pedido.** Yesid pegó un inventario de normas del sector: las estructurales, las de
2024, 2025 y 2026 hasta el 1 de diciembre, las de otras entidades y 40 temas. Pidió:
«QUIERO QUE HAGAS UN PLAN COMPLETO Y QUE EL MOTOR DE GLOSAS TENGA MUY BIEN CLARO ESTA
NORMATIVA SEPA COMO FUNCIONA COMO CONTRADECILA JURIDICAMENTE Y ARGUMENTATIVAMENTE TENGA UN
BUEN ENFOQUE TANTO CLINICO COMO ADMINISTRATIVO».

**Lo que se hizo.** El plan quedó en `docs/PLAN_NORMATIVA_DEL_MOTOR.md` (MG-36). Antes de
escribirlo, la lista se cruzó con el catálogo de normas del motor, contado en el código ese
día:

- la lista trae 76 normas, y el motor tiene 10, todas verificadas;
- el catálogo tiene 154 entradas, 106 con fuente y fecha de verificación;
- la clasificación quedó así:
  - 26 para responder glosas (nivel A), de las que 9 ya están verificadas;
  - 30 de apoyo (B);
  - 22 de contexto, que no se citan en una glosa (C).
- se agregaron dos que no estaban en la lista: la Res. 2765 de 2025 (el plan de beneficios
  de 2026) y la Circular Externa Conjunta 34 de 2026.

**Lo que trae el plan.**

- La ficha de cada norma. Lleva el estado, los artículos literales con su fuente y para qué
  glosa sirve. También cómo la usa la EPS, cómo se contradice, qué prueba hace falta, qué
  no se debe decir y quién la validó.
- El mapa de defensa por familia de glosa: FA, TA, SO, AU, CO, CL y PE, IN y ME, y los
  plazos.
- Lo clínico: guías y rutas por especialidad. Decide la médica.
- Lo administrativo: plazos, soportes, RIPS y FEV, tarifas, y la norma de la época de la
  factura.
- Seis fases, de la 0 a la 5, con su costo. La Fase 0 no gasta IA del motor.

**Lo que no cuadraba.** Se arregla en la Fase 0.

- La Circular 030 de 2013 está suspendida hasta el 28-02-2027 (Circular Externa Conjunta
  34 de 2026), y el catálogo la da como vigente.
- El Decreto 4747 de 2007 le llega a la IA como vigente en las glosas de autorización.
  Falta comprobar si el Decreto 780 de 2016 lo compiló y lo derogó.
- La explicación del artículo de la Res. 1885 de 2024 es una nota de trabajo de una
  revisión, cortada a la mitad, y la biblioteca de normas la entrega como «aplicación».
- Las familias IN y ME todavía apuntan a la Res. 5269 de 2017, que está derogada. A la IA
  no le llega nada de ella, porque no tiene texto guardado.
- La IA recibe en las glosas de tarifa cuatro normas sin fecha de verificación:
  - la Circular 047 de 2025;
  - la Res. 124 de 2026 del HUS;
  - el artículo 1602 del Código Civil;
  - el artículo 871 del de Comercio.
- La T-313 de 2007 y la sentencia 2018-00154 del Consejo de Estado siguen sin verificar
  (P-49).

**Dos errores del primer borrador, corregidos antes de guardarlo.** Se cotejó cada dato
con el código (mandamiento 2):

- El borrador decía que la Res. 1885 de 2024 y el Decreto 4747 no estaban verificados. Sí
  lo están, desde el 26-08 y el 25-08: su problema es otro, el de arriba.
- Proponía un control nuevo en el revisor de citas para la norma derogada. Ese control ya
  existe (NORMA_DEROGADA): el plan lo amplía a la suspendida, la revocada y la compilada.

**Una cosa de la lista.** Trae marcas como «Gestor Normativo+1» y «minsalud.gov.co+2», que
son las de las fuentes en las respuestas de los buscadores con IA. Parece copiada de una de
esas respuestas. Por eso se toma como punto de partida, y cada dato se verifica antes de
que el motor lo use.

#### PENDIENTE

- **Que Yesid diga quién valida** lo legal (¿Jurídica del HUS o el abogado de SINAC?) y lo
  clínico (¿la médica auditora?), y en qué orden van las familias (P-277).
- **Que diga si se arranca ya la Fase 0.** Es verificar las 17 normas del nivel A que
  faltan y corregir lo de arriba. Son unas horas de trabajo de Claude, sin gastar IA del
  motor, y sale en un PR con el semáforo VERDE.
- La corrección de la Circular 030 en el catálogo, que la bitácora de Medifolios dejó para
  el próximo cambio de código, entra en la Fase 0.

#### LO QUE SIGUE

- La Fase 0, con la palabra de Yesid.

#### CHANGELOG

- Nuevo: `docs/PLAN_NORMATIVA_DEL_MOTOR.md`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-36 y P-277.
- Sin cambios de código.
