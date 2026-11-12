# Expediente Inteligente

**Qué es.** La pantalla **Expediente** (menú, grupo «Administración») reúne
en un solo lugar todo lo de una glosa: de qué factura es, con qué contrato se
defiende, sus documentos y lo que ha pasado desde que llegó. Lo que antes
exigía abrir el historial, un popup de timeline, la pantalla de conciliación
y el buscador de soportes.

> **Actualizado el 12-11-2026 (PN-36)**, después de la prueba y error de la
> pantalla. El detalle está en
> `bitacora/2026-11-12_1724_arreglos-de-expediente.md`.

## Cómo se usa

1. Abrir **Expediente** en el menú y escribir el **número de la factura**
   (HUS000…), completo o una parte. **Buscar** o Enter.
2. Si hay varias facturas se listan (las 20 más recientes, y dice cuántas hay
   en total); un clic abre el expediente. Una factura con varias glosas abre
   «Toda la factura», con un botón por glosa.
3. Si lo escrito es el número interno de una glosa, se ofrece aparte.
4. Si la glosa fue eliminada, la pantalla lo dice: quién, cuándo y por qué.
5. El botón **📜 Línea de tiempo** de la ventana de cualquier glosa también
   entra directo acá.

## Qué muestra

- **Ficha**: factura, entidad, código, estado, valores, responsable (por su
  nombre), versiones del escrito y, al final, el número interno de la glosa.
- **Contrato** (⚖️, con color): la verificación contractual registrada al
  analizar — verde = contrato vigente el día del hecho, ámbar = ese día no
  regía ninguno (se defendió a SOAT pleno), rojo = pagador fuera de la
  malla. **Sin constancia no se afirma la vigencia:** se dice qué contrato
  regía según la malla y con qué fecha se miró (radicación, recepción u hoy),
  que no es la del servicio.
- **Conciliaciones**: actas y resultados de mesa de esa glosa.
- **Centro documental**: el PDF radicable, el escrito y el paquete de
  evidencia.
- **Línea de tiempo completa** con filtros de un clic (Cambios, Escrito,
  Constancias del contrato, Comentarios, IA, Quién miró documentos, Robots):
  cada renglón dice qué pasó con las palabras de «Auditoría», quién por su
  nombre y cuándo. «Más datos» abre el detalle en renglones.

## Quién ve qué

- **Coordinación y administración** tienen el botón en el menú y ven todo.
- **El gestor y consulta** entran por «📜 Línea de tiempo». No ven desde qué
  equipo se hizo cada cosa, lo que costó cada llamada a la IA ni quién miró
  los documentos: es lo que «Auditoría» solo muestra a coordinación y a
  administración. *Lo propuso Claude; si Yesid prefiere que no lo abran del
  todo, es la pregunta P-203 del registro de decisiones.*
- A la pantalla no viajan el nombre del paciente ni la lista de soportes.

## Todo termina en el expediente

Cada acción del sistema deja constancia que aparece aquí sin configurar
nada: los análisis dejan la **verificación contractual**, las actas de mesa
dejan **ACTA EXCEL OPTIMIZADA / PDF**, los cambios de estado y las
conciliaciones quedan como eventos. Regla de construcción: si algo no queda
registrado y consultable en el expediente, no está terminado.

## Para consultarlo desde fuera de la pantalla

- **API**: `GET /glosas/{id}/expediente` (todo consolidado, con lo que le
  toca al rol de quien pide), `GET /glosas/expediente/buscar?q=…` (por
  factura; el número interno va aparte) y
  `GET /glosas/expediente/factura?numero=…` (el número completo). Cualquier
  usuario autenticado puede leer; escribir sigue exigiendo rol de auditor o
  superior en cada acción de origen. Cómo se busca y qué se le entrega a cada
  rol está en `app/services/expediente.py`.
- **Chat IA**: preguntar «¿qué ha pasado con la factura HUS…?» — el
  asistente usa la herramienta `consultar_expediente`, que arma la misma
  consolidación (`construir_expediente`). Por dentro va completa; lo que se
  le recorta a cada rol se recorta al entregarla a la pantalla.

## Qué se retiró

El popup de timeline (ventana aparte con `document.write`) se eliminó: la
línea de tiempo ahora vive dentro de la aplicación, con búsqueda y filtros.
