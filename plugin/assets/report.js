"use strict";
// Everything that comes from the notes is written as text, never as HTML.
const D = JSON.parse(document.getElementById("data").textContent), T = D.text;
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};
// `code` between backticks becomes <code>, still as text
const rich = (node, text) => {
  text.split(/(`[^`]+`)/).forEach((part) => node.append(/^`.+`$/.test(part) ? el("code", "", part.slice(1, -1)) : part));
  return node;
};

$("course").textContent = D.course;
$("date").textContent = D.date;
$("headline").textContent = D.headline;
$("lead").textContent = D.lead;
$("strip-title").textContent = T.strip;
$("gates-title").textContent = T.gates;
$("findings-title").textContent = T.findings;
$("kept-title").textContent = T.kept;
$("limits-title").textContent = T.limitsTitle;
$("limits").textContent = T.limits;
$("empty").textContent = T.empty;

for (const [kind, label] of D.kinds) {
  if (!D.totals[kind]) continue;
  const li = el("li");
  li.append(el("i", kind), el("b", "", D.totals[kind].toLocaleString(D.lang)), label);
  $("key").append(li);
}

const kindName = Object.fromEntries(D.kinds);
// short notebooks get wider marks, so the longest module fills the row
$("strip").style.setProperty("--step", Math.max(4, Math.min(12, Math.floor(640 / Math.max(1, ...D.modules.map((m) => m.marks.length))))) + "px");
for (const m of D.modules) {
  const row = el("div", "row"), title = el("div", "title");
  title.append(el("span", "", m.number || ""), el("span", "", m.title));
  row.append(title);
  if (m.marks.length) {
    const marks = el("div", "marks");
    marks.setAttribute("role", "img");
    marks.setAttribute("aria-label", m.summary);
    for (const [line, kind, text] of m.marks) {
      const mark = el("i", kind);
      mark.tip = [line, kind, text];
      marks.append(mark);
    }
    row.append(marks);
  } else row.append(el("div", "nothing", m.empty));
  row.append(el("div", "state " + m.state, m.stateName));
  $("strip").append(row);
}
const tip = $("tip");
$("strip").addEventListener("pointermove", (e) => {
  const about = e.target.tip;
  tip.hidden = !about;
  if (!about) return;
  tip.replaceChildren(`${T.line} ${about[0]}: ${kindName[about[1]]}`, el("code", "", about[2]));
  const box = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(e.clientX - 20, innerWidth - box.width - 8)) + "px";
  tip.style.top = (e.clientY + 24 + box.height > innerHeight ? e.clientY - box.height - 16 : e.clientY + 24) + "px";
});
$("strip").addEventListener("pointerleave", () => { tip.hidden = true; });

const head = el("tr");
head.append(el("th", "", T.module), ...D.gateNames.map((g) => el("th", "", g)));
const thead = el("thead"), tbody = el("tbody");
thead.append(head);
for (const m of D.modules.filter((m) => m.gates)) {
  const tr = el("tr");
  tr.append(el("th", "", `${m.number}  ${m.title}`));
  for (const [state, count] of m.gates) {
    const td = el("td", state, state === "passed" ? "✓" : state === "failed" ? String(count) : "–");
    td.title = T[state];
    td.setAttribute("aria-label", T[state] + (count ? ` (${count})` : ""));
    tr.append(td);
  }
  tbody.append(tr);
}
$("gates").append(thead, tbody);

const item = (f, reason) => {
  const li = el("li");
  li.append(el("span", "sev " + f.severity, f.severity), el("span", "where", (f.module ? `M${f.module} ` : "") + `L${f.line}`), rich(el("p"), f.message));
  if (f.excerpt) li.append(el("pre", "", f.excerpt));
  if (reason) li.append(rich(el("div", "reason"), `${T.because}: ${f.accepted}`));
  return li;
};
let severity = "", module = "", query = "";
const show = () => {
  const found = D.findings.filter((f) => (!severity || f.severity === severity) && (module === "" || f.module === +module) &&
    (!query || (f.message + " " + f.excerpt).toLowerCase().includes(query)));
  $("findings").replaceChildren(...found.map((f) => item(f)));
  $("empty").hidden = found.length > 0;
};
const counts = {};
for (const f of D.findings) counts[f.severity] = (counts[f.severity] || 0) + 1;
for (const s of ["", "S1", "S2", "S3", "S4"]) {
  if (s && !counts[s]) continue;
  const b = el("button", "", s ? `${s}  ${counts[s]}` : `${T.all}  ${D.findings.length}`);
  b.type = "button";
  b.title = s ? T[s] : "";
  b.setAttribute("aria-pressed", s === severity);
  b.addEventListener("click", () => {
    severity = s;
    for (const other of $("filters").querySelectorAll("button")) other.setAttribute("aria-pressed", other === b);
    show();
  });
  $("filters").append(b);
}
const pick = el("select");
pick.setAttribute("aria-label", T.module);
pick.append(new Option(T.anyModule, ""), ...D.modules.map((m) => new Option(m.number ? `${m.number}  ${m.title}` : m.title, m.number)));
pick.addEventListener("change", () => { module = pick.value; show(); });
const search = el("input");
search.type = "search";
search.placeholder = T.search;
search.setAttribute("aria-label", T.search);
search.addEventListener("input", () => { query = search.value.trim().toLowerCase(); show(); });
$("filters").append(pick, search);
show();

if (D.kept.length) {
  $("kept").hidden = false;
  $("kept-list").append(...D.kept.map((f) => item(f, true)));
}
for (const [name, value] of D.facts) $("facts").append(el("dt", "", name), el("dd", "", value));
