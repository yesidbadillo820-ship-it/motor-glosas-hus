# Motor de Glosas HUS — Exposición integral del producto

**ESE Hospital Universitario de Santander · Cartera y Auditoría de Cuentas Médicas · SINAC SC SAS**

| | |
|---|---|
| **Qué es este documento** | La explicación completa del Motor de Glosas: qué es, para qué sirve, cómo funciona, qué puede hacer hoy, qué no, y hacia dónde puede crecer. |
| **Para quién** | Directivos, auditores médicos y administrativos, personal de Cartera, responsables de tecnología, nuevos desarrolladores y posibles aliados institucionales. |
| **Fecha y versión** | 09-11-2026 · versión 1.0 · sobre el código de la rama `motor-glosas` en el commit `b0f85a00` (la fusión del PR #1099). |
| **Cómo se hizo** | Se leyó el repositorio completo: código, pruebas, documentos, la bitácora de trabajo, el registro de decisiones del auditor y el historial de cambios. Las cifras se contaron sobre el código el mismo día. Nada se tomó de memoria. |
| **Qué no es** | No es un manual de instalación ni una promesa comercial. Cuando algo existe solo como idea, se dice. |

> **Una advertencia honesta desde el principio.** El motor tiene mucho construido
> y bastante funcionando todos los días, pero el escrito de defensa que redacta la
> inteligencia artificial **todavía no se puede radicar sin la revisión de una
> persona**. En la última medición calificada a mano (28-10-2026), el escrito
> sacó 73 de cada 100 puntos y 18 de cada 100 se podían radicar sin tocar. Este
> documento lo repite donde corresponde, porque es lo que más importa al decidir
> cómo usarlo.

---

## Contenido

- [Resumen ejecutivo](#resumen-ejecutivo)
- [Cómo leer este documento](#cómo-leer-este-documento)
- [1. Lo que se ha construido: reconstrucción del trabajo](#1-lo-que-se-ha-construido-reconstrucción-del-trabajo)
- [2. Qué es el Motor de Glosas](#2-qué-es-el-motor-de-glosas)
- [3. Inventario de funcionalidades](#3-inventario-de-funcionalidades)
- [4. El proceso completo de trabajo, paso a paso](#4-el-proceso-completo-de-trabajo-paso-a-paso)
- [5. La inteligencia artificial y el dictamen](#5-la-inteligencia-artificial-y-el-dictamen)
- [6. Bots y automatizaciones](#6-bots-y-automatizaciones)
- [7. Seguridad, calidad y confiabilidad](#7-seguridad-calidad-y-confiabilidad)
- [8. La interfaz: qué hay en cada pantalla](#8-la-interfaz-qué-hay-en-cada-pantalla)
- [9. Arquitectura tecnológica](#9-arquitectura-tecnológica)
- [10. Escenarios prácticos](#10-escenarios-prácticos)
- [11. Estado actual del proyecto](#11-estado-actual-del-proyecto)
- [12. Oportunidades de evolución](#12-oportunidades-de-evolución)
- [13. Conclusiones y valor del producto](#13-conclusiones-y-valor-del-producto)
- [Glosario y siglas](#glosario-y-siglas)
- [Anexos: el inventario completo, sacado del código](#anexos-el-inventario-completo-sacado-del-código)

---

## Resumen ejecutivo

**El problema.** Cuando el hospital le cobra a una EPS u otra entidad pagadora,
la entidad puede **glosar** la factura: objetar todo o parte del valor por
tarifas, soportes, autorizaciones, cobertura o pertinencia médica. El hospital
tiene un plazo corto para contestar cada glosa con argumentos y soportes, y lo
que no se contesta bien o a tiempo se pierde. Son miles de objeciones al mes,
repartidas en decenas de entidades, cada una con su portal, su formato y sus
mañas. Lo dijo Yesid, el auditor de Cartera que dirige el proyecto: el reto es
que salgan bien «las ~20.000 objeciones de cada mes»
(`app/services/grabadora_glosas.py`).

**La solución.** El Motor de Glosas es una aplicación web, hecha a la medida del
HUS, que junta en un solo lugar lo que antes vivía en Excel, carpetas y portales:

1. **recibe** las glosas desde los libros de Cartera y los archivos de cada entidad;
2. **las revisa** con reglas automáticas: plazos, valores, códigos y cruces con el
   sistema contable;
3. **prepara la respuesta**: busca el contrato, la tarifa, la norma y el soporte, y
   redacta el escrito de defensa con inteligencia artificial vigilada por reglas;
4. **arma los archivos** que se cargan en Dinámica Gerencial (el ERP del hospital)
   y en los portales de las entidades;
5. **opera robots** que llenan esos portales, factura por factura y con la
   autorización de una persona;
6. **acompaña la conciliación**: la mesa, el acta y el calendario;
7. **deja rastro** de quién hizo qué, con evidencia.

**Las cifras del producto** (contadas el 09-11-2026):

| Medida | Valor |
|---|---|
| Tiempo de desarrollo | Desde el 07-04-2026 (primer PR) hasta hoy: unos 7 meses. La numeración de PR llega al #1099. |
| Direcciones del servidor (rutas) | 969, en 90 grupos |
| Servicios de negocio | 214 archivos en `app/services/`, unas 226.000 líneas de código en `app/` |
| Herramientas y bots | 180 programas en `tools/` y 62 lanzadores de doble clic; 39 bots administrados desde la página |
| Pruebas automáticas | 25.451 pasan en la batería local (06-11-2026), en 1.512 archivos de prueba |
| Juego dorado | 49 casos (16 glosas de prueba, 11 dictámenes con defectos conocidos y 22 papeles reales) |
| Memoria del proyecto | Bitácora de 27.217 renglones más 221 notas; 49 reglas generales del auditor y 164 preguntas registradas (unas 140 todavía abiertas) |
| En el PC de Cartera (pantalla de Diagnóstico, 09-11-2026) | 7.738 glosas en la base, 27 usuarios registrados y 14 contratos; soportes indexados de 124.652 facturas. Son las únicas cifras de producción que se pudieron ver (Anexo F). |

**El estado, en una línea por frente:**

| Frente | Estado |
|---|---|
| Recepción, bandeja, vencimientos, pre-auditoría SINAC, objeciones para DGH, conciliación, informe de lo radicado | En uso diario o con uso real documentado. |
| Escrito de defensa con IA | En uso, pero **requiere revisión humana**: 73 % de calidad en la última medición. |
| Robots de portal: COOSALUD, SIMED, SIIFA | Usados con lotes reales. |
| Robots de portal: MUTUAL SER y FOMAG | MUTUAL SER, con primeros envíos reales en noviembre de 2026. FOMAG, sin uso registrado. |
| Robot de DGH | Versión 1 de piloto. |
| Entrada única (subir el libro de Cartera) y buzón de incidencias | Recién construidos (06-11-2026): probados con libros reales en un motor de prueba; falta la prueba en el PC. |
| Piloto automático, radicación autónoma, pre-auditoría antes de facturar, asistente conversacional, multiagente | Experimentales: existen, pero apagados, sin conectar o sin uso real. |

**El valor.** El motor no reemplaza al auditor: le quita el trabajo mecánico
(leer, cruzar, contar días, buscar el soporte, copiar al portal) y le deja lo que
solo una persona puede hacer: decidir qué se defiende, qué se acepta y qué se
envía. Todo lo sensible pide autorización expresa y queda registrado (regla G-47
del auditor).

---

## Cómo leer este documento

**Por perfil de lector:**

| Si usted es… | Lea primero |
|---|---|
| Directivo | El resumen ejecutivo, el capítulo 2, el 11 (estado) y el 13 (valor). |
| Auditor médico o administrativo | Los capítulos 2, 4 (el proceso paso a paso), 5 (la IA) y 10 (los escenarios). |
| Personal de Cartera | Los capítulos 4, 6 (los bots) y 8 (las pantallas). |
| Responsable de tecnología | Los capítulos 7 (seguridad), 9 (arquitectura) y 11 (riesgos). |
| Nuevo desarrollador | Los capítulos 9, 5 y 7, y luego los anexos A a D. |
| Aliado institucional | El resumen ejecutivo y los capítulos 2, 10, 12 y 13. |

**Las etiquetas de madurez.** Cada funcionalidad lleva una de estas cuatro marcas.
Se pusieron con la evidencia en la mano, no por intuición.

| Marca | Qué significa | Cómo se decidió |
|:--:|---|---|
| ✅ **En uso** | Implementada, probada y **usada con casos reales**. | Hay pruebas automáticas y una nota de la bitácora, un registro o un resultado con datos reales. |
| 🟡 **Por validar** | Implementada y probada, pero **sin uso real suficiente** todavía. | Hay pruebas automáticas o una prueba de punta a punta en un motor de prueba, pero no hay constancia de uso diario. |
| 🧪 **Experimental** | Existe en el código, pero está apagada, es un esqueleto, depende de un servicio no disponible o no está conectada al flujo diario. | El código lo dice (bandera apagada, «skeleton»), o nada del flujo la llama. |
| 📝 **Propuesta** | Solo existe como plan, decisión pendiente o idea. | Está en un plan, en el registro de decisiones (sección 7) o en la bitácora como «lo que sigue». |

**Respaldo.** Cada ficha dice de dónde sale: el archivo de código, la prueba, el
documento o la nota de la bitácora. Cuando no se encontró respaldo, se dice
expresamente.

---

## 1. Lo que se ha construido: reconstrucción del trabajo

### 1.1 Las fuentes que se consultaron

| Fuente | Qué es | Tamaño |
|---|---|---|
| El código (`app/`, `static/`, `tools/`) | El motor, sus pantallas y sus robots | 969 rutas · 214 servicios · 180 herramientas |
| Las pruebas (`tests/`) | Lo que se comprueba solo en cada cambio | 1.512 archivos · 25.451 pruebas |
| `BITACORA.md` y `bitacora/` | La memoria de todo el trabajo, en lenguaje llano, con fecha | 27.217 renglones + 221 notas (oct. y nov. 2026) |
| `docs/DECISIONES_DEL_AUDITOR.md` | Las reglas que dio Yesid, con su frase y su fecha, y las preguntas pendientes | 5.734 renglones |
| `docs/` | Guías por entidad, planes, entregas técnicas, manuales | 74 documentos |
| `README.md`, `ARCHITECTURE.md`, `PROYECTO.md`, `MASTER_IMPROVEMENT_PLAN.md`, `CHANGELOG.md` | Descripciones generales, el tablero del proyecto y el registro técnico de cambios | Algunos están desactualizados (se avisa abajo) |
| El historial de Git y de GitHub | Los cambios fusionados y los PR | PR #2 (07-04-2026) a PR #1099 (09-11-2026) |

> **Lo que otros documentos dicen distinto.** El `README.md` y `ARCHITECTURE.md` son
> anteriores a varias decisiones. Por ejemplo, describen la IA como Groq o Anthropic
> indistintamente. Hoy rige lo del registro de decisiones y la configuración:
> - **Groq es el proveedor principal** de la IA y Anthropic el respaldo;
> - el plazo para contestar es de **15 días hábiles en todas las entidades** (PN-24,
>   04-11-2026), antes 20.
>
> `PROYECTO.md` es de agosto. Cuando un documento contradice el registro, manda el
> registro (sección 6 de `docs/DECISIONES_DEL_AUDITOR.md`). La lista completa está en
> el Anexo F.

### 1.2 La línea de tiempo

| Período | Lo que pasó | Respaldo |
|---|---|---|
| **Abril de 2026** | Arranca el proyecto: reglas, puntaje del dictamen, estados de la glosa, registro de actividad y una arquitectura por capas. | PR #2 a #5 (07-04-2026) |
| **Mayo y junio** | Las «rondas» de la visión premium: aprendizaje de lo que gana, plantillas Gold, tableros, aplicación instalable, notificaciones, multiagente, piloto automático (varias quedaron experimentales). En junio, Yesid decide que **los dictámenes salen solo de Groq (principal) y Anthropic (calidad)**, y que Gemini queda solo para leer PDF escaneados. Se cargan tarifas y contratos. | `app/api/routers/ia_status.py`; docstrings «Ronda N» en `app/services/` |
| **Julio** | Nace la **Pre-auditoría SINAC** (23-07) y los **lotes de portal** (COOSALUD). Se escribe el manual de SINAC OS y el mapa de capacidades (28-07). | `BITACORA.md`, sección 1; `docs/MAPA_CAPACIDADES.md` |
| **Agosto** | La máquina de Google se congela por facturación (03-08) y **el motor se muda al PC de Cartera**, sin Docker y publicado con un túnel de Cloudflare. Correcciones OT-001 a OT-045 (Salud Total, FAMISANAR). Auditoría integral del 13-08 y su plan de mejora. Glosas ADRES y el validador ADRES entran a la página. | `docs/MIGRACION_PC_HOSPITAL.md`; `MASTER_IMPROVEMENT_PLAN.md`; `PROYECTO.md` |
| **Septiembre** | **V2:** análisis masivo, piloto automático con cuarentena, vencimientos calculados en caliente, acta de desacuerdo. **V3:** radicación autónoma y pre-auditoría antes de facturar (04-09). El 15-09 GitHub se queda sin minutos. El 21-09 nace el **gate local** (VERIFICAR) y el **juego dorado**. El 28-09, la **grabadora de glosas**. El 30-09, el plan de un motor sin IA de pago. Trabajo pesado con SIIFA, COOSALUD y el Dispensario. | `BITACORA.md`, sección 2; `scripts/verificar.sh`; `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md` |
| **Octubre** | La bitácora pasa a un archivo por tema (05-10). **Baterías de prueba de la IA:** el 06-10 salen 72 de 78 escritos NO LISTO, y el 28-10 hay 73 de 100 puntos calificados a mano. Nace el **registro de decisiones del auditor** (09-10). Llegan la mesa de conciliación con acta en Excel y PDF, el informe de lo radicado en Y:, los trabajos «por detrás» para el corte del túnel, el vigía que reinicia el motor si se traba y Claude por la nube de Google (la red del HUS bloquea la directa). La **página nueva `/v2`** (29-10) trae la bandeja, el calendario de conciliaciones y los informes. También el liquidador de tarifas y los contratos anclados al share. | Notas de `bitacora/` de octubre (170) |
| **Noviembre** | **Radicar facturas** en cuatro pasos y la lectura de net22 (04-11). La ficha de entidades sin claves (RF-02). El robot de MUTUAL SER hace la respuesta inicial desde la página (05-11). Auditoría técnica (06-11). La **entrada única con buzón de incidencias** y **MUTUAL SER factura por factura con 9 estados** (06-11; PR #1099 fusionado el 09-11). | Notas de `bitacora/` de noviembre (51) |

### 1.3 Cómo creció

| Medida | 28-07-2026 | 13-08-2026 | 09-11-2026 |
|---|---:|---:|---:|
| Rutas del servidor | 686 | 595 (en 69 grupos) | **969 (en 90 grupos)** |
| Servicios de negocio | — | 119 | **214** |
| Pruebas automáticas | 4.266 | — | **25.451** |
| Pantalla principal | un solo archivo de 23.125 renglones | 26.059 renglones | la página de siempre (2,1 MB) **más** la página nueva `/v2` |

Fuentes: `docs/MAPA_CAPACIDADES.md` (28-07), `MASTER_IMPROVEMENT_PLAN.md` (13-08) y el
conteo de este documento (09-11). La caída de rutas entre julio y agosto se debe a
una limpieza de código muerto.

### 1.4 Los defectos importantes que se encontraron y se corrigieron

La bitácora guarda cada incidente con su causa. Estos son los que más enseñaron:

| Qué pasó | Causa | Cómo se corrigió | Respaldo |
|---|---|---|---|
| La pantalla «Salud Total» devolvió «Not Found» durante tres meses | Se borró la ruta del servidor sin mirar que la pantalla la seguía llamando | Se restituyó la ruta y quedó la regla de impacto sistémico: quien toca el servidor revisa la pantalla, las pruebas y la documentación | `app/api/routers/salud_total.py`; `CLAUDE.md` |
| La IA dejó de responder sin aviso | Groq retiró tres de los cuatro modelos de la cadena | Un catálogo único de modelos, con los retirados y una comprobación en vivo cada 6 horas | `app/services/modelos_groq.py` (19-10-2026) |
| El respaldo de Anthropic no habría respondido | El modelo nuevo rechaza un parámetro que el motor mandaba | Ese parámetro se envía solo a los modelos que lo aceptan | `app/services/modelos_anthropic.py` (10-09-2026) |
| Claude no respondía desde el hospital | La red del HUS corta la conexión directa con Anthropic | Las mismas llamadas salen por Vertex AI, de Google, con un solo dato de configuración | `app/services/anthropic_endpoint.py` (20-10-2026) |
| Error 524 en análisis largos | El túnel corta a los 100 segundos lo que no ha contestado | Los trabajos pesados corren «por detrás» y la pantalla pregunta cómo van | `app/services/por_detras.py` (23-10-2026) |
| La página se caía a cada rato (error 502) | El motor se trababa con el puerto abierto | Un vigía que, si el motor se traba, deja dicho dónde y lo reinicia | `app/services/vigia_del_bucle.py` (14-10-2026) |
| Dictámenes con la EPS equivocada | El selector de entidad quedaba con la de un caso anterior | El motor compara la entidad del formulario con la que nombra el texto | `app/services/eps_del_texto.py` (24-08-2026) |
| Citas vacías marcadas como «verificadas» | El verificador aceptaba comillas sin texto | Nueva detección CITA_VACIA y FOLIO_INVENTADO | `app/services/citation_verifier.py` (18 y 20-08-2026) |
| El escrito negaba un cobro doble sin pruebas | La IA afirmaba lo que no había visto | Regla MG-01 y frenos de «afirmar sin prueba» | `docs/DECISIONES_DEL_AUDITOR.md`, MG-01 y MG-15 |
| El robot de COOSALUD contestó con un código de respuesta equivocado | Se anotó como decisión del auditor una regla que él no había dado | Desde el 14-10: en el registro solo entra lo que dijo Yesid, con su frase y su fecha | `CLAUDE.md`; CO-04 y G-35 |
| DGH rechazaba el archivo de OBJECIONES entero | Una celda vacía o un código inventado tumba todo el cargue | Siete reglas fijas del archivo de OBJECIONES y la verificación del archivo terminado | `CLAUDE.md` («Reglas fijas»); `tools/verificar_objeciones_dgh.py` |
| La batería salió ROJO por el menú | Se pusieron dos botones nuevos en el menú que escogió Yesid | Los botones se movieron a «Más herramientas» | PR #1098; PN-19 y G-45 |

### 1.5 Integración y despliegue (resumen)

- **Dónde corre:** en el PC de Cartera del hospital, encendido siempre. El código vive
  en GitHub; cada cambio aprobado se fusiona en la rama `motor-glosas`, y el PC lo
  aplica solo cada 5 minutos. Si alguien está trabajando, espera hasta una hora.
- **Cómo se publica:** un túnel de Cloudflare deja ver la página desde fuera sin
  abrir puertos del hospital.
- **Cómo se controla la calidad:** la **batería local** (`tools\VERIFICAR.cmd` o
  `bash scripts/verificar.sh`) corre el formato, los errores, el juego dorado y
  todas las pruebas, y termina diciendo VERDE o ROJO. La integración continua de
  GitHub está sin minutos desde el 15-09-2026, así que la batería local es el
  único control real.

El detalle está en el capítulo 9.

### 1.6 Lo experimental y lo pendiente (resumen)

- **Experimental:**
  - el Quality Gate del dictamen, apagado;
  - la radicación autónoma en portales;
  - la pre-auditoría antes de facturar, que no está conectada al sistema del
    hospital;
  - el asistente conversacional y el multiagente, que dependen de IA de pago;
  - varios esqueletos: mensajería, varios hospitales, correo entrante.
- **Pendiente:**
  - unas 140 preguntas del registro de decisiones siguen abiertas, de 164;
  - 24 tareas del plan de mejora del 13-08 siguen sin marcar, de 92;
  - la conciliación de DGH contra el portal de MUTUAL SER (P-176);
  - las devoluciones en la entrada única;
  - la prueba en el PC de lo construido el 06-11.

El detalle está en el capítulo 11.

---

## 2. Qué es el Motor de Glosas

### 2.1 En una frase

**El Motor de Glosas es el puesto de trabajo digital del área de Cartera y
Auditoría de Cuentas Médicas del HUS.** Recibe las objeciones que hacen las
entidades a las facturas del hospital, prepara la defensa con datos comprobados
y deja todo listo para cargarlo en el ERP del hospital y en los portales de las
entidades, sin quitarle al auditor la última palabra.

### 2.2 El problema que resuelve

Una factura del hospital pasa por este camino:

```
  Hospital factura  →  radica ante la entidad  →  la entidad audita
        ↓                                            ↓
  (pre-auditoría:                       la entidad DEVUELVE la factura
   que salga bien)                       o la GLOSA (objeta un valor)
                                                     ↓
                    el hospital RESPONDE dentro del plazo, con soportes
                                                     ↓
                    la entidad LEVANTA la glosa (paga) o la RATIFICA
                                                     ↓
                    si la ratifica: CONCILIACIÓN en mesa → acta
                                                     ↓
                    si no hay acuerdo: Superintendencia de Salud
```

Antes del motor, cada paso se hacía a mano:

- el Excel de Cartera se copiaba renglón por renglón;
- los días hábiles se contaban con calendario;
- el contrato y la tarifa se buscaban en carpetas;
- la respuesta se redactaba desde cero o se copiaba de otra parecida;
- el archivo para el ERP se armaba con BUSCARV;
- el portal de cada entidad se llenaba glosa por glosa;
- el acta de conciliación se armaba copiando el archivo de la entidad.

El riesgo de ese trabajo manual es caro:

- **una glosa sin contestar a tiempo se entiende aceptada**, y la plata se pierde;
- un archivo mal armado lo rechaza el ERP entero;
- una respuesta con una norma inventada le da a la entidad el argumento para
  ratificar.

### 2.3 Los procesos que gestiona

| Proceso | Qué hace el motor | Capítulo |
|---|---|---|
| **Recepción de glosas** | Lee el libro de Cartera (GLOSAS_Y_DEVOLUCIONES), reparte por gestor y avisa por correo | 3 y 4 |
| **Respuesta a glosas** | Prepara el escrito de defensa con contrato, tarifa, norma y soporte; marca si está LISTO o NO LISTO | 3, 4 y 5 |
| **Plazos y vencimientos** | Cuenta los días hábiles con los festivos de Colombia y avisa lo crítico | 3 |
| **Objeciones para DGH** | Arma el archivo que se carga en Dinámica Gerencial, el ERP del hospital, con las reglas fijas del área | 3 y 6 |
| **Portales de las entidades** | Robots que cargan las respuestas en COOSALUD, SIMED, MUTUAL SER, FOMAG y SIIFA | 6 |
| **Conciliación** | Mesa con el acta en vivo, el acta en Excel y PDF, y el calendario de mesas | 3 |
| **Pre-auditoría SINAC** | Revisa las facturas antes de radicarlas, registra las devoluciones y arma su oficio | 3 |
| **Radicación de facturas** | Informe de lo radicado en el servidor Y:, lectura de la facturación electrónica (net22) y los cuatro pasos para radicar | 3 |
| **ADRES / FURIPS** | Glosas del ADRES en la página, validador FURIPS, planos y estado en el SIA | 3 y 6 |
| **Informes y control** | Tableros, informe de gestión, plata recuperada, auditoría de quién hizo qué, buzón de incidencias | 3 y 8 |

### 2.4 Quiénes lo usan

| Usuario | Rol en el sistema | Qué hace en el motor |
|---|---|---|
| **Gestor o auditor de glosas** | AUDITOR | Trabaja su bandeja: analiza, corrige y aprueba los escritos, arma archivos y lanza robots con su piloto. |
| **Coordinación de Cartera** | COORDINADOR | Lo anterior, más reparto, buzón de incidencias, tableros, ver los procesos de todos y conciliación. |
| **Administrador** | SUPER_ADMIN | Usuarios, configuración, diagnóstico, el proveedor de IA y las operaciones delicadas. |
| **Consulta** | VIEWER | Solo mira: bandeja e informes. |
| **Auditores de pre-auditoría** | AUDITOR | Revisan las facturas antes de radicar y arman los oficios de devolución (página `/preauditoria`). |
| **El agente del PC** | (llave de agente, sin persona) | Programa que corre en el PC y ejecuta los robots que pide la página. Nunca recibe las claves de los portales en la cola. |

Los cuatro roles están en `app/models/db.py`, y los permisos de cada ruta, en
`app/api/deps.py`.

### 2.5 Cómo se integra en el hospital

```
                         ┌───────────────────────────── Personas ────────────────────────────┐
                         │  Gestores · Coordinación · Pre-auditoría · Administrador          │
                         └───────────────────────────────┬───────────────────────────────────┘
                                                         │ navegador
                                                         ▼
 Entidades (EPS, ADRES,         ┌──────────────── MOTOR DE GLOSAS (PC de Cartera) ─────────────────┐
 Dispensario, aseguradoras)     │  Página web  ·  Reglas  ·  IA vigilada  ·  Base de datos          │
   │ correo / portal / Excel    │  Cola de robots  ·  Historial y auditoría  ·  Informes           │
   ▼                            └───┬───────────────┬──────────────────┬──────────────┬─────────────┘
 Libro GLOSAS_Y_DEVOLUCIONES        │               │                  │              │
 de Cartera ───────────────────────►│        lee soportes        arma archivos   manda robots
                                    │     (Y:, Z:, net22, RIPS)   para DGH (ERP)  a los portales
                                    ▼               ▼                  ▼              ▼
                          IA (Groq; Claude   Servidores de      Dinámica Gerencial   VCO · SIMED · Zona Ser
                          de respaldo;       radicación y       (cargue por el       Horus · SIIFA (API)
                          Gemini para OCR)   facturación        área o por robot)    SIA ADRES
```

El motor **no reemplaza** a Dinámica Gerencial: DGH sigue siendo el sistema contable
del hospital. El motor prepara lo que se carga en DGH y, en algunos casos, lo carga
con un robot.

### 2.6 Qué automatiza y qué deja en manos de una persona

| Tarea | Automático | Asistido (el motor propone, la persona revisa) | Solo con autorización humana |
|---|:--:|:--:|:--:|
| Leer el libro de Cartera, reconocer hojas y columnas | ● | | |
| Contar días hábiles, marcar vencidas y críticas | ● | | |
| Cuadrar valores, detectar códigos fuera de catálogo y repetidos | ● | | |
| Buscar el contrato, la tarifa pactada y el soporte en el servidor | ● | | |
| Texto fijo de extemporánea o ratificada | ● | | |
| Redactar el escrito de defensa | | ● | |
| Calificar el escrito (LISTO / NO LISTO) | ● | | |
| Decidir si se defiende o se acepta una glosa | | | ● |
| Armar el archivo de OBJECIONES para DGH | ● | ● (la hoja REVISAR) | |
| Cargar a la bandeja con IA y correo a los gestores | | | ● (cuesta plata y escribe a terceros) |
| Revisión previa en un portal (solo lee) | ● (al pedirla) | | |
| Enviar respuestas a una entidad | | | ● (factura por factura) |
| «Enviar sin Nota de Ajuste» en MUTUAL SER | | | ● (solo esa factura, con usuario y hora) |
| Número de GI o GR del oficio | | | ● (lo da el auditor; el motor nunca lo inventa) |
| Firmar el acta de conciliación | | | ● |

### 2.7 En qué se diferencia de un Excel o de un registro de glosas

| | Excel o sistema de registro | Motor de Glosas |
|---|---|---|
| **Qué guarda** | Lo que alguien escribió | Lo que llega, lo que se hizo, quién lo hizo y la evidencia |
| **Plazos** | Fórmula a mano, se rompe con los festivos | Calendario colombiano calculado y vencimientos en caliente |
| **La respuesta** | Se escribe o se copia | Se prepara con contrato, tarifa, norma y soporte, y se frena si afirma lo que no tiene |
| **Los soportes** | Se buscan en carpetas | El motor sabe en qué archivo y en qué página está cada soporte |
| **Errores del archivo** | Se ven cuando el ERP rechaza el cargue | Se avisan antes, con reglas y una hoja REVISAR |
| **Los portales** | Se llenan a mano | Robots con piloto, autorización y evidencia |
| **La trazabilidad** | Cambios sin autor | Historial por proceso y por factura, más el registro de auditoría |
| **El aprendizaje** | Ninguno | Las decisiones del auditor quedan escritas y el juego dorado impide repetir defectos |

### 2.8 Situaciones reales de auditoría (resumidas)

*Ejemplos ficticios, construidos sobre situaciones que la bitácora documenta.*

- **«Me llegaron 200 facturas glosadas en el libro de Cartera del lunes.»** El
  auditor sube el libro en «Subir Excel». En segundos el motor dice cuántas están
  vencidas, cuántas vencen hoy, cuáles tienen el valor de la lista distinto del
  sistema y qué entidad tiene la ficha incompleta. Cada problema queda una sola vez
  en el buzón, con todos sus casos.
- **«La EPS dice que la tarifa no es la pactada.»** El motor busca el contrato
  vigente y la tarifa del código. Si lo cobrado está dentro de lo pactado, escribe
  la cuenta en el escrito. Si no lo está, lo dice para que el auditor decida.
- **«Glosaron la estancia por pertinencia.»** El motor no puede negar lo que solo
  prueba la historia clínica (MG-10). Busca en los PDF dónde está la evolución
  médica y lo cita con archivo y página. La decisión la toma el auditor médico.
- **«Hay que contestar 30 facturas en el portal de COOSALUD.»** El auditor sube el
  Excel consolidado. El robot corre primero una factura de piloto y deja la foto de
  cada cierre.

---

## 3. Inventario de funcionalidades

Este capítulo recorre **todas** las funcionalidades, agrupadas en 14 familias.

- Las principales tienen una ficha completa: qué hace, para qué sirve, quién la
  usa, cómo se entra, qué recibe, qué entrega, qué valida, de qué depende, qué no
  hace todavía, un ejemplo y su respaldo.
- Las secundarias van en tablas.
- El inventario exhaustivo, archivo por archivo, está en los **anexos A a D**, que
  se sacaron del código mismo.

> **Cómo se entra a cada cosa.** «Menú» quiere decir el menú de arriba de la página
> nueva (`/v2`). «Más herramientas» es la lista de abajo del mismo menú. «Página de
> siempre» son pantallas de la página anterior que la nueva muestra por dentro. El
> capítulo 8 explica la navegación.
>
> *09-11-2026, después de escrita esta exposición:* el menú pasó a ir por etapas del
> trabajo (PN-26) y ya no hay «Más herramientas». Cada pantalla está en su etapa o es
> pestaña de otra. Dónde quedó cada una lo dice la guía de uso, capítulo 1.2.

### Familia A · Recibir y cargar la información

#### A1. Importar recepción — ✅ En uso
- **Qué hace:** lee el libro de Cartera con las glosas que llegaron (hojas INICIAL y
  RATIFICADA, y las hojas I y R con el detalle de DGH) y las carga a la bandeja.
  Reparte las glosas entre los gestores y pone a la IA a preparar la respuesta en el
  fondo. Al terminar, le manda a cada gestor su Excel por correo.
- **Para qué sirve:** que nadie copie el libro a mano y que cada gestor empiece el día
  con su lista.
- **Quién la usa:** recepción y coordinación. **Cómo se entra:** Menú → «Importar
  recepción».
- **Recibe:** el libro .xlsx (hasta 15 MB). **Entrega:** las glosas en la bandeja,
  los lotes de la IA con su avance y el correo a cada gestor.
- **Valida:**
  - reconoce las columnas por su nombre, no por su posición;
  - no pisa lo que ya está trabajado;
  - marca las glosas que requieren soportes antes de gastar IA;
  - aplica el texto fijo a las ratificadas y a las extemporáneas.
- **Depende de:** la IA (Groq) para los escritos y el correo del hospital.
- **No hace todavía:** las devoluciones con causales DE (va aparte).
- **Ejemplo:** el lunes se importan 150 glosas. A las 9:00 cada gestor tiene las
  suyas, con borrador y vencimiento.
- **Respaldo:**
  - `app/services/recepcion_service.py`, `auto_responder_service.py`,
    `recepcion_excel_response.py` y `lotes_recepcion.py`;
  - importaciones reales #11 a #13 (`bitacora/` del 14-10-2026).

#### A2. Subir Excel: la entrada única con sus reglas — 🟡 Por validar
- **Qué hace:** el auditor sube el mismo libro de Cartera y el motor **lo revisa sin
  cargar nada**. Corre 17 reglas fijas, sin IA:
  - vencidas, vencen hoy y por vencer;
  - vencimiento fuera de la regla del libro;
  - valor de la lista distinto del de DGH;
  - conceptos sin lista y lista sin conceptos;
  - glosa por el total de la factura y objetado mayor que la factura;
  - causal que no concuerda con la observación;
  - código fuera del catálogo o sin código;
  - valor en cero, concepto repetido y fila incompleta;
  - entidad sin canal y ficha ambigua.

  Cada causa queda **una sola vez** en el buzón, con todos sus casos.
- **Para qué sirve:** Yesid lo dijo así: «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL
  TRABAJO. EL BUZÓN ME ENTREGA LOS PROBLEMAS».
- **Quién la usa:** gestores y coordinación. **Cómo se entra:** Más herramientas →
  «Subir Excel».
- **Recibe:** el libro .xlsx (hasta 40 MB).
- **Entrega:**
  - un proceso con código PRC-AAAAMMDD-xxxxxx e historial;
  - las cifras por entidad, con su canal y su robot;
  - las incidencias en el buzón;
  - el reporte en Excel.
- **Valida:**
  - si es el mismo archivo de antes (por su huella), no duplica nada;
  - lo resuelto que vuelve a aparecer se reabre solo;
  - lo resuelto que ya no aparece queda verificado.
- **Para MUTUAL SER:** desde aquí se pide la revisión previa en el portal y se
  autoriza el envío de cada factura (familia G).
- **No hace todavía:**
  - no revisa las devoluciones (las cuenta y lo dice);
  - cargar a la bandeja sigue siendo una autorización aparte (A1).
- **Ejemplo:** con un libro real de 202 facturas, el motor encontró 313 casos en
  7 incidencias, en menos de un segundo (motor de prueba, 06-11-2026).
- **Respaldo:**
  - `app/services/entrada_unica.py`, `procesos_entrada.py` y `buzon.py`;
  - `docs/ENTRADA_UNICA.md`;
  - 35 + 12 + 13 + 16 pruebas.
- **Falta:** la prueba de Yesid en el PC.

#### A3. Análisis masivo e importación masiva — 🟡 Por validar
- **Qué hace:** recibe un CSV con muchas glosas y un ZIP con sus PDF. Las analiza en
  el fondo, de a pocas, y devuelve un solo Excel.
- **Cómo se entra:** Más herramientas → «Importación masiva».
- **Respaldo:** `app/services/resultados_masivo.py` (V2, Pilar 1, 02-09-2026);
  `static/importar-masiva.html`.
- **Límite:** no hay constancia de uso con un lote real grande.

#### A4. Lectura de PDF y OCR — ✅ En uso
- **Qué hace:**
  - saca el texto de los PDF de soporte con programas gratuitos (pdfplumber y
    PyPDF2);
  - si el PDF es una foto escaneada, lo pasa a texto con OCR: primero con Claude y,
    si Claude falla, con Gemini. Tesseract solo lo usan algunos programas del PC,
    como `tools/auditar_devoluciones_eps.py`;
  - si la factura no trae PDF legible, lee el XML de la factura electrónica.
- **Respaldo:** `app/services/pdf_service.py` (`extraer_con_ocr`), `pdf_to_images.py` y
  `factura_xml.py`; `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`.
- **Límite:** el 09-11-2026 la pantalla de Diagnóstico del PC mostró a Gemini sin
  crédito (HTTP 402). Hoy el OCR depende solo de Claude: si Claude no responde, el PDF
  escaneado queda sin leer y el escrito sale sin ese soporte.

#### A5. Correo institucional al servidor de glosas — ✅ En uso (fuera de la página)
- **Qué hace:** lee la bandeja de glosas y devoluciones del hospital y archiva cada
  correo en el servidor Z:, clasificado en INICIAL, RATIFICADA o DEVOLUCIÓN.
- **Cómo se usa:** es un bot de escritorio, `tools/organizar_correos_glosas.py`. La
  lectura de correo desde la página (`/bandeja`) es solo un esqueleto 🧪.

### Familia B · La bandeja y el día a día

#### B1. Bandeja de glosas (página nueva) — ✅ En uso
- **Qué hace:** la lista de glosas de cada gestor, con lo que necesita para
  decidir:
  - paciente, procedimiento y entidad;
  - valor y vencimiento;
  - el veredicto **LISTO / NO LISTO** y su porqué.

  La ficha de cada glosa trae el escrito, los soportes con su PDF y la historia de
  versiones. Muestra bien las glosas de muchos conceptos.
- **Quién la usa:** gestores. **Cómo se entra:** Menú → «Bandeja de glosas».
- **Valida:** el veredicto guardado lleva la **huella** del escrito. Si el escrito
  cambia después, la bandeja avisa que ya no corresponde.
- **Respaldo:** `app/services/bandeja_glosas.py` y `veredicto_guardado.py`;
  `static/v2/v2-bandeja.js`; `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, etapa 3.

#### B2. Inicio, «Mi día» y el Centro de inteligencia — ✅ Inicio en uso · 🟡 los demás
- **Qué hace:** la pantalla de entrada dice qué es urgente:
  - lo que llegó;
  - lo que el motor marcó;
  - lo que está listo para radicar;
  - lo que vence.

  El Centro de inteligencia arma la lista priorizada de «qué hacer hoy»:
  vencimientos, contratos por vencer y actas a medio cuadrar.
- **Respaldo:**
  - `static/v2/v2-inicio.js`;
  - `app/services/mi_dia.py` y `centro_inteligencia.py`;
  - `app/api/routers/inteligencia.py`.

#### B3. Vencimientos y plazos — ✅ En uso
- **Qué hace:** cuenta los días hábiles con el **calendario colombiano calculado**,
  no copiado a mano. Aplica la regla del área: **15 días hábiles para contestar, en
  todas las entidades, y crítica a 3 días** (PN-24). Marca vencidas, vencen hoy y
  críticas, y los cálculos se hacen en caliente.
- **También sabe:**
  - el plazo para radicar ante el ADRES desde el egreso;
  - los 22 días hábiles para radicar en pre-auditoría;
  - los 12 días hábiles de Facturación.
- **Cómo se entra:** Menú → «Radicación y plazos»; Más herramientas →
  «Vencimientos».
- **Respaldo:**
  - `app/services/festivos_colombia.py`, `vencimiento_dinamico.py`,
    `motor_vencimientos.py`, `plazo_radicacion.py`, `plazo_envio_facturacion.py` y
    `prescripcion_adres.py`;
  - PN-24.

#### B4. Herramientas del gestor — 🟡 Por validar

| Funcionalidad | Qué hace | Respaldo |
|---|---|---|
| Mis glosas, Historial y filtros guardados | Buscar y filtrar el trabajo propio o el de todos, con combinaciones guardadas | `app/api/routers/glosas.py` y `preset_filtros.py` |
| Papelera | Lo borrado se puede recuperar durante 30 días; mirar es de todos, restaurar es de coordinación | `app/api/routers/papelera.py` |
| Comentarios y notas privadas | Conversación del equipo sobre una glosa y notas que solo ve su autor | `comentarios.py`, `comentarios_thread.py` y `notas_privadas.py` |
| Atajos de texto (snippets) | `/ratif` + Tab se convierte en el párrafo completo | `app/services/snippets_service.py` |
| Asignación automática | Propone a quién dársela, según su acierto con esa entidad y su carga | `app/api/routers/asignacion.py` |
| Notificaciones y alertas por correo | Avisos de críticas, vencidas y listas para enviar | `notificaciones_usuario.py` y `alerta_service.py` |
| Mi desempeño | Indicadores personales del gestor | `app/api/routers/mi_desempeno.py` |
| Tareas del día | Lista de chequeo diaria del gestor | `app/api/routers/tareas_diarias.py` |

### Familia C · Analizar la glosa y preparar el escrito

#### C1. Analizar glosa (el dictamen) — ✅ En uso, con revisión humana obligatoria
- **Qué hace:** el corazón del motor. Con el texto de la glosa, la entidad, las
  fechas, el valor y los PDF de soporte, prepara el **escrito de defensa**. El
  capítulo 5 cuenta cómo por dentro. En resumen:
  1. reglas antes de la IA: texto fijo, extemporaneidad, ¿faltan soportes?, ¿qué
     afirma la entidad que el sistema puede desmentir?;
  2. el contexto: contrato, tarifa, norma, soporte, ejemplos que ganaron;
  3. la IA redacta;
  4. el motor limpia el escrito y lo frena si afirma sin prueba;
  5. el veredicto LISTO o NO LISTO, con sus motivos.
- **Quién la usa:** gestores. **Cómo se entra:** Menú → «Analizar glosa».
- **Recibe:**
  - la entidad, el código y el texto de la glosa;
  - las fechas y el valor;
  - los PDF (o los toma solos del servidor de soportes).
- **Entrega:**
  - el escrito en el formato del hospital;
  - el código de respuesta sugerido (por ejemplo RE9901, glosa no aceptada y
    subsanada);
  - el recuadro de tarifa con la cuenta;
  - el veredicto y los avisos.
- **Valida:** decenas de reglas (capítulos 5 y 7): citas que existen, folios que
  aparecen, cifras que cuadran, la entidad correcta, lo que solo prueba la historia
  clínica…
- **Depende de:** la IA (Groq; Claude como respaldo).
- **Límite:** calidad medida de 73 % (28-10-2026). **Siempre lo revisa una
  persona.**
- **Respaldo:**
  - `app/api/routers/analizar.py`;
  - `app/services/glosa_service.py` (25.980 renglones) y `glosa_ia_prompts.py`;
  - las baterías de `bitacora/` del 06-10 al 29-10.

#### C2. Texto fijo: extemporánea y ratificada — ✅ En uso
- **Qué hace:** sin llamar a la IA, contesta lo que tiene respuesta de regla:
  - **la ratificada gana siempre**: lleva su texto y no menciona extemporaneidad;
  - **la extemporánea** es la que la entidad glosó después de 20 días hábiles desde
    la radicación (art. 57 de la Ley 1438 de 2011). Lleva el código RE9502.

  Respeta la marca «NO APLICAR EXTEMPORANEIDAD». A una aseguradora o una ARL no se
  le alega nunca: su glosa sale como texto normal, la escribe el motor (MG-30,
  30-11-2026). Quién cuenta como aseguradora es `es_aseguradora_o_arl`, la misma
  lista de las ratificadas (DS-13).
- **Respaldo:**
  - `app/services/texto_fijo_detector.py`, `texto_fijo_batch.py` y
    `extemporaneidad_texto.py`;
  - el catálogo de respuestas RE95xx a RE99xx en `catalogo_glosas.py`.

#### C3. Glosas de varios códigos y varios conceptos — ✅ En uso
- **Qué hace:** una glosa que trae «SO0601 + TA0201 + TA0701» se contesta código por
  código, y un solo código que objeta varias cosas se parte en subconceptos.
- **Respaldo:** `app/services/multi_codigo.py`, `subconceptos_glosa.py`,
  `dictamen_secciones.py` y `multi_concepto.py`.

#### C4. Refinar, conversar con la glosa y versiones — 🟡 Por validar
- **Qué hace:**
  - el gestor pide cambios: «más corto», «cita la sentencia», «cambia el tono»;
  - el motor guarda cada versión y se puede restaurar una vieja;
  - antes de restaurar, comprueba que la plata del papel viejo sea la de hoy.
- **Respaldo:** `app/api/routers/chat_glosa.py` y `versiones.py`;
  `app/services/plata_de_la_version.py`.

#### C5. Preguntarle a los PDF — 🟡 Por validar
- **Qué hace:** desde la misma caja de «Analizar glosa» el gestor pregunta, por
  ejemplo, «¿dónde dice que se le hizo el procedimiento, en qué fecha y qué
  médico?». El motor contesta con el archivo y la página.
- **Respaldo:** `app/services/consulta_soportes.py` (P-80, 19-10-2026).

#### C6. Calificación del escrito — ✅ En uso
- **Qué hace:** antes de radicar, el escrito se califica en tres capas:
  - el **veredicto LISTO / NO LISTO**: «NO LISTO» es un defecto del escrito, y
    «LISTO, antes de radicar complete…» es un dato que falta;
  - una **lista de 10 puntos**, de 0 a 100;
  - la **confianza** del dictamen, en verde, amarillo o rojo.
- **Respaldo:** `app/services/marcas_de_bloqueo.py`, `veredicto_guardado.py`,
  `validador_dictamen.py`, `confidence_scorer.py` y `confianza_dictamen.py`.

#### C7. Los archivos para radicar — 🟡 Por validar

| Salida | Qué es | Respaldo |
|---|---|---|
| **Excel radicable** | El formato del hospital: hoja RESPUESTA GLOSAS y hoja FUNDAMENTO JURÍDICO | `app/services/excel_radicable.py` |
| **PDF radicable** | El escrito como documento formal, para los portales que piden PDF | `app/services/dictamen_pdf.py` |
| **Firma de integridad** | Huella SHA-256 y firma HMAC: si alguien cambia el texto, se nota | `app/services/firma_digital.py`; ruta `/firma/verificar` |
| **Formato DGH (26 columnas)** | El export de la bandeja con la forma exacta para Dinámica Gerencial | `app/services/exportar_dgh.py`; ruta `/exportar/dgh` |

#### C8. Aprender de lo que gana — 🧪 Experimental

| Funcionalidad | Qué hace | Estado |
|---|---|---|
| Plantillas Gold | Guarda los argumentos que ganaron la glosa y los usa de ejemplo | Existe. Se escondió del menú porque el equipo no la usaba (bitácora). |
| Banco de respuestas del HUS | 8 familias con 3 respuestas tipo cada una, escritas por Cartera | En uso como ejemplos de la IA (`banco_respuestas_hus.py`) ✅ |
| Memoria del gestor y aprendizaje por diferencias | Aprende el estilo de cada auditor de sus correcciones | 🧪 Sin evidencia de efecto medido |
| Aprendizaje por respuesta de la EPS | Si la EPS levanta la glosa, el argumento sube a Gold | 🧪 Depende de que se registre el veredicto de la EPS |

### Familia D · Contratos, tarifas y normas

#### D1. Contratos y tarifas anclados al share — 🟡 Por validar
- **Qué hace:**
  - recorre las carpetas oficiales de contratos del hospital;
  - propone por entidad el contrato vigente, los otrosíes y el tarifario;
  - deja que coordinación los confirme.

  El dictamen usa el contrato confirmado y detecta cuando lo cobrado es menor que lo
  pactado.
- **Cómo se entra:** Más herramientas → «Contratos y tarifas».
- **Falta:** cargar los tarifarios confirmados (MG-13, paso 3).
- **Respaldo:**
  - `app/services/contratos_share.py`, `tarifa_lookup_service.py` y
    `tarifas_excel_parser.py`;
  - MG-13.

#### D2. Malla contractual — 🟡 Por validar
- **Qué hace:** dice qué contrato rige con cada pagador, hasta cuándo, y qué ya
  venció. Sale del documento oficial de Contratación.
- **Respaldo:** `app/services/malla_contractual.py`; `app/api/routers/malla.py`.

#### D3. Liquidador de tarifas — 🟡 Por validar
- **Qué hace:** con un código CUPS, da el valor por el Manual SOAT 2026, en UVB, o
  por las tarifas propias del HUS, en salario mínimo diario. Aplica el porcentaje
  del contrato (por ejemplo SOAT −5 %) y escribe la cuenta. También liquida
  cirugías por grupo quirúrgico.
- **Cómo se entra:** Menú → «Normatividad (Res. 2284)».
- **Respaldo:**
  - `app/api/routers/tarifa_liquidador.py`;
  - `app/services/ficha_liquidador.py`, `formula_tarifa.py`,
    `liquidador_cirugias.py` y `uvb.py`;
  - las tablas en `app/data/`.

#### D4. Material de osteosíntesis (MAOS) — ✅ En uso
- **Qué hace:** da el precio institucional del material y la defensa lista contra
  «no está pactado» o «sin factura de compra». Cita la resolución del hospital que
  lo respalda.
- **Respaldo:** `app/services/maos.py` y `factura_de_compra.py`; DS-10.

#### D5. CUPS: búsqueda y homologaciones — 🟡 Por validar
- **Qué hace:**
  - busca códigos de procedimiento en el catálogo efectivo;
  - homologa el código viejo al nuevo (Res. 2706/2025, vigente desde 2026);
  - homologa el CUPS al código SOAT.
- **Respaldo:** `app/api/routers/cups.py`; `app/services/homologador_cups.py` y
  `cups_soat_service.py`.

#### D6. Normatividad — 🟡 Por validar
- **Qué hace:** una biblioteca de normas colombianas de salud con su texto, las
  causales oficiales de devolución de la Res. 2284 de 2023 y el catálogo completo de
  códigos de glosa y de respuesta (Anexo Técnico 3).
- **Respaldo:** `app/services/normativa_completa.py`, `catalogo_glosas.py`,
  `causales_devolucion.py` y `rag_normativa.py`.

#### D7. Cláusulas de contrato — 🟡 Por validar
- **Qué hace:** saca las cláusulas relevantes del PDF del contrato con IA, o las carga
  desde un archivo sin IA, para citarlas en el escrito.
- **Respaldo:** `app/services/extractor_clausulas_contrato.py`;
  `tools/cargar_clausulas_contrato.py`.

### Familia E · Los soportes

#### E1. El índice del servidor de soportes — ✅ En uso
- **Qué hace:** recorre cada noche el servidor de radicación (Y:) y sabe qué soportes
  tiene cada factura: factura electrónica, historia clínica, RIPS y autorizaciones.
- **Respaldo:** `app/services/soportes_autodiscovery_service.py`,
  `soportes_reindex_scheduler.py` y `soportes_contrato.py`.

#### E2. Dónde está exactamente cada soporte — 🟡 Por validar
- **Qué hace:** el escrito no dice «se anexa la historia clínica» a secas. Dice en qué
  archivo y en qué página está (P-117, 27-10-2026).
- **Respaldo:** `app/services/ubicacion_soportes.py` y `extractor_folios.py`.

#### E3. RIPS, fechas de atención y facturación electrónica — 🟡 Por validar
- **Qué hace:**
  - ubica el RIPS de cada factura en el servidor de facturación (net22);
  - lee las fechas de ingreso y egreso y las coteja con lo declarado;
  - cuenta los meses desde el egreso;
  - saca el paciente y la entidad del XML.
- **Respaldo:** `app/services/rips_localizador.py`, `rips_fechas_atencion.py`,
  `cotejo_fechas_atencion.py`, `fechas_declaradas_factura.py`, `egreso_rips_service.py`
  y `net22_facturas.py`.

#### E4. Respuestas ya enviadas y resoluciones del hospital — 🟡 Por validar
- **Qué hace:** encuentra en el archivo de glosas (Z:) lo que ya se le contestó a la
  entidad, y pone en la ficha las resoluciones del HUS que acompañan la respuesta.
- **Respaldo:** `app/services/respuestas_glosa_enviadas.py` (MC-16) y
  `resoluciones_hus.py` (03-11-2026).

#### E5. Herramientas PDF y Centro documental — 🟡 Por validar
- **Qué hace:** unir, partir, rotar, comprimir y proteger PDF sin sacar el archivo
  del hospital. El Centro documental junta todos los documentos de un expediente.
- **Respaldo:** `app/services/herramientas_pdf.py` y `centro_documental.py`.

### Familia F · Lo que se carga en Dinámica Gerencial (DGH)

#### F1. Objeciones para DGH — ✅ En uso
- **Qué hace:** con las glosas que mandó la entidad y el export de servicios
  facturados de DGH, arma **dos archivos**:
  - el que se sube (`OBJECIONES_<ENTIDAD>_<fecha>.xlsx`, 16 columnas);
  - el respaldo (`CRUCE_…`), con la hoja **REVISAR**.
- **Las reglas fijas del área** (no se negocian):
  1. el centro de costo, vacío;
  2. el tipo de objeción, por factura (administrativa, médica o mixta);
  3. **ningún código inventado y ninguna celda vacía**;
  4. el código de glosa, limpio;
  5. **el 100 % de los renglones, sin cambiar valores**;
  6. si varios servicios empatan, no se adivina;
  7. siempre los dos archivos.
- **Cómo se entra:** Menú → «Objeciones DGH», y 15 bots de escritorio, uno por
  entidad (capítulo 6).
- **Respaldo:**
  - `app/services/objeciones_dgh_service.py`;
  - `tools/_cruce_dgh.py` y `tools/organizar_objeciones_*.py`;
  - `CLAUDE.md` («Reglas fijas»);
  - `docs/DECISIONES_DEL_AUDITOR.md`, sección 3.

#### F2. Trámites, corrección y verificación en DGH — ✅ En uso

| Funcionalidad | Qué hace | Respaldo |
|---|---|---|
| MASIVO de trámites | Arma el archivo con la respuesta de cada concepto para el ingeniero de DGH | `tools/masivo_tramites_dgh.py`, `respuesta_tramites_dgh.py` y `respuesta_tramites_dgh_adres.py` |
| Corregir errores de DGH | Lee lo que DGH rechazó y arma el reintento **completo** (DGH-01: nunca solo lo corregido) | `tools/corregir_errores_dgh.py` |
| Verificar antes de cargar | Revisa el archivo terminado contra las 7 reglas | `tools/verificar_objeciones_dgh.py` |
| Pegar los Oid | Pone los identificadores de DGH en un cargue masivo | `tools/pegar_oid_masivo.py` |

### Familia G · Portales de las entidades y robots

*(El detalle bot por bot está en el capítulo 6.)*

#### G1. Centro de bots: cola y agente del PC — ✅ En uso
- **Qué hace:** la página administra 39 bots.
  - La persona llena la tarjeta del bot y lo encola.
  - El agente del PC lo reclama, lo corre y va diciendo cómo va.
  - Al terminar, devuelve el resultado o el error.
  - Desde la página se puede cancelar o reintentar.
- **Valida:**
  - los datos de la tarjeta, antes de encolar (nadie descubre el error una hora
    después);
  - las reglas entre campos (por ejemplo, «enviar sin nota» exige «una sola
    factura»).
- **Cómo se entra:** Más herramientas → «Automatización».
- **Respaldo:** `app/services/bots_hus.py` y `cola_bots.py`;
  `app/api/routers/bots.py`; `tools/agente_bots_hus.py`.

#### G2. Lotes de portal (COOSALUD y SIMED) — ✅ En uso
- **Qué hace:** se sube el Excel consolidado y el agente corre el robot del portal por
  lotes, con un semáforo de cómo va cada uno.
- **Cómo se entra:** Más herramientas → «Radicar en portales».
- **Respaldo:** `app/services/lotes_service.py` y `perfiles_lote.py`;
  `tools/agente_lotes.py`.

#### G3. MUTUAL SER factura por factura — 🟡 Por validar
- **Qué hace:** dentro del proceso de «Subir Excel»:
  - la **revisión previa**, que solo lee el portal;
  - el **envío autorizado** de una factura, con la casilla «Autorizo»;
  - **9 estados por factura**: preparada, en revisión, pendiente de autorización,
    en ejecución, enviada, enviada parcialmente, bloqueada por el portal, error y
    pendiente de comprobación;
  - la foto del aviso del portal, guardada en el motor.

  Lo que el robot encuentra va al buzón, factura por factura.
- **Valida:**
  - **enviada solo con la foto del aviso** (G-48);
  - si el robot se cae a mitad de un envío, la factura queda pendiente de
    comprobación;
  - «Enviar sin Nota de Ajuste», solo esa factura.
- **Respaldo:**
  - `app/services/envios_factura.py`;
  - `tools/responder_glosas_mutual_ser.py`;
  - la prueba de punta a punta del 06-11-2026 contra una copia del portal;
  - PR #1099.

#### G4. Radicación autónoma en portales — 🧪 Experimental
- **Qué hace:** la idea es que el robot tome del «libro de radicación» las respuestas
  que **una persona ya aprobó** y las radique solo, guardando el comprobante. Hay
  radicadores para COOSALUD, SIMED y MUTUAL SER.
- **Por qué es experimental:**
  - MUTUAL SER tiene reCAPTCHA;
  - no hay constancia de corridas reales en producción;
  - el 04-09 quedaron pendientes SIMED, MUTUAL SER y la pantalla de la bandeja.
- **Respaldo:** `app/services/radicacion_eps.py`; `tools/radicar_glosas_*.py`;
  `docs/ARQUITECTURA_V3_PILAR1_RPA.md`.

#### G5. Centro de Automatización (conversores) — 🟡 Por validar
- **Qué hace:** cinco conversores que corren dentro del motor:
  - el Excel de SAVIA, el consolidado de VCO y el PDF de EMSSANAR, al formato del
    ERP;
  - la revisión de los XML DIAN;
  - de Excel a CSV.

  El auditor sube el archivo y baja el resultado.
- **Respaldo:** `app/services/automatizaciones.py`;
  `app/api/routers/automatizaciones.py`.

#### G6. Credenciales de los portales — ✅ con una regla firme
- **Qué hace:** las claves de los portales **no viven en el repositorio** (RF-02).
  - La ficha de entidades guarda 146 entidades sin claves.
  - Las claves van en un archivo local que no se versiona.
  - Existe además un depósito cifrado en la base, que solo puede llenar el
    administrador.
- **Respaldo:** `tools/suite_cartera_hus/herramientas/separar_credenciales.py` y
  `importar_ficha_excel.py`; `app/services/credenciales_vault.py`; RF-02.

### Familia H · Conciliación

#### H1. Mesa de conciliación y acta — ✅ En uso
- **Qué hace:** el acta **vive en el motor mientras se trabaja la mesa**:
  - se guarda sola y la pueden abrir dos personas;
  - el motor la arma desde la lista de facturas y el archivo de la entidad;
  - cuadra lo que acepta el hospital, lo que levanta la entidad y lo que se ratifica;
  - sugiere aceptar o no aceptar cada glosa;
  - baja el acta en Excel (formato ACTA SINAC) y en PDF, con la cara del acta de
    verdad.
- **Cómo se entra:** Menú → «Conciliaciones».
- **Respaldo:**
  - `app/services/mesa_conciliacion.py`, `acta_conciliacion_armar.py`,
    `acta_conciliacion_excel.py`, `acta_conciliacion_pdf.py` y `sugerencia_mesa.py`;
  - `docs/CONCILIACION_MESA_Y_ACTA.md`;
  - mesas reales de octubre en la bitácora.

#### H2. Calendario, mallas de la entidad y acta de desacuerdo

| Funcionalidad | Qué hace | Estado | Respaldo |
|---|---|---|---|
| Calendario de conciliaciones | Un calendario grande, mes a mes, con los datos de cada mesa y su enlace | 🟡 | `app/services/agenda_conciliaciones.py` (29-10-2026) |
| Mallas de la entidad | Para entidades que mandan su trabajo de conciliación hecho (por ejemplo la Secretaría de Salud de Santander) | 🟡 | `app/services/mallas_conciliacion_entidad.py` |
| Acta de desacuerdo | El documento que escala a la Superintendencia cuando no hay acuerdo | 🟡 | `app/services/acta_desacuerdo.py` |
| Preparador de la audiencia | Posibles contraargumentos de la entidad según el histórico | 🧪 | `app/services/conciliador_ia.py` |
| Unir actas | Junta muchas actas bajadas del portal en un solo Excel y un solo PDF | ✅ | `tools/unir_actas_conciliacion.py` (130 actas, 03-11-2026) |

### Familia I · Pre-auditoría y radicación de facturas

#### I1. Pre-auditoría SINAC — ✅ En uso
- **Qué hace:** antes de radicar, el equipo de pre-auditoría:
  - sube la RADICACIÓN DE CUENTAS y el DGREPORT;
  - registra el oficio recibido;
  - marca devoluciones con su motivo;
  - arma el **oficio de devolución en PDF** con su consecutivo (DEV-PRE-AUD-####-AAAA).

  El consolidado sale en un Excel que se entiende solo, con los plazos de 22 y 12
  días hábiles.
- **Cómo se entra:** Menú → «Pre-auditoría» (página `/preauditoria`).
- **Respaldo:**
  - `app/services/preauditoria_service.py`, `preauditoria_excel.py` y
    `oficio_devolucion_pdf.py`;
  - `app/api/routers/preauditoria.py` (33 rutas);
  - usado por los auditores de pre-auditoría (bitácora).

#### I2. Informe de lo radicado en Y: y net22 — ✅ En uso
- **Qué hace:** recorre el servidor de radicación y dice:
  - qué se radicó, a quién, quién lo radicó y por cuánto;
  - lo pendiente de radicar;
  - con la facturación electrónica (net22), el recorrido de cada factura:
    expedida, en Y:, radicada, glosada o devuelta.
- **Respaldo:** `app/services/informe_radicacion_y.py` (3.371 renglones) y
  `net22_facturas.py`; `docs/INFORME_RADICACION_Y.md`; corrida del 04-11-2026.

#### I3. Radicar facturas: los cuatro pasos — 🟡 Por validar
- **Qué hace:** un solo camino:
  1. **Revisar:** por entidad y mes, cada factura LISTA o NO LISTA, con el porqué;
  2. **Armar el paquete:** una carpeta por factura con el nombre del Anexo Técnico 2;
  3. **Radicar:** el radicador marca lo radicado, a mano por ahora;
  4. **Seguimiento.**
- **Cómo se entra:** Menú → «Radicar facturas».
- **Respaldo:** `app/services/radicar_facturas.py`, `armar_paquete.py` y
  `radicar_marcas.py`; RF-10 a RF-12 (04-11-2026).
- **Límite:** el robot que radica solo todavía no; el paso 3 es manual.

#### I4. Radicación ante entidades — 🟡 Por validar
- **Qué hace:** prepara por entidad lo necesario para radicar, con su canal (correo,
  portal o físico) y la dirección, **sin enviar nada**.
- **Respaldo:** `app/services/radicacion_entidades.py` (R1, 03-11-2026).

#### I5. Validador RIPS — 🟡 Por validar
- **Qué hace:** revisa el paquete FEV-RIPS antes de subirlo al Ministerio, para que
  genere el CUV.
- **Respaldo:** `static/v2/v2-pantallas.js` («Validador RIPS»);
  `tools/validar_json_rips.py`.

#### I6. Pre-auditoría concurrente (antes de facturar) — 🧪 Experimental
- **Qué hace:** el sistema del hospital consultaría al motor **antes de timbrar la
  factura**. En menos de 10 segundos recibiría APROBADO, ADVERTENCIA o BLOQUEO, con
  el código de glosa con que la objetaría la entidad. Revisa cuentas, fechas, sexo,
  edad y tarifas sin IA, y hace una sola pregunta clínica.
- **Por qué es experimental:** no hay constancia de que el sistema del hospital esté
  conectado.
- **Respaldo:** `app/services/preauditoria_concurrente.py`,
  `preauditoria_reglas_duras.py`, `preauditoria_rips.py` y
  `preauditoria_cruce_clinico.py`; `docs/ARQUITECTURA_V3_PILAR2_PREAUDITORIA.md`.

### Familia J · ADRES, FURIPS y SIIFA

| Funcionalidad | Qué hace | Estado | Respaldo |
|---|---|---|---|
| **Glosas ADRES (web)** | Coordinación carga una vez el reporte del paquete. El gestor escribe el número de factura y ve sus glosas clasificadas, el centro de costos, la sugerencia de respuesta con su motivo y el texto consolidado. También baja el informe en Excel y el PDF de evidencia por factura. | ✅ paquetes reales (31-08 y 02-09-2026) | `app/api/routers/glosas_adres.py`; `app/services/preauditoria_adres.py`, `glosas_adres_excel.py` y `evidencia_adres_pdf.py`; `docs/GLOSAS_ADRES_WEB.md` |
| **Validador FURIPS (escritorio)** | Valida en masa las reclamaciones contra la Circular 022/2023 y cruza con los soportes (RIPS, CUV, XML DIAN, epicrisis), con OCR | ✅ | `tools/adres/validar_furips.py` |
| **Validador ADRES (en la página)** | La misma validación desde el portal | 🟡 falta probarla con un paquete real | `app/api/routers/validador_adres.py`; `app/services/validador_adres_service.py` |
| **Planos, estado en el SIA y soportes** | Valida los archivos planos, consulta el estado de cada reclamación en el SIA y arma los folios de cada factura | ✅ | `tools/adres/validar_planos_adres.py`, `tools/estado_reclamaciones_adres.py` y `tools/unir_soportes_adres.py` |
| **SIIFA (Ministerio de Salud)** | Respuesta de glosas por la **API oficial** (no es un portal de EPS): informe de seguimientos, preparar, revisar, cargar, verificar lo que quedó, corregir rechazadas y novedades | ✅ cargues reales (agosto a noviembre de 2026) | `tools/siifa_*.py` y `tools/responder_glosas_siifa.py`; `docs/CONTEXTO_SIIFA.md` |

### Familia K · Informes y tableros

| Funcionalidad | Qué hace | Estado | Respaldo |
|---|---|---|---|
| Informes (página nueva) | El informe de gestión: cada cifra con su fuente | 🟡 | `app/services/informe_gestion.py` (29-10-2026) |
| Mando ejecutivo y tablero | Indicadores para el Comité de Cartera: glosado, recuperado, aceptado y efectividad, con la misma cuenta de Informes → Gestión (11-11-2026) | 🟡 | `app/services/mando_ejecutivo.py`, `app/services/tablero.py` |
| Plata recuperada | Cuánto se glosó y en qué terminó, mes a mes y entidad por entidad | 🟡 | `app/services/plata_recuperada.py` |
| Estadísticas | 171 consultas de analítica | 🟡 seis de ellas cuentan doble el saldo, pero ninguna pantalla las usa (auditoría 06-11) | `app/api/routers/glosas_stats.py` |
| Gobierno de la IA | Cuánto gasta la IA, en qué y quién la usa | 🟡 solo administrador | `app/api/routers/gobierno_ia.py` |
| Informes PDF para Gerencia y Junta | Informes ejecutivos en PDF | 🟡 | `app/api/routers/informes.py` |
| Export al ERP contable | Bajaba un CSV con encabezados de SIIGO y Hélisa | ⛔ apagado el 11-11-2026: las cifras no coincidían con las del motor y nadie lo había pedido (P-190) | `app/api/routers/export_erp.py` |

### Familia L · Control: buzón, auditoría y salud del sistema

| Funcionalidad | Qué hace | Estado | Respaldo |
|---|---|---|---|
| **Buzón** | Las incidencias de los bots y las sugerencias del equipo, una por causa raíz, con quién la arregla: el archivo, una persona o el código. Se vuelve tarea de mejora y se verifica sola. | 🟡 primera versión (06-11-2026) | `app/services/buzon.py`; `app/api/routers/buzon.py` |
| **Registro de auditoría** | Quién hizo qué, cuándo y desde dónde; búsqueda forense por IP | ✅ | `audit_log`; `app/api/routers/audit.py` y `auditoria_forense.py` |
| **Historial del proceso y de la factura** | Cada proceso de «Subir Excel» y cada envío de una factura tienen su historia | 🟡 | `procesos_entrada.py` y `envios_factura.py` |
| **Diagnóstico y salud** | El estado de la base, del índice de soportes, de los bots y de la IA; cuánto tarda cada pantalla | ✅ | `app/api/routers/diagnostico.py` y `sistema.py`; `app/services/tiempos_peticiones.py` |
| **Ocupación** | Dice si hay gente trabajando, para que el autodespliegue no corte a nadie | ✅ | `/sistema/ocupacion`; `app/services/actividad.py` |
| **Sugerencias** | El equipo reporta fallas e ideas desde la página | ✅ | `app/api/routers/sugerencias.py` |

### Familia M · Administración y seguridad de acceso

| Funcionalidad | Qué hace | Estado | Respaldo |
|---|---|---|---|
| Usuarios y roles | Cuatro roles, carga de trabajo y código interno de cada gestor | ✅ | `app/api/routers/usuarios.py` (49 rutas); `app/services/codigo_auditor.py` |
| Inicio de sesión | Sesión con llave firmada que dura 8 horas | ✅ | `app/auth.py`; `app/core/config.py` |
| Doble factor (2FA) | Código de 6 dígitos de una aplicación del celular, para cuentas sensibles | 🟡 disponible, sin constancia de uso | `app/api/routers/dos_fa.py` |
| Contraseñas iniciales | Revisa quién sigue con la contraseña del primer día | ✅ | `tools/revisar_claves_iniciales.py` |
| Administración delicada | Reinicios de datos con rol de administrador, confirmación y registro | 🟡 | `app/api/routers/admin.py` |

### Familia N · Lo experimental

| Funcionalidad | Qué haría | Por qué es experimental | Respaldo |
|---|---|---|---|
| **Quality Gate del dictamen** | Validar antes y después de la IA, y regenerar con otro modelo | Apagado por defecto (`QUALITY_GATE_ENABLED`) | `app/services/quality_gate/` |
| **Piloto automático** | Clasificar glosas «listas para enviar» y dejarlas en cuarentena | Encendido desde el 03-09, pero solo corre cuando coordinación lo dispara, y no hay constancia de uso diario | `app/services/auto_pilot_worker.py`, `autopilot_service.py`; `tools/probar_auto_pilot.py` |
| **Asistente maestro** | Una IA conversacional que usa todas las capacidades | Depende de Anthropic (IA de pago); G-24 congeló ese gasto | `app/services/asistente_maestro.py` |
| **Auditor forense** | Conversar con los soportes de una factura | Depende de Claude; Groq solo arma el mapa de folios | `app/services/auditor_forense.py` y `forense_con_groq.py` |
| **Multiagente** | Agentes jurídico, clínico y crítico que colaboran | Solo un sitio lo llama; sin medición | `app/services/multi_agente.py` y `multi_agent.py` |
| **Predicción y anomalías** | Riesgo de ratificación, riesgo de glosa antes de radicar, duplicados | Sin validación con datos reales | `ml_ratificacion.py`, `predictor_glosas.py` y `detector_anomalias.py` |
| **Búsqueda semántica** | Encontrar precedentes por significado | Ningún flujo la llama | `app/api/routers/busqueda_semantica.py` |
| **Mensajería, varios hospitales, correo entrante, avisos al celular** | WhatsApp o Telegram, SaaS, IMAP y push | Esqueletos sin conectar | `bot_mensajeria.py`, `tenancy.py`, `app/api/routers/bandeja.py` y `push.py` |
| **IA proactiva de las 6 a. m.** | Analizar en la madrugada las glosas críticas | Depende de los programadores internos del motor | `app/services/ia_auditora_proactiva.py` |

---

## 4. El proceso completo de trabajo, paso a paso

Este es el camino de una glosa desde que llega hasta que se cierra, como debería
recorrerlo un auditor con lo que el motor tiene hoy. Cada paso dice si es
**automático**, **asistido** (el motor propone y la persona revisa) o si **pide
autorización humana**.

### 4.1 El camino en un dibujo

```mermaid
flowchart TD
    A[Llega la glosa: correo, portal o libro de Cartera] --> B[Carga: Importar recepción o Subir Excel]
    B --> C{Reglas automáticas}
    C -->|vencida, valor que no cuadra, código raro| BZ[Buzón de incidencias]
    C --> D[Bandeja del gestor]
    D --> E{¿Texto fijo?}
    E -->|ratificada o extemporánea| F[Respuesta fija sin IA]
    E -->|no| G[Contexto: contrato, tarifa, norma y soporte]
    G --> H[La IA redacta]
    H --> I[El motor limpia, frena y califica: LISTO o NO LISTO]
    F --> J[Revisión del auditor]
    I --> J
    J -->|corrige o pide otra versión| H
    J --> K[Archivos: Excel o PDF radicable, OBJECIONES para DGH, textos por código]
    K --> L{Autorización humana}
    L -->|revisión previa, solo lee| M[Robot en el portal]
    L -->|envío autorizado, factura por factura| M
    M --> N[Evidencia: foto del aviso y estado de la factura]
    N --> O[Seguimiento: levantada, ratificada, conciliación y acta]
    O --> P[Historial y auditoría]
```

La misma secuencia, en texto, por si el dibujo no se ve:

```
LLEGA → CARGA → REGLAS (→ buzón) → BANDEJA → ¿texto fijo? → CONTEXTO → IA REDACTA
      → MOTOR FRENA Y CALIFICA → REVISIÓN HUMANA → ARCHIVOS → AUTORIZACIÓN
      → ROBOT EN EL PORTAL → EVIDENCIA → SEGUIMIENTO / CONCILIACIÓN → HISTORIAL
```

### 4.2 Los pasos, uno por uno

| # | Paso | Qué pasa | Tipo | Dónde |
|---|---|---|---|---|
| 1 | **Llega la glosa** | La entidad la manda por correo, por su portal o en su Excel. Cartera la registra en el libro GLOSAS_Y_DEVOLUCIONES. | Fuera del motor | Correo y portales; `tools/organizar_correos_glosas.py` archiva los correos |
| 2 | **Carga** | Se sube el libro. «Subir Excel» lo revisa sin cargar; «Importar recepción» lo carga a la bandeja y reparte. | Automático; cargar a la bandeja pide autorización (gasta IA y manda correos) | Más herramientas → Subir Excel; Menú → Importar recepción |
| 3 | **Lectura y cruce** | El motor reconoce las hojas por sus encabezados, cruza la lista de Cartera con los conceptos de DGH, cuenta días hábiles y cuadra valores. | Automático | `entrada_unica.py`, `recepcion_service.py` |
| 4 | **Identificación de facturas y servicios** | Cada glosa queda con su factura, consecutivo, entidad, código de glosa, servicio (CUPS) y valor. | Automático | Ídem |
| 5 | **Clasificación** | La familia del código (TA, SO, AU, CO, CL, FA…), si es ratificada, si es extemporánea, si faltan soportes y si trae varios códigos o conceptos. | Automático | `texto_fijo_detector.py`, `detector_requiere_soportes.py`, `multi_codigo.py` |
| 6 | **Soportes** | El motor busca en el servidor de radicación los PDF de la factura, lee su texto y ubica la página de cada soporte. | Automático | `soportes_autodiscovery_service.py`, `ubicacion_soportes.py` |
| 7 | **Normas y criterios** | Toma el contrato vigente, la tarifa pactada, la norma aplicable, las resoluciones del hospital y las decisiones del auditor. | Automático | `contexto_contractual_enriquecido.py`, `tarifa_lookup_service.py`, `normativa_completa.py` |
| 8 | **Generación de la respuesta** | La IA redacta el escrito; la cuenta de la tarifa la pone el motor. | Asistido | Menú → Analizar glosa, o en el fondo tras la importación |
| 9 | **Validación del dictamen** | Frenos y calificación: citas que existen, soportes vistos, cifras que cuadran, la entidad correcta. | Automático | `marcas_de_bloqueo.py`, `citation_verifier.py`, `validador_dictamen.py` |
| 10 | **Corrección de inconsistencias** | Si algo no cuadra, el motor no lo «arregla»: lo dice con el motivo («⛔ CONFIRME ESTE DATO»). A veces le pide a la IA un segundo intento. | Automático y asistido | Ídem |
| 11 | **Revisión humana** | El gestor lee, corrige, pide otra versión o decide aceptar. **Es obligatoria.** | Humano | Bandeja de glosas, ficha de la glosa |
| 12 | **Preparación de la salida** | Excel o PDF radicable, OBJECIONES para DGH (con su hoja REVISAR), MASIVO de trámites o textos por código para el portal. | Automático | `excel_radicable.py`, `objeciones_dgh_service.py`, `tools/masivo_tramites_dgh.py` |
| 13 | **Envío a los portales** | Primero un piloto de una factura; después el envío, factura por factura, con autorización. | **Autorización humana** | Automatización, Radicar en portales, Subir Excel (MUTUAL SER) |
| 14 | **GI y GR** | El oficio de respuesta lleva su consecutivo: **GI** para la glosa inicial, **GR** para la ratificada y **DEV** para la devolución. **El número lo da el auditor; el motor nunca lo inventa** (G-19, DS-20). El paquete del GI lo arma un bot. | Asistido y humano | `tools/armar_gi_notificacion.py`, `tools/buscar_gi_facturas.py` |
| 15 | **Seguimiento** | La glosa pasa por sus estados: radicada, respondida, ratificada, conciliada o levantada. Lo ratificado va a la mesa de conciliación; sin acuerdo, al acta de desacuerdo. | Asistido | `workflow_service.py`, Conciliaciones, `acta_desacuerdo.py` |
| 16 | **Evidencia y trazabilidad** | Fotos del aviso del portal, historial del proceso y de la factura, y el registro de auditoría de quién hizo qué. | Automático | `envios_factura.py`, `procesos_entrada.py`, `audit_log` |

> **Sobre el oficio en Word (GI/GR).** El paquete y el consecutivo los maneja el
> motor con sus bots. El **oficio con el membrete de SINAC** se arma hoy por fuera de
> la página, con la habilidad `oficios-sinac` del asistente (`.claude/skills/`).
> Que la página lo genere sola es una mejora posible, no algo que exista.

### 4.3 Un día típico, con el motor

1. **8:00.** El gestor abre la página. «Inicio» le muestra lo que llegó, lo que vence
   en los próximos 3 días hábiles y el estado de los robots.
2. **8:10.** Coordinación sube el libro de Cartera en «Subir Excel». En segundos ve:
   - cuántas facturas, cuántas glosas y por cuánto;
   - qué se vence;
   - qué no cuadra.

   Los problemas quedan en el buzón. Autoriza «Importar a la bandeja», y queda
   anotado quién lo hizo.
3. **8:30.** Cada gestor tiene sus glosas en la bandeja, con borrador y veredicto. Las
   que salen **NO LISTO** traen el porqué: «falta la fecha del servicio», «el escrito
   cita un soporte que no está en la carpeta»…
4. **9:00 a 12:00.** El gestor revisa, corrige y aprueba. Para las de tarifa, mira el
   recuadro con la cuenta. Para las de soportes, abre el PDF en la página que el motor
   le señala.
5. **14:00.** Arma el archivo de OBJECIONES para DGH y el MASIVO de trámites. Para
   COOSALUD sube el consolidado y corre el piloto. Para MUTUAL SER pide la revisión
   previa y después autoriza cada envío.
6. **17:00.** Revisa el estado de cada factura en el portal. Lo que quedó «pendiente de
   comprobación» lo mira a mano. La evidencia queda guardada.

---

## 5. La inteligencia artificial y el dictamen

### 5.1 El principio: «la IA redacta, Python decide»

Está escrito así en el código (`app/services/reglas_casos_fno.py`). La IA es buena
para redactar y mala para hacer cuentas, recordar normas exactas o saber qué soporte
vio. Por eso, en el Motor de Glosas:

- **las cifras, las fechas, los plazos, las tarifas y los códigos los pone el motor**,
  con programas que se pueden probar;
- **la IA solo redacta** con los datos que el motor le entrega;
- **lo que la IA escribe se revisa con reglas** antes de mostrarlo, y lo que no se
  puede comprobar se frena;
- **la decisión de defender o aceptar es de una persona** (G-47).

El plan del 30-09-2026 va más lejos: que el escrito lo arme el motor pieza por pieza,
con textos aprobados del banco del hospital, y que la IA solo pula la redacción
(`docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`). Ese cambio va por familias de glosa y **no está
terminado**.

### 5.2 Qué inteligencias artificiales usa de verdad

| Proveedor | Para qué | Modelo configurado | Notas |
|---|---|---|---|
| **Groq** (principal) | Redactar los dictámenes | `openai/gpt-oss-120b`; respaldo `openai/gpt-oss-20b` | Plan gratuito. Groq retira modelos con poco aviso; el motor mantiene un catálogo y lo comprueba en vivo cada 6 horas (`modelos_groq.py`). La pantalla de Diagnóstico del PC lo mostró así el 09-11-2026. |
| **Anthropic, Claude** (respaldo y casos complejos) | Responder cuando Groq falla y en algunos casos difíciles; también es el primero que lee los PDF escaneados (OCR) | `claude-sonnet-5` | La red del hospital bloquea la conexión directa, así que sale por **Vertex AI de Google** (`anthropic_endpoint.py`). Es de pago. El 09-11-2026 la pantalla de Diagnóstico del PC dio «API key OK · ping exitoso». |
| **Google, Gemini** | Solo leer PDF escaneados (OCR), cuando Claude no pudo | `gemini-flash-latest` | No redacta dictámenes desde junio de 2026 (`ia_status.py`). El 09-11-2026 la pantalla de Diagnóstico del PC dio «HTTP 402»: se acabó el crédito prepagado y, por G-24, no se recarga. |
| ~~OpenRouter~~ | — | — | Salió del proyecto en junio de 2026. |

**La regla del gasto (G-24, 30-09-2026):** no se le mete un peso más a IA de pago
hasta que el motor funcione al 100 %. Por eso Groq, gratuito, es el principal, y las
funciones que dependen de Claude, como el asistente conversacional o el auditor
forense, quedaron como experimentales.

**Quién ve el proveedor:** solo el administrador. El gestor ve «la redacción
automática está lista» sin nombres de proveedores (decisión del 06-10-2026,
`estado_ia_modelos.py`).

### 5.3 Cómo se arma el pedido a la IA (el «prompt»)

Un *prompt* es el texto con instrucciones y datos que se le manda a la IA. El del
motor es largo, unas 60.000 letras (`docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`), y se arma
por capas:

| Capa | Qué lleva | De dónde sale |
|---|---|---|
| Las reglas de escritura | El estilo del hospital, qué se puede afirmar y qué no, cómo se pide el levantamiento | `glosa_ia_prompts.py`; reglas MG-01 a MG-20 |
| El catálogo oficial | Qué significa cada código de glosa y de respuesta (Anexo Técnico 3) | `catalogo_glosas.py` |
| Lo que pide la entidad | Los puntos concretos que objeta, en sus palabras, para contestarlos uno por uno | `analizador_motivo_eps.py`, `lo_que_pide_la_entidad.py` |
| Lo que el sistema puede desmentir | Las afirmaciones de la entidad que los datos del motor contradicen (tarifa, contrato, CUPS), con su severidad | `auditor_glosa.py` |
| El contrato y la tarifa | El contrato vigente, el CUPS, la tarifa pactada, la modalidad, el NIT y el número del contrato | `contexto_contractual_enriquecido.py`, `tarifa_lookup_service.py` |
| Los soportes | El texto leído de los PDF y la lista de folios con su archivo y su página | `pdf_service.py`, `extractor_folios.py`, `ubicacion_soportes.py` |
| La norma | Las normas del corpus, con su texto | `normativa_completa.py` |
| Los ejemplos | Respuestas reales del banco del hospital y argumentos que ganaron, para la misma entidad y el mismo código | `banco_respuestas_hus.py`, `few_shot_gold.py` |
| El perfil de la entidad | Qué le funciona con esa entidad y qué tan difícil ha sido | `perfil_eps.py`, `calibracion_dificultad.py` |

### 5.4 Cómo se analiza una glosa por dentro

```
1. ANTES DE LA IA (sin costo)
   · ¿Es ratificada o extemporánea?        → texto fijo, sin IA
   · ¿Faltan soportes para decir algo útil? → REQUIERE_SOPORTES, sin IA
   · ¿Qué afirma la entidad que es falso?   → hallazgos para refutar
   · Casos que la IA no razona bien (F a O): ley inventada por la entidad,
     porcentajes, sexo incompatible, ratificación camuflada, texto basura…
   · ¿Los datos alcanzan para un dictamen directo?  → sin IA

2. LA IA REDACTA (Groq; Claude de respaldo)

3. DESPUÉS DE LA IA
   · limpieza: palabras mal escritas, frases sobrantes, repeticiones sin fin
   · la cuenta de la tarifa la escribe el motor, no la IA
   · frenos: citas, folios, soportes, cifras, entidad, dosis, hechos clínicos
   · si hay un defecto grave: un segundo intento; si persiste, NO LISTO

4. EL VEREDICTO
   · LISTO / «LISTO, antes de radicar complete…» / NO LISTO, con sus motivos
   · se guarda con la huella del escrito, la versión y la confianza
```

**Respaldo:**

- `app/services/glosa_service.py`, el orquestador;
- `texto_fijo_detector.py`, `detector_requiere_soportes.py`, `auditor_glosa.py`,
  `reglas_casos_fno.py` y `dictamen_directo.py`;
- `dictamen_postprocesor.py`, `palabras_mal_escritas.py`, `generador/tarifas.py`,
  `marcas_de_bloqueo.py` y `veredicto_guardado.py`.

> **Una deuda técnica que se reconoce.** Después de la IA, el escrito pasa por unas
> **207 reglas que reescriben el mismo texto, una tras otra** («las redes»). Con
> tantas reglas sobre el mismo texto, arreglar una cosa puede romper otra. Por eso
> rige: **no se agrega una regla nueva sin retirar otra**, mientras se construye un
> solo generador del documento (`CLAUDE.md`, «La regla de las redes»).

### 5.5 Cómo entran el contrato, el soporte, la norma y la evidencia

- **El contrato:** el que coordinación confirmó en «Contratos y tarifas» (MG-13). Sin
  la fecha del servicio, el escrito **no afirma** la vigencia ni la tarifa del contrato
  (MG-12, `contrato_sin_fecha.py`). Sin contrato que cubra el servicio, la tarifa del
  hospital es la referencia (MG-06).
- **La tarifa:** si el valor pactado se lee directo del anexo del contrato, el motor
  escribe la cuenta. Nunca escribe una tarifa «SOAT menos X %» sin la base SOAT 2026
  comprobada (`generador/tarifas.py`).
- **El soporte:** se nombra con su archivo y su página (P-117). Un soporte que la IA
  no recibió **no se afirma** (MG-02); el RIPS es un soporte como los demás (MG-03).
- **La historia clínica:** el hecho que solo ella prueba no se niega sin leerla
  (MG-10, `hecho_sin_historia_clinica.py`). El PDF que se llama solo con el número de
  la factura es la historia clínica (MG-18).
- **La norma:** entre comillas solo va el texto que el motor le entregó a la IA
  (MG-08). Si la entidad cita un artículo que no existe, el escrito lo dice (MG-15).

### 5.6 Los controles contra lo inventado

| Riesgo | Control | Dónde |
|---|---|---|
| Norma que no existe o artículo fuera de la norma | El verificador de citas la marca: NORMA_INEXISTENTE o ARTICULO_FUERA_DE_NORMA | `citation_verifier.py` |
| Texto entre comillas que no está en la norma | CITA_LITERAL_FALSA y CITA_VACIA | Ídem |
| CUPS que no existe | CUPS_INEXISTENTE contra el catálogo | Ídem; `app/api/routers/cups.py` |
| Folio inventado | FOLIO_INVENTADO: el folio no aparece en los soportes leídos | `citation_verifier.py`, `extractor_folios.py` |
| Soporte afirmado sin verlo («el hospital dispone de…») | Freno de soportes afirmados: NO LISTO | `marcas_de_bloqueo.py`; MG-02 y MG-15 |
| Tarifa con una cifra que no cuadra | La cuenta la pone el motor; el freno compara con lo liquidado | `generador/tarifas.py` |
| Cobro doble o cantidades negadas sin prueba | No se niegan sin el soporte (MG-01) | Reglas del escrito |
| Copiar un ejemplo tal cual | Detector de copia contra los ejemplos inyectados | `detector_copia.py` |
| La EPS equivocada | La del formulario contra la que nombra el texto | `eps_del_texto.py` |
| Dosis o cantidades mal contadas | Partición por dosis: lo probado contra lo pedido | `dosis_del_escrito.py` |

### 5.7 Errores y respuestas contradictorias

- **Si la IA no responde:** se intenta con el modelo siguiente de la cadena y después
  con Claude. Si nadie responde, se dice el error real (por ejemplo, el cupo del minuto
  agotado), no el del último modelo probado (`modelos_groq.py`).
- **Si el escrito se contradice con los datos:** el motor no lo corrige a escondidas.
  Lo marca, pide un segundo intento y, si sigue, lo deja **NO LISTO** con «⛔ CONFIRME
  ESTE DATO ANTES DE RADICAR» (MG-15).
- **Si el texto cambió después de calificarlo:** la bandeja avisa que el veredicto ya
  no corresponde (`veredicto_guardado.py`).
- **Si se restaura una versión vieja con otra plata:** el motor lo advierte
  (`plata_de_la_version.py`).
- **Si el texto de la glosa trae fechas y los campos no:** se detecta la
  extemporaneidad desde el texto (`extemporaneidad_texto.py`).

### 5.8 El «Quality Gate»: dos cosas con el mismo nombre

1. **El Quality Gate del código** (`tools\VERIFICAR.cmd`, `scripts/verificar.sh`). Es la
   puerta que cualquier cambio del motor debe pasar antes de darse por bueno. Corre:
   - el formato;
   - los errores del código;
   - el **juego dorado**: 49 casos que incluyen 22 papeles reales y 11 dictámenes con
     defectos conocidos, y que se prueban gratis, sin IA, en menos de un segundo;
   - **las 25.451 pruebas**.

   Termina en **VERDE** o **ROJO**. Si es ROJO, no se fusiona. Es la regla de oro del
   proyecto (`CLAUDE.md`) y está **en uso** ✅.
2. **El Quality Gate del dictamen** (`app/services/quality_gate/`). Es un orquestador
   que validaría la entrada antes de llamar a la IA, revisaría el escrito después y, si
   fallara, lo regeneraría con otro modelo o lo pasaría a una persona. Está **apagado
   por defecto** (`QUALITY_GATE_ENABLED`) 🧪. Hoy esas funciones las cumplen los frenos
   y el veredicto del punto 5.4.

**La grabadora de glosas (28-09-2026).** El motor guarda, por cada glosa, lo que
recibió, lo que le mandó a la IA y lo que la IA contestó. Con eso
`tools/repetir_glosas_grabadas.py` vuelve a pasar las glosas grabadas por el código de
hoy **sin llamar a la IA**, y se ve gratis qué escritos cambia un arreglo. Cada caso
real que sale mal se puede grabar en el juego dorado (`tools/grabar_caso_real.py`), sin
el nombre del paciente.

### 5.9 Lo que se valida antes de entregar un dictamen

1. que la glosa sea de esa factura y de esa entidad;
2. que el código de respuesta concuerde con la decisión (por ejemplo, RE9901 si se
   defiende y RE9701 si se acepta);
3. que cada norma citada exista y diga lo que se le atribuye;
4. que cada soporte nombrado esté en los PDF leídos, con su archivo y su página;
5. que las cifras salgan de los datos: tarifa, cantidades, dosis, porcentajes;
6. que el escrito conteste **cada** causal objetada y **pida el levantamiento** (MG-17);
7. que no afirme lo que solo la historia clínica prueba;
8. que no quede ningún dato pendiente sin decirlo («antes de radicar, complete…»);
9. la calificación de 10 puntos y la confianza;
10. **la revisión de una persona.**

### 5.10 Cuánto acierta hoy: la medición honesta

| Fecha | Batería | Resultado |
|---|---|---|
| 06-10-2026 | 78 escritos, en el PC | 72 de 78 salieron NO LISTO. Sobre todo faltaban datos, no era el escrito. |
| 08 a 14-10-2026 | Varias, con los arreglos | Los NO LISTO bajaron: 13 → 1 → 5 → 3 de 44. |
| **28-10-2026** | **78 escritos, calificados a mano con 10 puntos** | **73 % de los puntos; 18 % se radica sin tocar; 41 % con un retoque menor; 41 % no se puede radicar. De los que salieron LISTO, 36 % no se podían radicar.** |
| 28-10-2026 (casos nuevos y más duros) | 111 análisis, solo chequeos automáticos | No contesta lo objetado en 50 de 93; 10 de 111 NO LISTO. |

Fuente: `bitacora/2026-10-28_1226_bateria-del-28-10-calificada-a-mano-73-por-ciento.md`
y `bitacora/2026-10-29_0814_bateria-b3-del-28-10-casos-d01-a-d37.md`.

**Lo que esto significa:** el motor ya no deja pasar los errores que sabe buscar, pero
el escrito de la IA sigue siendo mediocre. Lo que más falla es:

- atribuirle a una norma lo que no dice;
- afirmar sin prueba;
- cifras de tarifa que no cuadran;
- no contestar la causal.

Después del 28-10 se aplicaron arreglos (MG-15 a MG-20 y las fases 1 a 4 del
03-11-2026), pero **no hay una batería calificada a mano posterior**. Mientras no la
haya, la regla es: **todo escrito lo revisa una persona antes de radicarlo.**

### 5.11 Un ejemplo de lo que el motor busca y de lo que debe impedir

*Ejemplo ficticio.* Una EPS objeta $85.000 de una consulta de especialista con el
código TA0201 («la tarifa no corresponde a la pactada»). El contrato cargado tiene ese
código con un valor fijo de $85.000, y el servicio es de marzo de 2026.

**✔ Respuesta que el motor busca:**

> «LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER NO ACEPTA LA GLOSA TA0201. EL SERVICIO
> 890202 SE FACTURÓ POR $85.000, VALOR PACTADO EN EL ANEXO TARIFARIO DEL CONTRATO
> N.° [número] VIGENTE PARA LA FECHA DEL SERVICIO (15/03/2026). LO FACTURADO ES IGUAL A LO
> PACTADO, POR LO QUE NO EXISTE DIFERENCIA TARIFARIA. SE SOLICITA EL LEVANTAMIENTO
> TOTAL DE LA GLOSA.»

La cifra, el contrato y la fecha salen de los datos del motor. Si faltara el número del
contrato, el escrito no lo inventaría: saldría «LISTO, antes de radicar complete el
número del contrato».

**✘ Respuesta que el motor debe impedir:**

> «…conforme al artículo 47 de la Resolución 9999 de 2099 y al folio 59 de la historia
> clínica, el hospital dispone de toda la documentación… la tarifa aplicable es SOAT
> pleno…»

Lo que el motor hace con ella:

| Defecto | Qué lo frena | Resultado |
|---|---|---|
| Una norma que no existe | El verificador de citas: NORMA_INEXISTENTE | Aviso grave |
| Un folio que nadie vio | FOLIO_INVENTADO | Aviso grave |
| «Dispone de toda la documentación» sin soportes a la vista | El freno de soportes afirmados (MG-02 y MG-15) | **NO LISTO** |
| «SOAT pleno» contra un contrato con valor fijo | La cuenta del motor y el freno de tarifa | **NO LISTO** |
| No pide el levantamiento | MG-17 | Se pide de nuevo o queda marcado |

---

## 6. Bots y automatizaciones

### 6.1 Qué es un bot aquí, y cómo corre

Un **bot** (o robot) es un programa que hace por el auditor una tarea repetitiva en
otro sistema. En el motor hay tres clases:

| Clase | Cómo trabaja | Ejemplos |
|---|---|---|
| **De navegador** (con Playwright) | Abre el portal en el Chrome del auditor y llena los campos como lo haría una persona | COOSALUD, SIMED, MUTUAL SER, FOMAG, SIA ADRES |
| **De escritorio** (con pywinauto) | Maneja un programa de Windows | Dinámica Gerencial (DGH) |
| **Sin pantalla** | Habla con una API oficial o transforma archivos | SIIFA (API del Ministerio), organizadores de OBJECIONES, conversores |

**Cómo se lanza uno desde la página:**

```
 Página (tarjeta del bot) ──encola──► Motor (cola de trabajos) ◄──pregunta cada pocos segundos── Agente del PC
                                                                      │
                                                                      ▼ corre el bot con la dirección y la llave del motor
                                                                 Robot ──► Portal / DGH / SIIFA
                                                                      │
                                         resultado, estado de cada factura y evidencia ◄──┘
```

**Las reglas de seguridad que valen para todos:**

- **Piloto de una factura antes de un cargue masivo** (regla del repositorio).
- **Las claves de los portales nunca viajan por la cola**, ni se guardan en el
  repositorio (RF-02). El robot entra con la sesión que abrió el auditor en su Chrome.
  Así además lo exige el cortafuegos de algunos portales.
- **Lo que envía a una entidad pide autorización**, y la decisión queda con usuario,
  fecha y hora (G-47).
- **Enviado es con evidencia** (G-48): sin la foto del aviso del portal, no se da por
  enviada.
- **Si DGH rechaza un cargue, se vuelve a subir el archivo completo**, nunca solo lo
  corregido (DGH-01).

### 6.2 MUTUAL SER (portal Zona Ser) — 🟡 primeros envíos reales en noviembre de 2026

- **Bot:** «Responder glosas MUTUAL SER» (`mutual-responder`,
  `tools/responder_glosas_mutual_ser.py`).
- **Tarea:** contesta en Zona Ser la respuesta inicial o la subsanación, según en qué
  etapa esté cada factura. A cada glosa le pone el texto de su código de glosa.
- **Necesita:**
  - el Excel de los textos (el MASIVO de DGH con la columna OBSERVACION) o, solo para
    revisar, el libro de Cartera que se subió al motor;
  - la factura o las facturas;
  - la carpeta de PDF de soporte;
  - el Chrome del robot abierto con `tools\ABRIR_CHROME_ZONASER.cmd` y la sesión
    iniciada a mano, porque el portal tiene reCAPTCHA y cortafuegos.
- **Cómo se ejecuta:** desde «Subir Excel» (revisión previa y envío, factura por
  factura), desde su tarjeta en «Automatización» o desde la consola.
- **Modos:**
  - **revisar:** solo lee. Dice qué glosas se pueden llenar, cuáles bloquea el portal,
    qué códigos no tienen texto y si DGH cuadra en valor;
  - **llenar:** pone valor, texto y soporte, sin enviar;
  - **enviar:** llena, elige el código, envía y guarda la foto del aviso;
  - **cerrar:** solo envía lo ya llenado.
- **Resultado:**
  - uno de los **9 estados** por factura, con su explicación;
  - la foto del aviso en PNG y en PDF, guardada también en el motor;
  - los hallazgos en el buzón;
  - un CSV con la revisión.
- **Controles:**
  - «Enviar sin Nota de Ajuste» se autoriza **solo para una factura** y queda con el
    usuario de Windows y la hora (P-174);
  - **sin la foto del aviso, no es enviada**;
  - si el robot se cae a mitad del envío, la factura queda **pendiente de
    comprobación**;
  - si se canceló en la cola, no se tocó nada.
- **Qué puede salir mal:**
  - el cortafuegos de MUTUAL SER marca el Chrome como robot (error 20000051);
  - glosas de autorización «por subsanar por nota de ajuste» que el portal no deja
    llenar;
  - la factura ya no está pendiente.
- **Qué necesita del auditor:**
  - abrir el Chrome y entrar al portal;
  - decidir la nota de ajuste;
  - autorizar cada envío;
  - mirar en el portal lo que quedó pendiente de comprobación.
- **Estado real, sin adornos (06-11-2026):**
  - una factura se llenó con el robot y Yesid hizo el cierre a mano, con foto;
  - otra quedó en la ventana de la nota de ajuste, a la espera de su decisión;
  - dos estaban por correr;
  - una no tenía evidencia;
  - dos estaban preparadas y sin enviar por decisiones pendientes.

  El envío desde «Subir Excel» (PR #1099) **todavía no se ha corrido en el PC**.
  Detalle en `bitacora/2026-11-06_1515_cierre-operativo-…` y
  `bitacora/2026-11-06_1744_entrada-unica-entrega-2-…`.
- **Otros bots de MUTUAL SER:**
  - «Extraer respuestas» baja las respuestas ya radicadas;
  - el radicador autónomo (`mutualser-radicar`) es experimental 🧪 por el reCAPTCHA;
  - `tools/organizar_objeciones_mutual.py` arma su OBJECIONES para DGH ✅.

### 6.3 Dinámica Gerencial (DGH), el ERP del hospital

DGH es el programa contable donde vive la cartera. El motor **prepara** casi todo lo
que se carga en DGH, y el cargue lo hace el área o el ingeniero de DGH con esos
archivos. El robot que escribe dentro de DGH es todavía un piloto.

| Bot o herramienta | Qué hace | Estado |
|---|---|---|
| Organizadores de OBJECIONES (15, uno por entidad) | Del archivo de cada entidad al OBJECIONES de 16 columnas, con sus 7 reglas fijas y la hoja REVISAR | ✅ en uso con lotes reales |
| `dgh-tramites` · MASIVO de trámites | La respuesta de cada concepto, para el cargue masivo del ingeniero de DGH | ✅ |
| `dgh-corregir` · Corregir errores | Lee lo que DGH rechazó y arma el reintento completo | ✅ |
| `glosas-aceptadas` | El Excel de trámite de las glosas aceptadas | ✅ |
| `dgh-responder` · Responder glosas en DGH | Escribe las respuestas en DGH (Cartera → Procesos → Trámite de Objeción) manejando la ventana de Windows | 🟡 **versión 1 de piloto** (`tools/responder_glosas_dgh.py`) |
| `tools/login_dg.py` y `tools/dump_dg.py` | Entrar a DGH solo, y leer sus controles para calibrar el robot | 🟡 herramientas de piloto |

- **Qué necesita:** el export de DGH (servicios facturados o seguimiento), el archivo de
  la entidad y, para el robot de escritorio, DGH abierto en la sesión del PC.
- **Controles:**
  - las 7 reglas fijas, comprobadas sobre el archivo terminado
    (`verificar_objeciones_dgh.py`);
  - el 100 % de los renglones, sin cambiar valores;
  - nada inventado: sin código del servicio, se completa con uno **de esa misma
    factura** y queda en REVISAR (regla 3).
- **Qué puede salir mal:**
  - DGH rechaza el archivo entero por una celda vacía o un código que la factura no
    tiene;
  - el ADRES usa el código SOAT de la glosa, no el CUPS del hospital (si no, se cae
    todo el cargue).
- **Hallazgo abierto (auditoría del 06-11):** la regla del tipo de objeción está
  copiada en los 15 organizadores, y cuatro de ellos cuentan como administrativo un
  renglón sin código. No se ha visto pasar en un lote real.

### 6.4 COOSALUD (portal VCO) — ✅ en uso con lotes reales

| Bot | Qué hace | Estado |
|---|---|---|
| `coosalud-responder` | Carga las respuestas del lote al portal VCO, factura por factura, con su foto | ✅ |
| `coosalud-verificar` | Lee la grilla del portal y confirma qué quedó radicado | ✅ |
| `coosalud-radicar` (autónomo) | Radica solo lo que una persona aprobó | 🧪 |
| Cadena de escritorio | Organizar el ZIP del portal en lotes, consolidar, cruzar con DGH, OBJECIONES, planilla de VCO y MASIVO de trámites | ✅ (`docs/CONTEXTO_COOSALUD.md`) |

- **Controles:** piloto de una factura; índice de soportes para adjuntar el PDF
  correcto; verificación posterior.
- **Lección registrada:** el código de respuesta sale de la hoja de Cartera, no de una
  regla deducida (CO-04).

### 6.5 Dispensario Médico (SIMED) — ✅ en uso con lotes reales

| Bot | Qué hace | Estado |
|---|---|---|
| `simed-responder` | Carga las respuestas del lote | ✅ |
| `simed-soportes` | Sube los PDF de soporte | ✅ |
| `notas-cuv` | Valida el CUV de cada nota crédito **antes** de cargarla: el portal acepta CUV inválidos, pero quedan mal radicadas | ✅ |
| `notas-organizar` | Renombra y organiza las notas crédito por acta | ✅ |
| BOT del paquete GI | El lote del Dispensario de punta a punta (`tools/glosas_dispensario/bot_lote_dispensario.py`) | ✅ desde el 04-09-2026 |
| `simed-radicar` | Escribe la respuesta de cada objeción (el escrito del motor, aceptado 0 y el PDF radicable) y la envía; se lanza desde «Marcar radicada» de la Bandeja (DS-31) | 🧪 desde el 03-12-2026: falta el ensayo y el piloto en el PC |

- **Directriz del auditor:** las glosas clínicas (CL) del Dispensario no las toca el
  bot (bitácora del 03-09-2026). La evidencia válida es la foto con fecha y hora
  (DS-19).

### 6.6 Los demás bots, en una tabla

| Entidad o proceso | Bot | Tarea | Necesita | Estado |
|---|---|---|---|---|
| FOMAG (Horus Health) | `fomag-responder` | Respuesta de glosas ratificadas | Excel de respuestas y sesión del portal | 🟡 sin uso registrado |
| SIIFA (MinSalud) | `responder_glosas_siifa.py` y la suite `siifa_*` | Respuesta por la API oficial: informe, preparar, revisar, cargar, verificar, corregir rechazadas, novedades y perfiles de las IPS | Usuario de SIIFA de cada IPS y el Excel tipificado | ✅ cargues reales; piloto con `--solo-id` |
| ADRES | `adres-furips`, `adres-baja-cartera`, `adres-estado-sia` | Validar FURIPS, informe de baja de cartera y estado de cada reclamación en el SIA | Paquete, soportes y sesión del SIA | ✅ el validador FURIPS · 🟡 los otros dos |
| NUEVA EPS | `nueva-eps-de4401` | Completa el informe de devoluciones DE4401 leyendo los XML DIAN | Carpeta de XML | ✅ |
| Facturación | `radicador`, `explorador-radicacion`, `verificar-radicacion`, `buscar-factura` | Radicar facturas, tablero de lo radicado y buscar los archivos de una factura | Share de radicación | 🟡 |
| Archivos | `unir-pdfs`, `pdf-a-cmd`, `comprimir-zip`, `partir-zip`, `organizar-correos` | Preparar soportes para los portales que tienen tope de tamaño o formato | Carpeta | ✅ |
| Informes | `semaforo`, `tablero-cartera`, `informe-gerencia`, `auditar-dev-eps`, `cruzar-glosas` | Semáforo de vencimientos, tablero HTML de cartera, informe para Gerencia, auditoría de devoluciones y cruce con XML | Excel del área | 🟡 |
| Conversores (en la nube del motor) | `savia-erp`, `vco-erp`, `emssanar-erp`, `xml-facturas`, `excel-csv` | Pasar archivos de entidades al formato del ERP | Archivo de la entidad | 🟡 |
| Varias EPS | `tools/organizar_objeciones_*.py` (AXA, CAJACOPI, CAPITAL SALUD, Dispensario, EMSSANAR, FAMILIAR, FAMISANAR, MUNDIAL, MUTUAL, NORSALUD, POSITIVA, SALUD TOTAL, SANITAS, SAVIA, VCO, ADRES) | El OBJECIONES para DGH de cada entidad | Archivo de la entidad y export de DGH | ✅ en su mayoría |

### 6.7 Los programas de escritorio y los agentes

| Programa | Qué es | Estado |
|---|---|---|
| **Agente de bots** (`tools/agente_bots_hus.py`, `AGENTE_BOTS.cmd`) | Corre en el PC con la sesión normal, reclama los trabajos de la cola y corre cada bot, avisando que sigue vivo | ✅ |
| **Agente de lotes** (`tools/agente_lotes.py` y su ventana) | El agente anterior para los lotes de COOSALUD y SIMED | ✅ |
| **Suite Cartera HUS** (`tools/suite_cartera_hus/`) | Programa de escritorio del analista: organizar portales, consolidar, cruzar con DGH y OBJECIONES. Trae una caja de 26 herramientas PDF, correos de pagos (.msg) a Excel y unir Exceles. | ✅ (PR #160) |
| **Sincronizador del share** (`tools/jumpbox_sync.py`) | Para un motor fuera del hospital que necesite el share Y: | 🧪 de la época en la nube |
| **La caja de bots por chat** | Bots de doble clic que se entregaron por chat y no viven en el repositorio, porque procesan datos reales: organizar archivos, OCR, autorizaciones RIPS, separar soportes por entidad… | Fuera del repositorio; inventario en `BITACORA.md`, mapa, punto 10 |

---

## 7. Seguridad, calidad y confiabilidad

### 7.1 Los controles sobre lo que se responde

| Qué se quiere evitar | Control implementado | Estado | Dónde |
|---|---|---|---|
| **Glosas o cláusulas inventadas** | Las cláusulas salen del contrato cargado (extraídas del PDF o cargadas de un archivo), y sin contrato confirmado el escrito no afirma la cláusula | ✅ | `extractor_clausulas_contrato.py`, `contratos_share.py`; MG-06 y MG-12 |
| **Normas sin respaldo** | Verificador de citas contra el corpus normativo; solo va entre comillas lo que el motor entregó; se dice cuando la entidad cita un artículo que no existe | ✅ | `citation_verifier.py`; MG-08 y MG-15 |
| **Errores aritméticos** | Las cuentas las hace Python: cuadre de la lista contra los conceptos, glosa total, objetado mayor que la factura, porcentajes y dosis; la cuenta de la tarifa la escribe el motor | ✅ | `entrada_unica.py`, `reglas_casos_fno.py` (caso H), `dosis_del_escrito.py`, `generador/tarifas.py` |
| **CUPS falsos** | Verificación contra el catálogo y homologación oficial | ✅ | `citation_verifier.py`, `homologador_cups.py`, `cups_soat_service.py` |
| **Contradicciones** | Casos F a O: contradicción ciega, ley inventada, paradoja de sexo, ratificación camuflada; la causal frente a la observación; la entidad del formulario frente a la del texto | ✅ | `reglas_casos_fno.py`, `entrada_unica.py` (CAUSAL_NO_CONCUERDA), `eps_del_texto.py` |
| **Pertinencia frente a tarifas** | Lo facturado contra lo pactado; si lo cobrado es menor que lo pactado, se avisa; liquidador SOAT y propias | ✅ | `tarifa_lookup_service.py`, `ficha_liquidador.py` |
| **Soportes** | El índice del servidor; el soporte con su archivo y su página; no se afirma lo que no se vio; anexos de soportes exigibles | ✅ | `soportes_autodiscovery_service.py`, `ubicacion_soportes.py`, `anexos_soportes.py`; MG-02 y MG-04 |
| **Revisar antes de entregar** | Veredicto LISTO / NO LISTO con huella; lista de 10 puntos; confianza; revisión humana | ✅ | Capítulo 5 |
| **Envíos sin autorización** | La revisión previa solo lee; el envío pide la casilla «Autorizo»; «sin nota de ajuste», solo una factura; cargar a la bandeja es una autorización anotada | ✅ | `procesos_entrada.py`, `envios_factura.py`, `bots_hus.py`; G-47 |
| **Trazabilidad y evidencia** | Registro de auditoría; historial por proceso y por factura; foto del aviso en PNG y PDF, guardada en el motor; versiones del dictamen; firma de integridad | ✅ | `audit_log`, `envios_factura.py`, `versiones.py`, `firma_digital.py` |
| **Quality Gate del dictamen** (validar antes y después, y regenerar) | Construido, apagado | 🧪 | `app/services/quality_gate/` |

### 7.2 La seguridad de la plataforma

| Control | Qué hace | Estado | Dónde |
|---|---|---|---|
| Inicio de sesión con llave firmada | Cada usuario entra con su sesión, que dura 8 horas | ✅ | `app/auth.py`; `app/core/config.py` |
| Cuatro roles | Cada ruta dice quién puede usarla | ✅ | `app/api/deps.py` |
| Doble factor (2FA) | Para cuentas sensibles | 🟡 disponible | `app/api/routers/dos_fa.py` |
| Límite de peticiones | Frena el abuso de la IA y de las rutas | ✅ | `app/core/rate_limit.py`, `app/services/rate_limit_ia.py` |
| Cabeceras de seguridad | HSTS y otras protecciones del navegador | ✅ | `app/core/cabeceras_seguridad.py` |
| Claves fuera del repositorio | Nunca se versionan usuarios ni contraseñas; la ficha de entidades no lleva claves (RF-02) | ✅ | `CLAUDE.md`; `separar_credenciales.py` |
| Cifrado de campos y depósito de credenciales | Cifrado AES (Fernet) si se configura la llave | 🟡 depende de la configuración | `app/services/cifrado.py`, `credenciales_vault.py` |
| Llave del agente | El agente del PC entra con su propia llave; sin ella, sus rutas no responden | ✅ | `app/api/routers/lotes.py` (`verificar_token_agente`) |
| Pruebas sin datos reales | Las pruebas nunca usan la base ni la configuración del motor | ✅ | `tests/conftest.py` |
| El juego dorado quita el nombre del paciente | Comprobado por una prueba | ✅ | `tools/grabar_caso_real.py` |

### 7.3 La confiabilidad de la operación

| Control | Qué hace | Dónde |
|---|---|---|
| Autodespliegue con espera | Aplica el código nuevo cada 5 minutos, pero espera hasta una hora si hay alguien trabajando | `tools/autodeploy_motor_local.cmd`; `/sistema/ocupacion` |
| Vigía del bucle | Si el motor se traba, deja dicho dónde y se reinicia | `app/services/vigia_del_bucle.py` |
| Trabajos por detrás | Lo pesado corre aparte; el túnel ya no corta a los 100 segundos | `app/services/por_detras.py` |
| Respaldo de la base | Copias de la base, a D: desde que el disco C: se llenó | `bitacora/2026-11-06_0832_el-disco-c-lleno-…`; `app/services/backup_sqlite.py` |
| Mantenimiento nocturno | Limpieza a las 3 a. m.; reindexación de soportes a las 2 a. m. | `mantenimiento_scheduler.py`, `soportes_reindex_scheduler.py` |
| Catálogo vivo de modelos de IA | Saca de la cadena los modelos que el proveedor retiró | `modelos_groq.py` |
| Tiempos por pantalla | Mide cuánto tarda cada pantalla, para no adivinar | `app/services/tiempos_peticiones.py` |

### 7.4 Los riesgos conocidos (auditoría técnica del 06-11-2026)

Se dicen tal cual, porque un riesgo callado es más caro:

1. **La clave que firma las sesiones.** Si el PC no tiene configurada `SECRET_KEY`, el
   motor arranca con la que trae el código y solo deja un aviso. **Falta comprobar en el
   PC** que no esté pasando (`app/core/config.py`).
2. **Errores que se callan.** En `app/` hay 1.111 lugares que atrapan cualquier error, y
   en 218 no se avisa nada. Se revisan cuando un defecto real pasa por ahí.
3. **«Glosa cerrada» tiene cuatro definiciones distintas**, repetidas en 119 lugares. Una
   glosa ratificada sale cerrada en «Mi día» y abierta en los tableros. Si la ratificada
   es cerrada o sigue viva lo decide Yesid.
4. **Seis consultas de cartera cuentan dos veces el saldo** de una factura con varias
   glosas. Hoy ninguna pantalla las usa.
5. **Dependencias sin tope de versión:** dos de 33. Además, `pip-audit` no se corre, así
   que no se revisaron las fallas conocidas de los paquetes.
6. **El CI de GitHub sigue caído:** la batería local es el único control. Varios PR se
   fusionaron antes del VERDE; todos salieron VERDE después.

Fuente: `bitacora/2026-11-06_0845_auditoria-tecnica-del-motor-06-11-y-carpetas-ajenas-borradas.md`.

### 7.5 Lo que todavía es recomendación (no está implementado)

- Encender el Quality Gate del dictamen, o retirarlo y dejar solo los frenos.
- Una sola definición de «glosa cerrada», cuando Yesid decida.
- Comprobar `SECRET_KEY` en el PC y volver obligatoria la clave propia.
- Correr `pip-audit` y poner tope a las dos dependencias abiertas.
- Una batería calificada a mano después de los arreglos de noviembre.
- Evidencia automática en todos los robots, como ya la tienen MUTUAL SER y COOSALUD.
- Que el robot de DGH pase de piloto a uso real, con su prueba en el PC.

---

## 8. La interfaz: qué hay en cada pantalla

### 8.1 Cómo está organizada (para quien no es técnico)

El motor se usa desde el navegador, como una página de internet. Hay tres puertas:

1. **La página nueva (`/v2`)**: la de todos los días. A la izquierda va un menú corto,
   con lo que Yesid usa en su día (PN-19). Abajo, en «Más herramientas», está todo lo
   demás.
2. **La página de siempre**: la anterior, con 37 paneles. La página nueva muestra
   varias de sus pantallas por dentro, así que el usuario no tiene que cambiar de
   página.
3. **Páginas aparte:** `/preauditoria` (Pre-auditoría SINAC) e «Importar recepción».

**La regla para orientarse:** arriba, lo del día a día; abajo, lo de vez en cuando.
Las pantallas con la marca «propia» son de la página nueva; las demás son de la
página de siempre, mostradas dentro.

> *09-11-2026, después de escrita esta exposición:* Yesid aprobó el menú por etapas
> (PN-26). Va así: 1 · Recibir, 2 · Responder, 3 · Enviar, 4 · Cerrar, 5 · Facturas
> nuevas, 6 · Consultar y 7 · Informes, y abajo, plegados, Administración y En prueba.
> Las pantallas repetidas van como pestañas de una sola entrada. Los cuadros 8.2 y 8.3
> describen el menú de antes; las pantallas son las mismas, y la guía de uso
> (capítulo 1.2) dice dónde quedó cada una.

### 8.2 El menú de arriba (página nueva)

| Opción | Qué se hace ahí |
|---|---|
| **Inicio** | Lo urgente: lo que llegó, lo que vence, lo que está listo y el estado de los robots |
| **Bandeja de glosas** | La lista de trabajo del gestor, con la ficha completa, el PDF del soporte y el veredicto LISTO / NO LISTO |
| **Radicación y plazos** | Vencimientos y plazos de radicación |
| **Radicar facturas** | Los cuatro pasos: revisar, armar el paquete, radicar y seguimiento |
| **Analizar glosa** | Analizar una glosa a mano y preguntarle a los PDF |
| **Glosas ADRES** | El paquete del ADRES por factura |
| **Conciliaciones** | La mesa, el acta y el calendario |
| **Objeciones DGH** | Armar el archivo de cargue de DGH |
| **Pre-auditoría** | La página de pre-auditoría SINAC |
| **Importar recepción** | Cargar el libro de Cartera a la bandeja |
| **Normatividad (Res. 2284)** | Biblioteca normativa y liquidador de tarifas |
| **Informes** | El informe de gestión |

### 8.3 «Más herramientas»

| Opción | Para qué | Quién la ve |
|---|---|---|
| Subir Excel | La entrada única: revisar el libro de Cartera, buzón y MUTUAL SER factura por factura | Gestores |
| Buzón | Las incidencias agrupadas por causa, con quién las arregla | Coordinación |
| Validador RIPS | Revisar el paquete FEV-RIPS | Gestores |
| Contratos y tarifas | El contrato vigente por entidad, desde el share | Gestores |
| Configuración | Usuarios y ajustes | Coordinación |
| Mis glosas, Historial, Vencimientos | El trabajo propio y de todos | Gestores |
| Mi día, Mi desempeño | La vista personal | Gestores |
| Expediente | Todo de una factura | Coordinación |
| Malla contractual | Qué contrato rige y hasta cuándo | Gestores |
| Automatización | Los bots y los conversores | Gestores |
| Radicación ante entidades, Radicar en portales | Preparar la radicación y los lotes de portal | Gestores |
| Mando ejecutivo, Tablero, Auditoría | Indicadores y registro de auditoría | Coordinación y otros |
| Pre-auditoría concurrente | La consulta antes de facturar | (experimental) |
| Salud Total, Validador ADRES, Soportes | Pantallas especializadas | Gestores |
| Importación masiva, Papelera | Lote de glosas con PDF; lo borrado | Gestores |
| Sugerencias, Diagnóstico | Lo que reporta el equipo; la salud del sistema | Administrador |

Fuente: `static/v2.html` y la lista `MAS_HERRAMIENTAS` de `static/v2/v2-base.js`.

### 8.4 Formularios, tableros, historiales e indicadores

- **Formularios:**
  - la tarjeta de cada bot valida antes de encolar y dice todo lo que falta de una vez;
  - «Analizar glosa»;
  - la ventana de «Autorizar el envío», con su casilla obligatoria.
- **Tableros:** Inicio, Mando ejecutivo, Tablero, Informes y Plata recuperada.
- **Historiales:**
  - el historial del proceso de «Subir Excel»: quién subió, qué reglas corrieron, quién
    autorizó y qué hizo el robot;
  - la historia de cada factura en el portal;
  - las versiones del dictamen;
  - el registro de auditoría.
- **Reportes:**
  - el reporte en Excel del proceso, con las hojas RESUMEN, ENTIDADES, INCIDENCIAS,
    CASOS y ENVIOS;
  - el acta en Excel y PDF;
  - el oficio de devolución en PDF;
  - el informe de lo radicado.
- **Indicadores:**
  - vencidas, vencen hoy y críticas;
  - LISTO / NO LISTO;
  - incidencias abiertas;
  - el estado de los robots;
  - la plata recuperada.

### 8.5 Lo que todavía exige demasiados pasos manuales

| Situación | Por qué pasa | Qué haría falta |
|---|---|---|
| Lo de radicar estaba repartido en tres pantallas con nombres parecidos, y Vencimientos ni siquiera estaba en el menú | La página creció por partes | Un solo camino tipo «tubería»; Yesid lo pidió el 04-11-2026: «Quiero un flujo único, tipo pipeline» |
| El control de radicados todavía vive en el Excel «RADICAR FACTURAS ENTIDADES» | No se ha traído a la página | Que viva dentro de la página y se actualice solo (pedido del 04-11-2026) |
| Para cada robot de portal hay que abrir el Chrome del robot e iniciar sesión a mano | Los portales tienen reCAPTCHA y cortafuegos | Es una protección de los portales; se puede reducir con sesiones guardadas donde el portal lo permita |
| El número de GI o GR se pide al auditor y el oficio en Word sale por fuera de la página | El consecutivo es del hospital; el oficio se arma con el asistente | Generar el oficio desde la página con el número que dé el auditor |
| El cargue en DGH lo hace el área con los archivos del motor | El robot de DGH es piloto | Terminar y validar el robot de DGH |
| Varias pantallas de la página de siempre siguen mostradas por dentro | La página nueva no las ha reemplazado | Rehacerlas como pantallas propias, con el mismo aspecto |

---

## 9. Arquitectura tecnológica

### 9.1 Las tecnologías, en palabras simples

| Pieza | Tecnología | Qué significa |
|---|---|---|
| Lenguaje | **Python 3.11** | El lenguaje en que está escrito el motor y los bots |
| Servidor web (el «backend») | **FastAPI** y uvicorn | El programa que atiende la página y hace el trabajo; el «backend» es la parte que no se ve |
| Pantallas (el «frontend») | HTML, CSS y JavaScript sin marcos externos; sistema de diseño propio (`sinac-ds.css`, `sinac-ux.js`); aplicación instalable (PWA) | Lo que el usuario ve en el navegador |
| Base de datos | **SQLite**, un archivo, en `data/` del PC; compatible con PostgreSQL; migraciones con Alembic | Donde se guardan glosas, usuarios, procesos e historial: más de 60 tablas |
| Excel y PDF | openpyxl; pdfplumber, PyPDF2 y PyMuPDF; LibreOffice para convertir; Tesseract para OCR | Leer y escribir los archivos del día a día |
| Robots | **Playwright** para el navegador; **pywinauto** para DGH | Programas que manejan portales y aplicaciones |
| Inteligencia artificial | Groq (principal), Claude por Vertex AI (respaldo) y Gemini (OCR), llamados por internet | Ver el capítulo 5 |
| Publicación | **Túnel de Cloudflare** con protocolo http2 | Deja ver la página desde fuera sin abrir puertos del hospital |
| Código y control de cambios | **Git y GitHub**; PR revisados; ruff para el formato; **pytest** para las pruebas | El historial de cada cambio |

### 9.2 Cómo se relacionan los componentes

```mermaid
flowchart LR
  subgraph U[Personas]
    G[Gestores y coordinación<br/>navegador]
  end
  subgraph PC[PC de Cartera del HUS]
    M[Motor de Glosas<br/>FastAPI · puerto 8080]
    DB[(Base SQLite<br/>carpeta data)]
    AG[Agente de bots]
    R[Robots<br/>Playwright · pywinauto · API]
    AD[Autodespliegue<br/>cada 5 min]
  end
  subgraph RED[Red del hospital]
    Y[(Y: soportes radicados)]
    Z[(Z: archivo de glosas)]
    N[(net22: factura electrónica y RIPS)]
    DGH[Dinámica Gerencial<br/>ERP]
  end
  subgraph EXT[Fuera del hospital]
    T[Túnel Cloudflare]
    IA[IA: Groq · Claude por Vertex · Gemini OCR]
    P[Portales: VCO · SIMED · Zona Ser · Horus · SIA]
    S[SIIFA · API del Ministerio]
    GH[GitHub]
  end
  G --> T --> M
  M <--> DB
  M --> IA
  M --- Y
  M --- Z
  M --- N
  AG <-->|cola de trabajos| M
  AG --> R
  R --> P
  R --> S
  R --> DGH
  GH --> AD --> M
```

La misma idea, en texto:

```
 Navegador ──► Túnel ──► MOTOR (FastAPI) ◄──► Base SQLite
                          │   │   │
                          │   │   └──► IA (Groq · Claude · Gemini)
                          │   └──────► Lee soportes: Y:, Z:, net22
                          └──── cola ◄──► Agente del PC ──► Robots ──► Portales · SIIFA · DGH
 GitHub (código aprobado) ──► Autodespliegue (cada 5 min) ──► MOTOR
```

**Las capas del motor por dentro:**

| Capa | Carpeta | Qué hace | Regla |
|---|---|---|---|
| Rutas | `app/api/routers/` (90 grupos, 969 rutas) | Reciben, validan permisos y responden | Sin lógica de negocio |
| Servicios | `app/services/` (214) | La lógica: reglas, IA, archivos, cálculos | Aquí vive el trabajo |
| Modelos | `app/models/` | Las tablas de la base y la forma de los datos | Una columna nueva se agrega sola a una base vieja |
| Núcleo | `app/core/` | Configuración, registro, límites, zona horaria, trabajos por detrás, cabeceras | Común a todo |
| Datos de referencia | `app/data/` | Tarifas SOAT 2025 y 2026, tarifas propias, homologaciones | Versionados |
| Pantallas | `static/` | La página nueva (`v2.html`, `v2/`), la de siempre (`index.html`), la de pre-auditoría | Cada llamada va a una ruta que existe (comprobado el 06-11) |
| Bots | `tools/` | Robots y herramientas del PC | Lo que producen se guarda fuera del repositorio |
| Pruebas | `tests/` | 1.512 archivos | Ninguna usa datos reales |

### 9.3 El recorrido de una factura por los componentes

```mermaid
sequenceDiagram
  participant C as Cartera
  participant W as Página
  participant M as Motor
  participant B as Base
  participant I as IA
  participant A as Agente del PC
  participant P as Portal de la entidad
  C->>W: Sube el libro de Cartera
  W->>M: POST /entrada-unica/procesos
  M->>M: 17 reglas (sin IA)
  M->>B: Proceso, incidencias en el buzón
  W->>M: Autoriza «Importar a la bandeja»
  M->>I: Redacta cada escrito (en el fondo)
  M->>M: Frenos y veredicto LISTO / NO LISTO
  M->>B: Glosa, escrito, versión, veredicto
  W->>M: El gestor revisa y aprueba
  W->>M: Pide la revisión previa / autoriza el envío
  M->>B: Trabajo en la cola (quién y cuándo)
  A->>M: Reclama el trabajo
  A->>P: El robot llena / envía
  A->>M: Estado de cada factura y foto del aviso
  M->>B: Estado, evidencia, historial e incidencias
```

### 9.4 Los archivos y los servidores

| Lugar | Qué guarda | Quién lo usa |
|---|---|---|
| `data/` del PC (fuera de git) | La base, los libros subidos (los últimos 50), las evidencias de los envíos, los registros | El motor |
| **Y:** | Los soportes radicados de cada factura | El índice de soportes (lo lee cada noche) |
| **Z:** | El archivo de glosas y de las respuestas enviadas | Respuestas enviadas (MC-16) y el bot de correos |
| **net22** | La factura electrónica y el RIPS | El localizador de RIPS y el informe de radicación |
| **D:\USUARIO CARTERA\…** | Lo que producen los bots y las evidencias del PC | Los bots: nunca dentro del repositorio, porque el autodespliegue lo deja igual a GitHub |

**Lo que no se toca:** Y:, Z: y el servidor de contratos son de solo lectura para el
motor y los asistentes (`AGENTS.md`).

### 9.5 Las pruebas

| Tipo | Qué prueba | Cuántas |
|---|---|---|
| Servicios | Cada regla y cálculo, con datos armados a propósito | La mayoría de las 25.451 |
| Rutas | Permisos, respuestas y errores, con una base en memoria | Cientos |
| Pantallas | Que cada pantalla llame a rutas que existen, use el formato de plata y tenga estados de carga, error y vacío | Decenas |
| Robots | Contra **copias falsas de los portales** en un navegador de verdad, sin tocar el portal real | Decenas (por ejemplo, 55 + 12 del de MUTUAL SER) |
| Juego dorado | Papeles reales y dictámenes con defectos conocidos, sin IA | 49 casos |
| De punta a punta | El robot, contra la copia del portal, hablándole por HTTP al motor de verdad | 1 (06-11-2026) |

**Una prueba automática no es una validación real.** Las pruebas demuestran que la
lógica hace lo que se escribió. Solo un caso real demuestra que encaja con la realidad
(mandamiento 12 del proyecto). Por eso este documento separa «✅ En uso» de «🟡 Por
validar».

### 9.6 El despliegue y su historia

| Período | Dónde corría | Por qué cambió |
|---|---|---|
| Primeros meses (al menos hasta junio de 2026) | Fly.io: primero con la base Neon Postgres y, desde el 17-06-2026, con SQLite en el disco de Fly | Simplificar y no pagar la base aparte (`app/services/backup_sqlite.py`) |
| Antes del 03-08-2026 | Máquina virtual de Google Cloud, con autodespliegue | La cuenta de facturación se cerró y Google apagó la máquina (`docs/MIGRACION_PC_HOSPITAL.md`) |
| Desde agosto de 2026 | **PC de Cartera del HUS**, sin Docker desde agosto | Sin costo de servidor; el PC permanece encendido |

**Cómo se instala y se mantiene hoy:**

- **Arranque automático:** `tools/ARRANQUE_AUTOMATICO_MOTOR.cmd` crea la tarea de
  Windows. **Se corre como administrador.**
- **Servidor y túnel:** `tools/servidor_motor_local.cmd` y
  `tools/tunel_motor_local.cmd`, con la sesión normal. El túnel usa `--protocol http2`
  porque la red del hospital bloquea UDP.
- **Actualización:** `tools/autodeploy_motor_local.cmd` revisa cada 5 minutos, baja lo
  fusionado, actualiza las dependencias y reinicia. Con `YA`, aplica de una vez.
- **Calidad antes de fusionar:** `tools\VERIFICAR.cmd`, que debe salir VERDE. GitHub
  Actions (`.github/workflows/ci.yml`) no corre por falta de minutos.

---

## 10. Escenarios prácticos

> Los cinco escenarios principales usan **datos ficticios**, marcados como tales: los
> números de factura, pacientes, valores y entidades no corresponden a casos reales.
> Lo que el motor hace en cada paso sí corresponde a funciones que existen, y se cita
> su respaldo.

### Escenario 1 · Una glosa administrativa: la entidad contestó tarde

**El problema (ficticio).** La factura HUS0000900001 se radicó ante la «EPS Ejemplo»
el 01-08-2026. La EPS la glosó el 16-09-2026 por soportes (código SO0101), por
$1.200.000.

**Cómo interviene el motor:**

1. Al importar, lee la fecha de radicación y la de la glosa, y cuenta los días hábiles
   con los festivos de Colombia (`festivos_colombia.py`): más de 20.
2. El detector de texto fijo la clasifica **extemporánea**. No es ratificada, así que
   aplica (`texto_fijo_detector.py`).
3. Sin llamar a la IA, el escrito sale con el texto fijo y el código **RE9502** («glosa
   no procede por extemporánea», art. 57 de la Ley 1438 de 2011).

**Lo que valida:**

- que no sea ratificada, porque la ratificada gana siempre;
- que no tenga la marca «NO APLICAR EXTEMPORANEIDAD»;
- que no sea de una aseguradora o una ARL (MG-30): esa va al análisis.

**Resultado esperado:** el escrito queda LISTO en la bandeja. El gestor lo revisa y lo
radica. Costo de IA: cero.

### Escenario 2 · Una glosa tarifaria

**El problema (ficticio).** La «EPS Ejemplo» objeta $40.000 de un examen: «la tarifa
facturada no corresponde a la pactada» (TA0201). El hospital facturó $140.000.

**Cómo interviene el motor:**

1. Busca el contrato confirmado de la EPS y la tarifa pactada del CUPS
   (`tarifa_lookup_service.py`), para la fecha del servicio (MG-12).
2. **Si lo pactado es $140.000 de valor fijo:** el motor escribe la cuenta
   (`generador/tarifas.py`): facturado $140.000 = pactado $140.000, sin diferencia.
   La IA redacta alrededor y pide el levantamiento.
3. **Si lo pactado es $100.000:** el motor no lo esconde. Avisa que lo facturado supera
   lo pactado y deja la decisión al auditor: aceptar la diferencia (RE9801 o RE9701) o
   defender con otro soporte.
4. **Si el contrato dice «SOAT −5 %»:** solo escribe la cuenta con la base SOAT 2026
   comprobada (Circular 047 de 2025, en UVB). Si no la tiene, deja «LISTO, antes de
   radicar complete la tarifa».

**Lo que valida:**

- que la cifra del escrito sea la del cálculo;
- que el contrato esté vigente en la fecha del servicio;
- que el CUPS exista.

**Resultado esperado:** un escrito con la cuenta a la vista. Si la IA puso otra cifra,
queda NO LISTO.

### Escenario 3 · Una glosa de pertinencia médica

**El problema (ficticio).** La «EPS Ejemplo» objeta 3 días de estancia: «no hay
justificación clínica para la hospitalización prolongada» (CL).

**Cómo interviene el motor:**

1. Toma del servidor los PDF de la factura (`soportes_autodiscovery_service.py`). El que
   se llama solo con el número de la factura es la historia clínica (MG-18).
2. Busca en la historia las evoluciones de esos días y anota archivo y página
   (`ubicacion_soportes.py`). El gestor puede preguntar desde «Analizar glosa»: «¿qué
   dice la evolución del día 4?» (`consulta_soportes.py`).
3. La IA redacta la defensa clínica con lo que encontró. **Lo que solo prueba la
   historia clínica no se niega sin leerla** (MG-10).
4. Si la historia no está en la carpeta, el escrito no dice «se anexa la historia
   clínica». Queda «LISTO, antes de radicar anexe…» o NO LISTO.

**Lo que valida:**

- los folios que cita, contra los leídos (FOLIO_INVENTADO);
- que no afirme soportes que no vio (MG-02);
- que conteste la causal.

**Resultado esperado:** un borrador con las páginas exactas. **La decisión clínica la
toma el auditor médico.** El motor no decide pertinencia.

### Escenario 4 · Una factura con errores de valores

**El problema (ficticio).** En el libro de Cartera, la factura HUS0000900002 aparece con
una glosa de $500.000. En la hoja de DGH, sus conceptos suman $480.000. Uno de los
conceptos está repetido con el mismo identificador y otro tiene valor cero.

**Cómo interviene el motor** (al subir el libro en «Subir Excel»):

1. **VALOR_NO_CUADRA:** «la lista dice $500.000 y los 5 conceptos de DGH suman $480.000
   (diferencia $20.000)».
2. **OID_REPETIDO:** el concepto repetido duplica el valor; se pide sacar el export otra
   vez.
3. **VALOR_CERO:** el concepto en cero.
4. Si los conceptos suman más que el valor de la factura: **OBJETADO_MAYOR**. Si suman
   todo: **GLOSA_TOTAL**.

Cada caso va al buzón con la hoja y la fila donde está, y quién lo arregla: el archivo,
es decir, Cartera.

**Lo que valida:** con una tolerancia de un peso por los decimales.
**No cambia ninguna cifra** (regla 5 de OBJECIONES): dice lo que no cuadra.

**Resultado esperado:** Cartera corrige el libro antes de contestar. En el reporte en
Excel, cada caso aparece con su fila.

### Escenario 5 · Una factura procesada con el robot de una entidad (MUTUAL SER)

**El problema (ficticio).** La factura HUS0000900003, de MUTUAL SER, tiene 3 glosas en
Zona Ser: dos de tarifa y una de autorización.

**Cómo interviene el motor:**

1. El gestor sube el libro de Cartera. En el resultado, la sección «MUTUAL SER EPS en su
   portal» muestra la factura **Sin revisar en el portal**.
2. **Revisión previa** (el robot solo lee): queda «En revisión: 2 glosas se pueden
   contestar y 1 está bloqueada; faltan los textos». En el buzón quedan «Glosas que el
   portal no deja contestar» y, si DGH no cuadra en valor, «DGH y el portal no tienen
   las mismas glosas».
3. El gestor escribe la ruta del Excel con los textos y pulsa **Enviar…**. La ventana
   dice qué va a pasar. El botón no se prende hasta marcar **«Autorizo el envío de la
   HUS0000900003 a MUTUAL SER EPS»**.
4. El robot llena las dos glosas, deja quieta la bloqueada, envía y guarda la foto del
   aviso «Respuesta de glosa enviada». La factura queda **Enviada parcialmente**, con
   «Ver la evidencia (PDF del aviso)». El historial dice quién autorizó y cuándo.

**Lo que valida:**

- piloto de una factura;
- sin la foto del aviso, no es enviada;
- «sin nota de ajuste», solo si se marca para esa factura.

**Resultado esperado:** la factura enviada con su prueba, y el problema de la glosa
bloqueada en el buzón, para facturación.

*(Este recorrido se probó de punta a punta el 06-11-2026 contra una copia falsa del
portal, sobre un motor de prueba. Falta la corrida real en el PC.)*

### Escenario 6 (adicional) · La mesa de conciliación

**El problema (ficticio).** La «EPS Ejemplo» ratificó 40 glosas y cita a mesa.

**Cómo interviene el motor:**

1. Coordinación sube la lista de facturas y el archivo de la entidad. El motor arma el
   acta en el formato ACTA SINAC (`acta_conciliacion_armar.py`).
2. En la mesa, el acta se trabaja en vivo dentro del motor (`mesa_conciliacion.py`). Se
   guarda sola, y para cada glosa el motor sugiere aceptar o no aceptar, con su motivo
   (`sugerencia_mesa.py`).
3. Al final se baja el acta en Excel y en PDF, con la cara del acta del hospital.

**Lo que valida:** que lo aceptado más lo levantado más lo ratificado cuadre con lo
glosado.

**Resultado esperado:** un acta lista para firmar. Si no hay acuerdo, el acta de
desacuerdo para la Superintendencia (`acta_desacuerdo.py`).

---

## 11. Estado actual del proyecto

> **Pruebas automáticas exitosas no son lo mismo que validación en producción.** Las
> 25.451 pruebas en VERDE dicen que el código hace lo que se escribió. Que funcione
> con los datos, los portales y las personas del hospital lo dice el uso real, y eso
> es lo que separa las columnas de abajo.

### 11.1 Terminado y en uso (✅)

| Frente | Evidencia de uso real |
|---|---|
| Importar recepción a la bandeja, con los lotes de la IA | Importaciones reales #11 a #13 (14-10-2026) |
| Bandeja de glosas, Inicio, vencimientos con la regla de 15 y 3 días | La página nueva en uso desde el 29-10-2026; PN-24 (04-11-2026) |
| Analizar glosa, texto fijo, glosas de varios códigos | Uso diario. **Calidad del escrito: 73 % (28-10-2026). Revisión humana obligatoria.** |
| Calificación del escrito (LISTO / NO LISTO) | Las baterías de octubre |
| Índice de soportes, lectura de PDF y OCR | En cada análisis |
| Objeciones para DGH (15 entidades), MASIVO de trámites, corregir errores | Lotes reales de COOSALUD, FAMISANAR, el Dispensario, ADRES y MUTUAL SER (septiembre a noviembre) |
| Robots de COOSALUD, SIMED y SIIFA | Lotes y cargues reales con su evidencia |
| Conciliación: mesa y acta en Excel y PDF; unir actas | Mesas de octubre; 130 actas unidas (03-11-2026) |
| Pre-auditoría SINAC y oficio de devolución | La usa el equipo de pre-auditoría |
| Informe de lo radicado en Y: con net22 | Corrida del 04-11-2026 |
| Glosas ADRES (web) y validador FURIPS (escritorio) | Paquetes reales (31-08 y 02-09-2026) |
| Centro de bots: cola y agente del PC | Trabajo #35 de MUTUAL SER desde la página (06-11-2026) |
| Batería local, juego dorado y grabadora | En cada cambio; 25.451 pruebas VERDE |

### 11.2 Funciona y está probado, pero falta validarlo en la operación (🟡)

| Frente | Qué falta |
|---|---|
| Entrada única («Subir Excel») y buzón | La prueba de Yesid en el PC con el libro más reciente |
| MUTUAL SER factura por factura (9 estados, evidencia en el motor) | La primera corrida en el PC: una revisión previa y luego un envío autorizado |
| Robot de MUTUAL SER (envío completo) | Varias facturas siguen pendientes por decisiones del auditor |
| Radicar facturas (4 pasos) y Radicación ante entidades | Uso con un mes real; el paso de radicar sigue siendo manual |
| Contratos y tarifas del share | Cargar los tarifarios confirmados (MG-13, paso 3) |
| Liquidador de tarifas, Normatividad, CUPS | Uso diario documentado |
| Calendario de conciliaciones, Informes, Mando ejecutivo | Uso documentado |
| Robot de DGH (escribe en DGH) | Pasar de la versión 1 de piloto a uso real |
| Robot de FOMAG | Sin uso registrado desde su entrega |
| Validador ADRES en la página | Probarlo con un paquete real y comparar con el de escritorio |
| Preguntarle a los PDF; soporte con archivo y página | Más casos reales |
| Doble factor (2FA) | Activarlo en las cuentas sensibles |

### 11.3 Experimental (🧪)

- **Quality Gate del dictamen:** apagado.
- **Piloto automático:** encendido con cuarentena, sin uso diario documentado.
- **Radicación autónoma en portales:** COOSALUD, SIMED y MUTUAL SER.
- **Pre-auditoría concurrente:** sin conexión con el sistema del hospital.
- **Asistente maestro y auditor forense:** dependen de Claude, que es de pago.
- **Multiagente, predicción de ratificación, predictor de glosas, anomalías y búsqueda
  semántica.**
- **Esqueletos:** mensajería, varios hospitales, correo entrante, avisos al celular.
- **Aprendizaje automático** por la respuesta de la EPS y por las correcciones del
  gestor.

### 11.4 Pendiente o propuesto (📝)

| Pendiente | Fuente |
|---|---|
| Qué hacer cuando DGH y el portal de MUTUAL SER no cuadran en valor | P-176 (decide Yesid) |
| Las devoluciones (hoja DEVOLUCIONES y causales DE) en la entrada única | `bitacora/2026-11-06_1618_…`, LO QUE SIGUE |
| Que el escrito lo arme el motor pieza por pieza, con la IA solo para pulir | `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md` (por familias, en curso) |
| Un solo generador del documento, retirando «las redes» | `CLAUDE.md`, Fase 1 |
| Si una glosa ratificada es «cerrada» o «abierta» | Auditoría del 06-11-2026 |
| El control de radicados del Excel dentro de la página | Pedido del 04-11-2026 |
| El oficio de GI o GR generado desde la página | No existe; hoy se arma por fuera |
| Una batería calificada a mano después de los arreglos de noviembre | Capítulo 5.10 |
| Unas 140 preguntas abiertas del registro de decisiones y 24 tareas del plan de mejora | `docs/DECISIONES_DEL_AUDITOR.md`, sección 7; `MASTER_IMPROVEMENT_PLAN.md` |

### 11.5 Los riesgos

| Riesgo | Por qué importa | Mitigación existente o recomendada |
|---|---|---|
| **El escrito de la IA no es confiable sin revisión** | Un escrito malo le da a la entidad el argumento para ratificar | Revisión humana obligatoria; frenos; plan de un motor que arme el escrito con datos |
| **Un solo PC** | Si se apaga o se daña, el motor no está | Respaldos a D:; arranque automático; recomendable una copia de respaldo fuera del PC |
| **IA gratuita que cambia sin aviso** | Groq ya retiró cuatro modelos | Catálogo vivo de modelos; Claude de respaldo |
| **La red bloquea servicios** | Anthropic directo no llega desde el hospital | La ruta por Vertex AI |
| **El OCR sin respaldo** | Gemini se quedó sin crédito (HTTP 402, 09-11-2026): si Claude falla, el PDF escaneado queda sin leer | Revisar a mano el soporte escaneado que el escrito no cite. Volver a tener respaldo lo decide Yesid (G-24: sin gasto nuevo) |
| **CI de GitHub caído** | Solo queda el control local | La batería local, obligatoria antes de fusionar |
| **El conocimiento depende de pocas personas** | Las decisiones viven en la cabeza del auditor y en los chats | El registro de decisiones, la bitácora y este documento |
| **La página de siempre en un solo archivo de 2,1 MB** | Es difícil de mantener | La página nueva la va reemplazando pantalla por pantalla |
| **Proyectos ajenos dentro del mismo repositorio** | Ruido y peso (ICFES, noruego, mercados y otros) | Separarlos; dos ya se borraron el 06-11-2026 |
| **Los hallazgos de la auditoría del 06-11** | La clave por defecto, los errores callados, «glosa cerrada» con cuatro definiciones | Capítulo 7.4 |

### 11.6 Las mejoras ya identificadas

- **En el plan de mejora** (`MASTER_IMPROVEMENT_PLAN.md`): 68 tareas hechas y probadas,
  24 pendientes.
- **En la bitácora** («LO QUE SIGUE» de cada nota):
  - los textos de las respuestas desde el motor, cuidando el límite de 1.000 caracteres
    de los portales;
  - otro robot con estado por factura (COOSALUD en VCO);
  - las devoluciones.
- **En el registro de decisiones:** las preguntas de la sección 7, por frente: COOSALUD,
  OBJECIONES, Dispensario, ADRES, Motor de Glosas, conciliación, Analizar glosa,
  Liquidador, página nueva y radicación.

---

## 12. Oportunidades de evolución

Para cada oportunidad, la tabla separa lo que **ya existe** de lo que es **idea**.

| Oportunidad | Lo que ya existe (capacidad actual) | Siguiente paso (idea, no construida) |
|---|---|---|
| **Simplificar la experiencia del auditor** | Un menú corto con lo del día a día; «Más herramientas»; la bandeja con veredicto; Inicio con lo urgente | Un **solo camino tipo tubería** de punta a punta: recibir, preparar, revisar, enviar y seguir. Es lo que pidió Yesid el 04-11-2026. |
| **Centralizar la ejecución de bots** | 39 bots en un catálogo; cola y agente del PC; tarjetas que validan; MUTUAL SER lanzado desde el proceso | Que **cada entidad con robot** funcione como MUTUAL SER: revisión previa, envío autorizado por factura, 9 estados y evidencia (siguiente: COOSALUD) |
| **Validar desde la carga del Excel** | La entrada única con 17 reglas y el reporte en Excel | Las devoluciones, más reglas aprendidas de los casos reales y validar también los archivos de cada entidad (no solo el libro de Cartera) |
| **Una bandeja inteligente de errores** | El buzón: una incidencia por causa raíz, quién la arregla, tarea de mejora y verificación automática | Que todos los bots reporten ahí con la estructura común, avisos a la persona responsable e indicadores de cuánto tarda cada causa en cerrarse |
| **Menos pantallazos y explicaciones manuales** | Los robots de MUTUAL SER y COOSALUD guardan la foto del aviso; el motor guarda la evidencia de MUTUAL SER; el buzón trae la evidencia de cada caso | Evidencia automática en todos los robots, y registros que se expliquen solos para no tener que pedir capturas |
| **Mejor trazabilidad** | Historial por proceso y por factura; registro de auditoría; versiones del dictamen; firma de integridad | Un expediente único por factura que junte todo, desde la factura hasta el acta |
| **Una experiencia unificada** | La página nueva muestra por dentro las pantallas de la de siempre | Rehacer como propias las pantallas que siguen siendo de la página de siempre, con el mismo aspecto |
| **Un dictamen confiable** | Frenos, veredicto, juego dorado, grabadora | El generador por piezas con datos comprobados, por familia de glosa y empezando por donde está la plata, y una batería calificada a mano en cada etapa |
| **Prevenir en vez de responder** | La pre-auditoría SINAC; las reglas de la pre-auditoría concurrente | Conectar la pre-auditoría concurrente con el sistema del hospital, antes de facturar |
| **Llevarlo a otros hospitales** | Un esqueleto de varios hospitales; perfiles de pagador como dato | Requiere decisiones de negocio, separar los datos de cada hospital y un servidor propio. **Hoy no está listo.** |

---

## 13. Conclusiones y valor del producto

**Lo que se construyó.** En siete meses, el área de Cartera del HUS pasó de trabajar las
glosas en Excel, carpetas y portales a tener un sistema propio que:

- recibe y revisa los libros de Cartera con reglas automáticas;
- prepara la defensa con contrato, tarifa, norma y soporte;
- arma los archivos del ERP sin romper sus reglas;
- maneja robots en cinco plataformas de entidades y en la API del Ministerio;
- acompaña la conciliación hasta el acta;
- deja rastro de cada decisión.

**El valor, en concreto:**

| Para… | Valor |
|---|---|
| **El hospital** | Menos glosas perdidas por plazo; respuestas con soporte y norma verificable; archivos que el ERP no rechaza; plata que se defiende con datos |
| **El auditor** | Menos trabajo mecánico: contar días, cruzar, buscar el soporte, copiar al portal. Más tiempo para decidir. |
| **La coordinación** | Ver en un solo lugar lo que vence, lo que no cuadra y lo que hicieron los robots; un buzón que agrupa los problemas por causa |
| **La dirección** | Trazabilidad de quién autorizó cada envío y cada decisión; indicadores de gestión |
| **El área de tecnología** | Un sistema documentado, con 25.451 pruebas, reglas escritas y una batería que impide fusionar lo que rompe |

**Lo que hay que tener presente:**

- el escrito de la IA **todavía necesita revisión humana**;
- varias funciones recién construidas **esperan su prueba en el PC**;
- lo experimental **no debe presentarse como capacidad actual**.

El camino trazado es convertir el escrito en algo que arme el motor con datos
comprobados y que la IA solo pula, y llevar el modelo de MUTUAL SER (revisión previa,
autorización por factura, estados y evidencia) a todas las entidades.

**Hasta dónde puede llegar.** Con lo que ya existe, el motor puede ser el puesto de
trabajo único del área de glosas del HUS. Con el generador por piezas, la pre-auditoría
conectada al sistema del hospital y los robots con estado por factura en todas las
entidades, podría pasar de **responder** glosas a **prevenirlas**. Esa es la diferencia
entre pelear la plata durante meses y no perderla.

---

## Glosario y siglas

| Término | Qué significa |
|---|---|
| **ADRES** | Administradora de los Recursos del Sistema General de Seguridad Social en Salud. Paga, entre otras, las reclamaciones por víctimas de accidentes de tránsito y eventos catastróficos (FURIPS). |
| **Acta de conciliación** | El documento que firman el hospital y la entidad al final de la mesa: qué acepta el hospital, qué levanta la entidad y qué queda ratificado. |
| **Agente del PC** | Programa que corre en el PC del hospital, pide trabajos a la cola del motor y ejecuta los robots. |
| **Anexo Técnico 3** | El Manual Único de Devoluciones, Glosas y Respuestas: la lista oficial de códigos de glosa y de respuesta. |
| **API** | Interfaz de programación: la puerta por la que un programa habla con otro sin pantallas (por ejemplo, SIIFA). |
| **Autorización (AU)** | Familia de glosa por falta de autorización previa del servicio. |
| **Backend** | La parte del sistema que no se ve: el servidor que hace el trabajo, guarda los datos y llama a la IA. |
| **Base de datos** | Donde el motor guarda glosas, usuarios, procesos e historial. Aquí es SQLite, un solo archivo. |
| **Batería (de pruebas)** | La corrida de todas las pruebas automáticas, o una tanda de casos para medir la IA. |
| **Bot o robot** | Programa que hace una tarea repetitiva en otro sistema: llenar un portal, leer un archivo, convertir un formato. |
| **Buzón** | En el motor, el lugar donde llegan las incidencias de los bots y las sugerencias del equipo, agrupadas por causa. |
| **CI (integración continua)** | La revisión automática de GitHub en cada cambio. Aquí está sin minutos; la reemplaza la batería local. |
| **Cola de trabajos** | La lista de tareas de robots que la página pide y el agente del PC ejecuta. |
| **Conciliación** | La mesa en la que el hospital y la entidad discuten las glosas ratificadas. |
| **CROTIPOBJ** | Columna del archivo de OBJECIONES de DGH: el tipo de objeción de la factura (0 administrativa, 1 médica, 2 mixta). |
| **CUPS** | Clasificación Única de Procedimientos en Salud: el código de cada procedimiento. |
| **CUV** | Código Único de Validación que da el Ministerio al validar el RIPS de una factura. |
| **DEV** | Consecutivo del oficio de respuesta a una devolución. |
| **Devolución** | Cuando la entidad devuelve la factura entera sin pagarla, por una causal de la Res. 2284 de 2023 (códigos DE). |
| **DGH (Dinámica Gerencial)** | El sistema contable y de cartera del hospital (ERP). |
| **DIAN** | Dirección de Impuestos y Aduanas Nacionales: valida la factura electrónica. |
| **Dictamen o escrito** | La respuesta técnico-jurídica a una glosa. |
| **Dispensario** | El Dispensario Médico de Bucaramanga (Sanidad Ejército), una de las entidades; usa el portal SIMED. |
| **ERP** | Sistema de gestión de la empresa (contabilidad, cartera). En el HUS, DGH. |
| **EPS** | Entidad Promotora de Salud: la aseguradora que paga los servicios de sus afiliados. |
| **Extemporánea** | Glosa hecha fuera del plazo legal (más de 20 días hábiles desde la radicación, art. 57 de la Ley 1438 de 2011). Se contesta con RE9502. |
| **FEV** | Factura Electrónica de Venta. |
| **Few-shot** | Darle a la IA unos pocos ejemplos de respuestas buenas para que imite el estilo. |
| **Frontend** | La parte del sistema que se ve en el navegador: pantallas, botones y formularios. |
| **FURIPS** | Formulario Único de Reclamación de las IPS, para reclamar ante el ADRES. |
| **GI** | Consecutivo del oficio de respuesta a una **glosa inicial** (por ejemplo, GI-33-0000-2026). Lo da el auditor. |
| **Glosa** | Objeción de la entidad a todo o parte del valor de una factura. |
| **GR** | Consecutivo del oficio de respuesta a una **glosa ratificada**. |
| **Hash / huella** | Un código que resume un archivo o un texto; si el contenido cambia, la huella cambia. |
| **HIS** | Sistema de información hospitalaria: donde se registra la atención y se factura. |
| **HMAC** | Firma con una clave secreta que permite comprobar que un texto no se cambió. |
| **HUS** | ESE Hospital Universitario de Santander. |
| **IA / LLM** | Inteligencia artificial; un LLM es un modelo de lenguaje que redacta texto (Groq, Claude, Gemini). |
| **IPS** | Institución Prestadora de Servicios de Salud (el hospital). |
| **Juego dorado** | Casos guardados con su resultado correcto, que se prueban en cada cambio sin costo. |
| **Levantamiento** | Cuando la entidad acepta la respuesta y retira la glosa. |
| **LISTO / NO LISTO** | El veredicto del motor sobre si el escrito se puede radicar. |
| **MASIVO** | El archivo de cargue masivo de respuestas o trámites para DGH. |
| **Malla contractual** | El documento de Contratación con los contratos vigentes por pagador. |
| **net22** | El servidor de facturación electrónica del hospital, con las facturas y los RIPS. |
| **OBJECIONES** | El archivo de 16 columnas con el que se cargan las glosas recibidas en DGH. |
| **OCR** | Reconocimiento de texto en una imagen o en un PDF escaneado. |
| **PR (pull request)** | Una solicitud de cambio en GitHub: se revisa y se fusiona. |
| **Pre-auditoría** | Revisar la factura antes de radicarla, para que no la glosen. |
| **Prompt** | El texto con instrucciones y datos que se le manda a la IA. |
| **Quality Gate** | Puerta de calidad. En el código, la batería VERIFICAR (VERDE o ROJO); en el dictamen, un orquestador experimental. |
| **Radicación** | La entrega formal de la factura, o de la respuesta, a la entidad, con número de radicado. |
| **Ratificación** | Cuando la entidad mantiene la glosa después de la respuesta del hospital. |
| **Res. 2284 de 2023** | La resolución del Ministerio de Salud sobre el trámite de glosas y devoluciones. |
| **RIPS** | Registro Individual de Prestación de Servicios: el detalle de la atención en formato del Ministerio. |
| **RPA** | Automatización robótica de procesos: los robots que manejan pantallas. |
| **Share (Y:, Z:)** | Carpetas compartidas de la red del hospital: Y: los soportes radicados, Z: el archivo de glosas. |
| **SIA** | El portal de la ADRES para consultar el estado de las reclamaciones. |
| **SIIFA** | El sistema del Ministerio de Salud para el seguimiento de facturas y glosas, con API oficial. |
| **SIMED** | El portal del Dispensario Médico. |
| **SINAC** | SINAC SC SAS, la empresa del equipo de auditoría; también da nombre a la pre-auditoría y al formato del acta. |
| **SLNSERPRO** | Columna del archivo de OBJECIONES de DGH: el código del servicio de la factura. Nunca se inventa. |
| **SMDLV** | Salario mínimo diario legal vigente: la unidad de las tarifas propias del HUS. |
| **SOAT** | Seguro Obligatorio de Accidentes de Tránsito, y su Manual Tarifario. |
| **Soporte** | El documento que prueba el servicio: historia clínica, orden, autorización, factura, RIPS… |
| **Texto fijo** | Una respuesta aprobada que el motor usa sin IA (por ejemplo, la extemporánea o la ratificada). |
| **Túnel** | La conexión de Cloudflare que publica la página sin abrir puertos del hospital. |
| **UVB** | Unidad de Valor Básico: la unidad del Manual SOAT 2026. |
| **VCO** | El portal de cuentas médicas de COOSALUD. |
| **Zona Ser** | El portal de MUTUAL SER. |

---

## Anexos: el inventario completo, sacado del código

Los anexos A a D se generaron leyendo cada archivo del repositorio el 09-11-2026:
la descripción es la que trae el propio archivo. Donde el archivo no traía
descripción, la escribió esta exposición y lo dice. Si mañana cambia el código, se
regeneran con el mismo procedimiento (Anexo F).

### Anexo A. Las rutas del motor, por grupo

Cada fila es un archivo de `app/api/routers/`. «Rutas» es cuántas direcciones atiende ese grupo (contadas en el código el 09-11-2026). La descripción es la que trae el propio archivo.

| Grupo (archivo) | Prefijo | Rutas | Para qué sirve |
|---|---|---:|---|
| `adjuntos` | `/conciliaciones/{conciliacion_id}/adjuntos` | 4 | Adjuntos (screenshots, documentos) en conciliaciones. |
| `admin` | `/admin` | 79 | Operaciones administrativas peligrosas (reset de datos). |
| `agenda_conciliaciones` | `/agenda-conciliaciones` | 12 | Las rutas del calendario de conciliaciones (29-10-2026). |
| `alertas` | `/alertas` | 5 | Avisos de glosas próximas a vencer: cuáles son, la configuración y el envío del aviso por correo. *(el archivo no trae descripción; la escribió esta exposición)* |
| `analizar` | — | 10 | Endpoint /analizar — entrada principal del motor de glosas (R53 P1). |
| `analytics` | `/analytics` | 10 | Analítica general: métricas, tendencias, ranking de EPS, eficiencia de auditores y reporte ejecutivo. *(el archivo no trae descripción; la escribió esta exposición)* |
| `anomalias` | `/anomalias` | 2 | Router de anomalías / anti-fraude (Ronda 16). |
| `asignacion` | `/asignacion` | 2 | Asignación automática inteligente de glosas. |
| `asistente_maestro` | `/asistente` | 1 | Chat del Asistente Maestro (multi-turn con tool calling). |
| `asistente_predictivo` | `/asistente` | 1 | Asistente Predictivo — endpoint para Ola 4 (Inteligencia Ambiental). |
| `audit` | `/audit` | 8 | Consulta del registro de auditoría (quién hizo qué y cuándo). *(el archivo no trae descripción; la escribió esta exposición)* |
| `auditor_forense` | `/auditor-forense` | 2 | auditor_forense.py — Endpoint para auditoria conversacional de soportes por factura. |
| `auditoria_forense` | `/auditoria-forense` | 2 | Router de auditoría forense — búsqueda por IP e IPs frecuentes. |
| `auth_router` | — | 5 | Inicio y renovación de sesión de los usuarios. *(el archivo no trae descripción; la escribió esta exposición)* |
| `automatizaciones` | `/automatizaciones` | 3 | Centro de Automatización — correr las herramientas desde el navegador. |
| `autopilot` | `/autopilot` | 15 | Router del autopilot de recomendación (Ronda 18). |
| `bandeja` | `/bandeja` | 2 | Ingest IMAP de la bandeja institucional (skeleton). |
| `bandeja_glosas` | `/bandeja-glosas` | 10 | Las rutas de la bandeja de glosas de la página nueva (29-10-2026). |
| `bots` | `/bots` | 12 | Los bots del hospital, ADMINISTRADOS desde la plataforma. |
| `busqueda_semantica` | `/busqueda-semantica` | 2 | Búsqueda semántica (por significado, no por keyword) con Claude como re-ranker. |
| `buzon` | `/buzon` | 5 | El buzón como centro de control (06-11-2026). |
| `chat_glosa` | `/chat-glosa` | 1 | Chat conversacional sobre una glosa específica (Ronda 8). |
| `chat_history` | `/chat-history` | 6 | Historial persistente del Asistente Maestro. |
| `comentarios` | `/glosas/{glosa_id}/comentarios` | 4 | Hilo de comentarios por glosa (colaboración entre el equipo). |
| `comentarios_thread` | `/comentarios-thread` | 4 | Comentarios threaded por seccion del dictamen. |
| `conciliacion` | `/conciliaciones` | 44 | Mesa de conciliación y acta: abrir la mesa, cuadrar renglones, armar y bajar el acta en Excel y PDF. *(el archivo no trae descripción; la escribió esta exposición)* |
| `consulta_normativa` | `/consulta-normativa` | 3 | Router de consulta normativa — R79 P2. Endpoints: POST /consulta-normativa — busca en la biblioteca normativa. GET /consulta-normativa/normas — lista el índice de normas. GET /consulta-norma |
| `consulta_soportes` | `/consultas` | 1 | POST /consultas/soportes — preguntarle a los PDF desde «Analizar glosa». |
| `contratos` | `/contratos` | 20 | Contratos por entidad: cláusulas, tarifas, documentos del share y el contrato vigente (MG-13). *(el archivo no trae descripción; la escribió esta exposición)* |
| `credenciales` | `/credenciales` | 4 | Vault de credenciales de plataformas EPS — endpoints (jun-2026). |
| `cups` | `/cups` | 4 | Búsqueda en el catálogo CUPS (Ronda 50 Paso 4). |
| `dashboard_ejecutivo` | `/dashboard-ejecutivo` | 2 | El Mando ejecutivo (`/vivo`, una sola foto) y la plata recuperada. Hasta el 11-11-2026 eran 4 rutas: `/operacion` y `/detector-actividad` se quitaron. |
| `diagnostico` | `/admin/diagnostico` | 3 | diagnostico.py — Status / Diagnostic page del motor (A.2 del plan UX). |
| `diagnostico_calidad` | `/admin/diagnostico-calidad` | 1 | Diagnóstico de calidad del dictamen, servido por HTTP. |
| `dictamen_pdf` | `/dictamen-pdf` | 1 | PDF profesional del dictamen. Genera PDF con membrete institucional HUS, tipografia premium, tabla de identificacion, secciones formateadas y hash SHA-256 de integridad. Listo para firmar/en |
| `dos_fa` | `/2fa` | 6 | 2FA TOTP para cuentas con rol sensible. Flujo: 1. Usuario llama POST /2fa/setup → obtiene secret + QR + códigos de respaldo 2. Escanea el QR en Google Authenticator / Authy / 1Password 3. Ll |
| `entrada_unica` | `/entrada-unica` | 13 | La entrada única (06-11-2026): subir el libro de Cartera y ver qué encontró el motor. |
| `eventos_live` | `/eventos` | 5 | Server-Sent Events (SSE) para importación masiva y notificaciones en tiempo real. |
| `export_erp` | `/export-erp` | 1 | Export a ERP contable: apagado desde el 11-11-2026. La ruta contesta que no está disponible y por qué. |
| `exportar` | `/exportar` | 1 | Export al formato DGH (Excel de 26 columnas canónicas). |
| `firma` | `/firma` | 1 | Router de firma digital — R85 P1. Endpoints: POST /firma/verificar — verifica la integridad de un dictamen firmado. |
| `glosas` | `/glosas` | 135 | El núcleo de la glosa: historial, importar recepción, analizar y re-analizar, refinar, estados, exportes y lotes. *(el archivo no trae descripción; la escribió esta exposición)* |
| `glosas_adres` | `/glosas-adres` | 19 | Glosas ADRES — el paquete de glosas dentro del sistema. |
| `glosas_stats` | — | 171 | Estadísticas y analítica del módulo de glosas. |
| `gobierno_ia` | `/gobierno-ia` | 2 | Gobierno de IA: cuánto gasta la IA, en qué, quién la usa y con qué caché. |
| `health` | — | 5 | Endpoints de health-check y diagnóstico (R51 P6). |
| `herramientas_avanzadas` | `/herramientas` | 8 | Endpoints: multi-concepto, detector masa, simulador, learning loop. |
| `herramientas_pdf` | `/herramientas-pdf` | 3 | Herramientas PDF del motor (tipo iLovePDF), 07-10-2026. |
| `ia_status` | `/ia-status` | 2 | Status y roles de los proveedores IA del motor. |
| `informe_radicacion_y` | `/radicacion-y` | 4 | Informe de lo radicado en el servidor de radicación (Y:). |
| `informes` | `/informes` | 3 | Informes ejecutivos PDF para Gerencia y Junta Directiva. |
| `inteligencia` | `/inteligencia` | 1 | Centro de Inteligencia: el sistema dice qué hacer hoy, no solo qué pasó. |
| `lotes` | `/lotes` · `/agente/lotes` | 9 | Lotes de portal: subida del Excel consolidado + cola del agente local. |
| `malla` | `/malla` | 4 | Malla contractual: qué contrato rige, hasta cuándo, y qué ya venció. |
| `maos` | `/maos` | 5 | Material de osteosíntesis: precio institucional y defensa lista para pegar. |
| `mi_desempeno` | `/mi-desempeno` | 3 | Dashboard individual del gestor con KPIs personales, ranking y logros. |
| `mi_dia` | `/mi-dia` | 1 | «Mi día» — la pantalla de entrada del gestor. Tres columnas y nada más: responder lo que llegó, revisar lo que el motor marcó y radicar lo que está listo. El resto de pantallas sigue ahí par |
| `notas_privadas` | `/notas-privadas` | 4 | Notas privadas por glosa, una por gestor. |
| `notificaciones` | `/notificaciones` | 3 | Router de notificaciones personales (Ronda 25). |
| `objeciones_dgh` | `/objeciones-dgh` | 5 | Objeciones para DGH — armar el archivo de cargue desde la pantalla. |
| `papelera` | `/papelera` | 5 | Papelera con soft-delete y restauración dentro de 30 días. |
| `pdf` | — | 1 | Endpoint /pdf/ocr — extracción de texto de PDF con OCR opcional (R51 P6). |
| `plantillas` | `/plantillas` | 6 | Plantillas de respuesta por tipo de glosa. *(el archivo no trae descripción; la escribió esta exposición)* |
| `plantillas_gold` | `/plantillas-gold` | 12 | Biblioteca de plantillas 'gold' — argumentos que ganaron la glosa. |
| `por_detras` | `/por-detras` | 2 | Cómo va un trabajo que corre por detrás, y su respuesta cuando termina. |
| `pre_auditoria` | `/pre-auditoria` | 4 | API de la PRE-AUDITORÍA CONCURRENTE (V3, Pilar 2). |
| `preauditoria` | `/preauditoria` | 33 | API del módulo de PRE-AUDITORÍA SINAC (v2 — el consolidado como base de datos). |
| `preset_filtros` | `/presets-filtros` | 5 | Presets de filtros guardados por usuario para Mis Glosas / Historial. |
| `push` | `/push` | 5 | Notificaciones push web (Web Push API). El frontend registra un service worker y obtiene una PushSubscription. El backend la guarda asociada al usuario. Para enviar, se requiere: - VAPID_PUB |
| `pwa` | — | 12 | Endpoints PWA y assets estáticos del shell de la app (Ronda 51 Paso 6). |
| `quality_gate_stats` | `/sistema` | 2 | Endpoint de estadísticas del Quality Gate. |
| `radicacion` | `/radicacion` | 12 | Despacho de la radicación autónoma en portales (V3, Pilar 1). |
| `radicar_facturas` | `/radicar-facturas` | 9 | Radicar facturas: el flujo de cuatro pasos (04-11-2026, RF-10). |
| `rutas_factura` | `/rutas-facturas` | 5 | Mapeo factura HUS -> ruta de carpeta de soportes en el share local. |
| `salud_total` | `/api/salud-total` | 3 | Pantalla «Salud Total»: notificación de glosas → archivo de respuesta. |
| `sistema` | `/sistema` | 44 | Router de salud del sistema (Ronda 17). Endpoints: GET /sistema/salud Reporte consolidado de BD + scheduler + bots + anomalías + métricas. Solo coordinador / super admin. GET /sistema/salud/ |
| `snippets` | `/snippets` | 4 | Snippets: atajos de texto rápido para el redactor de glosas. |
| `soportes` | `/soportes-auto` | 10 | Endpoints para auto-descubrimiento de soportes en el share de radicación. |
| `sugerencias` | — | 5 | R369: feedback in-app — gestores reportan bugs, ideas, mejoras. |
| `tareas_diarias` | `/usuarios/yo/tareas` | 5 | Checklist de tareas diarias del gestor. |
| `tarifa_liquidador` | `/tarifa-liquidador` | 5 | Liquidador en línea de tarifas SOAT (UVB) y Propias HUS (SMDLV). |
| `tarifas_contratadas` | `/tarifas-contratadas` | 7 | Tarifas contratadas por EPS: endpoints admin para cargar/consultar el catálogo de tarifas pactadas por contrato. |
| `usuarios` | `/usuarios` | 49 | Usuarios, roles, carga de trabajo, desempeño y preferencias de cada gestor. *(el archivo no trae descripción; la escribió esta exposición)* |
| `validador` | `/validador` | 1 | Endpoint checklist pre-radicación. |
| `validador_adres` | `/validador-adres` | 4 | El validador ADRES/FURIPS y el buscador de autorizaciones, en el portal. |
| `versiones` | `/glosas/{glosa_id}/versiones` | 4 | Historial de versiones del dictamen + restauración. |
| `vida` | `/vida` | 4 | Capa de Vida — endpoints que le dan calidez y proactividad al motor. |
| `workflow` | `/workflow` | 5 | Los estados de la glosa y sus cambios (RADICADA, RESPONDIDA, RATIFICADA, CONCILIADA, LEVANTADA…). *(el archivo no trae descripción; la escribió esta exposición)* |

**Total: 969 rutas en 88 grupos.**


### Anexo B. Los servicios del motor (la lógica de negocio)

Cada fila es un archivo de `app/services/`, con su tamaño en renglones y la primera frase de su propia descripción. Los marcados «DEPRECATED» son restos vacíos que nadie usa (auditoría del 06-11-2026).

| Servicio | Renglones | Qué hace (según el archivo) |
|---|---:|---|
| `acta_conciliacion_armar` | 1907 | Arma el ACTA SINAC a partir de la lista de facturas y el archivo de la EPS. |
| `acta_conciliacion_excel` | 930 | El acta de conciliación que se trabaja a mano en Excel, leída y cuadrada. |
| `acta_conciliacion_pdf` | 591 | El acta de conciliación en PDF, con la cara del acta N° 868 (06-10-2026). |
| `acta_desacuerdo` | 244 | Acta de Desacuerdo: el documento que escala el caso a la Supersalud (V2, Pilar 5). |
| `actividad` | 119 | Saber si hay alguien trabajando en el portal ahora mismo. |
| `acuerdo_de_voluntades` | 172 | «IPS SIN ACUERDO DE VOLUNTADES VIGENTE»: la respuesta del hospital. |
| `agenda_conciliaciones` | 1112 | El calendario de conciliaciones (29-10-2026). |
| `alerta_service` | 233 | Servicio de alertas por correo electrónico para el Motor de Glosas HUS. |
| `analizador_motivo_eps` | 617 | Analizador del motivo de la EPS (R-cerebro mejora #6). |
| `anexos_soportes` | 1359 | Los anexos técnicos de soportes: lo que el motor SABE y lo que NO. |
| `anthropic_endpoint` | 233 | Punto único por donde el motor habla con Claude. |
| `aprendizaje_diff` | 239 | Aprendizaje por DIFF entre versiones de dictamen. |
| `aprendizaje_feedback` | 262 | Aprendizaje por retroalimentación de la EPS (Ronda 3). |
| `armar_paquete` | 673 | Radicar facturas, paso 2: armar el paquete (04-11-2026, RF-10 y RF-09). |
| `asistente_maestro` | 827 | asistente_maestro.py — IA conversacional unificada con tools que cubre TODAS las capacidades del sistema en una sola interfaz. |
| `auditor_dictamen` | 240 | Auditoría automática del dictamen antes de marcarlo como RESPONDIDA. |
| `auditor_forense` | 876 | auditor_forense.py — IA conversacional para auditoria profunda de soportes documentales por factura. |
| `auditor_glosa` | 358 | Auditor pre-IA de glosas (R-cerebro #9). Antes de gastar tokens del LLM, este módulo HACE auditoría real: compara lo que la EPS afirma en el texto de la glosa contra los datos verificados de |
| `auto_pilot_decision` | 248 | auto_pilot_decision.py — Decide si un dictamen es "auto-enviable" sin intervención humana, basándose en confianza del scorer + ausencia de señales de "caso difícil". |
| `auto_pilot_worker` | 365 | Auto-Pilot Zero-Touch con las cuatro salvaguardas del auditor (V2, Pilar 2). |
| `auto_responder_service` | 920 | Auto-responder de glosas importadas masivamente. |
| `automatizaciones` | 515 | Centro de Automatización: correr las herramientas desde la aplicación. |
| `autopilot_service` | 250 | Autopilot de recomendación (Ronda 18). Combina TODO lo construido hasta ahora (ML predictor + plantillas Gold + detector de anomalías + dictamen IA) para clasificar cada glosa en uno de cuat |
| `autopiloto_nivel` | 140 | Auto-piloto graduado por confianza — clasifica cada glosa en uno de tres niveles para que el gestor sepa cuánta intervención necesita. |
| `backup_sqlite` | 156 | Backup automático de la base SQLite al volumen persistente de Fly. |
| `banco_respuestas_hus` | 593 | Banco de respuestas reales del HUS — few-shots por familia de glosa. |
| `bandeja_glosas` | 1472 | La bandeja de glosas de la página nueva (29-10-2026). |
| `bot_mensajeria` | 215 | Bots de mensajería (WhatsApp / Telegram) — skeleton pragmático. |
| `bots_hus` | 1478 | Todos los bots del hospital, administrados desde la plataforma. |
| `buzon` | 557 | El buzón del motor como centro de control (06-11-2026). |
| `calibracion_dificultad` | 146 | Calibración del prompt por dificultad histórica del par (eps, código). |
| `catalogo_eps` | 293 | Catálogo de entidades pagadoras reales, más allá de las que tienen contrato cargado. |
| `catalogo_glosas` | 644 | Catálogo completo del Manual Único de Devoluciones, Glosas y Respuestas (Anexo Técnico No. |
| `causales_devolucion` | 78 | Las causales de devolución de la Res. 2284 de 2023, con su texto oficial (RF-05). Yesid, 04-11-2026, con el PDF de la resolución: «para que el motor extraiga el texto exacto de las 4 causale |
| `centro_documental` | 224 | Centro Documental: todos los documentos de un expediente, organizados solos. |
| `centro_inteligencia` | 441 | Centro de Inteligencia: la lista priorizada de QUÉ HACER HOY. |
| `cifrado` | 105 | Cifrado de campos sensibles con Fernet (AES-128 AEAD). |
| `citation_verifier` | 4420 | citation_verifier.py — Valida que las normas y citas legales en el dictamen correspondan al texto real del corpus normativa_completa. |
| `clausulas_anti_rebatimiento` | 291 | clausulas_anti_rebatimiento.py — Pre-anulación de contra-argumentos EPS típicos ============================================================================== Cuando una EPS recibe una respu |
| `codigo_auditor` | 57 | El código interno de un usuario, para mostrar en vez de su nombre. |
| `cola_bots` | 72 | Encolar un bot del PC (06-11-2026). Lo mismo para la tarjeta de la pantalla de Bots (`POST /bots/{bot_id}/ejecutar`) y para «Subir Excel», que lanza el robot de MUTUAL desde un proceso: se v |
| `conceptos_nota_hus` | 397 | Los conceptos de nota crédito del HUS, como dato. |
| `conciliador_ia` | 296 | Conciliador IA — preparador de audiencias de conciliación. |
| `confianza_dictamen` | 139 | Confianza visible (Capa de Vida, ronda 32). |
| `confidence_scorer` | 442 | confidence_scorer.py — Calcula un score de confianza 0.0-1.0 para cada dictamen generado por la IA. |
| `consulta_soportes` | 2357 | Preguntarle a los PDF de los soportes desde la caja de «Analizar glosa». |
| `contexto_contractual_enriquecido` | 1022 | Contexto contractual enriquecido para el prompt de la IA. |
| `contrato_sin_fecha` | 624 | Sin la fecha del servicio, el escrito no afirma la vigencia ni la tarifa del contrato. |
| `contratos_share` | 838 | Contratos y tarifas del share: qué documentos hay por EPS y cuál se propone como vigente. |
| `copy_calido` | 80 | Copy cálido — micro-textos con calidez humana para la "Capa de Vida". |
| `cotejo_fechas_atencion` | 184 | Cotejo de las fechas de atención: lo que dice el RIPS contra lo demás. |
| `credenciales_vault` | 247 | Vault cifrado de credenciales de plataformas EPS/entidades. |
| `cups_soat_service` | 339 | Homologador CUPS → SOAT (tarifación) — Manual Único Res. |
| `defensa_clinica` | 277 | Banco de defensas clínicas de referencia para tecnología de alto costo. |
| `detector_anomalias` | 250 | Detector de anomalías / anti-fraude (Ronda 16). |
| `detector_copia` | 89 | Detector de copia textual entre el dictamen IA y los ejemplos Gold inyectados (R-cerebro mejora #7). |
| `detector_requiere_soportes` | 326 | Detector "REQUIERE_SOPORTES" — gating gratis sin tokens. |
| `dictamen_directo` | 309 | Generador de dictamen DIRECTO sin LLM (R-cerebro #10). |
| `dictamen_pdf` | 703 | PDF radicable de la respuesta de glosa (documento formal). |
| `dictamen_postprocesor` | 353 | Post-procesadores del dictamen IA aplicados antes de persistir. |
| `dictamen_secciones` | 250 | División del dictamen multi-código en secciones por código (jun-2026). |
| `dictamen_stale` | 247 | Detección de dictámenes obsoletos (stale) tras carga de tarifas/contratos. |
| `digest_ejecutivo` | 11 | DEPRECATED: digest ejecutivo removido en cleanup mayo 2026. |
| `digest_scheduler` | 18 | DEPRECATED: digest scheduler removido en cleanup mayo 2026. |
| `dosis_del_escrito` | 393 | Cuántas dosis dice el escrito de la IA que están probadas (partición por dosis). |
| `egreso_rips_service` | 225 | Los meses desde el egreso, para el Excel del consolidado y los envíos. |
| `email_service` | 1267 | Envío de correos del motor: avisos, el Excel de cada gestor tras la importación y notificaciones. *(el archivo no trae descripción; la escribió esta exposición)* |
| `entrada_unica` | 1128 | La entrada única: el auditor sube el libro de Cartera y el motor lo revisa (06-11-2026). |
| `envios_factura` | 710 | Cómo va cada factura en el portal de su entidad (06-11-2026, entrega 2). |
| `eps_del_texto` | 111 | ¿La EPS del formulario es la misma que nombra el texto de la glosa? |
| `errores_de_archivo` | 60 | El Excel que no abre, dicho para el auditor. |
| `estado_ia_modelos` | 249 | Qué inteligencia artificial está escribiendo hoy, para la pantalla. |
| `evidencia_adres_pdf` | 310 | PDF de evidencia de una factura auditada del paquete ADRES. |
| `excel_radicable` | 1160 | Generador del «Excel radicable» — formato institucional ESE HUS. Jun-2026 (directiva del dueño): el archivo que se radica ante la entidad pagadora debe replicar el formato del entregable RES |
| `exportar_dgh` | 624 | Exportador formato DGH (Ronda 35) — estructura EXACTA para cargar al sistema. |
| `exportar_gerencial` | 7 | DEPRECATED: exportar gerencial removido en cleanup mayo 2026. |
| `extemporaneidad_texto` | 251 | Detección de extemporaneidad desde el TEXTO de la glosa (Ronda 32). |
| `extractor_clausulas_contrato` | 434 | extractor_clausulas_contrato.py — Lee el PDF de un contrato y extrae las cláusulas contractuales relevantes al proceso de glosas, usando Claude. |
| `extractor_factura` | 277 | Extractor automático de datos de facturas médicas desde PDF. |
| `extractor_folios` | 955 | extractor_folios.py — Detecta folios, páginas y referencias documentales ========================================================================= Analiza el texto extraído de los PDFs adjun |
| `factura_de_compra` | 1208 | La glosa del Dispensario por «dispositivo sin factura de compra»: el texto del 17-09. |
| `factura_xml` | 130 | Lo que dice la factura electrónica en su XML, en pocas líneas para la IA. |
| `fechas_declaradas_factura` | 308 | Las fechas de atención que el hospital DECLARÓ, para contrastar el RIPS. |
| `festivos_colombia` | 177 | El calendario colombiano completo, calculado — no copiado a mano. |
| `few_shot_gold` | 1528 | Few-shot dinámico de dictámenes ganadores (R-cerebro mejora #2). |
| `ficha_liquidador` | 1449 | La ficha del Liquidador de tarifas: lo que la pantalla muestra alrededor de la calculadora. |
| `firma_digital` | 100 | Firma digital de dictámenes usando HMAC-SHA256. |
| `forense_con_groq` | 137 | El mapa de folios armado por Groq con el texto extraído de los PDF. |
| `formula_tarifa` | 150 | La cuenta escrita de una tarifa SOAT: lo que el auditor le enseña a la EPS. |
| `gemini_service` | 252 | Servicio Google Gemini API (tercer proveedor IA gratis). |
| `generador/tarifas` | 597 | La cuenta de una glosa de tarifa, escrita por el motor (30-09-2026). |
| `gestor_adres` | 84 | Quién está trabajando cada factura del ADRES, cuando la macro no lo dice. |
| `glosa_ia_prompts` | 6932 | glosa_ia_prompts.py — Motor de Glosas HUS v6.0 ======================================================= Prompts especializados, contratos reales y 4 variantes de respuesta por concepto (FA · SO · CO · CL · TA) para la ESE HUS. |
| `glosa_service` | 25980 | El corazón del dictamen: arma el pedido a la IA, llama a los proveedores, limpia y frena el escrito y lo guarda. *(el archivo no trae descripción; la escribió esta exposición)* |
| `glosas_adres_excel` | 1031 | El informe en Excel del paquete de Glosas ADRES. |
| `grabadora_glosas` | 737 | Grabadora de glosas: cada glosa que pasa por el motor queda guardada en el PC. |
| `health_monitor` | 322 | Monitor de salud del sistema (Ronda 17). Un único endpoint que responde la pregunta del gestor cada mañana: «¿todo está funcionando okay?». Consolida varias señales: - BD: ping + latencia qu |
| `hecho_sin_historia_clinica` | 1210 | El hecho que afirma la entidad y que el escrito no puede desmentir sin la historia clínica. |
| `herramientas_pdf` | 782 | Herramientas PDF del motor: lo de iLovePDF, sin sacar el archivo del hospital. |
| `homologador_cups` | 585 | Homologador de códigos CUPS — Resolución 2641 de 2025 (Ronda 45). |
| `ia_auditora_proactiva` | 325 | IA Auditora Proactiva — Pre-análisis automático de glosas pendientes. |
| `ia_router` | 202 | IA Router — selecciona el modelo óptimo para cada caso. |
| `ia_tools` | 363 | ia_tools.py — Definición de herramientas (tool use / function calling) que Claude puede invocar durante el análisis de una glosa. |
| `informe_gestion` | 607 | El informe de gestión de la página nueva (29-10-2026). |
| `informe_radicacion_y` | 3371 | Informe de lo radicado en el servidor de radicación (la unidad Y:). |
| `inteligencia_ambiental` | 248 | Inteligencia Ambiental — la app anticipa lo que el usuario necesita. |
| `liquidador_cirugias` | 370 | Liquidador de cirugías por grupo quirúrgico — Manual SOAT 2026. |
| `lo_que_pide_la_entidad` | 748 | Qué está pidiendo la entidad, en sus propias palabras. |
| `lotes_recepcion` | 577 | Los lotes de la IA de cada importación de recepción: cuáles corren, cuántas glosas tienen respuesta de verdad, y cómo se retoma lo que quedó a medias. |
| `lotes_service` | 334 | Lotes de portal — Fase 1 de la app unificada (jul-2026). |
| `malla_contractual` | 787 | La malla de contratación del HUS, como dato — y qué contrato regía cuándo. |
| `mallas_conciliacion_entidad` | 1750 | Las «mallas» de conciliación de la entidad: su trabajo, dentro de la mesa. QUÉ ES. Hay entidades que no se sientan a la mesa renglón por renglón: mandan su trabajo de conciliación ya hecho. |
| `mantenimiento` | 175 | Tareas de mantenimiento de BD (R57 P1). Funciones idempotentes que se pueden invocar: - manualmente vía endpoint admin (para forzar limpieza) - desde un scheduler diario (cron en startup hoo |
| `mantenimiento_scheduler` | 89 | Scheduler diario de mantenimiento (R57 P2). |
| `maos` | 612 | Material de osteosíntesis: el precio institucional y la norma que lo respalda. |
| `marcas_de_bloqueo` | 305 | Las marcas con que el motor deja un escrito sin radicar, y qué clase de motivo es cada una. |
| `memoria_gestor` | 275 | Memoria del gestor — la IA aprende el estilo de cada auditor. |
| `mesa_conciliacion` | 2024 | La mesa de conciliación: el acta vive en el motor mientras se trabaja. |
| `metricas_autopilot` | 97 | Métricas de autopilot: cuántas glosas cerró la IA sola (Ronda 32). |
| `mi_dia` | 174 | «Mi día» — las tres cosas que el gestor hace de verdad en el día. Idea del 26-08-2026. Hay 32 pantallas para un gestor que, en el día a día, hace tres cosas: responder lo que llegó, revisar |
| `ml_ratificacion` | 241 | ML predictivo de ratificación (Ronda 12). |
| `modelos_anthropic` | 75 | Qué modelo de Anthropic usa el motor, y qué acepta ese modelo. |
| `modelos_groq` | 366 | El catálogo único de los modelos de Groq que puede usar el motor. |
| `motor_proceso` | 325 | Quién está atendiendo: proceso, hora de arranque y clave de IA en uso. |
| `motor_vencimientos` | 410 | Motor de Vencimientos — capacidad del núcleo (SINAC OS). |
| `multi_agent` | 315 | multi_agent.py — Foundation del pipeline multi-agente. |
| `multi_agente` | 783 | Arquitectura multi-agente para dictámenes jurídicos premium. |
| `multi_codigo` | 1217 | Un dictamen por código para glosas multi-código (jun-2026). |
| `multi_concepto` | 144 | multi_concepto.py — Detección y manejo de glosas con múltiples códigos ======================================================================= Cuando una glosa tiene varios códigos (ej. |
| `net22_facturas` | 332 | Las facturas expedidas, leídas del servidor de facturación electrónica (net22). |
| `normativa` | 416 | Catálogo de normativa colombiana vigente para glosas médicas. |
| `normativa_completa` | 4158 | normativa_completa.py — Biblioteca comprehensiva de normativa colombiana ========================================================================= Base de conocimiento para consulta de auditores y motor de respuestas a glosas. |
| `normativa_grafo` | 290 | normativa_grafo.py — Foundation del Knowledge Graph de normativa. |
| `notificaciones_usuario` | 182 | Notificaciones consolidadas del usuario logueado (Ronda 25). |
| `objeciones_dgh_service` | 1275 | Objeciones para DGH — armar el archivo de cargue desde la aplicación. |
| `oficio_devolucion_pdf` | 485 | PDF del oficio de devolución de pre-auditoría (DEV-PRE-AUD-####-AAAA). |
| `pagador_normalizer` | 183 | Normaliza el nombre de la EPS / entidad pagadora. |
| `palabras_mal_escritas` | 172 | Las palabras del escrito que la IA escribió mal. |
| `pdf_fallback_patch` | 141 | Monkey patch: cadena de fallback de PDFs para GlosaService. |
| `pdf_service` | 267 | Lectura del texto de los PDF de soporte con programas gratuitos (pdfplumber y PyPDF2). *(el archivo no trae descripción; la escribió esta exposición)* |
| `pdf_to_images` | 100 | Conversion PDF a imagenes PNG. Util cuando un proveedor IA no tiene PDF nativo pero si tiene multi-modal con imagenes (Gemini, Groq vision, OpenAI vision). Usa pdfplumber (ya en requirements |
| `perfil_eps` | 238 | perfil_eps.py — Perfil de estilo argumental por entidad pagadora =================================================================== Cada EPS tiene patrones característicos de auditoría: qué |
| `perfil_pagador` | 127 | Motor Universal: el perfil único de cada pagador. |
| `perfiles_lote` | 198 | Qué pagadores se pueden encolar, y con qué bot — declarado como dato. |
| `plan_de_trabajo` | 185 | Qué hacer con cada glosa, en una sola frase que el gestor pueda seguir. |
| `plata_de_la_version` | 378 | ¿El papel de una versión vieja dice la misma plata que la glosa hoy? |
| `plata_recuperada` | 243 | Cuánta plata se glosó y en qué terminó — mes a mes y EPS por EPS. |
| `plazo_envio_facturacion` | 89 | El plazo de Facturación para entregar la factura a Pre-auditoría: 12 días hábiles. |
| `plazo_radicacion` | 78 | El plazo para radicar una factura de la Pre-auditoría: 22 días hábiles. |
| `por_detras` | 174 | Trabajos pesados que corren por detrás, sin una conexión abierta esperando. |
| `posthog_service` | 165 | PostHog (product analytics) — tracking server-side de eventos clave. |
| `preauditoria_adres` | 2000 | Pre-auditoría de paquetes de glosas del ADRES. |
| `preauditoria_atencion_service` | 174 | La revisión de fechas y plazo de una factura del ADRES, de punta a punta. |
| `preauditoria_concurrente` | 264 | El motor de la Pre-Auditoría Concurrente (V3, Pilar 2). |
| `preauditoria_contrato` | 331 | El contrato de la Pre-Auditoría Concurrente (V3, Pilar 2). |
| `preauditoria_cruce_clinico` | 290 | El cruce clínico de la Pre-Auditoría Concurrente (V3, Pilar 2). |
| `preauditoria_excel` | 819 | El Excel del consolidado de PRE-AUDITORÍA, hecho para leerse. |
| `preauditoria_reglas_duras` | 771 | Las reglas duras de la Pre-Auditoría Concurrente (V3, Pilar 2). |
| `preauditoria_rips` | 565 | Del RIPS del HIS al lenguaje del motor (V3, Pilar 2 — 04-09-2026). |
| `preauditoria_service` | 2681 | Lógica de negocio de PRE-AUDITORÍA SINAC (v2 — el consolidado como base de datos). |
| `predictor_glosas` | 234 | Predictor de glosas — evalúa el riesgo de que una factura sea glosada antes de radicarla ante la EPS. |
| `preferencia_ia` | 92 | Lo que se escoge para UN análisis: «Automático» |
| `prescripcion_adres` | 204 | Cuánto tiempo lleva una cuenta desde el egreso, y si ya se pasó del plazo. |
| `procesos_entrada` | 899 | Los procesos de la entrada única: quién subió qué, qué se hizo y qué salió (06-11-2026). |
| `progreso_analisis` | 62 | Progreso en vivo del análisis de glosas via SSE. |
| `quality_gate/orchestrator` | 272 | Quality Gate Orchestrator — orquesta el pipeline completo. |
| `quality_gate/post_validator` | 930 | Post-validador: checks deterministic DESPUÉS de que la IA generó el dictamen. |
| `quality_gate/pre_validator` | 462 | Pre-validador: checks deterministic ANTES de llamar a la IA. |
| `quality_gate_adapter` | 267 | Adapter Quality Gate ↔ GlosaService. Conecta el `_llamar_ia` del GlosaService con el orchestrator del Quality Gate, permitiendo activarlo via feature flag QUALITY_GATE_ENABLED. Filosofía: - |
| `quality_gate_recorder` | 170 | Registro determinístico de ejecuciones del Quality Gate en BD. |
| `radicacion_entidades` | 339 | Radicación ante entidades, R1: preparar sin enviar nada (03-11-2026). |
| `radicacion_eps` | 584 | Radicación autónoma en los portales de las EPS (V3, Pilar 1). |
| `radicar_facturas` | 346 | Radicar facturas, paso 1: Revisar (04-11-2026, RF-10 y RF-11). |
| `radicar_marcas` | 346 | Radicar facturas, paso 3: Radicar (04-11-2026, RF-10; lo propuso Claude, RF-12). |
| `rag_normativa` | 312 | RAG de normativa colombiana de salud. Ronda 7. Indexa el cuerpo normativo que ya está en normativa_completa.py + citas frecuentes y ofrece búsqueda semántica liviana (TF-IDF-like) para: 1. S |
| `rag_service` | 271 | rag_service.py — Recuperación de glosas históricas similares (precedentes internos) usando BM25 nativo (sin dependencias externas). |
| `rate_limit_ia` | 141 | Rate limiter unificado para endpoints de IA (Ronda 50 Paso 3). |
| `recepcion_excel_response` | 998 | Generador del Excel-respuesta que se envía a los gestores tras la importación de recepción. |
| `recepcion_service` | 2080 | RecepcionService ================ Procesa el archivo Excel enviado por el equipo de recepción de glosas. |
| `reglas_casos_fno` | 702 | Reglas deterministas para las contradicciones que un modelo de lenguaje no puede "razonar" solo (casos F–O, 02-09-2026). |
| `repeticion_glosas` | 547 | Repetir las glosas grabadas con el código de hoy, sin llamar a la IA. |
| `resoluciones_hus` | 193 | Las resoluciones del hospital que acompañan la respuesta de una glosa. |
| `resolver_entidad` | 141 | Resolución de nombre de entidad/EPS para UI (Ronda 36). |
| `respuestas_glosa_enviadas` | 747 | Los soportes de la respuesta de glosa que ya se le envió a la entidad. |
| `resultados_analisis` | 223 | Dónde se guarda el resultado de un análisis que corre en el fondo. |
| `resultados_masivo` | 118 | Dónde vive el estado de un LOTE de análisis masivo (endpoint /analizar/masivo/). |
| `riesgo_ratificacion` | 178 | riesgo_ratificacion.py — Indicador heurístico de riesgo de ratificación ======================================================================== Calcula la probabilidad de que una EPS ratifi |
| `rips_fechas_atencion` | 319 | Las fechas de ingreso y egreso que dice el RIPS de una factura. |
| `rips_localizador` | 250 | Dónde está el RIPS de una factura en el servidor de facturación electrónica. |
| `routing_complejidad` | 273 | Detector compartido de COMPLEJIDAD para enrutar a Claude (Anthropic). |
| `salud_total_ia` | 368 | «Analizar con IA» de Salud Total: cada glosa pasa por el motor de verdad. OT-045 · 13-08-2026. El botón «Analizar con IA (Análisis completo)» de la pantalla de Salud Total existía desde ante |
| `salud_total_service` | 709 | Pantalla Salud Total: lee la notificación de glosas y arma el archivo de respuesta de esa entidad. *(el archivo no trae descripción; la escribió esta exposición)* |
| `snippets_service` | 163 | Snippets: los atajos de texto del gestor. |
| `soportes_autodiscovery_service` | 1200 | Auto-descubrimiento de soportes en el share de radicación. |
| `soportes_contrato` | 232 | El contrato de lo que el indexador de soportes puede devolver. |
| `soportes_reindex_scheduler` | 173 | Scheduler diario de reindexación del share de soportes. |
| `subconceptos_glosa` | 400 | Detector de sub-conceptos dentro de una glosa de un solo código. |
| `sugerencia_mesa` | 378 | La sugerencia de la mesa: ¿aceptar o no aceptar esta glosa? |
| `tabla_pdf_entre_hojas` | 154 | Tablas de PDF que siguen en la hoja siguiente sin quedar «montadas». |
| `tarifa_lookup_service` | 1008 | Servicio de consulta y evaluación de tarifas pactadas. |
| `tarifas_excel_parser` | 1251 | Parser de Excel de tarifas contratadas. Soporta múltiples formatos: - Famisanar 3 hojas (Anexo 3 / 3.1 / 3.2) - Dispensario (hoja plana con CUPS + PRECIO DE REFERENCIA) - Otros formatos gené |
| `tarifas_oficiales` | 1454 | Catálogo oficial de tarifas ESE HUS (Res. |
| `tenancy` | 109 | Multi-tenancy (Ronda 14) — skeleton para escalamiento SaaS. |
| `texto_fijo_batch` | 134 | Retro-aplicación batch del detector de texto fijo (Ronda 22). |
| `texto_fijo_detector` | 312 | Detector central de casos con texto fijo (Ronda 21). |
| `tiempos_peticiones` | 169 | Cuánto tarda cada pantalla del motor. Para dejar de adivinar. 11-09-2026. Yesid: «*ayúdame a mirar por qué está tan lenta la plataforma*». Y no había con qué: el motor **no anotaba en ningun |
| `ubicacion_soportes` | 1833 | Dónde está, exactamente, el soporte dentro de los PDF radicados de la factura. |
| `uvb` | 221 | Unidades tarifarias 2026 — UVB (SOAT) y FACTOR SMDLV (tarifas propias HUS). |
| `validador_adres_service` | 278 | Núcleo del validador ADRES/FURIPS, compartido por sus dos entradas. |
| `validador_dictamen` | 1416 | validador_dictamen.py — Checklist pre-radicación de 10 puntos ============================================================== Evalúa un dictamen antes de radicarlo ante la EPS. |
| `vencimiento_dinamico` | 163 | Días restantes del plazo legal, calculados EN CALIENTE (V2, Pilar 4). |
| `veredicto_guardado` | 162 | El veredicto del motor, guardado con la glosa (29-10-2026). |
| `vigia_del_bucle` | 133 | Vigía del bucle del motor: si se traba, deja dicho dónde y se reinicia. |
| `workflow_service` | 170 | Servicio de workflow para glosas médicas. |

### Anexo C. Las herramientas y bots de `tools/`

Programas que corren en el PC de cartera (algunos también desde la página, por la cola de bots). Primera frase de su propia descripción.

| Herramienta | Renglones | Qué hace (según el archivo) |
|---|---:|---|
| `_cruce_dgh` | 1381 | _cruce_dgh.py — Motor común para ubicar el servicio de una objeción en el DGH. |
| `_dinero` | 118 | Un solo lector de pesos colombianos para todos los bots de `tools/`. |
| `_explorador_html` | 262 | Render del Explorador de Radicación (HTML autocontenido). |
| `_tablero_html` | 472 | Render del tablero HTML de Radicación y Cartera (autocontenido). |
| `_topes_dgh` | 1465 | _topes_dgh.py — Lo que DGH no deja objetar: el copago y el servicio glosado de más. |
| `adres/factura_lectura` | 145 | factura_lectura.py — Lectura de la Factura Electrónica DIAN (FEV XML). |
| `adres/generar_fur_servicios` | 298 | generar_fur_servicios.py — Genera el Excel FUR SERVICIOS desde el RIPS. |
| `adres/inspeccionar_soportes` | 307 | inspeccionar_soportes.py — Inventario y lectura de soportes de una factura (ADRES). |
| `adres/rips_lectura` | 152 | rips_lectura.py — Lectura y normalización del RIPS JSON (estándar MSPS). |
| `adres/validar_furips` | 3613 | validar_furips.py — Bot de validación FURIPS vs soportes (Circular 022/2023 ADRES). |
| `adres/validar_planos_adres` | 767 | validar_planos_adres.py — Validador de archivos planos de la Circular 022/2023 ADRES. |
| `agente_bots_hus` | 626 | Agente universal de bots del HUS: reclama trabajos de la cola y los corre. |
| `agente_lotes` | 448 | Agente local de lotes — corre en el PC del hospital y ejecuta los bots. |
| `agente_lotes_gui` | 334 | Ventana de escritorio del Agente de Lotes — Motor Glosas HUS. |
| `ajustar_detallado_glosas` | 1992 | ajustar_detallado_glosas.py — deja el detallado de factura SOLO con lo que la entidad sigue glosando. |
| `anexar_notas_credito_adres` | 350 | anexar_notas_credito_adres.py — Pega la nota crédito al final de la factura. |
| `armar_gi_notificacion` | 499 | armar_gi_notificacion.py - Pone el GI a las glosas ya subidas y arma su paquete. |
| `asistente_conciliacion_dispensario` | 781 | asistente_conciliacion_dispensario.py — Asistente de conciliación de glosas del Dispensario. |
| `auditar_devoluciones_eps` | 2311 | auditar_devoluciones_eps.py — Audita las devoluciones de Nueva EPS cruzando, por cada factura, TRES fuentes: la factura del DGH (soportes), el RIPS (JSON) y los soportes de autorización (PDF OPF/PDE). |
| `auditar_respuestas_antes_de_cargar` | 325 | auditar_respuestas_antes_de_cargar.py — Leer el archivo COMO LO LEERÍA LA EPS. |
| `autorizaciones_rips` | 393 | autorizaciones_rips — Encuentra los números de AUTORIZACIÓN dentro de RIPS en formato JSON (Res. |
| `borrar_glosa_hus` | 176 | Borra una glosa del historial para obligar al motor a generar una nueva. |
| `buscar_facturas` | 188 | buscar_facturas.py — Recolector de soportes: busca en las carpetas compartidas TODOS los archivos de una lista de facturas y los copia organizados en una carpeta por factura. |
| `buscar_gi_facturas` | 365 | buscar_gi_facturas.py - Si la respuesta de una factura se subio completa, y en que GI. |
| `buscar_respuestas_pendientes` | 350 | buscar_respuestas_pendientes.py — arma el Excel de las glosas que faltan. |
| `cargar_anexo_soportes` | 145 | cargar_anexo_soportes.py — Carga al motor el anexo técnico de soportes. |
| `cargar_clausulas_contrato` | 209 | Carga las cláusulas de un contrato desde un archivo, sin necesitar clave. |
| `cargar_soportes_simed` | 1543 | cargar_soportes_simed.py — Carga masiva de soportes al portal SIMED (auditool25). |
| `clasificar_regimen_coosalud` | 1411 | clasificar_regimen_coosalud.py — Clasifica facturas por regimen y cruza fechas RIPS vs factura. |
| `comparar_proveedores_ia` | 463 | Corre LA MISMA glosa por cada proveedor de IA y los pone lado a lado. |
| `completar_informe_xml_dian` | 665 | completar_informe_xml_dian.py — Completa el informe de revisión XML (DE4401). |
| `completar_tramite_glosas_aceptadas` | 674 | Completa RESPUESTA/NO/FECHA DE TRAMITE Y/O ACTA en el consolidado de glosas aceptadas. |
| `comprimir_zip` | 312 | comprimir_zip.py — Baja el peso de archivos .zip recomprimiendo su contenido. |
| `consolidar_carpetas_notas` | 364 | consolidar_carpetas_notas.py — Deja solo los 3 archivos finales por carpeta de nota. |
| `consolidar_coosalud` | 3388 | consolidar_coosalud.py — Consolida GLOSAS/DETALLES/FACTURAS de COOSALUD y arma el archivo de OBJECIONES (DGH). |
| `contar_glosas_por_familia` | 176 | Cuenta las glosas del motor por familia, entidad y quién escribió el escrito. |
| `convertir_tramite_masivo` | 155 | convertir_tramite_masivo.py — Convierte el export de CRRP a Excel de respuestas. |
| `coosalud_todo` | 263 | coosalud_todo.py — TODO EN UNO interactivo: organiza el ZIP y genera OBJECIONES. |
| `corregir_errores_dgh` | 396 | corregir_errores_dgh.py — Lee los ERRORES que devuelve DGH y arma el OBJECIONES de reintento. |
| `correr_golden_set` | 46 | Corre el golden set de calidad y muestra un reporte legible. |
| `cruzar_detallados_con_macro` | 385 | cruzar_detallados_con_macro.py — ¿están todas las facturas del paquete? |
| `cruzar_glosas_xml` | 438 | cruzar_glosas_xml.py — Cruza el Excel de glosas que manda la EPS con los XML radicados y genera, por cada glosa, la evidencia del XML y un BORRADOR de respuesta según la causal. |
| `descontar_aceptado_detallado` | 830 | descontar_aceptado_detallado.py — le quita al detallado lo que se aceptó. |
| `diagnostico_ratificadas` | 224 | Cuenta qué tiene el motor de las glosas ratificadas, para aprender de ellas. |
| `dividir_detallado_por_factura` | 333 | dividir_detallado_por_factura.py — un archivo Excel por cada factura. |
| `dividir_notas_por_acta` | 174 | dividir_notas_por_acta.py — Separa las notas crédito por ACTA (correo vs SIMED). |
| `dump_dg` | 185 | dump_dg.py — Vuelca el árbol de controles UIA de Dinámica Gerencial .NET para poder escribir selectores de automatización (pywinauto). |
| `empaquetar_skills_claude` | 153 | Arma los zip de las habilidades (skills) que se suben a claude.ai. |
| `estado_reclamaciones_adres` | 685 | Estado de las reclamaciones en el SIA de la ADRES → un Excel. |
| `evidencias_a_pdf` | 250 | Consolida varias imágenes (PNG/JPG) en un único PDF multipágina. |
| `evidencias_a_word` | 232 | evidencias_a_word.py — Une los pantallazos de cierre de COOSALUD en un Word. |
| `excel_a_cmd` | 187 | excel_a_cmd.py — Deja cada Excel de las carpetas como archivo .cmd. |
| `excel_a_csv` | 186 | excel_a_csv.py — El reverso de TXT_A_EXCEL: por cada Excel deja un NOMBRE.csv delimitado por comas, listo para las plataformas que exigen ese formato. |
| `excel_a_pdf` | 378 | excel_a_pdf.py — pasa muchos Excel a PDF de una sola corrida. |
| `expediente_conciliacion` | 333 | expediente_conciliacion.py — Modelo de datos UNICO de la conciliacion. |
| `explorador_radicacion` | 282 | Explorador de Radicación — buscador interactivo de facturas de la ESE HUS. |
| `exportar_conciliacion_dispensario` | 201 | exportar_conciliacion_dispensario.py — Genera CONCILIACION.xlsx desde una carpeta de piloto YA corrida, sin volver a leer los PDF. |
| `extraer_detalle_glosas` | 1325 | extraer_detalle_glosas.py — Extrae el detalle por factura de una carpeta de glosas archivadas. |
| `extraer_notas_credito` | 489 | extraer_notas_credito.py — Extrae documentos de Notas Crédito desde un share de red. |
| `extraer_respuestas_glosa` | 225 | extraer_respuestas_glosa.py — Pre-rellena un Excel de respuestas a glosas desde el PDF. |
| `extraer_respuestas_glosa_mutualser` | 307 | extraer_respuestas_glosa_mutualser.py — Excel de respuestas a glosas MUTUAL SER desde el PDF. |
| `facturas_ya_en_tramites` | 183 | facturas_ya_en_tramites.py — Arma la lista de facturas cuyo TRÁMITE ya se envió. |
| `filtrar_base_dgh` | 1084 | filtrar_base_dgh.py — Recorta la base DGH a las facturas de un lote. |
| `filtrar_carpetas_por_listado` | 205 | filtrar_carpetas_por_listado.py — Aparta carpetas no autorizadas a `_no_en_listado/`. |
| `fusionar_base_vieja` | 488 | Fusiona la base vieja de la VM de Google con la base viva del PC de cartera. |
| `generar_acta_conciliacion_dispensario` | 605 | Genera el ACTA DE CONCILIACION de las 147 facturas del Dispensario usando como base el formato real ACTA SINAC N 720 (mismo libro, mismos estilos). |
| `generar_cups_soat_json` | 231 | Convierte el Excel del homologador CUPS → SOAT a JSON comprimido. |
| `generar_informe_baja_cartera` | 1068 | generar_informe_baja_cartera.py — Informe Word de baja de facturas (Res. |
| `generar_soat_uvb_2025_json` | 517 | Convierte la Circular Externa 025 de 2024 (tarifas SOAT 2025 en UVB) a JSON comprimido. |
| `generar_soat_uvb_2026_json` | 342 | Convierte la Circular Externa 047 de 2025 (PDF oficial) a JSON comprimido. |
| `generar_tarifas_propias_hus_json` | 445 | Convierte el Excel de TARIFAS PROPIAS del HUS a JSON comprimido. |
| `glosas_adres_donde_esta` | 168 | ¿En qué paquete(s) del ADRES está esta factura? |
| `glosas_adres_por_factura` | 625 | glosas_adres_por_factura.py — un Excel por factura con lo que sigue glosado. |
| `glosas_adres_reclasificar` | 142 | Pone la clasificación que falta a las glosas del ADRES ya cargadas. |
| `glosas_dispensario/bot_lote_dispensario` | 1347 | BOT RPA del lote de glosas del Dispensario — flujo completo por paquete GI. |
| `glosas_dispensario/cotejo_tarifa` | 285 | Cotejo del valor realmente facturado contra la tarifa pactada del contrato. |
| `glosas_dispensario/diagnosticar_soportes` | 660 | Diagnóstico de los soportes de un lote del Dispensario (P-117). |
| `glosas_dispensario/extraer_factura_pdf` | 171 | Lectura en cascada de la factura en PDF (soporte de radicación). |
| `glosas_dispensario/gen_lote` | 412 | Genera el Excel de respuestas para UN lote (un export DGH), todas las facturas Dispensario, usando las plantillas endurecidas de glosa_motor.py. |
| `glosas_dispensario/glosa_motor` | 798 | Plantillas endurecidas de respuesta para los lotes del Dispensario Médico (SIMED). *(el archivo no trae descripción; la escribió esta exposición)* |
| `glosas_dispensario/respuestas_osteosintesis` | 269 | Contesta las glosas del Dispensario por «dispositivo sin factura de compra». |
| `glosas_dispensario/tarifario_440` | 141 | Tarifario del contrato 440-DIGSA-DMBUG-2025 (CD477) para el cruce dinámico. |
| `glosas_dispensario/ubicar_pruebas` | 74 | Dónde está, en los PDF radicados de la factura, cada soporte que invoca la respuesta. |
| `grabar_caso_real` | 325 | Guarda un dictamen REAL en el juego dorado, para probarlo gratis por siempre. |
| `hoja_maestra_conciliacion` | 1085 | hoja_maestra_conciliacion.py — Arma el "Expediente Inteligente de Conciliacion" del Dispensario Medico: UN registro maestro por factura, con su historial de glosas, la respuesta cruzada al l |
| `indexar_soportes_dispensario` | 261 | indexar_soportes_dispensario.py — Indexador de soportes (Modulo 1 + 2). |
| `indice_soportes_coosalud` | 263 | indice_soportes_coosalud.py — Arma y revisa el índice de soportes que usa el bot del portal de COOSALUD (`responder_glosas_coosalud.py --indice`). |
| `informe_gerencia` | 219 | informe_gerencia.py — Arma el informe de gestión para gerencia a partir de la bitácora REGISTRO_BOTS.csv que llena el menú MOTOR_HUS.cmd. |
| `jumpbox_sync` | 566 | Jump-box agent: sincroniza el share Y:\ al motor de glosas vía HTTP. |
| `juntar_bitacora` | 291 | La bitácora sin choques: cada tema se anota en un archivo NUEVO de `bitacora/`. |
| `leer_evidencias_adres` | 108 | leer_evidencias_adres.py — Lee de vuelta los PDF de evidencia radicados ante la ADRES. |
| `login_dg` | 462 | login_dg.py — Lanza Dinámica Gerencial .NET y completa el login automáticamente. |
| `masivo_tramites_dgh` | 298 | masivo_tramites_dgh.py — MASIVO de trámites para el Ing. |
| `md_a_word` | 252 | Convierte un documento .md del repositorio en Word (.docx). |
| `medir_bateria_sin_ia` | 778 | Medir cuántos escritos de las dos baterías salen NO LISTO con el código de HOY, SIN IA. |
| `mesa_de_pruebas` | 664 | mesa_de_pruebas.py — Probar el motor glosa por glosa, como si fuéramos la EPS. |
| `motor_decision_dispensario` | 283 | motor_decision_dispensario.py — Modulo de Decision (el "cerebro"). |
| `motor_evidencia_dispensario` | 358 | motor_evidencia_dispensario.py — Modulo 3: Motor de Evidencia. |
| `motor_glosas_hus` | 399 | motor_glosas_hus.py — Aprende del histórico TRAMITE y propone respuestas para RECEPCION. |
| `motor_verificacion_dispensario` | 395 | motor_verificacion_dispensario.py — Modulo 3.5: Verificacion de Evidencia. |
| `notas_acta_dispensario` | 582 | notas_acta_dispensario.py — Prepara las notas crédito de un ACTA de conciliación del Dispensario para subirlas al SIMED («Facturas Conciliadas»). |
| `objeciones_a_formato_interno` | 240 | objeciones_a_formato_interno.py — Excel de OBJECIONES del portal → formato interno (CRO*). |
| `organizar_cargue_masivo_coosalud` | 382 | organizar_cargue_masivo_coosalud.py — Extrae un ZIP de COOSALUD y organiza los Excel en lotes. |
| `organizar_correos_glosas` | 1617 | organizar_correos_glosas.py — Archiva correos de glosas/devoluciones en el servidor Z:. |
| `organizar_objeciones_adres` | 1763 | organizar_objeciones_adres.py — pasa las glosas del ADRES al formato OBJECIONES. |
| `organizar_objeciones_adres_base` | 2239 | organizar_objeciones_adres_base.py — Glosas del ADRES ya codificadas → formato OBJECIONES de DGH (16 columnas). |
| `organizar_objeciones_axa` | 3695 | organizar_objeciones_axa.py — Glosas de AXA COLPATRIA (SOAT) → OBJECIONES (DGH). |
| `organizar_objeciones_cajacopi` | 607 | organizar_objeciones_cajacopi.py — Objeciones de CAJACOPI → Excel OBJECIONES (DGH). |
| `organizar_objeciones_capital` | 600 | organizar_objeciones_capital.py — Objeciones de CAPITAL SALUD → Excel OBJECIONES (DGH). |
| `organizar_objeciones_dispensario` | 874 | organizar_objeciones_dispensario.py — PDF de auditoría del Dispensario → Excel OBJECIONES (DGH). |
| `organizar_objeciones_emssanar` | 1056 | organizar_objeciones_emssanar.py — Arma el Excel OBJECIONES (cargue DGH) desde los PDFs de objeción de EMSSANAR ("Objeción a Factura N° HUS..." generados por ripslink.app). |
| `organizar_objeciones_familiar` | 1038 | organizar_objeciones_familiar.py — Objeciones de FAMILIAR → OBJECIONES (DGH). |
| `organizar_objeciones_famisanar` | 1831 | organizar_objeciones_famisanar.py — Arma las objeciones de FAMISANAR en el formato de trabajo de 16 columnas (hoja OBJECIONES). |
| `organizar_objeciones_mundial` | 1305 | organizar_objeciones_mundial.py — Liquidación SOAT de SEGUROS MUNDIAL (PDF) → OBJECIONES (DGH). |
| `organizar_objeciones_mutual` | 809 | organizar_objeciones_mutual.py — Objeciones de MUTUAL SER → Excel OBJECIONES (DGH). |
| `organizar_objeciones_norsalud` | 848 | organizar_objeciones_norsalud.py — Objeciones de UT NORSALUD (PPL) → OBJECIONES (DGH). |
| `organizar_objeciones_positiva` | 1118 | organizar_objeciones_positiva.py — Notificación de glosa de POSITIVA (PDF) → OBJECIONES (DGH). |
| `organizar_objeciones_saludtotal` | 847 | organizar_objeciones_saludtotal.py — Arma las objeciones de SALUD TOTAL en el formato de trabajo de 16 columnas (hoja OBJECIONES), listo para el cargue masivo de recepción. |
| `organizar_objeciones_sanitas` | 563 | organizar_objeciones_sanitas.py — Objeciones de SANITAS → Excel OBJECIONES (DGH). |
| `organizar_objeciones_savia` | 756 | organizar_objeciones_savia.py — Arma las objeciones de SAVIA SALUD en el formato del Dispensario (OBJECIONES). |
| `organizar_objeciones_vco` | 876 | organizar_objeciones_vco.py — Organiza las objeciones VCO de una entidad. |
| `organizar_por_gestor` | 255 | organizar_por_gestor.py — Mueve carpetas <NOTA>/ a <GESTOR>/<NOTA>/. |
| `organizar_soportes_por_factura` | 330 | organizar_soportes_por_factura.py — cada soporte, en la carpeta de su factura. |
| `partir_zip` | 331 | partir_zip.py — Parte un .zip en pedazos independientes de menos de N MB. |
| `pdf_a_cmd` | 173 | pdf_a_cmd.py — Deja cada PDF de las carpetas como archivo .cmd (individual). |
| `pegar_oid_masivo` | 284 | Pega los Oid del DGH en un archivo de cargue masivo de respuestas a objeciones. |
| `piloto_conciliacion_dispensario` | 474 | piloto_conciliacion_dispensario.py — Orquestador del piloto (extremo a extremo). |
| `preauditar_glosas_adres` | 1356 | preauditar_glosas_adres.py — deja la macro de respuesta casi lista. |
| `preauditoria_comparar_acta` | 189 | ¿Lo que dice este Excel ya está en el sistema? |
| `preauditoria_importar_consolidado` | 902 | Importa el consolidado histórico de pre-auditoría (Excel del equipo) a la base. |
| `preauditoria_importar_oficios_devolucion` | 297 | Importa los oficios de devolución históricos (DEV-PRE-AUD) desde el Excel. |
| `preauditoria_quien_hizo_que` | 169 | ¿Quién hizo qué en este oficio (o en este envío)? |
| `preauditoria_reconstruir_envios` | 292 | Diagnostica y reconstruye el registro de envíos de pre-auditoría. |
| `preauditoria_revisar_envio` | 110 | Revisa un envío: qué facturas trae la fuente y de qué cargue viene cada una. |
| `preauditoria_revisar_fe` | 144 | ¿Por qué esta factura sale sin facturación electrónica? |
| `preparar_lote_dgh_dispensario` | 214 | preparar_lote_dgh_dispensario.py — Convierte el export de glosas de Dinamica Gerencial (DGH) al formato estandar que consume el motor de conciliacion. |
| `probar_auto_pilot` | 176 | Prueba en vivo del Auto-Pilot Zero-Touch — para correr EN EL SERVIDOR. |
| `probar_ia` | 2134 | Batería de prueba de la IA: corre casos inventados con el motor del PC y dice en qué falla. |
| `quitar_total_en_letras` | 271 | quitar_total_en_letras.py — deja el detallado listo para radicar. |
| `radicador_comun` | 376 | Lo que comparten los radicadores de portal (V3, Pilar 1). |
| `radicar_facturacion` | 1204 | radicar_facturacion.py — Radicador maestro multi-entidad de la ESE HUS. |
| `radicar_glosas_coosalud` | 87 | Radicador autónomo de COOSALUD (V3, Pilar 1). |
| `radicar_glosas_mutual_ser` | 190 | Radicador autónomo de MUTUAL SER (V3, Pilar 1). |
| `radicar_glosas_simed` | 102 | Radicador autónomo de SIMED — Dispensario Médico (V3, Pilar 1). |
| `renombrar_rips_cuv` | 533 | renombrar_rips_cuv.py — Deja el RIPS y el CUV con el nombre corto del paquete. |
| `renombrar_y_organizar_notas` | 627 | renombrar_y_organizar_notas.py — Renombra PDFs de notas crédito y los mete en su carpeta. |
| `reorganizar_pdfs_renombrados` | 260 | reorganizar_pdfs_renombrados.py — Mueve PDFs NC_<NE>_HUS<num>.pdf a la carpeta <NE>. |
| `reparar_xml_nc_ascii` | 154 | reparar_xml_nc_ascii.py — Repara los XML de notas crédito que el portal de SAVIA (Conexiones, conexiones.saviasaludeps.com) rechaza con: "Error al procesar el tag Numero en asignarNumeroFact |
| `repetir_glosas_grabadas` | 163 | repetir_glosas_grabadas.py — Pasa las glosas grabadas por el código de hoy, sin IA. |
| `responder_glosas_coosalud` | 1934 | responder_glosas_coosalud.py — Respuesta masiva de glosas en el portal COOSALUD (vco.ctamedicas.com). |
| `responder_glosas_dgh` | 751 | responder_glosas_dgh.py — Carga respuestas de glosa en Dinámica Gerencial .NET (módulo Cartera → Procesos → Trámite de Objeción), vía pywinauto. |
| `responder_glosas_fomag` | 1697 | responder_glosas_fomag.py — Respuesta de glosas RATIFICADAS en FOMAG (Horus Health). |
| `responder_glosas_mutual_ser` | 3004 | responder_glosas_mutual_ser.py — Respuesta a glosas en el portal MUTUAL SER (Zona Ser). |
| `responder_glosas_siifa` | 511 | responder_glosas_siifa.py — Bot (sin navegador) para cargar en SIIFA las respuestas de glosas del HUS, leyendo un Excel tipificado igual que el bot de COOSALUD (tools/responder_glosas_coosalud.py). |
| `responder_glosas_simed` | 2219 | responder_glosas_simed.py — Carga masiva de respuestas a glosas en SIMED. |
| `respuesta_tramites_dgh` | 848 | respuesta_tramites_dgh.py — Llena el archivo de TRÁMITES de DGH con la respuesta dada a cada glosa. |
| `respuesta_tramites_dgh_adres` | 1141 | respuesta_tramites_dgh_adres.py — Llena el trámite de DGH con la respuesta que se le dio a la ADRES. |
| `respuestas_adres_por_factura` | 429 | respuestas_adres_por_factura.py — el PDF y el Word de respuesta, uno por factura. |
| `revisar_claves_iniciales` | 115 | ¿Quién sigue entrando con la contraseña que le pusimos el primer día? |
| `revisar_ramas_sin_fusionar` | 530 | revisar_ramas_sin_fusionar.py — Qué trabajo quedó en ramas que nadie fusionó. |
| `revisar_xml_facturas` | 315 | revisar_xml_facturas.py — Revisa los XML de factura electrónica en salud y extrae la información de CONTRATO para responder la glosa "factura sin contrato". |
| `sanear_veredictos` | 639 | sanear_veredictos.py — Los veredictos que quedaron a medias, y las EPS con dos nombres. |
| `scoreboard` | 229 | Tablero de calidad de dictámenes — con MEMORIA. |
| `scoreboard_live` | 190 | Benchmark EN VIVO — corre las 4 glosas por el MOTOR REAL y las puntúa. |
| `semaforo_vencimientos` | 362 | semaforo_vencimientos.py — Semáforo de plazos para responder glosas. |
| `sembrar_ejemplos_naval` | 151 | sembrar_ejemplos_naval.py — Deja las respuestas del Hospital Naval como ejemplo para la IA. |
| `siifa_armar_subsanacion` | 385 | siifa_armar_subsanacion.py — El archivo para subsanar lo que la EPS reiteró. |
| `siifa_balance` | 257 | siifa_balance.py — El balance de un corte: qué había, qué se respondió, qué falta y qué llegó nuevo. |
| `siifa_client` | 733 | siifa_client.py — Cliente HTTP para la API oficial de interoperabilidad de SIIFA (Ministerio de Salud, módulos 2/3: Factura y Seguimiento de facturas). |
| `siifa_corregir_rechazadas` | 334 | siifa_corregir_rechazadas.py — Arma el archivo para volver a subir SOLO lo que SIIFA rechazó, ya corregido. |
| `siifa_cruzar_tramites_dgh` | 301 | siifa_cruzar_tramites_dgh.py — Rellena la hoja de trabajo de SIIFA con las respuestas que el hospital YA dio, sacándolas de la base de trámites de Dinámica Gerencial (DGH). |
| `siifa_estado_tramite` | 666 | siifa_estado_tramite.py — En qué etapa va cada glosa, y a quién le toca mover. |
| `siifa_informe_del_cargue` | 356 | siifa_informe_del_cargue.py — Qué quedó cargado, probado contra SIIFA. |
| `siifa_novedades` | 358 | siifa_novedades.py — Qué llegó nuevo a SIIFA desde la última revisión. |
| `siifa_perfiles` | 246 | siifa_perfiles.py — Quién es quién cuando se trabajan varias IPS en SIIFA. |
| `siifa_preparar_respuestas` | 410 | siifa_preparar_respuestas.py — Puente entre el informe de SIIFA y el bot que sube las respuestas. |
| `siifa_redactar_respuestas` | 560 | siifa_redactar_respuestas.py — Redacta la respuesta de las glosas y devoluciones de SIIFA que el hospital todavía no ha contestado. |
| `siifa_reporte_seguimientos` | 793 | siifa_reporte_seguimientos.py — Informe masivo de todos los seguimientos (glosas y devoluciones) del HUS registrados en SIIFA. |
| `siifa_revisar_antes_de_cargar` | 311 | siifa_revisar_antes_de_cargar.py — La revisión previa al cargue. |
| `siifa_sondear_endpoints` | 232 | siifa_sondear_endpoints.py — Averigua POR DÓNDE se responde una devolución en SIIFA, sin escribir nada en la plataforma. |
| `siifa_verificar_cargue` | 442 | siifa_verificar_cargue.py — Le pregunta a SIIFA qué quedó registrado de verdad después de un cargue, y lo deja probado por escrito. |
| `suite_cartera_hus/herramientas/importar_ficha_excel` | 312 | importar_ficha_excel — Carga el Excel maestro «RADICAR FACTURAS ENTIDADES.xlsx» |
| `suite_cartera_hus/herramientas/separar_credenciales` | 123 | separar_credenciales — Saca las contraseñas de config/entidades.json a un archivo local que NO se versiona (config/entidades.credenciales.json). |
| `suite_cartera_hus/nucleo/ai_tools` | 236 | nucleo.ai_tools — Funciones "inteligentes" de la caja PDF (fase 3). |
| `suite_cartera_hus/nucleo/archivos` | 210 | nucleo.archivos — Utilidades de archivos para la Suite Cartera HUS. |
| `suite_cartera_hus/nucleo/cruces_dgh` | 648 | nucleo.cruces_dgh — Motor central de cruces masivos (reemplaza Power Query + BUSCARV). |
| `suite_cartera_hus/nucleo/excel_tools` | 241 | nucleo.excel_tools — Unir varios Excel en uno solo, sin dañar el dato. |
| `suite_cartera_hus/nucleo/msg_tools` | 338 | nucleo.msg_tools — Correos de relación de pagos (.msg) → Excel consolidado. |
| `suite_cartera_hus/nucleo/office_tools` | 343 | nucleo.office_tools — Conversión Office ⇄ PDF (fase 2 de la caja de herramientas). |
| `suite_cartera_hus/nucleo/pdf_tools` | 388 | nucleo.pdf_tools — Caja de herramientas PDF de la Suite Cartera HUS (offline). |
| `suite_cartera_hus/nucleo/registro` | 162 | nucleo.registro — Registro de entidades (EPS) y de bots existentes. |
| `suite_cartera_hus/nucleo/reportes` | 180 | nucleo.reportes — Estándar único de evidencia para TODOS los procesos de la Suite. |
| `suite_cartera_hus/suite_cartera_hus` | 1484 | SUITE CARTERA HUS — Menú único de radicación, glosas y cruces masivos. |
| `suite_cartera_hus/suite_cli` | 458 | suite_cli — La misma Suite Cartera HUS, pero por línea de comandos (sin ventana). |
| `tablero_cartera` | 746 | Tablero de Radicación y Cartera — Cuentas Médicas y Cartera de la ESE HUS. |
| `txt_a_excel` | 481 | txt_a_excel.py — Convierte archivos .txt "normales" (columnas alineadas con espacios, ancho fijo) en archivos DELIMITADOS POR COMAS (.csv) listos para subir a la plataforma, más un Excel (.xlsx) para revisarlos fácil. |
| `unir_actas_conciliacion` | 622 | unir_actas_conciliacion.py — Junta en UN solo Excel las actas de conciliación. |
| `unir_pdfs_carpetas` | 494 | unir_pdfs_carpetas.py — Une (combina) todos los PDF de cada carpeta en uno solo. |
| `unir_soportes_adres` | 2956 | unir_soportes_adres.py — los dos folios de cada factura del ADRES. |
| `validar_json_rips` | 877 | validar_json_rips.py — Revisa un paquete FEV-RIPS antes de subirlo a MinSalud. |
| `verificar_base_dgh` | 235 | verificar_base_dgh.py — ¿Cuál base DGH sirve para este cargue de COOSALUD? |
| `verificar_catalogos_soat` | 181 | ¿Quedaron bien instaladas las tablas del SOAT 2026? |
| `verificar_cuv_notas` | 308 | verificar_cuv_notas.py — Verifica el estado CUV (MinSalud) de notas crédito. |
| `verificar_detallado_ajustado` | 251 | verificar_detallado_ajustado.py — revisa el Excel que dejó el ajustador. |
| `verificar_glosas` | 70 | Cuenta las glosas sin asumir el nombre de la tabla. |
| `verificar_glosas_coosalud` | 234 | verificar_glosas_coosalud.py — ¿Qué facturas siguen pendientes en el portal? |
| `verificar_objeciones_dgh` | 582 | verificar_objeciones_dgh.py — Revisa un OBJECIONES terminado antes de subirlo a DGH. |
| `verificar_radicacion` | 336 | verificar_radicacion.py — Verifica un lote ANTES de radicarlo ante la EPS, para PREVENIR glosas en vez de responderlas. |
| `verificar_trabajo_hoy` | 485 | ¿Quedó bien instalado el trabajo del 19-08-2026? |

### Anexo D. El catálogo de bots administrados desde la página

Fuente: `app/services/bots_hus.py` (`CATALOGO_BOTS`). «PC» = corre en el PC del hospital por la cola; «Nube» = corre dentro del motor (Centro de Automatización).

| Sistema | Bot | Dónde corre | Cómo se dispara | Qué hace |
|---|---|---|---|---|
| COOSALUD | **Responder glosas en COOSALUD** (`coosalud-responder`) | PC | Lotes (subir Excel) | Carga las respuestas del lote al portal VCO de COOSALUD, factura por factura, con evidencia. |
| COOSALUD | **Radicar respuestas en COOSALUD (autónomo)** (`coosalud-radicar`) | PC | Cola de bots | Toma del libro de radicación las glosas que un humano ya aprobó y las radica solo en el portal, guardando el comprobante. |
| SIMED | **Radicar respuestas en SIMED (Dispensario)** (`simed-radicar`) | PC | Cola de bots | Contesta en el SIMED las glosas del Dispensario que ya están listas en el motor: en cada objeción pone el escrito del motor con aceptado 0 y sube el PDF radicable; después oprime el botón verde, toma el pantallazo y deja la glosa radicada en el motor (DS-31, 03-12-2026). |
| DUSAKAWI | **Radicar respuestas en DUSAKAWI (SIE)** (`dusakawi-radicar`) | PC | Cola de bots | Contesta en SIE, la plataforma de DUSAKAWI EPS-I, las glosas listas en el motor: en «Respuesta Glosa 1» abre la factura, pone en cada renglón la respuesta y la observación del motor, sube el PDF radicable en «Soportes Adicionales» y oprime «Enviar». Hoy solo la extemporánea (RE9502 → «Glosa 996 (GI = 0)»). Se lanza desde «Marcar radicada» de la Bandeja (G-63, 09-12-2026). |
| PROTEGER | **Radicar respuestas en GENESIS (PROTEGER)** (`genesis-radicar`) | PC | Cola de bots | Contesta en GENESIS las glosas de PROTEGER listas en el motor: busca la NG de la factura, abre «Gestionar Glosa», pone lo aceptado y el escrito del motor, el CUV y el .json del RIPS que encuentra el motor y el PDF radicable en un .zip, y guarda. Usa el Chrome de GENESIS que abre una persona (`ABRIR_CHROME_GENESIS.cmd`); nunca ve la clave. Se lanza desde «Marcar radicada» de la Bandeja (P-263, G-73, 09-12-2026). |
| MUTUAL SER | **Radicar respuestas en Mutual Ser (autónomo)** (`mutualser-radicar`) | PC | Cola de bots | Cierra en el portal de Mutual Ser las respuestas ya aprobadas, reusando una sesión sembrada a mano (el portal pide reCAPTCHA). |
| COOSALUD | **Verificar radicación COOSALUD** (`coosalud-verificar`) | PC | Cola de bots | Recorre el portal y confirma qué facturas del lote quedaron radicadas de verdad. |
| SIMED | **Responder glosas en SIMED (Dispensario)** (`simed-responder`) | PC | Lotes (subir Excel) | Carga las respuestas del lote al SIMED del Dispensario Médico. |
| SIMED | **Cargar soportes en SIMED** (`simed-soportes`) | PC | Cola de bots | Sube los PDF de soporte de cada factura al SIMED. |
| FOMAG | **Responder glosas FOMAG** (`fomag-responder`) | PC | Cola de bots | Carga las respuestas al portal del FOMAG. |
| MUTUAL SER | **Responder glosas MUTUAL SER** (`mutual-responder`) | PC | Cola de bots | Carga las respuestas al portal Zona Ser de MUTUAL SER: la respuesta inicial (RESPONDER GLOSA) o la subsanación, según en cuál esté cada factura. A cada glosa le pone el texto de su código. |
| MUTUAL SER | **Extraer respuestas MUTUAL SER** (`mutual-extraer`) | PC | Cola de bots | Baja del portal las respuestas ya radicadas para archivarlas. |
| DGH | **Responder glosas en DGH** (`dgh-responder`) | PC | Cola de bots | Registra las respuestas en Dinámica Gerencial (el ERP de escritorio del hospital). |
| DGH | **Trámites masivos en DGH** (`dgh-tramites`) | PC | Cola de bots | Arma el MASIVO de trámites de DGH (la respuesta de cada concepto) desde el export de SEGUIMIENTO. |
| DGH | **Corregir errores de cargue DGH** (`dgh-corregir`) | PC | Cola de bots | Repara los registros que DGH rechazó en un cargue anterior. |
| FACTURACIÓN | **Radicador de facturación** (`radicador`) | PC | Cola de bots | Radica facturas en el portal de la entidad con sus soportes. |
| FACTURACIÓN | **Explorador de radicación** (`explorador-radicacion`) | PC | Cola de bots | Recorre el share y arma el tablero de qué está radicado y qué no. |
| FACTURACIÓN | **Verificar radicación** (`verificar-radicacion`) | PC | Cola de bots | Confirma contra el portal qué facturas quedaron radicadas. |
| ADRES | **Validador FURIPS (ADRES)** (`adres-furips`) | PC | Cola de bots | Valida reclamaciones FURIPS 1/2 contra la Circular 022/2023 y cruza con soportes. |
| ADRES | **Informe de baja de cartera** (`adres-baja-cartera`) | PC | Cola de bots | Genera el informe Word + Excel de baja de facturas (Res. 577/2019), con OCR. |
| ADRES | **Estado de las reclamaciones (SIA ADRES)** (`adres-estado-sia`) | PC | Cola de bots | Recorre «Consulte el estado de su reclamación» del portal SIA de la ADRES y deja un Excel con cada reclamación, el último estado de cada factura y un resumen que dice si faltó alguna página. Solo lee; si se corta, sigue donde quedó. |
| NUEVA EPS | **Informe DE4401 NUEVA EPS (XML DIAN)** (`nueva-eps-de4401`) | PC | Cola de bots | Completa el informe de devoluciones DE4401 leyendo los XML DIAN del repositorio. |
| SIMED | **Verificar CUV de notas crédito** (`notas-cuv`) | PC | Cola de bots | Valida el CUV de cada nota ANTES de cargarla: el portal acepta CUV inválidos pero quedan mal radicadas. |
| SIMED | **Renombrar y organizar notas crédito** (`notas-organizar`) | PC | Cola de bots | Renombra, organiza por acta y deja listas las notas crédito para el cargue. |
| PDF | **Unir PDFs por carpeta** (`unir-pdfs`) | PC | Cola de bots | Une los PDF de cada carpeta en un solo archivo por carpeta. |
| PDF | **PDF → CMD (por carpeta)** (`pdf-a-cmd`) | PC | Cola de bots | Convierte los PDF de una carpeta al formato CMD que pide el portal. |
| PDF | **Comprimir a ZIP** (`comprimir-zip`) | PC | Cola de bots | Comprime carpetas de soportes a ZIP listos para subir. |
| PDF | **Partir ZIP en partes de 30 MB** (`partir-zip`) | PC | Cola de bots | Parte un ZIP grande en partes que los portales sí aceptan. |
| CORREO | **Organizar correos de glosas** (`organizar-correos`) | PC | Cola de bots | Clasifica los correos exportados de glosas por pagador y factura. |
| XML | **Cruzar glosas con XML** (`cruzar-glosas`) | PC | Cola de bots | Cruza el Excel de glosas contra los XML DIAN y marca diferencias. |
| CARTERA | **Semáforo de vencimientos** (`semaforo`) | PC | Cola de bots | Genera el semáforo de glosas por vencer del área. |
| CARTERA | **Tablero de cartera** (`tablero-cartera`) | PC | Cola de bots | Arma el tablero HTML de cartera con los cortes del área. |
| CARTERA | **Informe de gerencia** (`informe-gerencia`) | PC | Cola de bots | Genera el informe ejecutivo mensual para gerencia. |
| CARTERA | **Auditar devoluciones EPS** (`auditar-dev-eps`) | PC | Cola de bots | Audita el archivo de devoluciones que manda la EPS y señala inconsistencias. |
| FACTURACIÓN | **Buscar factura en el share** (`buscar-factura`) | PC | Cola de bots | Encuentra en el share todos los archivos de una factura. |
| DGH | **Completar trámite de glosas aceptadas** (`glosas-aceptadas`) | PC | Cola de bots | Arma el Excel de trámite de las glosas aceptadas para el cargue en DGH. |
| SAVIA | **Glosas de SAVIA SALUD → ERP** (`savia-erp`) | Nube | Centro de Automatización | Convierte el Excel de SAVIA al formato de 16 columnas del ERP. |
| VCO | **Glosas de VCO → ERP** (`vco-erp`) | Nube | Centro de Automatización | Convierte el consolidado de VCO al formato del ERP. |
| EMSSANAR | **Glosas de EMSSANAR (PDF) → ERP** (`emssanar-erp`) | Nube | Centro de Automatización | Lee el PDF de EMSSANAR y arma el Excel de cargue. |
| XML | **Revisar XML de facturas** (`xml-facturas`) | Nube | Centro de Automatización | Valida los XML DIAN y arma el Excel con CUFE, NIT, valor y fecha. |
| CSV | **Excel → CSV** (`excel-csv`) | Nube | Centro de Automatización | Convierte a CSV para los portales que lo exigen. |


### Anexo E. Los documentos de referencia

| Documento | Para qué leerlo |
|---|---|
| `CLAUDE.md` | Las reglas del proyecto: la bitácora, los 12 mandamientos, el gate local, las reglas fijas de OBJECIONES y la regla de las redes |
| `AGENTS.md` | Las mismas reglas para OpenCode y las sesiones locales en el PC |
| `BITACORA.md` y `bitacora/` | La historia de todo, con fecha, en lenguaje llano |
| `docs/DECISIONES_DEL_AUDITOR.md` | Lo que decidió Yesid, con su frase y su fecha, y lo pendiente (sección 7) |
| `docs/ENTRADA_UNICA.md` | La entrada única, el buzón y MUTUAL SER factura por factura |
| `docs/CONTEXTO_COOSALUD.md`, `CONTEXTO_MUTUAL_SER.md`, `CONTEXTO_DISPENSARIO_GLOSAS.md`, `CONTEXTO_DISPENSARIO_NOTAS.md`, `CONTEXTO_SIIFA.md` | Cómo se trabaja con cada plataforma |
| `docs/ENTREGA_MODULO_ADRES_FURIPS.md`, `GLOSAS_ADRES_WEB.md` | El módulo ADRES y FURIPS |
| `docs/CONCILIACION_MESA_Y_ACTA.md` | La mesa de conciliación y el acta |
| `docs/INFORME_RADICACION_Y.md` | El informe de lo radicado |
| `docs/LIQUIDADOR_DE_TARIFAS.md` | El liquidador de tarifas |
| `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md` | El plan para que el escrito lo arme el motor con datos comprobados |
| `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md` | El plan de la página nueva |
| `docs/ARQUITECTURA_V3_PILAR1_RPA.md`, `ARQUITECTURA_V3_PILAR2_PREAUDITORIA.md` | La radicación autónoma y la pre-auditoría concurrente (experimentales) |
| `docs/MANUAL_ARQUITECTURA_SINAC_OS.md`, `MAPA_CAPACIDADES.md` | La visión de plataforma y el mapa de capacidades (julio de 2026) |
| `docs/MIGRACION_PC_HOSPITAL.md`, `SELF_HOSTED_HUS.md`, `CONECTAR_SERVIDOR_PASO_A_PASO.md` | La mudanza al PC y cómo se publica |
| `docs/CAPACITACION_GESTORES.md` | La capacitación de los gestores |
| `MASTER_IMPROVEMENT_PLAN.md` | El plan de mejora con sus casillas (auditoría del 13-08-2026) |
| `PROYECTO.md` | El tablero de módulos de agosto de 2026 (desactualizado en parte) |

### Anexo F. Cómo se verificó este documento, y lo que no se pudo verificar

**El método.**

1. **Las cifras del código** (rutas, servicios, herramientas, bots y pruebas) se
   contaron sobre el repositorio el 09-11-2026, en el commit `b0f85a00`. Las pruebas
   (25.451) son el resultado de la batería local del 06-11-2026 sobre el código del
   PR #1099, el último fusionado.
2. **Cada funcionalidad** se cotejó con:
   - su archivo de código y su descripción;
   - si algún flujo la llama, buscando dónde se usa cada servicio;
   - sus pruebas;
   - la bitácora (fechas y casos reales) y el registro de decisiones.
3. **La madurez** (✅ 🟡 🧪 📝) se asignó con la regla de la sección «Cómo leer este
   documento». Ante la duda, se puso la marca más prudente.
4. **Los anexos A a D** se generaron con un programa corto que lee la descripción de
   cada archivo. Para regenerarlos:

   ```python
   import ast
   from pathlib import Path

   for p in sorted(Path("app/services").rglob("*.py")):
       texto = p.read_text(encoding="utf-8", errors="replace")
       descripcion = ast.get_docstring(ast.parse(texto)) or "(sin descripción)"
       print(p, "·", " ".join(descripcion.split())[:190])
   ```

**Lo que se comprobó en el PC el 09-11-2026.** Ese día Yesid mandó la foto de la
pantalla de Diagnóstico del motor, la que solo ve el administrador. La foto muestra
esto (no se copian los trozos de las claves que la pantalla enseña):

| Tarjeta | Lo que dice | Lo que confirma |
|---|---|---|
| Versión | Motor 5.5.0, código `b0f85a0`, arrancó el 09-11-2026 a las 09:18 | El PC corre el mismo código de este documento (la fusión del PR #1099): el autodespliegue funcionó |
| Motor | Un solo motor atendiendo, en el puerto 8080; ninguna clave desajustada | No hay dos motores peleándose el puerto |
| Configuración | Leída de `C:\motor-glosas\repo\.env` | El archivo de configuración está donde debe |
| Base de datos | SQLite local: 7.738 glosas, 27 usuarios y 14 contratos | Las únicas cifras de producción de este documento |
| Soportes | 124.652 facturas y 1.052.898 archivos indexados de la carpeta de radicación de 2026; el índice tenía 2 horas | El índice de soportes está vivo |
| Groq | Principal, con `openai/gpt-oss-120b` y de respaldo `openai/gpt-oss-20b` | Lo que dice el capítulo 5 |
| Anthropic | «API key OK · ping exitoso»; principal: groq; modelo `claude-sonnet-5` | Claude responde por la ruta configurada |
| Gemini | «HTTP 402»: se acabó el crédito prepagado | El respaldo del OCR está caído (A4) |
| Lotes de importación | 0 lotes en los últimos 7 días | La importación masiva (A3) no se usó esa semana |
| Cláusulas de contratos | 86 cláusulas sacadas de 1 contrato con PDF | Solo un contrato tiene su PDF subido al motor |

**Lo que todavía no se pudo verificar** (y por eso no se afirma):

- **Las cifras de producción que miden el valor:**
  - cuántas glosas se contestaron con el motor (las 7.738 son las que hay en la base,
    no las contestadas);
  - cuánta plata se recuperó gracias a él;
  - cuántos de los 27 usuarios lo usan cada día;
  - cuánto tardan las pantallas con la base real.

  Viven en la base del PC. El motor tiene las pantallas para medirlo: Plata
  recuperada, Informes, Gobierno de la IA y tiempos por pantalla.
- **La configuración que la foto no muestra:**
  - si `SECRET_KEY` es propia;
  - cómo están `AUTO_PILOT_ENABLED`, `QUALITY_GATE_ENABLED` e `IA_RUTA_CLAUDE`. La
    foto dice que Claude responde, no por cuál ruta.
- **Cuántas respuestas escritas por el motor terminaron levantadas o ratificadas por la
  entidad.** Sin ese dato no se puede medir el efecto en la plata.
- **El estado en los portales más allá de lo anotado en la bitácora.** Lo que no tiene
  foto o registro no se da por enviado (G-48).

**Lo que otros documentos dicen y ya no rige:**

- `README.md` y `ARCHITECTURE.md` describen la IA como Groq o Anthropic indistintamente.
  Hoy Groq es el principal y Anthropic el respaldo (`app/core/config.py`,
  `app/api/routers/ia_status.py`).
- `ARCHITECTURE.md` describe un enrutamiento entre modelos de Anthropic como si fuera el
  camino principal. Solo aplica cuando se usa Claude (`app/services/routing_complejidad.py`).
- El plazo para contestar que usa el motor es de **15 días hábiles en todas las
  entidades** (PN-24, 04-11-2026), antes 20. Los textos que digan otra cosa son
  anteriores.
- `PROYECTO.md` es un tablero de agosto de 2026. Varios de sus «próximos objetivos» ya
  se cumplieron o cambiaron.

---

*Documento preparado el 09-11-2026 a partir del repositorio `motor-glosas-hus`. Si encuentra algo que no corresponde con la operación real, se corrige aquí y se anota en la bitácora.*
