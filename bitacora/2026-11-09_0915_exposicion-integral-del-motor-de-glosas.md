### La exposición integral del Motor de Glosas (09-11)

**Lo que pidió Yesid el 09-11-2026.** Una exposición completa y fácil de entender de
todo el proyecto, para alguien que nunca lo vio:
- qué es, qué problema resuelve, cómo funciona, qué puede hacer y qué valor aporta;
- vista desde el negocio, el auditor, el usuario y la tecnología;
- separando lo verificado, lo que falta validar, lo experimental y lo propuesto;
- sin tocar la lógica del motor ni abrir frentes de desarrollo.

**Lo que se entregó:** `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`, de unos 2.900
renglones.
- Lleva los 13 capítulos que pidió, más el glosario y seis anexos.
- Sirve como manual general, presentación institucional, guía para auditores nuevos,
  base para desarrolladores e inventario funcional.

**Cómo se hizo:**
- Se leyeron el código, las pruebas, la bitácora, el registro de decisiones, los
  documentos de `docs/` y el historial de PR.
  - Las cifras se contaron sobre el código del commit `b0f85a00`: 969 rutas en 90
    grupos, 214 servicios, 180 herramientas, 62 lanzadores y 39 bots en el catálogo.
  - Las pruebas son las de la batería del 06-11: 25.451.
- Cada funcionalidad lleva su marca de madurez y su respaldo:
  - ✅ en uso con casos reales;
  - 🟡 probada, pero sin uso real suficiente;
  - 🧪 experimental;
  - 📝 propuesta.
- Ante la duda se puso la marca más prudente.
- Los anexos A a D (rutas, servicios, herramientas y bots) salen de la descripción que
  trae cada archivo. Ningún renglón se escribió de memoria.
- Se comprobó que los 335 archivos citados existen y que los 17 enlaces del índice
  llevan a su capítulo.
- No lleva claves, direcciones internas, correos ni números de factura reales: los
  escenarios son ficticios y lo dicen.

**Lo que el documento dice con todas las letras:**
- **El escrito de la IA todavía necesita revisión humana.** La última calificación a
  mano es del 28-10: 73 de 100 puntos y 18 % radicable sin tocar. No hay otra
  calificada después de los arreglos de noviembre.
- **Lo construido el 06-11 espera su prueba en el PC:** la entrada única, el buzón y
  MUTUAL SER factura por factura.
- Los riesgos de la auditoría del 06-11 siguen abiertos.
- Lo experimental no se presenta como capacidad actual.

**Lo que no se pudo verificar desde aquí:**
- las cifras de producción: glosas procesadas, plata recuperada, usuarios activos;
- la configuración real del PC (`SECRET_KEY` y las banderas);
- cuántas respuestas del motor terminaron levantadas.

El documento lo dice en su Anexo F.

**Ojo con los diagramas:** los tres diagramas Mermaid se revisaron a mano. No se
pudieron dibujar aquí, porque no se permitió bajar la librería de internet. GitHub
los dibuja, y los dos principales llevan además su versión en texto.

#### PENDIENTE

- **De Yesid:** leer el documento y decir qué no corresponde con la operación real. Se
  corrige ahí mismo.
- Las mismas decisiones abiertas de antes: P-176 y si la glosa ratificada es «cerrada»
  o «abierta».
- **Comprobar en el PC:** si `SECRET_KEY` es la propia.

#### LO QUE SIGUE

- Si Yesid lo quiere en Word para presentarlo: `python tools/md_a_word.py` sobre el
  documento. Los diagramas Mermaid salen como texto; los de texto se ven igual.
- Actualizar las cifras y las marcas de madurez cuando:
  - se corra una batería calificada a mano;
  - se pruebe en el PC lo del 06-11.

#### CHANGELOG

- **Nuevo:** `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`.
- No se tocó código, pruebas ni configuración.
