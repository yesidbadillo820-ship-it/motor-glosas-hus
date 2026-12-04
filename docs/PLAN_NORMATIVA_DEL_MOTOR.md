# Plan: que el motor domine la normativa de salud (2024–2026)

> **De dónde sale.** Yesid, 01-12-2026, con un inventario de 76 normas y 40 temas del
> sector: «QUIERO QUE HAGAS UN PLAN COMPLETO Y QUE EL MOTOR DE GLOSAS TENGA MUY BIEN
> CLARO ESTA NORMATIVA SEPA COMO FUNCIONA COMO CONTRADECILA JURIDICAMENTE Y
> ARGUMENTATIVAMENTE TENGA UN BUEN ENFOQUE TANTO CLINICO COMO ADMINISTRATIVO» (MG-36 de
> `docs/DECISIONES_DEL_AUDITOR.md`).
>
> **Cómo se usa.** Este archivo es el plan:
>
> - lo que se vaya haciendo queda en la bitácora del día;
> - lo que espera una decisión va a la sección 7 del registro, de donde sale la lista de
>   `PROYECTO.md`;
> - lo legal y lo clínico lo valida una persona antes de que el motor lo use: lo arma
>   Claude y lo decide el auditor (mandamiento 9 de `CLAUDE.md`).
>
> **Lo comprobado y lo que no.** Las cifras del motor se contaron en el código el
> 01-12-2026. Lo que dice cada norma de la lista de Yesid es lo que dice su lista: solo
> está comprobado lo marcado «verificada».

---

## 1. La regla de todo el plan

*Lo propone Claude, a partir de la regla «No inventar» de `CLAUDE.md`:* una norma entra
a los escritos solo después de leerla en una fuente oficial:

- el normograma de la Supersalud;
- el Gestor Normativo de Función Pública;
- la compilación o el PDF del Ministerio de Salud;
- el Diario Oficial.

Cada ficha dice contra qué fuente y en qué fecha se verificó. Lo que no se pueda verificar
no se cita: el escrito dice «no existe evidencia suficiente» antes que inventar.

---

## 2. Lo que el motor ya tiene (01-12-2026)

Es la foto de antes de la Fase 0, salvo la primera fila. Lo que cambió con la Fase 0
está en la sección 11.

| Pieza | Qué hace hoy | Dónde |
|---|---|---|
| Catálogo de normas | 177 entradas: leyes, decretos, resoluciones, circulares, artículos de los códigos, sentencias y acuerdos. 132 tienen fuente y fecha de verificación (antes de la Fase 0: 154 y 106) | `app/services/normativa_completa.py` (`_TODAS_LAS_NORMAS`) |
| Normas por tipo de glosa | Para las familias FA, TA, SO, AU, CO, CL, PE, IN y ME, las normas cuyo texto literal recibe la IA. Las demás reciben la Ley 100 y la Res. 2284 de 2023. Desde la Fase 1, de cada norma van los artículos de la familia, y no va una norma que no regía el primer día de la atención | `normas_relevantes_para_codigo()`, que usa `glosa_ia_prompts.py` |
| Revisor de citas | Marca la norma con fecha futura, la que el catálogo no trae, la derogada según el día de la atención, el artículo que no existe, la cita literal falsa o vacía, el CUPS inexistente y el folio inventado | `app/services/citation_verifier.py` |
| Plan de beneficios 2026 | El Anexo 1 de la Res. 2765 de 2025 (medicamentos y productos nutricionales), leído del escaneo firmado, y el CUM del INVIMA, que da el grupo ATC de cada medicamento. Con eso el motor mira si lo glosado «sin cobertura» está financiado con la UPC (G-60). Desde el 03-12-2026 (tarea 54), también los anexos 2 (procedimientos, por categoría CUPS, con las excepciones de su nota) y 3 (laboratorio clínico, código por código), del mismo escaneo | `app/services/cobertura_pbs.py`, `tools/leer_anexos_res2765.py` |
| Defensas clínicas | Banco de defensas para tecnología de alto costo, con literatura verificable (FDA, NICE, Cochrane, AHA, guías de práctica clínica) | `app/services/defensa_clinica.py` |
| Respuestas de referencia | Ejemplos buenos por tipo de glosa | `banco_respuestas_hus.py`, `few_shot_gold.py` |
| Juego dorado | Casos reales grabados, que se prueban gratis en cada corrida | `tests/golden/casos_glosas.json` |

**Lo que le falta:**

- El catálogo dice si una norma está vigente o derogada, y de las derogadas, por cuál y
  desde cuándo. No tiene dónde decir *suspendida hasta una fecha*, *revocada* o
  *compilada en otra*.
- De las 76 normas de la lista de Yesid tiene 10, todas verificadas.
- 48 entradas del catálogo no tienen fecha de verificación. Cuatro de ellas las recibe la
  IA en las glosas de tarifa:
  - la Circular 047 de 2025;
  - la Res. 124 de 2026 del HUS;
  - el artículo 1602 del Código Civil;
  - el artículo 871 del de Comercio, que también va en las de facturación.
- No tiene, por tipo de glosa, el mapa de cómo se contradice:
  - lo que debe probar la entidad;
  - las defensas jurídica, administrativa y clínica;
  - la prueba que hay que tener.
- Lo clínico solo cubre la tecnología de alto costo.

---

## 3. Lo que salió al revisar

Todo esto se arregla en la Fase 0.

