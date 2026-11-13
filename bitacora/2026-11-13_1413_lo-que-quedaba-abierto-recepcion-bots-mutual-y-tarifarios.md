### Lo que quedaba abierto: recepción, bots, MUTUAL y tarifarios (13-11)

**Lo que pidió Yesid el 13-11-2026 (1:59 p. m.):** «empieza con todo», sobre la
lista de lo que seguía abierto en este chat.

**Dos correcciones a lo que se le dijo esa misma tarde.**
- «Siete arreglos pequeños del inventario del 24-10… nunca los empecé»: no era
  cierto. Entraron el mismo 24-10, entre las 5:09 y las 5:30 p. m. (f81d6e47,
  caf4f67b, a732cbe6, 27e03dca, 313fdeee, 6da6740d, 621ca24a, 966087fc,
  f80a23f5), y están en la principal. La tarea quedó abierta por error en la
  lista del chat.
- «Me faltan las 4 muestras de Excel»: tampoco. Yesid las subió el 27-10
  (`MUESTRAS_27_10.zip`, 5 de los 6 archivos; «TARIFAS INSTITUCIONALES RES
  283.xlsx» no apareció). Lo que no se hizo fue el trabajo con ellas.

**1. Recepción: los avisos dicen la fila del Excel.** Lo dejó la nota del 24-10
como «visto de paso». El export del DGH trae un título encima de los
encabezados. La importación lo salta, pero contaba como si los datos empezaran
en la fila 2: la primera glosa, que está en la fila 3, salía como «fila 2», y
con más filas de título el error crecía. Ahora la cuenta empieza en la fila que
sigue al encabezado, en la hoja de recepción y en la de conceptos. Vale para
todo lo que nombra una fila:
- el aviso del valor en $0 o negativo;
- las fechas malas;
- las filas sin factura;
- las repetidas;
- los conceptos sin glosa.

Sin título arriba, la primera glosa sigue siendo la fila 2. La pantalla muestra
el número tal como llega.

**2. Los bots de `tools/` que corren dentro del motor.** También del 24-10:
«otros bots todavía terminan con SystemExit». Se revisaron los ocho sitios:
- Automatizaciones;
- Objeciones DGH;
- Glosas ADRES;
- los lotes de COOSALUD y SIMED;
- la caja de PDF;
- la factura de la Bandeja;
- el validador RIPS;
- el de FURIPS.

Ninguno deja salir un SystemExit que pueda pasar de verdad. Los que hay están
atrapados (Objeciones DGH, Glosas ADRES, Automatizaciones) o solo saltan si
faltara openpyxl, que el motor trae siempre. No se cambió código.

**3. MUTUAL SER: un comando que dice qué sabe el motor de cada factura.** De
cinco facturas no hay noticia en la bitácora desde el 06-11: 569939, 572027,
572525, 513550 y 562049. El comando (abajo) solo lee. Revisa las seis del
GI-33-5679 (554729, 555612, 569939, 572027, 572544 y 572525) más la 562049 y la
513550, y de cada una dice:
- el envío que el motor tiene anotado: estado, fecha, si hay foto en el motor,
  si fue sin nota de ajuste y si estaba autorizado;
- cada corrida del robot de MUTUAL desde el 04-11, y lo que dijo de la factura;
- cuántas glosas tiene en el motor y en qué estado;
- las fotos y los PDF del robot que hay en el disco D:.

Se probó aquí con una base armada. No muestra correos ni nombres.

**4. Tarifarios del share (pieza 3 de MG-13).** Las muestras se pasaron por el
lector que ya tiene el motor, el de «Tarifas contratadas». Lee los cuatro Excel
sin errores de formato, pero:
- deja por fuera uno de cada cinco CUPS: 735 de 3.699 en COOSALUD y 737 de
  3.725 en PPL. Son los que el archivo trae con más de un precio. En COOSALUD,
  359 porque la hoja SOAT y la de INSTITUCIONALES no dicen lo mismo, 317 por
  varios precios dentro de la hoja SOAT (a veces con el mismo homólogo: el
  083809 sale dos veces con el SOAT 2265, por $2.935.879 y por $1.356.865) y 59
  por varios precios dentro de INSTITUCIONALES;
- de «RESOLUCIONES CONSOLIDADAS HUS» solo lee las hojas de 2018 a 2021. Las de
  2022 a 2025 llaman la columna del valor «VALOR RESOLUCIÓN», y se pierden 1.249
  renglones, 795 de ellos de 2025.

