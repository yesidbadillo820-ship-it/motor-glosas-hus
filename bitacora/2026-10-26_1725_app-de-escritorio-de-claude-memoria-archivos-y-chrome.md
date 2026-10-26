### La app de escritorio de Claude: memoria, acceso a carpetas y Chrome (26-10)

**Qué pidió Yesid (26-10-2026).** Viendo la configuración de la app de
escritorio, preguntó si había algo para «sacarle el máximo provecho a nuestro
trabajo». Se le propusieron cuatro cosas y él escogió el orden: «empezar con el
3 luego 1 luego 2 luego 4».

**Lo que quedó hecho.**
- **3 · Memoria y reglas.**
  - No encontró «Preferencias personales». En su versión, el recuadro se llama
    **«Instrucciones para Claude»** y está en la pantalla de su nombre (Perfil).
  - Él armó una skill «instrucciones» con sus reglas. Se le explicó que una
    skill solo se activa cuando el tema coincide con su descripción, y que lo
    seguro es poner esas reglas en ese recuadro.
  - **Lo que se sube en claude.ai → Skills también sale en Claude Code.** Se
    comprobó: «oficios-sinac» e «instrucciones» aparecieron en la sesión de
    Code después de subirlas.
  - Él quiere la memoria del trabajo **solo en Code**, así que no se subió a
    claude.ai. Se instaló como skill personal de Code en el PC:
    - con `EMPAQUETAR_SKILLS_CLAUDE.cmd`, que armó el zip con 116 notas;
    - con `Expand-Archive` en `C:\Users\cartera\.claude\skills\contexto-cartera-hus`
      (allí quedaron `SKILL.md` y `referencias`).
- **1 · Acceso a carpetas (extensión Filesystem).** Quedó instalada y
  habilitada, con dos carpetas permitidas:
  - `D:\USUARIO CARTERA\Downloads`;
  - `D:\USUARIO CARTERA\Documents`.

  Y:, Z:, `\\Prime` y `C:\motor-glosas\repo` quedan por fuera, porque la
  extensión puede escribir. Funciona en el **chat normal**, no en Claude Code:
  la primera prueba la hizo en Code, que corre en la nube y no ve el PC.
  Con el chat funcionó.
- **Recomendaciones que se le dieron.**
  - Desactivar los cientos de skills «de Anthropic y socios» que no usa (ventas,
    recursos humanos, biología…), porque varias dicen «úsame siempre».
  - Las herramientas de escritura de Filesystem, en «Preguntar».
  - El modelo y el esfuerzo por defecto no se fijan con una skill: se escogen
    en el selector del chat.

#### PENDIENTE
- **2 · Claude in Chrome**: en curso.
- **4 · Conector propio al Motor de Glosas** (servidor MCP local): proyecto de
  varias horas; se arranca cuando él lo pida.

#### LO QUE SIGUE
- Terminar Chrome y probarlo con la consulta del SIA de la ADRES, solo leyendo.
