"use strict";

// Asystent regulaminów PRz: rozmowa, oś czasu stanu prawnego i panel podstawy prawnej.
// Treść z serwera trafia na stronę wyłącznie przez textContent (bez innerHTML).

const HISTORY_START = "2019-10-01";
const MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
  "października", "listopada", "grudnia"];
const STAGES = {
  analiza: () => "Czytam pytanie",
  wyszukiwanie: (data) => (data.okresy > 1 ? `Szukam przepisów dla ${data.okresy} porównywanych okresów`
    : `Szukam przepisów obowiązujących ${data.dzien || polishDate(dayInput.value || todayIso())}`),
  odpowiedz: (data) => `Piszę szkic odpowiedzi na podstawie znalezionych przepisów (${data.przepisy})`,
  sprawdzanie: () => "Sprawdzam cytaty i liczby w przepisach",
  poprawka: () => "Poprawiam odpowiedź po sprawdzeniu",
};
// Etap ze strumienia → krok rozumowania, który go zamyka (zdarzenie „krok”).
const STEP_OF_STAGE = { analiza: "analiza", wyszukiwanie: "wyszukiwanie", odpowiedz: "szkic", sprawdzanie: "kontrola",
  poprawka: "poprawka" };
const STEP_TITLES = { analiza: "Analiza pytania", wyszukiwanie: "Wyszukiwanie przepisów", szkic: "Szkic odpowiedzi",
  kontrola: "Sprawdzenie cytatów i liczb", poprawka: "Poprawka" };
const MARKERS = /\s*\[\d+(?:\s*,\s*\d+)*\]/g; // odwołania [n] szkicu: numery z listy dla modelu, nie z kart
const PERIOD_TAG = /\s*\(okres porównania:[^)]*\)/g; // oznaczenie z listy przepisów przepisane do szkicu porównania
const SCOPE = "Asystent zna regulaminy studiów, studiów podyplomowych, świadczeń dla studentów i Szkoły Doktorskiej, " +
  "statut, zasady i wysokość opłat, organizację roku akademickiego (sesje, przerwy), zasady rekrutacji na studia " +
  "i do Szkoły Doktorskiej, praktyk i prac dyplomowych, tryb nadawania stopni doktora i doktora habilitowanego, " +
  "regulamin i cenniki akademików, porozumienia Rektora z Samorządem o kwotach stypendiów (od roku 2024/2025), " +
  "zasady i stawki wyjazdów w programie Erasmus+, regulamin przeciwdziałania mobbingowi i dyskryminacji, regulaminy " +
  "pracy, wynagradzania i organizacyjny oraz ustawę o szkolnictwie wyższym i nauce z rozporządzeniami w sprawie studiów, " +
  "stypendiów ministra i wynagrodzenia profesora. Spraw spoza tych aktów (np. godzin otwarcia, cen w stołówce) w nich nie ma.";
const INSTANT_PAUSE_MS = 900; // chwila przed odpowiedzią z samych danych na pytanie wpisane z klawiatury
const ACTION_PAUSE_MS = 0; // kliknięcie przełącznika, wariantu, podpowiedzi: przełączenie natychmiast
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
// Ograniczony ruch: odpowiedź i karty pojawiają się od razu, bez pisania słowo po słowie i bez animacji.
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
const SIDEBAR_KEY = "asystent.historia"; // tylko wygoda: czy historia ma być otwarta na szerokim ekranie
const MONTHS_NOMINATIVE = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
  "wrzesień", "październik", "listopad", "grudzień"];

const state = {
  turns: [], busy: false, count: 0, answers: new Map(), panelFor: null, opener: null,
  conversation: null, // rozmowa w historii (identyfikator z serwera po pierwszej odpowiedzi)
  dialog: null, // stan rozmowy z ostatniej odpowiedzi (`stan`): odsyłany z kolejnym pytaniem
};
const contextBar = $("#kontekst");
const contextText = $("#kontekst-tekst");
const contextBack = $("#kontekst-powrot");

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

// Najwięcej dni w podpowiedzi połączonego znacznika; pozostałe jako „i N innych dni”.
const TIP_DAYS = 6;

function otherDays(count) {
  if (count === 1) return "inny dzień";
  const few = count % 10 >= 2 && count % 10 <= 4 && (count % 100 < 10 || count % 100 >= 20);
  return few ? "inne dni" : "innych dni"; // „i 2 inne dni”, „i 5 innych dni”, „i 22 inne dni”
}

