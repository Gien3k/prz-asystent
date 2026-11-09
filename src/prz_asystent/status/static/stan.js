// Stan danych: pobiera /api/stan i rysuje podsumowanie oraz sekcje A–F. Tekst wstawiany wyłącznie przez textContent.
"use strict";

const $ = (selector) => document.querySelector(selector);
const LABEL = { jest: "jest", czesciowo: "częściowo", brak: "brak", nieznane: "sekcja nieustalona", link: "tylko link", pominiete: "pominięte" };
const number = (value) => Number(value || 0).toLocaleString("pl-PL");
let state = null;
let faculty = "";

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function dot(status) {
  const node = element("i", `dot ${status}`);
  node.setAttribute("role", "img");
  node.setAttribute("aria-label", LABEL[status] || status);
  node.title = LABEL[status] || status;
  return node;
}

function stateCell(status, text) {
  const cell = element("td");
  const wrap = element("span", "state");
  wrap.append(dot(status), element("span", null, text ?? LABEL[status]));
  cell.append(wrap);
  return cell;
}

function statusOf(have, need) {
  if (need && have >= need) return "jest";
  return have ? "czesciowo" : "brak";
}

function bar(have, need) {
  const node = element("div", "bar");
  const fill = element("span");
  const share = need ? Math.min(1, have / need) : 0;
  fill.style.width = `${(share * 100).toFixed(1)}%`;
  if (share > 0 && share < 1) node.classList.add("part");
  node.append(fill);
  node.setAttribute("role", "progressbar");
  node.setAttribute("aria-valuemin", "0");
  node.setAttribute("aria-valuemax", String(need));
  node.setAttribute("aria-valuenow", String(have));
  return node;
}

