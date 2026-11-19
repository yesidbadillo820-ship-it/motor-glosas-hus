### COOSALUD: el MASIVO de trámite de 25 facturas viejas (19-11)

Yesid mandó 25 facturas, de la HUS0000347898 a la HUS0000407030, y pidió:
«necesito identificar estas facturas y sacar el masivo para subir al ing para
el cargue de tramite».

**Lo que ya se sabe, por el registro del proyecto.** Solo 4 de las 25 salen
en la bitácora, todas del paquete de COOSALUD del 22-09 (BITACORA.md, 30-09):
- HUS0000347898 y HUS0000355572 se cargaron a mano en DGH el 24-09, con los
  consecutivos 193206 y 193207. No quedaron en el MASIVO del 22-09. En DGH
  quedaron con otro código de servicio: 39143A-18 y 31125H
  (`bitacora/2026-10-19_1033_lote-04-…`).
- HUS0000385734: en el MASIVO del 22-09 iba con la objeción anulada (193050,
  Oid 627302). La vigente es la 193208.
- HUS0000388436: también es del 193050 (Oid 627304), que el 30-09 seguía
  vigente, y ya iba en el MASIVO del 22-09.

Las otras 21 no salen en ningún archivo del proyecto ni de esta sesión: ni en
los paquetes del 09-10 y del 09-11, ni en la bitácora.

**Lo que falta para armar el MASIVO.**
- El export de SEGUIMIENTO de DGH de las 25, con `ListadoConceptos.Oid`
  (CO-26). Sin él no hay MASIVO, y los Oid no se inventan.
- Dónde están sus archivos de VCO en el PC. El bot de trámites amarra cada
  concepto con su glosa, y la radicación del hospital sale de la BD de
  Cartera (CO-04).
- Se le dio un bloque para el PC que solo lee:
  - lista los archivos de Documentos, Escritorio y Descargas que llevan esos
    números en el nombre;
  - saca sus renglones de la BD de octubre con `sacar_de_bd_radicacion.py`.

  Todo queda en
  `D:\USUARIO CARTERA\Documents\MASIVO COOSALUD 25 FACTURAS 19-11-2026\`.

#### PENDIENTE

- Que Yesid mande el SEGUIMIENTO de DGH de las 25 y los dos CSV del bloque.
- Con eso:
  - identificar cada factura: paquete, consecutivo, radicación, si es inicial
    o ratificada, y si alguna ya tiene trámite;
  - armar el MASIVO, con RE9502 o RE9901 según CO-04, valor aceptado 0 y
    hasta 400 facturas por archivo (CO-26 a CO-30), y el correo para el
    Ing. Nelson.
- HUS0000388436 ya iba en el MASIVO del 22-09. Si en DGH ya tiene trámite, no
  se repite.
- Del GI-33-5701-2026 (`bitacora/2026-11-09_1431_…`) siguen sin noticia la
  HUS559276 y la HUS570220.

#### LO QUE SIGUE

- Armar el MASIVO apenas lleguen el SEGUIMIENTO y los CSV.