const timeline = {
  root: $("#os"),
  start: 0,
  end: 0,
  needle: null,
  tip: null,
  days: [], // dni znaczników: { day, labels, future }
  markers: [],
  drawnWidth: 0,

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
    this.days = [...groups].map(([day, items]) => ({
      day, labels: [...new Set(items.map((item) => item.opis))], future: day > today,
    })).sort((a, b) => a.day.localeCompare(b.day));
    this.needle = element("span", "timeline-needle");
    this.tip = element("span", "timeline-tip");
    this.tip.hidden = true;
    this.root.append(this.needle, this.tip);
    this.drawMarkers();
    // Znaczniki zależą od szerokości osi (łączenie bliskich): od nowa przy zmianie szerokości okna albo panelu.
    if ("ResizeObserver" in window) new ResizeObserver(() => requestAnimationFrame(() => this.drawMarkers())).observe(this.root);
    else window.addEventListener("resize", () => requestAnimationFrame(() => this.drawMarkers()));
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

  // Znaczniki dni, które przy obecnej szerokości osi stałyby bliżej niż średnica kropki z obwódką i 2 px odstępu,
  // łączymy w jeden (jak na stronie logowania): zawsze najbardziej nachodzącą parę sąsiadów, aż żadna nie nachodzi.
  // Połączony stoi w średnim położeniu swoich dni, kliknięty ustawia najpóźniejszy z nich (stan po tych zmianach),
  // a podpowiedź wymienia dni z opisami. Przyszły (fioletowy) tylko wtedy, gdy wszystkie jego dni są przyszłe.
  drawMarkers() {
    const width = this.root.clientWidth;
    if (!width || width === this.drawnWidth) return; // oś ukryta (telefon) albo bez zmiany szerokości
    this.drawnWidth = width;
    const probe = element("span", "timeline-marker");
    probe.style.visibility = "hidden";
    this.root.append(probe);
    const ring = parseFloat(getComputedStyle(probe).getPropertyValue("--ring")) || 0;
    const need = probe.offsetWidth + 2 * ring + 2;
    probe.remove();

    let groups = this.days.map((item) => ({ items: [item], x: (this.position(item.day) / 100) * width }));
    for (;;) {
      let worst = 0;
      let deficit = 0;
      for (let i = 1; i < groups.length; i += 1) {
        const missing = need - (groups[i].x - groups[i - 1].x);
        if (missing > deficit) {
          deficit = missing;
          worst = i;
        }
      }
      if (!worst) break;
      const items = [...groups[worst - 1].items, ...groups[worst].items];
      const x = items.reduce((sum, item) => sum + (this.position(item.day) / 100) * width, 0) / items.length;
      groups.splice(worst - 1, 2, { items, x });
    }

    for (const marker of this.markers) marker.remove();
    this.markers = groups.map((group) => this.marker(group, width));
    for (const marker of this.markers) this.root.insertBefore(marker, this.needle);
  },

  marker(group, width) {
    const { items } = group;
    const latest = items.at(-1).day;
    const marker = element("button", "timeline-marker");
    marker.type = "button";
    marker.style.left = `${(group.x / width) * 100}%`;
    marker.dataset.future = String(items.every((item) => item.future));
    if (items.length > 1) marker.dataset.count = String(items.length);
    const lines = items.slice(0, TIP_DAYS).map((item) => `${polishDate(item.day)}: ${item.labels.join("; ")}`);
    if (items.length > TIP_DAYS) lines.push(`i ${items.length - TIP_DAYS} ${otherDays(items.length - TIP_DAYS)}`);
    const tip = lines.join("\n");
    marker.setAttribute("aria-label", items.length > 1
      ? `${items.length} dni zmian. ${lines.join(". ")}. Ustaw dzień ${polishDate(latest)}.`
      : `${lines[0]}. Ustaw ten dzień.`);
    marker.addEventListener("click", (event) => {
      event.stopPropagation();
      setDay(latest);
    });
    for (const show of ["mouseenter", "focus"]) marker.addEventListener(show, () => this.showTip(marker, tip));
    for (const hide of ["mouseleave", "blur"]) marker.addEventListener(hide, () => this.hideTip());
    return marker;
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

// Pasek „Rozmawiamy o: …” nad polem pytania: widoczny, gdy rozmowa dotyczy innej osoby albo innego kierunku.
function renderContext(context) {
  contextBar.hidden = !context;
  if (!context) return;
  contextText.textContent = context.tekst;
  contextBack.textContent = context.powrot.etykieta;
  contextBack.onclick = () => ask(context.powrot.etykieta, { choice: context.powrot.etykieta,
    action: context.powrot.akcja });
}

async function ask(question, { reply = false, cohort = null, choice = null, action = null } = {}) {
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
  const shown = choice ? `Wybór: ${choice}` : reply ? `Rocznik: ${question}` : cohort ? `${question} (rocznik ${cohort})`
    : question;
  const turn = addTurn(shown);
  const body = {
    pytanie: question, dzien: dayInput.value || todayIso(), historia: state.turns.slice(-4),
    rozmowa: state.conversation,
  };
  // Stan rozmowy (podmiot, rama, pokazane encje) i akcja przycisku — przycisk nie wysyła doklejonego tekstu.
  if (state.dialog) body.stan = state.dialog;
  if (action) body.akcja = action;
  turn.action = Boolean(action);
  // Inny rocznik niż w profilu USOS (przyciski pod odpowiedzią): ma pierwszeństwo przed profilem.
  if (cohort) body.rocznik = cohort;
  // Dawny przycisk wyboru bez akcji (rozmowa sprzed zmiany): pełne pytanie bez rozumienia z rozmowy.
  if (choice && !action) body.wybor = true;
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
    turn.reasoning.status(text);
    announce(text);
  } else if (event === "etap") {
    const text = (STAGES[data.nazwa] || (() => "Pracuję nad odpowiedzią"))(data);
    turn.reasoning.stage(data.nazwa, text);
    if (data.nazwa === "wyszukiwanie") announce(text.endsWith(".") ? text : `${text}…`);
  } else if (event === "krok") {
    turn.reasoning.step(data);
  } else if (event === "szkic") {
    turn.reasoning.stream(data.tekst); // szkic tylko w rozumowaniu: w odpowiedzi stoi wyłącznie wersja po kontrolach
  } else if (event === "karty") {
    turn.early?.remove();
    turn.early = element("div", "early-cards");
    appendDataCards(turn.early, data);
    turn.body.append(turn.early);
  } else if (event === "odpowiedz") {
    turn.early?.remove();
    // Odpowiedź z samych danych przychodzi w ułamku sekundy: krótka chwila „sprawdzam” i pisanie tekstu jak przy
    // odpowiedzi modelu, żeby nie wyskakiwała jak gotowa plansza. Reszta obsługi zdarzenia czeka na tę chwilę.
    // Kliknięcie przełącznika (semestr, rocznik, wariant, egzaminy): bez pauzy i bez wpisywania tekstu.
    if (data.natychmiastowa && !calm.matches && !turn.action) {
      turn.reasoning.status(data.narzedzie ? "Liczę z planu studiów i przepisów" : "Sprawdzam plan studiów i karty przedmiotów");
      setTimeout(() => handle(turn, question, "odpowiedz", { ...data, natychmiastowa: false }, reply), INSTANT_PAUSE_MS);
      return;
    }
    if (data.stan) state.dialog = data.stan;
    renderContext(data.kontekst);
    renderAnswer(turn, data, { animate: !calm.matches && !(turn.action && data.natychmiastowa) });
    // W historii rozmowy pytanie tak, jak je zrozumiał asystent: kolejne pytania („a w semestrze letnim?”, wybór
    // pod dopytaniem) uzupełnia pełne brzmienie, a nie skrót osoby pytającej.
    state.turns.push({ pytanie: data.pytanie_rozumiane || question, rodzaj: data.rodzaj, odpowiedz: data.tekst,
      dzien: turn.day });
    if (data.rozmowa) {
      state.conversation = data.rozmowa;
      chats.load(); // nowa rozmowa na liście albo przesunięta na górę
    }
    announce(data.rodzaj !== "dopytanie" ? "Odpowiedź gotowa." : (data.wybory || []).length
      ? "Potrzebny wybór: przyciski są pod odpowiedzią." : "Potrzebny rok rozpoczęcia studiów: wybierz go pod odpowiedzią.");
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
  const reasoning = new Reasoning(id);
  const text = element("div", "answer-text");
  body.append(reasoning.root, text);
  item.append(avatar, body);
  messages.append(user, item);
  scrollToBottom();
  return { id, item, user, body, reasoning, text };
}

// --- rozumowanie: etapy, analiza pytania, znalezione przepisy, szkic i kontrola — zwinięte nad odpowiedzią ---

// Jak „myślenie” w czatach: w trakcie pracy przycisk pokazuje bieżący etap, a po odpowiedzi „Pokaż rozumowanie”.
// Rozwijane w każdej chwili (także w trakcie); kroki przychodzą zdarzeniami „krok”, szkic — zdarzeniami „szkic”.
// Rozmowa z historii odtwarza kroki z zapisanej odpowiedzi (`rozumowanie`, w starszych — `przyjeto`).
class Reasoning {
  constructor(id) {
    this.root = element("div", "reasoning");
    this.root.dataset.state = "working";
    this.toggle = element("button", "reasoning-toggle");
    this.toggle.type = "button";
    this.toggle.setAttribute("aria-expanded", "false");
    this.toggle.setAttribute("aria-controls", `rozumowanie-${id}`);
    const mark = element("span", "reasoning-mark");
    mark.setAttribute("aria-hidden", "true");
    this.label = element("span", "reasoning-label", "Wysyłam pytanie");
    this.meta = element("span", "reasoning-meta");
    const chevron = icon("chevron");
    chevron.classList.add("reasoning-chevron");
    this.toggle.append(mark, this.label, this.meta, chevron);
    this.toggle.addEventListener("click", () => this.setOpen(!this.open));
    this.panel = element("div", "reasoning-panel");
    this.panel.id = `rozumowanie-${id}`;
    this.panel.setAttribute("role", "region");
    this.panel.setAttribute("aria-label", "Rozumowanie asystenta");
    this.panel.inert = true;
    const inner = element("div", "reasoning-inner");
    this.list = element("ol", "reasoning-steps");
    inner.append(this.list);
    this.panel.append(inner);
    this.root.append(this.toggle, this.panel);
    this.open = false;
    this.current = "Wysyłam pytanie";
    this.pending = null; // { stage, item }: etap w toku, zamknie go krok o tej nazwie
    this.draft = null; // ramka szkicu (płynie strumieniem)
    this.typer = null;
  }

  setOpen(open) {
    this.open = open;
    this.root.toggleAttribute("data-open", open);
    this.toggle.setAttribute("aria-expanded", String(open));
    this.panel.inert = !open;
    this.updateLabel();
  }

  updateLabel() {
    const text = this.root.dataset.state === "working" ? this.current
      : this.open ? "Ukryj rozumowanie" : "Pokaż rozumowanie";
    if (this.label.textContent === text) return;
    this.label.textContent = text;
    this.label.classList.remove("reasoning-label-in"); // nowy etap wchodzi z lekkim wygaszeniem
    void this.label.offsetWidth;
    this.label.classList.add("reasoning-label-in");
  }

  status(text) {
    this.current = text;
    this.updateLabel();
  }

  // Etap w toku: opis w nagłówku („Szukam przepisów…”), a na liście pulsujący krok z jego nazwą.
  stage(name, text) {
    this.status(text);
    const stage = STEP_OF_STAGE[name];
    if (!stage || this.pending?.stage === stage) return;
    this.pending?.item.remove(); // etap bez kroku (np. przerwany) nie zostaje na liście
    const item = this.row(stage);
    item.dataset.pending = "true";
    item.append(element("p", "reasoning-step-title", STEP_TITLES[stage]));
    this.pending = { stage, item };
  }

  // Szkic odpowiedzi na bieżąco, w ramce kroku „szkic” — bez numerów [n] z listy dla modelu.
  stream(text) {
    if (this.pending?.stage !== "szkic") this.stage("odpowiedz", STAGES.odpowiedz({ przepisy: "…" }));
    if (!this.draft) {
      this.draft = element("div", "reasoning-draft");
      this.pending.item.append(this.draft);
      this.typer = calm.matches ? null : new Typewriter(this.draft, { follow: false });
    }
    const clean = text.replace(MARKERS, "").replace(PERIOD_TAG, "");
    if (this.typer) this.typer.write(clean);
    else renderText(this.draft, clean, null);
  }

  // Ukończony krok: zastępuje etap w toku o tej nazwie albo dopisuje się na końcu.
  step(data) {
    let item;
    if (this.pending?.stage === data.etap) {
      item = this.pending.item;
      delete item.dataset.pending;
      this.pending = null;
    } else {
      item = this.row(data.etap);
    }
    const draft = data.etap === "szkic" ? this.draft : null;
    item.replaceChildren(element("p", "reasoning-step-title", data.tytul));
    if (data.szczegoly?.length) {
      const details = element("ul", "reasoning-details");
      for (const detail of data.szczegoly) details.append(element("li", null, detail));
      item.append(details);
    }
    if (data.tekst) {
      const box = draft || element("div", "reasoning-draft");
      item.append(box);
      if (draft && this.typer) this.typer.write(data.tekst);
      else renderText(box, data.tekst, null);
    }
    if (data.szczegoly?.some((detail) => detail.startsWith("Do poprawy"))) item.dataset.issues = "true";
    return item;
  }

  row(stage) {
    const item = element("li", "reasoning-step");
    item.dataset.stage = stage;
    this.list.append(item);
    return item;
  }

  // Odpowiedź gotowa: kroki z odpowiedzi (gdy strumień ich nie dał — historia, zgubione zdarzenie), stan „gotowe”.
  finish(data) {
    const steps = data.rozumowanie?.length ? data.rozumowanie : storedSteps(data);
    const done = this.list.querySelectorAll(".reasoning-step:not([data-pending])").length;
    if (this.pending || done !== steps.length) {
      this.list.replaceChildren();
      this.pending = null;
      this.draft = null;
      this.typer = null;
      for (const step of steps) this.step(step);
    }
    const draft = steps.find((step) => step.etap === "szkic");
    if (data.rodzaj === "odpowiedz" && draft?.tekst && data.tekst.replace(MARKERS, "").trim() === draft.tekst) {
      const item = this.list.querySelector('.reasoning-step[data-stage="szkic"] .reasoning-step-title');
      item?.after(element("p", "reasoning-note", "Odpowiedź po sprawdzeniu nie różni się od szkicu."));
    }
    this.root.dataset.state = "done";
    const seconds = Object.values(data.czas || {}).reduce((sum, value) => sum + value, 0);
    this.meta.textContent = [stepsLabel(steps.length), seconds >= 1 ? `${Math.round(seconds)} s` : null]
      .filter(Boolean).join(", ");
    this.updateLabel();
  }

  // Błąd albo przerwane połączenie: ukończone kroki zostają do wglądu, bez kroków — nie ma czego pokazywać.
  fail() {
    this.pending?.item.remove();
    this.pending = null;
    if (!this.list.children.length) {
      this.root.remove();
      return;
    }
    this.root.dataset.state = "done";
    this.meta.textContent = "przerwane";
    this.updateLabel();
  }
}

// Kroki odpowiedzi zapisanej przed rozumowaniem w aplikacji: co przyjęto z pytania i ile przepisów wskazano.
function storedSteps(data) {
  const details = data.przyjeto?.length ? [...data.przyjeto] : [`Stan prawny na ${data.dzien_slownie}`];
  if (data.rocznik && !details.some((detail) => detail.includes("rocznik"))) {
    details.push(`Cykl kształcenia: ${data.rocznik}.`);
  }
  const steps = [{ etap: "analiza", tytul: "Analiza pytania", szczegoly: details }];
  if (data.podstawa?.length) {
    steps.push({ etap: "wyszukiwanie", tytul: "Podstawa prawna",
      szczegoly: [`Przepisy wskazane w odpowiedzi: ${data.podstawa.length}.`] });
  }
  return steps;
}

function stepsLabel(count) {
  const last = count % 10;
  const tens = count % 100;
  const word = count === 1 ? "krok" : last >= 2 && last <= 4 && (tens < 12 || tens > 14) ? "kroki" : "kroków";
  return `${count} ${word}`;
}

// Nagłówek odpowiedzi: dzień stanu prawnego albo porównywane semestry.
function answerContext(data) {
  if (data.okresy?.length > 1) {
    return `Porównanie semestrów: ${data.okresy.map((period) => period.etykieta.replace(/^semestr /, "")
      .replace(/\s*\(rok \d{4}\)$/, "")).join(", ")}`;
  }
  return `Stan prawny na ${data.dzien_slownie}${data.rocznik ? `, rocznik ${data.rocznik}` : ""}`;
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
    appendEmphasis(node, rest.slice(0, match.index));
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
  appendEmphasis(node, rest);
}

// Kwoty, daty, godziny i punkty ECTS wyróżnione w tekście odpowiedzi (sama prezentacja — treść bez zmian).
const EMPHASIS = new RegExp([
  String.raw`\d[\d  ]*(?:,\d+)?\s*(?:zł|złotych|PLN|%)(?![\wąćęłńóśźż])`,
  String.raw`\d{1,2}\s+(?:stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)(?:\s+\d{4}(?:\s*r\.)?)?`,
  String.raw`\d{1,2}\.\d{2}\.\d{4}`,
  String.raw`\d+(?:,\d+)?\s*(?:godz\.|godzin\w*|ECTS|dni|tygodni\w*|miesi[ąę]c\w*|semestr(?:y|ów)\b)`,
].join("|"), "g");

function appendEmphasis(node, text) {
  let last = 0;
  for (const match of text.matchAll(EMPHASIS)) {
    node.append(document.createTextNode(text.slice(last, match.index)), element("strong", "fact", match[0]));
    last = match.index + match[0].length;
  }
  node.append(document.createTextNode(text.slice(last)));
}

// Odpowiedź z kartami podstawy prawnej. Rozumowanie (etapy, szkic, kontrola) zostaje zwinięte nad nią, a w samej
// odpowiedzi stoi tylko wersja po kontrolach: nowa (`animate`) dopisuje się słowo po słowie, potem miękko wchodzą
// karty, a w karcie z tabelą rozwija się zaznaczenie wiersza. Rozmowa z historii otwiera się od razu (bez `await`,
// więc też synchronicznie).
async function renderAnswer(turn, data, { animate = false } = {}) {
  turn.reasoning.finish(data);
  turn.item.dataset.kind = data.rodzaj;
  state.answers.set(turn.id, { ...data, pytanie: data.pytanie_rozumiane || data.pytanie });

  const meta = element("p", "message-meta", answerContext(data));
  turn.reasoning.root.after(meta);
  // Przeformułowanie prośby nad odpowiedzią tylko przy prośbie łączonej albo nieoczywistym założeniu (serwer
  // wysyła wtedy `rozumiem`); w pozostałych turach jest w pierwszym kroku rozumowania.
  if (data.rozumiem) meta.after(element("p", "message-understood", `Rozumiem: ${data.rozumiem}`));

  const numbers = new Set(data.podstawa.map((source) => source.numer));
  const onReference = (number, button) => {
    if (numbers.has(number)) openPanel(turn.id, number, button);
  };
  if (animate) {
    turn.text.dataset.typing = "true";
    await (turn.typer ||= new Typewriter(turn.text)).write(data.tekst, onReference);
    delete turn.text.dataset.typing;
  } else {
    renderText(turn.text, data.tekst, onReference);
  }
  const pinned = nearBottom();

  // Opis zakresu asystenta tylko przy odmowie bez danych z magazynu studiów (karty programu, przedmiotu, prowadzących,
  // formularzy, zagadnień odpowiadają same).
  const dataCards = data.program || (data.karty_przedmiotow || []).length || data.formularze || data.zagadnienia
    || data.prowadzacy;
  if (data.rodzaj === "odmowa" && !dataCards) turn.text.append(element("p", "scope", SCOPE));
  if ((data.wybory || []).length) turn.body.append(choiceReplies(data));
  else if (data.rodzaj === "dopytanie") turn.body.append(cohortReplies());
  if (data.rocznik_z_profilu && data.rocznik && data.rodzaj === "odpowiedz") {
    turn.body.append(profileCohortReplies(data));
  }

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
    data.podstawa.forEach((source, index) => {
      const item = element("li");
      const card = citationCard(turn.id, source);
      // Kolejny ustęp tego samego paragrafu: karta przylega do poprzedniej (jedna grupa „§ 31 ust. 2–4”).
      const previous = index ? data.podstawa[index - 1] : null;
      if (previous && paragraphOf(previous) && paragraphOf(previous) === paragraphOf(source)) {
        item.classList.add("citation-joined");
      }
      if (animate) {
        card.classList.add("citation-enter"); // wejście kart jedna po drugiej, potem zaznaczenie od lewej
        card.style.setProperty("--i", String(index));
      }
      item.append(card);
      if (card.querySelector(".card-table")) item.classList.add("citation-wide"); // tabela potrzebuje szerokości
      list.append(item);
    });
    section.append(title, list);
    turn.body.append(section);
  }
  if ((data.zobacz_tez || []).length) {
    // Przepisy poboczne (dalekie w wynikach wyszukiwania): zwinięte, poza podstawą prawną.
    const more = element("details", "related");
    more.append(element("summary", null, `Zobacz też (${data.zobacz_tez.length})`));
    const list = element("ul", "related-list");
    for (const source of data.zobacz_tez) {
      const item = element("li");
      item.append(element("strong", null, source.naglowek));
      if (source.cytat) item.append(element("span", "related-quote", ` — „${source.cytat}”`));
      list.append(item);
    }
    more.append(list);
    turn.body.append(more);
  }

  if ((data.przelaczniki || []).length && data.rodzaj === "odpowiedz") turn.body.append(switchBars(data.przelaczniki));
  appendDataCards(turn.body, data);
  if ((data.sugestie || []).length && data.rodzaj === "odpowiedz") turn.body.append(suggestionReplies(data));

  if (data.rodzaj === "odpowiedz") turn.body.append(answerActions(data));
  if (animate && pinned) scrollToBottom();
}

function appendDataCards(target, data) {
  if (data.program) target.append(programCard(data.program));
  for (const subject of data.karty_przedmiotow || []) target.append(subjectCard(subject));
  if (data.formularze) target.append(formsCard(data.formularze));
  if (data.zagadnienia) target.append(topicsCard(data.zagadnienia));
  if (data.prowadzacy) target.append(teachersCard(data.prowadzacy));
  if (data.narzedzie) target.append(toolCard(data.narzedzie));
}

// --- narzędzia z danych (bez modelu): kalkulator „jeśli nie zdam”, treści kształcenia, porównanie specjalności

const zl = (value) => `${value.toLocaleString("pl-PL", { maximumFractionDigits: 2 })} zł`;
const ects = (value) => String(value).replace(".", ",");

function toolCard(data) {
  if (data.rodzaj === "kalkulator") return calculatorCard(data);
  if (data.rodzaj === "tresci") return contentCard(data);
  return compareCard(data);
}

// Kalkulator: zaznaczone przedmioty → dług ECTS wobec limitu, opłata za powtarzanie, przedmioty kontynuowane (na żywo).
function calculatorCard(data) {
  const section = element("section", "citations program tool calculator");
  section.append(element("h3", "citations-title", "Kalkulator: co, jeśli nie zdam?"));
  const card = element("div", "program-card");
  card.append(element("p", "program-name", `${data.semestr}. semestr — ${data.program}`),
    element("p", "program-meta", `Zaznacz przedmioty, których możesz nie zaliczyć. Limit długu dopuszczalnego: ` +
      `${data.limit} ECTS w semestrze (regulamin studiów, § 42 ust. 2)` +
      `${data.stawka ? `; stawka za powtarzanie: ${zl(data.stawka)} za godzinę (${data.wydzial}, cykl ${data.cykl})` : ""}.`));
  if (data.bez_specjalnosci) {
    card.append(element("p", "program-note", "Bez wybranej specjalności lista obejmuje przedmioty wszystkich " +
      "specjalności — wybierz swoją w „Twoje studia”."));
  }
  const list = element("ul", "calc-list");
  const result = element("div", "calc-result");
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  const boxes = [];
  const update = () => {
    const picked = data.przedmioty.filter((item, index) => boxes[index].checked);
    const debt = picked.reduce((sum, item) => sum + item.ects, 0);
    const within = debt <= data.limit;
    const blocked = picked.filter((item) => item.kontynuacja);
    result.replaceChildren();
    result.dataset.state = !picked.length ? "empty" : within && !blocked.length ? "ok" : "warn";
    if (!picked.length) {
      result.append(element("p", null, "Nic nie zaznaczono."));
      return;
    }
    const meter = element("div", "calc-meter");
    const fill = element("span");
    fill.style.width = `${Math.min(100, (debt / data.limit) * 100)}%`;
    meter.append(fill);
    result.append(element("p", "calc-debt", `Dług: ${ects(debt)} z ${data.limit} ECTS`), meter,
      element("p", null, within
        ? "Mieścisz się w limicie długu dopuszczalnego — możliwy wpis na kolejny semestr z długiem (wpis warunkowy)."
        : `Przekraczasz limit ${data.limit} ECTS — ryzyko powtarzania semestru albo skreślenia; decyzję podejmuje dziekan.`));
    for (const item of blocked) {
      result.append(element("p", "calc-warning", `Uwaga: „${item.nazwa}” jest kontynuowany w następnym semestrze ` +
        `(„${item.kontynuacja}”) — dług nie może wynikać z takich zajęć (§ 42 ust. 3).`));
    }
    if (picked.every((item) => item.oplata !== null)) {
      const total = picked.reduce((sum, item) => sum + item.oplata, 0);
      result.append(element("p", "calc-fee", `Opłata za powtarzanie: ${zl(total)}` +
        (picked.length > 3 ? ` (${picked.reduce((sum, item) => sum + item.godziny, 0)} godz. × ${zl(data.stawka)})` :
          picked.length > 1 ? ` (${picked.map((item) => `${item.godziny} godz. × ${zl(data.stawka)}`).join(" + ")})` :
          ` (${picked[0].godziny} godz. × ${zl(data.stawka)})`)));
    } else {
      result.append(element("p", "calc-fee", "Opłatę za powtarzanie na tych studiach ustala dziekan (zasady opłat, § 16)."));
    }
  };
  data.przedmioty.forEach((item) => {
    const row = element("li", "calc-item");
    const label = element("label");
    const box = element("input");
    box.type = "checkbox";
    box.checked = item.wybrany;
    box.addEventListener("change", update);
    boxes.push(box);
    label.append(box, element("span", "calc-name", item.blok ? `${item.nazwa} (${item.blok})` : item.nazwa));
    row.append(label, element("span", "calc-facts", `${ects(item.ects)} ECTS · ${item.godziny} godz.` +
      `${item.oplata !== null ? ` · ${zl(item.oplata)}` : ""}${item.zaliczenie === "egzamin" ? " · egzamin" : ""}`));
    list.append(row);
  });
  card.append(list, result);
  if (data.formularze.length) {
    const actions = element("div", "subject-actions");
    for (const form of data.formularze) actions.append(link(form.url, "external", `${form.tytul} (${form.format.toUpperCase()})`));
    card.append(element("p", "program-note", `Wnioski (${data.wydzial}):`), actions);
  }
  update();
  section.append(card);
  return section;
}

// Treści kształcenia: przedmioty z fragmentem karty (klik otwiera kartę) albo kierunki z przykładowymi przedmiotami.
function contentCard(data) {
  const section = element("section", "citations program tool content");
  section.append(element("h3", "citations-title", "Treści kształcenia"));
  const card = element("div", "program-card");
  card.append(element("p", "program-name", `Temat: ${data.temat}`), element("p", "program-meta", `Zakres: ${data.zakres}.`));
  const list = element("ul", "content-list");
  const course = (item, extra) => {
    const row = element("li", "content-item");
    const head = element("p", "content-head");
    head.append(courseButton(item.nazwa, item.mk, item.cykl));
    if (extra) head.append(element("span", "content-meta", ` ${extra}`));
    row.append(head);
    if (item.fragment) row.append(element("p", "content-snippet", `„${item.fragment}”`));
    return row;
  };
  for (const item of data.wyniki) {
    list.append(course(item, `— semestr ${item.semestr}, ${ects(item.ects)} ECTS, ${item.zaliczenie}` +
      `${item.koordynator ? `, ${item.koordynator}` : ""}`));
  }
  for (const programme of data.kierunki) {
    const group = element("li", "content-item");
    group.append(element("p", "content-programme", `${programme.kierunek}${programme.wydzial ? ` · ${programme.wydzial}` : ""} — ` +
      `przedmiotów: ${programme.liczba}`));
    const inner = element("ul", "content-list");
    for (const item of programme.przedmioty) inner.append(course(item, ""));
    group.append(inner);
    list.append(group);
  }
  card.append(list);
  section.append(card);
  return section;
}

// Porównanie: specjalności obok siebie (tylko przedmioty różniące) albo warianty przedmiotów do wyboru.
function compareCard(data) {
  const section = element("section", "citations program tool compare");
  section.append(element("h3", "citations-title", data.tryb === "do_wyboru" ? "Przedmioty do wyboru" : "Porównanie specjalności"));
  const card = element("div", "program-card");
  card.append(element("p", "program-name", data.program));
  if (data.tryb === "do_wyboru") {
    for (const group of data.grupy) {
      card.append(element("p", "program-note", `${group.semestr}. semestr — w miejsce pozycji „${group.miejsce}” (jeden wariant):`));
      const grid = element("div", "compare-grid");
      for (const item of group.warianty) {
        const column = element("article", "compare-column");
        const name = element("h4", "compare-name");
        name.append(courseButton(item.etykieta, item.mk, item.cykl));
        column.append(name, element("p", "compare-facts", `${item.godziny} godz. · ${ects(item.ects)} ECTS · ${item.zaliczenie}`));
        if (item.koordynator) column.append(element("p", "compare-people", item.koordynator));
        if (item.cel) column.append(element("p", "compare-goal", item.cel));
        grid.append(column);
      }
      card.append(grid);
    }
  } else {
    card.append(element("p", "program-meta", "Tylko przedmioty, którymi specjalności się różnią (bez przedmiotów wspólnych)."));
    const grid = element("div", "compare-grid");
    for (const column of data.kolumny) {
      const box = element("article", "compare-column");
      box.append(element("h4", "compare-name", column.nazwa),
        element("p", "compare-facts", `${column.liczba} przedm. · ${column.egzaminy} egz. · ${ects(column.ects)} ECTS · ${column.godziny} godz.`));
      if (column.osoby.length) box.append(element("p", "compare-people", `Koordynatorzy: ${column.osoby.join(", ")}`));
      if (column.zagadnienia) box.append(element("p", "compare-people", `Zagadnienia dyplomowe specjalności: ${column.zagadnienia}`));
      const details = element("details", "compare-courses");
      details.append(element("summary", null, "Przedmioty specjalności"));
      const list = element("ul", "plain-list");
      for (const item of column.przedmioty) {
        const row = element("li");
        row.append(courseButton(item.nazwa, item.mk, data.cykl),
          document.createTextNode(` — sem. ${item.semestr}, ${ects(item.ects)} ECTS${item.zaliczenie === "egzamin" ? ", egzamin" : ""}`));
        list.append(row);
      }
      details.append(list);
      box.append(details);
      grid.append(box);
    }
    card.append(grid);
  }
  section.append(card);
  return section;
}

// --- pulpit startowy według roli i kierunku z profilu (`/api/pulpit`)

const pulpit = {
  async load() {
    try {
      const response = await fetch(`/api/pulpit?dzien=${dayInput.value || todayIso()}`);
      this.render(response.ok ? await response.json() : null);
    } catch {
      this.render(null);
    }
  },

  render(data) {
    const box = $("#pulpit");
    const personal = Boolean(data && (data.kafelki.length || data.zacheta));
    box.hidden = !personal;
    $("#przyklady").hidden = Boolean(data && data.kafelki.length);
    box.replaceChildren();
    if (!personal) return;
    if (data.naglowek) box.append(element("p", "pulpit-title", data.naglowek));
    if (data.podsumowanie) box.append(element("p", "pulpit-summary", data.podsumowanie));
    if (data.zacheta) box.append(element("p", "pulpit-note", data.zacheta));
    const tiles = element("ul", "pulpit-tiles");
    for (const tile of data.kafelki) {
      const item = element("li");
      const button = element("button", "suggestion pulpit-tile", tile.etykieta);
      button.type = "button";
      button.addEventListener("click", () => {
        if (tile.pytanie) {
          ask(tile.pytanie);
          return;
        }
        // Szablon do uzupełnienia (np. nazwisko prowadzącego): trafia do pola pytania z zaznaczonym miejscem.
        field.value = tile.wpisz;
        field.dispatchEvent(new Event("input"));
        field.focus();
        const gap = tile.wpisz.indexOf("…");
        if (gap >= 0) field.setSelectionRange(gap, gap + 1);
      });
      item.append(button);
      tiles.append(item);
    }
    box.append(tiles);
  },
};

// „§ 31” z „§31/ust2” — paragraf (albo artykuł) przepisu w dokumencie; bez paragrafu — null.
function paragraphOf(source) {
  const part = (source.jednostka || "").split("/").find((piece) => /^(?:§|art)/.test(piece));
  return part ? `${source.dzielo}|${source.jednostka.split(part)[0]}${part}` : null;
}

// Podpowiedzi kolejnych pytań z kart danych: każda wysyła pełne pytanie (jak przycisk wyboru).
function suggestionReplies(data) {
  const box = element("div", "replies replies-suggest");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Podpowiedzi kolejnych pytań");
  box.append(element("span", "replies-label", "Zapytaj dalej:"));
  for (const choice of data.sugestie) box.append(actionButton(choice));
  return box;
}

// Przycisk z akcją na stanie rozmowy (łatka slotów, wskazanie encji, powrót); bez akcji — dawne pełne pytanie.
function actionButton(choice, className = "reply reply-choice") {
  const button = element("button", className, choice.etykieta);
  button.type = "button";
  button.addEventListener("click", () => (choice.akcja
    ? ask(choice.etykieta, { choice: choice.etykieta, action: choice.akcja })
    : ask(choice.pytanie, { choice: choice.etykieta })));
  return button;
}

// Przełączniki nad tabelą (semestr, forma, rocznik): grupa przycisków z zaznaczoną bieżącą wartością.
function switchBars(groups) {
  const box = element("div", "switches");
  for (const group of groups) {
    const row = element("div", "switch-group");
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", group.etykieta);
    row.append(element("span", "switch-label", `${group.etykieta}:`));
    for (const option of group.opcje) {
      const button = actionButton(option, "switch");
      button.setAttribute("aria-pressed", String(Boolean(option.aktywna)));
      if (option.aktywna) button.disabled = true;
      row.append(button);
    }
    box.append(row);
  }
  return box;
}

// Nazwa przedmiotu jako przycisk otwierający kartę przedmiotu w panelu bocznym (bez pytania do modelu).
function courseButton(label, mk, cycle) {
  if (!mk || !cycle) return document.createTextNode(label);
  const button = element("button", "cell-link", label);
  button.type = "button";
  button.title = "Pokaż kartę przedmiotu";
  button.addEventListener("click", () => openSubjectByCode(mk, cycle, button));
  return button;
}

async function openSubjectByCode(mk, cycle, opener) {
  opener.disabled = true;
  try {
    const query = cycle === "najnowszy" ? "" : `&cykl=${encodeURIComponent(cycle)}`;
    const response = await fetch(`/api/przedmiot?mk=${encodeURIComponent(mk)}${query}`);
    if (expired(response)) return;
    if (!response.ok) {
      announce("Nie udało się otworzyć karty tego przedmiotu.");
      return;
    }
    const subject = await response.json();
    openSubjectPanel({ ...subject, pokazane: subject.sekcje.map((part) => part.klucz) }, opener);
  } catch {
    announce("Brak połączenia z serwerem. Spróbuj ponownie.");
  } finally {
    opener.disabled = false;
  }
}

// Profil prowadzącego w panelu bocznym: konsultacje z kart, przedmioty w bieżącym semestrze i wszystkie.
async function openTeacherPanel(name, opener) {
  let data;
  try {
    const day = dayInput.value || todayIso();
    const response = await fetch(`/api/prowadzacy?osoba=${encodeURIComponent(name)}&dzien=${day}`);
    if (expired(response)) return;
    if (!response.ok) {
      announce("W kartach przedmiotów nie ma jednoznacznie takiej osoby.");
      return;
    }
    data = await response.json();
  } catch {
    announce("Brak połączenia z serwerem. Spróbuj ponownie.");
    return;
  }
  const article = element("article", "source subject-source");
  const head = element("div", "source-head");
  head.append(element("p", "source-doc", "Koordynator albo prowadzący z kart przedmiotów KRK"),
    element("h3", "source-unit", data.pelna));
  article.append(head);
  const block = (title, build) => {
    const part = element("section", "subject-section");
    part.dataset.active = "true";
    part.append(element("h4", "subject-heading", title));
    build(part);
    article.append(part);
  };
  block("Konsultacje", (part) => {
    if (!data.konsultacje.length) {
      part.append(element("p", "source-text", "Karty przedmiotów tej osoby nie podają godzin konsultacji — aktualne " +
        "terminy są na stronie katedry albo w USOS."));
      return;
    }
    for (const line of data.konsultacje) {
      const row = element("p", "source-text");
      if (/^https?:\/\/\S+$/.test(line.trim())) row.append(link(line.trim(), "external", "Strona z terminami konsultacji"));
      else row.textContent = line;
      part.append(row);
    }
  });
  const courses = (items) => (part) => {
    if (!items.length) {
      part.append(element("p", "source-text", "Brak przedmiotów w planach studiów."));
      return;
    }
    const list = element("ul", "plain-list");
    for (const item of items) {
      const row = element("li");
      row.append(courseButton(item.nazwa, item.mk, item.cykl),
        document.createTextNode(item.kierunki.length ? ` — ${item.kierunki.join("; ")}` : ""));
      list.append(row);
    }
    part.append(list);
  };
  block(`Przedmioty: ${data.semestr || "bieżący semestr"} (${data.teraz.length})`, courses(data.teraz));
  block(`Wszystkie przedmioty w kartach (${data.wszystkie.length})`, courses(data.wszystkie));
  showInPanel(article, "Prowadzący", data.pelna, opener);
}

// Karta „Program studiów” (magazyn programów z uchwał Senatu, nie przepis): parametry programu, przedmioty z pytania
// i odnośnik do uchwały w BIP.
function programCard(program) {
  const section = element("section", "citations program");
  const title = element("h3", "citations-title", "Program studiów");
  const card = element("div", "program-card");
  card.append(element("p", "program-name", `${capitalize(program.kierunek)}, studia ${program.stopien}, ${program.forma}`),
    element("p", "program-meta", `Cykl kształcenia ${program.cykl}. ${program.wydzial}.`));
  if (program.cykl_przyjety) {
    card.append(element("p", "program-note", `Pytanie nie podaje rocznika — pokazany program dla cyklu ${program.cykl}.`));
  }
  if (program.semestr_biezacy) {
    const origin = {
      pytanie: `Przedmioty semestru ${program.semestr_biezacy}.`,
      profil: `Przedmioty Twojego semestru: ${program.semestr_biezacy} (z profilu — zmienisz go w „Twoje studia”).`,
      kalendarz: `Przedmioty Twojego bieżącego semestru: ${program.semestr_biezacy} (wyliczony z rocznika i ` +
        "kalendarza semestrów — popraw go w „Twoje studia”, jeśli jest inny).",
    }[program.semestr_zrodlo] || `Przedmioty semestru ${program.semestr_biezacy}.`;
    card.append(element("p", "program-note", origin));
  }
  if (program.semestr_nieznany) {
    card.append(element("p", "program-note", "Nie znam Twojego semestru — ustaw go w „Twoje studia” albo podaj " +
      "w pytaniu (np. „jakie zajęcia są na 2 semestrze?”)."));
  }
  if (program.specjalnosc) card.append(element("p", "program-note", `Specjalność: ${program.specjalnosc}.`));
  const facts = element("dl", "program-facts");
  const fact = (label, value) => {
    if (value === null || value === undefined || value === "") return;
    facts.append(element("dt", null, label), element("dd", null, String(value)));
  };
  fact("Semestry", program.semestry);
  fact("Punkty ECTS", program.ects);
  fact("Godziny zajęć", program.godziny);
  fact("Tytuł zawodowy", program.tytul);
  if (program.praktyka) {
    const parts = [program.praktyka.godziny ? `${program.praktyka.godziny} godz.` : null,
      program.praktyka.ects ? `${String(program.praktyka.ects).replace(".", ",").replace(/,0$/, "")} ECTS` : null,
      program.praktyka.semestr ? `semestr ${program.praktyka.semestr}` : null].filter(Boolean);
    fact("Praktyka zawodowa", parts.join(", "));
  }
  card.append(facts);
  if (program.przedmioty.length) {
    const table = element("table", "card-table program-table");
    const head = element("tr");
    // „Lp.” — ta sama numeracja, do której odwołuje się rozmowa („a kto prowadzi ten pierwszy?”).
    for (const name of ["Lp.", "Przedmiot", "Sem.", "Godz.", "W", "Ć", "L", "P", "ECTS", "Zaliczenie"]) {
      const cell = element("th", name === "Przedmiot" || name === "Zaliczenie" ? "table-text" : null, name);
      cell.scope = "col";
      if (name === "Lp.") cell.classList.add("table-position");
      head.append(cell);
    }
    const thead = element("thead");
    thead.append(head);
    const body = element("tbody");
    const labels = ["Sem.", "Godz.", "W", "Ć", "L", "P", "ECTS"];
    const courseRow = (course, label) => {
      const row = element("tr");
      row.dataset.exam = String(course.zaliczenie === "egzamin");
      const position = element("td", "table-position", course.pozycja ? `${course.pozycja}.` : "");
      position.dataset.label = "Lp.";
      row.append(position);
      const name = element("th", "table-text");
      name.scope = "row";
      name.append(courseButton(label, course.mk, program.cykl));
      row.append(name);
      [course.semestr, course.godziny, course.wyklad, course.cwiczenia, course.laboratorium, course.projekt,
        String(course.ects).replace(".", ",")].forEach((value, index) => {
        const cell = element("td", null, String(value));
        cell.dataset.label = labels[index];
        row.append(cell);
      });
      const assessment = element("td", "table-text", course.zaliczenie);
      assessment.dataset.label = "Zaliczenie";
      row.append(assessment);
      return row;
    };
    for (const course of program.przedmioty) {
      body.append(courseRow(course, course.blok ? `${course.nazwa} (${course.blok})` : course.nazwa));
    }
    if (program.razem) {
      // Suma przedmiotów obowiązkowych (pozycja „Przedmiot wybieralny” liczy się raz, bez wariantów do wyboru).
      const total = element("tr", "table-total");
      const label = element("th", "table-text", "Razem (bez wariantów do wyboru)");
      label.scope = "row";
      total.append(label, element("td"), element("td", null, String(program.razem.godziny)));
      for (let index = 0; index < 4; index += 1) total.append(element("td"));
      total.append(element("td", null, String(program.razem.ects).replace(".", ",")), element("td"));
      body.append(total);
    }
    table.append(thead, body);
    const exams = program.przedmioty.filter((course) => course.zaliczenie === "egzamin").length;
    if (program.semestr_biezacy && exams && exams < program.przedmioty.length) {
      // Filtr „Tylko egzaminy”: chowa wiersze z zaliczeniem i wiersz sumy.
      const toggle = element("button", "chip chip-toggle", `Tylko egzaminy (${exams})`);
      toggle.type = "button";
      toggle.setAttribute("aria-pressed", "false");
      toggle.addEventListener("click", () => {
        const on = toggle.getAttribute("aria-pressed") !== "true";
        toggle.setAttribute("aria-pressed", String(on));
        table.dataset.filter = on ? "egzaminy" : "";
      });
      const tools = element("div", "subject-actions table-tools");
      tools.append(toggle);
      card.append(tools);
    }
    if (program.semestr_biezacy) table.classList.add("table-stack"); // na telefonie wiersze jako karty
    const box = element("div", "card-preview");
    box.append(table);
    card.append(box);
  }
  if (program.specjalnosci_do_wyboru) {
    card.append(element("p", "program-note", program.przedmioty.length
      ? `W tabeli są tylko przedmioty wspólne. Pozostałe zależą od specjalności (${program.specjalnosci_do_wyboru}) — wybierz ją przyciskiem „Pokaż dla:” nad kartą.`
      : `Na tym semestrze wszystkie przedmioty zależą od specjalności (${program.specjalnosci_do_wyboru}) — wybierz ją przyciskiem „Pokaż dla:” nad kartą.`));
  }
  if ((program.do_wyboru || []).length) {
    // Warianty z grup wybieralnych: osoba realizuje jeden wariant w miejsce pozycji planu („Przedmiot wybieralny II”).
    card.append(element("p", "program-note", `Do wyboru w semestrze ${program.semestr_biezacy} — realizujesz jeden ` +
      "wariant w miejsce pozycji z planu (godzin i ECTS wariantów nie dodajemy do sumy):"));
    const table = element("table", "card-table program-table program-options");
    const head = element("tr");
    for (const name of ["Wariant do wyboru", "Godz.", "ECTS", "Zaliczenie"]) {
      const cell = element("th", name === "Wariant do wyboru" || name === "Zaliczenie" ? "table-text" : null, name);
      cell.scope = "col";
      head.append(cell);
    }
    const thead = element("thead");
    thead.append(head);
    const body = element("tbody");
    for (const option of program.do_wyboru) {
      const row = element("tr");
      const label = option.miejsce
        ? `${option.nazwa.slice(option.miejsce.length).replace(/^[\s:–-]+/, "")} (w miejsce: ${option.miejsce})`
        : option.nazwa;
      const name = element("th", "table-text", `[do wyboru] ${label}`);
      name.scope = "row";
      row.append(name, element("td", null, String(option.godziny)),
        element("td", null, String(option.ects).replace(".", ",")), element("td", "table-text", option.zaliczenie));
      body.append(row);
    }
    table.append(thead, body);
    const box = element("div", "card-preview");
    box.append(table);
    card.append(box);
  }
  const link = element("a", "program-link", `${capitalize(program.uchwala)} (BIP)`);
  link.href = program.url;
  link.target = "_blank";
  link.rel = "noopener";
  card.append(link);
  section.append(title, card);
  return section;
}

// Karta „Karta przedmiotu” (plan i karta przedmiotu z KRK, nie przepis): dane z planu, koordynator, fragment
// z wyszukiwania; „Pokaż kartę” otwiera sekcje karty w panelu bocznym.
function subjectCard(subject) {
  const section = element("section", "citations program subject");
  const title = element("h3", "citations-title", "Karta przedmiotu");
  const card = element("div", "program-card");
  card.append(element("p", "program-name", subject.nazwa),
    element("p", "program-meta", `${capitalize(subject.kierunek)}, studia ${subject.stopien}, ${subject.forma}. ` +
      `Cykl kształcenia ${subject.cykl}, semestr ${subject.semestr}.`));
  const facts = element("dl", "program-facts");
  const fact = (label, value) => {
    if (value === null || value === undefined || value === "") return;
    facts.append(element("dt", null, label), element("dd", null, String(value)));
  };
  const forms = [["W", subject.wyklad], ["Ć", subject.cwiczenia], ["L", subject.laboratorium], ["P", subject.projekt]]
    .filter(([, hours]) => hours).map(([label, hours]) => `${label} ${hours}`).join(", ");
  fact("Godziny", `${subject.godziny}${forms ? ` (${forms})` : ""}`);
  fact("Punkty ECTS", String(subject.ects).replace(".", ","));
  fact("Zaliczenie", subject.zaliczenie);
  if (subject.blok) fact("Blok", subject.blok);
  fact("Jednostka", subject.jednostka);
  if (subject.koordynator) {
    const people = element("dd");
    subject.koordynator.split(/,\s*(?=(?:prof|dr|mgr|doc|inż)\b)/).forEach((person, index) => {
      if (index) people.append(document.createTextNode(", "));
      const button = element("button", "cell-link", person.trim());
      button.type = "button";
      button.title = "Pokaż przedmioty i konsultacje";
      button.addEventListener("click", () => openTeacherPanel(person.trim(), button));
      people.append(button);
    });
    facts.append(element("dt", null, "Koordynator"), people);
  }
  card.append(facts);
  if (subject.fragment) card.append(element("p", "program-note", `Fragment karty: ${subject.fragment}`));
  if (!subject.karta) {
    card.append(element("p", "program-note", "Karty tego przedmiotu nie udało się pobrać — szczegóły w KRK."));
  }
  if (subject.pozyczona) {
    // Osoby z karty innego rocznika: znaczek i odesłanie do karty rocznika w KRK (odnośnik ma właściwy `C=`).
    title.append(element("span", "badge badge-borrowed", `dane z rocznika ${subject.osoby_cykl}`));
    card.append(element("p", "program-note", `Koordynator i prowadzący pochodzą z karty rocznika ${subject.osoby_cykl}` +
      ` — karty rocznika ${subject.cykl} nie ma jeszcze w systemie. Sprawdź ją w KRK (odnośnik poniżej).`));
  }
  const actions = element("div", "subject-actions");
  if (subject.karta && subject.sekcje.length) {
    const open = element("button", "chip", "Pokaż kartę");
    open.type = "button";
    open.addEventListener("click", () => openSubjectPanel(subject, open));
    actions.append(open);
  }
  actions.append(link(subject.url, "external", "Karta w KRK"));
  card.append(actions);
  section.append(title, card);
  return section;
}

// Karta „Formularze” (wykaz ze stron wydziałów, nie przepis): nazwa formularza, wydział, plik do pobrania i strona
// „do pobrania”; bez wydziału osoby pytającej — strony wszystkich wydziałów.
function formsCard(data) {
  const section = element("section", "citations program forms");
  const title = element("h3", "citations-title", "Formularze");
  const card = element("div", "program-card");
  card.append(element("p", "program-name", capitalize(data.sprawy.join("; "))));
  card.append(element("p", "program-meta", data.wydzial_nazwa
    ? `${data.wydzial_nazwa} (${data.wydzial}). Wniosek składa się w dziekanacie.`
    : "Wzory ogólnouczelniane — taki sam plik jest na stronie „do pobrania” każdego wydziału."));
  const list = element("ul", "forms-list");
  for (const form of data.formularze) {
    const item = element("li", "forms-item");
    item.append(link(form.url, "external", `${form.tytul} (${form.format.toUpperCase()})`));
    item.append(element("span", "forms-source", form.wydzial === "PRz" ? "strona uczelni" : form.wydzial));
    list.append(item);
  }
  card.append(list);
  if (data.strony.length) {
    const pages = element("div", "subject-actions");
    for (const page of data.strony) pages.append(link(page.url, "external", page.wydzial));
    card.append(element("p", "program-note", "Strony „do pobrania” wydziałów:"), pages);
  } else if (data.formularze.length) {
    const actions = element("div", "subject-actions");
    actions.append(link(data.formularze[0].strona, "external", "Strona wydziału z formularzami"));
    card.append(actions);
  }
  section.append(title, card);
  return section;
}

// Karta „Zagadnienia na egzamin dyplomowy” jako trener obrony: losowanie zestawu 3 pytań, status „Umiem” / „Do
// powtórki” (pamięć przeglądarki — tylko wygoda), pasek postępu, filtr i wyszukiwarka; przy zagadnieniu przedmioty
// kierunku, z których pochodzi (klik otwiera kartę z treściami i literaturą).
function topicsCard(data) {
  const section = element("section", "citations program topics");
  const title = element("h3", "citations-title", "Trener obrony — zagadnienia na egzamin dyplomowy");
  const card = element("div", "program-card");
  card.append(element("p", "program-name", `${capitalize(data.kierunek)}${data.stopien ? `, studia ${data.stopien}` : ""}`),
    element("p", "program-meta", `${data.liczba} zagadnień${data.blok ? `, blok ${data.blok}` : ""}.`));
  const storageKey = `asystent.trener.${data.kod}.${data.stopien || ""}`;
  let known = {};
  try {
    known = JSON.parse(localStorage.getItem(storageKey) || "{}");
  } catch {
    known = {}; // bez pamięci przeglądarki trener działa, tylko nie pamięta statusów
  }
  const save = () => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(known));
    } catch {
      // tryb prywatny albo zablokowana pamięć: statusy zostają do zamknięcia karty
    }
  };
  const items = [];
  const progress = element("p", "trainer-progress");
  const bar = element("div", "calc-meter trainer-meter");
  const fill = element("span");
  bar.append(fill);
  const tools = element("div", "subject-actions trainer-tools");
  const draw = element("button", "chip", "Wylosuj zestaw 3 pytań");
  draw.type = "button";
  const onlyTodo = element("button", "chip chip-toggle", "Tylko: do powtórki");
  onlyTodo.type = "button";
  onlyTodo.setAttribute("aria-pressed", "false");
  const all = element("button", "chip", "Pokaż wszystkie");
  all.type = "button";
  const search = element("input", "trainer-search");
  search.type = "search";
  search.placeholder = "Szukaj w zagadnieniach…";
  search.setAttribute("aria-label", "Szukaj w zagadnieniach");
  tools.append(draw, onlyTodo, all, search);
  const drawn = element("ol", "trainer-drawn");
  drawn.hidden = true;
  const details = element("details", "topics-list");
  details.open = true;
  details.append(element("summary", null, "Lista zagadnień"));
  let chosen = null; // wylosowany zestaw (indeksy)
  const refresh = () => {
    const done = items.filter((item) => known[item.key] === "umiem").length;
    progress.textContent = `Opanowano ${done} z ${items.length} zagadnień`;
    fill.style.width = `${items.length ? (done / items.length) * 100 : 0}%`;
    const phrase = search.value.trim().toLowerCase();
    const todo = onlyTodo.getAttribute("aria-pressed") === "true";
    for (const item of items) {
      item.node.dataset.status = known[item.key] || "";
      item.node.hidden = Boolean((chosen && !chosen.includes(item.index)) || (todo && known[item.key] !== "powtorka")
        || (phrase && !item.text.toLowerCase().includes(phrase)));
    }
    for (const group of details.querySelectorAll(".trainer-group")) {
      group.hidden = ![...group.querySelectorAll("li")].some((node) => !node.hidden);
    }
  };
  let index = 0;
  for (const group of data.grupy) {
    const wrap = element("div", "trainer-group");
    if (group.naglowek) {
      const heading = element("h4", "subject-heading");
      heading.append(courseButton(group.naglowek, group.mk, "najnowszy"));
      wrap.append(heading);
    }
    const list = element("ol", null);
    group.zagadnienia.forEach((text, place) => {
      const node = element("li", "trainer-item");
      const item = { index, text, node, key: `${index}:${text.slice(0, 40)}` };
      index += 1;
      node.append(element("p", "trainer-text", text));
      const row = element("div", "trainer-row");
      for (const [status, label] of [["umiem", "Umiem"], ["powtorka", "Do powtórki"]]) {
        const button = element("button", `chip trainer-status trainer-${status}`, label);
        button.type = "button";
        button.addEventListener("click", () => {
          if (known[item.key] === status) delete known[item.key];
          else known[item.key] = status;
          save();
          refresh();
        });
        row.append(button);
      }
      const courses = (group.przedmioty || [])[place] || [];
      if (courses.length) {
        row.append(element("span", "replies-label", "Z przedmiotu:"));
        for (const course of courses) row.append(courseButton(`${course.nazwa} (sem. ${course.semestr})`, course.mk, course.cykl));
      }
      node.append(row);
      items.push(item);
      list.append(node);
    });
    wrap.append(list);
    details.append(wrap);
  }
  draw.addEventListener("click", () => {
    const pool = items.map((item) => item.index);
    chosen = [];
    while (chosen.length < Math.min(3, pool.length)) {
      const pick = pool.splice(Math.floor(Math.random() * pool.length), 1)[0];
      chosen.push(pick);
    }
    details.open = true;
    refresh();
  });
  all.addEventListener("click", () => {
    chosen = null;
    search.value = "";
    onlyTodo.setAttribute("aria-pressed", "false");
    refresh();
  });
  onlyTodo.addEventListener("click", () => {
    onlyTodo.setAttribute("aria-pressed", String(onlyTodo.getAttribute("aria-pressed") !== "true"));
    refresh();
  });
  search.addEventListener("input", refresh);
  refresh();
  card.append(progress, bar, tools, details);
  const actions = element("div", "subject-actions");
  for (const source of data.zrodla) actions.append(link(source.url, "external", source.tytul));
  card.append(actions);
  section.append(title, card);
  return section;
}

