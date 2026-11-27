### Acta AHG-306-2026 de ASMET en el Excel de actas de SINAC (27-11)

**El pedido.** Yesid mandó dos archivos:

- el acta firmada `Acta_AHG-306-2026.pdf`, de ASMET SALUD EPS SAS con el
  hospital, del 30-10-2026, que hizo la firma auditora Holding Garrido;
- el reporte `Glosas_Holding_900006037_20260923-OK.xlsx`.

Escribió: «NECESITO QUE ME AYUDES HACER ESA ACTA CON EL MODELO DE SINAC
ACOMODANDO TODO COMO DEBE SER». Se empezó en el Word con el membrete (habilidad
`oficios-sinac`), y él corrigió: «DAMELA EN EL EXCEL DE ACTAS DE SINAC NO EL
WORD». Quedó como decisión MC-25. El Word no se entregó.

**Lo que dice el acta firmada.** Son 14 facturas, conciliadas el 30-10-2026,
sin nada pendiente:

- glosado: $60.978.862,45;
- el hospital acepta $23.597.300: la HUS476951 ($22.777.300), la HUS478311
  ($632.000), la HUS477752 ($117.500) y la HUS494929 ($70.500);
- ASMET levanta lo demás, $37.381.562,45, y eso es lo que paga.

Se cruzó con el reporte de Holding. En las 14 facturas cuadran el radicado, el
valor de la factura, la glosa y lo aceptado por el hospital.

**Lo que se entregó.** El archivo
`ACTA Nº AHG-306-2026 ESE HUS - ASMET SALUD EPS.xlsx`. Es la plantilla
`plantillas/ACTA_SINAC_2026.xlsx` llenada con el mismo código del motor que
usa la mesa (`escribir_en_modelo`). Lleva:

- **501 renglones**, uno por cada glosa del reporte de Holding;
- **la plata de cada renglón:**
  - VALOR ACEPTA IPS es lo que aceptó el hospital;
  - VALOR LEVANTA ENTIDAD es el resto, porque el acta firmada deja $0
    pendiente;
  - el ratificado es la fórmula del modelo y da $0;
- **la frase de cada renglón**, con la regla de la mesa (MC-01):
  - 310 dicen «EN CONCILIACION EPS LEVANTA GLOSA»;
  - los 191 aceptados dicen «EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL (o
    PARCIAL) POR EL VALOR DE $… POR CONCEPTO DE, …», con el motivo que
    escribió el hospital en el reporte;
  - si es parcial, sigue «EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $…»;
  - el valor que traía cada uno de los 191 textos del hospital es el mismo
    aceptado: se comprobó;
- **el encabezado:**
  - NIT 900935126, de `app/data/instructivos_radicacion.json`;
  - ASMET SALUD EPS SAS;
  - 30/10/2026 y acta AHG-306-2026;
  - periodo NOV 2025 - JUL 2026: es el «Periodo Servicio» de las 14 facturas,
    que trae la hoja oculta «base» del reporte;
  - 14 facturas;
- **las firmas:**
  - Carolina Cifuentes Arzuza, Técnico Auditor Glosas y Conciliaciones, por el
    hospital;
  - Javier Soto Fontalvo, Representante Firma Auditora Holding Garrido, por
    ASMET;
  - ninguna lleva correo, porque el acta no lo trae.

**Cómo se comprobó:**

- la revisión del propio motor da 501 renglones conciliados, 0 pendientes y
  «lista para firmar»;
- leído de nuevo el archivo terminado, las 14 facturas cuadran peso por peso
  con el acta firmada.

**Lo que no cuadraba o faltaba, y cómo quedó:**

- **«CANTIDAD FACTURAS» decía «$ 14».** La casilla K9 de la plantilla trae el
  formato de pesos. En esta acta quedó como número. En el motor sigue igual
  (ver PENDIENTE).
- **Los centavos de la HUS529140.** Su glosa es de $916.274,45, por 18
  renglones con centavos. El acta impresa muestra lo de la EPS en $916.274 y
  el pendiente en $0. En el Excel quedan los centavos, y lo levantado suma
  $37.381.562,45. En su hoja «Análisis», ASMET la tiene en $916.274.
- **Tipo de glosa de los 4 renglones de pertinencia.** Quedan en «◄ DEFINIR»,
  porque si es MIXTA o MÉDICA lo decide el médico auditor (regla del motor):
  - ítems 121 y 122, de la HUS459172, CL0801 ($80.100 cada uno);
  - ítem 177, de la HUS476951, CL0101 ($33.323.000; el hospital acepta
    $19.721.000);
  - ítem 399, de la HUS481640, CL0101 ($3.451.000).
- **La fecha de la factura va en blanco.** Ni el acta ni el reporte la traen.
- **Centro de costo y cuenta contable: N/A.** El motor los saca del DGH del PC.
- **Abogado asignado: en blanco.** El reporte no lo trae.
- **La fecha de reporte de la glosa.** El acta firmada la traía en blanco, y el
  modelo de SINAC no tiene esa casilla.

**Dónde quedó lo que se usó.** El armador
(`acta_excel_sinac.py`) y la entrega viven en el chat, en la carpeta de trabajo
de la sesión. No se subieron al repositorio, porque llevan datos reales de un
solo acta.

#### PENDIENTE

- Que Yesid, o el médico auditor, diga MIXTA o MÉDICA en los 4 renglones de
  pertinencia.
- La fecha de la factura de las 14: sale del DGH del PC.
- Corregir en el motor el formato de «CANTIDAD FACTURAS»: el arreglo va en la
  plantilla o en `escribir_en_modelo`, con su prueba, para que ninguna acta
  vuelva a decir «$ 14».

#### LO QUE SIGUE

- Con la respuesta de los 4 renglones, volver a armar el acta y entregarla
  completa.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: MC-25.
- `.claude/skills/oficios-sinac/SKILL.md`: dice que el acta de conciliación de
  glosas no va en Word, sino en el Excel de actas de SINAC.
- Sin cambios de código.
