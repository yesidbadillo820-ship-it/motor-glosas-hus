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
4. **Yesid la aprobó en lo general** (PRI-19): el orden de las partes, el paso del caso
   calculado, la huella del PDF, el piloto con foto, el «En espera» en amarillo y que el
   caso de hoy vaya primero. Hubo cinco puntos que no aprobó, y la **versión 2** de la
   página los trae:
   - **la carpeta de los casos va en el servidor del área** (PRI-20), al lado de
     «RESPUESTA GLOSAS (GI-GR-DEV)», donde él dejó los GI el 11-11. En D: era un solo
     punto de falla. No era por velocidad: un caso pesa pocos megas;
   - **las copias de cada noche van cruzadas** (PRI-21): la base, del PC al servidor, y
     las carpetas, del servidor al D: del PC, a las 3:30 a. m., con una luz en Ajustes;
   - **la clave en uso sigue hasta que la nueva entre** (PRI-22);
   - **lotes de 10, con revisión entre lote y lote** (PRI-23). Coordinación fija el
     máximo, y nunca sube solo;
   - **la llave de la bóveda va en dos sitios, uno fuera del hospital** (PRI-24), y
     Ajustes avisa si falta;
   - **la respuesta se congela al entrar a la cola** (PRI-25). Hoy no existe: las dos
     rutas del PDF lo arman otra vez en cada descarga, y una glosa radicada se puede
     volver a analizar.
5. **Se resolvieron dos supuestos:**
   - **la bóveda no está configurada en el PC.** La búsqueda de Yesid, que solo
     contesta True o False, dio False en el `.env`;
   - **Z: es `\\Prime\radicacion_2026` en el PC de cartera.** Así sale en su ventana de
     archivos.

#### PENDIENTE
- **Dos datos de Yesid para /prime:**
  - la carpeta exacta de los casos (se propuso
    `…\2. TRAMITE DE GLOSAS\2026\CASOS PRIME\`);
  - los dos sitios de la copia de la llave.
- **El caso NG-454 no está cerrado.** En `GENESIS_EVIDENCIA` solo está el .zip de las
  11:06, así que la corrida con el escrito sin signos no llegó a armar el suyo. Lo más
  probable es que no se haya hecho. A las 11:07 se oprimió GUARDAR a mano. Se le pidió
  mirar la lista de «Notificación Glosa»:
  - si la NG sigue ahí, se corre el robot con el texto sin signos;
  - si ya no está, se marca radicada con la captura de «Consulta Not. de Glosa».
- **En «Marcar radicada», el campo del GI muestra «GI-33-5751-2026» en gris como
  ejemplo**, y parece escrito. Se cambia por un ejemplo que no sea un GI de verdad en el
  próximo PR.
- **Supuestos sin confirmar:**
  - que GENESIS no pide captcha;
  - qué identificador da GENESIS al guardar;
  - que la cuenta del motor abre `\\Prime` por la ruta de red cuando el agente corre
    solo, y que puede escribir en la carpeta del área.

#### LO QUE SIGUE
- **Primero, cerrar la NG-454-68001** de PROTEGER (HUS0000574344, GI-33-5751-2026), que
  es la prueba real de todo el recorrido (PRI-18): el robot con el escrito sin signos,
  «Marcar radicada» con el GI y las fotos, y la carpeta del GI.
- Con el OK, la **parte 1**: /prime, «Mis casos» por paso, la ficha con el paso y la
  búsqueda en el historial, con el README corto. Va en un PR propio (G-42).

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.17, PRI-01 a PRI-25. Se corrigieron PRI-17
  (Z: confirmado) y PRI-18 (lo que se sabe del caso: no está comprobado que se haya hecho
  la segunda corrida).
- `docs/ARQUITECTURA_PRIME_PROPUESTA.html`: la página de la propuesta, tal como se publicó
  (versión 3).