| Norma | Lo que pasa | Qué se hace |
|---|---|---|
| Circular Conjunta 030 de 2013 | Está **suspendida hasta el 28-02-2027** por la Circular Externa Conjunta 34 del 22-10-2026. No hay mesas ni cargues de los dos últimos trimestres de 2026, y los Anexos 1 y 2 de jul-dic 2026 y ene-mar 2027 vencen el 30-04-2027. Claude lo leyó el 01-12-2026 en el normograma de la Supersalud. El catálogo la tiene verificada (28-10-2026), pero como vigente | Anotarle la suspensión |
| Resolución 1732 de 2026 | La lista de Yesid dice que la revocó la Resolución 2080 del 08-09-2026 | Verificarlo; nunca se cita como vigente |
| Resolución 1563 de 2026 | La lista dice que la Resolución 1852 de 2026 suspendió sus efectos | Verificarlo |
| Decreto 4747 de 2007 | La IA lo recibe como vigente en las glosas AU. Sus artículos se verificaron el 25-08-2026, pero contra el texto original. Falta comprobar dos cosas: si el Decreto 780 de 2016 lo compiló y lo derogó, y si después el Decreto 441 de 2022 sustituyó esa parte. El texto verificado de la Res. 1885 de 2024 ya habla del «Decreto número 441 de 2022 incorporado en el Decreto número 780 de 2016» | Si se confirma, el escrito cita el artículo vigente del 780 |
| Resolución 1885 de 2024 | Verificada el 26-08-2026: modifica el artículo 12 («Transitoriedad») de la Res. 2284 de 2023 y fija desde cuándo rige para cada grupo de prestadores. Pero la explicación de su artículo es una nota de trabajo de una revisión, cortada a la mitad («Fui yo mismo a la fuente oficial y NO pude refutar el hallazgo…»). La biblioteca de normas (`biblioteca_normas.py`) la entrega como «aplicación» del artículo | Cambiarla por la explicación de verdad |
| Resolución 5269 de 2017 | Está derogada, y el catálogo lo sabe. Pero las familias IN y ME todavía la tienen en su lista. A la IA no le llega nada, porque no tiene texto guardado | Cambiarla por la norma vigente |
| Sentencia T-313 de 2007 y sentencia 2018-00154 del Consejo de Estado | Según P-49 (13-10-2026), el catálogo trae frases literales de las dos sin verificar, y el revisor de citas las da por buenas. Siguen sin fecha de verificación | Buscar sus textos oficiales. Si no aparecen, quitar la frase lo deciden Yesid o Jurídica (P-49) |
| Resoluciones 2275 de 2023 y 2718 de 2024 | Las derogaron la 948 de 2026 y la 2765 de 2025. El catálogo ya lo sabe. La lista de Yesid trae la 2718 sin decirlo | Nada |

---

## 4. La lista de Yesid, clasificada

Se clasifica por **para qué le sirve al motor**:

- **A · Responder glosas.** Facturación, RIPS, soportes, glosas y devoluciones, acuerdos
  de voluntades, tarifas, cobertura, lo no financiado con UPC, urgencias, autorizaciones,
  historia clínica, codificación y cartera. Llevan ficha completa: artículos literales y
  mapa de defensa.
- **B · Apoyo.** Calidad, habilitación, derechos del paciente, rutas de atención y
  programas clínicos. El motor las usa en las glosas de pertinencia y calidad, o para
  contestar el argumento de la entidad. Llevan ficha con los artículos que se usan.
- **C · Contexto.** Salud pública, ambiental, infraestructura y gestión territorial.
  Entran al catálogo con su vigencia y una línea, para que el motor las reconozca y
  **no** las cite en una glosa.

Cómo leer las tablas:

- la columna «Tema» es la de la lista de Yesid;
- «En el motor» dice si la norma ya está en el catálogo;
- lo que agregó Claude, que no estaba en la lista, va marcado «agregada».

**Cuántas son.** Nivel A: 25, que son 23 de la lista y las 2 agregadas. Nivel B: 31.
Nivel C: 22. Antes de la Fase 0 estaban verificadas 9 de las 25; después, las 25. La
Res. 220 de 2024 pasó del A al B al leerla: es un reporte de las entidades territoriales.

### 4.1 Normas estructurales (10)

| Norma | Tema | En el motor | Nivel |
|---|---|---|---|
| Ley 100 de 1993 | Sistema de Seguridad Social Integral | Sí, verificada (el motor usa su art. 168, atención inicial de urgencias) | A |
| Ley 715 de 2001 | Competencias y recursos de salud de las entidades territoriales | Sí, verificada | B |
| Ley 1122 de 2007 | Organización y funcionamiento del SGSSS | Sí, verificada | A |
| Ley 1438 de 2011 | Fortalecimiento del SGSSS | Sí, verificada (su art. 57 es el trámite de glosas) | A |
| Ley Estatutaria 1751 de 2015 | Derecho fundamental a la salud | Sí, verificada | A |
| Decreto 780 de 2016 | Decreto Único Reglamentario del sector, en su versión integrada | Sí, verificada (solo dos artículos) | A |
| Ley 1949 de 2019 | Fortalecimiento de la Supersalud | No | B |
| Ley 1966 de 2019 | Transparencia y eficiencia del sistema | No | B |
| Ley 2015 de 2020 | Historia clínica electrónica interoperable | Sí, verificada (Fase 0) | A |
| Ley 2294 de 2023 | Plan Nacional de Desarrollo 2022-2026 | Sí, verificada | B |

### 4.2 Expedidas en 2024 (31)

