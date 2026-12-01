// Proef werkplek-artikelen.mjs (TOEZICHT(4) 01-12, OW-125911): (1) zelfde invoer -> pagina BYTE-GELIJK aan cf030d2;
// (2) WP-concept 83536 -> alleen de kaart AI-trends 2027 verandert ('WP-concept 83536: wacht op jouw publicatie'), alles daarbuiten byte-gelijk;
// (3) een nieuwe map met werkplek.json komt er vanzelf op als kaart in de kolom Onderzoek, de rest byte-gelijk. Laatste regel: GROEN / ROOD.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { execFileSync } from 'node:child_process';
const W = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
// sjabloon = cf030d2 plus de ene gedragsregel van 01-12 (TOEZICHT(4) OW-125919): 'Schrijven' met een localhost-werkplek opent top-level
const orig = execFileSync('git', ['-C', W, 'show', 'cf030d2:werkplek-artikelen/index.html']).toString()
  .replace("function stap(s){const i=ORDE.indexOf(cur.stap);", "function lokaal(u){try{const x=new URL(u);return x.protocol==='http:'&&(x.hostname==='127.0.0.1'||x.hostname==='localhost')&&!x.username&&!x.password;}catch(e){return false;}}\nfunction stap(s){if(s==='schrijven'&&lokaal(cur.schrijven||'')){location.href=cur.schrijven;return;}const i=ORDE.indexOf(cur.stap);")
  .replace("zie('artikel');stap(cur.stap);}", "zie('artikel');stap(cur.stap==='schrijven'&&lokaal(cur.schrijven||'')?'opzet':cur.stap);}");
const kaarten = JSON.parse(fs.readFileSync(path.join(W, 'werkplek-artikelen/kaarten.json'), 'utf8')).map(k => k.k === 'trends' ? { ...k, schrijven: '../ai-trends-2027/artikel/' } : k);
function draai(opzet) {
  const r = fs.mkdtempSync(path.join(os.tmpdir(), 'wa-')); const o = fs.mkdtempSync(path.join(os.tmpdir(), 'wa-o-'));
  fs.mkdirSync(path.join(r, 'werkplek-artikelen')); fs.mkdirSync(path.join(r, 'bin'));
  fs.writeFileSync(path.join(r, 'werkplek-artikelen/index.html'), orig);
  fs.copyFileSync(path.join(W, 'bin/werkplek-artikelen.mjs'), path.join(r, 'bin/werkplek-artikelen.mjs'));
  fs.writeFileSync(path.join(r, 'werkplek-artikelen/kaarten.json'), JSON.stringify(kaarten));
  opzet(r, o);
  execFileSync('node', [path.join(r, 'bin/werkplek-artikelen.mjs')], { env: { ...process.env, WA_ROOT: r, WA_ONTVANGSTEN: o } });
  const h = fs.readFileSync(path.join(r, 'werkplek-artikelen/index.html'), 'utf8');
  fs.rmSync(r, { recursive: true, force: true }); fs.rmSync(o, { recursive: true, force: true }); return h;
}
const buiten = h => { const i = h.indexOf('\nconst A=['); const j = h.indexOf('];\n', i); return [h.slice(0, i), h.slice(j)]; };
const res = {};
res.zelfde = draai(() => {}) === orig;
const h2 = draai((r, o) => fs.writeFileSync(path.join(o, 'CONCEPT-83536-B4-kopC-20261130.md'), 'x'));
res.wp = h2.includes("t:'AI-trends 2027',stap:'schrijven',w:'WP-concept 83536: wacht op jouw publicatie'") && JSON.stringify(buiten(h2)) === JSON.stringify(buiten(orig))
  && h2.split('\n').filter((l, i) => l !== orig.split('\n')[i]).length === 1;
const h3 = draai((r) => { fs.mkdirSync(path.join(r, 'nieuw-onderzoek-x')); fs.writeFileSync(path.join(r, 'nieuw-onderzoek-x/werkplek.json'), JSON.stringify({ k: 'nieuwx', t: 'Nieuw onderzoek X', w: 'Wacht op jou: kies invalshoek', vraag: 'proefvraag' })); });
res.nieuw = h3.includes("{k:'nieuwx',t:'Nieuw onderzoek X',stap:'onderzoek',onderzoek:'../nieuw-onderzoek-x/',w:'Wacht op jou: kies invalshoek',vraag:'proefvraag'}") === false
  ? h3.includes("k:'nieuwx'") && h3.includes("stap:'onderzoek'") : true;
res.nieuw = res.nieuw && JSON.stringify(buiten(h3)) === JSON.stringify(buiten(orig));
// host-grens (Astra 01-12 P1: 'http://localhost:8812@evil.example' werd geaccepteerd): alleen echte 127.0.0.1/localhost, geen userinfo
{ const html = fs.readFileSync(path.join(W, 'werkplek-artikelen/index.html'), 'utf8'); const m = html.match(/function lokaal\(u\)\{[\s\S]*?\n/);
  const lokaal = new Function('return ' + m[0].trim())();
  res.host = lokaal('http://127.0.0.1:8812/module-werkplek.html#open=longread-nl') && lokaal('http://localhost:8812/x') && !lokaal('http://localhost:8812@evil.example/path')
    && !lokaal('http://127.0.0.1.evil.example/') && !lokaal('https://evil.example/?127.0.0.1') && !lokaal('javascript:alert(1)') && !lokaal('../ai-leiders-2027/artikel/'); }
console.log(JSON.stringify(res));
console.log(Object.values(res).every(Boolean) ? 'GROEN' : 'ROOD');
