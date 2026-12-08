"""Génère docs/maquettes/propositions.html : trois directions visuelles pour Échappées en train,
maquettées avec les vraies données (départ Lyon Part-Dieu, samedi 12 décembre 2026, après 8 h, < 2 h).

Usage : python docs/maquettes/generer.py <données.json>
"""

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
donnees = json.loads(Path(sys.argv[1]).read_text())

PAGE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Échappées en train, trois directions</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Overpass:wght@400;600;800&family=Overpass+Mono:wght@400;600;700&family=Big+Shoulders+Display:wght@700;900&display=swap" rel="stylesheet">
<style>
:root { --encre:#17324D; --rail:#F2B705; --gris:#5A6B7D; --filet:#D3DCE5; }
* { box-sizing: border-box; }
body { margin: 0; background: #E9EEF3; font-family: 'Atkinson Hyperlegible', sans-serif; color: var(--encre); }
.intro { max-width: 1280px; margin: 0 auto; padding: 40px 0 8px; }
.intro h1 { font-family: Overpass; font-weight: 800; font-size: 34px; margin: 0 0 6px; }
.intro p { margin: 0; color: var(--gris); max-width: 75ch; line-height: 1.5; }
.direction { max-width: 1280px; margin: 36px auto 0; }
.direction > h2 { font-family: Overpass; font-size: 24px; margin: 0 0 4px; }
.direction > p { margin: 0 0 14px; color: var(--gris); max-width: 90ch; line-height: 1.5; }
.ecran { width: 1280px; height: 760px; overflow: hidden; border-radius: 10px; box-shadow: 0 1px 0 #c5cfd9, 0 12px 30px -18px #17324d55; position: relative; }

/* ---------------------------------------------------------------- A. carte en temps de train */
#a { background: #FBFCFD; display: grid; grid-template-columns: 300px 1fr 360px; }
#a .crit { padding: 28px 24px; border-right: 1px solid var(--filet); font-size: 14px; }
#a .crit .marque { font-family: Overpass; font-weight: 800; font-size: 18px; border-left: 5px solid var(--rail); padding-left: 10px; margin-bottom: 28px; }
#a .champ { margin-bottom: 18px; }
#a .champ span { display: block; color: var(--gris); font-size: 13px; margin-bottom: 5px; }
#a .champ div { border: 1px solid var(--filet); background: white; border-radius: 6px; padding: 9px 11px; font-size: 15px; }
#a .pastilles { display: flex; flex-wrap: wrap; gap: 6px; }
#a .pastilles i { font-style: normal; border: 1px solid var(--filet); background: white; border-radius: 99px; padding: 4px 10px; font-size: 13px; }
#a .centre { position: relative; }
#a .centre h3 { position: absolute; left: 30px; top: 22px; margin: 0; font-family: Overpass; font-weight: 800; font-size: 30px; line-height: 1.05; }
#a .centre h3 small { display: block; font-family: 'Atkinson Hyperlegible'; font-weight: 400; font-size: 14px; color: var(--gris); margin-top: 6px; }
#a svg text { font-family: 'Atkinson Hyperlegible'; }
#a .fiche { border-left: 1px solid var(--filet); padding: 28px 26px; background: white; }
#a .fiche h4 { font-family: Overpass; font-size: 34px; font-weight: 800; margin: 0; }
#a .fiche .ss { color: var(--gris); margin: 4px 0 18px; font-size: 14px; line-height: 1.45; }
#a .trajets { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; font-family: Overpass; font-size: 15px; margin-bottom: 18px; }
#a .trajets b { font-weight: 800; }
#a .lieu { display: flex; gap: 8px; align-items: baseline; font-size: 14px; padding: 5px 0; border-top: 1px solid #EEF2F6; }
#a .lieu em { font-style: normal; color: var(--gris); font-size: 12.5px; margin-left: auto; white-space: nowrap; }
.pt { width: 9px; height: 9px; border-radius: 50%; display: inline-block; flex: none; transform: translateY(-1px); }

/* ---------------------------------------------------------------- B. tableau des départs */
#b { background: #0A2342; color: #fff; font-family: Overpass; }
#b .bandeau { display: flex; align-items: flex-end; justify-content: space-between; padding: 26px 36px 18px; border-bottom: 2px solid #1C3C66; }
#b .bandeau h3 { margin: 0; font-weight: 800; font-size: 30px; letter-spacing: -0.01em; }
#b .bandeau h3 small { display: block; font-weight: 400; font-size: 15px; color: #9FB6D3; margin-top: 4px; font-family: 'Atkinson Hyperlegible'; }
#b .horloge { font-family: 'Overpass Mono'; font-weight: 700; font-size: 54px; color: var(--rail); line-height: 1; }
#b .filtres { display: flex; gap: 8px; padding: 12px 36px; background: #0D2A4F; font-size: 13px; }
#b .filtres i { font-style: normal; border: 1px solid #2D5385; border-radius: 4px; padding: 4px 10px; color: #CFE0F5; }
#b .filtres i.on { background: var(--rail); color: #0A2342; border-color: var(--rail); font-weight: 600; }
#b table { width: 100%; border-collapse: collapse; }
#b th { text-align: left; font-weight: 600; font-size: 12px; color: #86A3C6; padding: 10px 14px 6px; }
#b td { padding: 0 14px; height: 38px; font-size: 17px; border-top: 1px solid #143259; white-space: nowrap; }
#b tr:nth-child(even) td { background: #0C284B; }
#b td.h { font-family: 'Overpass Mono'; font-weight: 700; color: var(--rail); font-size: 19px; width: 90px; }
#b td.dest { font-weight: 800; font-size: 19px; }
#b td.dest small { font-weight: 400; font-family: 'Atkinson Hyperlegible'; font-size: 13px; color: #9FB6D3; margin-left: 10px; }
#b td.m { font-family: 'Overpass Mono'; color: #CFE0F5; }
#b .voir { display: inline-flex; gap: 3px; vertical-align: middle; margin-right: 8px; }
#b .voir span { width: 6px; height: 14px; background: #2D5385; }
#b .voir span.p { background: #fff; }
#b .tag { font-family: 'Overpass Mono'; font-size: 12px; font-weight: 700; background: var(--rail); color: #0A2342; padding: 2px 6px; border-radius: 3px; margin-left: 10px; }
#b tr.ouvert td { background: #13365F !important; border-top: 2px solid var(--rail); }
#b tr.detail td { background: #13365F !important; height: auto; padding: 4px 14px 18px; white-space: normal; border-top: 0; }
#b .wagons { display: flex; gap: 6px; margin-top: 6px; }
#b .wagon { background: #0A2342; border: 1px solid #2D5385; border-radius: 6px 6px 3px 3px; padding: 8px 10px; font-family: 'Atkinson Hyperlegible'; font-size: 13px; width: 150px; line-height: 1.3; }
#b .wagon b { display: block; font-family: Overpass; font-size: 13px; margin-bottom: 3px; }
#b .trains { font-family: 'Overpass Mono'; font-size: 15px; color: #CFE0F5; }
#b .trains b { color: var(--rail); }

/* ---------------------------------------------------------------- C. affiches */
#c { background: #FFFFFF; padding: 26px 34px; }
#c .tete { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; }
#c .tete h3 { margin: 0; font-family: 'Big Shoulders Display'; font-weight: 900; font-size: 46px; line-height: .9; letter-spacing: .005em; }
#c .tete p { margin: 6px 0 0; color: var(--gris); font-size: 15px; }
#c .envies { display: flex; gap: 6px; }
#c .envies i { font-style: normal; font-size: 13px; padding: 5px 11px; border-radius: 99px; border: 1.5px solid var(--encre); }
#c .envies i.on { background: var(--encre); color: white; }
#c .grille { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; }
#c .affiche { border-radius: 4px; overflow: hidden; background: var(--fond); color: var(--texte); display: flex; flex-direction: column; height: 300px; position: relative; }
#c .affiche svg { display: block; width: 100%; height: 170px; }
#c .affiche .bas { padding: 10px 14px 12px; display: flex; flex-direction: column; flex: 1; }
#c .affiche h5 { margin: 0; font-family: 'Big Shoulders Display'; font-weight: 900; font-size: 34px; line-height: .92; }
#c .affiche .info { font-size: 13px; margin-top: auto; display: flex; justify-content: space-between; opacity: .92; }
#c .affiche .info b { font-family: Overpass; font-size: 15px; }
#c .affiche .profil { font-size: 12.5px; opacity: .85; margin-top: 3px; }
#c .affiche .decouvrir { position: absolute; top: 10px; right: 10px; background: var(--rail); color: var(--encre); font-family: Overpass; font-weight: 800; font-size: 12px; padding: 3px 8px; border-radius: 3px; }
#c .affiche.choisie { outline: 4px solid var(--rail); outline-offset: 3px; }
</style>
</head>
<body>
<div class="intro">
  <h1>Trois directions pour Échappées en train</h1>
  <p>Maquettes faites avec les vraies données : départ de Lyon Part-Dieu le samedi 12 décembre, après 8 h, moins de 2 h de train. Chacune change l'élément principal de l'écran, pas seulement les couleurs. Elles réutilisent aussi les résultats du livrable 3 (profil touristique de chaque gare, « pépites » à découvrir).</p>
</div>

<section class="direction">
  <h2>A. La carte en temps de train</h2>
  <p>La carte géographique est remplacée par une carte où la distance au centre est le <b>temps de trajet</b> et l'angle la vraie direction. Léa voit d'un coup ce qui est « à une heure » de chez elle. Les cercles concentriques remplacent les tranches de la liste actuelle ; la fiche de la destination reste à droite.</p>
  <div class="ecran" id="a"></div>
</section>

<section class="direction">
  <h2>B. Le tableau des départs</h2>
  <p>L'écran reprend le panneau d'affichage d'une gare : une ligne par destination, triée par heure de départ, avec l'heure d'arrivée, le temps de trajet et ce qu'il y a à voir. Ouvrir une ligne déplie la destination sur place, ses lieux à visiter présentés comme les voitures d'un train. Sobre, très lisible, et immédiatement reconnaissable.</p>
  <div class="ecran" id="b"></div>
</section>

<section class="direction">
  <h2>C. Les affiches de voyage</h2>
  <p>Chaque destination devient une petite affiche, dans l'esprit des affiches ferroviaires touristiques : un paysage en aplats de couleur qui dépend du profil touristique de la gare (montagne, patrimoine, terroir…), un grand titre, le temps de trajet. Le plus « tourisme » des trois, celui qui donne le plus envie ; la carte passe au second plan.</p>
  <div class="ecran" id="c"></div>
</section>
<div style="height:60px"></div>

<script>
const DATA = __DATA__;
const D = DATA.destinations;
const COUL_THEME = {"Musées & expositions":"#6B4C9A","Patrimoine":"#8A5A2B","Nature & panoramas":"#2F7D4F","Randonnées & balades":"#6E8B1E","Activités & loisirs":"#1F6FB2","Terroir & savoir-faire":"#9B2F4E","Événements":"#C77700"};
const duree = m => m < 60 ? `${m} min` : `${Math.floor(m/60)} h ${String(m%60).padStart(2,"0")}`;
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;");
const court = n => n.split(" - ")[0];
const annecy = D.find(d => d.nom === "Annecy");
const A = DATA.annecy;
const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/* ---------- A */
(() => {
  const W = 620, H = 760, cx = 300, cy = 445, R = 262, MAX = 120;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`;
  for (const m of [30, 60, 90, 120]) {
    const r = R * m / MAX;
    s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#C9D6E2" stroke-dasharray="${m === 60 || m === 120 ? "0" : "3 5"}"/>`;
    s += `<text x="${cx + 4}" y="${cy - r - 5}" font-size="12" fill="#7C8C9C" style="font-family:Overpass">${duree(m)}</text>`;
  }
  const pos = d => { const r = R * d.duree_min / MAX, a = d.cap * Math.PI / 180; return [cx + r * Math.sin(a), cy - r * Math.cos(a)]; };
  const [ax, ay] = pos(annecy);
  s += `<line x1="${cx}" y1="${cy}" x2="${ax}" y2="${ay}" stroke="#F2B705" stroke-width="6" stroke-linecap="round"/>`;
  const tri = [...D].sort((x, y) => y.visites_a_pied - x.visites_a_pied);
  for (const d of [...tri].reverse()) {
    const [x, y] = pos(d), r = 3 + Math.sqrt(d.visites_a_pied) * 1.05, sel = d === annecy;
    s += `<circle cx="${x}" cy="${y}" r="${r}" fill="${sel ? "#F2B705" : d.pepite ? "#fff" : "#17324D"}" stroke="${sel || d.pepite ? "#17324D" : "#fff"}" stroke-width="${sel ? 3 : d.pepite ? 2.5 : 1}" fill-opacity="${sel ? 1 : 0.88}"/>`;
  }
  const etiquettes = tri.filter(d => d.visites_a_pied >= 18 || d.pepite || d === annecy);
  for (const d of etiquettes) {
    const [x0, y0] = pos(d), r = 3 + Math.sqrt(d.visites_a_pied) * 1.05, droite = x0 >= cx - 10 && d !== annecy;
    const x = d === annecy ? x0 + r + 2 : x0, y = d === annecy ? y0 - r - 12 : y0;
    s += `<text x="${d === annecy ? x : x + (droite ? r + 5 : -r - 5)}" y="${y + 4}" font-size="${d === annecy ? 15 : 12.5}" font-weight="${d === annecy ? 700 : 400}" text-anchor="${droite ? "start" : "end"}" fill="#17324D" paint-order="stroke" stroke="#FBFCFD" stroke-width="4">${esc(court(d.nom))}${d.pepite ? " ★" : ""}</text>`;
  }
  s += `<circle cx="${cx}" cy="${cy}" r="9" fill="#17324D"/><circle cx="${cx}" cy="${cy}" r="4" fill="#F2B705"/>`;
  s += `<text x="${cx}" y="${cy + 26}" font-size="13" font-weight="700" text-anchor="middle" fill="#17324D" paint-order="stroke" stroke="#FBFCFD" stroke-width="4">Lyon Part Dieu</text>`;
  s += `<g font-size="12" fill="#5A6B7D"><circle cx="40" cy="712" r="7" fill="#17324D"/><text x="54" y="716">taille = lieux à visiter à pied</text><circle cx="245" cy="712" r="7" fill="#fff" stroke="#17324D" stroke-width="2.5"/><text x="259" y="716">★ pépite à découvrir (livrable 3)</text></g>`;
  s += `</svg>`;
  const lieux = A.lieux.slice(0, 6).map(l => `<div class="lieu"><span class="pt" style="background:${COUL_THEME[l.theme]}"></span>${esc(l.nom)}<em>${l.distance_m} m</em></div>`).join("");
  document.getElementById("a").innerHTML = `
    <div class="crit"><div class="marque">Échappées en train</div>
      <div class="champ"><span>Gare de départ</span><div>Lyon Part Dieu</div></div>
      <div class="champ"><span>Jour</span><div>samedi 12 décembre</div></div>
      <div class="champ"><span>Partir après</span><div>08:00</div></div>
      <div class="champ"><span>Temps de train maximum</span><div>2 h</div></div>
      <div class="champ"><span>Ce qui te tente</span><div class="pastilles" style="border:0;background:none;padding:0"><i>Musées</i><i>Patrimoine</i><i>Nature</i><i>Randonnées</i><i>Activités</i><i>Terroir</i><i>Événements</i></div></div>
    </div>
    <div class="centre"><h3>Où partir depuis<br>Lyon Part Dieu ?<small>${D.length} destinations en train direct, placées selon le temps de trajet (le nord en haut)</small></h3>${s}</div>
    <div class="fiche"><h4>Annecy</h4>
      <div class="ss">${duree(annecy.duree_min)} de train, ${pluriel(annecy.trains_jour, "train")} direct${annecy.trains_jour > 1 ? "s" : ""} dans la journée. ${annecy.visites_a_pied} lieux à visiter à pied. Surtout connue pour son patrimoine.</div>
      <div class="trajets"><span>Aller</span><span><b>${A.aller[0].depart}</b> → ${A.aller[0].arrivee}</span><span>Retour</span><span><b>${A.retour[A.retour.length - 1].depart}</b> → ${A.retour[A.retour.length - 1].arrivee}</span><span>Sur place</span><span><b>5 h 46</b></span></div>
      ${lieux}</div>`;
})();

/* ---------- B */
(() => {
  const rows = [...D].filter(d => d.visites_a_pied >= 3).sort((x, y) => x.depart.localeCompare(y.depart) || x.duree_min - y.duree_min).slice(0, 11);
  if (!rows.includes(annecy)) rows.splice(8, 1, annecy);
  rows.sort((x, y) => x.depart.localeCompare(y.depart));
  const barres = n => { const k = Math.min(8, Math.ceil(n / 10)); return `<span class="voir">${Array.from({length: 8}, (_, i) => `<span class="${i < k ? "p" : ""}"></span>`).join("")}</span>`; };
  let t = `<table><tr><th>Départ</th><th>Destination</th><th>Arrivée</th><th>Trajet</th><th>Trains</th><th>À voir à pied</th></tr>`;
  for (const d of rows) {
    const sel = d === annecy;
    t += `<tr class="${sel ? "ouvert" : ""}"><td class="h">${d.depart}</td><td class="dest">${esc(court(d.nom))}<small>${d.profil && d.profil !== "Offre limitée" ? esc(d.profil) : ""}</small>${d.pepite ? `<span class="tag">à découvrir</span>` : ""}</td><td class="m">${d.arrivee}</td><td class="m">${duree(d.duree_min)}</td><td class="m">${d.trains_jour}</td><td>${barres(d.visites_a_pied)}${d.visites_a_pied}</td></tr>`;
    if (sel) {
      const wag = A.lieux.slice(0, 6).map(l => `<div class="wagon" style="border-top:4px solid ${COUL_THEME[l.theme]}"><b>${esc(l.type_libelle)}</b>${esc(l.nom)}</div>`).join("");
      t += `<tr class="detail"><td></td><td colspan="5"><div class="trains" style="display:flex;gap:28px"><span>Allers ${A.aller.slice(0, 4).map(x => `<b>${x.depart}</b>`).join(" ")}</span><span>Retours ${A.retour.map(x => `<b>${x.depart}</b>`).join(" ")}</span><span style="color:#fff">5 h 46 sur place</span></div><div class="wagons">${wag}</div></td></tr>`;
    }
  }
  t += `</table>`;
  document.getElementById("b").innerHTML = `
    <div class="bandeau"><h3>Départs de Lyon Part Dieu<small>Samedi 12 décembre, trains directs vers l'Auvergne-Rhône-Alpes, moins de 2 h de trajet</small></h3><div class="horloge">08:00</div></div>
    <div class="filtres"><i class="on">Tout</i><i>Musées</i><i>Patrimoine</i><i>Nature</i><i>Randonnées</i><i>Activités</i><i>Terroir</i><i>Événements</i><span style="margin-left:auto;color:#86A3C6">Changer de gare, de jour ou d'heure</span></div>
    ${t}`;
})();

/* ---------- C */
(() => {
  const STYLE = {
    "Montagne et activités": {fond:"#1D4E6B", ciel:"#BFDCEB", texte:"#fff", motif:"montagne"},
    "Randonnée": {fond:"#2F5D3A", ciel:"#D6E8C9", texte:"#fff", motif:"collines"},
    "Patrimoine et villes historiques": {fond:"#7A2E2A", ciel:"#F3D9A4", texte:"#fff", motif:"toits"},
    "Métropole culturelle": {fond:"#23305E", ciel:"#F2B705", texte:"#fff", motif:"ville"},
    "Animation et événements": {fond:"#B8471E", ciel:"#FCE3B0", texte:"#fff", motif:"fanions"},
    "Villes vertes (parcs, culture)": {fond:"#3E6E2E", ciel:"#CFE6F2", texte:"#fff", motif:"arbres"},
    "Terroir et savoir-faire": {fond:"#5B2140", ciel:"#F6D7B8", texte:"#fff", motif:"vignes"},
    "Offre limitée": {fond:"#5A6B7D", ciel:"#DCE4EC", texte:"#fff", motif:"collines"},
  };
  const dessin = (st, i) => {
    const c = st.ciel, f = st.fond;
    let s = `<svg viewBox="0 0 300 170" preserveAspectRatio="xMidYMid slice"><rect width="300" height="170" fill="${c}"/>`;
    s += `<circle cx="${220 - i * 17 % 120}" cy="52" r="24" fill="#fff" opacity=".75"/>`;
    if (st.motif === "montagne") s += `<path d="M0 170 L70 60 L115 120 L170 40 L250 150 L300 110 L300 170Z" fill="${f}"/><path d="M170 40 L188 66 L176 62 L164 70 L156 60Z M70 60 L84 82 L72 78 L62 84Z" fill="#fff"/><rect y="150" width="300" height="20" fill="#7FB3CF"/>`;
    if (st.motif === "collines") s += `<path d="M0 120 Q80 70 160 115 T300 100 L300 170 L0 170Z" fill="${f}" opacity=".55"/><path d="M0 150 Q90 105 190 140 T300 135 L300 170 L0 170Z" fill="${f}"/>`;
    if (st.motif === "toits") s += `<path d="M0 170 L0 110 L30 90 L60 110 L60 170Z M60 170 L60 100 L80 100 L80 70 L95 40 L110 70 L110 100 L140 100 L140 170Z M140 170 L140 115 L175 85 L210 115 L210 170Z M210 170 L210 95 L255 95 L255 170Z M255 170 L255 120 L280 100 L300 120 L300 170Z" fill="${f}"/><rect x="225" y="108" width="10" height="14" fill="${c}"/><rect x="160" y="125" width="10" height="16" fill="${c}"/>`;
    if (st.motif === "ville") s += `<path d="M0 170 L0 120 L25 120 L25 95 L50 95 L50 130 L70 130 L70 70 L95 70 L95 130 L115 130 L115 100 Q140 60 165 100 L165 130 L185 130 L185 85 L210 85 L210 125 L240 125 L240 105 L265 105 L265 135 L300 135 L300 170Z" fill="${f}"/>`;
    if (st.motif === "fanions") s += `<path d="M0 140 Q150 100 300 140 L300 170 L0 170Z" fill="${f}"/><path d="M10 30 Q150 75 290 30" stroke="${f}" fill="none" stroke-width="2"/>` + Array.from({length: 9}, (_, k) => { const x = 25 + k * 30, y = 30 + Math.sin(k / 8 * Math.PI) * 22; return `<path d="M${x - 9} ${y} L${x + 9} ${y} L${x} ${y + 18}Z" fill="${["#F2B705", f, "#fff"][k % 3]}"/>`; }).join("");
    if (st.motif === "arbres") s += `<path d="M0 140 Q150 115 300 140 L300 170 L0 170Z" fill="${f}"/>` + [40, 95, 150, 215, 265].map((x, k) => `<rect x="${x - 3}" y="${100 + k % 2 * 8}" width="6" height="36" fill="${f}"/><circle cx="${x}" cy="${95 + k % 2 * 8}" r="${20 + k % 3 * 4}" fill="${f}"/>`).join("");
    if (st.motif === "vignes") s += `<path d="M0 100 Q150 70 300 95 L300 170 L0 170Z" fill="${f}" opacity=".35"/>` + Array.from({length: 7}, (_, k) => `<path d="M${-20 + k * 50} 170 Q${40 + k * 30} 120 ${150 + k * 12} 100" stroke="${f}" stroke-width="7" fill="none" stroke-dasharray="2 9" stroke-linecap="round"/>`).join("");
    return s + `</svg>`;
  };
  const choix = [...D].filter(d => d.profil && d.profil !== "Offre limitée").sort((x, y) => y.visites_a_pied - x.visites_a_pied);
  const vus = new Set(), cartes = [];
  for (const d of choix) { if (cartes.length < 8 && (!vus.has(d.profil) || cartes.length >= 5 || d === annecy)) { cartes.push(d); vus.add(d.profil); } }
  for (const p of D.filter(d => d.pepite)) if (!cartes.includes(p)) cartes.splice(7, 1, p);
  const html = cartes.map((d, i) => { const st = STYLE[d.profil] || STYLE["Offre limitée"]; return `<div class="affiche ${d === annecy ? "choisie" : ""}" style="--fond:${st.fond};--texte:${st.texte}">${dessin(st, i)}${d.pepite ? `<span class="decouvrir">À découvrir</span>` : ""}<div class="bas"><h5>${esc(court(d.nom))}</h5><div class="profil">${esc(d.profil)}</div><div class="info"><span><b>${duree(d.duree_min)}</b> de train</span><span><b>${d.visites_a_pied}</b> lieux à pied</span></div></div></div>`; }).join("");
  document.getElementById("c").innerHTML = `
    <div class="tete"><div><h3>Samedi, depuis Lyon Part Dieu</h3><p>${D.length} destinations en train direct, moins de 2 h de trajet, départ après 8 h</p></div>
    <div class="envies"><i class="on">Tout</i><i>Musées</i><i>Patrimoine</i><i>Nature</i><i>Randonnées</i><i>Terroir</i><i>Événements</i></div></div>
    <div class="grille">${html}</div>`;
})();
</script>
</body>
</html>
"""

(ICI / "propositions.html").write_text(PAGE.replace("__DATA__", json.dumps(donnees, ensure_ascii=False)))
print("ok")