| Norma | Tema | En el motor | Nivel |
|---|---|---|---|
| Resolución 220 de 2024 | Reporte de facturación de urgencias de población migrante no afiliada | Sí, verificada (Fase 0): es un reporte de departamentos y distritos, no una regla de pago | B |
| Resolución 627 de 2024 | Transitoriedad de la facturación y los soportes de cobro | Sí, verificada (Fase 0): su art. 12 lo volvió a cambiar la 1885 de 2024 | A |
| Resolución 636 de 2024 | Transitoriedad de los acuerdos de voluntades | Sí, verificada (Fase 0): modifica la Res. 2335 de 2023 | A |
| Resolución 1884 de 2024 | Modifica el RIPS como soporte de la FEV | Sí, verificada (Fase 0): derogada desde el 14-05-2026 (art. 23 de la 948 de 2026) | A, para facturas de su época |
| Resolución 1885 de 2024 | Modifica soportes de cobro, devoluciones, glosas y respuestas | Sí, verificada (ver la sección 3) | A |
| Resolución 1886 de 2024 | Modifica los procedimientos técnicos de los acuerdos de voluntades | Sí, verificada (Fase 0) | A |
| Resolución 227 de 2024 | Metodología de presupuesto máximo | Sí, verificada (Fase 0): es la de la vigencia 2023 | A, para 2023 |
| Resolución 740 de 2024 | Acceso y reporte de tecnologías no financiadas con UPC | Sí, verificada (Fase 0): **derogada desde el 06-11-2026** (Res. 1816 de 2026) | A, para lo anterior |
| Resolución 641 de 2024 | Servicios y tecnologías excluidos de la financiación pública | Sí, verificada (Fase 0): **derogada desde el 20-04-2026** (Res. 695 de 2026, también cargada) | A, para lo anterior |
| Resolución 1442 de 2024 | Adopta la CIE-11 y la transición desde la CIE-10 | Sí, verificada (Fase 0): hasta 36 meses de transición, con codificación dual | A |
| Resolución 2718 de 2024 | Servicios y tecnologías financiados con UPC | Sí, verificada: rigió en 2025 y la derogó la 2765 de 2025 | A, para servicios de 2025 |
| Resolución 2717 de 2024 | Valor de la UPC para 2025 | No | B |
| Resoluciones 158 y 1425 de 2024 | Aclaraciones y cambios de la UPC 2024 | No | B |
| Resoluciones 87 y 1367 de 2024 | Habilitación de las redes integrales de prestadores (RIPSS) | No | B |
| Resolución 1440 de 2024 | Estatuto de contratación de las ESE | No | B |
| Decreto 1409 de 2024 | Atención Primaria en Salud (modifica el 780) | No | B |
| Resolución 207 de 2024 | Programa de Tamizaje Neonatal | No | B |
| Resolución 184 de 2024 | Política de Dispositivos Médicos | No | B |
| Resolución 100 de 2024 | Planeación Integral para la Salud (deroga la 1536 de 2015) | No | C |
| Resoluciones 1443, 1964 y 2237 de 2024 | Cambio climático; enfoque diferencial étnico; cultura de la seguridad social | No | C |
| Resoluciones 980 y 400 de 2024; Decreto 745 de 2024 | Riesgo de las ESE 2024; proyectos de infraestructura; la extinta ESE Francisco de Paula Santander | No | C |
| Resoluciones 591, 560, 1197 y 1235 de 2024 | Residuos; radiofármacos; certificación de discapacidad; cuidado menstrual de personas privadas de la libertad | No | C |

### 4.3 Expedidas en 2025 (17)

| Norma | Tema | En el motor | Nivel |
|---|---|---|---|
| Decreto 228 de 2025 | Reglamenta el SIIFA (el motor ya tiene su robot) | Sí, verificada (Fase 0) | A |
| Resolución 67 de 2025 | Presupuestos máximos para lo no financiado con UPC | Sí, verificada (Fase 0) | A |
| Resolución 1888 de 2025 | Resumen Digital de Atención (RDA), para la interoperabilidad de la historia clínica | Sí, verificada (Fase 0) | A |
| Resolución 2765 de 2025 · *agregada* | Servicios y tecnologías financiados con UPC desde el 1-1-2026 (deroga la 2718 de 2024) | Sí, verificada, con sus anexos 1, 2 y 3 (ver la sección 2) | A |
| Decreto 858 de 2025 | Modelo de Salud Preventivo, Predictivo y Resolutivo (sustituye la Parte 11 del Libro 2 del 780) | No | B |
| Resolución 465 de 2025 | Modifica la Res. 3100 de 2019 (habilitación) | No (la 3100 sí está, verificada) | B |
| Resolución 1788 de 2025 | Rehabilitación en salud | No | B |
| Resolución 309 de 2025 | Asentimiento y consentimiento informado de niños, niñas y adolescentes | No | B |
| Ley 2460 de 2025 | Salud mental (modifica la Ley 1616 de 2013) | No (la 1616 sí está, verificada) | B |
| Resolución 1809 de 2025 | Gestores farmacéuticos y operadores logísticos | No | B |
| Decretos 351 y 527 de 2025 | Salud rural; EPS contributivas con afiliados del subsidiado | No | C |
| Resoluciones 1597, 1789, 401, 453 y 1786 de 2025 | PIC; regiones funcionales; migrantes; infraestructura y dotación; asbesto | No | C |
| Ley 2518 de 2025 | Salud mental con participación comunitaria | No | C |

La parte E de 2025 de su lista no trae normas sino temas. Están en las filas de arriba y
en el mapa de la sección 6:

- SIIFA, RIPS y FEV;
- glosas, devoluciones y respuestas;
- interoperabilidad de la historia clínica;
- reportes de EPS e IPS;
- control de las negaciones de servicios.

### 4.4 Expedidas en 2026, hasta el 01-12 (18)

| Norma | Tema | En el motor | Nivel |
|---|---|---|---|
| Resolución 948 de 2026 | RIPS como soporte de la FEV; deroga las Res. 2275 de 2023 y 558 y 1884 de 2024 | Sí, verificada | A |
| Circular Externa Conjunta 34 de 2026 · *agregada* | Suspende la Circular 030 hasta el 28-02-2027 | Sí, verificada (Fase 0) | A |
| Resolución 1816 de 2026 | Acceso, prescripción, suministro, verificación, control y pago de lo no financiado con UPC | Sí, verificada (Fase 0) | A |
| Resolución 2493 de 2026 | Plazos del reporte de giro directo y del pago con presupuestos máximos | Sí, verificada (Fase 0): modifica la Res. 1809 de 2026; surte efectos desde el 03-05-2027 | A |
| Resolución 1799 de 2026 | Modifica el RDA | Sí, verificada (Fase 0) | A |
| Resolución 1732 de 2026 | Habilitación; según la lista, revocada por la 2080 de 2026 | Sí, verificada (Fase 0): revocada desde el 08-09-2026 | B, para no citarla |
| Resolución 2080 de 2026 | Revoca la 1732 de 2026 | Sí, verificada (Fase 0) | B |
| Resolución 1058 de 2026 | Política Nacional de Calidad en Salud 2026-2035 | No | B |
| Resolución 1642 de 2026 | Carta de derechos y deberes, encuesta de experiencia del usuario y transparencia | No | B |
| Resolución 1812 de 2026 | Recién nacidos y niños con prematurez o bajo peso al nacer | No | B |
| Resolución 1575 de 2026 | IVE y ruta materno-perinatal | No | B |
| Decreto 379 de 2026 | Modifica el art. 3.2.7.5 del Decreto 780 (de qué trata, por verificar) | No | B |
| Resoluciones 611 y 2483 de 2026 | Permanencia en el régimen subsidiado | No | B |
| Resoluciones 1563 y 1852 de 2026 | Reporte de alto costo y la suspensión de sus efectos | Sí, verificadas (Fase 0): la 1563, suspendida hasta el 14-02-2027 | B |
| Resolución 1020 de 2026 | Categorización del riesgo de las ESE 2026 | No | C |
| Resoluciones 995 y 929 de 2026 | Equipos médicos de emergencia; piscinas | No | C |

### 4.5 Otras entidades y los 40 temas

- **Supersalud** (circulares e instrucciones), **ADRES** (reconocimiento, giro, recobros,
  auditoría) y **Ministerio de Salud** (circulares y lineamientos) entran al nivel A
  cuando tocan facturación, glosas, pagos o cobertura; las demás, al B o al C.
- **INVIMA** (registros, alertas) entra al nivel B: sirve en las glosas de medicamentos y
  dispositivos. El motor ya usa su CUM para saber el grupo ATC de un medicamento.
- **INS, Ministerio del Trabajo, Ministerio de Ambiente y Función Pública** van al nivel
  C. La excepción son los riesgos laborales, que entran al A por las glosas de ARL.
- **Los 40 temas** se usan como índice del catálogo: cada norma lleva su tema, y el motor
  puede contestar «¿qué norma rige X?» desde «Normas».
  - Los temas 26 a 31 son el corazón del motor: contratación, FEV y RIPS, cartera, glosas
    y devoluciones, UPC y presupuestos máximos, giro directo, IVC.
  - Los temas 6 a 13 son el apoyo de lo clínico: seguridad del paciente, historia
    clínica, consentimiento, urgencias, referencia y rutas.

---

## 5. La ficha de cada norma

Cada norma del nivel A y B lleva esta ficha. Es **dato**, no una regla de texto nueva:
así lo pide la regla de las redes de `CLAUDE.md`. Se suma a lo que el catálogo ya guarda:
vigente, derogada por, derogada desde, verificada, notas y artículos.

| Campo | Qué guarda |
|---|---|
| Identificación | Número, fecha, quién la expide, Diario Oficial |
| Qué regula | En dos o tres líneas, para el auditor |
| Estado | Vigente / modificada / derogada / suspendida hasta una fecha / revocada / compilada en otra; **por cuál norma** y desde cuándo |
| Artículos que se usan | El texto literal de cada artículo que el motor puede citar, con la fuente y la fecha de verificación |
| Para qué glosas sirve | Los códigos de la Res. 2284 de 2023 (familias y causales) |
| Cómo la usa la entidad | El argumento típico de la EPS cuando la invoca |
| Cómo se contradice | El contraargumento de la IPS, con sus artículos |
| Qué prueba hay que tener | Lo clínico (historia clínica, epicrisis, órdenes) y lo administrativo (radicado, autorización, contrato, RIPS) |
| Qué no se debe decir | Usos equivocados frecuentes; por ejemplo, la Circular 030 no sirve para defender una glosa |
| Validada por | Quién la revisó (Jurídica, médica auditora) y cuándo |

**El revisor de citas ya marca la norma derogada** (NORMA_DEROGADA):

- en ALTA si el escrito se apoya en ella y el día de la atención ya no regía;
- en MEDIA si no se sabe la fecha o si se prestó cuando regía.

Hoy solo sabe de derogadas. Con el «estado» de la ficha, el mismo control cubre la
suspendida, la revocada y la compilada en otra, sin una red nueva.

