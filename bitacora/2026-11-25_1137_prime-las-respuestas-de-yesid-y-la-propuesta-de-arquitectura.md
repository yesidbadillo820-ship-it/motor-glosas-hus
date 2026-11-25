### /prime: las respuestas de Yesid y la propuesta de arquitectura (25-11) (Claude Code)

**El encargo** (Yesid, 25-11-2026): «Convertir ese flujo en una aplicación web donde TODO
el proceso ocurra desde la interfaz, para una persona que solo sabe usar un navegador».
Hoy el motor llega hasta «respuesta lista + PDF descargado». Lo demás lo hace él con
PowerShell y rutas de su PC: armar la carpeta, radicar en el portal, registrar el radicado
y el GI, y dejar la evidencia. Los gestores que lo van a usar no son técnicos.

**Lo que se hizo:**
1. **Se le preguntó solo lo que no estaba en el registro.** Qué es el GI, dónde están los
   soportes y quién aprueba ya estaban decididos (G-58, G-10, PN-80), y no se le
   preguntaron. Las 10 respuestas suyas quedaron en el registro como **PRI-01 a PRI-18**
   (sección 5.17), con sus palabras. Entre ellas:
   - los robots corren en el PC de cartera; si se apaga, la cola queda «en espera»
     (PRI-09);
   - el robot entra solo con la clave de la bóveda, con tres condiciones (PRI-10);
   - el captcha lo resuelve el gestor en un recuadro dentro de /prime (PRI-11);
   - hay un usuario institucional por entidad, y el de cada gestor queda preparado (PRI-12);
   - al actualizar una clave, se prueba en ese momento (PRI-13);
   - la clave avisa a los 45 días en amarillo y a los 60 en rojo, o desde la fecha que
     anuncie el portal (PRI-14);
   - si no hay radicado, se marca «sin número» con un motivo (PRI-15);
   - el orden de las entidades es PROTEGER, COOSALUD y SIMED (PRI-16);
   - el diseño no usa letras de unidad (PRI-17).
2. **Lo que el motor ya tiene**, revisado en el código antes de proponer:
   - la página nueva en «/» y «/v2», con usuarios y la asignación por gestor;
   - «Para aprobar»;
   - la cola de radicación (`radicaciones_eps`, con llave única para no radicar dos veces);
   - el agente de robots, con su latido (`agentes_pc`);
   - los robots de COOSALUD, SIMED y Mutual Ser;
   - la carpeta del GI (`carpeta_del_gi.py`);
   - una bóveda cifrada (`entidad_credenciales`) **que ningún robot usa**. COOSALUD y
     SIMED leen la clave de variables de Windows (`setx`), la Suite de un archivo local,
     y en GENESIS y Mutual Ser entra una persona. Por eso un cambio de clave rompe el
     proceso.
3. **La propuesta de arquitectura**, en una página:
   https://claude.ai/artifact/Ec81uhuPqUYgEzYCGJNvvy (copia en
   `docs/ARQUITECTURA_PRIME_PROPUESTA.html`). Trae:
   - dónde vive cada cosa;
   - los seis pasos del caso: el paso sale de los hechos y no se guarda aparte;
   - las pantallas y las «puertas» entre la pantalla y el motor;
   - los datos: qué se reusa y las 3 tablas nuevas;
   - las claves;
   - el robot, con el piloto revisado en la página;
   - las 5 partes con su prueba de 2 minutos;
   - los supuestos marcados.

   **No se ha escrito código de /prime.**

#### PENDIENTE
- **El OK de Yesid a la propuesta**, y a los tres puntos que propuso Claude:
  - la carpeta de cada caso en `D:\USUARIO CARTERA\Documents\CASOS PRIME\<ENTIDAD>\<FACTURA>`,
    que se puede cambiar en Ajustes;
  - la clave de PROTEGER se lee de la bóveda desde la parte 3;
  - el piloto de cada tanda se revisa en la página.
- **Su `net use`**: el 25-11, su Z: mostró las carpetas de `\\Prime\radicacion_2026`, y
  G-10 dice que esa es Y: (PRI-17).
- **Supuestos sin confirmar:**
  - que GENESIS no pide captcha;
  - qué identificador da GENESIS al guardar;
  - que la cuenta del motor abre `\\Prime` por la ruta de red cuando el agente corre solo.

#### LO QUE SIGUE
- **Primero, cerrar la NG-454-68001** de PROTEGER (HUS0000574344, GI-33-5751-2026), que
  es la prueba real de todo el recorrido (PRI-18): el robot con el escrito sin signos,
  «Marcar radicada» con el GI y las fotos, y la carpeta del GI.
- Con el OK, la **parte 1**: /prime, «Mis casos» por paso, la ficha con el paso y la
  búsqueda en el historial, con el README corto. Va en un PR propio (G-42).

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.17, PRI-01 a PRI-18.
- `docs/ARQUITECTURA_PRIME_PROPUESTA.html`: la página de la propuesta, tal como se publicó.
