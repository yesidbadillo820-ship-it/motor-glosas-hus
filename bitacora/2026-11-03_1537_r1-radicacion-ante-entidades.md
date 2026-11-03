### R1: radicación ante entidades, preparar sin enviar nada (03-11)

Yesid mostró una pantalla de Stitch («Radicación de Cuentas y Glosas ante EPS»)
y pidió «una pagina para que se pueda radicar a las diferentes entidades asi
nos toque ir haciendo paso a paso como lo hemos echo con dispensario y
coosalud». Se le propusieron cuatro fases (R1 preparar, R2 correo, R3 portales,
R4 DGH) y dijo: «dale, arranca con la R1».

**Lo que ya existía y se reutilizó, sin armar nada paralelo:**
- **El libro de radicación en portales (V3 · Pilar 1, 07-10).** Tiene la matriz
  de portales (robot: COOSALUD, SIMED, Mutual Ser; persona: FOMAG, DGH, NUEVA
  EPS), los escudos al encolar y el agente del PC, que nunca recibe claves.
- **La ficha de entidades de la Suite Cartera**
  (`tools/suite_cartera_hus/config/entidades.json`, de
  RADICAR_FACTURAS_ENTIDADES.xlsx del 10-07-2026). Trae el canal de glosas de
  43 entidades: 32 por plataforma, 9 por correo y 2 por correo y físico.
- **El ZIP de PDF radicables por lote** (`/glosas/lote/pdf-zip`) y el veredicto
  LISTO / NO LISTO de la bandeja.

**Lo que se hizo:** la pantalla **«Radicación ante entidades»** de la página
nueva. Sale en «Más herramientas» y con un botón en «Radicación y plazos».

Por cada entidad muestra:
- lo abierto y lo LISTO, con su valor;
- la glosa que vence primero;
- por dónde se radica: portal con robot, portal con persona, correo, portal
  sin robot, físico o «sin canal en la ficha»;
- cómo va su libro de radicación.

Al abrir una entidad salen sus glosas y una lista de chequeo, con dos botones:
- **«Bajar el paquete de lo LISTO»:** los PDF radicables, de a 50 por ZIP.
- **«Mandar lo LISTO al libro»:** solo donde hay robot o portal con persona, y
  solo coordinación.

**No envía nada:** ni correo ni portal. **De la ficha nunca salen usuarios ni
claves**, y hay una prueba que lo comprueba.

De la maqueta **no** se tomó lo que no existe en la realidad: «API v4 Sanitas»,
«Nueva EPS B2B», «hash SHA-256», «certificado PKI». Ninguna EPS recibe así.

#### PENDIENTE

- **R2, radicar por correo:** decide Yesid desde qué buzón sale (la clave
  queda en el `.env` del PC), con qué entidad se empieza y si confirma cada
  envío. Los canales de SANITAS, UIS y FAMISANAR están en P-160, en la rama
  del otro chat, sin fusionar.
- **R3, los portales:** que el libro del robot tenga su piloto desde esta
  pantalla.
- **R4, el archivo de OBJECIONES para DGH** desde la pantalla.
- **La ficha de entidades tiene huecos:** 100 de 143 entidades no tienen canal
  de glosas. Se completa en la Suite, o en el Excel de origen.
- **Ver la pantalla en el PC** con los datos reales.

#### CHANGELOG

- `app/services/radicacion_entidades.py` (nuevo): `canal_de`, `resumen` y
  `lote`.
- `app/api/routers/radicacion.py`: `GET /radicacion/entidades` y
  `GET /radicacion/entidades/lote`.
- `static/v2/v2-radicacion.js` (nuevo), `static/v2.html`,
  `static/v2/v2-base.js` (la entrada del menú), `static/v2/v2-pantallas.js`
  (el botón en Radicación y plazos) y `static/v2/v2.css`.
- `tests/test_services/test_radicacion_entidades.py`: 8 pruebas.
