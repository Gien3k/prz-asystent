"use strict";

// Asystent regulaminów PRz: rozmowa, oś czasu stanu prawnego i panel podstawy prawnej.
// Treść z serwera trafia na stronę wyłącznie przez textContent (bez innerHTML).

const HISTORY_START = "2019-10-01";
const MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
  "października", "listopada", "grudnia"];
const STAGES = {
  analiza: () => "Czytam pytanie",
  wyszukiwanie: () => `Szukam przepisów obowiązujących ${polishDate(dayInput.value || todayIso())}`,
  odpowiedz: (data) => `Piszę odpowiedź na podstawie znalezionych przepisów (${data.przepisy})`,
  sprawdzanie: () => "Sprawdzam cytaty i liczby w przepisach",
};
const SCOPE = "Asystent zna regulaminy studiów, studiów podyplomowych, świadczeń dla studentów i Szkoły Doktorskiej, " +
  "statut, zasady i wysokość opłat, organizację roku akademickiego (sesje, przerwy), zasady rekrutacji na studia " +
  "i do Szkoły Doktorskiej, praktyk i prac dyplomowych, tryb nadawania stopni doktora i doktora habilitowanego, " +
  "regulamin i cenniki akademików, porozumienia Rektora z Samorządem o kwotach stypendiów (od roku 2024/2025), " +
  "zasady i stawki wyjazdów w programie Erasmus+, regulamin przeciwdziałania mobbingowi i dyskryminacji, regulaminy " +
  "pracy, wynagradzania i organizacyjny oraz ustawę o szkolnictwie wyższym i nauce z rozporządzeniami w sprawie studiów, " +
  "stypendiów ministra i wynagrodzenia profesora. Spraw spoza tych aktów (np. godzin otwarcia, cen w stołówce) w nich nie ma.";
const SVG = "http://www.w3.org/2000/svg";

const $ = (selector) => document.querySelector(selector);
const dayInput = $("#dzien");
const form = $("#formularz");
const field = $("#pytanie");
const sendButton = $("#zapytaj");
const statusLine = $("#status");
const thread = $("#watek");
const messages = $("#rozmowa");
const welcome = $("#wstep");
const newButton = $("#nowa");
const workspace = $("#obszar");
const panel = $("#panel");
const panelBody = $("#panel-tresc");
const panelSubtitle = $("#panel-podtytul");
const app = $(".app");
const sidebar = $("#historia");
const sidebarToggle = $("#przelacz-historie");
const chatList = $("#rozmowy");
const confirmDialog = $("#potwierdzenie");
const narrow = window.matchMedia("(max-width: 70rem)");
const SIDEBAR_KEY = "asystent.historia"; // tylko wygoda: czy historia ma być otwarta na szerokim ekranie
const MONTHS_NOMINATIVE = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
  "wrzesień", "październik", "listopad", "grudzień"];

const state = {
  turns: [], busy: false, count: 0, answers: new Map(), panelFor: null, opener: null,
  conversation: null, // rozmowa w historii (identyfikator z serwera po pierwszej odpowiedzi)
};

// --- pomocnicze ---

