### La página nueva es la principal (29-10)

**Qué pidió Yesid.** «SIGUE CON TODO PRIMERO EMPIEZA CON LO QUE CREAS MAS
IMPORTANTE Y EMPIEZA CON LA FUSION DE V2 A LA PAGINA PRINCIPAL». Con eso
resolvió P-152, que quedó como PN-17 en `docs/DECISIONES_DEL_AUDITOR.md`. Es la
etapa 5 del plan.

**Lo que se hizo.**
- `iaglosassinac.help/` abre la página nueva.
- La de siempre queda en `/clasica`, con todas sus pantallas. Arriba de su
  menú lateral tiene el enlace «Página principal» para volver. Primero se puso
  en la cabecera, pero a 1024 px ya no cabía (quedaba debajo de las ramas de
  Navidad, lo pilló la revisión) y en el celular quedaba escondido.
- **Más herramientas.** El menú nuevo tiene abajo el grupo «Más herramientas».
  Ahí está, a un clic, todo lo que el menú de siempre ofrece y el nuevo todavía
  no trae: Mis glosas, Historial, Vencimientos, Malla contractual, el Tablero,
  Glosas ADRES, Salud Total, la Papelera y el resto. Cada uno abre la de
  siempre (↗).
- **Quién ve qué.** En «Más herramientas» cada quien ve lo mismo que veía en
  la de siempre:
  - al gestor, sus pantallas;
  - a coordinación, también el Expediente y el Mando;
  - a administración, también Sugerencias y Diagnóstico.

  Una prueba vigila que no se pierda ningún botón y que las reglas coincidan
  con las de la de siempre.
- **Enlaces viejos.** Los marcadores y enlaces de la de siempre siguen
  llegando a ella: `/#analizar`, `/?tab=…`, el «Responder» de la bandeja y el
  acceso directo del celular.
- Fotos con el motor de prueba: el ingreso en `/`, Inicio con «Más
  herramientas» abierto (coordinación y gestor), el enlace viejo que llega a
  `/clasica` y el botón de volver.

**La revisión de datos de pacientes que estaba pendiente.** Se miró en el
código y quedó como P-158 y P-159, con una propuesta para cada una. No se
cambió ninguna regla: son decisiones de Yesid.
- El PDF radicable del escrito lo baja cualquier usuario con sesión e imprime
  el nombre completo del paciente. La descarga no queda en la auditoría.
- Los PDF de Y: los abre cualquier usuario con sesión, también el de consulta.
  Esas aperturas sí quedan en la auditoría.

**P-154, el primer paso.** El motor ya aprende algo de las decisiones de la
entidad (`app/services/aprendizaje_feedback.py`):
- si la entidad levanta, el escrito que ganó pasa a modelo («Gold»);
- si ratifica, se retira ese modelo.

Pero eso solo pasa cuando alguien marca la decisión a mano, y la IA nunca ve
qué ratificó la entidad ni por qué. Al subir la hoja de ratificadas, la glosa
recibe el texto fijo de ratificada. El escrito que no le bastó a la entidad
queda en las versiones (`dictamen_versiones`) o en la glosa inicial.

Antes de cambiar lo que escribe la IA hay que ver cuántas ratificadas sirven
para aprender: las que traen el motivo de la entidad y el escrito anterior.
Para eso se dejó `tools\DIAGNOSTICO_RATIFICADAS.cmd`. Es de doble clic, con
la sesión normal; solo cuenta y no saca datos de pacientes.

#### PENDIENTE
- **Correr `tools\DIAGNOSTICO_RATIFICADAS.cmd` en el PC** y traer lo que diga:
  con eso se arma P-154.
- **Lo que decide Yesid de los datos de pacientes:** P-158 y P-159.
- **El caso real en el PC**, después del autodespliegue:
  1. entrar a `iaglosassinac.help`: debe salir el ingreso nuevo;
  2. abrir algo de «Más herramientas»;
  3. abrir un marcador viejo, como `/#analizar`, y ver que llega a la de
     siempre;
  4. que un gestor entre y vea sus pantallas.
- Lo que sigue del plan en `/v2`: Informes y el Validador RIPS, con su maqueta.
- Lo que decide Yesid: P-153 a P-157.

#### LO QUE SIGUE
- La revisión de datos de pacientes que estaba pendiente (los PDF de Y: y el
  PDF del escrito), y P-154 si Yesid la aprueba.

#### CHANGELOG
- `app/api/routers/pwa.py`:
  - `/` sirve `static/v2.html`;
  - `/clasica` sirve `static/index.html`;
  - `/importar-masiva` redirige a `/clasica#importacion-masiva`.
- `static/v2/v2-base.js`:
  - `CLASICA` y la redirección de los enlaces viejos;
  - `MAS_HERRAMIENTAS` y `pintarMasHerramientas`;
  - `rutaCalendario` y `MUDADAS` apuntan a `/clasica`.
- `static/v2.html`, `v2-bandeja.js`, `v2-inicio.js` y `v2-pantallas.js`: los
  enlaces ↗ van a `/clasica`.
- `static/v2.html` y `v2.css`: el lugar y los estilos de «Más herramientas».
- `static/index.html`: el enlace «Página principal» arriba del menú lateral (`.sn-volver`).
- `static/preauditoria.html`: «Ver en el motor» va a `/clasica#pre-auditoria`.
- `static/manifest.webmanifest`: los accesos directos.
- Pruebas:
  - `test_la_pagina_principal_es_la_nueva.py` (nueva);
  - las que abrían `/` esperando la de siempre ahora abren `/clasica`:
    `test_la_pagina_se_recarga_sola.py` y `navegador/pantalla.js`;
  - ajustadas `test_pwa_endpoints.py`, `test_la_bandeja_nueva_no_quita_botones.py`
    y `test_el_calendario_vive_en_conciliacion.py`.