// Karta „Prowadzący” (osoby z kart przedmiotów KRK, nie przepis): przedmioty osoby z rolą, kierunkami i semestrami
// albo — przy pytaniu o przedmiot bez kierunku — koordynator i prowadzący na kolejnych kierunkach.
function teachersCard(data) {
  const section = element("section", "citations program teachers");
  const title = element("h3", "citations-title", "Prowadzący");
  section.append(title);
  for (const person of data.osoby) {
    const card = element("div", "program-card");
    card.append(element("p", "program-name", person.pelna),
      element("p", "program-meta", `Przedmioty z kart w KRK: ${person.przedmioty.length}` +
        `${data.zakres ? ` (${data.zakres})` : ""} — koordynator albo prowadzący.`));
    if (data.osoby.length === 1 && (data.konsultacje || []).length) {
      const first = data.konsultacje[0].trim();
      const note = element("p", "program-note", "Konsultacje: ");
      if (/^https?:\/\/\S+$/.test(first)) note.append(link(first, "external", "strona z terminami"));
      else note.append(document.createTextNode(first));
      card.append(note);
    }
    const table = element("table", "card-table program-table");
    const head = element("tr");
    for (const name of ["Przedmiot", "Rola", "Kierunek", "Sem."]) {
      const cell = element("th", name === "Sem." ? null : "table-text", name);
      cell.scope = "col";
      head.append(cell);
    }
    const thead = element("thead");
    thead.append(head);
    const body = element("tbody");
    for (const item of person.przedmioty) {
      const row = element("tr");
      const name = element("th", "table-text");
      name.scope = "row";
      name.append(courseButton(item.nazwa, item.mk, item.cykl));
      row.append(name, element("td", "table-text", item.role.join(", ")),
        element("td", "table-text", item.kierunki.join("; ") || "—"),
        element("td", null, item.semestry.join(", ") || "—"));
      body.append(row);
    }
    table.append(thead, body);
    const box = element("div", "card-preview");
    box.append(table);
    card.append(box);
    section.append(card);
  }
  if (data.przedmioty.length) {
    const card = element("div", "program-card");
    card.append(element("p", "program-meta", "Pytanie nie podaje kierunku — przedmioty o tej nazwie na kierunkach:"));
    const list = element("ul", "plain-list");
    for (const course of data.przedmioty) {
      const people = [course.koordynatorzy.length ? `koordynator: ${course.koordynatorzy.join(", ")}` : null,
        course.prowadzacy.length ? `prowadzący: ${course.prowadzacy.join("; ")}` : null].filter(Boolean).join("; ");
      list.append(element("li", null, `${course.nazwa} — ${course.kierunek}, cykl ${course.cykl}: ${people || "karta nie podaje osób"}.`));
    }
    card.append(list);
    section.append(card);
  }
  return section;
}