---

## 6. El mapa de defensa por tipo de glosa

Para cada familia de causales de la Res. 2284 de 2023, el motor tendrá seis cosas:

1. **Qué tiene que probar la entidad** para que la glosa se sostenga.
2. **La defensa jurídica**: normas y artículos que la contradicen.
3. **La defensa administrativa**: plazos, radicación, soportes, contrato, RIPS.
4. **La defensa clínica**, cuando aplica: historia clínica, guías y pertinencia.
5. **La respuesta al argumento típico de la entidad** y a su ratificación.
6. **Cuándo conviene aceptar.** No toda glosa se pelea; aceptar o no lo decide el
   auditor.

Punto de partida. La columna del medio es la foto de antes de la Fase 1; lo que cambió
está en la sección 12. La columna de la derecha sale de la lista de Yesid y todavía no está
verificada, salvo donde se dice: nada de eso entra al motor sin pasar por las fases 0 y 1.

| Familia | Lo que la IA recibe hoy | Lo que suma este plan |
|---|---|---|
| **FA** facturación | Res. 1995 de 1999, Res. 2284 de 2023, C. de Comercio art. 871 (sin verificar) | Res. 948 de 2026 (ya verificada, hoy no va en esta lista), Res. 627 de 2024, CIE-11 (Res. 1442 de 2024) |
| **TA** tarifas | C. Civil art. 1602 y C. de Comercio art. 871, sin verificar; Circular 047 de 2025 (SOAT 2026), sin verificar; las tarifas del HUS: Res. 054 de 2026 (verificada) y Res. 124 de 2026 (sin verificar) | Acuerdos de voluntades: Decreto 441 de 2022 (ya verificado, hoy no va en esta lista), Res. 1886 y 636 de 2024; contratación de las ESE (Res. 1440 de 2024) |
| **SO** soportes | Res. 1995 de 1999, Res. 866 de 2021, Res. 2284 de 2023 | Res. 1885 de 2024 (ya verificada), Res. 948 de 2026, RDA (Res. 1888 de 2025 y 1799 de 2026), Ley 2015 de 2020 |
| **AU** autorizaciones | Ley 100, art. 168 (urgencias); Decreto 4747 de 2007 (ver la sección 3) | Res. 220 de 2024 (urgencias de migrantes), Ley 1751 (continuidad), el trámite de autorización del 780 vigente |
| **CO** cobertura | Ley 1751, Res. 2765 de 2025 y lo que el motor encontró en sus anexos 1, 2 y 3 (los dos últimos desde el 03-12-2026), T-760 de 2008 | Lo no financiado con UPC (Res. 740 de 2024, Res. 1816 de 2026); presupuestos máximos (Res. 227 de 2024, Res. 67 de 2025, Res. 2493 de 2026); exclusiones (Res. 641 de 2024); el Anexo 4 de la 2765 (medicamentos de los programas especiales de salud pública) |
| **CL y PE** pertinencia | Ley 1751 (art. 17, autonomía), T-171 de 2018, Res. 1995 de 1999 | Guías de práctica clínica; rutas integrales de atención; Política de Calidad (Res. 1058 de 2026); salud mental (Ley 2460 de 2025); prematurez (Res. 1812 de 2026); materno-perinatal (Res. 1575 de 2026); rehabilitación (Res. 1788 de 2025); consentimiento de menores (Res. 309 de 2025) |
| **IN y ME** | IN: Decreto 780, C. de Comercio art. 871, Res. 5269 de 2017 (derogada). ME: Ley 1751, Res. 5269 de 2017 | Cambiar la 5269 por la vigente (Fase 0); después, su mapa |
| **Plazos**, en todas (extemporaneidad, ratificación, levantamiento) | Ley 1438, art. 57; Res. 2284 de 2023 | Las fechas de transición de la Res. 1885 de 2024 (ya verificada) y, en facturas viejas, la norma de su época |
| **Las demás familias** | Ley 100 y Res. 2284 de 2023, por defecto | Su mapa, en la Fase 2 |

**Cómo se valida un mapa antes de que el motor lo use:**

1. Claude lo arma con artículos literales verificados.
2. Jurídica lo revisa en lo legal, y la médica auditora en lo clínico.
3. Se prueba con casos armados y con un caso real (mandamiento 12).
4. El caso real se graba en el juego dorado.

---

## 7. Lo clínico y lo administrativo, en el escrito

**Lo clínico** (glosas CL, PE y la parte clínica de CO y AU):

- La prueba es la historia clínica: cada afirmación clínica apunta al folio o la página
  del soporte (el motor ya nombra el archivo y la página).
- La pertinencia se argumenta con la guía de práctica clínica o la ruta del Ministerio
  que aplica, no con la «autonomía médica» sola. El banco de defensas ya lo hace con la
  tecnología de alto costo.
- `defensa_clinica.py` se amplía por especialidad, empezando por las que más se glosan
  en el HUS: urgencias y triage, UCI, neonatos y prematurez, materno-perinatal, salud
  mental y rehabilitación.
- En la transición de la CIE-10 a la CIE-11 (Res. 1442 de 2024, por verificar), el motor
  revisa que el diagnóstico de la factura y el del RIPS sean coherentes.
- La decisión clínica es de la médica auditora: el motor la deja lista, no la toma por
  ella (mandamiento 9).

**Lo administrativo** (glosas FA, TA, SO, AU y los plazos):

