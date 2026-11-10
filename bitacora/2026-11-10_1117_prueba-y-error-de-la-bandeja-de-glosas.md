### Prueba y error de la Bandeja de glosas (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, mientras tanto sigue con la Bandeja de
glosas» y «dale, sigue con la prueba en vivo de la Bandeja». Es el cuarto botón de la
prueba y error del menú, después de Inicio, Subir Excel y el Buzón.

**El botón abre cuatro pestañas.**
- **Bandeja:** la pantalla nueva.
- **Mis glosas, Vencimientos e Historial:** las pantallas de la página vieja, metidas
  dentro de la nueva.

**La prueba en vivo.**
- Se hizo en la copia de prueba, con 7.909 glosas ficticias, como administración y
  como gestor.
- Los tiempos se midieron con la máquina libre.
- Nada de lo que se marcó salió de la copia.

#### Bandeja (la nueva): nota 8 de 10, se queda

**Qué hace:** la lista de glosas, a la izquierda, y la ficha de la glosa escogida, a la
derecha.
- **Las pestañas** de la lista: Abiertas, Vencidas, Vencen en ≤ 3 días, Listas para
  radicar, No listas, Sin calificar, Ratificadas, Cerradas y Todas, cada una con su
  cifra.
- **Los filtros:** causal y entidad, y la búsqueda por factura, radicado o paciente.
- **La ficha:** el caso, los valores, lo que glosa la entidad, los soportes que
  necesita la glosa, el escrito y las acciones:
  - Responder o abrir en Analizar;
  - el PDF radicable;
  - marcar respondida o radicada;
  - copiar el escrito;
  - la mesa de conciliación;
  - reasignar y eliminar;
  - la nota crédito;
  - enviar a revisión, o aprobar.

**La prueba:**
- **Rápida:**
  - la lista sale en 0,15 s y las cifras en 0,38 s;
  - cambiar de pestaña toma de 0,05 a 0,27 s;
  - la ficha abre en 0,07 s;
  - la búsqueda tarda 0,5 s y la página 2, 0,19 s.
- **Las cifras cuadran con Vencimientos:** 5.149 vencidas y 44 críticas en las dos.
- **«Marcar radicada»** no deja pasar sin el número. Con el número queda «Radicación
  registrada».
- **«Marcar respondida»** avisó que el escrito había cambiado después de calificarlo,
  que es lo correcto, y dejó la glosa «Respondida».
- **El PDF radicable** bajó bien: 3 KB, un PDF válido.
- **«Bajar la lista»** baja 100 de 5.497, y lo dice («Para todas, use Informes»).
- **Sin errores** en la página.

**Lo que no cuadra:**
- **La búsqueda solo mira la pestaña abierta.** Se buscó un paciente con su glosa
  «Levantada» y salió «Nada con esos filtros. Revise el número de la factura»: la
  glosa existe, pero está en «Cerradas».
- **No tiene acciones por lotes.** Trabaja una glosa a la vez. Las acciones por lotes
  están en «Mis glosas».

#### Mis glosas (la vieja): nota 6 de 10

**Qué hace:** la lista del gestor, en Lista o Kanban, con vistas rápidas (urgentes,
vencen hoy, aprobadas, requieren soportes, TA sin contrato, alta cuantía, dictamen
obsoleto) y acciones por lotes:
- generar respuestas con IA, hasta 100;
- marcar respondidas;
- reabrir;
- «la EPS levantó» o «ratificó»;
- reasignar;
- bajar en CSV.

**Lo que no cuadra:** el aviso rojo de arriba cuenta mal (`GET /glosas/vencen-24h`).
- Dice «N glosas vencen en las próximas 24 h», pero cuenta también todas las ya
  vencidas.
- Además corta la cuenta en 200, y el valor en riesgo es solo el de esas 200.
- En la prueba dijo «200 glosas · $ 97.054.251» cuando había 5.149 vencidas por
  $ 2.823.670.970.

#### Vencimientos (la vieja): nota 6 de 10

**Qué hace:** el tablero por niveles: vencidas, críticas, alerta alta y preventivas,
cada uno con su valor.
- Tiene filtros por pagador, entidad, gestor y fechas.
- Tiene los botones «Volver a leer el share» y «Simular notificaciones».
- Sus cifras son las mismas de la Bandeja: la regla única funciona.

**Lo que no cuadra:**
- **La primera vez que se abre en la sesión tardó de 12 a 26 s en llenarse.**
  - Al abrir cualquier pantalla de la página vieja, esa página arranca entera: 46
    pedidos en 10 s.
  - Entre ellos van el cálculo de vencimientos 3 veces (1,5 MB cada una), las alertas
    2 veces (1,1 MB) y tableros que no se ven (plata recuperada, inteligencia,
    analítica).
  - Cada pedido solo tarda medio segundo, pero todos a la vez se estorban.
  - La segunda vez que se abre tarda 1,5 s.
- **La tarjeta «Críticas» dice «2 días o menos».** Es el umbral viejo: desde el 04-11
  es 3 (PN-24). La misma pantalla, arriba, dice «3 crítica».

#### Historial (la vieja): nota 7 de 10

**Qué hace:**
- el archivo de todas las glosas, con filtros avanzados;
- **«Formato DGH»**, el Excel de 26 columnas para cargar en DGH;
- «Exportar XLSX» y «CSV».

Abre en 0,2 a 0,8 s.

#### La familia completa: nota 7 de 10, se queda

La Bandeja es la pantalla principal y está bien hecha. Las tres viejas aportan cosas que
la nueva no tiene:
- las acciones por lotes de Mis glosas;
- los niveles y el share de Vencimientos;
- el Formato DGH de Historial.

Pero repiten la lista y cargan lento la primera vez.

**De paso, sin comprobar en el PC:**
- En la copia de prueba, el gestor vio 5.490 glosas como «las suyas» aunque solo tenía
  25.
- La regla de «Mis glosas» (`_condiciones_de_gestor`) también toma como suyas las
  glosas cuyo gestor contiene el comienzo de su correo, y en los datos ficticios todos
  se llaman «Gestor ficticio N».
- Con nombres reales casi no debería pasar, pero no lo he visto en el PC.

#### PENDIENTE

- **Decisiones de Yesid** (P-178 en el registro):
  - si las acciones por lotes de Mis glosas pasan a la Bandeja, y luego Mis glosas
    sale;
  - si Vencimientos sigue como pestaña aparte o sus niveles pasan a la Bandeja.
- **Defectos claros, para arreglar con su visto bueno:**
  - el aviso rojo de Mis glosas: contar todo, sin el tope de 200, y decir cuántas
    están vencidas y cuántas vencen hoy o mañana;
  - la tarjeta «Críticas: 2 días o menos»: usar el umbral del motor;
  - la búsqueda de la Bandeja: si no encuentra nada en la pestaña abierta, buscar en
    todas y decir dónde está.
- **Por proponer:** que la página vieja, metida en la nueva, no arranque sus tableros
  ni pida tres veces el cálculo de vencimientos. Es lo que hace lenta la primera
  pantalla vieja de la sesión, no solo Vencimientos.

#### LO QUE SIGUE

- Con su visto bueno, los arreglos de arriba.
- El siguiente botón del menú: **Analizar glosa** (2 · Responder).

#### CHANGELOG

- Sin cambios de código: es una evaluación.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  - `subir/probar_bandeja.js`, `medir_bandeja.js`, `contar_pedidos.js`,
    `cambiar_pestanas.js` y `probar_respondida.js`;
  - la copia de prueba `motor_subir.db`, con datos ficticios.