function openSubjectPanel(subject, opener) {
  const article = element("article", "source subject-source");
  const head = element("div", "source-head");
  head.append(element("p", "source-doc", `${capitalize(subject.kierunek)}, ${subject.stopien}, ${subject.forma}, ` +
    `cykl ${subject.cykl}`), element("h3", "source-unit", subject.nazwa));
  article.append(head);
  let first = null;
  for (const part of subject.sekcje) {
    const block = element("section", "subject-section");
    block.dataset.active = String(subject.pokazane.includes(part.klucz));
    block.append(element("h4", "subject-heading", part.nazwa));
    const body = element("div", "source-text");
    if (part.klucz === "literatura" && (subject.literatura || []).some((item) => item.url)) {
      // Pozycje literatury jako lista z wyszukiwaniem tytułu i autora w katalogu Biblioteki PRz.
      let list = null;
      for (const item of subject.literatura) {
        if (item.naglowek) {
          body.append(element("p", "literature-group", item.naglowek));
          list = null;
          continue;
        }
        if (!list) {
          list = element("ul", "literature-list");
          body.append(list);
        }
        const row = element("li");
        const details = [item.autor, item.wydawca, item.rok].filter(Boolean).join(", ");
        row.append(element("strong", null, item.tytul), document.createTextNode(details ? ` — ${details} ` : " "));
        const find = element("a", "literature-link", "Szukaj w Bibliotece PRz");
        find.href = item.url;
        find.target = "_blank";
        find.rel = "noopener";
        row.append(find);
        list.append(row);
      }
    } else if (part.klucz === "prowadzacy") {
      // Osoby z karty: nazwisko otwiera profil prowadzącego (przedmioty i konsultacje).
      for (const line of part.tekst.split("\n")) {
        const row = element("p");
        const person = /((?:(?:prof|dr|mgr|doc|hab|inż|PRz)\.?\s+)+[A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźż-]+(?:\s+[A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźż-]+)+)/.exec(line);
        if (person) {
          const button = element("button", "cell-link", person[1]);
          button.type = "button";
          button.addEventListener("click", () => openTeacherPanel(person[1], button));
          row.append(document.createTextNode(line.slice(0, person.index)), button,
            document.createTextNode(line.slice(person.index + person[1].length)));
        } else {
          row.textContent = line;
        }
        body.append(row);
      }
    } else {
      for (const line of part.tekst.split("\n")) body.append(element("p", null, line));
    }
    block.append(body);
    article.append(block);
    if (!first && block.dataset.active === "true") first = block;
  }
  const actions = element("div", "subject-actions");
  actions.append(link(subject.url, "external", "Karta w KRK"));
  article.append(actions);
  showInPanel(article, "Karta przedmiotu", `${subject.nazwa} — karta z KRK`, opener, first);
}

