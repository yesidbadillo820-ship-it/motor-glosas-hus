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
- deja por fuera uno de cada cuatro CUPS: 735 de 3.696 en COOSALUD y 737 en
  PPL. Son los que el archivo trae con más de un precio. En COOSALUD, 359 porque
  la hoja SOAT y la de INSTITUCIONALES no dicen lo mismo, 320 por tener varios
  homólogos SOAT, cada uno con su precio, y 59 por varios códigos propios;
- de «RESOLUCIONES CONSOLIDADAS HUS» solo lee las hojas de 2018 a 2021. Las de
  2022 a 2025 llaman la columna del valor «VALOR RESOLUCIÓN», y se pierden 1.249
  renglones, 795 de ellos de 2025.

Cuál precio rige es plata del hospital: va como P-211, con lo que propone
Claude. No se cambió código.

**Comando para el PC (MUTUAL).** PowerShell, sesión normal, sin administrador.
Solo lee la base y el disco D:.

```
cd C:\motor-glosas\repo
@'
import glob, os, re, sqlite3
from app.core.config import get_settings
url = get_settings().database_url
if not url.startswith("sqlite"):
    raise SystemExit("La base no es SQLite: este comando no sirve. Mande este renglon al chat.")
c = sqlite3.connect("file:" + url.replace("sqlite:///", "", 1).replace("\\", "/") + "?mode=ro", uri=True)
NUMS = ["554729", "555612", "569939", "572027", "572544", "572525", "562049", "513550"]
CLAVES = re.compile(r"envi|error|confirm|nota de ajuste|bloque|habilit|cierre|vencid", re.I)
def q(sql, *a):
    try:
        return c.execute(sql, a).fetchall()
    except Exception as e:
        return "NO SE PUDO: %s" % e
print("1. ENVIOS QUE EL MOTOR TIENE ANOTADOS (factura | estado | enviada | foto en el motor | sin nota de ajuste | autorizada | explicacion):")
for n in NUMS:
    r = q("select factura, estado, enviada_en, evidencia_archivo, sin_nota_de_ajuste, autorizado_en, explicacion from envios_factura where factura like ?", "%" + n)
    if isinstance(r, str) or not r:
        print("   HUS..." + n, "|", r or "sin registro de envio en el motor")
        continue
    for f, est, env, evi, sinnota, aut, exp in r:
        print("  ", f, "|", est, "|", (env or "-")[:16], "|", "si" if evi else "no", "|", "si" if sinnota else "no", "|", "si" if aut else "no", "|", re.sub(r"\s+", " ", exp or "")[:90])
print("2. CORRIDAS DEL ROBOT DE MUTUAL (trabajo | estado | pedido | termino | facturas | error):")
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
print("3. GLOSAS EN EL MOTOR (factura | glosas | estados | valor objetado):")
for n in NUMS:
    r = q("select count(*), group_concat(distinct estado), coalesce(sum(valor_objetado),0) from historial where factura like ?", "%" + n)
    if isinstance(r, str):
        print("   HUS..." + n, "|", r)
    else:
        k, est, val = r[0]
        print("   HUS..." + n, "|", k, "|", est or "-", "|", int(val or 0))
print("4. FOTOS Y PDF DEL ROBOT EN EL DISCO (factura | archivos):")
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
    print("   HUS..." + n, "|", "; ".join(vistos) if vistos else "ninguno", "| y %d mas" % (len(suyos) - 6) if len(suyos) > 6 else "")
c.close()
'@ | .\venv\Scripts\python.exe -
```

#### PENDIENTE

- Que Yesid corra el comando de MUTUAL y pegue la salida.
- P-211: los precios repetidos y las resoluciones de 2022 a 2025 (con P-120).
- Siguen las de antes: P-210, P-208, P-209, PN-37 y PN-38; P-201, P-203, P-204 y
  P-207.

#### LO QUE SIGUE

- Con la respuesta de P-211: que el lector busque el precio por el código
  facturado (homólogo o propio) y lea las hojas de 2022 a 2025. Después, la
  pieza 3: el tarifario confirmado entra solo y la pantalla avisa en qué difiere
  de lo cargado a mano.
- Con la salida del comando de MUTUAL: cerrar el estado de cada factura.

#### CHANGELOG

- `app/services/recepcion_service.py`: `_procesar_filas_hoja` y
  `_procesar_filas_conceptos` reciben `primera_fila` (la que sigue al
  encabezado) y cuentan desde ahí.
- Prueba nueva: `tests/test_services/test_recepcion_dice_la_fila_real.py` (8; 6
  fallan con el código de antes).
- Registro: P-211.