Para decidir, con los mismos archivos:
- en 341 de los 359 CUPS con un precio en cada hoja, el institucional es menor que
  el SOAT; en 3 es mayor, y en 15 hay de los dos;
- solo 10 de esos precios institucionales están en «RESOLUCIONES CONSOLIDADAS
  HUS», 9 de ellos con la resolución más nueva del CUPS;
- 102 CUPS salen en resoluciones de años distintos con precios distintos.

Cuál precio rige es plata del hospital: va como P-211, con lo que propone
Claude.

*Corregido el mismo 13-11.* La primera versión de esta nota y del registro decía
«uno de cada cuatro», 320 homólogos y un ejemplo mal armado: el 010901 con dos
precios. El conteo aparte le quitaba las letras al código, y así el «109A01»
quedó sumado al 10901. Las cifras de arriba salen del lector del motor.

**5. Lo que Yesid escogió (PN-39).** Contestó con un clic las cuatro preguntas:
- **P-211, tarifarios: «El institucional del HUS».** El lector de tarifas carga
  el precio de INSTITUCIONALES cuando la hoja SOAT dice otro, y lo avisa. Con
  los archivos reales entran 358 CUPS más en COOSALUD (de 2.964 a 3.322) y 358 en
  PPL (de 2.988 a 3.346). Siguen por fuera 377 y 379: los de varios precios en
  una misma hoja y el único con dos precios institucionales (el 901221). Una
  prueba vieja del 24-08 exigía la regla de antes y se pasó a la nueva.
- **P-210, el PDF de un escrito NO LISTO: «Dejarlo así».** No se cambió nada.
- **P-209, Salud Total: «Corto y sin esa frase».** El texto de extemporaneidad
  pierde «CONFORME AL MARCO CONTRACTUAL VIGENTE,», «(CRITERIO INSTITUCIONAL
  HUS)» y los plazos entre paréntesis, sin agregarle nada. Mide 445 letras con
  9.999 días, así que ya no se corta y la petición llega entera. En el archivo
  sale «SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO…» y no «SE EXIGE…»: es la
  regla de tono que el motor ya aplica a todos los escritos.
- **P-208, la clave de la IA: «Mostrar una huella».** «Diagnóstico» (la tarjeta
  «Motor», el aviso de clave distinta a la del archivo y la prueba de
  proveedores) y el aviso que ve el gestor cuando la clave falla muestran una
  huella de 12 caracteres que no sale de la clave. Dos claves iguales dan la
  misma huella. `PRIMARY_AI` («groq», «anthropic») no es una clave y se sigue
  viendo tal cual.

**Comando para el PC: todo lo que solo lee, en uno.** PowerShell, sesión normal,
sin administrador. Junta los cuatro comandos de solo lectura del 13-11:
- A: los recuadros «LO DECIDE EL AUDITOR» (nota de las 11:56);
- B: el servicio mal leído. Solo sirve con la versión del #1157 en el PC, y si no
  la tiene lo dice;
- C: MUTUAL SER, el nuevo;
- D: la pre-auditoría antes de facturar (nota de las 10:48).

Cada parte se protege sola: si una falla, las demás siguen. Solo lee la base y el
disco D:. Se probó aquí con una base armada.