function showInPanel(article, title, subtitle, opener, first = null) {
  panelBody.replaceChildren(article);
  $("#panel-tytul").textContent = title;
  panelSubtitle.textContent = subtitle;
  state.panelFor = null; // następne „Podstawa prawna” narysuje przepisy od nowa
  for (const card of document.querySelectorAll(".citation[aria-current='true']")) card.setAttribute("aria-current", "false");
  state.opener = state.opener && panel.contains(opener) ? state.opener : opener || null; // powrót do karty w rozmowie
  panel.hidden = false;
  workspace.dataset.panel = "open";
  requestAnimationFrame(() => {
    panelBody.scrollTop = 0;
    first?.scrollIntoView({ block: "start", behavior: "smooth" });
    panel.focus({ preventScroll: true });
  });
}

// Odpowiedź z rocznikiem z profilu USOS: informacja i przyciski innego rocznika (to samo pytanie jeszcze raz).
function profileCohortReplies(data) {
  const box = element("div", "replies replies-profile");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Inny rocznik");
  box.append(element("span", "replies-label", `Rocznik ${data.rocznik} z Twojego profilu USOS. Inny:`));
  const first = Number(data.rocznik.slice(0, 4));
  for (const year of [first + 1, first - 1, first - 2].filter((value) => value <= new Date().getFullYear())) {
    const cycle = `${year}/${year + 1}`;
    const button = element("button", "reply", cycle);
    button.type = "button";
    button.addEventListener("click", () => ask(data.pytanie, { cohort: cycle }));
    box.append(button);
  }
  return box;
}

