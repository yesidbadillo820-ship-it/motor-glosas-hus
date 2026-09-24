// Ensambla la edición coleccionista en un único HTML autónomo (sin red).
// Uso: node lector/src/build.js [salida.html]
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');           // lector/
const OBRA = path.resolve(ROOT, '..');                 // la-guerra-del-dios-creador/
const rd = p => fs.readFileSync(path.join(ROOT, p), 'utf8');
const exists = p => fs.existsSync(path.join(ROOT, p));

// --- datos del guion
const data = JSON.parse(rd('datos/guerra-data.json'));

// --- títulos y protagonistas desde el índice de capítulos
const toc = [];
const indice = fs.readFileSync(path.join(OBRA, 'capitulos/INDICE.md'), 'utf8');
for (const line of indice.split('\n')) {
  const m = line.match(/^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|/);
  if (m) toc.push({ num: +m[1], title: m[2].trim(), protagonist: m[3].trim() });
}

// --- dirección visual por viñeta y códice (opcionales)
const dir = exists('datos/direccion.json') ? JSON.parse(rd('datos/direccion.json')) : {};
const codex = exists('datos/codex.json') ? JSON.parse(rd('datos/codex.json')) : [];

// --- ilustraciones a data URI
const art = {};
const artDir = path.join(ROOT, 'assets/art');
for (const f of fs.readdirSync(artDir).filter(f => /\.(webp|png|jpe?g)$/.test(f)).sort()) {
  const ext = path.extname(f).slice(1).replace('jpg', 'jpeg');
  art[path.basename(f, path.extname(f))] = 'data:image/' + ext + ';base64,' + fs.readFileSync(path.join(artDir, f)).toString('base64');
}

// --- tipografías embebidas
const fontList = JSON.parse(rd('assets/fonts/fonts.json'));
const fonts = fontList.map(f => {
  const file = `f_${f.fam.replace(/\s+/g, '')}_${f.wt}_${f.st}_${f.sub}.woff2`;
  const b64 = fs.readFileSync(path.join(ROOT, 'assets/fonts', file)).toString('base64');
  return `@font-face{font-family:'${f.fam}';font-style:${f.st};font-weight:${f.wt};font-display:swap;src:url(data:font/woff2;base64,${b64}) format('woff2');unicode-range:${f.ur};}`;
}).join('\n');

const bundle = { arcs: data.arcs, toc, dir, codex, art };
const LS = new RegExp(String.fromCharCode(0x2028), 'g'), PS = new RegExp(String.fromCharCode(0x2029), 'g');
const json = JSON.stringify(bundle).replace(/<\//g, '<\\/').replace(LS, '\\u2028').replace(PS, '\\u2029');
const safe = s => s.replace(/<\/script/gi, '<\\/script');

let html = rd('src/template.html');
const put = (key, val) => { html = html.split('/*@@' + key + '@@*/').join(val); };
put('FONTS', fonts);
put('CSS', rd('src/reader.css'));
put('DATA', json);
put('ART', safe(rd('src/art.js')));
put('APP', safe(rd('src/app.js')));

const out = process.argv[2] || path.join(ROOT, 'edicion/la-guerra-del-dios-creador.html');
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, html);
const panels = Object.values(dir).reduce((s, c) => s + Object.keys(c).length, 0);
console.log(`${out}\n  ${(html.length / 1024 / 1024).toFixed(2)} MB · ${toc.length} capítulos en el índice · ${panels} viñetas dirigidas · ${codex.length} fichas · ${Object.keys(art).length} ilustraciones`);
