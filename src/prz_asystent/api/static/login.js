"use strict";

// Strona logowania: przykłady pytań z odpowiedziami z dokumentów w bazie asystenta (stan na listopad 2026 r.),
// ich wyświetlanie w oknie przykładu, oś czasu w pasie u dołu i komunikaty o błędach logowania.

const DEMO = [
  {
    question: "Czy po pierwszym roku mogę wziąć urlop bez podawania powodu?",
    answer: "Tak. Po zaliczeniu pierwszego roku studiów pierwszego stopnia możesz dostać urlop nieuwarunkowany na najwyżej rok, raz w trakcie studiów.",
    title: "§ 46 ust. 8",
    document: "Regulamin studiów",
    quote: ["Student, który zaliczył co najmniej pierwszy rok studiów na studiach pierwszego stopnia […] ",
      "może otrzymać urlop nieuwarunkowany", ", o którym mowa w ust. 1 pkt 4, na okres nie dłuższy niż rok."],
  },
  {
    question: "Ile kosztuje semestr zaocznej informatyki pierwszego stopnia dla rocznika 2025/2026?",
    answer: "3870\u00a0zł za semestr. Na studiach drugiego stopnia semestr informatyki kosztuje 3640\u00a0zł.",
    title: "Załącznik nr 1: Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych",
    document: "Wysokość opłat, zarządzenie nr 35/2025",
    table: { columns: ["", "studia I stopnia", "studia II stopnia"], group: "Wydział Elektrotechniki i Informatyki",
      rows: [["Elektrotechnika", "3750", "4020"], ["Informatyka", "3870", "3640"]], marked: 1 },
  },
  {
    question: "Jaką średnią trzeba mieć na dyplom z wyróżnieniem?",
    answer: "Co najmniej 4,600. To nie jedyny warunek: potrzebne są też oceny bardzo dobre z weryfikacji efektów uczenia się i z pracy dyplomowej złożonej w terminie oraz postępowanie zgodne ze ślubowaniem.",
    title: "§ 54 ust. 3",
    document: "Regulamin studiów",
    quote: ["Absolwent może otrzymać dyplom z wyróżnieniem, pod warunkiem, że […] uzyskał średnią ocen z przebiegu studiów […] ",
      "nie niższą niż 4,600", ";"],
  },
  {
    question: "Ile wynosi ryczałt green travel przy wyjeździe na studia na odległość 1200 km?",
    answer: "417\u00a0€ na uczestnika, bo 1200\u00a0km mieści się w przedziale od 500 do 1999\u00a0km. Przy podróży standardowej ryczałt wynosi 309\u00a0€.",
    title: "Erasmus+ — zasady dofinansowania wyjazdów studentów na studia",
    document: "Dział Współpracy Międzynarodowej",
    table: { columns: ["odległość", "green travel", "standardowa"],
      rows: [["od 100 do 499 km", "285 €", "211 €"], ["od 500 do 1999 km", "417 €", "309 €"],
        ["od 2000 do 2999 km", "535 €", "395 €"]], marked: 1 },
  },
  {
    question: "Ile wynosi kaucja za akademik w roku akademickim 2026/2027?",
    answer: "1000\u00a0zł dla studentów i doktorantów Politechniki Rzeszowskiej. Kaucja jest zwrotna, a przy jednoosobowym zamieszkaniu w pokoju dwu- lub trzyosobowym równa się miesięcznej opłacie za ten pokój.",
    title: "§ 5 ust. 1",
    document: "Cennik opłat za zakwaterowanie w domach studenckich w roku akademickim 2026/2027",
    quote: ["[…] ustala się kaucję zwrotną […] dla studentów/doktorantów Politechniki Rzeszowskiej – ",
      "1000,00 zł", ". W przypadku jednoosobowego zamieszkania w pokoju 2 lub 3 osobowym kaucja równa jest 1 miesięcznej wysokości opłaty […]."],
  },
];

// Tempo pętli: wpisywanie pytania (ms na znak), chwila po „wysłaniu”, „Szukam przepisów”, odpowiedź słowo po słowie,
// przejścia etapów. Jeden przykład trwa ok. 11–12 s.
const PACE = { letter: 30, send: 250, search: 900, word: 40, fade: 300 };

const demoCalm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const demoWait = (ms) => new Promise((resolve) => setTimeout(resolve, demoCalm ? 0 : ms));