function todayIso() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function polishDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]} ${year} r.`;
}

function dayBefore(iso) {
  return new Date(Date.parse(iso) - 86400000).toISOString().slice(0, 10);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function icon(name) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

function announce(text) {
  statusLine.textContent = text;
}

function nearBottom() {
  return thread.scrollHeight - thread.scrollTop - thread.clientHeight < 120;
}

function scrollToBottom(smooth = true) {
  thread.scrollTo({ top: thread.scrollHeight, behavior: smooth ? "smooth" : "auto" });
}

// --- dzień stanu prawnego i oś czasu ---

function setDay(iso, { quiet = false } = {}) {
  dayInput.value = iso;
  timeline.update();
  if (!quiet) announce(`Kolejne odpowiedzi według stanu prawnego na ${polishDate(iso)}`);
}

const timeline = {
  root: $("#os"),
  start: 0,
  end: 0,
  needle: null,
  tip: null,

  async load() {
    try {
      const response = await fetch("/api/os-czasu");
      if (expired(response)) return;
      if (response.ok) this.render(await response.json());
    } catch {
      // Bez osi czasu strona działa dalej: dzień wybiera się polem daty.
    }
  },

  position(iso) {
    return ((Date.parse(iso) - this.start) / (this.end - this.start)) * 100;
  },

  render(data) {
    const today = data.dzis || todayIso();
    const groups = new Map();
    for (const marker of data.znaczniki) {
      if (!groups.has(marker.dzien)) groups.set(marker.dzien, []);
      groups.get(marker.dzien).push(marker);
    }
    const last = [...groups.keys(), today].sort().at(-1);
    // Margines przed pierwszym dniem historii, żeby jego znacznik nie leżał na krawędzi osi.
    this.start = Date.parse(data.od) - 60 * 86400000;
    this.end = Date.parse(last) + 200 * 86400000;

    for (let year = new Date(this.start).getUTCFullYear() + 1; year <= new Date(this.end).getUTCFullYear(); year += 1) {
      const tick = element("span", "timeline-year", String(year));
      tick.style.left = `${this.position(`${year}-01-01`)}%`;
      this.root.append(tick);
    }
    for (const [day, items] of groups) {
      const marker = element("button", "timeline-marker");
      marker.type = "button";
      marker.style.left = `${this.position(day)}%`;
      marker.dataset.future = String(day > today);
      const label = `${polishDate(day)}: ${[...new Set(items.map((item) => item.opis))].join("; ")}`;
      marker.setAttribute("aria-label", `${label}. Ustaw ten dzień.`);
      marker.addEventListener("click", (event) => {
        event.stopPropagation();
        setDay(day);
      });
      for (const show of ["mouseenter", "focus"]) marker.addEventListener(show, () => this.showTip(marker, label));
      for (const hide of ["mouseleave", "blur"]) marker.addEventListener(hide, () => this.hideTip());
      this.root.append(marker);
    }
    this.needle = element("span", "timeline-needle");
    this.tip = element("span", "timeline-tip");
    this.tip.hidden = true;
    this.root.append(this.needle, this.tip);
    this.root.addEventListener("click", (event) => {
      const box = this.root.getBoundingClientRect();
      const share = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
      const picked = new Date(this.start + share * (this.end - this.start)).toISOString().slice(0, 10);
      setDay(picked < HISTORY_START ? HISTORY_START : picked);
    });
    this.root.hidden = false;
    this.update();
  },

  update() {
    if (!this.needle) return;
    this.needle.style.left = `${Math.min(100, Math.max(0, this.position(dayInput.value || todayIso())))}%`;
  },

  showTip(marker, text) {
    this.tip.textContent = text;
    const left = parseFloat(marker.style.left);
    this.tip.style.left = `${Math.min(88, Math.max(12, left))}%`;
    this.tip.hidden = false;
  },

  hideTip() {
    this.tip.hidden = true;
  },
};

// --- pytanie i odpowiedź (zdarzenia SSE z /api/pytanie/strumien) ---

async function ask(question, { reply = false } = {}) {
  question = question.trim();
  if (!question) return;
  if (state.busy) {
    announce("Poczekaj na odpowiedź na poprzednie pytanie.");
    return;
  }
  state.busy = true;
  updateSend();
  welcome.hidden = true;
  newButton.hidden = false;
  const turn = addTurn(reply ? `Rocznik: ${question}` : question);
  const body = {
    pytanie: question, dzien: dayInput.value || todayIso(), historia: state.turns.slice(-4),
    rozmowa: state.conversation,
  };
  turn.day = body.dzien; // dzień zmieniony przed kolejnym pytaniem ma pierwszeństwo przed okresem z rozmowy
  try {
    const response = await fetch("/api/pytanie/strumien", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (expired(response)) return;
    if (!response.ok) {
      showFailure(turn, await failureText(response), question, reply);
      return;
    }
    await readEvents(response, (event, data) => handle(turn, question, event, data, reply));
  } catch {
    showFailure(turn, "Brak połączenia z serwerem. Sprawdź połączenie z internetem i spróbuj ponownie.", question, reply);
  } finally {
    state.busy = false;
    updateSend();
  }
}

// Sesja logowania wygasła: strona główna pokaże wtedy stronę logowania.
function expired(response) {
  if (response.status !== 401) return false;
  location.assign("/");
  return true;
}

async function failureText(response) {
  try {
    const detail = (await response.json()).detail;
    if (Array.isArray(detail)) return `Nie można wysłać pytania: ${detail.map((item) => item.msg).join("; ")}.`;
    if (typeof detail === "string") return detail;
  } catch {
    // odpowiedź bez JSON-a
  }
  return `Serwer nie przyjął pytania (błąd ${response.status}). Spróbuj ponownie za chwilę.`;
}

async function readEvents(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });
    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      let event = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (data) onEvent(event, JSON.parse(data));
    }
  }
}

function handle(turn, question, event, data, reply) {
  const pinned = nearBottom();
  if (event === "kolejka") {
    const text = data.przed > 0 ? `Pytanie czeka w kolejce. Przed nim: ${data.przed}` : "Zaczynam";
    turn.working.lastChild.textContent = text;
    announce(text);
  } else if (event === "etap") {
    const text = (STAGES[data.nazwa] || (() => "Pracuję nad odpowiedzią"))(data);
    turn.working.lastChild.textContent = text;
    if (data.nazwa === "wyszukiwanie") announce(`${text}…`);
  } else if (event === "szkic") {
    renderText(turn.text, data.tekst, null);
    turn.text.dataset.draft = "true";
  } else if (event === "odpowiedz") {
    renderAnswer(turn, data);
    state.turns.push({ pytanie: question, rodzaj: data.rodzaj, odpowiedz: data.tekst, dzien: turn.day });
    if (data.rozmowa) {
      state.conversation = data.rozmowa;
      chats.load(); // nowa rozmowa na liście albo przesunięta na górę
    }
    announce(data.rodzaj === "dopytanie" ? "Potrzebny rok rozpoczęcia studiów: wybierz go pod odpowiedzią." :
      "Odpowiedź gotowa.");
  } else if (event === "blad") {
    showFailure(turn, data.komunikat, question, reply);
  }
  if (pinned) scrollToBottom(event !== "szkic");
}

function addTurn(question) {
  state.count += 1;
  const id = state.count;
  const user = element("li", "message message-user");
  user.append(element("div", "bubble", question));

  const item = element("li", "message message-assistant");
  item.id = `odpowiedz-${id}`;
  const avatar = element("span", "avatar", "§");
  avatar.setAttribute("aria-hidden", "true");
  const body = element("div", "message-body");
  const working = element("p", "working");
  const dots = element("span", "dots");
  dots.setAttribute("aria-hidden", "true");
  dots.append(element("span"), element("span"), element("span"));
  working.append(dots, element("span", null, "Wysyłam pytanie"));
  const text = element("div", "answer-text");
  body.append(working, text);
  item.append(avatar, body);
  messages.append(user, item);
  scrollToBottom();
  return { id, item, user, body, working, text };
}

// Tekst odpowiedzi: akapity rozdzielone pustą linią, a linie zaczynające się od „- ” (albo „1.”) to punkty listy
// — tak asystent wymienia np. pozostałe warunki. Odwołania [n] stają się przyciskami.
const LIST_ITEM = /^\s*(?:[-–•*]|(\d+)[.)])\s+/;

function renderText(container, text, onReference) {
  container.replaceChildren();
  for (const paragraph of text.split(/\n{2,}/)) {
    let prose = [];
    let list = null;
    const endProse = () => {
      if (!prose.length) return;
      const node = element("p");
      renderInline(node, prose.join(" "), onReference);
      container.append(node);
      prose = [];
    };
    for (const line of paragraph.split("\n")) {
      if (!line.trim()) continue;
      const item = LIST_ITEM.exec(line);
      if (!item) {
        list = null;
        prose.push(line.trim());
        continue;
      }
      endProse();
      const tag = item[1] ? "OL" : "UL";
      if (!list || list.tagName !== tag) {
        list = element(tag.toLowerCase());
        container.append(list);
      }
      const point = element("li");
      renderInline(point, line.slice(item[0].length).trim(), onReference);
      list.append(point);
    }
    endProse();
  }
}

function renderInline(node, text, onReference) {
  let rest = text;
  const pattern = /\[(\d+(?:\s*,\s*\d+)*)\]/;
  let match;
  while ((match = pattern.exec(rest))) {
    node.append(document.createTextNode(rest.slice(0, match.index)));
    if (onReference) {
      for (const number of match[1].split(/\s*,\s*/)) {
        const button = element("button", "ref", number);
        button.type = "button";
        button.setAttribute("aria-label", `Pokaż przepis ${number}`);
        button.addEventListener("click", () => onReference(Number(number), button));
        node.append(button);
      }
    }
    rest = rest.slice(match.index + match[0].length);
  }
  node.append(document.createTextNode(rest));
}

function renderAnswer(turn, data) {
  turn.working.remove();
  turn.item.dataset.kind = data.rodzaj;
  delete turn.text.dataset.draft;
  state.answers.set(turn.id, { ...data, pytanie: data.pytanie_rozumiane || data.pytanie });

  const meta = element("p", "message-meta",
    `Stan prawny na ${data.dzien_slownie}${data.rocznik ? `, rocznik ${data.rocznik}` : ""}`);
  turn.body.prepend(meta);

  const numbers = new Set(data.podstawa.map((source) => source.numer));
  renderText(turn.text, data.tekst, (number, button) => {
    if (numbers.has(number)) openPanel(turn.id, number, button);
  });

  if (data.rodzaj === "odmowa") turn.text.append(element("p", "scope", SCOPE));
  if (data.rodzaj === "dopytanie") turn.body.append(cohortReplies());

  if (data.ostrzezenia.length) {
    const box = element("div", "callout callout-warning");
    box.setAttribute("role", "note");
    const list = element("ul");
    for (const warning of data.ostrzezenia) list.append(element("li", null, warning));
    box.append(icon("alert"), list);
    turn.body.append(box);
  }

  if (data.podstawa.length) {
    const section = element("section", "citations");
    const title = element("h3", "citations-title", "Podstawa prawna");
    title.id = `podstawa-${turn.id}`;
    section.setAttribute("aria-labelledby", title.id);
    const list = element("ul", "citation-list");
    for (const source of data.podstawa) {
      const item = element("li");
      item.append(citationCard(turn.id, source));
      list.append(item);
    }
    section.append(title, list);
    turn.body.append(section);
  }

  if (data.przyjeto.length) {
    const notes = element("div", "notes");
    const text = element("div");
    for (const note of data.przyjeto) text.append(element("p", null, note));
    notes.append(icon("info"), text);
    turn.body.append(notes);
  }

  if (data.rodzaj === "odpowiedz") turn.body.append(answerActions(data));
}

function citationCard(answerId, source) {
  const card = element("button", "citation");
  card.type = "button";
  card.dataset.answer = String(answerId);
  card.dataset.number = String(source.numer);
  if (source.przyszly) card.dataset.future = "true";
  card.setAttribute("aria-label", `Przepis ${source.numer}: ${source.naglowek}. Pokaż brzmienie.`);
  // Dwa wiersze z serwera: oznaczenie i dokument albo, dla fragmentu pliku bez paragrafów, nazwa pliku i dzieło.
  card.append(element("span", "citation-number", String(source.numer)),
    element("span", "citation-unit", source.tytul),
    element("span", "citation-doc", source.przyszly ? `${source.podtytul}, jeszcze nie obowiązuje` : source.podtytul));
  // Numer ustępu jest już w oznaczeniu karty: „„1. W roku…” → „„W roku…”.
  if (source.cytat) card.append(element("span", "citation-quote", `„${source.cytat.replace(/^\d+[a-z]?[.)]\s+/, "")}”`));
  card.addEventListener("click", () => openPanel(answerId, source.numer, card));
  return card;
}

function cohortReplies() {
  // Roczniki liczone od wybranego dnia stanu prawnego: rok akademicki zaczyna się 1 października.
  const [dayYear, dayMonth] = (dayInput.value || todayIso()).split("-").map(Number);
  const first = dayMonth >= 10 ? dayYear : dayYear - 1;
  const box = element("div", "replies");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Rok rozpoczęcia studiów");
  for (let year = first; year > first - 5; year -= 1) {
    const cycle = `${year}/${year + 1}`;
    const button = element("button", "reply", cycle);
    button.type = "button";
    button.addEventListener("click", () => ask(cycle, { reply: true }));
    box.append(button);
  }
  return box;
}

function answerActions(data) {
  const actions = element("div", "message-actions");
  const copy = element("button", "action");
  copy.type = "button";
  const label = element("span", null, "Kopiuj odpowiedź");
  copy.append(icon("copy"), label);
  copy.addEventListener("click", async () => {
    const sources = data.podstawa.map((source) => `[${source.numer}] ${source.naglowek}`).join("\n");
    const text = `${data.tekst}\n\nStan prawny na ${data.dzien_slownie}\n${sources ? `\nPodstawa prawna:\n${sources}` : ""}`;
    try {
      await navigator.clipboard.writeText(text);
      copy.replaceChildren(icon("check"), element("span", null, "Skopiowano"));
      setTimeout(() => copy.replaceChildren(icon("copy"), label), 2000);
    } catch {
      announce("Nie udało się skopiować odpowiedzi.");
    }
  });
  actions.append(copy);
  return actions;
}

function showFailure(turn, message, question, reply) {
  turn.working.remove();
  delete turn.text.dataset.draft;
  turn.item.dataset.kind = "blad";
  turn.text.replaceChildren(element("p", null, message));
  const retry = element("button", "reply", "Zadaj pytanie ponownie");
  retry.type = "button";
  retry.addEventListener("click", () => {
    turn.user.remove();
    turn.item.remove();
    ask(question, { reply });
  });
  const box = element("div", "replies");
  box.append(retry);
  turn.body.append(box);
  announce(message);
}

// --- panel podstawy prawnej ---

function openPanel(answerId, number, opener) {
  const data = state.answers.get(answerId);
  if (!data) return;
  if (state.panelFor !== answerId) {
    panelBody.replaceChildren(...data.podstawa.map((source) => renderSource(source)));
    panelBody.scrollTop = 0;
    panelSubtitle.textContent = data.pytanie;
    state.panelFor = answerId;
  }
  for (const card of document.querySelectorAll(".citation")) {
    card.setAttribute("aria-current",
      String(card.dataset.answer === String(answerId) && card.dataset.number === String(number)));
  }
  let active = null;
  for (const source of panelBody.querySelectorAll(".source")) {
    const isActive = source.dataset.number === String(number);
    source.dataset.active = String(isActive);
    if (isActive) active = source;
  }
  state.opener = opener || null;
  panel.hidden = false;
  workspace.dataset.panel = "open";
  requestAnimationFrame(() => {
    // "nearest": gdy wskazany przepis już widać, panel się nie przesuwa i nie ucina poprzedniego. W długiej tabeli
    // (opłaty) przewijamy do zaznaczonego wiersza, bo to on jest podstawą odpowiedzi.
    const row = active?.querySelector(".source-text:not(.clamped) tr[data-marked='true']");
    (row || active)?.scrollIntoView({ block: row ? "center" : "nearest", behavior: "smooth" });
    panel.focus({ preventScroll: true });
  });
}

function closePanel() {
  if (panel.hidden) return;
  panel.hidden = true;
  delete workspace.dataset.panel;
  for (const card of document.querySelectorAll(".citation[aria-current='true']")) card.setAttribute("aria-current", "false");
  state.opener?.focus();
}

function renderSource(source) {
  const article = element("article", "source");
  article.dataset.number = String(source.numer);

  const head = element("div", "source-head");
  const unit = element("h3", "source-unit", source.tytul);
  if (source.tytul.length > 40) unit.classList.add("source-unit-long"); // nazwa pliku zamiast „§ 5 ust. 1”
  head.append(element("span", "citation-number", String(source.numer)), element("p", "source-doc", source.podtytul),
    unit);
  article.append(head);

  article.append(element("span", source.przyszly ? "badge badge-future" : "badge", validityLabel(source)));

  const text = renderBody(source);
  article.append(text);
  if (source.cytat && !text.querySelector("mark, tr[data-marked='true']")) {
    article.append(element("p", "source-quote", `Cytowany fragment: „${source.cytat}”`));
  }

  const actions = element("div", "source-actions");
  if (source.tekst.length > 1200) {
    text.classList.add("clamped");
    // Długi przepis (np. tabela opłat) jest przycięty: podgląd przewijamy do zaznaczonego fragmentu.
    requestAnimationFrame(() => {
      const mark = text.querySelector("mark, tr[data-marked='true']");
      if (mark) text.scrollTop = mark.getBoundingClientRect().top - text.getBoundingClientRect().top - 32;
    });
    const more = element("button", "chip", "Pokaż całość");
    more.type = "button";
    more.addEventListener("click", () => {
      more.textContent = text.classList.toggle("clamped") ? "Pokaż całość" : "Zwiń";
    });
    actions.append(more);
  }
  if (source.pdf) {
    const page = /#page=(\d+)/.exec(source.pdf);
    actions.append(link(source.pdf, "file", page ? `Dokument PDF, s. ${page[1]}` : "Dokument PDF"));
  }
  if (source.zrodlo) {
    actions.append(link(source.zrodlo, "external", source.zrodlo.includes("isap.sejm.gov.pl") ? "Akt w ISAP" : source.zrodlo.includes("bip.prz.edu.pl") ? "Strona w BIP" : "Strona źródłowa"));
  }
  const history = element("button", "chip");
  history.type = "button";
  history.append(icon("history"), element("span", null, "Wcześniejsze brzmienia"));
  history.addEventListener("click", () => toggleHistory(article, source, history));
  actions.append(history);
  article.append(actions);
  return article;
}

// Treść przepisu z serwera (`bloki`): akapity i tabele, z zaznaczonym cytatem.
function renderBody(source) {
  const body = element("div", "source-text");
  const blocks = source.bloki || [{ typ: "tekst", tekst: source.tekst, zaznaczenia: [] }];
  for (const block of blocks) body.append(block.typ === "tabela" ? renderTable(block) : renderParagraph(block));
  return body;
}

function renderParagraph(block) {
  const node = element("p", "source-par");
  let position = 0;
  for (const [from, to] of block.zaznaczenia || []) {
    if (from < position) continue;
    node.append(document.createTextNode(block.tekst.slice(position, from)),
      element("mark", null, block.tekst.slice(from, to)));
    position = to;
  }
  node.append(document.createTextNode(block.tekst.slice(position)));
  return node;
}

const EMPTY_CELL = /^[-–—]$/;
const AMOUNT = /^\d[\d\s.,]*(?:\s?(?:zł|€|%|euro))?$/;

function renderTable(block) {
  const rows = block.wiersze;
  const width = Math.max(block.kolumny ? block.kolumny.length : 0,
    ...rows.map((row) => (row.komorki ? row.komorki.length : 1)));
  // Kolumna z samymi kwotami jest wyrównana do prawej, opisowa (np. „56 € na uczestnika”) do lewej.
  const numeric = Array.from({ length: width }, (_, place) => place > 0 && rows.every((row) => {
    const value = row.komorki ? row.komorki[place] : undefined;
    return value === undefined || EMPTY_CELL.test(value) || AMOUNT.test(value);
  }));
  const table = element("table", "source-table");
  if (block.kolumny) {
    const head = element("thead");
    const line = element("tr");
    block.kolumny.forEach((name, place) => {
      const cell = element("th", numeric[place] || place === 0 ? null : "table-text", name);
      cell.scope = "col";
      if (!name) cell.append(element("span", "visually-hidden", place === 0 ? "Pozycja" : "Wartość"));
      line.append(cell);
    });
    head.append(line);
    table.append(head);
  }
  const body = element("tbody");
  for (const row of rows) {
    const line = element("tr");
    if (row.zaznaczony) line.dataset.marked = "true";
    if (row.grupa !== undefined) {
      line.className = "table-group";
      const cell = element("th", null, row.grupa);
      cell.scope = "colgroup";
      cell.colSpan = width;
      line.append(cell);
    } else {
      row.komorki.forEach((value, place) => {
        if (place === 0) {
          const cell = element("th", null, value);
          cell.scope = "row";
          line.append(cell);
          return;
        }
        const empty = EMPTY_CELL.test(value);
        const cell = element("td", empty ? "table-empty" : numeric[place] ? null : "table-text", empty ? "—" : value);
        if (empty) cell.title = "brak";
        line.append(cell);
      });
    }
    body.append(line);
  }
  table.append(body);
  const wrap = element("div", "table-wrap");
  wrap.append(table);
  return wrap;
}

function link(href, iconName, text) {
  const anchor = element("a", "chip");
  anchor.href = href;
  anchor.target = "_blank";
  anchor.rel = "noopener";
  anchor.append(icon(iconName), element("span", null, text));
  return anchor;
}

function capitalize(text) {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}

function validityLabel(source) {
  if (!source.przyszly) return capitalize(source.obowiazywanie);
  // „JESZCZE NIE OBOWIĄZUJE: brzmienie po zmianie, obowiązuje od 1 stycznia 2027 r.” → krótko, bez powtórzeń.
  const start = /obowiązuje od (.+)$/.exec(source.obowiazywanie);
  return start ? `Zacznie obowiązywać ${start[1]}` : "Jeszcze nie obowiązuje";
}

async function toggleHistory(article, source, button) {
  const open = article.querySelector(".history");
  const label = button.querySelector("span");
  if (open) {
    open.remove();
    label.textContent = "Wcześniejsze brzmienia";
    return;
  }
  button.disabled = true;
  try {
    const query = new URLSearchParams({ dzielo: source.dzielo, jednostka: source.jednostka });
    const response = await fetch(`/api/przepis/historia?${query}`);
    if (expired(response)) return;
    const versions = response.ok ? await response.json() : [];
    const list = element("div", "history");
    const others = versions.filter((version) => version.tekst !== source.tekst || version.od !== source.od);
    if (!others.length) list.append(element("p", null, "Ten przepis nie miał innego brzmienia od 1 października 2019 r."));
    for (const version of others) {
      const item = element("div");
      const span = version.do ? `Od ${polishDate(version.od)} do ${polishDate(dayBefore(version.do))}`
        : `Od ${polishDate(version.od)}`;
      // Po zmianie numeracji pokazujemy ówczesny odpowiednik, a nie przepis, który wtedy miał ten numer.
      const moved = version.odpowiednik ? `, jako ${version.odpowiednik.oznaczenie}` : "";
      item.append(element("p", null, `${span}${moved}${version.przyszly ? " (jeszcze nie obowiązuje)" : ""}`),
        renderBody(version.odpowiednik || version));
      list.append(item);
    }
    article.append(list);
    label.textContent = "Ukryj wcześniejsze brzmienia";
  } catch {
    announce("Nie udało się wczytać wcześniejszych brzmień. Spróbuj ponownie.");
  } finally {
    button.disabled = false;
  }
}

// --- pole pytania i przyciski ---

function grow() {
  field.style.height = "auto";
  field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
  field.style.overflowY = field.scrollHeight > 160 ? "auto" : "hidden";
  updateSend();
}

function updateSend() {
  sendButton.disabled = state.busy || !field.value.trim();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = field.value;
  if (!question.trim()) {
    field.focus();
    return;
  }
  field.value = "";
  grow();
  ask(question);
});

field.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!state.busy) form.requestSubmit();
  }
});
field.addEventListener("input", grow);

for (const suggestion of document.querySelectorAll(".suggestion")) {
  suggestion.addEventListener("click", () => ask(suggestion.textContent));
}

$("#dzis").addEventListener("click", () => setDay(todayIso()));
dayInput.addEventListener("change", () => {
  if (!dayInput.value) dayInput.value = todayIso();
  if (dayInput.value < HISTORY_START) dayInput.value = HISTORY_START;
  setDay(dayInput.value);
});

$("#zamknij").addEventListener("click", closePanel);
$("#zaslona").addEventListener("click", () => {
  closePanel();
  if (narrow.matches && sidebarOpen()) setSidebar(false, { remember: false });
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || confirmDialog.open) return;
  if (narrow.matches && sidebarOpen()) {
    setSidebar(false, { remember: false });
    sidebarToggle.focus();
  } else {
    closePanel();
  }
});

// --- rozmowy: nowa i zapisana w historii ---

function startConversation() {
  state.turns = [];
  state.answers.clear();
  state.panelFor = null;
  state.conversation = null;
  closePanel();
  messages.replaceChildren();
  welcome.hidden = false;
  newButton.hidden = true;
  chats.render();
  announce("");
  if (narrow.matches) setSidebar(false, { remember: false });
  field.focus();
}

function waitForAnswer() {
  if (!state.busy) return false;
  announce("Poczekaj, aż pojawi się odpowiedź na bieżące pytanie.");
  return true;
}

async function openConversation(id) {
  if (waitForAnswer()) return;
  let data;
  try {
    const response = await fetch(`/api/rozmowy/${encodeURIComponent(id)}`);
    if (expired(response)) return;
    if (!response.ok) {
      announce("Nie udało się otworzyć rozmowy. Mogła zostać usunięta.");
      chats.load();
      return;
    }
    data = await response.json();
  } catch {
    announce("Brak połączenia z serwerem. Spróbuj ponownie.");
    return;
  }
  startConversation();
  state.conversation = id;
  let previous = null;
  for (const stored of data.tury) {
    const answer = stored.odpowiedz;
    const turn = addTurn(previous === "dopytanie" ? `Rocznik: ${stored.pytanie}` : stored.pytanie);
    turn.day = stored.dzien;
    renderAnswer(turn, answer);
    state.turns.push({ pytanie: stored.pytanie, rodzaj: answer.rodzaj, odpowiedz: answer.tekst, dzien: stored.dzien });
    previous = answer.rodzaj;
  }
  // Wybór rocznika ma sens tylko pod ostatnią odpowiedzią.
  const lastAnswer = messages.lastElementChild;
  for (const box of messages.querySelectorAll(".replies")) if (!lastAnswer?.contains(box)) box.remove();
  const last = data.tury.at(-1);
  if (last?.dzien) setDay(last.dzien, { quiet: true });
  welcome.hidden = true;
  newButton.hidden = false;
  chats.render();
  scrollToBottom(false);
  announce(`Otwarta rozmowa: ${data.tytul}`);
}

function dayGroup(iso) {
  const when = new Date(iso);
  const day = new Date(when);
  day.setHours(0, 0, 0, 0);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const days = Math.round((today - day) / 86400000);
  if (days <= 0) return "Dziś";
  if (days === 1) return "Wczoraj";
  if (days < 7) return "Ostatnie 7 dni";
  if (days < 30) return "Ostatnie 30 dni";
  return `${capitalize(MONTHS_NOMINATIVE[when.getMonth()])} ${when.getFullYear()}`;
}

const chats = {
  enabled: false,
  items: [],

  async load() {
    if (!this.enabled) return;
    try {
      const response = await fetch("/api/rozmowy");
      if (expired(response)) return;
      if (response.ok) {
        this.items = await response.json();
        this.render();
      }
    } catch {
      // lista zostaje bez zmian; spróbujemy przy następnej odpowiedzi
    }
  },

  render() {
    if (!this.enabled) return;
    chatList.replaceChildren();
    if (!this.items.length) {
      chatList.append(element("p", "sidebar-empty", "Tu pojawią się Twoje rozmowy."));
      return;
    }
    const groups = new Map();
    for (const item of this.items) {
      const label = dayGroup(item.zmieniono);
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(item);
    }
    for (const [label, items] of groups) {
      const section = element("section", "chat-group");
      const list = element("ul", "chat-list");
      for (const item of items) list.append(this.row(item));
      section.append(element("h3", "chat-group-title", label), list);
      chatList.append(section);
    }
  },

  row(item) {
    const row = element("li", "chat");
    const current = item.id === state.conversation;
    if (current) row.dataset.current = "true";
    const open = element("button", "chat-open");
    open.type = "button";
    open.title = item.tytul;
    if (current) open.setAttribute("aria-current", "page");
    open.append(element("span", "chat-title", item.tytul));
    open.addEventListener("click", () => openConversation(item.id));
    const remove = element("button", "icon-button chat-delete");
    remove.type = "button";
    remove.title = "Usuń rozmowę";
    remove.setAttribute("aria-label", `Usuń rozmowę: ${item.tytul}`);
    remove.append(icon("trash"));
    remove.addEventListener("click", () => this.confirm(row, item));
    row.append(open, remove);
    return row;
  },

  // Potwierdzenie w miejscu wiersza: „Usunąć tę rozmowę? [Usuń] [Anuluj]”.
  confirm(row, item) {
    const kept = [...row.childNodes];
    const box = element("div", "chat-confirm");
    const yes = element("button", "button button-danger button-small", "Usuń");
    yes.type = "button";
    const no = element("button", "button button-ghost button-small", "Anuluj");
    no.type = "button";
    box.append(element("span", null, "Usunąć tę rozmowę?"), yes, no);
    row.replaceChildren(box);
    no.addEventListener("click", () => {
      row.replaceChildren(...kept);
      kept[1].focus();
    });
    yes.addEventListener("click", () => this.remove(item.id));
    yes.focus();
  },

  async remove(id) {
    try {
      const response = await fetch(`/api/rozmowy/${encodeURIComponent(id)}`, { method: "DELETE" });
      if (expired(response)) return;
    } catch {
      announce("Nie udało się usunąć rozmowy. Spróbuj ponownie.");
      return;
    }
    this.items = this.items.filter((item) => item.id !== id);
    if (id === state.conversation && !state.busy) startConversation();
    this.render();
    announce("Rozmowa usunięta.");
    $("#nowa-rozmowa").focus();
  },

  async clear() {
    try {
      const response = await fetch("/api/rozmowy", { method: "DELETE" });
      if (expired(response)) return;
      if (!response.ok) throw new Error(String(response.status));
    } catch {
      announce("Nie udało się usunąć historii. Spróbuj ponownie.");
      return;
    }
    this.items = [];
    if (!state.busy) startConversation();
    this.render();
    announce("Historia rozmów usunięta.");
  },
};

function sidebarWanted() {
  try {
    return localStorage.getItem(SIDEBAR_KEY) !== "0";
  } catch {
    return true;
  }
}

function sidebarOpen() {
  return workspace.dataset.sidebar === "open";
}

// Zwinięta historia zostaje w układzie (animacja), ale jest niedostępna dla klawiatury i czytników ekranu.
function setSidebar(open, { remember = true } = {}) {
  sidebar.inert = !open;
  workspace.dataset.sidebar = open ? "open" : "closed";
  app.dataset.sidebar = workspace.dataset.sidebar;
  sidebarToggle.setAttribute("aria-expanded", String(open));
  if (remember && !narrow.matches) {
    try {
      localStorage.setItem(SIDEBAR_KEY, open ? "1" : "0");
    } catch {
      // bez pamięci przeglądarki historia po prostu otwiera się domyślnie
    }
  }
}

newButton.addEventListener("click", () => {
  if (!waitForAnswer()) startConversation();
});
$("#nowa-rozmowa").addEventListener("click", () => {
  if (!waitForAnswer()) startConversation();
});
sidebarToggle.addEventListener("click", () => {
  const open = !sidebarOpen();
  setSidebar(open);
  if (open && narrow.matches) (sidebar.querySelector(".chat-open[aria-current]") || $("#nowa-rozmowa")).focus();
});
narrow.addEventListener("change", () => {
  if (!chats.enabled) return;
  // Zmiana układu (kolumna ↔ wysuwany panel) bez animacji, potem animacje wracają.
  delete workspace.dataset.ready;
  setSidebar(!narrow.matches && sidebarWanted(), { remember: false });
  requestAnimationFrame(() => requestAnimationFrame(() => {
    workspace.dataset.ready = "true";
  }));
});
$("#usun-historie").addEventListener("click", () => {
  confirmDialog.returnValue = "";
  confirmDialog.showModal();
});
confirmDialog.addEventListener("close", () => {
  if (confirmDialog.returnValue === "usun") chats.clear();
});

const maxDay = new Date();
maxDay.setFullYear(maxDay.getFullYear() + 3);
dayInput.max = maxDay.toISOString().slice(0, 10);
setDay(todayIso(), { quiet: true });
updateSend();
timeline.load();
fetch("/api/stan").then((response) => response.json()).then((status) => {
  $("#wyloguj").hidden = !status.logowanie;
  if (status.historia) {
    chats.enabled = true;
    $("#historia-dni").textContent = String(status.historia_dni);
    sidebarToggle.hidden = false;
    sidebar.hidden = false;
    setSidebar(!narrow.matches && sidebarWanted(), { remember: false });
    requestAnimationFrame(() => requestAnimationFrame(() => {
      workspace.dataset.ready = "true";
    }));
    chats.render();
    chats.load();
  }
}).catch(() => {});
