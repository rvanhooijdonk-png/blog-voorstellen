// werkplek-extra.js (WEBSITE 01-12, Richard OW-125934 + OW-125949): alleen TOEVOEGINGEN op onderzoeks- en outlinepagina's; bestaande
// opmaak en knoppen blijven ongewijzigd.
//  Onderzoek (.tr[data-n] + #plak): per item een ✕ met optionele reden. Het item verdwijnt uit de lijst en staat in de tab
//    'Verwijderde items' (met reden, datum en de volledige inhoud), ook na herladen (localStorage per artikel). 'Terugzetten' haalt het
//    terug in de lijst en trekt de WEG-regel in. De plakregel krijgt 'WEG: #n (reden)'. 'Nieuwe onderwerpen' geeft de regel voor een nieuwe ronde.
//  Outline (section.blok.sec met .snr + #plak + #nieuw): hetzelfde per onderdeel, met de tab 'Verwijderde onderdelen' en 'ERUIT: §n';
//    plus de knop 'Maak opnieuw' naast de bestaande knoppen.
// TOEZICHT schrijft elke WEG/ERUIT bij het verwerken naar leren/afgekeurd-onderwerp.jsonl; de volgende ronde krijgt dat mee.
(function () {
  const plak = document.getElementById('plak');
  if (!plak) return;
  const art = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '');
  const titel = ((document.querySelector('h1') || {}).textContent || document.title).trim();
  const sleutel = 'weg:' + art;
  const lees = () => {
    try {
      const w = JSON.parse(localStorage.getItem(sleutel) || '{}');
      for (const k of Object.keys(w)) if (typeof w[k] === 'string') w[k] = { r: w[k], d: '' };
      return w;
    } catch (e) { return {}; }
  };
  const weg = lees();
  // AUTOSAVE (TOEZICHT(4)/flowtoets 01-12 08:5x: + Kiezen, commentaar en titelkeuze gingen bij herladen verloren): per artikel in
  // localStorage, met een zichtbare melding 'opgeslagen' en herstel na herladen via de eigen knoppen/velden van de pagina.
  const bewaarSleutel = 'bewaar:' + art;
  const bewaar = (() => { try { return JSON.parse(localStorage.getItem(bewaarSleutel) || '{}'); } catch (e) { return {}; } })();
  bewaar.gek = bewaar.gek || []; bewaar.tekst = bewaar.tekst || {}; bewaar.radio = bewaar.radio || {};
  let herstellen = false;
  const melding = document.createElement('div'); melding.id = 'wx-opgeslagen';
  melding.style.cssText = 'position:fixed;right:14px;top:14px;background:#2b2b2b;color:#fff;font-size:12px;padding:4px 10px;border-radius:12px;opacity:0;transition:opacity .3s;z-index:9999';
  document.body.appendChild(melding);
  const bewaarNu = () => {
    try { localStorage.setItem(bewaarSleutel, JSON.stringify(bewaar)); } catch (e) { melding.textContent = 'niet opgeslagen (browseropslag uit)'; melding.style.opacity = 1; return; }
    const d = new Date(); melding.textContent = 'opgeslagen ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
    melding.style.opacity = 1; clearTimeout(bewaarNu.t); bewaarNu.t = setTimeout(() => { melding.style.opacity = 0; }, 1800);
  };
  const veldSleutel = (t) => {
    const tr = t.closest('.tr[data-n]'); if (tr) return 'n' + tr.dataset.n;
    const id = t.closest('[data-id]'); if (id) return 'id' + id.dataset.id;
    if (t.id) return '#' + t.id;
    return 'i' + [...document.querySelectorAll('textarea')].indexOf(t);
  };
  document.addEventListener('input', (ev) => {
    const t = ev.target; if (herstellen || !t || t.tagName !== 'TEXTAREA' || t.id === 'wx-wens') return;
    bewaar.tekst[veldSleutel(t)] = t.value; bewaarNu();
  }, true);
  document.addEventListener('change', (ev) => {
    const t = ev.target; if (herstellen || !t || t.type !== 'radio') return;
    bewaar.radio[t.name] = t.value; bewaarNu();
  }, true);
  document.addEventListener('click', (ev) => {
    const b = ev.target.closest && ev.target.closest('.k-kies, #wis'); if (herstellen || !b) return;
    setTimeout(() => {
      bewaar.gek = [...document.querySelectorAll('.tr.gek[data-n]')].map((t) => t.dataset.n);
      // 'Wis keuze' leegt ook de commentaarvelden: de actuele tekst van alle velden opnieuw vastleggen (Astra r4 P2-1)
      if (b.id === 'wis') document.querySelectorAll('textarea').forEach((t) => { if (t.id !== 'wx-wens') bewaar.tekst[veldSleutel(t)] = t.value; });
      bewaarNu();
    }, 0);
  }, true);
  const herstel = () => {
    herstellen = true;
    try {
      for (const n of bewaar.gek) {
        const tr = document.querySelector('.tr[data-n="' + CSS.escape(n) + '"]');
        if (tr && !tr.classList.contains('gek')) { const k = tr.querySelector('.k-kies'); if (k) k.click(); }
      }
      document.querySelectorAll('textarea').forEach((t) => {
        const v = bewaar.tekst[veldSleutel(t)];
        if (typeof v === 'string' && t.value !== v) { t.value = v; t.dispatchEvent(new Event('input', { bubbles: true })); }
      });
      for (const [naam, waarde] of Object.entries(bewaar.radio)) {
        const r = document.querySelector('input[type=radio][name="' + CSS.escape(naam) + '"][value="' + CSS.escape(waarde) + '"]');
        if (r && !r.checked) r.click();
      }
      // 'Kies titel n' (onderzoekspagina's met .t-kies) schrijft 'Titel n. ' vooraan #alg; de knopstatus volgt uit die tekst (Astra r4 P2-2)
      const alg = document.getElementById('alg'); const m = alg && /^Titel (\d+)\./.exec(alg.value);
      if (m) document.querySelectorAll('.t-kies').forEach((x) => { x.textContent = x.dataset.t === m[1] ? '✓ Titel ' + x.dataset.t + ' gekozen' : 'Kies titel ' + x.dataset.t; });
    } finally { herstellen = false; }
  };
  // Log (Richard OW-125966): alle acties met tijd, achter een eigen tab; per artikel in localStorage
  const logSleutel = 'log:' + art;
  const logLees = () => { try { return JSON.parse(localStorage.getItem(logSleutel) || '[]'); } catch (e) { return []; } };
  const logBoek = logLees();
  const log = (actie, wat) => {
    const nu = new Date(); const tw = (x) => String(x).padStart(2, '0');
    logBoek.push({ t: nu.getFullYear() + '-' + tw(nu.getMonth() + 1) + '-' + tw(nu.getDate()) + ' ' + tw(nu.getHours()) + ':' + tw(nu.getMinutes()), a: actie, w: wat || '' }); // lokale tijd
    try { localStorage.setItem(logSleutel, JSON.stringify(logBoek)); } catch (e) { /* alleen deze sessie */ }
    if (typeof toon === 'function') toon();
  };
  const schrijf = () => { try { localStorage.setItem(sleutel, JSON.stringify(weg)); } catch (e) { /* geen opslag: alleen deze sessie */ } };
  const stijl = document.createElement('style');
  stijl.textContent = '.wx-x{margin-left:6px;border:1px solid #c9c2b8;background:#fff;border-radius:6px;cursor:pointer;font-size:12px;line-height:1;padding:3px 6px;color:#8a4b2a}'
    + '.wx-x:hover{background:#f6e9e2}.wx-blok{margin:10px 0;padding:10px;border:1px dashed #c9c2b8;border-radius:8px;background:#fffdf9}'
    + '.wx-blok textarea{width:100%;min-height:48px;font:inherit;margin:6px 0}.wx-regel{font-family:ui-monospace,monospace;font-size:12px;white-space:pre-wrap;margin-top:6px}'
    + '.wx-tabs{display:flex;gap:6px;margin:10px 0}.wx-tab{border:1px solid #c9c2b8;background:#fff;border-radius:16px;padding:4px 12px;cursor:pointer;font:inherit;font-size:13px}'
    + '.wx-tab.act{background:#2b2b2b;color:#fff;border-color:#2b2b2b}.wx-info{font-size:12px;color:#8a4b2a;margin:4px 0}.wx-terug{margin-left:8px}'
    + '.wx-leeg{color:#777;font-size:13px;margin:8px 0}.wx-log{font-size:12px;color:#444;margin:8px 0 8px 18px}';
  document.head.appendChild(stijl);
  const label = (n) => (String(n).startsWith('§') ? '' : '#') + n;
  const wegTekst = () => Object.entries(weg).map(([n, v]) => label(n) + (v.r ? ' (' + v.r + ')' : '')).join(', ');
  const vandaag = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
  const items = [...document.querySelectorAll('.tr[data-n]')].map((el) => ({ n: el.dataset.n, el }));
  const nieuw = document.getElementById('nieuw');
  const secties = items.length ? [] : [...document.querySelectorAll('section.blok.sec')].map((el) => {
    const nr = (el.querySelector('.snr') || {}).textContent; return nr ? { n: '§' + nr.trim(), el } : null;
  }).filter(Boolean);
  const outline = !items.length && secties.length && !!nieuw;
  const eenheden = items.length ? items : (outline ? secties : []);
  if (!eenheden.length) return;
  const staartLabel = outline ? ' · ERUIT: ' : ' · WEG: ';
  const kaal = (t) => t.split(' · WEG: ')[0].split(' · ERUIT: ')[0];
  // plakregel aanvullen zonder de bestaande logica te raken; alleen schrijven bij verschil (geen lus)
  const zetStaart = () => {
    if (plak.textContent.startsWith('OUTLINE OPNIEUW')) return;
    const doel = kaal(plak.textContent) + (Object.keys(weg).length ? staartLabel + wegTekst() : '');
    if (plak.textContent !== doel) plak.textContent = doel;
  };
  new MutationObserver(zetStaart).observe(plak, { childList: true, characterData: true, subtree: true });

  // tabs: lijst / verwijderd
  let tab = 'lijst';
  const tabs = document.createElement('div'); tabs.className = 'wx-tabs';
  const tLijst = document.createElement('button'); tLijst.type = 'button'; tLijst.className = 'wx-tab act'; tLijst.id = 'wx-tab-lijst';
  tLijst.textContent = outline ? 'Outline' : 'Lijst';
  const tWeg = document.createElement('button'); tWeg.type = 'button'; tWeg.className = 'wx-tab'; tWeg.id = 'wx-tab-weg';
  const leeg = document.createElement('p'); leeg.className = 'wx-leeg'; leeg.id = 'wx-leeg';
  leeg.textContent = outline ? 'Geen verwijderde onderdelen.' : 'Geen verwijderde items.';
  const tLog = document.createElement('button'); tLog.type = 'button'; tLog.className = 'wx-tab'; tLog.id = 'wx-tab-log';
  const logLijst = document.createElement('ol'); logLijst.id = 'wx-log'; logLijst.className = 'wx-log';
  // Exporteer mijn keuzes (proevenlijst D07, codex1 P1-05): alle bewaarde keuzes van deze site (bewaar:/weg:/log:) als JSON-bestand,
  // met per pagina een bronhash (sha256 van de HTML zoals de server hem nu levert) en een vast browserprofiel-id, voor de import in de studio.
  const tExp = document.createElement('button'); tExp.type = 'button'; tExp.className = 'wx-tab'; tExp.id = 'wx-export';
  tExp.textContent = 'Exporteer mijn keuzes'; tExp.title = 'Bewaart al je keuzes van deze site als bestand (voor de overstap naar de studio)';
  tExp.addEventListener('click', async () => {
    tExp.disabled = true; tExp.textContent = 'Bezig…';
    try {
      // profiel-id moet duurzaam zijn: lukt opslaan niet, dan geen export (anders krijgt elke klik een ander profiel; codex3 P2-2)
      let profiel = localStorage.getItem('profiel-id');
      if (!profiel) {
        const nieuw = crypto.randomUUID(); localStorage.setItem('profiel-id', nieuw);
        if (localStorage.getItem('profiel-id') !== nieuw) throw new Error('profiel-id niet opgeslagen');
        profiel = nieuw;
      }
      const per = {};
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i); const m = /^(bewaar|weg|log):(.+)$/.exec(k || '');
        if (!m) continue;
        (per[m[2]] = per[m[2]] || {})[m[1]] = JSON.parse(localStorage.getItem(k) || 'null');
      }
      const paginas = [];
      for (const [pad, sleutels] of Object.entries(per)) {
        let bronhash = null;
        try {
          // alleen eigen origin, geen redirects (codex3 P2-1): een vreemde sleutel als 'bewaar://ander.host/x' mag geen verzoek naar buiten geven
          const u = new URL(pad + '/', location.origin);
          if (u.origin !== location.origin || !pad.startsWith('/') || pad.startsWith('//')) throw new Error('vreemd pad');
          const r = await fetch(u.href, { cache: 'no-store', redirect: 'error', credentials: 'same-origin' });
          if (r.ok) { const b = await crypto.subtle.digest('SHA-256', await r.arrayBuffer()); bronhash = [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join(''); }
        } catch (e) { /* bronhash onbekend: de import zet deze pagina dan op 'onzeker' */ }
        paginas.push({ pad, bronhash, ...sleutels });
      }
      const uit = { soort: 'blog-voorstellen-keuzes', versie: 1, profiel, tijd: new Date().toISOString(), herkomst: location.origin, paginas };
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify(uit, null, 1)], { type: 'application/json' }));
      a.download = 'mijn-keuzes-' + (profiel || 'onbekend').slice(0, 8) + '-' + uit.tijd.slice(0, 10) + '.json';
      document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      tExp.textContent = 'Geëxporteerd (' + paginas.length + ' pagina' + (paginas.length === 1 ? '' : "'s") + ')';
    } catch (e) { tExp.textContent = 'Export mislukt'; } finally { tExp.disabled = false; }
  });
  tabs.append(tLijst, tWeg, tLog, tExp);
  eenheden[0].el.insertAdjacentElement('beforebegin', tabs);
  tabs.insertAdjacentElement('afterend', leeg);
  leeg.insertAdjacentElement('afterend', logLijst);

  for (const e of eenheden) {
    const x = document.createElement('button'); x.type = 'button'; x.className = 'wx-x'; x.textContent = '✕'; x.dataset.wx = e.n;
    x.title = outline ? 'Eruit in de volgende versie' : 'Weg';
    x.addEventListener('click', (ev) => {
      ev.stopPropagation();
      const r = window.prompt(x.title + ' ' + label(e.n) + '. Reden (optioneel):', '');
      if (r === null) return;
      weg[e.n] = { r: (r || '').trim(), d: vandaag() }; schrijf(); log(outline ? 'eruit' : 'weg', label(e.n) + (weg[e.n].r ? ' (' + weg[e.n].r + ')' : '')); toon();
    });
    const info = document.createElement('div'); info.className = 'wx-info';
    const infoTekst = document.createElement('span');
    const terug = document.createElement('button'); terug.type = 'button'; terug.className = 'wx-terug'; terug.textContent = 'Terugzetten'; terug.dataset.wxTerug = e.n;
    terug.addEventListener('click', (ev) => { ev.stopPropagation(); delete weg[e.n]; schrijf(); log('teruggezet', label(e.n)); toon(); });
    info.append(infoTekst, terug);
    const kop = outline ? (e.el.querySelector('h3') || e.el) : (e.el.querySelector('.nrk') || e.el);
    kop.appendChild(x);
    if (outline) (e.el.querySelector('h3') || e.el).insertAdjacentElement('afterend', info);
    else (e.el.querySelector('.tekst') || e.el).insertAdjacentElement('afterbegin', info);
    e.x = x; e.info = info; e.infoTekst = infoTekst;
  }

  function toon() {
    const aantal = Object.keys(weg).length;
    tWeg.textContent = (outline ? 'Verwijderde onderdelen' : 'Verwijderde items') + ' (' + aantal + ')';
    tLog.textContent = 'Log (' + logBoek.length + ')';
    tLijst.classList.toggle('act', tab === 'lijst'); tWeg.classList.toggle('act', tab === 'weg'); tLog.classList.toggle('act', tab === 'log');
    logLijst.style.display = tab === 'log' ? '' : 'none';
    logLijst.replaceChildren(...logBoek.slice().reverse().map((r) => { const li = document.createElement('li'); li.textContent = r.t + ' · ' + r.a + (r.w ? ': ' + r.w : ''); return li; }));
    leeg.style.display = tab === 'weg' && !aantal ? '' : 'none';
    for (const e of eenheden) {
      const isWeg = e.n in weg;
      e.el.style.display = tab !== 'log' && (tab === 'lijst') !== isWeg ? '' : 'none';
      e.x.style.display = isWeg ? 'none' : '';
      e.info.style.display = isWeg ? '' : 'none';
      if (isWeg) e.infoTekst.textContent = 'Verwijderd' + (weg[e.n].d ? ' op ' + weg[e.n].d : '') + (weg[e.n].r ? ': ' + weg[e.n].r : '');
    }
    const blok = document.getElementById('wx-blok'); if (blok) blok.style.display = tab === 'lijst' ? '' : 'none';
    zetStaart();
  }
  tLijst.addEventListener('click', () => { tab = 'lijst'; toon(); });
  tWeg.addEventListener('click', () => { tab = 'weg'; toon(); });
  tLog.addEventListener('click', () => { tab = 'log'; toon(); });
  // bestaande knoppen en velden loggen zonder hun werking te raken (vangen in de opvangfase)
  document.addEventListener('click', (ev) => {
    const b = ev.target.closest && ev.target.closest('button'); if (herstellen || !b || b.className.startsWith('wx-')) return;
    if (b.classList.contains('k-kies')) { const tr = b.closest('.tr[data-n]'); log(tr && tr.classList.contains('gek') ? 'ontkozen' : 'gekozen', tr ? '#' + tr.dataset.n : ''); }
    else if (b.id === 'akk') log('akkoord', b.textContent.trim());
    else if (b.id === 'nieuw') log('nieuwe versie', '');
    else if (b.id === 'wis') log('keuze gewist', '');
    else if (b.id === 'wx-nieuw' || b.id === 'wx-opnieuw') { /* eigen log hieronder */ }
  }, true);
  document.addEventListener('change', (ev) => {
    const t = ev.target; if (herstellen || !t || t.tagName !== 'TEXTAREA' || t.id === 'wx-wens') return;
    const tr = t.closest('.tr[data-n]'); const sec = t.closest('[data-id]');
    log('commentaar', (tr ? '#' + tr.dataset.n : sec ? sec.dataset.id : 'algemeen') + ': ' + t.value.trim().slice(0, 120));
  }, true);

  if (!outline) {
    const blok = document.createElement('div'); blok.className = 'wx-blok'; blok.id = 'wx-blok';
    blok.innerHTML = '<b>Nieuwe onderwerpen</b> <span>(meer over X, niet Y)</span><textarea id="wx-wens" placeholder="bijv. meer over energie; niet over chips"></textarea>'
      + '<button type="button" id="wx-nieuw">Nieuwe onderwerpen</button><div class="wx-regel" id="wx-regel"></div>';
    eenheden[eenheden.length - 1].el.insertAdjacentElement('afterend', blok);
    document.getElementById('wx-nieuw').addEventListener('click', () => {
      const gekozen = [...document.querySelectorAll('.tr.gek[data-n]')].filter((t) => !(t.dataset.n in weg)).map((t) => '#' + t.dataset.n);
      const wens = document.getElementById('wx-wens').value.trim();
      log('nieuwe onderwerpen', document.getElementById('wx-wens').value.trim());
      document.getElementById('wx-regel').textContent = 'NIEUWE RONDE ' + titel + ': behoud gekozen ' + (gekozen.join(', ') || '-')
        + '; weg ' + (wegTekst() || '-') + '; wens: "' + (wens || '-') + '"';
    });
  } else {
    const opnieuw = document.createElement('button'); opnieuw.type = 'button'; opnieuw.id = 'wx-opnieuw'; opnieuw.textContent = '⟲ Maak opnieuw';
    nieuw.insertAdjacentElement('afterend', opnieuw);
    opnieuw.addEventListener('click', () => {
      log('maak opnieuw', wegTekst());
      plak.textContent = 'OUTLINE OPNIEUW ' + titel + ': geheel nieuwe outline' + (Object.keys(weg).length ? ', zonder ' + wegTekst() : '');
    });
  }
  toon();
  herstel();
})();