- Plazos en días hábiles, con festivos, para glosar, responder, ratificar y radicar.
- Soportes por tipo de servicio, según el anexo vigente.
- RIPS y FEV según la Res. 948 de 2026, con el CUV.
- Tarifa del contrato o, sin contrato, la norma de tarifas que rija (SOAT/UVB 2026).
- Para las facturas viejas, la norma que regía cuando se prestó el servicio. Por eso
  importan las transitorias (Res. 627 y 636 de 2024) y las derogadas de su época.

---

## 8. Que no se quede viejo

- Cada ficha dice cuándo se verificó. Una herramienta de solo lectura revisa una vez al
  mes las fuentes oficiales y avisa qué norma del catálogo cambió de estado: derogada,
  modificada, suspendida o revocada.
- El aviso sale en «Diagnóstico» y en la bitácora. **Ninguna ficha cambia sola**: la
  cambia una sesión con su verificación.
- Una norma nueva que toque facturación, glosas o pagos entra primero como «por
  verificar», y no se cita hasta tener ficha.

---

## 9. Fases, orden y costo

| Fase | Qué se hace | Costo | Cómo se da por hecha |
|---|---|---|---|
| **0 · Verificar y corregir** | Verificar contra la fuente oficial las 17 del nivel A que faltan y lo de la sección 3. Agregar el «estado» al catálogo y enseñárselo a NORMA_DEROGADA. Corregir la Circular 030, el Decreto 4747, la nota de la Res. 1885 y la Res. 5269 de IN y ME. Verificar las cuatro que la IA recibe en tarifa | Unas horas de trabajo de Claude y consultas web; **no gasta IA del motor** | **Hecha el 01-12-2026** (ver «Resultado de la Fase 0») |
| **1 · Fichas del nivel A** | Artículos literales, estado y para qué glosa sirve. Conectarlas a `normas_relevantes_para_codigo` | Igual que la 0 | **Hecha el 01-12-2026** (ver «Resultado de la Fase 1») |
| **2 · Mapa de defensa** | Las seis piezas de la sección 6 por familia, empezando por las que más plata mueven | Trabajo de Claude, más la revisión de Jurídica y de la médica | Validado por ellas y probado con un caso real por familia (con IA: cada caso real cuesta una llamada). **En curso desde el 02-12-2026**: las seis familias en borrador (ver «La Fase 2, primera parte» y «segunda parte») |
| **3 · Lo clínico** | Defensas por especialidad, guías y rutas, coherencia CIE-10/CIE-11 | Igual que la 2 | Validado por la médica |
| **4 · Niveles B y C** | Fichas cortas: vigencia y para qué sirve, o «no se cita en glosas» | Bajo | Catálogo completo |
| **5 · Vigilancia** | La revisión mensual de vigencias | Bajo | Primer aviso real |

Cada fase lleva:

- su propio PR, con el semáforo en VERDE (`bash scripts/verificar.sh`);
- su bitácora;
- lo que corresponda en `docs/DECISIONES_DEL_AUDITOR.md`.

---

## 10. Lo que decide Yesid

1. **Quién valida** (P-284). Lo legal, ¿Jurídica del HUS o el abogado de SINAC? Lo clínico, ¿la
   médica auditora? Sin esa validación, los mapas de la fase 2 no se activan en el
   motor.
2. **El orden de las familias** en la fase 2 (P-284). *Lo propone Claude:* por la plata glosada
   de cada familia en el motor. La tabla sale del PC con una consulta de solo lectura.
3. **Lo que queda abierto de P-49:** la T-313 de 2007 y la sentencia 2018-00154 del
   Consejo de Estado. La Circular 030, que era la otra parte de P-49, se verificó el
   28-10-2026.
4. **El reporte de la Circular 030** (punto 3 de lo de Medifolios) sigue esperando sus
   tres respuestas: `bitacora/2026-12-01_1203_medifolios-frente-al-motor-de-glosas.md`.
5. **P-285, para Jurídica:** si el motor pasa a citar el número que rige hoy en lugar del
   Decreto 4747 (arts. 11, 21, 22 y 23), el Decreto 887 y la Ley 1438, art. 126.

6. **También en P-285:** la plantilla FA-G02 del banco cita el art. 14 de la Res. 2275 de
   2023, derogada desde el 14-05-2026; y desde qué fecha se le da a la IA la Res. 948 de
   2026, que cuenta los plazos desde que se expide la factura.
7. **Y en P-285, desde el Decreto 780 (sección 13):**
   - si el Decreto 1082 de 2015 le aplica al HUS, que como ESE contrata por el derecho
     privado;
   - las plantillas SO-G03 y CO-G02, que citan el art. 2.5.3.2.6 del 780 para la urgencia
     sin autorización;
   - la plantilla FA-G09, que le pone al Decreto 441 de 2022 un número del 780.
8. **P-288, para Jurídica:** lo que la Fase 2 encontró en lo que el motor le dice a la IA en
   TA, SO, AU y los plazos (sección 14). Son seis preguntas; la primera, la aceptación tácita
   de la factura, toca a todas las familias.
9. **P-290, para Jurídica:** lo mismo en CO, CL y FA (sección 15). Son siete preguntas; la
   que más pesa en plata es la del orden de cobertura en los accidentes de tránsito (CO4601).
---

## 11. Resultado de la Fase 0 (01-12-2026)

Yesid: «dale, arranca la fase 0». Hecha el mismo día. El detalle está en
`bitacora/2026-12-01_1546_fase-0-de-la-normativa-el-catalogo-verificado-y-corregido.md`.

