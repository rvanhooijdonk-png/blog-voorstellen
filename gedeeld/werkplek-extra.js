// werkplek-extra.js (WEBSITE 01-12, Richard OW-125934): alleen TOEVOEGINGEN op onderzoeks- en outlinepagina's; bestaande opmaak en knoppen
// blijven ongewijzigd.
//  Onderzoek (.tr[data-n] + #plak): per item een ✕ met optionele reden. Het item verdwijnt direct en blijft weg na herladen (localStorage
//    per artikel). De plakregel krijgt 'WEG: #n (reden)'. Een knop 'Nieuwe onderwerpen' met vrij veld geeft de plakregel voor een nieuwe ronde.
//  Outline (section.blok.sec met .snr + #plak + #nieuw): per onderdeel een ✕ ('eruit in de volgende versie'), opgenomen in de plakregel,
//    en een knop 'Maak opnieuw' naast de bestaande knoppen.
// TOEZICHT schrijft elke WEG-regel bij het verwerken naar leren/afgekeurd-onderwerp.jsonl; de volgende onderzoeksronde krijgt dat mee.
(function () {
  const plak = document.getElementById('plak');
  if (!plak) return;
  const art = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '');
  const titel = (document.querySelector('h1') || {}).textContent || document.title;
  const sleutel = 'weg:' + art;
  const lees = () => { try { return JSON.parse(localStorage.getItem(sleutel) || '{}'); } catch (e) { return {}; } };
  const schrijf = (w) => { try { localStorage.setItem(sleutel, JSON.stringify(w)); } catch (e) { /* geen opslag: alleen deze sessie */ } };
  let weg = lees();
  const stijl = document.createElement('style');
  stijl.textContent = '.wx-x{margin-left:6px;border:1px solid #c9c2b8;background:#fff;border-radius:6px;cursor:pointer;font-size:12px;line-height:1;padding:3px 6px;color:#8a4b2a}'
    + '.wx-x:hover{background:#f6e9e2}.wx-blok{margin:10px 0;padding:10px;border:1px dashed #c9c2b8;border-radius:8px;background:#fffdf9}'
    + '.wx-blok textarea{width:100%;min-height:48px;font:inherit;margin:6px 0}.wx-regel{font-family:ui-monospace,monospace;font-size:12px;white-space:pre-wrap;margin-top:6px}';
  document.head.appendChild(stijl);
  const wegTekst = (pre) => Object.keys(weg).length ? pre + Object.entries(weg).map(([n, r]) => (n.startsWith('§') ? '' : '#') + n + (r ? ' (' + r + ')' : '')).join(', ') : '';
  // plakregel aanvullen zonder de bestaande logica te raken: na elke wijziging de WEG-staart opnieuw zetten
  let bezig = false;
  const bijPlak = (pre) => new MutationObserver(() => {
    if (bezig || plak.textContent.startsWith('OUTLINE OPNIEUW')) return; bezig = true; // 'Maak opnieuw' draagt zijn eigen ERUIT-lijst
    const basis = plak.textContent.split(' · WEG')[0].split(' · ERUIT')[0];
    const staart = wegTekst(pre);
    const doel = basis + (staart ? staart : '');
    if (plak.textContent !== doel) plak.textContent = doel; // alleen schrijven bij verschil: geen lus
    bezig = false;
  }).observe(plak, { childList: true, characterData: true, subtree: true });
  const knopX = (n, el, label) => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'wx-x'; b.textContent = '✕'; b.title = label; b.dataset.wx = n;
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      const r = window.prompt(label + ' #' + n + '. Reden (optioneel):', '');
      if (r === null) return;
      weg[n] = (r || '').trim(); schrijf(weg); el.style.display = 'none';
      plak.textContent = plak.textContent.split(' · WEG')[0].split(' · ERUIT')[0]; // de waarnemer zet de staart opnieuw
    });
    return b;
  };
  const items = document.querySelectorAll('.tr[data-n]');
  if (items.length) {
    bijPlak(' · WEG: ');
    items.forEach((tr) => {
      const n = tr.dataset.n;
      if (n in weg) { tr.style.display = 'none'; return; }
      (tr.querySelector('.nrk') || tr).appendChild(knopX(n, tr, 'Weg'));
    });
    const blok = document.createElement('div'); blok.className = 'wx-blok';
    blok.innerHTML = '<b>Nieuwe onderwerpen</b> <span>(meer over X, niet Y)</span><textarea id="wx-wens" placeholder="bijv. meer over energie; niet over chips"></textarea>'
      + '<button type="button" id="wx-nieuw">Nieuwe onderwerpen</button><div class="wx-regel" id="wx-regel"></div>';
    items[items.length - 1].insertAdjacentElement('afterend', blok); // onder de lijst, niet in de vaste balk
    document.getElementById('wx-nieuw').addEventListener('click', () => {
      const gekozen = [...document.querySelectorAll('.tr.gek[data-n]')].map((t) => '#' + t.dataset.n);
      const wens = document.getElementById('wx-wens').value.trim();
      document.getElementById('wx-regel').textContent = 'NIEUWE RONDE ' + titel.trim() + ': behoud gekozen ' + (gekozen.join(', ') || '-')
        + '; weg ' + (wegTekst('') || '-') + '; wens: "' + (wens || '-') + '"';
    });
    plak.textContent = plak.textContent.split(' · WEG')[0];
    return;
  }
  const secties = document.querySelectorAll('section.blok.sec');
  const nieuw = document.getElementById('nieuw');
  if (secties.length && nieuw) {
    bijPlak(' · ERUIT: ');
    secties.forEach((s) => {
      const nr = (s.querySelector('.snr') || {}).textContent;
      if (!nr) return;
      const n = '§' + nr.trim();
      if (n in weg) { s.style.display = 'none'; return; }
      (s.querySelector('h3') || s).appendChild(knopX(n, s, 'Eruit in de volgende versie'));
    });
    const opnieuw = document.createElement('button'); opnieuw.type = 'button'; opnieuw.id = 'wx-opnieuw'; opnieuw.textContent = '⟲ Maak opnieuw';
    nieuw.insertAdjacentElement('afterend', opnieuw);
    opnieuw.addEventListener('click', () => {
      plak.textContent = 'OUTLINE OPNIEUW ' + titel.trim() + ': geheel nieuwe outline' + (Object.keys(weg).length ? ', zonder ' + wegTekst('') : '');
    });
    plak.textContent = plak.textContent.split(' · ERUIT')[0];
  }
})();
