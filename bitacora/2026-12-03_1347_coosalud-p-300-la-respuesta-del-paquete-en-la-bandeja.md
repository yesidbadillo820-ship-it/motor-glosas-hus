### COOSALUD P-300: la respuesta del paquete en la bandeja (03-12)

**03-12-2026.** Yesid, después de fusionar el PR #1398 (COOSALUD en el motor): «listo
sigue». Lo que había quedado a medias de ese frente era P-300: unas 500 glosas de COOSALUD
están en la bandeja del motor, traídas de DGH, pero se contestan en VCO con la planilla
del paquete. En el motor seguían como «sin analizar», y contaban en Vencimientos y en la
línea base. El MASIVO solo las contaba.

**Por qué se pudo hacer ahora.** En la Parte 4 se dejó a medias porque se creyó que la
bandeja guardaba un solo escrito por glosa. No era así: desde el 23-11 (PN-82) cada
concepto tiene su propia respuesta, en la glosa que lo contesta. Con eso, la respuesta
distinta de cada concepto (RE9502 o RE9901, con el texto de su tipo) cabe donde la
bandeja ya la sabe leer.

**Lo que hace «Anotar en la bandeja»** (sección nueva «La bandeja del motor», en la página
del paquete, después del GI):
- Cada concepto del MASIVO que está en la bandeja recibe el mismo código y el mismo texto
  que lleva el MASIVO, que son los de la planilla de VCO (CO-25). Los encuentra por el Oid
  de DGH, como el conteo del MASIVO.
- Va por el camino de siempre de la bandeja. La glosa del libro queda RESPONDIDA cuando
  todos sus conceptos tienen respuesta, y LISTO si todos están listos.
- No toca:
  - un concepto que ya tiene escrito, porque lo escribió alguien;
  - la calidad a tiempo sin texto, que es de las médicas;
  - una glosa decidida, con nota crédito o ya radicada.
- Con el GI del paquete y el pantallazo de cierre de VCO de la factura (CO-31), la glosa
  con todos sus conceptos contestados queda **radicada ante la entidad**, con el GI y la
  fecha del pantallazo. Así sale del reloj de Vencimientos. Sin pantallazo no se inventa
  la fecha: queda respondida, y la página nombra esas facturas.
- Antes de escribir, la página pregunta con los números: cuántos conceptos escribe,
  cuántos no toca, cuántas glosas radica. Se puede oprimir otra vez cuando llegue el GI;
  lo ya escrito no se repite.
- Corre por detrás y dice cómo va («Escribiendo la respuesta de VCO: 25 de 480
  conceptos…»). Si se corta, la página lo dice, y al oprimir otra vez lo ya anotado no se
  repite (mandamiento 6). Se midió aquí: 200 conceptos en 3,3 segundos; en el PC, con la
  base grande, puede tardar más.
- Todo queda en el historial del paquete y en la auditoría de cada glosa.

**De paso:**
- «Volver a armar» ya no olvida lo anotado en la bandeja ni la copia en el PC. Antes las
  borraba del resumen del paquete.
- Un trabajo del paquete que falla borra lo que dejó a medias. Para uno sin carpeta ni
  ZIP propios, como este, habría borrado la carpeta entera del paquete y todos sus ZIP,
  incluido el de VCO. Ahora no borra nada, y hay una prueba que lo comprueba.
- La glosa que contesta cada concepto lleva el plazo vivo de la glosa del libro
  (`vencimiento_dinamico.dias_para_mostrar`), no la columna congelada: lo pide la prueba
  de «el plazo vivo», que entró el mismo día.

**Cómo se probó.** Con una bandeja armada a propósito, con los Oid del export de prueba:
- la extemporánea queda con RE9502 y el texto de VCO;
- la de tarifas, con RE9901 y su texto;
- lo escrito a mano y la calidad a tiempo quedan como estaban;
- las glosas completas quedan RESPONDIDAS, y otra vez no repite nada;
- con el GI, la que tiene pantallazo queda radicada con el GI y la fecha del pantallazo,
  y sale del reloj; la que no tiene pantallazo sigue en el reloj;
- una glosa decidida no se toca;
- si el trabajo falla a la mitad, no se borra ni un archivo del paquete y la página dice
  el error; si el motor se reinicia mientras anota, la página dice que se cortó.

La página también se probó: en node (los estados y la pregunta antes de anotar) y en el
navegador de punta a punta. **Falta el caso real** (mandamiento 12): un paquete de verdad,
con su MASIVO, contra la bandeja del PC.

**Fusionado el 03-12 en el PR #1403**, con la batería en VERDE (36.649 pruebas bien). La
primera vuelta se cortó en el 13 % porque se reinició el contenedor, sin ninguna falla
hasta ahí; la segunda salió completa. Los chequeos de GitHub no corrieron, por la
facturación de la cuenta.

#### PENDIENTE

- **Probarlo con el primer paquete real**, en el PC: oprimir «Anotar en la bandeja»
  después del MASIVO, mirar en la Bandeja unas cuantas glosas de COOSALUD y, cuando llegue
  el GI, oprimir otra vez y ver que salen de Vencimientos.
- **Lo que propuse y él no ha decidido** (anotado en P-300): que la glosa quede radicada
  con el GI y la fecha del pantallazo sin pasar por los frenos de «Marcar radicada», porque
  la respuesta ya salió en VCO y aquí solo se anota. Se le preguntó en el chat el 03-12;
  fusionó el PR, pero no ha dicho nada de eso. Mientras no lo diga, sigue como propuesta.

#### LO QUE SIGUE

- El primer paquete real por «Subir Excel» (lo de `bitacora/2026-12-03_0847_coosalud-…`),
  ahora con «Anotar en la bandeja» al final.

#### CHANGELOG

- `app/services/paquete_coosalud.py`: `anotar_en_la_bandeja` (el plan sin cambiar nada, y
  con `aplicar` lo escribe y radica), `pedir_anotar_en_la_bandeja` y el trabajo `_BANDEJA`
  (`correr_bandeja`, `lanzar_bandeja`), que corre por detrás; `_fallo` no borra nada de un
  trabajo sin carpeta ni ZIP propios; `_respuestas_del_masivo` (Oid → código y texto),
  `_fechas_de_cierre` (la fecha del pantallazo de cada factura, del Excel con el GI),
  `vista_de_la_bandeja`; `MODELO_VCO` y `ORIGEN_VCO`. `CLAVES_QUE_SE_CONSERVAN` suma la copia
  en el PC y lo anotado en la bandeja.
- `app/api/routers/entrada_unica.py`: `GET` y `POST /procesos/{id}/paquete/bandeja`, y
  `resultado.anotar_bandeja` en el proceso.
- `static/v2/v2-entrada.js`: `bandejaHtml`, `preguntaDeLaBandeja` y el botón; la frase del
  MASIVO remite a la sección nueva.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (2.2, el paquete de COOSALUD),
  `docs/CONTEXTO_COOSALUD.md` (3.0) y `docs/DECISIONES_DEL_AUDITOR.md` (P-300 y CO-32).
- Pruebas: cinco nuevas en `tests/test_api/test_subir_excel_paquete_coosalud_api.py` y dos en
  `tests/test_frontend/test_subir_excel_paquete_coosalud.py`, más la foto de la sección.
