### MUTUAL SER: estado de cada factura y las tres nuevas (06-11)

Yesid, 06-11-2026: «vamos con mutual que es lo que me preocupa y hoy ya me
pasaron mas HUS0000572027 HUS0000572544 HUS0000572525». Antes había pedido
resolver de raíz por qué el robot no encuentra la HUS0000554729, sin cambiar
código hasta tener la evidencia, y aclarar el estado de la 554729, la 569939 y
la 513550. El GI de MUTUAL lo dio él: GI-33-5679-2026.

**Estado de cada factura al mediodía del 06-11.** Sale de las notas del 05-11
(`…0842_mutual-ser-3-facturas…` y `…1121_mutual-ser-robot…`) y del export de
SEGUIMIENTO que Yesid pegó el 05-11. El vencimiento son 15 días hábiles desde
la fecha de la objeción, con los festivos del motor
(`app/services/festivos_colombia.py`).

| Factura | Objeción DGH | Glosa | Vence | Respuesta | Portal Zona Ser |
|---|---|---|---|---|---|
| HUS0000555612 | 196362 | 35 conceptos, $3.691.302 (TA2901, TA0201) | 05-11 | Elaborada el 05-11 | Enviada el 05-11 (foto del aviso verde) |
| HUS0000554729 | 196361 | 67 conceptos, $7.883.928 (TA2901, TA0201) | 05-11, ya vencida | Elaborada el 05-11 | No enviada: el robot veía la página de error |
| HUS0000569939 | 196384 | 2 conceptos, $132.149 (TA2901, TA0201) | **06-11, hoy** | Elaborada el 05-11 | No enviada |
| HUS0000513550 | 196383 | Glosa total: 49 FA1305 «no se encuentra habilitado», $6.745.100 | **06-11, hoy** | No trabajada | — |
| HUS0000562049 | 196552 | 31 conceptos, $9.648.404 (TA0201, TA2901, FA1305) | 11-11 | No trabajada | — |
| HUS0000572027, HUS0000572544, HUS0000572525 | — | Sin datos todavía | — | — | — |

- **La 562049** venía en el export del 05-11, pero Yesid no la ha nombrado.
- **La 513550** objeta por «no habilitado» los 49 renglones de la factura:
  internación adultos de alta complejidad, consulta de urgencias, laboratorio
  (el 902210, por ejemplo), banco de sangre y también medicamentos (omeprazol,
  hierro sacarosa). El catálogo del motor describe la FA1305 de otro modo
  (`app/services/catalogo_glosas.py:187`, cobertura diferente), así que el
  texto se arma con lo que dice la glosa de MUTUAL.
  - Defenderla pide el soporte de la habilitación en el REPS de esos
    servicios. Desde la nube no se puede comprobar si el HUS los tiene
    habilitados.
  - Si se defiende o se acepta lo decide Yesid.

**La causa del robot (HUS0000554729).** No se cambió código. Lo que muestran
las corridas #31 a #34 del 05-11:
- el robot trabaja en el Chrome que tiene el puerto 9222, y ese Chrome mostraba
  la página de error;
- en la #31, Yesid miraba otro Chrome con la factura bien abierta;
- en la #33, el Chrome nuevo no tomó el puerto, porque el viejo seguía vivo.

Lo más probable es que el robot no esté mirando la ventana que Yesid ve. Está
sin comprobar. Para comprobarlo se le dieron los pasos con el robot del #1089:
- cerrar todos los Chrome y abrir uno solo con el puerto 9222 y un perfil
  limpio en `D:\USUARIO CARTERA\Documents\ZONASER CHROME 06-11`;
- preguntarle a Windows qué proceso tiene el puerto, con qué perfil, y qué
  pestañas ve el robot;
- correr el robot con la 554729, sin ENVIAR.

#### PENDIENTE

- **De Yesid:**
  - el export de SEGUIMIENTO de DGH de las tres nuevas, pegado como el 05-11;
  - si va la 562049;
  - qué se hace con la 513550 (vence hoy);
  - la corrida de la 554729 con los pasos de arriba, o hacerla a mano con el
    libro «PORTAL Y TEXTOS» del 05-11;
  - si la 555612, enviada el 05-11, va también en el GI-33-5679-2026.
- **La 569939 vence hoy:** son 2 conceptos, que a mano toman unos minutos con
  el mismo libro.

#### LO QUE SIGUE

- Con el export: el MASIVO para DGH, el libro «PORTAL Y TEXTOS» de las nuevas y
  el correo para el Ing. Nelson.
- Con la corrida: la causa, con evidencia. Solo después, el arreglo mínimo con
  su prueba, en el mismo PR de la sesión.

#### CHANGELOG

- Sin cambios de código. Solo esta nota.