// --- profil studiów z USOS („Twoje studia”) ---

const profileButton = $("#profil-przycisk");
const profilePanel = $("#profil-panel");

const profile = {
  data: null,

  async load() {
    try {
      const response = await fetch("/api/profil");
      this.data = response.ok ? await response.json() : null;
    } catch {
      this.data = null;
    }
    this.render();
  },

  label() {
    const programme = this.data.programy[this.data.wybrany];
    if (!this.data.wlaczony) return "Twoje studia (wyłączone)";
    const semester = this.data.semestr || this.data.semestr_wyliczony;
    return programme ? `${programme.kierunek}${this.data.rocznik ? `, ${this.data.rocznik}` : ""}` +
      `${semester ? `, sem. ${semester}` : ""}` : "Twoje studia";
  },

  render() {
    profileButton.hidden = !this.data;
    pulpit.load(); // pulpit startowy zależy od roli, kierunku i semestru z profilu
    if (!this.data) return;
    $("#profil-skrot").textContent = this.label();
    const list = $("#profil-programy");
    list.querySelectorAll("label").forEach((label) => label.remove());
    this.data.programy.forEach((programme, index) => {
      const label = element("label", "profile-option");
      const input = element("input");
      input.type = "radio";
      input.name = "profil-program";
      input.checked = index === this.data.wybrany;
      input.addEventListener("change", () => this.save({ wybrany: index }));
      const details = [programme.stopien && `studia ${programme.stopien}`, programme.forma, programme.wydzial]
        .filter(Boolean).join(", ");
      label.append(input, element("span", null, programme.kierunek), element("small", null, details));
      list.append(label);
    });
    const select = $("#profil-rocznik");
    select.replaceChildren();
    const programme = this.data.programy[this.data.wybrany] || {};
    const fromUsos = element("option", null, programme.cykl ? `${programme.cykl} (z USOS)` : "nieznany (z USOS)");
    fromUsos.value = "";
    select.append(fromUsos);
    const year = new Date().getFullYear();
    for (let first = year; first > year - 8; first -= 1) {
      const option = element("option", null, `${first}/${first + 1}`);
      option.value = `${first}/${first + 1}`;
      select.append(option);
    }
    select.value = this.data.cykl || "";
    // Semestr: wyliczony (etap z USOS albo rocznik i kalendarz semestrów) albo wybrany jednym kliknięciem 1..N.
    const semesterField = $("#profil-semestr-pole");
    const semesterSelect = $("#profil-semestr");
    semesterSelect.replaceChildren();
    const computed = this.data.semestr_wyliczony;
    const auto = element("option", null, computed
      ? `${computed} (wyliczony${this.data.semestr_zrodlo === "USOS" ? " z USOS" : ""})` : "nieznany (wybierz)");
    auto.value = "";
    semesterSelect.append(auto);
    const count = Math.max(this.data.semestry || 0, this.data.semestr || 0, computed || 0);
    for (let number = 1; number <= count; number += 1) {
      const option = element("option", null, String(number));
      option.value = String(number);
      semesterSelect.append(option);
    }
    semesterSelect.value = this.data.semestr ? String(this.data.semestr) : "";
    semesterField.hidden = count === 0;
    // Specjalność z planu w KRK: tylko prawdziwe specjalności (bez grup przedmiotów do wyboru); kierunek bez
    // specjalności — informacja o planie wspólnym zamiast wyboru.
    const blocks = this.data.bloki || [];
    const blockField = $("#profil-blok-pole");
    const blockSelect = $("#profil-blok");
    blockSelect.replaceChildren();
    const all = element("option", null, "nie wybrano (przedmioty wszystkich specjalności)");
    all.value = "";
    blockSelect.append(all);
    for (const block of blocks) {
      const option = element("option", null, block.nazwa);
      option.value = block.id;
      blockSelect.append(option);
    }
    blockSelect.value = blocks.some((block) => block.id === programme.blok) ? programme.blok : "";
    blockField.hidden = blocks.length < 2;
    const plan = $("#profil-plan");
    plan.textContent = this.data.plan_wspolny ? `Kierunek bez specjalności — plan wspólny: ${this.data.plan_wspolny}.` : "";
    plan.hidden = blocks.length >= 2 || !this.data.plan_wspolny;
    $("#profil-wlaczony").checked = this.data.wlaczony;
  },

  async save(changes) {
    try {
      const response = await fetch("/api/profil", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes),
      });
      if (expired(response)) return;
      if (response.ok) {
        this.data = await response.json();
        announce("Zapisano: " + this.label());
      }
    } catch {
      announce("Nie udało się zapisać zmiany profilu.");
    }
    this.render();
  },

  toggle(open) {
    profilePanel.hidden = !open;
    profileButton.setAttribute("aria-expanded", String(open));
    if (open) profilePanel.querySelector("input, select")?.focus();
  },
};