```
cd C:\motor-glosas\repo
@'
import glob, inspect, os, re, sqlite3
from collections import Counter
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
c = sqlite3.connect("file:" + url.replace("sqlite:///", "", 1).replace("\\", "/") + "?mode=ro", uri=True)
def q(sql, *a):
    try:
        return c.execute(sql, a).fetchall()
    except Exception as e:
        return "NO SE PUDO: %s" % e
print("===== A. RECUADROS LO DECIDE EL AUDITOR EN LAS GLOSAS GUARDADAS =====")
FAMILIA = {"A1. diferencia de cantidades": "DIFERENCIA DE CANTIDADES SE", "A2. supera la tarifa de referencia": "SUPERA LA TARIFA DE REFERENCIA", "A3. la tarifa depende de la fecha del servicio": "DEPENDE DE LA FECHA DEL SERVICIO", "A4. ARL, no se relaciona con": "NO SE RELACIONA CON"}
ALGUNO = " or ".join("dictamen like '%" + t + "%'" for t in FAMILIA.values())
for nombre, t in FAMILIA.items():
    print(nombre + " (mes, glosas, con radicado):", q("select substr(creado_en,1,7), count(*), sum(radicado_en is not null) from historial where dictamen like '%LO DECIDE EL AUDITOR%' and dictamen like ? group by 1 order by 1", "%" + t + "%"))
print("A5. glosas con alguno | con radicado | valor objetado:", q("select count(*), sum(radicado_en is not null), round(sum(valor_objetado)) from historial where dictamen like '%LO DECIDE EL AUDITOR%' and (" + ALGUNO + ")"))
print("A6. de esas, por estado:", q("select estado, count(*) from historial where dictamen like '%LO DECIDE EL AUDITOR%' and (" + ALGUNO + ") group by 1 order by 2 desc"))
print("===== B. SERVICIO LEIDO DEL RENGLON DE SU CUPS (version del #1157) =====")
try:
    from app.utils.parsers_glosa import _extraer_cups_servicio
    if "_renglon_del_cups" not in inspect.getsource(_extraer_cups_servicio):
        print("B0. el PC todavia NO tiene la version del #1157: esta parte no sirve aun")
    else:
        filas = q("select servicio_descripcion, texto_glosa_original from historial where coalesce(texto_glosa_original,'') <> ''")
        cuenta, ejemplos = Counter(), []
        for guardado, texto in (filas if isinstance(filas, list) else []):
            _cups, nuevo = _extraer_cups_servicio(texto, "")
            guardado = (guardado or "").strip()
            if not nuevo or nuevo == guardado:
                cuenta["igual o sin renglon"] += 1
            elif not guardado:
                cuenta["guardado vacio, el renglon dice el servicio"] += 1
            else:
                cuenta["guardado distinto al del renglon"] += 1
                if len(ejemplos) < 3:
                    ejemplos.append((guardado[:50], nuevo[:50]))
        print("B1. glosas con texto revisadas:", len(filas) if isinstance(filas, list) else filas)
        print("B2. como quedan:", dict(cuenta))
        print("B3. ejemplos (guardado -> el renglon dice):", ejemplos)
except Exception as e:
    print("B. NO SE PUDO:", e)
print("===== C. MUTUAL SER, FACTURA POR FACTURA =====")
NUMS = ["554729", "555612", "569939", "572027", "572544", "572525", "562049", "513550"]
CLAVES = re.compile(r"envi|error|confirm|nota de ajuste|bloque|habilit|cierre|vencid", re.I)
print("C1. envios anotados en el motor (factura | estado | enviada | foto en el motor | sin nota de ajuste | autorizada | explicacion):")
for n in NUMS:
    r = q("select factura, estado, enviada_en, evidencia_archivo, sin_nota_de_ajuste, autorizado_en, explicacion from envios_factura where factura like ?", "%" + n)
    if isinstance(r, str) or not r:
        print("   HUS..." + n, "|", r or "sin registro de envio en el motor")
        continue
    for f, est, env, evi, sinnota, aut, exp in r:
        print("  ", f, "|", est, "|", (env or "-")[:16], "|", "si" if evi else "no", "|", "si" if sinnota else "no", "|", "si" if aut else "no", "|", re.sub(r"\s+", " ", exp or "")[:90])
print("C2. corridas del robot de MUTUAL desde el 04-11 (trabajo | estado | pedido | termino | facturas | error):")
r = q("select id, estado, creado_en, terminado_en, parametros, error, registro from trabajos_bot where lower(bot_id) like '%mutual%' and creado_en >= '2026-11-04' order by id")
if isinstance(r, str):
    print("  ", r)
else:
    for tid, est, cre, ter, par, err, reg in r:
        fs = sorted({m for m in re.findall(r"(?:HUS0*)?(\d{6})", par or "") if m in NUMS})
        print("   #%s | %s | %s | %s | %s | %s" % (tid, est, (cre or "")[:16], (ter or "-")[:16], ",".join(fs) or "todas/otras", re.sub(r"\s+", " ", err or "")[:80]))
        for linea in (reg or "").splitlines():
            if any(x in linea for x in NUMS) and CLAVES.search(linea):
                print("        dijo:", re.sub(r"\s+", " ", linea).strip()[:150])
print("C3. glosas en el motor (factura | glosas | estados | valor objetado):")
for n in NUMS:
    r = q("select count(*), group_concat(distinct estado), coalesce(sum(valor_objetado),0) from historial where factura like ?", "%" + n)
    print("   HUS..." + n, "|", r if isinstance(r, str) else "%s | %s | %s" % (r[0][0], r[0][1] or "-", int(r[0][2] or 0)))
print("C4. fotos y PDF del robot en el disco (factura | archivos):")
raices = glob.glob(r"D:\USUARIO CARTERA\Documents\MUTUAL SER*") + [r"D:\USUARIO CARTERA\Documents\EVIDENCIA_MUTUALSER", r"C:\motor-glosas\repo\EVIDENCIA_MUTUALSER", r"C:\motor-glosas\EVIDENCIA_MUTUALSER"]
archivos = []
for raiz in raices:
    if os.path.isdir(raiz):
        for base, _, nombres in os.walk(raiz):
            archivos += [os.path.join(base, x) for x in nombres]
print("   carpetas revisadas:", len([x for x in raices if os.path.isdir(x)]), "| archivos en ellas:", len(archivos))
for n in NUMS:
    suyos = sorted(a for a in archivos if n in os.path.basename(a))
    vistos = ["%s (%s)" % (os.path.basename(a), os.path.basename(os.path.dirname(os.path.dirname(a))) or "-") for a in suyos[:6]]
    print("   HUS..." + n, "|", "; ".join(vistos) if vistos else "ninguno", ("| y %d mas" % (len(suyos) - 6)) if len(suyos) > 6 else "")
print("===== D. PRE-AUDITORIA ANTES DE FACTURAR =====")
print("D1. evaluaciones en total | del sistema del hospital | a mano:", q("select count(*), sum(case when coalesce(actor,'') not like '%@%' then 1 else 0 end), sum(case when actor like '%@%' then 1 else 0 end) from pre_auditoria_eventos"))
print("D2. por resultado (resultado, cuantas):", q("select estado, count(*) from pre_auditoria_eventos group by 1 order by 2 desc"))
print("D3. la primera y la ultima fecha:", q("select min(creado_en), max(creado_en) from pre_auditoria_eventos"))
print("D4. con cruce clinico de IA | sin el:", q("select sum(case when coalesce(modelo_utilizado,'') <> '' then 1 else 0 end), sum(case when coalesce(modelo_utilizado,'') = '' then 1 else 0 end) from pre_auditoria_eventos"))
print("D5. veces que se abrio cada pantalla, por rol:", q("select pantalla, rol, sum(veces) from uso_pantallas where pantalla in ('pre-auditoria','salud-total','diagnostico') group by 1,2 order by 1,2"))
c.close()
print("===== FIN =====")
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- Que Yesid corra el comando único (A a D) y pegue la salida.
- P-211.2: si rige siempre la resolución más nueva (102 CUPS con precios
  distintos en años distintos); y qué hacer con los repetidos que quedan.
- P-210.2 (los papeles que ya salieron con los recuadros) y P-208.2 (los
  modelos de IA en «Informes»).
- Confirmar PN-37 y PN-38; siguen P-201, P-203, P-204 y P-207.
- MUTUAL: la 513550 (REPS o aceptar) y el renglón FA1305 de la 562049.

#### LO QUE SIGUE

- Con la respuesta de P-211.2: que el lector lea las hojas de 2022 a 2025 de las
  resoluciones. Después, la pieza 3: el tarifario confirmado entra solo y la
  pantalla avisa en qué difiere de lo cargado a mano.
- Con la salida del comando de MUTUAL: cerrar el estado de cada factura.

#### CHANGELOG

- `app/services/recepcion_service.py`: `_procesar_filas_hoja` y
  `_procesar_filas_conceptos` reciben `primera_fila` (la que sigue al
  encabezado) y cuentan desde ahí.
- Prueba nueva: `tests/test_services/test_recepcion_dice_la_fila_real.py` (8; 6
  fallan con el código de antes).
- Registro: P-211 (corregida el mismo día) y PN-39; la respuesta anotada en
  P-208, P-209, P-210 y P-211.
- P-211: `tarifas_excel_parser._el_institucional` y `_resolver_repetidos(...,
  hoja_de=...)`; `parsear_excel_tarifas` anota de qué hoja sale cada fila.
- P-209: `salud_total_service.OBS_EXTEMPORANEA`, el texto corto; las entradas TA
  y FA de `OBS_TA_POR_TIPO` son el mismo texto.
- P-208: `motor_proceso.huella_corta` y `_para_mostrar` (en vez de `prefijo`);
  `gobierno_ia` y `GlosaService.pref_clave` usan `huella_de_clave`;
  `static/index.html` dice «huella de la clave».
- Pruebas nuevas: `tests/test_services/test_tarifas_rige_el_institucional.py`
  (5) y `tests/test_api/test_la_clave_de_la_ia_se_ve_como_huella.py` (5).
  Ajustadas a las decisiones: `test_motor_duplicado.py`,
  `test_salud_total_despues_de_la_prueba.py` y
  `test_tarifas_positiva_no_se_leen_infladas.py`.
- La batería completa: VERDE, con 28.953 pruebas y las 297 del juego dorado, en 12
  minutos y 54 segundos (la máquina tenía 4 núcleos).
