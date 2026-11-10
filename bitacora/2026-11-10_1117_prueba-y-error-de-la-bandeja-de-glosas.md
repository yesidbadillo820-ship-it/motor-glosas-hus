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

#### Arreglado el mismo día

Yesid: «dale, arregle los tres defectos y la lentitud».

1. **La lentitud de la página vieja metida en la nueva.**
   - Dentro de la nueva ya no precarga nada de su portada: ni los indicadores de
     su cabecera (que pedían las alertas cada 30 s), ni su tablero, ni las
     alertas de su menú, ni la insignia de inteligencia.
   - El saludo de Analizar, con lo que vence, se prepara la primera vez que se
     abre Analizar.
   - Cada pantalla vieja sigue cargando lo suyo al abrirse.
   - **Medido en la copia de prueba:**

     | | Antes | Ahora |
     |---|---|---|
     | Pedidos al abrir Vencimientos | 46 | 29 |
     | Veces que pide el tablero de vencimientos | 3 | 1 |
     | Vencimientos, primera vez en una sesión nueva | 12 a 26 s | 3,1 s |
     | Vencimientos, primera vez desde la Bandeja | 13,4 s | 1,2 s |

   - Analizar sigue mostrando su saludo y «5.149 glosas con el plazo ya
     vencido · 44 vencen en 3 días o menos».
2. **El aviso rojo de Mis glosas.**
   - La ruta (`/glosas/vencen-24h`) cuenta todas y manda aparte las vencidas y
     las que vencen hoy o mañana. La lista sigue mostrando 200.
   - El aviso dice: «Sin responder: 4.166 glosas vencidas y 17 vencen hoy o
     mañana · Valor en riesgo: $ 2.412.823.771».
   - **Sin responder**, porque su botón lleva a las que falta contestar.
     Vencimientos da 5.149: cuenta además las respondidas sin radicar, a las que
     el plazo les sigue corriendo. No es un error: cada cifra dice qué cuenta.
   - La vista rápida se llama ahora «⏰ Vencidas o ≤ 24 h».
3. **«Críticas: 2 días o menos».** Las tarjetas de Vencimientos toman el umbral
   del motor: «3 días o menos», «5 días o menos», «10 días o menos».
4. **La búsqueda de la Bandeja.** Si no está en la pestaña abierta, busca en
   todas y lo dice: «No está en «Abiertas». Está en «Todas»: la glosa de la
   factura HUS0009007287 quedó levantada». El botón **Ver en «Todas»** la abre.

#### PENDIENTE

- **Decisiones de Yesid** (P-178 en el registro):
  - si las acciones por lotes de Mis glosas pasan a la Bandeja, y luego Mis glosas
    sale;
  - si Vencimientos sigue como pestaña aparte o sus niveles pasan a la Bandeja.
- **En el PC, cuando se fusione:** abrir Vencimientos desde la Bandeja y ver que
  llene en uno o dos segundos.

#### LO QUE SIGUE

- El siguiente botón del menú: **Analizar glosa** (2 · Responder).

#### CHANGELOG

- **La evaluación** no cambió código. **Los arreglos del mismo día:**
  - `static/index.html`:
    - `initApp` no precarga la portada dentro de la nueva;
    - `paInicioSiHaceFalta`, nueva;
    - `_tituloAvisoPlazo`, nueva;
    - `VENC_NIVELES` y `vencNotaDe`, nueva;
    - la vista rápida «⏰ Vencidas o ≤ 24 h».
  - `app/api/routers/glosas.py`: `glosas_vencen_24h` manda `total` de todas,
    `vencidas`, `vencen_hoy_o_manana` y `mostradas`.
  - `static/v2/v2-bandeja.js`: `buscarEnTodas`, nueva.
  - `static/v2/v2.css`: `.bj-en-otra`.
  - **Pruebas:**
    - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_la_bandeja.py`, nueva;
    - `tests/test_api/test_sprints_lote_filtros_dashboard.py`: el tope de 200;
    - `tests/test_frontend/test_formato_unico_y_design_system.py`: la frase del
      aviso.
  - **Documentos:** `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2, 4.6 y 4.8).
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  - `subir/probar_bandeja.js`, `medir_bandeja.js`, `contar_pedidos.js`,
    `cambiar_pestanas.js` y `probar_respondida.js`;
  - la copia de prueba `motor_subir.db`, con datos ficticios.