function demoNode(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Cytowany fragment: zdanie z zakreślonymi słowami albo wiersze tabeli z zaznaczonym wierszem.
function demoQuote(example) {
  const box = demoNode("div", null, "demo-quote");
  if (example.quote) {
    const text = demoNode("p");
    text.append(example.quote[0], demoNode("mark", example.quote[1]), example.quote[2]);
    box.append(text);
    return box;
  }
  const table = demoNode("table");
  const head = demoNode("tr");
  example.table.columns.forEach((name) => head.append(demoNode("th", name)));
  table.append(head);
  if (example.table.group) {
    const group = demoNode("tr", null, "group");
    const cell = demoNode("th", example.table.group);
    cell.colSpan = example.table.columns.length;
    group.append(cell);
    table.append(group);
  }
  example.table.rows.forEach((cells, index) => {
    const row = demoNode("tr", null, index === example.table.marked ? "marked" : "");
    cells.forEach((value, place) => row.append(demoNode(place ? "td" : "th", value)));
    table.append(row);
  });
  box.append(table);
  return box;
}

function demoSource(example) {
  const source = demoNode("div", null, "demo-source");
  const names = demoNode("div");
  names.append(demoNode("strong", example.title), demoNode("span", example.document));
  source.append(demoNode("span", "1", "citation-number"), names);
  return source;
}

// Cała odpowiedź naraz (do pomiarów i przy ograniczonym ruchu).
function demoAnswer(example) {
  const answer = demoNode("div", null, "demo-answer");
  answer.append(demoNode("p", example.answer, "demo-answer-text"), demoSource(example), demoQuote(example));
  return answer;
}

// „Szukam przepisów” z kropkami, jak w aplikacji, zamiast pustego miejsca przed odpowiedzią.
function demoWorking() {
  const working = demoNode("p", null, "working");
  const dots = demoNode("span", null, "dots");
  dots.append(demoNode("span"), demoNode("span"), demoNode("span"));
  working.append(dots, demoNode("span", "Szukam przepisów"));
  return working;
}

// Szkic odpowiedzi (szare linie i ramka cytatu) w czasie wpisywania pytania: miejsce na odpowiedź nie jest puste.
function demoGhost() {
  const ghost = demoNode("div", null, "demo-ghost");
  const lines = demoNode("div", null, "ghost-lines");
  for (const width of ["94%", "86%", "58%"]) {
    const line = demoNode("span", null, "ghost-line");
    line.style.width = width;
    lines.append(line);
  }
  const source = demoNode("div", null, "ghost-source");
  source.append(demoNode("span", null, "ghost-badge"), demoNode("span", null, "ghost-line"));
  const quote = demoNode("div", null, "ghost-quote");
  for (const width of ["100%", "92%", "70%"]) {
    const line = demoNode("span", null, "ghost-line");
    line.style.width = width;
    quote.append(line);
  }
  ghost.append(lines, source, quote);
  return ghost;
}

// Etap w oknie zastępuje poprzedni płynnie: stary znika, nowy się pojawia.
async function demoSwap(container, next) {
  const current = container.firstElementChild;
  if (current) {
    current.dataset.leaving = "";
    await demoWait(PACE.fade);
  }
  next.classList.add("demo-stage");
  container.replaceChildren(next);
}

// Wpisywanie pytania litera po literze.
async function demoType(node, text) {
  if (demoCalm) {
    node.textContent = text;
    return;
  }
  node.textContent = "";
  for (const letter of text) {
    node.textContent += letter;
    await demoWait(PACE.letter);
  }
}

// Odpowiedź pisze się słowo po słowie, potem pojawia się przepis, a na końcu cytat z zakreśleniem.
async function demoWrite(container, example) {
  if (demoCalm) {
    container.replaceChildren(demoAnswer(example));
    return;
  }
  const answer = demoNode("div", null, "demo-answer");
  const text = demoNode("p", null, "demo-answer-text");
  answer.append(text);
  await demoSwap(container, answer);
  for (const word of example.answer.split(" ")) {
    text.append(demoNode("span", `${word} `, "demo-word"));
    await demoWait(PACE.word);
  }
  await demoWait(200);
  const source = demoSource(example);
  source.classList.add("demo-reveal");
  answer.append(source);
  await demoWait(250);
  const quote = demoQuote(example);
  quote.classList.add("demo-reveal");
  answer.append(quote);
}

// Wysokość okna: najwyższe pole pytania i najdłuższa odpowiedź przy obecnej szerokości. Żadna odpowiedź się nie ucina,
// a okno nie zmienia wysokości w trakcie pętli, także gdy pytanie ma więcej linii (tylko przy zmianie szerokości).
function demoFit(answer) {
  const frame = answer.parentElement;
  const hidden = "position: absolute; visibility: hidden; height: auto;";
  const answerProbe = demoNode("div", null, "window-answer");
  answerProbe.style.cssText = `${hidden} width: ${answer.clientWidth}px`;
  const fieldProbe = demoNode("div", null, "demo-field");
  fieldProbe.style.cssText = `${hidden} width: ${frame.querySelector(".demo-field").offsetWidth}px`;
  const question = demoNode("span", null, "demo-typed");
  fieldProbe.append(question, demoNode("span", null, "demo-send"));
  frame.append(answerProbe, fieldProbe);
  let answerHeight = 0;
  let fieldHeight = 0;
  for (const example of DEMO) {
    answerProbe.replaceChildren(demoAnswer(example));
    question.textContent = example.question;
    answerHeight = Math.max(answerHeight, answerProbe.offsetHeight);
    fieldHeight = Math.max(fieldHeight, fieldProbe.offsetHeight);
  }
  answerProbe.remove();
  fieldProbe.remove();
  const style = getComputedStyle(frame);
  const edges = ["paddingTop", "paddingBottom", "borderTopWidth", "borderBottomWidth"]
    .reduce((sum, side) => sum + parseFloat(style[side]), 0);
  frame.style.setProperty("--window", `${Math.ceil(edges + fieldHeight + answerHeight)}px`);
}

// Czas na przeczytanie odpowiedzi i cytatu, zanim pojawi się następny przykład.
function demoReading(example) {
  const quoted = example.quote ? example.quote.join("") : example.table.rows.flat().join(" ");
  return Math.min(6500, 4000 + 8 * (example.answer.length + quoted.length));
}

(function showLoginError() {
  const ERRORS = {
    usos: "USOS nie odpowiada. Spróbuj zalogować się za kilka minut.",
    odmowa: "Logowanie przerwane. Bez zgody w USOS asystent nie może potwierdzić konta.",
    wygaslo: "Logowanie trwało zbyt długo albo zaczęło się w innej karcie. Spróbuj jeszcze raz.",
    limit: "Zbyt wiele prób logowania z tego adresu. Spróbuj za kilka minut.",
  };
  const code = new URLSearchParams(location.search).get("blad");
  if (code && ERRORS[code]) {
    document.getElementById("blad-tekst").textContent = ERRORS[code];
    document.getElementById("blad").hidden = false;
  }
})();

// Podpowiedź znacznika łączącego kilka aktów: dzień po dniu, najpierw dokumenty uczelni; przy wielu aktach
// najwyżej TIP_LINES z nich i liczba pozostałych.
const TIP_LINES = 8;

function others(count) {
  if (count === 1) return "i 1 inny akt";
  const few = count % 10 >= 2 && count % 10 <= 4 && (count % 100 < 10 || count % 100 >= 20);
  return `i ${count} ${few ? "inne akty" : "innych aktów"}`;
}

function clusterTip(items) {
  if (items.length === 1) return items[0].title;
  const shown = [...items].sort((a, b) => (a.kind === b.kind ? a.time - b.time : a.kind === "uczelnia" ? -1 : 1))
    .slice(0, TIP_LINES).sort((a, b) => a.time - b.time);
  const lines = [];
  let day = null;
  for (const item of shown) {
    if (item.date !== day) lines.push(item.date);
    day = item.date;
    lines.push(`– ${item.desc}`);
  }
  if (items.length > shown.length) lines.push(others(items.length - shown.length));
  return lines.join("\n");
}

// Znaczniki, które przy danej szerokości osi stałyby bliżej niż suma promieni, pierścienia (--ring) i 1 px, łączymy
// w jeden — zawsze najbardziej nachodzącą parę sąsiadów, aż żadna nie nachodzi; połączony stoi w średnim położeniu
// swoich aktów. Kolor „dokumenty uczelni”, jeśli jest wśród nich choć jeden dokument uczelni, inaczej „zmiany ustawy”.
function clusterMarks(items, width, radius, ring) {
  const groups = items.map((item) => ({ items: [item], x: item.share * width }));
  const kind = (group) => (group.items.some((item) => item.kind === "uczelnia") ? "uczelnia" : "ustawa");
  for (;;) {
    let worst = 0;
    let deficit = 0;
    for (let i = 1; i < groups.length; i += 1) {
      const need = radius[kind(groups[i - 1])] + radius[kind(groups[i])] + ring + 1;
      const missing = need - (groups[i].x - groups[i - 1].x);
      if (missing > deficit) {
        deficit = missing;
        worst = i;
      }
    }
    if (!worst) break;
    const merged = [...groups[worst - 1].items, ...groups[worst].items];
    const x = merged.reduce((sum, item) => sum + item.share * width, 0) / merged.length;
    groups.splice(worst - 1, 2, { items: merged, x });
  }
  return groups.map((group) => ({ ...group, kind: kind(group) }));
}

// Oś czasu w pasie u dołu: znaczniki (dni nowych tekstów dokumentów i zmian ustawy) wstawia serwer z bazy; tu lata,
// położenie na osi, która biegnie od 1 października 2019 r. do kilku miesięcy po dziś albo po ostatnim znaczniku,
// i łączenie bliskich znaczników, liczone od nowa przy każdej zmianie szerokości osi.
(function placeTimeline() {
  const line = document.getElementById("os");
  if (!line) return;
  const DAY = 86400000;
  const today = new Date();
  const now = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const sources = [...line.querySelectorAll(".band-mark")];
  const start = Date.parse(line.dataset.start);
  const end = Math.max(now, ...sources.map((mark) => Date.parse(mark.dataset.day))) + 150 * DAY;
  const share = (time) => Math.min(1, Math.max(0, (time - start) / (end - start)));
  const at = (time) => `${share(time) * 100}%`;
  let previous = line.querySelector(".band-track");
  for (let year = new Date(start).getUTCFullYear() + 1; Date.UTC(year, 0, 1) <= end; year += 1) {
    const label = demoNode("span", String(year), "band-year");
    label.style.setProperty("--at", at(Date.UTC(year, 0, 1)));
    previous.after(label);
    previous = label;
  }
  const todayMark = document.getElementById("dzis");
  todayMark.style.setProperty("--at", at(now));

  // Znaczniki z serwera są danymi: rysujemy połączone, w miejscu tamtych (przed znacznikiem dzisiejszego dnia).
  const items = sources.map((mark) => ({
    time: Date.parse(mark.dataset.day), kind: mark.dataset.kind, title: mark.title,
    date: mark.dataset.date || "", desc: mark.dataset.desc || mark.title,
  })).sort((a, b) => a.time - b.time);
  items.forEach((item) => { item.share = share(item.time); });
  const measure = (kind) => {
    const probe = demoNode("span", null, "band-mark");
    probe.dataset.kind = kind;
    probe.style.visibility = "hidden";
    line.append(probe);
    const size = { radius: probe.offsetWidth / 2, ring: parseFloat(getComputedStyle(probe).getPropertyValue("--ring")) || 0 };
    probe.remove();
    return size;
  };
  sources.forEach((mark) => mark.remove());
  const big = measure("uczelnia");
  const radius = { uczelnia: big.radius, ustawa: measure("ustawa").radius };

  let drawn = [];
  let drawnWidth = 0;
  function draw() {
    const width = line.clientWidth;
    if (!width || width === drawnWidth) return;
    const first = !drawnWidth;
    drawnWidth = width;
    drawn.forEach((node) => node.remove());
    drawn = clusterMarks(items, width, radius, big.ring).map((group, index) => {
      const node = demoNode("span", null, "band-mark");
      node.dataset.kind = group.kind;
      node.title = clusterTip(group.items);
      node.style.setProperty("--at", `${(group.x / width) * 100}%`);
      if (first) node.style.setProperty("--i", String(index));
      else node.dataset.static = "";
      line.insertBefore(node, todayMark);
      return node;
    });
  }
  draw();
  if ("ResizeObserver" in window) new ResizeObserver(() => requestAnimationFrame(draw)).observe(line);
  else window.addEventListener("resize", () => requestAnimationFrame(draw));
})();

// Pętla przykładów w oknie (#pole, #odpowiedz): pytanie się wpisuje (pod nim szkic odpowiedzi), „wysłanie”,
// „Szukam przepisów”, odpowiedź z przepisem, czas na przeczytanie, następny przykład. Przy ograniczonym ruchu zostaje
// pierwszy przykład.
window.addEventListener("DOMContentLoaded", () => {
  const field = document.getElementById("pole");
  const answer = document.getElementById("odpowiedz");
  const send = document.getElementById("wyslij");
  if (!field || !answer) return;

  // Pomiar po wczytaniu krojów pisma; przy zmianie szerokości strony od nowa.
  let resized = null;
  document.fonts.ready.then(() => demoFit(answer));
  window.addEventListener("resize", () => {
    clearTimeout(resized);
    resized = setTimeout(() => demoFit(answer), 150);
  });

  // Po „wysłaniu” pytanie zostaje w polu, ale bez migającego kursora; wraca przy następnym pytaniu.
  async function show(index) {
    const example = DEMO[index];
    if (field.textContent) field.dataset.leaving = "";
    await demoSwap(answer, demoGhost());
    delete field.dataset.leaving;
    delete field.dataset.sent;
    await demoType(field, example.question);
    field.dataset.sent = "";
    if (send && !demoCalm) {
      send.dataset.pressed = "";
      await demoWait(160);
      delete send.dataset.pressed;
    }
    await demoWait(PACE.send);
    await demoSwap(answer, demoWorking());
    await demoWait(PACE.search);
    await demoWrite(answer, example);
    if (demoCalm) return;
    await demoWait(demoReading(example));
    show((index + 1) % DEMO.length);
  }

  show(0);
});