profileButton.addEventListener("click", () => profile.toggle(profilePanel.hidden));
$("#profil-rocznik").addEventListener("change", (event) => profile.save({ cykl: event.target.value }));
$("#profil-wlaczony").addEventListener("change", (event) => profile.save({ wlaczony: event.target.checked }));
$("#profil-blok").addEventListener("change", (event) => profile.save({ blok: event.target.value }));
$("#profil-semestr").addEventListener("change", (event) => profile.save({ semestr: Number(event.target.value) || 0 }));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !profilePanel.hidden) {
    profile.toggle(false);
    profileButton.focus();
  }
});
document.addEventListener("click", (event) => {
  if (!profilePanel.hidden && !event.target.closest(".profile-control")) profile.toggle(false);
});

// --- płynne pisanie odpowiedzi (jak w oknie przykładu na stronie logowania) ---

// Szkic ze strumienia i odpowiedź po kontrolach dopisują się słowo po słowie, a nowe słowa wchodzą z lekkim
// wygaszeniem — zamiast podmiany całego tekstu naraz. Tempo dogania strumień (im więcej zaległych słów, tym więcej
// słów na krok), więc pisanie nie opóźnia czytania. Odpowiedź po kontrolach zwykle zaczyna się tak samo jak szkic:
// wspólny początek zostaje na ekranie, dopisuje się tylko reszta.
const TYPE_STEP_MS = 28;
const TYPE_CATCH_UP = 16; // zaległe słowa nadrabiane w ok. tylu krokach

class Typewriter {
  // `follow`: przewijanie rozmowy za pisanym tekstem (szkic w rozumowaniu przewija tylko obsługa zdarzeń).
  constructor(container, { follow = true } = {}) {
    this.container = container;
    this.follow = follow;
    this.tokens = [];
    this.shown = 0;
    this.onReference = null;
    this.timer = null;
    this.resolve = null;
  }

  write(text, onReference = null) {
    const next = text.match(/\S+\s*|\s+/g) || [];
    let common = 0;
    while (common < Math.min(this.shown, next.length) && next[common] === this.tokens[common]) common += 1;
    const changed = onReference !== this.onReference;
    this.tokens = next;
    this.onReference = onReference;
    if (common < this.shown || changed) {
      this.shown = common; // inne zakończenie albo odwołania [n] jako przyciski: od wspólnego początku
      this.render(0);
    }
    return new Promise((resolve) => {
      this.resolve?.(); // poprzedni tekst docelowy już nie obowiązuje
      this.resolve = resolve;
      if (!this.timer) this.step();
    });
  }

  step() {
    this.timer = null;
    const remaining = this.tokens.length - this.shown;
    if (remaining <= 0) {
      this.resolve?.();
      this.resolve = null;
      return;
    }
    const count = Math.max(1, Math.ceil(remaining / TYPE_CATCH_UP));
    this.shown += count;
    this.render(count);
    this.timer = setTimeout(() => this.step(), TYPE_STEP_MS);
  }

  render(fresh) {
    const pinned = this.follow && nearBottom();
    renderText(this.container, this.tokens.slice(0, this.shown).join(""), this.onReference);
    if (fresh) fadeTail(this.container, fresh);
    if (pinned) scrollToBottom(false);
  }
}

