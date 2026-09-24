// Reconstruye datos/direccion.json y datos/codex.json a partir del diario del
// flujo de dirección visual (generación + revisión), validando cada campo.
// Uso: node tools/assemble-direccion.js <journal.jsonl> datos/guerra-data.json
'use strict';
const fs = require('fs');
const path = require('path');
const [journal, dataPath] = process.argv.slice(2);
const OUT = path.resolve(__dirname, '../datos');

const SCENES = ['fortaleza_noche','fortaleza_dia','campamento_noche','consejo_mapa','desierto','desierto_carmesi','velo_eden','olimpo_salon','olimpo_cielo','cupula_salon','mar_estrecho','mar_tormenta','caverna','cielo_obsidiana','desfiladero','forja','llanura_quemada','bosque_estacas','bosque_nevado','paso_nevado','inframundo','campo_batalla','estepa','murallas','aldea','ruinas','vacio','mapa_mundo','abstracto'];
const TIMES = ['noche','dia','amanecer','atardecer','interior'];
const WEATHER = ['ninguno','lluvia','nieve','tormenta','niebla','ceniza','arena','brasas','humo'];
const SHOTS = ['splash','ancho','vertical','normal','primer_plano','detalle'];
const EFFECTS = ['ninguno','lineas_velocidad','lineas_foco','destello','grietas','relampago','luz_divina','aura_fria','distorsion','tinta_salpicada'];
const MOODS = ['calma','tension','accion','impacto','duelo','misterio','terror','triunfo'];
const HUM = ['alejandro_magno','juana_de_arco','miyamoto_musashi','boudica','anibal_barca','gengis_kan','espartaco','leonidas_i','artemisia_i','shaka_zulu','ricardo_i','khalid_ibn_al_walid','yi_sunsin','vlad_iii','nakano_takeko','subotai','sargon_de_acad','catalina_de_erauso','simo_hayha','pachacutec','archivista_nerea','tobias','yuko_nakano'];
const DIV = ['zeus_general','amaterasu_general','susanoo_general','perun_general','quetzalcoatl_general','loki_general','erlang_shen_general','hades_general','ogun_general','ishtar_general','tumatauenga_general','indra_general','sekhmet_general','huitzilopochtli_general','anubis_general','morrigan_general','shiva_general','viracocha_general','odin_general','lugh_general'];
const HER = ['khaos','terminus','mnemosyne','aletheia','ozymandias','kyklos','kenoma','gestalt','ananke','echos','morphos','nous'];
const TOKENS = [...HUM, ...DIV, ...HER, 'apeiron', 'multitud','ejercito_humano','ejercito_divino','civiles','cambiantes','muertos'];

function coerce(field, raw) {
  const s = String(raw == null ? '' : raw).trim();
  switch (field) {
    case 'scene': return SCENES.includes(s) ? s : undefined;
    case 'time': return TIMES.includes(s) ? s : undefined;
    case 'weather': return WEATHER.includes(s) ? s : undefined;
    case 'shot': return SHOTS.includes(s) ? s : undefined;
    case 'effect': return EFFECTS.includes(s) ? s : undefined;
    case 'mood': return MOODS.includes(s) ? s : undefined;
    case 'palette': return ['claro', 'oscuro'].includes(s) ? s : undefined;
    case 'intensity': { const n = parseInt(s, 10); return n >= 1 && n <= 5 ? n : undefined; }
    case 'characters': { const a = s ? s.split(',').map(x => x.trim()).filter(Boolean) : []; return a.every(t => TOKENS.includes(t)) ? a.slice(0, 6) : undefined; }
    case 'focus': return s === '' || TOKENS.includes(s) ? s : undefined;
    case 'sfx': return s.length <= 14 ? s : undefined;
    case 'accent': return s === 'true' ? true : s === 'false' ? false : undefined;
  }
}
function clean(p) {
  const o = {};
  o.scene = SCENES.includes(p.scene) ? p.scene : 'abstracto';
  o.time = TIMES.includes(p.time) ? p.time : 'dia';
  o.weather = WEATHER.includes(p.weather) ? p.weather : 'ninguno';
  o.shot = SHOTS.includes(p.shot) ? p.shot : 'normal';
  o.effect = EFFECTS.includes(p.effect) ? p.effect : 'ninguno';
  o.intensity = Math.min(5, Math.max(1, parseInt(p.intensity, 10) || 2));
  o.characters = (Array.isArray(p.characters) ? p.characters : []).filter(t => TOKENS.includes(t)).slice(0, 6);
  o.focus = TOKENS.includes(p.focus) ? p.focus : '';
  if (o.focus && !o.characters.includes(o.focus)) o.characters = [o.focus, ...o.characters].slice(0, 6);
  o.sfx = typeof p.sfx === 'string' ? p.sfx.trim().slice(0, 14) : '';
  o.mood = MOODS.includes(p.mood) ? p.mood : 'tension';
  o.palette = p.palette === 'oscuro' ? 'oscuro' : 'claro';
  o.accent = p.accent === true;
  return o;
}