function link(url, text) {
  if (!url || !/^https?:\/\//.test(url)) return element("span", "muted", url || "—");
  // Bez tekstu (undefined) — adres bez protokołu; pusty tekst — link tylko na znaczniku dodanym przez wywołującego.
  const anchor = element("a", null, text === undefined ? url.replace(/^https?:\/\//, "") : text);
  anchor.href = url;
  anchor.rel = "noopener noreferrer";
  anchor.target = "_blank";
  return anchor;
}

const SECTION = { akty: "#akty", programy: "#programy", plany: "#kierunki", karty: "#kierunki", efekty: "#kierunki",
  wydzialy: "#wydzialy", integracje: "#integracje" };

function renderLedger(rows) {
  const list = $("#ledger");
  list.replaceChildren();
  for (const row of rows) {
    const item = element("li", "ledger-row");
    const label = element("div", "ledger-label");
    const anchor = element("a", null, row.etykieta);
    anchor.href = SECTION[row.klucz] || "#";
    label.append(anchor, element("span", "ledger-unit", row.jednostka));
    const count = element("div", "ledger-count");
    count.append(element("strong", null, number(row.mamy)), document.createTextNode(` z ${number(row.potrzeba)}`));
    const pct = row.potrzeba ? Math.floor((100 * row.mamy) / row.potrzeba) : 0;
    count.append(element("span", "pct", `${pct}%`));
    item.append(label, bar(row.mamy, row.potrzeba), count);
    list.append(item);
  }
}

function renderActs(acts) {
  const info = acts.korpus || {};
  $("#akty-note").textContent = info.dokumenty
    ? `Korpus: ${number(info.dokumenty)} dokumentów, ${number(info.brzmienia)} brzmień przepisów, w tym ` +
      `${number(info.obowiazujace)} obowiązujących dziś. Baza zmieniona ${formatTime(info.zmieniono)}.` +
      (acts.do_weryfikacji ? ` Nowe akty do przejrzenia: ${acts.do_weryfikacji} (corpus/do_weryfikacji.yaml).` :
        " Nowych aktów do przejrzenia nie ma.")
    : "Brak bazy data/korpus.sqlite — uruchom budowę korpusu.";
  const missing = $("#akty-brak tbody");
  missing.replaceChildren();
  for (const act of acts.brakuje) {
    const row = element("tr");
    row.append(stateCell(act.status), element("td", null, act.nazwa), element("td", "muted", act.po_co || ""));
    const source = element("td");
    source.append(link(act.zrodlo));
    row.append(source);
    missing.append(row);
  }
  const have = $("#akty-mamy tbody");
  have.replaceChildren();
  for (const work of acts.mamy) {
    const row = element("tr");
    row.append(stateCell(work.status, ""), element("td", null, work.tytul),
      element("td", "num", number(work.dokumenty)), element("td", "num", number(work.obowiazujace)),
      element("td", "muted", work.najnowszy_akt ? formatDate(work.najnowszy_akt) : "—"));
    have.append(row);
  }
  // Dzieła korpusu z dokumentami (bez wykazu formularzy, który liczy się do aktów, ale jest w magazynie studiów).
  const inCorpus = acts.mamy.filter((act) => act.status === "jest").length;
  $("#akty-mamy-summary").textContent = `Są w korpusie: ${inCorpus} z ${acts.mamy.length} dzieł`;
}

function renderPrograms(programs) {
  const body = $("#programy-cykle tbody");
  body.replaceChildren();
  for (const cycle of programs.cykle) {
    const row = element("tr");
    const coverage = element("td");
    const wrap = element("div", "inline-bar");
    wrap.append(bar(cycle.pokryte, cycle.potrzebne), element("span", null, `${cycle.pokryte} z ${cycle.potrzebne}`));
    coverage.append(wrap);
    row.append(stateCell(cycle.status), element("td", null, cycle.cykl), element("td", "muted", cycle.posiedzenia),
      element("td", "num", number(cycle.programy)), coverage);
    body.append(row);
  }
  const skipped = $("#pominiete");
  skipped.replaceChildren(...programs.pominiete.map((text) => element("li", null, text)));
  $("#pominiete-summary").textContent = `Pominięte pliki uchwał (skany bez tekstu): ${programs.pominiete.length}`;
  $("#pominiete-fold").hidden = !programs.pominiete.length;
  const covered = programs.pokryte_z_krk || [];
  $("#pokryte-krk").replaceChildren(...covered.map((text) => element("li", null, text)));
  const skippedVariants = programs.cykle.reduce((sum, cycle) => sum + (cycle.pominiete_krk || 0), 0);
  $("#krk-summary").textContent = `Pominięte (decyzja — pokryte z KRK): ${skippedVariants} wariantów bez danych ` +
    `z uchwały z tekstem (skan albo uchwała spoza posiedzeń) przy komplecie planów i kart z KRK`;
  $("#krk-fold").hidden = !covered.length;
}

const CYCLES = ["2023", "2024", "2025", "2026"];

function cycleCell(entry) {
  const cell = element("td");
  if (!entry) {
    cell.className = "cell-off";
    cell.textContent = "—";
    cell.title = "w tym cyklu nie studiuje żaden rocznik tego kierunku";
    return cell;
  }
  const box = element("div", "cell");
  const krk = entry.bip_pominiete || 0;  // warianty bez uchwały z tekstem, pokryte z KRK (decyzja)
  for (const [what, have, need] of [["plany", entry.bloki_pobrane, entry.bloki], ["karty", entry.karty_pobrane, entry.karty],
    ["BIP", entry.bip_pobrane, entry.bip - krk]]) {
    const line = element("div", "cell-line");
    const mark = what === "BIP" && krk && !need ? dot("pominiete") : dot(statusOf(have, need));
    line.append(mark, element("span", "what", what), element("span", "count", `${number(have)}/${number(need)}`));
    if (what === "BIP" && krk) {
      // Krótko, żeby nie zawijać wąskiej komórki; pełny opis w podpowiedzi.
      line.querySelector(".count").textContent += ` +${krk}`;
      line.title = `${krk} wariantów bez uchwały z tekstem — pokryte planami i kartami z KRK (decyzja)`;
    }
    box.append(line);
  }
  cell.append(box);
  return cell;
}

function renderMatrix(krk) {
  const body = $("#matrix tbody");
  body.replaceChildren();
  const sums = krk.sumy;
  const spis = krk.spis.map((item) => `${item.cykl} (${formatDate(item.pobrano)})`).join(", ");
  $("#krk-note").textContent = krk.kierunki.length
    ? `Spis publicznego KRK: ${spis}. Do pobrania ${number(sums.bloki)} planów bloków i ${number(sums.karty)} kart ` +
      `(przedmiot, cykl) dla roczników, które teraz studiują. ` +
      (krk.magazyn ? "Magazyn studiów: data/studia.sqlite." : "Magazynu studiów (data/studia.sqlite) jeszcze nie ma.")
    : "Brak spisu KRK — uruchom: python -I -m prz_asystent.studia spis";
  if (!krk.kierunki.length) {
    const row = element("tr", "empty-row");
    const cell = element("td", null, "Brak danych");
    cell.colSpan = 7;
    row.append(cell);
    body.append(row);
  }
  for (const programme of krk.kierunki) {
    const row = element("tr");
    row.dataset.faculty = programme.wydzial;
    row.dataset.name = `${programme.kierunek} ${programme.kod}`.toLowerCase();
    const name = element("td", "programme", programme.kierunek);
    name.append(element("span", "faculty", `${programme.wydzial}, kod ${programme.kod}`));
    row.append(name, element("td", "muted", programme.warianty.join(", ")));
    for (const year of CYCLES) row.append(cycleCell(programme.cykle[year]));
    row.append(stateCell(programme.zagadnienia ? "jest" : "brak"));
    body.append(row);
  }
  renderChips(krk.kierunki);
  applyFilter();
}

function renderChips(programmes) {
  const chips = $("#chips");
  const faculties = [...new Set(programmes.map((item) => item.wydzial))].sort((a, b) => a.localeCompare(b, "pl"));
  chips.replaceChildren();
  for (const value of ["", ...faculties]) {
    const chip = element("button", "chip", value || "Wszystkie");
    chip.type = "button";
    chip.setAttribute("aria-pressed", String(value === faculty));
    chip.addEventListener("click", () => {
      faculty = value;
      chips.querySelectorAll(".chip").forEach((node) => node.setAttribute("aria-pressed", String(node === chip)));
      applyFilter();
    });
    chips.append(chip);
  }
}

function applyFilter() {
  const query = $("#search").value.trim().toLowerCase();
  for (const row of $("#matrix tbody").querySelectorAll("tr[data-name]")) {
    const visible = (!faculty || row.dataset.faculty === faculty) && (!query || row.dataset.name.includes(query));
    row.classList.toggle("hidden", !visible);
  }
}

function renderFaculties(data) {
  const head = $("#wydzialy-grid thead");
  const headRow = element("tr");
  headRow.append(element("th", null, "Wydział"));
  for (const category of data.kategorie) {
    const th = element("th", null, category.nazwa);
    th.scope = "col";
    th.title = `Do bazy jako: ${category.do_bazy}`;
    headRow.append(th);
  }
  head.replaceChildren(headRow);
  const body = $("#wydzialy-grid tbody");
  body.replaceChildren();
  for (const faculty of data.wiersze) {
    const row = element("tr");
    const name = element("th");
    name.scope = "row";
    name.append(link(faculty.strona, faculty.skrot));
    name.title = faculty.nazwa;
    row.append(name);
    for (const category of data.kategorie) {
      const cell = faculty.sekcje[category.klucz];
      const td = element("td");
      const mark = dot(cell.status);
      if (cell.link) {
        const anchor = link(cell.link, "");
        anchor.append(mark);
        anchor.setAttribute("aria-label", `${category.nazwa}, ${faculty.skrot}: ${LABEL[cell.status]} — otwórz stronę`);
        td.append(anchor);
      } else {
        td.append(mark);
      }
      if (cell.dokumenty) td.append(element("span", "muted", ` ${cell.dokumenty}`));
      if (cell.uwagi) td.title = cell.uwagi;
      row.append(td);
    }
    body.append(row);
  }
}

function renderList(selector, items) {
  const list = $(selector);
  list.replaceChildren();
  for (const item of items) {
    const entry = element("li");
    entry.append(dot(item.status), element("span", null, item.nazwa));
    if (item.uwagi) entry.append(element("span", "detail", item.uwagi));
    list.append(entry);
  }
}

function formatDate(value) {
  if (!value) return "—";
  const [year, month, day] = value.slice(0, 10).split("-");
  return `${day}.${month}.${year}`;
}

function formatTime(value) {
  if (!value) return "—";
  return `${formatDate(value)}, ${value.slice(11, 16)}`;
}

async function load() {
  const button = $("#refresh");
  button.disabled = true;
  $("#stamp").textContent = "Liczę…";
  try {
    const response = await fetch("/api/stan", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state = await response.json();
    renderLedger(state.podsumowanie);
    renderActs(state.akty);
    renderPrograms(state.programy);
    renderMatrix(state.krk);
    renderFaculties(state.wydzialy);
    renderList("#integracje-list", state.integracje);
    renderList("#poza-list", state.poza_krk);
    $("#stamp").textContent = `Policzono ${formatTime(state.policzono)}`;
  } catch (error) {
    $("#stamp").textContent = `Nie udało się policzyć stanu (${error.message}).`;
  } finally {
    button.disabled = false;
  }
}

$("#refresh").addEventListener("click", load);
$("#search").addEventListener("input", applyFilter);
load();