// Ostatnie `count` słów tekstu w osobnym elemencie z wygaszeniem (nowe słowa; wcześniejsze stoją bez ruchu).
function fadeTail(container, count) {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let last = null;
  while (walker.nextNode()) if (walker.currentNode.textContent.trim()) last = walker.currentNode;
  if (!last || last.parentElement.closest("button")) return;
  const parts = last.textContent.match(/\S+\s*/g) || [];
  const tail = parts.slice(-count).join("");
  if (!tail) return;
  last.textContent = last.textContent.slice(0, last.textContent.length - tail.length);
  last.after(element("span", "word-in", tail));
}

// Karta podstawy prawnej pod odpowiedzią: zwarta — oznaczenie i dokument; tylko przepis z tabelą (np. opłaty) dostaje
// pod nimi wycinek tabeli z zaznaczonym wierszem. Treść z cytatem jest w panelu. Cała karta otwiera panel z pełnym
// brzmieniem: przycisk z oznaczeniem rozciąga się na całą kartę (tabela w przycisku byłaby niepoprawnym HTML-em).
function citationCard(answerId, source) {
  const card = element("div", "citation");
  card.dataset.answer = String(answerId);
  card.dataset.number = String(source.numer);
  if (source.przyszly) card.dataset.future = "true";
  const number = element("span", "citation-number", String(source.numer));
  number.setAttribute("aria-hidden", "true");
  const open = element("button", "citation-open");
  open.type = "button";
  open.setAttribute("aria-label", `Przepis ${source.numer}: ${source.naglowek}. Pokaż brzmienie.`);
  // Dwa wiersze z serwera: oznaczenie i dokument albo, dla fragmentu pliku bez paragrafów, nazwa pliku i dzieło.
  open.append(element("span", "citation-unit", source.tytul),
    element("span", "citation-doc", source.przyszly ? `${source.podtytul}, jeszcze nie obowiązuje` : source.podtytul));
  // Strona WWW jednostki (np. Centrum Języków Obcych), a nie akt prawny — z dniem pobrania strony.
  if (source.informacja) open.append(element("span", "citation-info", source.informacja));
  open.addEventListener("click", () => openPanel(answerId, source.numer, open));
  card.append(number, open);
  if (source.tabela_podglad) card.append(previewTable(source.tabela_podglad));
  return card;
}

function previewTable(preview) {
  const rows = preview.wiersze;
  const width = Math.max(preview.kolumny ? preview.kolumny.length : 0,
    ...rows.map((row) => (row.komorki ? row.komorki.length : 1)));
  const numeric = numericColumns(rows, width);
  const table = element("table", "card-table");
  if (preview.kolumny && preview.kolumny.some(Boolean)) {
    const head = element("tr");
    preview.kolumny.forEach((name, place) => {
      const cell = element("th", place && !numeric[place] ? "table-text" : null, name);
      cell.scope = "col";
      head.append(cell);
    });
    const thead = element("thead");
    thead.append(head);
    table.append(thead);
  }
  const body = element("tbody");
  for (const row of rows) {
    const line = element("tr");
    if (row.grupa !== undefined) {
      line.className = "group";
      const cell = element("th", null, row.grupa);
      cell.colSpan = width;
      line.append(cell);
    } else {
      if (row.zaznaczony) line.dataset.marked = "true";
      row.komorki.forEach((value, place) => {
        const empty = EMPTY_CELL.test(value);
        const cell = element(place ? "td" : "th", place && !numeric[place] && !empty ? "table-text" : null,
          empty ? "—" : value);
        if (!place) cell.scope = "row";
        cell.style.setProperty("--cell", String(place)); // zaznaczenie wiersza rozwija się komórka po komórce
        line.append(cell);
      });
    }
    body.append(line);
  }
  table.append(body);
  const box = element("div", "card-preview");
  box.append(table);
  return box;
}

// Przyciski wyboru pod dopytaniem (wydział, stopień, semestr, specjalność, osoba, przedmiot) albo pod odpowiedzią
// (przełączenie wariantu): każdy wysyła pełne pytanie z wyborem.
function choiceReplies(data) {
  const box = element("div", "replies replies-choice");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", data.rodzaj === "dopytanie" ? "Wybierz, o co chodzi" : "Inny wariant");
  // Pod odpowiedzią: przełączenie specjalności, formy albo wariantu kierunku.
  if (data.rodzaj !== "dopytanie") box.append(element("span", "replies-label", "Pokaż dla:"));
  for (const choice of data.wybory) box.append(actionButton(choice));
  return box;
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
    const text = `${data.tekst}\n\n${answerContext(data)}\n${sources ? `\nPodstawa prawna:\n${sources}` : ""}`;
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
  turn.reasoning.fail();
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
  $("#panel-tytul").textContent = "Podstawa prawna";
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
  if (source.informacja) article.append(element("span", "badge badge-info", source.informacja));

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

// Kolumna z samymi kwotami jest wyrównana do prawej, opisowa (np. „56 € na uczestnika”) do lewej.
function numericColumns(rows, width) {
  return Array.from({ length: width }, (_, place) => place > 0 && rows.every((row) => {
    const value = row.komorki ? row.komorki[place] : undefined;
    return value === undefined || EMPTY_CELL.test(value) || AMOUNT.test(value);
  }));
}

function renderTable(block) {
  const rows = block.wiersze;
  const width = Math.max(block.kolumny ? block.kolumny.length : 0,
    ...rows.map((row) => (row.komorki ? row.komorki.length : 1)));
  const numeric = numericColumns(rows, width);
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
    // Wiersz tabeli zaznaczony w odpowiedzi (np. „Informatyka”): brzmienia pokazują tylko jego wycinek.
    const focus = markedRow(source);
    const query = new URLSearchParams({ dzielo: source.dzielo, jednostka: source.jednostka });
    if (focus) query.set("wiersz", focus);
    const response = await fetch(`/api/przepis/historia?${query}`);
    if (expired(response)) return;
    const versions = response.ok ? await response.json() : [];
    const list = element("div", "history");
    // Od najnowszego; rozwinięte jest najnowsze brzmienie wcześniejsze niż cytowane (późniejsze — np. tabela opłat
    // nowszego cyklu — stoją wyżej z dopiskiem), reszta zwinięta do nagłówka z okresem.
    const others = versions.filter((version) => version.tekst !== source.tekst || version.od !== source.od).reverse();
    const opened = Math.max(0, others.findIndex((version) => !source.od || (version.od || "") < source.od));
    if (!others.length) list.append(element("p", "history-none", "Ten przepis nie miał innego brzmienia od 1 października 2019 r."));
    else if (focus && others.some((version) => version.wycinek)) {
      list.append(element("p", "history-none", `Wycinek dla wiersza „${focus}”; pełną tabelę pokazuje przycisk pod nim.`));
    }
    others.forEach((version, place) => {
      const item = element("details", "history-item");
      const summary = element("summary", "history-summary");
      const span = version.do ? `Od ${polishDate(version.od)} do ${polishDate(dayBefore(version.do))}`
        : `Od ${polishDate(version.od)}`;
      // Po zmianie numeracji pokazujemy ówczesny odpowiednik, a nie przepis, który wtedy miał ten numer.
      const moved = version.odpowiednik ? `, jako ${version.odpowiednik.oznaczenie}` : "";
      const later = source.od && version.od && version.od > source.od ? " (późniejsze)" : "";
      summary.append(icon("chevron"), element("span", "history-span",
        `${span}${moved}${version.przyszly ? " (jeszcze nie obowiązuje)" : later}`));
      // Inny tytuł pod tym samym oznaczeniem („załącznik nr 1” był kiedyś tabelą opłat za powtarzanie zajęć).
      if (version.tytul && version.tytul !== source.tytul) summary.append(element("span", "history-title", version.tytul));
      item.append(summary);
      const fill = () => {
        if (item.dataset.filled) return;
        item.dataset.filled = "true";
        item.append(historyBody(version, focus));
      };
      item.addEventListener("toggle", () => { if (item.open) fill(); }); // treść starszych powstaje przy rozwinięciu
      if (place === opened) {
        item.open = true;
        fill();
      }
      list.append(item);
    });
    article.append(list);
    label.textContent = "Ukryj wcześniejsze brzmienia";
  } catch {
    announce("Nie udało się wczytać wcześniejszych brzmień. Spróbuj ponownie.");
  } finally {
    button.disabled = false;
  }
}

// Nazwa pierwszego wiersza tabeli zaznaczonego w odpowiedzi (kwota z odpowiedzi), np. „Informatyka”.
function markedRow(source) {
  for (const block of source.bloki || []) {
    if (block.typ !== "tabela") continue;
    const row = block.wiersze.find((item) => item.zaznaczony && item.komorki);
    if (row) return row.komorki[0];
  }
  return null;
}

// Treść wcześniejszego brzmienia: przy tabeli z zaznaczonym wierszem tylko jego wycinek (z nagłówkiem wydziału)
// i przycisk „Pokaż pełną tabelę”; inaczej cała treść.
function historyBody(version, focus) {
  const shown = version.odpowiednik || version;
  const box = element("div", "history-body");
  if (!version.wycinek) {
    box.append(renderBody(shown));
    return box;
  }
  if (version.wycinek.wiersze.length) box.append(renderTable(version.wycinek));
  else box.append(element("p", "history-missing", `W tym brzmieniu nie ma wiersza „${focus}”.`));
  const full = element("button", "chip", "Pokaż pełną tabelę");
  full.type = "button";
  full.addEventListener("click", () => {
    const body = renderBody(shown);
    full.replaceWith(body);
    body.setAttribute("tabindex", "-1");
    body.focus({ preventScroll: true });
  });
  box.append(full);
  return box;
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
  state.dialog = null;
  renderContext(null);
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
    const cycle = /^\d{4}\/\d{4}$/.test(stored.pytanie.trim());
    const turn = addTurn(previous === "dopytanie" && cycle ? `Rocznik: ${stored.pytanie}` : stored.pytanie);
    turn.day = stored.dzien;
    renderAnswer(turn, answer);
    state.turns.push({ pytanie: answer.pytanie_rozumiane || stored.pytanie, rodzaj: answer.rodzaj,
      odpowiedz: answer.tekst, dzien: stored.dzien });
    previous = answer.rodzaj;
  }
  // Wybór rocznika ma sens tylko pod ostatnią odpowiedzią.
  const lastAnswer = messages.lastElementChild;
  for (const box of messages.querySelectorAll(".replies")) if (!lastAnswer?.contains(box)) box.remove();
  const last = data.tury.at(-1);
  if (last?.dzien) setDay(last.dzien, { quiet: true });
  // Stan rozmowy z ostatniej wymiany: kolejne pytanie kontynuuje rozmowę (podmiot, rama, pokazane listy).
  state.dialog = last?.odpowiedz?.stan || null;
  renderContext(last?.odpowiedz?.kontekst || null);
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
  if (status.logowanie) profile.load();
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
