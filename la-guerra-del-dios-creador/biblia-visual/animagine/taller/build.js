// Arma taller-vinetas.html: plantilla + personajes.json + vinetas-clave.json (carpeta de arriba).
// Uso: node la-guerra-del-dios-creador/biblia-visual/animagine/taller/build.js
const fs = require('fs');

const val = JSON.parse(fs.readFileSync(__dirname + '/../personajes.json', 'utf8'));
let vin = [];
const vf = __dirname + '/../vinetas-clave.json';
if (fs.existsSync(vf)) vin = JSON.parse(fs.readFileSync(vf, 'utf8'));
vin.sort((a, b) => a.orden - b.orden);
const data = {
  comun: { sufijo_manga_bn: val.sufijo_manga_bn, sufijo_color: val.sufijo_color, negativo_comun: val.negativo_comun },
  personajes: val.personajes.map(p => ({ id: p.id, nombre: p.nombre, grupo: p.grupo, resumen_es: p.resumen_es, prompt_retrato: p.prompt_retrato, prompt_cuerpo_entero: p.prompt_cuerpo_entero, negativo_extra: p.negativo_extra, resolucion: p.resolucion, semilla_sugerida: p.semilla_sugerida, notas_es: p.notas_es })),
  vinetas: vin.map(v => ({ orden: v.orden, ch: v.ch, id: v.id, why: v.why || [], titulo_es: v.titulo_es, que_muestra_es: v.que_muestra_es, prompt: v.prompt, negativo: v.negativo, resolucion: v.resolucion, semilla: v.semilla, dificultad: v.dificultad, que_revisar_es: v.que_revisar_es, nota_es: v.nota_es })),
};
let json = JSON.stringify(data).replace(/</g, '\\u003c').replace(new RegExp(String.fromCharCode(0x2028), 'g'), '\\u2028').replace(new RegExp(String.fromCharCode(0x2029), 'g'), '\\u2029');
const tpl = fs.readFileSync(__dirname + '/plantilla.html', 'utf8');
const out = tpl.replace('__DATA__', () => json);
fs.writeFileSync(__dirname + '/taller-vinetas.html', out);
console.log('personajes', data.personajes.length, 'viñetas', data.vinetas.length, 'bytes', out.length);
