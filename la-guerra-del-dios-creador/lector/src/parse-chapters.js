const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '../../capitulos');

const arcDirs = fs.readdirSync(ROOT, { withFileTypes: true })
  .filter(d => d.isDirectory() && /^arco-\d+/.test(d.name))
  .map(d => d.name)
  .sort();

function titleCase(slugPart) {
  return slugPart.split('-').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
}

function classifyLine(raw) {
  let line = raw.trim();
  if (!line) return null;

  // CAPTION: ... or CAPTION (algo): ...
  let m = line.match(/^CAPTION(?:\s*\(([^)]*)\))?:\s*(.*)$/);
  if (m) {
    return { type: 'caption', paren: m[1] || null, text: cleanEmphasis(m[2]) };
  }

  // SPEAKER: ... or SPEAKER (parenthetical): ...
  // Speaker: uppercase letters/accents/numbers/spaces/apostrophes/periods/hyphens, 1-60 chars, followed by optional (paren) then colon+space
  m = line.match(/^([\p{Lu}0-9][\p{Lu}0-9 '.\-]{0,60}?)(?:\s*\(([^)]*)\))?:\s+(.*)$/u);
  if (m && /\p{Lu}/u.test(m[1])) {
    return { type: 'dialogue', speaker: m[1].trim(), paren: m[2] || null, text: cleanEmphasis(m[3]) };
  }

  return { type: 'desc', text: cleanEmphasis(line) };
}

function cleanEmphasis(s) {
  return s.trim();
}

function parseChapter(filePath) {
  const raw = fs.readFileSync(filePath, 'utf8');
  const lines = raw.split('\n');

  let title = '';
  let arcHeading = '';
  let metaLines = [];
  let i = 0;

  // Header: # ARCO N — TITLE \n ## CAPÍTULO N: "TITLE"
  while (i < lines.length) {
    const l = lines[i];
    if (l.startsWith('# ')) arcHeading = l.replace(/^# /, '').trim();
    else if (l.startsWith('## ')) { title = l.replace(/^## /, '').trim(); i++; break; }
    i++;
  }

  // meta blockquote lines starting with '>'
  while (i < lines.length && (lines[i].startsWith('>') || lines[i].trim() === '')) {
    if (lines[i].startsWith('>')) metaLines.push(lines[i].replace(/^>\s?/, ''));
    i++;
  }

  const pages = [];
  let currentPage = null;
  let currentPanel = null;
  let closingParas = [];
  let paraBuffer = [];
  let inClosing = false;

  function flushPara() {
    if (!paraBuffer.length) return;
    const joined = paraBuffer.join(' ').replace(/\s+/g, ' ').trim();
    paraBuffer = [];
    if (!joined) return;
    if (inClosing) { closingParas.push(joined); return; }
    if (!currentPanel) return;
    const cls = classifyLine(joined);
    if (cls) currentPanel.blocks.push(cls);
  }

  for (; i < lines.length; i++) {
    const l = lines[i];
    const trimmed = l.trim();

    if (trimmed === '' || trimmed === '---') { flushPara(); continue; }

    let m = trimmed.match(/^###\s*PÁGINA\s+(\d+)/i);
    if (m) {
      flushPara();
      currentPanel = null;
      currentPage = { num: parseInt(m[1], 10), panels: [] };
      pages.push(currentPage);
      continue;
    }

    let header = trimmed;
    if (/^\*\*PANEL\s+\d+\*\*\s*\([^)]*$/i.test(header)) {
      // la etiqueta entre paréntesis sigue en las líneas siguientes
      while (i + 1 < lines.length && lines[i + 1].trim() && !/\)/.test(header)) header += ' ' + lines[++i].trim();
    }
    m = header.match(/^\*\*PANEL\s+(\d+)\*\*\s*(?:\(([^)]*)\))?/i);
    if (m) {
      flushPara();
      currentPanel = { num: parseInt(m[1], 10), tag: m[2] || null, blocks: [] };
      if (currentPage) currentPage.panels.push(currentPanel);
      continue;
    }

    m = trimmed.match(/^\*\*TEXTO FINAL(?: DE CAPÍTULO)?:\*\*\s*(.*)$/i);
    if (m) {
      flushPara();
      inClosing = true;
      if (m[1]) paraBuffer.push(m[1]);
      continue;
    }

    paraBuffer.push(trimmed);
  }
  flushPara();

  const closingText = cleanEmphasis(closingParas.join(' '));
  return { title, arcHeading, meta: metaLines.join(' ').trim(), pages, closingText };
}

const arcs = [];
for (const arcDir of arcDirs) {
  const arcNum = parseInt(arcDir.match(/^arco-(\d+)/)[1], 10);
  const files = fs.readdirSync(path.join(ROOT, arcDir))
    .filter(f => f.endsWith('.md'))
    .sort();

  const chapters = files.map(f => {
    const chNum = parseInt(f.match(/capitulo-(\d+)/)[1], 10);
    const parsed = parseChapter(path.join(ROOT, arcDir, f));
    const tm = parsed.title.match(/^CAPÍTULO\s+\d+:\s*"(.+)"$/i);
    const cleanTitle = tm ? tm[1] : parsed.title;
    const pm = parsed.meta.match(/Protagonista de hilo conductor:\s*\*\*([^*]+)\*\*/);
    const protagonist = pm ? pm[1].trim() : null;
    return {
      num: chNum,
      slug: f.replace(/\.md$/, ''),
      title: cleanTitle,
      protagonist,
      meta: parsed.meta,
      pages: parsed.pages,
      closingText: parsed.closingText,
    };
  }).sort((a, b) => a.num - b.num);

  arcs.push({
    num: arcNum,
    slug: arcDir,
    arcHeading: chapters[0] ? chapters[0].arcHeading : '',
    chapters,
  });
}
arcs.sort((a, b) => a.num - b.num);

const SMALL_WORDS = new Set(['de', 'del', 'la', 'las', 'el', 'los', 'y', 'a', 'en', 'no', 'que']);
function toTitleCase(s) {
  return s.toLowerCase().split(' ').map((w, idx) => {
    if (idx > 0 && SMALL_WORDS.has(w)) return w;
    return w.charAt(0).toUpperCase() + w.slice(1);
  }).join(' ');
}

// derive arcTitle from arcHeading (format "ARCO N — TITLE")
for (const arc of arcs) {
  const m = (arc.chapters[0] ? parseChapter(path.join(ROOT, arc.slug, arc.chapters[0].slug + '.md')).arcHeading : '');
  const hm = m.match(/ARCO\s+\d+\s*[—-]\s*(.+)$/i);
  arc.title = hm ? toTitleCase(hm[1].trim()) : arc.slug;
  delete arc.arcHeading;
}

const outPath = process.argv[2] || path.resolve(__dirname, '../datos/guerra-data.json');
fs.writeFileSync(outPath, JSON.stringify({ arcs }, null, 0));

let totalPages = 0, totalPanels = 0, totalDialogue = 0;
for (const arc of arcs) for (const ch of arc.chapters) for (const pg of ch.pages) {
  totalPages++;
  for (const pn of pg.panels) {
    totalPanels++;
    totalDialogue += pn.blocks.filter(b => b.type === 'dialogue').length;
  }
}
console.log(`Arcs: ${arcs.length}, Chapters: ${arcs.reduce((s,a)=>s+a.chapters.length,0)}, Pages: ${totalPages}, Panels: ${totalPanels}, Dialogue lines: ${totalDialogue}`);
console.log(`Output size: ${(fs.statSync(outPath).size/1024).toFixed(1)} KB`);
