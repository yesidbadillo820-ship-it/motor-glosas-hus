### investigador de vinculos, en la linea de maltego (17-12)

Frente nuevo: una herramienta de investigación con información pública, como Maltego. No es
del Motor de Glosas ni de una auditoría puntual. Lo trabajó el chat de los GI de Yesid
(`claude/invoice-audit-bot-qa2koy`). Viene de
`2026-12-17_1437_auditoria-guane-comparta-mapa-de-vinculos-propio-como-malteg.md`.

**Lo que pidió Yesid (17-12-2026), con sus palabras:**
- Primero recibió el mapa de vínculos del caso Comparta. Luego escribió: «pero hacerlo para el
  mismo proposito que tiene maltego».
- Enseguida: «pero que siga la misma linea de maltego no se enfoque en salud».

**Lo que se hizo: `INVESTIGADOR_DE_VINCULOS.py`.** Es la versión 2026-12-17.1, y su huella
SHA-256 empieza por `19f9c40062b3`. Se entregó por el chat y no está en el repositorio.
- Es un solo archivo de Python sin dependencias nuevas. Sirve una página solo en el propio
  equipo (127.0.0.1) y abre el navegador. La librería del mapa va adentro (vis-network 9.1.9,
  licencia Apache 2.0 o MIT).
- Funciona como Maltego:
  - se agregan puntos de 13 tipos: organización, persona, alias, dominio, IP, red, sistema
    autónomo, página web, correo, teléfono, ubicación, frase y documento;
  - con un clic se corren consultas («transformaciones») que traen puntos nuevos unidos al de
    partida;
  - los puntos se pueden unir a mano;
  - la investigación se guarda y se vuelve a abrir, se exporta a Excel (puntos, vínculos y
    consultas) y se saca la imagen del mapa.
- Hay 22 consultas, con fuentes públicas y sin clave:
  - DNS (dns.google): IP, alias, MX, NS, SPF y DMARC;
  - registro del dominio por RDAP (rdap.org), y por WHOIS cuando el dominio no tiene RDAP,
    como los .co;
  - subdominios en certificados (crt.sh);
  - lo que dice la página (correos, teléfonos, enlaces, redes sociales y redirección);
  - IP: DNS inverso, dueño de la red (RDAP) y sistema autónomo (Team Cymru, por DNS);
  - nombre y dueño de un AS;
  - organizaciones colombianas: dígito de verificación del NIT, RUES, SECOP II (proveedor,
    contratos como proveedor y como entidad) y REPS. Todo esto en datos.gov.co.
- Lo que cuida, a propósito:
  - **No rastrea personas.** No busca perfiles en redes, dueños de teléfonos ni datos
    personales. Una persona se agrega a mano.
  - De la persona, lo único automático es su papel público de representante legal en el
    SECOP II. Del SECOP no trae documentos, correos ni teléfonos de personas naturales, ni
    cuentas bancarias. Las personas naturales contratistas de una entidad solo se cuentan.
  - **Nada sale a internet sin un clic.** Cada botón dice qué dato manda y a qué fuente. Cada
    consulta queda en el registro de la página y en `REGISTRO_DE_CONSULTAS.jsonl`.
  - **No consulta la red interna.** Rechaza nombres sin punto, `.local` e IP privadas, y
    revisa a qué IP apunta un dominio antes de leer su página.
  - **Solo atiende al propio equipo.** Pide una clave interna en cada llamada y revisa la
    cabecera Host, para que otra página no lo use.
  - No es para datos de pacientes (GC-03, Ley 1581 de 2012).
- Con `--simulado` corre en modo de prueba: no sale a internet y lo que trae es inventado.

**Cómo se probó:**
- **Con las fuentes de verdad**, desde el contenedor, con datos públicos neutros:
  wikipedia.org, example.com, python.org, 8.8.8.8, AS15169, el NIT de Ecopetrol, el del
  Ministerio del Deporte y el de una ESE pública.
  - Respondieron las 22 consultas, menos el WHOIS.
  - En la prueba salieron tres arreglos:
    - crt.sh dio 502 una vez, y ahora reintenta;
    - la búsqueda «ECOPETROL» traía primero otras empresas, y ahora va primero el nombre
      exacto;
    - una frase de los contratos quedaba torcida.
- **36 pruebas sin internet:**
  - NIT y dígito de verificación (DIAN, Ecopetrol, Bancolombia e ICBF);
  - bloqueos de la red interna;
  - WHOIS con respuestas armadas, incluido el titular «REDACTED», que no se toma;
  - privacidad del SECOP;
  - lectura de una página;
  - el servidor: clave, cabecera Host y no salirse de la carpeta;
  - guardar, abrir, exportar y el registro.
- **Cinco daños a propósito** (seguridad y privacidad): las pruebas notaron los cinco.
- **En Chromium**, con consultas de verdad, en modo claro y oscuro: agregar, consultar, unir a
  mano, guardar, empezar de nuevo, abrir y exportar. No hubo errores de la página, y el
  navegador no le pidió nada a internet por su cuenta. También se probó el modo de prueba.
- **No probado:**
  - el WHOIS (puerto 43), porque el contenedor no lo deja salir;
  - correrlo en Windows;
  - la salida a internet del PC del hospital (si usa un proxy con clave, las consultas lo
    dirán).

**Lo que se le explicó de Maltego** está en la nota de las 14:37.

#### PENDIENTE

- **Yesid** (PowerShell, sesión normal, sin administrador): guardar el programa en
  Descargas y correrlo. Abre el navegador; la ventana negra queda abierta mientras se usa.

  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe -I "D:\USUARIO CARTERA\Downloads\INVESTIGADOR_DE_VINCULOS.py"
  ```

  Guarda en `D:\USUARIO CARTERA\Documents\INVESTIGACIONES_DE_VINCULOS`.

#### LO QUE SIGUE

- Con lo que diga Yesid al usarlo:
  - si alguna fuente no responde desde el PC (proxy, puerto 43), arreglarlo;
  - qué consultas le faltan.
- Si va a quedar para el área, pasarlo a un repositorio con sus pruebas. No es del Motor de
  Glosas; dónde vive lo decide Yesid.

#### CHANGELOG

- Fuera del repositorio: `INVESTIGADOR_DE_VINCULOS.py` (versión 2026-12-17.1), entregado por el
  chat, con sus 36 pruebas en el borrador del chat.