const lines = fs.readFileSync(journal, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l));
const labelOf = {};
for (const l of lines) if (l.type === 'started') labelOf[l.key] = l.label;
const gen = {}, fix = {}, codex = {};
for (const l of lines) {
  if (l.type !== 'result' || !l.result) continue;
  const label = labelOf[l.key] || '';
  let m;
  if ((m = label.match(/^(dirección|completar) cap (\d+)$/))) { const n = +m[2]; gen[n] = gen[n] || []; gen[n].push(...(l.result.panels || [])); }
  else if ((m = label.match(/^revisión cap (\d+)$/))) fix[+m[1]] = l.result;
  else if ((m = label.match(/^códice: (\w+)$/))) codex[m[1]] = l.result.entries || [];
}

// ids esperados por capítulo
const data = JSON.parse(fs.readFileSync(dataPath, 'utf8'));
const expected = {};
for (const a of data.arcs) for (const c of a.chapters) expected[c.num] = c.pages.flatMap(p => p.panels.map(pn => 'p' + p.num + '.' + pn.num));

const dir = {};
let applied = 0, rejected = 0, missingTotal = 0;
const report = [];
for (const n of Object.keys(expected).map(Number).sort((a, b) => a - b)) {
  if (!gen[n]) { report.push(`cap ${n}: sin dirección todavía`); continue; }
  const byId = new Map();
  for (const p of gen[n]) if (expected[n].includes(p.id) && !byId.has(p.id)) byId.set(p.id, clean(p));
  let a = 0, r = 0;
  for (const c of ((fix[n] && fix[n].corrections) || [])) {
    const p = byId.get(c.id), v = p ? coerce(c.field, c.value) : undefined;
    if (v === undefined) { r++; continue; }
    p[c.field] = v; a++;
  }
  for (const p of byId.values()) if (p.focus && !p.characters.includes(p.focus)) p.characters = [p.focus, ...p.characters].slice(0, 6);
  const acc = [...byId.entries()].filter(([, p]) => p.accent);
  if (acc.length > 7) { const keep = new Set(acc.sort((x, y) => y[1].intensity - x[1].intensity).slice(0, 7).map(e => e[0])); for (const [id, p] of byId) if (p.accent && !keep.has(id)) p.accent = false; }
  const miss = expected[n].filter(id => !byId.has(id));
  missingTotal += miss.length; applied += a; rejected += r;
  dir[n] = {};
  for (const id of expected[n]) if (byId.has(id)) dir[n][id] = byId.get(id);
  report.push(`cap ${n}: ${byId.size}/${expected[n].length} viñetas · ${a} correcciones (${r} rechazadas)${fix[n] ? '' : ' · SIN REVISIÓN'}${miss.length ? ' · faltan ' + miss.join(',') : ''}`);
}
fs.writeFileSync(path.join(OUT, 'direccion.json'), JSON.stringify(dir));
const entries = [...(codex.humanos || []), ...(codex.dioses || [])];
if (entries.length) fs.writeFileSync(path.join(OUT, 'codex.json'), JSON.stringify(entries));
console.log(report.join('\n'));
console.log(`total: ${Object.values(dir).reduce((s, c) => s + Object.keys(c).length, 0)} viñetas · ${applied} correcciones aplicadas · ${rejected} rechazadas · ${missingTotal} faltantes · códice ${entries.length} fichas (${Object.keys(codex).join(', ') || 'ninguno'})`);