- **El estado de cada norma, como dato** (`estado_de_la_norma()`):
  - vigente, derogada o revocada;
  - suspendida hasta una fecha: vuelve a regir sola al pasar la fecha;
  - compilada en otra norma.

  El revisor de citas avisa la suspendida en «media», y la biblioteca muestra el estado.
- **Lo de la sección 3:**
  - la Circular 030 quedó suspendida hasta el 28-02-2027;
  - la 1732 de 2026, revocada; la 1563 de 2026, suspendida;
  - el Decreto 4747, compilado: qué se cita en su lugar va a Jurídica (P-285);
  - la Res. 1885, con su art. 1 y sin la nota de trabajo;
  - las familias IN y ME, con la Res. 2765 de 2025;
  - la T-313 de 2007 y la sentencia 2018-00154 del Consejo de Estado no se encontraron
    en la fuente: siguen en P-49.
- **Normas nuevas:** 23, todas verificadas. Son las 17 del nivel A, la 695 y la 1809 de
  2026, la 1732 y la 2080, la 1563 y la 1852, y la Circular Conjunta 34.
- **Lo que la lista traía distinto:**
  - la Res. 740 de 2024 está derogada desde el 06-11-2026;
  - la 641 de 2024, desde el 20-04-2026;
  - la 227 de 2024 es del presupuesto de 2023;
  - la 220 de 2024 es un reporte territorial;
  - la 2493 de 2026 cambia la 1809 de 2026.
- **Textos literales:** se cotejaron letra por letra los artículos que la IA recibe. Se
  corrigieron los que no eran literales: Ley 1751 arts. 2 y 15, Ley 1438 art. 126, Ley
  1122 art. 13, Ley 1164 arts. 26 y 35, Decreto 4747 arts. 11 y 23, Decreto 887 art. 1,
  Decreto 4725 art. 35 y Código de Comercio art. 871.
- **Notas de trabajo:** 18 explicaciones de artículos eran notas de una revisión vieja.
  Se pasaron a un campo aparte.
- **Tarifa:** el Código Civil art. 1602 coincide letra por letra. La Circular 047 de
  2025 y la UVB de 2026 quedaron verificadas. La Res. 124 de 2026 del HUS espera el acto
  firmado.

---

## 12. Resultado de la Fase 1 (01-12-2026)

Yesid, 01-12-2026: «dale, arranca la fase 1». El detalle está en la bitácora del día.

- **Las fichas.** 71 artículos de 20 normas del nivel A, con el texto literal del
  normograma de la Supersalud, cotejado. Cada artículo trae su título, para qué sirve en
  una glosa y, si se le da a la IA, para qué familias (`familias`). La Res. 2284 de 2023
  quedó completa: sus 13 artículos.
- **Lo que recibe la IA:**
  - de cada norma, los artículos de la familia de la glosa: la SO, los arts. 3 y 4 de la
    2284; la FA, el 4; la devolución, el 5 y el 6; la AU, los arts. 8 y 9 de la Res.
    2335 de 2023;
  - cuando lo que importa está al final del artículo, la ficha dice qué pedazo literal
    le llega (`pedazo_para_la_ia`). Es el caso del «no podrá formular glosa» de la 2335;
  - no le llega una norma que no regía el primer día de la atención (`rige_el_dia`; sin
    fecha, la de hoy): una CO de 2025 recibe la Res. 2718 de 2024, y una de 2026, la
    2765 de 2025. La AU recibe la 2335 desde el 01-02-2025 (grupo 1).
- **El revisor de citas.** Mira lo que la cita le atribuye a un artículo cargado. Si no
  trae ni una palabra de su texto, avisa en «baja» y no frena el escrito.
- **Medido:**
  - en el juego dorado (27 papeles) y en los 11 dictámenes con defectos, nada cambia;
  - en los 282 escritos y plantillas guardados en el repositorio cambian 4, todos para
    bien. Tres citas literales verdaderas dejan de salir como falsas; una es la de la
    plantilla FA-G02. Y sale un aviso cierto sobre el art. 20 del Decreto 4747.
- **Lo que no se conectó:** la Res. 948 de 2026 (P-285) y las del nivel A que no son de
  una familia de glosa (RDA, SIIFA, presupuestos máximos, CIE-11). Están en la
  biblioteca y en el revisor de citas.

---

## 13. El Decreto 780 y la Ley 100 (01-12-2026)

Yesid, 01-12-2026: «dale, arranca lo del decreto 780 y la ley 100». Eran los dos
pendientes de la Fase 1. El detalle está en la bitácora del día.

- **El número con puntos.** El revisor de citas leía «EL ARTÍCULO 2.5.3.4.10 DEL DECRETO
  780 DE 2016» como «artículo 2», sin la norma, y la cita no se revisaba. Ahora lee el
  número entero, de cuatro a siete partes. «6.1» o «9.1.3» siguen siendo numerales.
- **Los artículos del 780, literales.** 30 artículos, del normograma de la Supersalud,
  entre ellos:
  - los de soportes, aceptación tácita, título valor e intereses de mora (2.5.3.4.4.x y
    2.5.3.4.5.x);
  - la verificación de derechos (2.5.3.1.1);
  - la urgencia (2.5.3.2.2, 2.5.3.2.3, 2.5.3.2.6 y 2.5.3.2.7);
  - las tarifas SOAT (2.5.3.6.1).

  El 2.5.3.4.10 y el 2.5.3.4.12 no existen hoy: son de la numeración de antes del Decreto
  441 de 2022. Ninguna familia recibe un artículo nuevo del 780; eso es de la Fase 2.
