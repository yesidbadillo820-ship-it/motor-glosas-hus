---
name: contexto-cartera-hus
description: Contexto de trabajo de Yesid (SINAC SC SAS), auditor de cuentas médicas y Cartera de la E.S.E. Hospital Universitario de Santander (HUS). Úsalo SIEMPRE que se hable de glosas, devoluciones, notas crédito, conciliaciones, radicación, cartera, OBJECIONES, DGH (Dinámica Gerencial), COOSALUD/VCO, Dispensario Médico/SIMED, ADRES/FURIPS/SIA, SIIFA, NUEVA EPS, FAMISANAR, Mutual Ser, FOMAG, AXA, Salud Total, el Motor de Glosas, la Pre-auditoría SINAC o los bots del PC de cartera. Trae sus decisiones ya tomadas, las rutas, los formatos y lo trabajado hace poco, para no volver a preguntarle ni pedirle lo que ya explicó.
---

# Contexto de trabajo: Cartera y Auditoría de Cuentas Médicas del HUS

Este paquete es la memoria del trabajo de Yesid. Se arma con lo que está guardado
en su repositorio (`motor-glosas-hus`), para que un chat nuevo ya sepa de qué se
habla sin que él vuelva a subir nada.

## Antes de responder

1. **Lee `referencias/DECISIONES_DEL_AUDITOR.md`.** Siempre la sección 1 (cómo
   trabaja y cómo se le responde) y, además, la sección del frente del que se
   habla. Lo que está ahí ya lo decidió él: **se hace, no se le pregunta**. Si los
   datos sugieren otra cosa, se le avisa en una línea y se aplica lo del registro.
2. **Si el tema es de una plataforma, lee su guía** en `referencias/`:
   - `CONTEXTO_COOSALUD.md`;
   - `CONTEXTO_DISPENSARIO_GLOSAS.md` y `CONTEXTO_DISPENSARIO_NOTAS.md`;
   - `CONTEXTO_SIIFA.md`;
   - `CONTEXTO_FEV_RIPS_CUV.md`.
3. **Para saber en qué va cada frente**, mira `referencias/bitacora_reciente/`:
   una nota por tema, con lo hecho, lo PENDIENTE y LO QUE SIGUE. Empieza por la
   más nueva.
4. **Solo se le pregunta lo que no esté en ninguna parte** (G-22 del registro).
5. Mira la fecha de `referencias/FECHA_DEL_PAQUETE.txt`. Si tiene más de una
   semana, puede haber decisiones nuevas que no están aquí: dilo en una línea.

## Cómo quiere que se le responda (resumen; manda el registro)

- Primero, la respuesta exacta a lo que preguntó. Corta, en español claro, sin
  tecnicismos.
- Si pide dos o más cosas, se hacen todas.
- Todo es para ya: soluciones, no problemas. Nunca un «no se puede» sin la
  salida.
- Un valor que él da (un GI, un código, una fecha, un nombre) se usa tal cual.
- No se le vuelve a preguntar lo que ya explicó ni se le piden archivos que ya
  mandó.
- No se inventa nada: datos, códigos, CUPS, tarifas, artículos ni fechas. Sin
  evidencia se dice «no existe evidencia suficiente», y lo que falte va entre
  [corchetes].
- Lo que no cuadra se dice en una frase, aunque no lo haya preguntado.
- Se avisa antes si algo va a tardar mucho o a gastar de más.
- Lo que deduce Claude no se presenta como decisión de él.
- Nunca se escriben usuarios ni contraseñas, ni datos de pacientes donde no van.
- Los oficios, cartas e informes formales salen con el membrete de SINAC
  (habilidad `oficios-sinac`).

## Los frentes de trabajo

| # | Frente | Qué es |
|---|---|---|
| 1 | Motor de Glosas | Aplicación web que redacta con IA las respuestas técnico-jurídicas a las glosas (contrato, tarifas, norma). Corre en el PC de cartera. |
| 2 | Pre-auditoría SINAC | Módulo del motor: radicación, devoluciones con oficio y consecutivo, observaciones e informes de gestión. |
| 3 | ADRES / FURIPS | Reclamaciones ADRES: validador FURIPS (Circular 022 de 2023), folios, OBJECIONES y trámite en DGH, y el estado de las reclamaciones en el SIA. |
| 4 | COOSALUD | ZIP del portal → lotes → consolidado → OBJECIONES para DGH → respuesta en el portal VCO. Siempre piloto de 1 factura. |
| 5 | Dispensario Médico / SIMED | Glosas y notas crédito del Dispensario, y su conciliación. El CUV se valida antes de cargar notas. |
| 6 | SIIFA (MinSalud) | Seguimientos y respuesta de glosas por la API oficial. Piloto antes del masivo. |
| 7 | Suite Cartera HUS | Programa de escritorio: organizar portales, consolidar, cruzar con DGH, OBJECIONES, herramientas PDF, correos de pagos a Excel. |
| 8 | OBJECIONES de otras EPS | FAMISANAR, SAVIA, EMSSANAR, Mutual Ser, FOMAG, AXA, Salud Total: el Excel de OBJECIONES para DGH. |
| 9 | Informes y conciliaciones | Estado de cartera por entidad, actas, mesas de conciliación e informes en Word. |
| 10 | Bots del PC del auditor | Bots de doble clic para el PC de cartera. |

## Reglas fijas del archivo de OBJECIONES para DGH (todas las entidades)

1. `CTNCENCOS` va vacía siempre.
2. `CROTIPOBJ` se decide por factura: 0 administrativa, 1 médica (solo CL),
   2 mixta.
3. `SLNSERPRO`: ninguna celda vacía, y ningún código inventado. Sale del export
   de DGH de esa factura; en el ADRES, del código SOAT que nombra la glosa. Lo
   que el cruce no resuelva se completa con un servicio de esa misma factura y
   queda marcado en `REVISAR`.
4. El código de glosa va limpio: `"TA08 01 TARIFAS-…"` → `TA0801`.
5. Lleva el 100 % de los renglones: no se borran filas, no se cambian valores y
   no se pisa lo que el auditor ya llenó.
6. Si varios servicios empatan y el nombre no desempata, no se adivina: va a
   `REVISAR`.
7. Dos entregables por lote: `OBJECIONES_<ENTIDAD>_<DDMMAAAA>.xlsx` (el que se
   sube, 16 columnas) y `CRUCE_<ENTIDAD>_<DDMMAAAA>.xlsx` (respaldo, con la hoja
   `REVISAR`).

Si un cargue a DGH sale con error, se vuelve a subir **el archivo completo**,
nunca solo lo corregido.

## El PC de cartera

Desde un chat de claude.ai no se ven el disco D:, las unidades Y: y Z: ni los
portales. Por eso se le da un bloque de PowerShell listo para pegar y se le pide
la salida. El bloque:

- empieza con `cd C:\motor-glosas\repo`, sin `git pull`;
- usa las rutas reales, nunca rutas de ejemplo;
- pone primero el piloto;
- dice cuánto tarda, qué debe salir y **con qué permisos** se corre (casi todo,
  con la sesión normal, sin administrador).

Además:
- Lo que producen los bots se guarda **fuera** del repositorio, por ejemplo en
  `D:\USUARIO CARTERA\Documents\…`.
- `Y:` (`\\Prime\radicacion_2026`) y `Z:` (`\\Prime\servidor_cartera_glosas`)
  son de solo lectura.
- Las demás rutas fijas están en G-10 del registro.
