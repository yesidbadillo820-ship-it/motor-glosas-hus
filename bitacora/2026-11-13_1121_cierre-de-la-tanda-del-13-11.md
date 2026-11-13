### Cierre de la tanda del 13-11: los cuatro botones que faltaban (13-11)

**Lo que pidió Yesid el 13-11-2026 (9:10 a. m.):** «arregla todo lo de sugerencias y
todo lo que salga en los botones que hacen falta, luego a darle full con el boton de
ANALIZAR GLOSA». Esta nota cierra la primera parte. Cada botón tiene su propia nota,
con la prueba, lo que se arregló y lo que decide Yesid:

| Botón | Nota | Antes | Pruebas nuevas |
|---|---|---|---|
| Sugerencias | `2026-11-13_0948_arreglos-de-sugerencias.md` | (los nueve puntos del 12-11) | 76 |
| Diagnóstico | `2026-11-13_1023_prueba-y-arreglos-de-diagnostico.md` | 6 de 10 | 62 |
| Pre-auditoría antes de facturar | `2026-11-13_1048_prueba-y-arreglos-de-pre-auditoria-antes-de-facturar.md` | 6 de 10 | 45 |
| Salud Total | `2026-11-13_1048_prueba-y-arreglos-de-salud-total.md` | 5 de 10 | 51 |

**234 pruebas nuevas.** Contra el código de antes, la mayoría fallan: prueban los
defectos. Las demás vigilan lo que ya estaba bien.

**Con esto quedan probados los siete que la nota del 11-11 daba por pendientes:**
Auditoría, Papelera, Expediente, Sugerencias, Diagnóstico, Pre-auditoría antes de
facturar y Salud Total. «Mi día» y «Mi desempeño» no tuvieron una ronda propia: se
vieron de paso en las de Inicio, Informes y Expediente.

#### La batería completa

- **La primera corrida salió en ROJO, con 1 falla de 28.743.** En «Diagnóstico» se
  había cambiado el aviso «✕ Ningún proveedor responde» por «✕ Ninguna contesta». Una
  prueba vieja exige la frase de antes: es la alarma de verdad, la que no debe perderse
  (lección del 05-08-2026, cuando el panel gritaba por un modelo retirado). La frase de
  antes ya era clara: se devolvió, y la prueba nueva también la exige.
- **Mientras tanto, otro chat fusionó el #1152** (la quinta corrida de la batería «al
  límite»). Se juntó con esta tanda antes de repetir: la corrida que cuenta es la de lo
  que se sube.
- **La segunda corrida: VERDE**, con 28.854 pruebas y las 297 del juego dorado, en 13
  minutos y medio.
- **Al ir a subir, entró el #1153** (el robot del SIMED). Se juntó y se corrió una
  tercera vez: **VERDE, con 28.864 pruebas**. Esa es la que cuenta.

#### PENDIENTE

- **Lo que decide Yesid**, de esta tanda (registro de decisiones):
  - **P-208:** el pedazo de la clave de la IA que se ve en «Diagnóstico» y en el aviso
    que ve un gestor cuando la clave está mala; y que coordinación vea los modelos de
    IA en «Informes».
  - **P-209:** el texto de extemporaneidad de Salud Total no cabe en las 500 letras y
    pierde la petición de levantar la glosa. Hay una propuesta de 482 letras. Y ese
    texto dice «conforme al marco contractual vigente» cuando con Salud Total no hay
    contrato.
  - **PN-37:** confirmar lo que *propuso Claude*: «Sugerencias» es el Buzón del equipo,
    el bombillo arriba en todas las pantallas, el tope de 5.000 letras, que consulta
    lea «Pre-auditoría antes de facturar» y que no tenga «Salud Total».
  - Siguen abiertas de antes: P-201 (Papelera), P-203 (lo que el gestor ve recortado en
    el expediente), P-204 (cómo vender el motor) y P-207 (las glosas sin fecha).
- **En el PC, cuando esto esté fusionado y desplegado:**
  - abrir «Diagnóstico» con una cuenta de administración: debe salir el resumen
    arriba, en claro, y en modo oscuro sin cuadros blancos;
  - correr el comando que solo lee de la nota de «Pre-auditoría antes de facturar»;
  - probar «Salud Total» con una notificación de verdad;
  - si se cargó en el portal de Salud Total un archivo de extemporaneidad hecho en esa
    pantalla (por lo menos del 13-10 para acá), revisar cómo lo recibió: salía con dos
    columnas de más.

#### LO QUE SIGUE

- **«Analizar glosa» a fondo**, lo que más le interesa a Yesid para cerrar la semana.
  Sin tocar lo que escribe la IA: eso lo trabaja el otro chat con la batería «al
  límite», en las mismas piezas del motor, y se chocarían.

#### CHANGELOG

- `static/index.html`: el aviso de cuando ninguna IA contesta vuelve a «✕ Ningún
  proveedor responde».
- `tests/test_frontend/test_diagnostico_los_arreglos_en_la_pantalla.py`: exige esa
  frase.
- El resto de la tanda está en el CHANGELOG de cada una de las cuatro notas.