- **El Decreto 1082.** El motor citaba el art. 2.2.1.2.1.5.7 para el proveedor exclusivo,
  y no existe. Se cambió por el 2.2.1.2.1.4.8, cotejado.
- **La Ley 100.** A la IA solo le llega el art. 168, cuando la urgencia viene al caso. El
  177 (qué es una EPS) le llegaba a toda AU, devolución y SA, y el 178 a la AU que no
  habla de autorización.
- **Medido:**
  - en el juego dorado y en los 11 dictámenes con defectos, nada cambia;
  - en los 282 escritos y plantillas salen 2 avisos nuevos en «baja», los dos ciertos;
  - en 12 glosas de muestra, la IA recibe lo mismo, salvo el 177 y el 178.
- **Lo que va a Jurídica:** sección 10, punto 7.

---

## 14. La Fase 2, primera parte (02-12-2026)

Yesid, 02-12-2026: «dale, arranca la fase 2». El detalle está en la bitácora del día.

- **El orden.** Por la plata (sección 9). Sale de la medición del 30-09-2026 con
  `tools\CONTAR_GLOSAS_POR_FAMILIA.cmd`: entre las glosas con código, TA ($314M), SO ($251M)
  y AU ($173M) son el 90 % de la plata. Va también el mapa de los plazos, que es de todas las
  familias.
- **Los mapas** son dato (`app/services/mapa_de_defensa.py`), con las seis piezas de la
  sección 6 y dos más:
  - lo que el motor le dice hoy a la IA en esa familia, revisado contra el texto verificado;
  - los artículos que faltaría cargar para comprobar el resto.

  Tienen 39 citas literales, y una prueba comprueba que cada una esté en su artículo y que
  la norma rija.
- **Lo que encontró en el motor:** 27 hallazgos. Los de fondo van a Jurídica (P-288):
  - la regla 8.undecies prohíbe hablar de aceptación tácita, y el art. 2.5.3.4.4.3 del
    Decreto 780 la establece para la factura;
  - el módulo AU defiende la falta de respuesta como «silencio administrativo positivo» con
    la Res. 2284, cuando lo que dice la Res. 2335 es que la entidad «no podrá formular
    glosa»;
  - el módulo TA dice que el manual SOAT «opera en ausencia de pacto», y el decreto solo lo
    hace obligatorio en urgencias, tránsito y eventos catastróficos;
  - el módulo SO pide citar el art. 177 de la Ley 100, que dice qué es una EPS;
  - y tres plantillas SO citan la Res. 3047 de 2008, derogada.
- **El documento para validar** sale de los mismos datos, con el membrete de SINAC:
  `python tools/mapa_de_defensa_para_validar.py --salida <ruta.docx>`.
- **Lo que no se hizo:** conectar los mapas a la IA. Se hace con el primer mapa validado
  (P-284) y probado con un caso real, que cuesta una llamada a la IA.
- **Lo que sigue en la Fase 2:** CO, CL y FA, en ese orden de plata. Se hizo el mismo día
  (sección 15).

---

## 15. La Fase 2, segunda parte (02-12-2026)

Yesid, 02-12-2026: «dale, sigue con CO, CL y FA». El detalle está en la bitácora del día.

- **La plata.** CO ($40,9M), CL ($22,3M) y FA ($19,6M) son el 10 % de la plata con código.
  Con TA, SO y AU, las seis familias suman toda la plata con código de la medición del
  30-09 ($821.362.965), y una prueba lo comprueba.
- **Los mapas** tienen 36 citas literales más, del catálogo: la Res. 2765 de 2025 (el plan
  de beneficios de 2026), la Ley 1751 (arts. 8, 15 y 17), la Ley 1438 (arts. 56, 57 y 105),
  la Ley 1164 (art. 26), la Res. 1995 de 1999 y el Decreto 780 (los topes del SOAT, la
  urgencia, los intereses de mora).
- **Lo que encontró en el motor:** 33 hallazgos más. Los de fondo van a Jurídica (P-290):
  - el módulo CO pone el ADRES después del SOAT en todo accidente de tránsito, y el art.
    2.6.1.4.2.3 del 780 solo lo hace así en el rango diferencial (motos, taxis, buses…);
  - el módulo CL dice que las guías de práctica clínica son recomendativas con la Sentencia
    T-121 de 2015, y la ficha verificada de esa sentencia dice que no trata de las guías;
  - el módulo CL cierra con el art. 23 del Decreto 4747 para una «auditoría médica
    conjunta», que el artículo no menciona; la conciliación está en el art. 57 de la Ley
    1438;
  - la plantilla FA-G09 cobra los intereses con el art. 884 del Código de Comercio, y el
    780 remite a la tasa de los impuestos de la DIAN (art. 56 de la Ley 1438);
  - las plantillas FA-G01 a FA-G03 citan la Res. 2275 de 2023, derogada, y la Res. 2335
    para el RIPS, que no es de eso.
- **Lo que se corrigió sin preguntar** (regla «No inventar»): el plazo del art. 57 en las
  plantillas FA-G05 y FA-G06 (decían 30 días; son 20, 15 y 10), en el chat y en el resumen
  de la Ley 1438.
- **El documento para validar** sale con las familias que se pidan y solo con sus
  preguntas: `python tools/mapa_de_defensa_para_validar.py --salida <ruta.docx> --familias
  CO CL FA`.
- **Lo que sigue en la Fase 2:** que Jurídica y la médica auditora validen (P-284), y
  probar cada mapa validado con un caso real.
