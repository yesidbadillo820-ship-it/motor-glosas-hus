// Renderiza cada sonido por la misma cadena del motor del lector (E.out -> master -> compresor -> limitador)
// con un OfflineAudioContext, y guarda las muestras en base64 para medir LUFS en Python.
// Lo llama medir_volumen.py: node medir_volumen.js fichas.json sfx.min.js salida.json puerto
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const fichas = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium-1194/chrome-linux/chrome' });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:' + (process.argv[5] || '8767') + '/');
  await page.addScriptTag({ path: process.argv[3] });
  const out = {};
  for (const F of fichas) {
    for (const op of F.opciones) {
      const res = await page.evaluate(async ({ F, op }) => {
        const sr = 48000, seg = F.bucle ? 12 : 4;
        const oc = new OfflineAudioContext(2, sr * seg, sr);
        const E = GuerraSFX.motor(oc, {});
        E.out.gain.value = op.ganancia || 1;   // la ganancia que ya trae la opción (vuelta anterior)
        if (op.sintetico) {
          if (op.sintetico.ambiente) GuerraSFX.ambiente(E, op.sintetico.ambiente, { nivel: op.sintetico.nivel, fundido: 0.01, t: 0 });
          else op.sintetico.golpes.forEach(([fam, i, texto], k) => GuerraSFX.tocar(E, fam, i, { texto }, 0.03 + k * (op.sintetico.separacion || 0)));
        } else {
          const bs = [];
          for (const a of op.archivos) { const ab = await (await fetch('/' + a)).arrayBuffer(); bs.push(await oc.decodeAudioData(ab)); }
          bs.forEach((b, k) => { const s = oc.createBufferSource(); s.buffer = b; s.loop = !!op.bucle; s.connect(E.out); s.start(0.03 + k * (op.separacion || 0)); });
        }
        const buf = await oc.startRendering();
        const L = buf.getChannelData(0), R = buf.getChannelData(1);
        const inter = new Float32Array(L.length * 2);
        for (let i = 0; i < L.length; i++) { inter[2 * i] = L[i]; inter[2 * i + 1] = R[i]; }
        let s = ''; const u8 = new Uint8Array(inter.buffer);
        for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
        return btoa(s);
      }, { F, op });
      out[F.id + '|' + op.clave] = res;
      process.stderr.write('.');
    }
  }
  fs.writeFileSync(process.argv[4], JSON.stringify(out));
  await browser.close();
})();
