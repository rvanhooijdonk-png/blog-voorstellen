#!/usr/bin/env node
// werkplek-artikelen.mjs (WEBSITE 01-12, TOEZICHT(4) OW-125911): vult de kaartenlijst `const A=[…];` van werkplek-artikelen/index.html
// vanuit de status per artikel. Opmaak, kolommen, teksten, kaarten en gedrag blijven exact zoals de pagina: alleen de regels tussen
// 'const A=[' en '];' worden opnieuw geschreven, in dezelfde schrijfwijze. Proef: tests/werkplek-artikelen.proef.mjs.
//
// Bronnen, in deze volgorde:
//   werkplek-artikelen/kaarten.json   de bestaande kaarten (volgorde = volgorde op de pagina), uit de pagina overgenomen met --exporteer
//   <map>/werkplek.json               een nieuw onderzoek: elke map in de repo met dit bestand komt er vanzelf bij (of werkt zijn kaart bij)
//   WP-ontvangsten (weblog-onderhoud/kanalen/ontvangsten/CONCEPT-<id>-*.md): een kaart met "wp_id" krijgt stap 'schrijven' en de tekst
//   'WP-concept <id>: wacht op jouw publicatie', zolang er geen PUBLICATIE-<id>-ontvangst is (dan 'Gepubliceerd (WP <id>)').
//
// Gebruik: node bin/werkplek-artikelen.mjs [--exporteer] [--controle]
//   --exporteer  schrijft kaarten.json uit de huidige pagina (eenmalig)
//   --controle   schrijft niets; exit 1 als de pagina afwijkt van wat het script zou maken
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const ROOT = process.env.WA_ROOT || path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const PAGINA = path.join(ROOT, 'werkplek-artikelen', 'index.html');
const KAARTEN = path.join(ROOT, 'werkplek-artikelen', 'kaarten.json');
const ONTVANGSTEN = process.env.WA_ONTVANGSTEN || path.join(os.homedir(), 'Developer/weblog-onderhoud/kanalen/ontvangsten');
const BEGIN = 'const A=[';
const EINDE = '];';

function blok(html) {
  const i = html.indexOf('\n' + BEGIN);
  if (i < 0) throw new Error('kaartenlijst niet gevonden');
  const j = html.indexOf(EINDE + '\n', i);
  return [i + 1, j + EINDE.length];
}

// Zelfde schrijfwijze als de pagina: ' {k:'…',t:'…'}' per regel, enkele aanhalingstekens, sleutels zonder aanhalingstekens.
function str(v) {
  return "'" + String(v).replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\n/g, '\\n') + "'";
}
function waarde(v) {
  if (typeof v === 'boolean' || typeof v === 'number') return String(v);
  return str(v);
}
function regel(kaart) {
  return ' {' + Object.entries(kaart).filter(([k]) => !k.startsWith('_') && k !== 'wp_id').map(([k, v]) => k + ':' + waarde(v)).join(',') + '}';
}
export function render(kaarten) {
  return BEGIN + '\n' + kaarten.map(regel).join(',\n') + EINDE;
}

function wpStand(id) {
  let concept = false, gepubliceerd = false;
  try {
    for (const f of fs.readdirSync(ONTVANGSTEN)) {
      if (f.startsWith(`CONCEPT-${id}-`)) concept = true;
      if (f.startsWith(`PUBLICATIE-${id}-`)) gepubliceerd = true;
    }
  } catch { /* geen ontvangstenmap: geen WP-stand */ }
  return gepubliceerd ? 'gepubliceerd' : concept ? 'concept' : null;
}

export function kaartenUitBronnen(root = ROOT) {
  const basis = JSON.parse(fs.readFileSync(path.join(root, 'werkplek-artikelen', 'kaarten.json'), 'utf8'));
  const per = new Map(basis.map(k => [k.k, k]));
  for (const map of fs.readdirSync(root).sort()) {
    const f = path.join(root, map, 'werkplek.json');
    if (!fs.existsSync(f)) continue;
    const w = JSON.parse(fs.readFileSync(f, 'utf8'));
    if (!w.k || !w.t) throw new Error(`${f}: 'k' en 't' zijn verplicht`);
    const oud = per.get(w.k);
    if (oud) Object.assign(oud, w);
    else { const nieuw = { stap: 'onderzoek', onderzoek: `../${map}/`, ...w }; basis.push(nieuw); per.set(w.k, nieuw); }
  }
  for (const k of basis) {
    if (!k.wp_id) continue;
    const s = wpStand(k.wp_id);
    if (s === 'concept') { k.stap = 'schrijven'; k.w = `WP-concept ${k.wp_id}: wacht op jouw publicatie`; }
    if (s === 'gepubliceerd') { k.stap = 'schrijven'; k.w = `Gepubliceerd (WP ${k.wp_id})`; }
  }
  return basis;
}

function hoofd() {
  const args = process.argv.slice(2);
  const html = fs.readFileSync(PAGINA, 'utf8');
  const [a, b] = blok(html);
  if (args.includes('--exporteer')) {
    const A = new Function(html.slice(a, b).replace(BEGIN, 'return [').replace(/\];$/, ']'))();
    fs.writeFileSync(KAARTEN, JSON.stringify(A, null, 1) + '\n');
    console.log(`kaarten.json: ${A.length} kaarten`);
    return;
  }
  const nieuw = html.slice(0, a) + render(kaartenUitBronnen()) + html.slice(b);
  if (args.includes('--controle')) { process.exit(nieuw === html ? 0 : 1); }
  if (nieuw !== html) { fs.writeFileSync(PAGINA + '.tmp', nieuw); fs.renameSync(PAGINA + '.tmp', PAGINA); console.log('pagina bijgewerkt'); }
  else console.log('pagina ongewijzigd');
}
// hoofdaanroep ook via een symlink-pad (/var -> /private/var): vergelijk echte paden
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(new URL(import.meta.url).pathname)) hoofd();
