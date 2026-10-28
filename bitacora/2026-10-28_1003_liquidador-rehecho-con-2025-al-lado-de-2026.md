### El Liquidador rehecho como la página de Arkangel, con 2025 al lado de 2026 (27 y 28-10)

**El pedido.** Yesid, 27-10-2026, al ver el Liquidador: «que cambios se hicieron que lo veo todo igual». Mostró la página «Calculadora de tarifas SOAT 2026» de Arkangel y escogió «Rehacer el Liquidador (Recomendado)» y «No, solo SOAT y propias (Recomendado)»: entra 2025 al lado de 2026, sacado de fuentes oficiales y sin ISS. Está anotado en DECISIONES, P-122.

**Lo que quedó en la pantalla.** Son las 11 secciones de Arkangel adaptadas al HUS:
- datos clave;
- la calculadora;
- 2025 al lado de 2026;
- liquidación por grupo quirúrgico;
- paso a paso;
- UVB y UVT;
- tarifas más consultadas;
- topes del SOAT;
- errores frecuentes;
- qué incluye y qué no;
- preguntas frecuentes y fuentes.

Debajo sigue la biblioteca de normas. Ninguna cifra sale de Arkangel: cada una trae su norma y su página. En el celular, la búsqueda, el grupo quirúrgico y las más consultadas salen en tarjetas.

**Las fuentes, verificadas contra el PDF oficial.**
- **2025:** Circular Externa 025 del 31-12-2024 de MinSalud, 1.509 códigos. UVB de $11.552 (Res. 3914 de 2024 de MinHacienda).
- **2026:** Circular 047 de 2025, la que subió Yesid. Es idéntica, byte por byte, a la de minsalud.gov.co. UVB de $12.110 (Res. 3488 de 2025).
- **Correcciones a la tabla 2026 del motor.** Ninguna UVB estaba mal, pero:
  - el 19547 estaba guardado como 119547;
  - faltaba el 37104;
  - 77 descripciones estaban mezcladas con el renglón vecino o con un título, y 32 tenían letras mal leídas.
- **UVT:** $49.799 en 2025 y $52.374 en 2026.
- **Topes del SOAT** (Decreto 2644 de 2022):
  - 701,68 UVT por víctima;
  - 263,13 UVT a cargo de la aseguradora para las categorías con tarifa diferencial, y hasta 701,68 UVT cobra la ADRES;
  - 8,77 UVT de transporte.
- **El cotejo con el manual de Consultorsalud** que subió Yesid (no oficial; se usó solo para cruzar):
  - los 1.659 grupos quirúrgicos coinciden con el manual y con el Decreto 2423;
  - ninguna UVB de 2025 parece mal leída;
  - las descripciones con errores de lectura que confirma la Circular 025 se corrigieron.

**Las decisiones de Yesid (27 y 28-10).** Todas están en DECISIONES, P-122 y P-123:
- **2025 vale lo impreso en la Circular 025**, con la cuenta UVB × $11.552 al lado. Son 416 códigos en que difieren $100.
- **El total de una cirugía de 2025** es la suma de lo impreso para cada componente.
- **Con porcentaje del contrato,** el % se aplica a cada línea y después se suma.
- **El «24,2» de las Circulares es el 21403** (uretrografía retrógrada).
- **El CUPS 877831 (ureterografía) no lleva la base 21403.** Solo el 877871 la conserva. Ya no lo manda a hacer «a mano» ni el dictamen, ni el cuadro de la tarifa, ni el Liquidador.

**Cambio en el dictamen.** Cuatro CUPS cambian frente a antes del 27-10, en los contratos «SOAT −X %»:
- ganan base SOAT el 906223 (19547), el 962301 (37104) y el 877871 (21403);
- el 877831 queda sin base.

Todo lo demás de 2026 da lo mismo: FAMISANAR sigue en $1.885.300 la apendicectomía y en $2.072.200 la cesárea, a −5 %.

**La vigencia del contrato se mide con el año del servicio** (MG-06):
- un contrato de 2026 consultado para 2025 sale «NO VIGENTE EN 2025»;
- uno que cubre parte del año sale con su aviso;
- uno con las fechas al revés sale «FECHAS AL REVÉS» y sin cifra.

**Revisiones en contra.** Hubo cuatro rondas, cada una con verificadores que intentaron tumbar los arreglos. La primera halló 29 defectos, casi todos de abrir el año 2025: la pactada «SOAT −5 %» de 2025 se calculaba con la tarifa de 2026, las propias se recalculaban con un salario aproximado, y la vigencia se medía con la fecha de hoy. Todos quedaron corregidos con su prueba. En la última ronda no apareció ninguna cifra mala.

#### PENDIENTE
- **Lo que propuso Claude y Yesid no ha confirmado:**
  - el sello del total de una cirugía de 2025 sale solo si algún componente difiere de su cuenta;
  - si la diferencia sale solo de redondear cada línea, va una nota neutra.
- **Seguir sin decidir:**
  - el SMDLV de 2025 (P-100);
  - qué manda en lo pactado (P-120);
  - el 21106 (P-121).
- **Visto y no arreglado:** en las filas pactadas, `porcentaje_aplicado` es el de la consulta y no el del contrato. Viene de antes y la pantalla no lo usa.

#### LO QUE SIGUE
- Fusionar el PR. Después, que Yesid lo mire en https://iaglosassinac.help con un servicio de 2025 y uno de 2026.

#### CHANGELOG
- **Servidor:**
  - `app/services/uvb.py` (UVB 2025 y fuentes);
  - `app/services/tarifas_oficiales.py`: tabla por año, `circular_soat_del_anio`, `tabla_soat_cargada`, `base_soat_de_un_cups` y `EQUIVALENCIAS_SOAT_DESCARTADAS`;
  - `app/services/formula_tarifa.py` (nuevo);
  - `app/services/liquidador_cirugias.py`: `liquidar_grupo`, el total de 2025 como suma de lo impreso y el sello;
  - `app/services/ficha_liquidador.py` (nuevo);
  - `app/models/liquidador.py` (nuevo);
  - `app/api/routers/tarifa_liquidador.py`: `/ficha`, `/grupo`, vigencia por año, fechas al revés y valor fijo por año.
- **Dictamen:** el 877831 lleva la razón como dato (`soat_descartado`) en `tarifa_lookup_service`, `parsers_glosa._generar_banner_tarifa_html`, `glosa_service._con_la_base_soat` y `generador/tarifas.aviso_de_la_cuenta_soat`.
- **Datos:**
  - `app/data/soat_uvb_2025.json.gz` (nuevo) y `app/data/soat_uvb_2026.json.gz` (corregido);
  - `tools/generar_soat_uvb_2025_json.py`, `tools/generar_soat_uvb_2026_json.py` y `tools/correcciones_circular_047_2025.json`.
- **Pantalla:** `static/index.html`, solo la sección del Liquidador.
- **Documento:** `docs/LIQUIDADOR_DE_TARIFAS.md`.
- **Pruebas** nuevas y ajustadas:
  - en `tests/test_api/`: la ficha, la vigencia del contrato y la pactada;
  - en `tests/test_services/`: la ficha, el grupo, las tablas 2025 y 2026 y la cuenta SOAT;
  - en `tests/test_frontend/`: el liquidador se ejecuta, la ficha y la pantalla de verdad.
