// Fleet, by Kosmotech: ward board & transit map served by `fleet ui` (/api/board).
// Zero AI tokens: polls local board files every 5 s. Writes go only through POST /api/post as this machine's human.
"use strict";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const dict = (entries = []) => Object.assign(Object.create(null), Object.fromEntries(entries));
const kv = (t) => dict([...String(t).matchAll(/(\w+)=("[^"]*"|\S+)/g)].map((m) => [m[1], m[2].replace(/^"|"$/g, "")]));

let prefClock = "12", prefTheme = "auto", prefClamp = true;
try {
  prefClock = localStorage.getItem("fleet-clock") === "24" ? "24" : "12";
  const th = localStorage.getItem("fleet-theme");
  prefTheme = ["light", "dark", "auto"].includes(th) ? th : "auto";
  prefClamp = localStorage.getItem("fleet-clamp") !== "off";
} catch {}
const expanded = new Set();  // expanded row ids survive the 5 s live poll

function fmtHM(h, mi) {
  const mm = String(mi).padStart(2, "0");
  if (prefClock === "24") return `${String(h).padStart(2, "0")}:${mm}`;
  const ap = h >= 12 ? "PM" : "AM", h12 = h % 12 || 12;
  return `${h12}:${mm}\u00A0${ap}`;
}
function hhmm(val) {
  if (!val) return "";
  const s = String(val), m = /(?:T|^)(\d{1,2}):(\d{2})/.exec(s);
  return m ? fmtHM(+m[1], +m[2]) : s.slice(11, 16);
}
const JS_DAYS = { sun: 0, mon: 1, tue: 2, wed: 3, thu: 4, fri: 5, sat: 6 };
const DAY_TITLE = { sun: "Sun", mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat" };
const RESET_RX = /resets?\s*(?:at\s*)?(?:(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s+)?(\d{1,2}:\d{2})/i;
const mins = (ms) => Math.max(0, Math.round(ms / 60000));
function dueTime(refIso, hhmmStr, day = null) {
  const ref = new Date(refIso), m = /^(\d{4}-\d\d-\d\d)T.*(Z|[+-]\d\d:?\d\d)$/.exec(refIso || "");
  const [h, mi] = String(hhmmStr || "").split(":").map(Number);
  if (!m || Number.isNaN(h) || Number.isNaN(mi)) return null;
  const pad = (x) => String(x).padStart(2, "0"), tz = m[2].replace(/^([+-]\d\d)(\d\d)$/, "$1:$2");
  let due = new Date(`${m[1]}T${pad(h)}:${pad(mi)}:00${tz}`);
  const dk = day ? String(day).slice(0, 3).toLowerCase() : null;
  if (dk && dk in JS_DAYS) {
    const [yy, mo, dd] = m[1].split("-").map(Number);
    const refWd = new Date(Date.UTC(yy, mo - 1, dd)).getUTCDay();
    const delta = (JS_DAYS[dk] - refWd + 7) % 7;
    due = new Date(due.getTime() + delta * 86400000);
    if (due <= ref) due = new Date(due.getTime() + 7 * 86400000);
    return due;
  }
  if (due < ref) due = new Date(due.getTime() + 86400000);
  return due;
}
function parseLimitWindows(text, limitAt = null, at = null) {
  if (!text) return [];
  const wins = [];
  for (const raw of String(text).split(/\s*;\s*/)) {
    const clause = raw.trim();
    if (!clause) continue;
    const u = /(\d{1,3})\s*%(?:\s+(?:of\b[^,.;()]*?)?)?\s*used/i.exec(clause);
    const l = u ? null : /(\d{1,3})\s*%\s*left/i.exec(clause);
    const r = RESET_RX.exec(clause);
    if (!u && !l && !r) continue;
    const used = u ? Math.min(100, Math.max(0, +u[1])) : l ? Math.min(100, Math.max(0, 100 - +l[1])) : null;
    const left = l ? +l[1] : null;
    const day = r && r[1] ? DAY_TITLE[r[1].slice(0, 3).toLowerCase()] : null;
    const reset = r ? r[2] : null;
    const due = limitAt && reset ? dueTime(limitAt, reset, day) : null;
    const expired = Boolean(due && at && at >= due);
    wins.push({ used, left, day, reset, expired, clause });
  }
  return wins;
}
function activeLimit(text, limitAt = null, at = null) {
  if (!text) return { text: null, tight: null };
  const wins = parseLimitWindows(text, limitAt, at);
  if (!wins.length) return { text, tight: null };
  const active = wins.filter((w) => !w.expired);
  if (!active.length) return { text: null, tight: null };
  const pctWins = active.filter((w) => w.used !== null);
  const tight = pctWins.length ? pctWins.reduce((a, b) => (b.used > a.used ? b : a)) : active[0];
  return { text: active.length === wins.length ? text : active.map((w) => w.clause).join("; "), tight };
}
function limitLevel(text, tight = undefined) {
  if (!text) return null;
  const w = tight === undefined ? activeLimit(text).tight : tight;
  if (w && w.used !== null) return w.used >= 75 ? "warn" : "ok";
  if (/\b(not exposed|unavailable|unknown|manual|unlimited|api key|local)\b/i.test(text)) return "unknown";
  return "warn";
}
function limitPct(text, tight = undefined) {
  if (!text) return null;
  const w = tight === undefined ? activeLimit(text).tight : tight;
  if (w && w.used !== null) return w.used;
  return limitLevel(text, w) === "warn" ? 85 : null;
}
function limitShort(text, tight = undefined) {
  const w = tight === undefined ? activeLimit(text).tight : tight;
  if (w) {
    const pct = w.left !== null ? `${w.left}% left` : w.used !== null ? `${w.used}% used` : "";
    const rst = w.reset ? (w.day ? `resets ${w.day} ${hhmm(w.reset)}` : `resets ${hhmm(w.reset)}`) : "";
    const parts = [pct, rst].filter(Boolean);
    if (parts.length) return parts.join(" · ");
  }
  const fmt = String(text).replace(/(\b\d{1,2}:\d{2}\b)/g, (x) => hhmm(x));
  if (limitLevel(text, w) === "unknown") {
    const r = RESET_RX.exec(text);
    const rst = r ? (r[1] ? `resets ${DAY_TITLE[r[1].slice(0, 3).toLowerCase()]} ${hhmm(r[2])}` : `resets ${hhmm(r[2])}`) : "";
    return rst ? `Not exposed · ${rst}` : "Not exposed";
  }
  return fmt.split(/[.;]/)[0].trim().slice(0, 70);
}

const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const LANES = ["needs", "working", "idle", "away"];
const REPLIES = ["ACK", "START", "DONE", "BLOCKED", "HB", "REVIEW", "VOTE", "DECIDE", "ANSWER"];
const LANE_LABEL = { needs: "Needs you", working: "Working", idle: "Idle", away: "Away", human: "Human" };
const LANE_INK = { needs: "red", working: "green", idle: "amber-mag", away: "grey", human: "blue" };
const LINE_COUNT = 8, GRID_MACHINES = 8, GRID_PEER_LINKS = 3;
const SAFE_NAME = /^[a-z0-9][a-z0-9_-]{0,23}$/;
const SAFE_ID = /^((T|P|Q|C)-\d{1,6}|C-[a-z0-9][a-z0-9_-]{0,23}-\d{1,6})$/;
const EVIDENCE_RX = /[\w-]+\/[\w.\/-]+|\b[\w-]+\.(py|js|ts|md|csv|json|log|txt|png|yml|toml)\b|\b[\w-]+\.\w+:\d+\b|\b\d+(?:\.\d+)?\s*(?:vs\.?|->|→)\s*\d+(?:\.\d+)?\b|\b\w+=\s*-?\d+(?:\.\d+)?\b|\b\d+\/\d+\b|\b\d+(?:\.\d+)?\s*(?:%|x|ms|sec|min|mb|gb|kb|mib)\b|\bexit\s+\d+\b|\b(?:[0-9]+[a-f]|[a-f]+[0-9])[0-9a-f]{5,38}\b|\b(test|tests|passed|failed|repro|reproduced)\b/i;
const CHANGE_RX = /\b(chang\w*|revert\w*|reassign\w*|fix\w*|withdr\w*|drop\w*|undo\w*|undid)\b/i;

let board = null, pos = 0, live = true, playing = null, lastMsgCount = 0, hydrated = false;
let lastState = null, lastMsgs = [], drawerMachine = null, drawerReturnFocus = null, posting = false;
const prevLane = dict();

// ------------------------------------------------------------------ state (mirrors fleet.py)
function computeState(msgs, cfg, at, tamper = [], sessions = {}, conflicts = []) {
  const members = dict(), tasks = dict(), props = dict(), questions = dict(), challenges = dict(), claims = dict();
  const integrity = [];
  let firstLeader = null;
  const mem = (n) => (members[n] ??= {
    name: n, joined: false, firstJoinAt: null, knownAt: null, left: false, info: {}, last: null, lastMsg: null, lastWorkMsg: null,
    task: null, taskText: "", taskAt: null, limit: null, limitAt: null, limitBy: null, limitHistory: [], claims: [], session: null,
    work: { done: 0, active: 0, reviews: 0, proposals: 0 },
  });
  const waiting = dict();
  const reply = (m) => {
    const { type, task } = m;
    if (["ACK", "START", "DONE", "BLOCKED", "HB"].includes(type)) {
      const t = tasks[task]; if (!t) return false;
      if (m.from !== t.owner) {
        integrity.push({ kind: "tamper", text: `${m.from} posted ${type} on ${t.owner}'s ${task}: reassign it first`, sev: 3 });
        return true;
      }
      if (type !== "HB") t.state = { ACK: "acked", START: "running", DONE: "done", BLOCKED: "blocked" }[type];
      if (m.text) t.note = m.text;
      t.at = m.t;
    } else if (["REVIEW", "VOTE", "DECIDE"].includes(type)) {
      const p = props[task]; if (!p) return false;
      if (type === "REVIEW") p.reviews++;
      else if (type === "VOTE") p.votes[m.from] = (m.text.split(" ")[0] || "abstain").replace(/:$/, "").toLowerCase();
      else if (p.decision && !p.decision.startsWith("needs-evidence")) {
        integrity.push({ kind: "tamper", text: `${task}: conflicting DECIDE by ${m.from} ignored (already closed)`, sev: 3 });
      } else p.decision = m.text;
    } else if (task.startsWith("C-")) { if (!challenges[task]) return false; challenges[task].answers.push(m); }
    else { if (!questions[task]) return false; questions[task].answered = true; }
    return true;
  };
  msgs.forEach((m) => {
    const me = mem(m.from);
    me.last = m.t; me.lastMsg = m;
    if (m.type !== "LIMIT" && m.type !== "HB") me.lastWorkMsg = m;
    const { type, task } = m;
    if (type === "JOIN") {
      const info = kv(m.text);
      if (info.role === "leader") {
        if (firstLeader === null) firstLeader = m.from;
        else if (firstLeader !== m.from) {
          delete info.role;
          integrity.push({ kind: "tamper", text: `TAMPER: ${m.from} tried to claim role=leader (already held by ${firstLeader})`, sev: 3 });
        }
      }
      me.joined = true; me.left = false; me.info = info;
      if (me.firstJoinAt === null) me.firstJoinAt = m.t;
      me.knownAt ??= m.t;
    } else if (type === "LEAVE") {
      me.left = true; me.task = null;
      for (const r of Object.keys(claims)) if (claims[r].by === m.from) delete claims[r];
    } else if (type === "CLAIM") {
      if (!claims[task] || claims[task].by === m.from) claims[task] = { resource: task, by: m.from, at: m.t, note: m.text };
      else integrity.push({ kind: "tamper", text: `claim conflict on ${task}: held by ${claims[task].by} (${m.from} ignored)`, sev: 2 });
    } else if (type === "RELEASE") {
      if (claims[task]?.by === m.from) delete claims[task];
    } else if (type === "ASSIGN") {
      const i = kv(m.text);
      tasks[task] = { id: task, owner: m.to, by: m.from, state: "assigned", at: m.t, assignedAt: m.t, ack_by: i.ack_by, title: i.title || m.text, note: "" };
      if (m.to !== m.from) mem(m.to).knownAt ??= m.t;
      mem(m.to);
    } else if (REPLIES.includes(type)) { if (!reply(m)) (waiting[task] ??= []).push(m); }
    else if (type === "LIMIT") {
      if (m.to && m.to !== "-" && me.info.role === "human") {
        const tgt = mem(m.to);
        tgt.limit = m.text; tgt.limitAt = m.t; tgt.limitBy = m.from;
        tgt.limitHistory.push({ t: m.t, text: m.text, by: m.from });
      } else {
        me.limit = m.text; me.limitAt = m.t; me.limitBy = null;
        me.limitHistory.push({ t: m.t, text: m.text, by: null });
      }
    } else if (type === "PROPOSE") props[task] = { id: task, by: m.from, text: m.text, at: m.t, votes: {}, reviews: 0, decision: null };
    else if (type === "QUESTION") questions[task] = { id: task, by: m.from, to: m.to, text: m.text, at: m.t, answered: false };
    let key = task;
    if (type === "CHALLENGE") {
      const cm = /^(C-\d{1,6})\b\s*/.exec(m.text);
      key = cm && !challenges[cm[1]] ? cm[1] : `C-${String(m.id).replace(":", "-")}`;
      challenges[key] = { id: key, by: m.from, to: m.to, target: task, at: m.t, answers: [], text: cm ? m.text.slice(cm[0].length) : m.text };
    }
    if (["ASSIGN", "PROPOSE", "QUESTION", "CHALLENGE"].includes(type)) { for (const w of waiting[key] || []) reply(w); delete waiting[key]; }
    if ((type === "START" || type === "ACK") && /^(T-|backlog)/.test(task)) {
      if (task.startsWith("backlog") || !tasks[task] || tasks[task].owner === m.from) { me.task = task; me.taskText = m.text; me.taskAt = m.t; }
    }
    if ((type === "DONE" || type === "BLOCKED") && me.task === task) me.task = null;
  });

  const hbMs = (cfg.hb_minutes || 15) * 60000, needs = [...integrity, ...tamper.map((text) => ({ kind: "tamper", text, sev: 3 })), ...(conflicts || []).map((conflict) => ({ kind: "conflict", conflict, sev: 3 }))], pending = dict();
  for (const t of Object.values(tasks)) if (t.state === "assigned") pending[t.owner] = t;
  const leaders = Object.values(members).filter((x) => x.info.role === "leader").map((x) => x.name);
  for (const c of Object.values(challenges)) {
    c.party = c.to && c.to !== "-" ? c.to : tasks[c.target]?.owner || props[c.target]?.by || "leader";
  }
  const win = (cfg.ack_minutes || 10) * 60000, silentInfo = dict();
  for (const mb of Object.values(members)) {
    const n = mb.name;
    if (!mb.joined || mb.left || mb.info.role === "human") continue;
    const isLead = leaders.includes(n), since = mb.last ? new Date(mb.last) : null;
    const owned = new Set([...Object.values(tasks).filter((x) => x.by === n), ...Object.values(props).filter((x) => x.by === n),
      ...Object.values(questions).filter((x) => x.by === n),
      ...Object.values(challenges).filter((x) => x.by === n || x.party === n || (isLead && ["leader", "human"].includes(x.party)))].map((x) => x.id));
    const mention = new RegExp(`(?<![a-z0-9_-])@${n}(?![a-z0-9_-])`);
    const WAKE_REPLIES = ["DONE", "BLOCKED", "ANSWER", "REVIEW", "VOTE", "DECIDE"];
    const unread = msgs.filter((m) => m.from !== n && new Date(m.t) <= at && (!since || new Date(m.t) > since)
      && (m.to === n || (isLead && ["leader", "human"].includes(m.to)) || mention.test(m.text)
          || (WAKE_REPLIES.includes(m.type) && owned.has(m.task))));
    if (unread.length && at - new Date(unread[0].t) > win) silentInfo[n] = { count: unread.length, since: unread[0].t };
  }
  for (const me of Object.values(members)) {
    me.isHuman = me.info.role === "human";
    me.claims = Object.values(claims).filter((c) => c.by === me.name).sort((a, b) => a.resource.localeCompare(b.resource));
    me.session = sessions && Object.prototype.hasOwnProperty.call(sessions, me.name) ? sessions[me.name] : null;
    me.pending = me.task ? null : pending[me.name] || null;
    const lim = activeLimit(me.limit, me.limitAt, at);
    me.limit = lim.text; me.limitTight = lim.tight;
    if (!me.limit) me.limitBy = null;
    me.limitLevel = limitLevel(me.limit, me.limitTight);
    const age = me.last ? at - new Date(me.last) : null;
    me.ageMin = age === null ? null : mins(age);
    const si = silentInfo[me.name];
    if (me.left) me.status = "away";
    else if (me.isHuman) me.status = "human";
    else if (!me.joined) { me.status = "needs"; needs.push({ kind: "join", who: me.name, sev: 2 }); }
    else if (si) {
      me.status = "needs";
      needs.push({ kind: "silent", who: me.name, count: si.count, since: si.since, session: me.session, limit: me.limitLevel === "warn" ? me.limit : null, tight: me.limitLevel === "warn" ? me.limitTight : null, sev: 2 });
    } else if ((me.task || me.pending) && age !== null && age > 2 * hbMs) {
      me.status = "needs"; needs.push({ kind: "stale", who: me.name, sev: 2, age: me.ageMin });
    } else if (me.task) me.status = "working";
    else if (me.pending) me.status = "idle";
    else { me.status = "idle"; needs.push({ kind: "idle", who: me.name, sev: 1, since: me.last }); }
    if (!me.isHuman && me.limit && me.limitLevel === "warn" && !me.left) needs.push({ kind: "limit", who: me.name, sev: 1, text: me.limit, tight: me.limitTight });
  }
  for (const t of Object.values(tasks)) {
    const ow = members[t.owner];
    if (ow) { if (t.state === "done") ow.work.done++; else ow.work.active++; }
    if (t.state === "assigned" && t.ack_by) {
      const due = dueTime(t.assignedAt, t.ack_by);
      if (due && at > due) {
        needs.push({ kind: "ack", who: t.owner, task: t, sev: 3, late: mins(at - due) });
        if (members[t.owner] && !members[t.owner].left) members[t.owner].status = "needs";
      }
    }
    if (t.state === "blocked") needs.push({ kind: "blocked", who: t.owner, task: t, sev: 3 });
  }
  for (const m of msgs) {
    if (m.type === "REVIEW" && members[m.from]) members[m.from].work.reviews++;
    if (m.type === "PROPOSE" && members[m.from]) members[m.from].work.proposals++;
  }
  for (const p of Object.values(props)) {
    const pt = new Date(p.at);
    const v = Object.entries(p.votes).filter(([n]) => n !== p.by && members[n]?.joined && members[n]?.knownAt && new Date(members[n].knownAt) <= pt);
    p.tally = { yes: v.filter(([, x]) => x === "yes").length, no: v.filter(([, x]) => x === "no").length };
    const elig = Object.values(members).filter((m) => m.joined && !m.left && m.knownAt && new Date(m.knownAt) <= pt).length;
    p.quorum = Math.min(cfg.quorum || 2, Math.max(elig - 1, 1));
    if (!p.decision) needs.push({ kind: "vote", prop: p, sev: 1 });
    else if (p.decision.startsWith("overruled")) needs.push({ kind: "override", prop: p, sev: 2 });
  }
  for (const q of Object.values(questions)) if (!q.answered) needs.push({ kind: "question", q, sev: 2 });
  for (const c of Object.values(challenges)) {
    const parties = ["leader", "human"].includes(c.party) ? [...leaders, "leader"] : [c.party];
    c.open = true; c.weak = false;
    for (const a of c.answers) {
      if (a.from === c.by) c.open = false;
      else if (parties.includes(a.from)) {
        if (cfg.evidence_rule !== false && !EVIDENCE_RX.test(a.text) && !CHANGE_RX.test(a.text)) c.weak = true; else { c.open = false; c.weak = false; }
      }
    }
    if (c.open) needs.push({ kind: "challenge", c, sev: 3 });
  }
  needs.sort((a, b) => b.sev - a.sev);
  return { members, tasks, props, questions, challenges, claims, needs };
}

// ------------------------------------------------------------------ helpers & post API
function toast(msg) {
  const t = $("#toast"); t.textContent = msg;
  if (window.gsap && !reduceMotion) {
    gsap.timeline({ overwrite: true })
      .fromTo(t, { autoAlpha: 0, y: -8 }, { autoAlpha: 1, y: 0, duration: 0.22, ease: "power3.out" })
      .to(t, { autoAlpha: 0, duration: 0.28, ease: "power2.in" }, "+=1.5");
  } else { t.style.opacity = 1; t.style.visibility = "visible"; setTimeout(() => { t.style.opacity = 0; t.style.visibility = "hidden"; }, 1700); }
}
async function copy(text, what) {
  try { await navigator.clipboard.writeText(text); }
  catch { const a = document.createElement("textarea"); a.value = text; document.body.append(a); a.select(); document.execCommand("copy"); a.remove(); }
  toast(`Copied ${what}`);
}
async function apiPost(payload) {
  const r = await fetch("api/post", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Fleet-Token": board?.post_token || "" },
    body: JSON.stringify(payload),
  });
  const data = await r.json().catch(() => ({}));
  return { ok: r.ok, status: r.status, data };
}
const icon = (id) => `<svg class="i" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const hw = (i) => [i.agent, i.gpu || (i.cpus ? `${i.cpus} cpu` : ""), i.ram_gb ? `${i.ram_gb} GB` : "",
  i.reports_to ? `reports to ${i.reports_to}` : ""].filter(Boolean).join(" · ");

function eventKind(m) {
  if (["ASSIGN", "ACK", "START", "DONE", "HB"].includes(m.type)) return "tasks";
  if (["PROPOSE", "REVIEW", "VOTE", "DECIDE"].includes(m.type)) return "props";
  if (m.type === "LIMIT") return "limits";
  if (["CHALLENGE", "BLOCKED"].includes(m.type)) return "alerts";
  return "msgs";
}
function shortSentence(m) {  // crisp 1-line summary for lower band & history
  const who = `<b>${esc(m.from)}</b>`, t = m.task !== "-" ? `<span class="tag">${esc(m.task)}</span>` : "", to = m.to !== "-" ? ` → <b>${esc(m.to)}</b>` : "";
  const i = kv(m.text);
  switch (m.type) {
    case "JOIN": return `${who} joined <span class="detail">${esc([i.role, i.agent].filter(Boolean).join(" · "))}</span>`;
    case "ASSIGN": return `${who} assigned ${t}${to} <span class="detail">${esc(i.title || m.text)}</span>`;
    case "ACK": return `${who} acknowledged ${t}`;
    case "START": return `${who} started ${t}`;
    case "DONE": return `${who} <span class="good">finished</span> ${t}`;
    case "BLOCKED": return `${who} <span class="bad">blocked</span> on ${t}`;
    case "LIMIT": {
      const tgt = m.to !== "-" ? ` for <b>${esc(m.to)}</b>` : "";
      const verb = limitLevel(m.text) === "warn" ? "near limit" : "usage";
      return `${who} ${verb}${tgt}: <span class="detail">${esc(limitShort(m.text))}</span>`;
    }
    case "LEAVE": return `${who} went offline`;
    case "CHALLENGE": return `${who} <span class="bad">challenged</span> ${t || "plan"}${to}`;
    case "PROPOSE": return `${who} proposed ${t}`;
    case "REVIEW": return `${who} reviewed ${t}`;
    case "VOTE": return `${who} voted <b>${esc(m.text.split(" ")[0].replace(/:$/, ""))}</b> on ${t}`;
    case "DECIDE": return `${who} closed ${t}: <span class="detail">${esc(m.text.split(" ")[0])}</span>`;
    case "UPDATE": return `${who} updated board`;
    case "FINAL": return `${who} <span class="good">froze result</span>`;
    case "QUESTION": return `${who} asked ${t}${to}`;
    case "ANSWER": return `${who} answered ${t}`;
    case "SKILL": return `${who} shared skill ${t}`;
    case "CLAIM": return `${who} claimed ${t}${m.text ? `: <span class="detail">${esc(m.text)}</span>` : ""}`;
    case "RELEASE": return `${who} released ${t}`;
    default: return `${who}${to}: <span class="detail">${esc(m.text)}</span>`;
  }
}
function eventDetail(m) {
  if (["ACK", "JOIN"].includes(m.type)) return "";
  if (m.type === "LIMIT") return m.text.replace(/(\b\d{1,2}:\d{2}\b)/g, (x) => hhmm(x));
  if (m.type === "ASSIGN") { const i = kv(m.text); return i.title ? `${i.title}${i.ack_by ? ` (ACK by ${hhmm(i.ack_by)})` : ""}` : m.text; }
  return m.text || "";
}
function lastSummary(m) {
  if (!m) return "";
  const i = kv(m.text), t = m.task && m.task !== "-" ? m.task : "";
  switch (m.type) {
    case "JOIN": return "Joined the board";
    case "ASSIGN": return `Assigned ${t}${m.to !== "-" ? " to " + m.to : ""}${i.title ? ": " + i.title : ""}`;
    case "DONE": return `Finished ${t}`;
    case "REVIEW": return `Reviewed ${t}`;
    case "VOTE": return `Voted ${(m.text.split(" ")[0] || "").replace(/:$/, "")} on ${t}`;
    case "DECIDE": return `Closed ${t}`;
    case "PROPOSE": return `Proposed ${t}`;
    case "ANSWER": return `Answered ${t}`;
    case "QUESTION": return `Asked ${t}${m.to !== "-" ? " (" + m.to + ")" : ""}${m.text ? " · " + m.text : ""}`;
    case "CHALLENGE": return `Challenged ${t || "the plan"}`;
    case "CLAIM": return `Claimed ${t}${m.text ? " · " + m.text : ""}`;
    case "RELEASE": return `Released ${t}`;
    default: return `${m.type.toLowerCase()}${t ? " " + t : ""}${m.text ? " · " + m.text : ""}`;
  }
}

// ------------------------------------------------------------------ Needs you
function renderNeeds(st) {
  const canPost = Boolean(board && !board.demo && board.human);
  const items = st.needs.map((n, idx) => {
    let title = "", proof = "", copyActs = [], directBtns = [];
    if (n.kind === "ack") {
      title = `${n.who} hasn't acknowledged ${n.task.id}`;
      proof = `${n.task.title} · due ${hhmm(n.task.ack_by)} · ${n.late} min late`;
      if (canPost) directBtns.push(`<button class="btn sm" type="button" data-reassign-title="${esc(n.task.title)}">Reassign</button>`);
      copyActs = [["Copy ping", `${n.who}: please acknowledge ${n.task.id} now. Run: python fleet.py ack ${n.task.id}`, "the ping message"]];
    } else if (n.kind === "blocked") {
      title = `${n.who} is blocked on ${n.task.id}`; proof = n.task.note || n.task.title;
      if (canPost) directBtns.push(`<button class="btn sm" type="button" data-reassign-title="${esc(n.task.title)}">Reassign</button>`);
      copyActs = [["Copy help", `${n.who}: what do you need to unblock ${n.task.id}?`, "the help message"]];
    } else if (n.kind === "stale") {
      const lm = st.members[n.who]?.lastWorkMsg || st.members[n.who]?.lastMsg;
      title = `${n.who} has been silent for ${n.age} min`; proof = lm ? lastSummary(lm) : "No messages yet";
      copyActs = [["Copy check-in", `${n.who}: are you still working? Post a heartbeat: python fleet.py hb "<task id>" "<status>"`, "the check-in message"]];
    } else if (n.kind === "join") {
      title = `${n.who} hasn't joined`; proof = "Work was assigned to a machine that never posted JOIN";
      copyActs = [["Copy invite cmd", `python fleet.py invite ${n.who}`, "the invite command"]];
    } else if (n.kind === "idle") {
      title = `${n.who} is idle`; proof = `Nothing assigned since ${hhmm(n.since)}`;
      if (canPost && SAFE_NAME.test(n.who)) directBtns.push(`<button class="btn sm" type="button" data-assign-to="${esc(n.who)}">Assign task</button>`);
      copyActs = [["Copy assign", `python fleet.py assign ${n.who} "<next task>" --cmd "<exact command>"`, "the assign command"]];
    } else if (n.kind === "limit") {
      title = `${n.who} is near its usage limit`; proof = limitShort(n.text, n.tight);
      copyActs = [["Copy handover", `${n.who}: post a handover now (done / half-done / commit): python fleet.py limit "..."`, "the handover request"]];
    } else if (n.kind === "question") {
      title = `${n.q.by} asks ${n.q.to === "human" ? "you" : n.q.to}`; proof = `${n.q.id} · ${n.q.text}`;
      n.prop = { id: n.q.id }; n.who = SAFE_NAME.test(n.q.by) ? n.q.by : "x!";
      if (!board?.demo && SAFE_ID.test(n.q.id)) {
        if (canPost && n.q.to === "human") {
          directBtns.push(`<button class="btn sm good" type="button" data-quick-answer="${esc(n.q.id)}" data-answer-val="Yes">Yes</button>`);
          directBtns.push(`<button class="btn sm bad" type="button" data-quick-answer="${esc(n.q.id)}" data-answer-val="No">No</button>`);
        }
        directBtns.push(`<button class="btn sm${directBtns.length ? " ghost" : ""}" type="button" data-reply-target="${esc(n.q.id)}">Reply</button>`);
      }
      copyActs = [["Copy cmd", `python fleet.py answer ${n.q.id} "<your answer>"`, "the answer command"]];
    } else if (n.kind === "silent") {
      title = `${n.who} isn't reacting`;
      const sessHint = n.session ? (n.session.alive ? "session alive, not watching: nudge it" : "session dead: restart it") : "check fleet watch";
      proof = `${n.count} message${n.count === 1 ? "" : "s"} waiting since ${hhmm(n.since)}${n.limit ? ` · ${limitShort(n.limit, n.tight)}` : ""} · ${sessHint}`;
      copyActs = [["Copy nudge", `${n.who}: you have messages on the board. Read them, then keep "fleet watch --once" running in the background so the board can wake you.`, "the nudge message"]];
    } else if (n.kind === "challenge") {
      const c = n.c;
      title = `${c.by} challenges ${c.target === "-" ? "the plan" : c.target}`;
      proof = `${c.id} · ${c.party} must answer${c.weak ? " (last answer lacked evidence)" : ""} · ${c.text}`;
      n.prop = { id: c.id }; n.who = SAFE_NAME.test(c.by) ? c.by : "x!";
      if (!board?.demo && SAFE_ID.test(c.id)) directBtns.push(`<button class="btn sm" type="button" data-reply-target="${esc(c.id)}">Reply</button>`);
      copyActs = [["Copy cmd", `python fleet.py answer ${c.id} "<evidence, or what changes>"`, "the answer command"]];
    } else if (n.kind === "tamper") {
      title = "Board integrity warning"; proof = n.text;
      copyActs = [["Copy verify", "python fleet.py verify", "the verify command"]];
    } else if (n.kind === "conflict") {
      const cf = n.conflict;
      title = `Sync conflict copy: ${cf.file}`;
      proof = `${cf.lines} line${cf.lines === 1 ? "" : "s"} skipped for ${cf.member}.md. Inspect fleet/log/${cf.file}, append any missing lines to fleet/log/${cf.member}.md, then delete the conflict file (never auto-merged).`;
      copyActs = [["Copy verify", "python fleet.py verify", "the verify command"]];
    } else if (n.kind === "override") {
      title = `${n.prop.id} was overruled`; proof = n.prop.decision;
      copyActs = [["Copy challenge", `python fleet.py challenge ${n.prop.id} "<why you object>"`, "the challenge command"]];
    } else if (n.kind === "vote") {
      const p = n.prop, got = p.tally.yes + p.tally.no;
      title = `${p.id} needs votes`; proof = `${p.text.slice(0, 120)}${p.text.length > 120 ? "…" : ""} · ${got}/${p.quorum} votes`;
      if (SAFE_ID.test(p.id)) directBtns.push(`<button class="btn sm" type="button" data-open-prop="${esc(p.id)}">Vote / decide</button>`);
      copyActs = [["Copy yes", `python fleet.py vote ${p.id} yes "<reason>"`, "the yes vote"]];
    }
    const safeOk = SAFE_NAME.test(n.who || "x") && SAFE_ID.test(n.task?.id || n.prop?.id || "T-0");
    const copies = (safeOk ? copyActs : []).map(([l, txt, w], k) =>
      `<button class="btn sm${k || directBtns.length ? " ghost" : ""}" type="button" data-copy="${esc(txt)}" data-what="${esc(w)}">${icon("copy")}${esc(l)}</button>`).join("");
    return `<li class="need${n.sev < 2 ? " warn" : ""}"><div class="need-title">${esc(title)}</div><div class="need-proof">${esc(proof)}</div>
      <div class="need-actions">${directBtns.join("")}${copies}</div></li>`;
  });
  $("#needs").innerHTML = items.join("") || `<li class="need-empty">Nothing needs you. Every machine is busy and every task is acknowledged.</li>`;
  announce(st.needs.map((n) => `${n.kind}:${n.who || ""}:${n.task?.id || n.prop?.id || n.q?.id || n.conflict?.file || ""}`), items.length, st.needs);
  $("#needs-count").textContent = st.needs.length;
  $(".needs").classList.toggle("clear", st.needs.length === 0);
}

// ------------------------------------------------------------------ alerts
let alertsOn = false, knownNeeds = null;
try { alertsOn = localStorage.getItem("fleet-alerts") === "on" && "Notification" in window && Notification.permission === "granted"; } catch {}
function setAlerts(on) {
  alertsOn = on;
  try { localStorage.setItem("fleet-alerts", on ? "on" : "off"); } catch {}
  $("#alerts-btn").setAttribute("aria-pressed", String(on));
  $("#alerts-label").textContent = on ? "Alerts on" : "Alerts off";
  const ab = $("#pref-alerts-btn");
  if (ab) { ab.setAttribute("aria-pressed", String(on)); ab.textContent = on ? "Alerts on" : "Turn alerts on"; }
}
function chime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)(), t = ctx.currentTime;
    [660, 880].forEach((f, k) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f; g.gain.setValueAtTime(0.0001, t + k * 0.16);
      g.gain.exponentialRampToValueAtTime(0.12, t + k * 0.16 + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + k * 0.16 + 0.3);
      o.connect(g).connect(ctx.destination); o.start(t + k * 0.16); o.stop(t + k * 0.16 + 0.32);
    });
  } catch {}
}
function announce(keys, count, needs) {
  const title = board?.config?.title || "Board";
  document.title = count ? `(${count}) ${title} · Fleet` : `${title} · Fleet`;
  if (knownNeeds === null || !live || board?.demo) { knownNeeds = new Set(keys); return; }
  const fresh = keys.map((k, i) => [k, needs[i]]).filter(([k]) => !knownNeeds.has(k));
  knownNeeds = new Set(keys);
  if (!fresh.length || !alertsOn || !document.hidden) return;
  chime();
  for (const [k, n] of fresh.slice(0, 3)) {
    try { new Notification("Fleet · needs you", { body: needText(n), tag: "fleet-" + k }); } catch {}
  }
}
function needText(n) {
  return { ack: `${n.who} hasn't acknowledged ${n.task?.id}`, blocked: `${n.who} is blocked on ${n.task?.id}`, stale: `${n.who} has gone silent`,
    join: `${n.who} hasn't joined`, idle: `${n.who} is idle`, limit: `${n.who} is near its usage limit`,
    vote: `${n.prop?.id} needs votes`, override: `${n.prop?.id} was overruled`, tamper: n.text, conflict: `Sync conflict copy ${n.conflict?.file} for ${n.conflict?.member}.md`, question: `${n.q?.by} asks ${n.q?.to}: ${n.q?.text}`,
    challenge: `${n.c?.by} challenges ${n.c?.target}: ${n.c?.text}`, silent: `${n.who} isn't reacting to the board` }[n.kind] || "Something needs you";
}
$("#alerts-btn").addEventListener("click", async () => {
  if (alertsOn) return setAlerts(false);
  if (!("Notification" in window)) return toast("This browser can't show notifications");
  const p = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
  if (p === "granted") { setAlerts(true); toast("You'll be notified when something new needs you"); }
  else toast("Notifications are blocked for this page in browser settings");
});
setAlerts(alertsOn);

// ------------------------------------------------------------------ Machines ward
function renderRows(st) {
  const names = Object.keys(st.members).filter((n) => !st.members[n].isHuman);
  $("#machine-count").textContent = names.length;
  const rows = $("#rows");
  if (!names.length) {
    rows.innerHTML = `<li class="empty-board"><span>No machine has joined yet. Invite a laptop or AI agent, or run <code>python fleet.py join &lt;name&gt;</code>.</span><button class="btn sm" type="button" data-open-invite>+ Invite machine</button></li>`;
    return;
  }
  const totalTasks = Object.values(st.tasks).length;
  const canPost = Boolean(board && !board.demo && board.human);
  rows.innerHTML = names.map((n) => {
    const m = st.members[n], i = m.info, w = m.work || { done: 0, active: 0, reviews: 0 };
    const task = m.task ? (st.tasks[m.task]?.title || m.taskText || m.task) : m.pending ? m.pending.title : null;
    // avoid repeating Usage in Doing now when lastMsg was LIMIT: use last non-LIMIT work message
    const proof = m.task ? `${m.task} · since ${hhmm(m.taskAt)}${m.taskText && st.tasks[m.task] ? " · " + m.taskText : ""}`
      : m.pending ? `${m.pending.id} · not acknowledged${m.pending.ack_by ? " · due " + hhmm(m.pending.ack_by) : ""}`
      : m.left ? `Offline since ${hhmm(m.last)}`
      : m.lastWorkMsg ? lastSummary(m.lastWorkMsg)
      : m.last ? `Idle since ${hhmm(m.last)}` : "Waiting for JOIN";
    const old = m.status === "needs" && m.ageMin !== null && m.ageMin > 30;
    const lvl = m.limitLevel, isWarn = lvl === "warn", isOk = lvl === "ok";
    const limitFull = !m.joined ? "Machine has not posted JOIN yet"
      : m.limit ? m.limit.replace(/(\b\d{1,2}:\d{2}\b)/g, (x) => hhmm(x))
      : i.limit_resets ? `Resets ${hhmm(i.limit_resets)}` : "No usage limit reported yet";
    const limitLabel = !m.joined ? "Waiting for JOIN"
      : m.limit ? limitShort(m.limit, m.limitTight) : i.limit_resets ? `Resets ${hhmm(i.limit_resets)}` : "Not reported";
    const pct = m.limit ? limitPct(m.limit, m.limitTight) : i.limit_resets ? 35 : null;
    const gaugeCls = pct !== null && pct >= 90 ? " crit" : isWarn ? " warn" : "";
    const lvlCls = isWarn ? " warn" : isOk ? " ok" : "";
    const limitByHtml = m.limitBy ? `<div class="m-limit-by">reported by ${esc(m.limitBy)}</div>` : "";
    const setLimBtn = m.joined && SAFE_NAME.test(n) && (!m.limit || lvl === "unknown")
      ? (canPost
          ? `<button class="link-btn" type="button" data-limit-for="${esc(n)}">Set limit</button>`
          : `<button class="link-btn" type="button" data-copy="${esc(`python fleet.py --as ${n} limit "<% used>, resets <HH:MM>"`)}" data-what="limit command for ${esc(n)}">Report</button>`)
      : "";
    const mine = w.done + w.active, share = totalTasks ? Math.round((100 * mine) / totalTasks) : 0;
    const splitParts = [];
    if (w.done) splitParts.push(`${w.done} done`);
    if (w.active) splitParts.push(`${w.active} active`);
    if (w.reviews) splitParts.push(`${w.reviews} rev`);
    if (mine && totalTasks) splitParts.push(`${share}% of tasks`);
    const splitSummary = splitParts.length ? splitParts.join(" · ") : "No tasks yet";
    const assignQuick = canPost && m.joined && !m.left && SAFE_NAME.test(n)
      ? `<button class="link-btn" type="button" data-assign-to="${esc(n)}">Assign</button>` : "";
    const claimsHtml = m.claims?.length
      ? `<div class="m-who" title="${esc(m.claims.map((c) => `${c.resource}${c.note ? ": " + c.note : ""}`).join(" | "))}">Holds: ${m.claims.map((c) => `<span class="t-id">${esc(c.resource)}</span>`).join(", ")}</div>` : "";
    const sessHtml = m.session
      ? `<div class="m-sess${m.session.alive ? "" : " dead"}"><i aria-hidden="true"></i>${m.session.alive ? `Session alive (${esc(m.session.status || "running")})` : "Session dead"}</div>` : "";
    return `<li class="row${m.status === "needs" ? " needs-you" : ""}" data-name="${esc(n)}">
      <div>
        <div class="m-head"><button class="m-name-btn" type="button" data-drawer="${esc(n)}" title="Open details for ${esc(n)}">${esc(n)}${icon("chev")}</button></div>
        <div class="m-who">${esc(hw(i) || i.role || "")}</div>
        ${sessHtml}
        ${claimsHtml}
        <div class="m-split" title="Work split: ${mine} of ${totalTasks} tasks"><span>${esc(splitSummary)}</span>${mine ? `<span class="split-bar" aria-hidden="true"><i style="width:${share}%"></i></span>` : ""}</div>
      </div>
      <div>
        <div class="m-task${task ? "" : " none"}"${task ? ` title="${esc(task)}"` : ""}>${esc(task || (m.left ? "Away" : "Nothing assigned"))}</div>
        <div class="m-proof" title="${esc(proof)}">${esc(proof)}</div>
        <span class="m-limit-chip${lvlCls}" title="${esc(limitFull)}">${esc(m.limit || i.limit_resets ? limitLabel : "Limit: not reported")}${m.limitBy ? ` · by ${esc(m.limitBy)}` : ""}</span>
        <span class="state-chip"><i style="background:var(--${LANE_INK[m.status]})"></i>${LANE_LABEL[m.status]}</span>
        ${assignQuick ? `<div class="m-row-actions">${assignQuick}</div>` : ""}
      </div>
      <div class="m-seen-cell"><div class="m-seen${old ? " old" : ""}">${icon("clock")}<time>${m.last ? hhmm(m.last) : "--"}</time></div><div class="m-limit">${m.ageMin === null ? "Never" : `${m.ageMin} min ago`}</div></div>
      <div class="m-limit-cell" title="${esc(limitFull)}"><div class="m-limit${lvlCls}">${esc(limitLabel)}</div>${pct !== null ? `<div class="gauge${gaugeCls}" aria-hidden="true"><i style="width:${pct}%"></i></div>` : ""}${limitByHtml}${setLimBtn}</div>
      <div class="lanes" role="img" aria-label="${esc(n)}: ${LANE_LABEL[m.status]}">${LANES.map(() => "<span></span>").join("")}<i class="magnet s-${m.status}${isWarn ? " limit" : ""}"></i></div>
    </li>`;
  }).join("") + (names.length === 1
    ? `<li class="invite-hint-row"><span>Only one machine is on this board. Add another laptop or AI agent to split work and peer-review.</span><button class="btn ghost sm" type="button" data-open-invite>+ Invite machine</button></li>`
    : "");
  placeMagnets(st);
}

function placeMagnets(st, animate = hydrated && live) {  // never slide in on initial load or resize
  document.querySelectorAll(".row").forEach((row) => {
    const n = row.dataset.name, m = st.members[n];
    if (!m) return;
    const lane = LANES.indexOf(m.status), lanes = row.querySelector(".lanes"), mag = row.querySelector(".magnet");
    if (!lanes || !mag || !lanes.clientWidth || lane < 0) return;
    const w = lanes.clientWidth / 4, r = (mag.offsetWidth || 30) / 2, x = (k) => w * k + w / 2 - r, from = prevLane[n];
    if (animate && window.gsap && !reduceMotion && from !== undefined && from !== lane) {
      gsap.fromTo(mag, { x: x(from) }, { x: x(lane), duration: 0.7, ease: "power3.inOut" });
      gsap.fromTo(row, { backgroundColor: "rgba(226,162,27,0.20)" }, { backgroundColor: "rgba(226,162,27,0)", duration: 1.4, ease: "power2.out", clearProps: "backgroundColor" });
    } else if (window.gsap) gsap.set(mag, { x: x(lane) });
    else mag.style.transform = `translateX(${x(lane)}px)`;
    prevLane[n] = lane;
  });
}

// ------------------------------------------------------------------ Lower band (1-line rows + expand + filters)
function renderLower(st, msgs) {
  const canPost = Boolean(board && !board.demo && board.human);
  const groups = [["assigned", "Waiting for ACK"], ["acked", "Acknowledged"], ["running", "Running"], ["blocked", "Blocked"], ["done", "Done"]];
  const ts = Object.values(st.tasks);
  $("#tasks-count").textContent = ts.length;
  $("#tasks").innerHTML = ts.length ? groups.map(([k, label]) => {
    const items = ts.filter((t) => t.state === k).reverse();
    if (!items.length) return "";
    return `<div class="t-group"><h3>${label} <span class="num">${items.length}</span></h3>${items.map((t) => {
      const id = "task:" + t.id, open = !prefClamp || expanded.has(id);
      const reassignBtn = canPost && t.state !== "done"
        ? `<div style="margin-top:8px"><button class="btn sm ghost" type="button" data-reassign-title="${esc(t.title)}">Reassign</button></div>` : "";
      return `<div class="row-item${open ? " open" : ""}">
        <button class="row-summary" type="button" data-expand="${esc(id)}" aria-expanded="${open}">
          <span class="t-id">${esc(t.id)}</span>
          <span class="title-one">${esc(t.title)}</span>
          <span class="end-meta">${esc(t.owner)}${icon("chev")}</span>
        </button>
        <div class="row-detail"${open ? "" : " hidden"}>${esc(t.owner)} · ${hhmm(t.at)}${t.note ? " · " + esc(t.note) : ""}${reassignBtn}</div>
      </div>`;
    }).join("")}</div>`;
  }).join("") : `<p class="quiet-note">No tasks yet.</p>`;

  const ps = Object.values(st.props).reverse();
  $("#props-count").textContent = ps.length;
  $("#proposals").innerHTML = ps.length ? ps.map((p) => {
    const id = "prop:" + p.id, open = !prefClamp || expanded.has(id);
    const totalV = p.tally.yes + p.tally.no;
    const verdict = p.decision ? p.decision.split(" ")[0] : "open";
    const headline = p.text.split(/[.:]/)[0].slice(0, 68);
    const showBar = totalV >= 2;  // single-vote bars are over-precise: show bar only for 2+ votes
    const barHtml = showBar
      ? `<div class="votebar" role="img" aria-label="${p.tally.yes} yes, ${p.tally.no} no"><span class="y" style="width:${(100 * p.tally.yes) / totalV}%"></span><span class="n" style="width:${(100 * p.tally.no) / totalV}%"></span></div>` : "";
    const isClosed = Boolean(p.decision && !p.decision.startsWith("needs-evidence"));
    const controls = canPost && !isClosed && SAFE_ID.test(p.id) ? `
      <div class="prop-controls" data-prop-box="${esc(p.id)}">
        <div class="inline-row">
          <input type="text" maxlength="400" placeholder="Reason for vote or decision…" data-prop-reason="${esc(p.id)}" aria-label="Reason for ${esc(p.id)}">
        </div>
        <div class="inline-row">
          <button class="btn sm good" type="button" data-vote-id="${esc(p.id)}" data-vote-choice="yes">Vote yes</button>
          <button class="btn sm bad" type="button" data-vote-id="${esc(p.id)}" data-vote-choice="no">Vote no</button>
          <button class="btn sm ghost" type="button" data-vote-id="${esc(p.id)}" data-vote-choice="abstain">Abstain</button>
          <button class="btn sm" type="button" data-decide-id="${esc(p.id)}">Decide</button>
          <button class="btn sm ghost" type="button" data-overrule-id="${esc(p.id)}" data-overrule-verdict="accepted">Overrule accept</button>
          <button class="btn sm ghost" type="button" data-overrule-id="${esc(p.id)}" data-overrule-verdict="rejected">Overrule reject</button>
        </div>
      </div>` : "";
    return `<li class="row-item${open ? " open" : ""}" id="prop-item-${esc(p.id)}">
      <button class="row-summary" type="button" data-expand="${esc(id)}" aria-expanded="${open}">
        <span class="t-id">${esc(p.id)}</span>
        <span class="title-one">${esc(headline)}</span>
        <span class="end-meta"><span class="verdict ${esc(verdict)}">${esc(verdict)}</span>${icon("chev")}</span>
      </button>
      <div class="row-detail"${open ? "" : " hidden"}>
        <div><b>${esc(p.by)}</b> · ${p.reviews} review${p.reviews === 1 ? "" : "s"} · ${p.tally.yes} yes / ${p.tally.no} no (quorum ${p.quorum})</div>
        <div style="margin-top:4px">${esc(p.text)}</div>
        ${barHtml}
        ${p.decision ? `<div style="margin-top:4px"><span class="verdict ${esc(verdict)}">${esc(p.decision)}</span></div>` : ""}
        ${controls}
      </div>
    </li>`;
  }).join("") : `<li class="quiet-note">No proposals yet.</li>`;

  syncFilterMembers("#rec-who", st);
  renderEventList("#recent", msgs.filter((m) => m.type !== "HB").reverse(), "rec", 18, "#rec-who", "#rec-type", "#rec-q", "#rec-match", "#rec-clear");
}

function syncFilterMembers(selId, st) {
  const sel = $(selId);
  if (!sel) return;
  const prev = sel.value, names = Object.keys(st.members);
  sel.innerHTML = `<option value="">All machines</option>` + names.map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  if (names.includes(prev)) sel.value = prev;
}
function filterEvents(list, whoId, typeId, qId) {
  const who = $(whoId)?.value || "", kind = $(typeId)?.value || "", q = ($(qId)?.value || "").trim().toLowerCase();
  return list.filter((m) => {
    if (who && m.from !== who && m.to !== who) return false;
    if (kind && eventKind(m) !== kind) return false;
    if (q && !`${m.from} ${m.to} ${m.task} ${m.type} ${m.text}`.toLowerCase().includes(q)) return false;
    return true;
  });
}
function renderEventList(targetId, list, prefix, limit, whoId, typeId, qId, matchId = null, clearId = null) {
  const hasFilter = Boolean($(whoId)?.value || $(typeId)?.value || ($(qId)?.value || "").trim());
  const filtered = filterEvents(list, whoId, typeId, qId);
  if (matchId && $(matchId)) $(matchId).textContent = filtered.length === list.length ? `${list.length} events` : `${filtered.length} of ${list.length}`;
  if (clearId && $(clearId)) $(clearId).hidden = !hasFilter;
  const shown = limit ? filtered.slice(0, limit) : filtered;
  $(targetId).innerHTML = shown.map((m) => {
    const det = eventDetail(m), id = `${prefix}:${m.id}`, open = Boolean(det) && (!prefClamp || expanded.has(id));
    if (!det) {
      return `<li class="ev-row"><div class="ev-summary"><time>${hhmm(m.t)}</time><span class="ev-line">${shortSentence(m)}</span><span></span></div></li>`;
    }
    return `<li class="ev-row${open ? " open" : ""}">
      <button class="ev-summary expandable" type="button" data-expand="${esc(id)}" aria-expanded="${open}">
        <time>${hhmm(m.t)}</time><span class="ev-line">${shortSentence(m)}</span><svg class="i chev" aria-hidden="true"><use href="#i-chev"/></svg>
      </button>
      <div class="ev-detail"${open ? "" : " hidden"}>${esc(det)}</div>
    </li>`;
  }).join("") || `<li class="quiet-note">No matching events.</li>`;
}

// ------------------------------------------------------------------ Connections: transit diagram (opens at now, groups dense stations, labels newest)
function renderMap(st, msgs) {
  const svg = $("#map"), names = Object.keys(st.members), legend = $("#legend"), links = $("#links");
  if (!names.length || !msgs.length) { svg.innerHTML = ""; legend.innerHTML = `<li class="quiet-note">No machines yet.</li>`; links.innerHTML = ""; return; }
  const color = dict(names.map((n, k) => [n, k % LINE_COUNT]));
  const t0 = new Date(msgs[0].t).getTime(), t1 = Math.max(new Date(msgs.at(-1).t).getTime(), t0 + 60000);
  const maxName = Math.max(...names.map((n) => n.length), 6);
  const left = Math.min(200, Math.max(120, Math.round(maxName * 8.5) + 24)), right = 195, rowH = 64, top = 44;
  const spanMin = (t1 - t0) / 60000;
  const availPlot = Math.max(260, (svg.parentElement.clientWidth || 860) - left - right);
  const plotW = Math.max(availPlot, Math.min(2200, Math.round(spanMin * 5)));
  const W = left + plotW + right, H = top + names.length * rowH + 18;
  const X = (t) => left + ((new Date(t).getTime() - t0) / (t1 - t0)) * plotW;
  const Y = dict(names.map((n, k) => [n, top + k * rowH + rowH / 2]));
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("width", W); svg.setAttribute("height", H);

  const span = t1 - t0, minTickPx = prefClock === "12" ? 78 : 56;
  const steps = [300e3, 600e3, 900e3, 1800e3, 3600e3, 7200e3, 14400e3];
  const step = steps.find((s) => plotW / Math.max(span / s, 1) >= minTickPx) || steps.at(-1);
  let out = `<g class="axis">`;
  const first = new Date(t0), stepMin = step / 60000;
  first.setSeconds(0, 0); first.setMinutes(Math.ceil(first.getMinutes() / stepMin) * stepMin);
  let lastLabelX = -1e9, tickCount = 0;
  for (let t = first.getTime(); t <= t1; t += step) {
    const x = X(new Date(t).toISOString()), d = new Date(t);
    out += `<line x1="${x}" x2="${x}" y1="${top - 12}" y2="${H - 8}"/>`;
    if (x - lastLabelX >= minTickPx) {
      out += `<text x="${x}" y="${top - 18}" text-anchor="middle">${fmtHM(d.getHours(), d.getMinutes())}</text>`;
      lastLabelX = x; tickCount++;
    }
  }
  if (!tickCount) {
    const d0 = new Date(t0);
    out += `<line x1="${left}" x2="${left}" y1="${top - 12}" y2="${H - 8}"/><text x="${left}" y="${top - 18}" text-anchor="start">${fmtHM(d0.getHours(), d0.getMinutes())}</text>`;
  }
  out += `</g>`;

  for (const n of names) {
    const mine = msgs.filter((m) => m.from === n), m = st.members[n];
    const startT = mine.length ? mine[0].t : m.knownAt;
    const a = startT ? X(startT) : left, b = m.left && m.last ? X(m.last) : left + plotW + 10;
    const dashed = m.left || !m.joined;
    out += `<path class="line l${color[n]}" d="M${a} ${Y[n]} H${Math.max(a + 4, b)}"${dashed ? ' stroke-dasharray="2 12"' : ""}/>`;
    out += `<text class="label l${color[n]}" x="${left - 14}" y="${Y[n] + 5}" text-anchor="end">${esc(n)}</text>`;
    const cur = String(m.task ? (st.tasks[m.task]?.title || m.task) : LANE_LABEL[m.status]);
    const shortCur = cur.length > 23 ? cur.slice(0, 22).trimEnd() + "…" : cur;
    out += `<text class="now" x="${left + plotW + 22}" y="${Y[n] + 5}"><title>${esc(cur)}</title>${esc(shortCur)}</text>`;
  }
  const leader = names.find((n) => st.members[n].info.role === "leader") || names[0];
  const pairs = dict();
  let newestEvent = null;
  for (const m of msgs) {
    const to = m.to === "leader" ? leader : m.to;
    if (to === "-" || Y[to] === undefined || to === m.from || Y[m.from] === undefined) continue;
    const x = X(m.t), y1 = Y[m.from], y2 = Y[to], r = 8, dir = y2 > y1 ? 1 : -1;
    const isHot = m === msgs.at(-1);
    out += `<path class="link${isHot ? " hot" : ""}" d="M${x} ${y1} V${y2 - dir * r} Q${x} ${y2} ${x + r} ${y2}"/>`;
    out += `<circle class="ring${isHot ? " hot" : ""}" cx="${x}" cy="${y1}" r="6"><title>${esc(`${hhmm(m.t)} ${m.from} → ${to}: ${m.type} ${m.text}`)}</title></circle><circle class="ring${isHot ? " hot" : ""}" cx="${x}" cy="${y2}" r="6"/>`;
    const key = [m.from, to].sort().join(" ↔ "); pairs[key] = (pairs[key] || 0) + 1;
    newestEvent = { x, y: Math.min(y1, y2) - 12, label: `${m.from} → ${to}: ${m.type.toLowerCase()}${m.task !== "-" ? " " + m.task : ""}` };
  }
  // group clustered stations within 14px on the same machine line
  for (const n of names) {
    const own = msgs.filter((m) => m.from === n && m.to === "-" && !["HB", "VOTE", "NOTE"].includes(m.type));
    const clusters = [];
    for (const m of own) {
      const x = X(m.t), last = clusters.at(-1);
      if (last && x - last.x <= 14) { last.items.push(m); last.x = (last.x + x) / 2; }
      else clusters.push({ x, items: [m] });
    }
    for (const cl of clusters) {
      const last = cl.items.at(-1);
      const cls = cl.items.some((m) => m.type === "BLOCKED" || m.type === "CHALLENGE") ? "bad"
        : cl.items.some((m) => m.type === "DONE" || m.type === "FINAL") ? "done" : "";
      const tip = cl.items.map((m) => `${hhmm(m.t)} ${m.type} ${m.task !== "-" ? m.task : ""} ${m.text}`).join("\n");
      out += `<circle class="station l${color[n]} ${cls}" cx="${cl.x}" cy="${Y[n]}" r="${cl.items.length > 1 ? 7 : 5}"><title>${esc(tip)}</title></circle>`;
      if (cl.items.length > 1) out += `<text class="cluster-n" x="${cl.x}" y="${Y[n] - 11}" text-anchor="middle">${cl.items.length}</text>`;
      if (last === msgs.at(-1)) newestEvent = { x: cl.x, y: Y[n] - 14, label: `${n}: ${last.type.toLowerCase()}${last.task !== "-" ? " " + last.task : ""}` };
    }
  }
  if (newestEvent) {
    const nx = Math.min(left + plotW - 10, Math.max(left + 10, newestEvent.x));
    const anchor = nx > left + plotW - 120 ? "end" : "middle";
    out += `<text class="newest-tag" x="${nx}" y="${Math.max(top + 8, newestEvent.y)}" text-anchor="${anchor}">${esc(newestEvent.label.slice(0, 34))}</text>`;
  }
  svg.innerHTML = out;
  const sc = $("#map-scroll");
  if (sc) sc.scrollLeft = sc.scrollWidth;  // open at now!
  legend.innerHTML = names.map((n) => `<li><button class="legend-btn" type="button" data-drawer="${esc(n)}" title="Open details for ${esc(n)}"><span class="swatch" style="background:var(--line-${color[n]})"></span>${esc(n)}<span class="st">${LANE_LABEL[st.members[n].status]}</span></button></li>`).join("");
  const busiest = Object.entries(pairs).sort((a, b) => b[1] - a[1]).slice(0, 6);
  links.innerHTML = busiest.map(([k, v]) => `<li>${esc(k)}<span class="n">${v}</span></li>`).join("") || `<li class="quiet-note">No direct messages yet.</li>`;
}

// ------------------------------------------------------------------ Board hub-and-spoke map (sized to team)
function renderNet(st, msgs) {
  const svg = $("#net"), names = Object.keys(st.members), list = $("#net-links"), last = $("#net-last");
  if (!names.length) { svg.innerHTML = ""; list.innerHTML = `<li class="quiet-note">No machines yet.</li>`; last.textContent = ""; return; }
  const leader = names.find((n) => st.members[n].info.role === "leader") || names[0], others = names.filter((n) => n !== leader);
  const k = others.length, compact = k <= 3;
  const W = compact ? 360 : 480, H = k <= 1 ? 136 : k <= 2 ? 174 : compact ? 240 : 296;
  $(".netmap").classList.toggle("large-hub", !compact);
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const cx = W / 2, cy = k <= 1 ? 56 : k <= 2 ? 82 : compact ? 116 : 146, rx = compact ? 112 : 156, ry = compact ? 66 : 90;
  const base = k === 0 ? 0 : k === 2 ? 0 : k % 2 ? Math.PI / 2 : Math.PI / k;
  const P = dict(), A = dict();
  if (k === 1) {
    P[leader] = [cx - 95, cy]; P[others[0]] = [cx + 95, cy];
  } else {
    P[leader] = [cx, cy];
    others.forEach((n, i) => { const a = base + (2 * Math.PI * i) / k; A[n] = a; P[n] = [cx + rx * Math.cos(a), cy + ry * Math.sin(a)]; });
  }
  const pairs = dict(), key = (a, b) => [a, b].sort().join(" ↔ "), sent = dict(names.map((n) => [n, dict()]));
  let hot = null;
  for (const m of msgs) {
    const to = m.to === "leader" ? leader : m.to;
    if (!P[m.from] || !P[to] || to === m.from) continue;
    pairs[key(m.from, to)] = (pairs[key(m.from, to)] || 0) + 1; hot = m;
    sent[m.from][to] = (sent[m.from][to] || 0) + 1;
  }
  const peers = Object.entries(pairs).filter(([pk, c]) => c && !pk.split(" ↔ ").includes(leader)).length;
  const grid = names.length > GRID_MACHINES || peers > GRID_PEER_LINKS;
  $(".netmap").classList.toggle("as-grid", grid);
  $("#net-hint").textContent = grid ? "Who talks to whom: rows sent, columns received. Darker means more messages; blue carried the latest."
    : "Who talks to whom. A thicker line means more messages; blue carried the latest.";
  const busiest = Object.entries(pairs).filter(([, c]) => c).sort((a, b) => b[1] - a[1]).slice(0, 4);
  list.innerHTML = busiest.map(([pk, c]) => `<li>${esc(pk)}<span class="n">${c}</span></li>`).join("") || `<li class="quiet-note">No direct messages yet.</li>`;
  last.innerHTML = hot ? `<time>${hhmm(hot.t)}</time> ${shortSentence(hot)}` : "None yet.";
  const hotPair = hot && [hot.from, hot.to === "leader" ? leader : hot.to];
  if (grid) { svg.innerHTML = ""; svg._hot = null; $("#net-grid").innerHTML = talkGrid(st, names, leader, sent, hotPair); return; }
  $("#net-grid").innerHTML = "";
  for (const n of others) { const up = st.members[n].info.reports_to; pairs[key(n, P[up] ? up : leader)] ??= 0; }
  let out = "", badges = "";
  for (const [pk, c] of Object.entries(pairs)) {
    const [a, b] = pk.split(" ↔ "), [x1, y1] = P[a], [x2, y2] = P[b];
    const isHot = hot && key(hot.from, hot.to === "leader" ? leader : hot.to) === pk;
    out += `<line class="edge${c ? "" : " quiet"}${isHot ? " hot" : ""}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke-width="${c ? (1.5 + 2.2 * Math.log2(1 + c)).toFixed(1) : 1.5}"><title>${esc(`${pk}: ${c} message${c === 1 ? "" : "s"}`)}</title></line>`;
    if (c) {
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, pw = Math.max(24, String(c).length * 9 + 14), ph = 20;
      badges += `<g class="edge-badge"><rect class="edge-bg${isHot ? " hot" : ""}" x="${(mx - pw / 2).toFixed(1)}" y="${(my - ph / 2).toFixed(1)}" width="${pw}" height="${ph}" rx="10"/><text class="edge-n${isHot ? " hot" : ""}" x="${mx.toFixed(1)}" y="${(my + 4.5).toFixed(1)}" text-anchor="middle">${c}</text></g>`;
    }
  }
  out += badges;
  for (const n of names) {
    const [x, y] = P[n], m = st.members[n], r = n === leader ? 22 : 16;
    const isTopSpoke = n !== leader && A[n] !== undefined && Math.sin(A[n]) < -0.5;
    const above = isTopSpoke || (n === leader && k > 2 && k % 2 === 1);
    const ly = above ? y - r - 24 : y + r + 18;
    const disp = n.length > 18 ? n.slice(0, 17) + "…" : n;
    const half = Math.max(disp.length * 5.2, 48);
    const lx = Math.max(half + 6, Math.min(W - half - 6, x));
    out += `<g class="node s-${m.status}"><circle cx="${x}" cy="${y}" r="${r}"/><title>${esc(`${n}: ${LANE_LABEL[m.status]}`)}</title>
      <text class="n-name" x="${lx}" y="${ly}" text-anchor="middle">${esc(disp)}</text>
      <text class="n-state" x="${lx}" y="${ly + 17}" text-anchor="middle">${n === leader ? "leader · " : ""}${LANE_LABEL[m.status]}</text></g>`;
  }
  out += `<circle id="net-dot" cx="0" cy="0" r="5" opacity="0"/>`;
  svg.innerHTML = out;
  svg._hot = hotPair && hotPair.map((n) => P[n]);
}

function talkGrid(st, names, leader, sent, hot) {
  const max = Math.max(1, ...names.flatMap((a) => names.map((b) => sent[a][b] || 0)));
  const s = (n) => st.members[n].status, state = (n) => `${n === leader ? "leader · " : ""}${LANE_LABEL[s(n)]}`;
  const dot = (n) => `<i style="background:var(--${LANE_INK[s(n)]})"></i>`;
  const head = names.map((n) => `<th scope="col" class="s-${s(n)}" title="${esc(`${n}: ${state(n)}`)}"><span class="h"><span class="v">${esc(n)}</span>${dot(n)}</span><span class="sr-only">, ${state(n)}</span></th>`).join("");
  const rows = names.map((a) => `<tr><th scope="row" class="s-${s(a)}" title="${esc(`${a}: ${state(a)}`)}"><span class="nm">${dot(a)}${esc(a)}</span><span class="st">${state(a)}</span></th>${names.map((b) => {
    if (a === b) return `<td class="self"><span class="sr-only">same machine</span></td>`;
    const c = sent[a][b] || 0, isHot = hot && hot[0] === a && hot[1] === b;
    if (!c) return `<td class="zero"><span aria-hidden="true">·</span><span class="sr-only">0</span></td>`;
    return `<td class="${isHot ? "hot" : ""}" style="--v:${(Math.log2(1 + c) / Math.log2(1 + max)).toFixed(2)}" title="${esc(`${a} → ${b}: ${c} message${c === 1 ? "" : "s"}`)}"><b>${c}</b>${isHot ? `<span class="sr-only">, latest</span>` : ""}</td>`;
  }).join("")}</tr>`).join("");
  return `<table class="talk"><caption class="sr-only">Messages between machines</caption>
    <thead><tr><td class="corner" aria-hidden="true"><span>to →</span><span>from ↓</span></td>${head}</tr></thead><tbody>${rows}</tbody></table>`;
}

function pulseNew(newMsgs) {
  if (!window.gsap || reduceMotion || !newMsgs.some((m) => m.to !== "-")) return;
  const seg = $("#net")._hot, dot = $("#net-dot");
  if (seg && dot && !$("#view-board").hidden)
    gsap.fromTo(dot, { attr: { cx: seg[0][0], cy: seg[0][1] }, opacity: 1 }, { attr: { cx: seg[1][0], cy: seg[1][1] }, opacity: 0, duration: 0.9, ease: "power2.inOut" });
  const cell = $("#net-grid .hot b");
  if (cell && !$("#view-board").hidden) gsap.fromTo(cell, { scale: 1.5 }, { scale: 1, duration: 0.5, ease: "back.out(3)" });
}

// ------------------------------------------------------------------ Machine & invite drawers
let inviteDrawerOpen = false;
function openDrawer(name, triggerEl = null) {
  if (!lastState || !lastState.members[name]) return;
  inviteDrawerOpen = false;
  const idr = $("#invite-drawer"); if (idr) idr.hidden = true;
  drawerMachine = name;
  drawerReturnFocus = triggerEl || document.activeElement;
  renderDrawer();
  const d = $("#machine-drawer"), bd = $("#drawer-backdrop");
  bd.hidden = false; d.hidden = false;
  if (window.gsap && !reduceMotion) gsap.fromTo(d, { x: 40, opacity: 0 }, { x: 0, opacity: 1, duration: 0.24, ease: "power3.out" });
  $("#drawer-close")?.focus();
}
function syncInviteDrawer() {
  const isDemo = Boolean(board?.demo);
  const demoEl = $("#invite-drawer-demo"), gen = $("#invite-drawer-gen"), nameInp = $("#invite-drawer-name"), privInp = $("#invite-drawer-private");
  if (demoEl) demoEl.hidden = !isDemo;
  if (gen) gen.disabled = isDemo;
  if (nameInp) nameInp.disabled = isDemo;
  if (privInp) privInp.disabled = isDemo;
}
function openInviteDrawer(triggerEl = null) {
  drawerMachine = null;
  const md = $("#machine-drawer"); if (md) md.hidden = true;
  inviteDrawerOpen = true;
  drawerReturnFocus = triggerEl || document.activeElement;
  syncInviteDrawer();
  const d = $("#invite-drawer"), bd = $("#drawer-backdrop");
  if (!d || !bd) return;
  bd.hidden = false; d.hidden = false;
  if (window.gsap && !reduceMotion) gsap.fromTo(d, { x: 40, opacity: 0 }, { x: 0, opacity: 1, duration: 0.24, ease: "power3.out" });
  (board?.demo ? $("#invite-drawer-close") : $("#invite-drawer-name"))?.focus();
}
function closeDrawer() {
  drawerMachine = null;
  inviteDrawerOpen = false;
  const md = $("#machine-drawer"), idr = $("#invite-drawer"), bd = $("#drawer-backdrop");
  if (md) md.hidden = true;
  if (idr) idr.hidden = true;
  if (bd) bd.hidden = true;
  drawerReturnFocus?.focus?.();
  drawerReturnFocus = null;
}
function renderDrawer() {
  if (!drawerMachine || !lastState?.members[drawerMachine]) return;
  const n = drawerMachine, m = lastState.members[n], i = m.info;
  const canPost = Boolean(board && !board.demo && board.human);
  $("#drawer-title").textContent = n;
  const sessSub = m.session ? (m.session.alive ? ` · session alive (${m.session.status || "running"})` : " · session dead") : "";
  $("#drawer-sub").textContent = `${LANE_LABEL[m.status]} · ${hw(i) || i.role || "machine"}${m.last ? ` · last seen ${hhmm(m.last)}` : ""}${sessSub}`;
  const myTasks = Object.values(lastState.tasks).filter((t) => t.owner === n).reverse();
  const openTasks = myTasks.filter((t) => t.state !== "done"), doneTasks = myTasks.filter((t) => t.state === "done");
  const myMsgs = lastMsgs.filter((x) => x.from === n || x.to === n).filter((x) => x.type !== "HB").slice(-16).reverse();
  const limHist = m.limitHistory.slice(-6).reverse();
  const assignForm = canPost && SAFE_NAME.test(n) ? `
    <form class="drawer-form" data-drawer-assign="${esc(n)}">
      <div class="inline-row"><input type="text" name="title" maxlength="200" placeholder="Assign new task to ${esc(n)}…"><button class="btn sm" type="submit">Assign</button></div>
    </form>` : "";
  const limForm = canPost && SAFE_NAME.test(n) ? `
    <form class="drawer-form" data-drawer-limit="${esc(n)}">
      <div class="inline-row"><input type="text" name="text" maxlength="600" placeholder="e.g. 40% used, resets 23:00"><button class="btn sm ghost" type="submit">Set limit</button></div>
    </form>` : "";
  $("#drawer-body").innerHTML = `
    <section class="drawer-sec">
      <h3>Usage limit${m.limitBy ? ` (reported by ${esc(m.limitBy)})` : ""}</h3>
      <div>${esc(m.limit ? limitShort(m.limit, m.limitTight) : "Not reported")}</div>
      ${limForm}
      ${limHist.length ? `<ol class="drawer-list" style="margin-top:8px">${limHist.map((h) => `<li><time>${hhmm(h.t)}</time> ${esc(h.text.replace(/(\b\d{1,2}:\d{2}\b)/g, (x) => hhmm(x)))}${h.by ? ` <span class="detail">(by ${esc(h.by)})</span>` : ""}</li>`).join("")}</ol>` : ""}
    </section>
    <section class="drawer-sec">
      <h3>Held resources (${(m.claims || []).length})</h3>
      <ol class="drawer-list">${(m.claims || []).map((c) => `<li><span class="t-id">${esc(c.resource)}</span> · since ${hhmm(c.at)}${c.note ? `: ${esc(c.note)}` : ""}</li>`).join("") || `<li class="quiet-note">No active resource claims.</li>`}</ol>
    </section>
    <section class="drawer-sec">
      <h3>Open tasks (${openTasks.length})</h3>
      ${assignForm}
      <ol class="drawer-list" style="margin-top:6px">${openTasks.map((t) => `<li><span class="t-id">${esc(t.id)}</span> <b>${esc(t.title)}</b> · ${esc(t.state)}${t.note ? `: ${esc(t.note)}` : ""}</li>`).join("") || `<li class="quiet-note">No open tasks.</li>`}</ol>
    </section>
    <section class="drawer-sec">
      <h3>Done &amp; last results (${doneTasks.length})</h3>
      <ol class="drawer-list">${doneTasks.map((t) => `<li><span class="t-id">${esc(t.id)}</span> <b>${esc(t.title)}</b>${t.note ? `<div class="m-proof">${esc(t.note)}</div>` : ""}</li>`).join("") || `<li class="quiet-note">No completed tasks yet.</li>`}</ol>
    </section>
    <section class="drawer-sec">
      <h3>Messages to &amp; from ${esc(n)}</h3>
      <ol class="drawer-list">${myMsgs.map((x) => { const d = ["NOTE", "LIMIT", "CLAIM"].includes(x.type) ? "" : eventDetail(x); return `<li><time>${hhmm(x.t)}</time> ${shortSentence(x)}${d ? `<div class="m-proof">${esc(d)}</div>` : ""}</li>`; }).join("") || `<li class="quiet-note">No messages yet.</li>`}</ol>
    </section>`;
}

// ------------------------------------------------------------------ History & Settings
function renderHistory(st, all) {
  syncFilterMembers("#hist-who", st);
  renderEventList("#history", all.slice(0, pos).filter((m) => m.type !== "HB").reverse(), "hist", 0, "#hist-who", "#hist-type", "#hist-q", "#hist-match", "#hist-clear");
  const s = $("#scrub"); s.max = all.length; s.value = pos;
  $("#scrub-label").textContent = live ? "Showing now" : pos ? `Showing ${hhmm(all[pos - 1]?.t)} · ${pos} of ${all.length}` : `Start · 0 of ${all.length}`;
}

function isDarkActive() {
  if (prefTheme === "dark") return true;
  if (prefTheme === "light") return false;
  return Boolean(window.matchMedia?.("(prefers-color-scheme: dark)").matches);
}

function applyPrefs() {
  if (prefTheme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = prefTheme;
  const dark = isDarkActive();
  const tt = $("#theme-toggle"), ttl = $("#theme-toggle-label");
  if (tt && ttl) {
    ttl.textContent = dark ? "Day" : "Night";
    tt.setAttribute("aria-pressed", String(dark));
    tt.title = dark ? "Switch to Day Enamel theme" : "Switch to Night Shift theme";
  }
  $("#pref-clock-12")?.setAttribute("aria-pressed", String(prefClock === "12"));
  $("#pref-clock-24")?.setAttribute("aria-pressed", String(prefClock === "24"));
  $("#pref-theme-auto")?.setAttribute("aria-pressed", String(prefTheme === "auto"));
  $("#pref-theme-light")?.setAttribute("aria-pressed", String(prefTheme === "light"));
  $("#pref-theme-dark")?.setAttribute("aria-pressed", String(prefTheme === "dark"));
  $("#pref-clamp-on")?.setAttribute("aria-pressed", String(prefClamp));
  $("#pref-clamp-off")?.setAttribute("aria-pressed", String(!prefClamp));
  const ab = $("#pref-alerts-btn");
  if (ab) { ab.setAttribute("aria-pressed", String(alertsOn)); ab.textContent = alertsOn ? "Alerts on" : "Turn alerts on"; }
}

function renderSettings(st) {
  applyPrefs();
  const c = board?.config || {}, canPost = Boolean(board && !board.demo && board.human);
  const mCount = st ? Object.values(st.members).filter((m) => !m.isHuman).length : 0;
  const tCount = st ? Object.keys(st.tasks).length : 0;
  const rows = [
    ["Mode", c.mode || "standard"],
    ["Transport", c.transport || "git"],
    ["Machines / tasks", `${mCount} / ${tCount}`],
    ["Quorum", String(c.quorum ?? 2)],
    ["ACK / heartbeat", `${c.ack_minutes ?? 10} min / ${c.hb_minutes ?? 15} min`],
    ["Hierarchy", `${c.hierarchy || "leader"}${c.strict ? " (strict)" : ""}`],
    ["Evidence rule", c.evidence_rule === false ? "off" : "on"],
    ["Model diversity", c.diversity_rule ? "on" : "off"],
  ];
  const dl = $("#board-meta");
  if (dl) dl.innerHTML = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
  const et = $("#edit-title"), ed = $("#edit-deadline"), es = $("#edit-board-save");
  if (et && document.activeElement !== et) et.value = c.title || "";
  if (ed && document.activeElement !== ed) ed.value = c.deadline || "";
  if (es) es.disabled = !canPost;
  const nd = $("#pref-notify-desc"), nf = board?.notify;
  if (nd) nd.textContent = nf?.enabled ? `Enabled via ${nf.server || "ntfy.sh"} (topic stays local).` : "Off on this machine. Configure locally via CLI.";
  const vb = $("#verify-box"), vf = board?.verify;
  if (vb) {
    if (board?.demo) vb.innerHTML = `<span class="quiet-note">Not checked in demo mode.</span>`;
    else if (!vf || vf.ok) vb.innerHTML = `<span class="verify-ok">Verified: no tampering detected.</span>`;
    else vb.innerHTML = `<span class="verify-bad">${vf.issues.length} integrity warning${vf.issues.length === 1 ? "" : "s"}</span><ul class="verify-list">${vf.issues.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
  }
  const ig = $("#invite-gen");
  if (ig) ig.disabled = Boolean(board?.demo);
  syncInviteDrawer();
}

// ------------------------------------------------------------------ Composer
function setSelectOptions(sel, opts) {
  if (!sel) return;
  const prev = sel.value;
  sel.innerHTML = opts.map(([v, label]) => `<option value="${esc(v)}">${esc(label)}</option>`).join("");
  if (opts.some(([v]) => v === prev)) sel.value = prev;
}
function syncComposerFields(st) {
  const typ = $("#post-type")?.value || "NOTE";
  const fTo = $("#field-to"), fTgt = $("#field-target"), fTitle = $("#field-title"), fDone = $("#field-done"), fText = $("#field-text");
  const lblTo = $("#post-to-label"), lblTgt = $("#post-target-label"), lblText = $("#post-text-label"), ta = $("#post-text");
  if (fTo) fTo.hidden = typ === "ANSWER";
  if (fTgt) { fTgt.hidden = !["ANSWER", "CHALLENGE"].includes(typ); fTgt.classList.toggle("wide", typ === "CHALLENGE"); }
  if (fTitle) fTitle.hidden = typ !== "ASSIGN";
  if (fDone) fDone.hidden = typ !== "ASSIGN";
  if (fText) fText.hidden = typ === "ASSIGN";
  if (lblTo) lblTo.textContent = typ === "LIMIT" || typ === "ASSIGN" ? "Machine" : "To";
  if (lblTgt) lblTgt.textContent = typ === "ANSWER" ? "Question / challenge" : "Target";
  if (lblText) lblText.textContent = typ === "LIMIT" ? "Usage & reset" : "Message";
  if (ta) ta.placeholder = typ === "LIMIT" ? 'e.g. 40% used, resets 23:00 or weekly 76% used (resets Tue 17:30)' : "Write a note, question, answer, or challenge…";
  if (!st) return;
  const workers = Object.keys(st.members).filter((n) => !st.members[n].isHuman && SAFE_NAME.test(n));
  const allNames = Object.keys(st.members).filter((n) => SAFE_NAME.test(n));
  let toOpts;
  if (typ === "ASSIGN" || typ === "LIMIT") toOpts = workers.length ? workers.map((n) => [n, n]) : [["", "No machines joined"]];
  else if (typ === "QUESTION") toOpts = [["leader", "Leader"], ...allNames.map((n) => [n, n])];
  else if (typ === "CHALLENGE") toOpts = [["-", "Auto (owner / leader)"], ["leader", "Leader"], ...allNames.map((n) => [n, n])];
  else toOpts = [["-", "Everyone"], ["leader", "Leader"], ...allNames.map((n) => [n, n])];
  setSelectOptions($("#post-to"), toOpts);
  if (typ === "ANSWER") {
    const openQ = Object.values(st.questions).filter((q) => !q.answered).map((q) => [q.id, `${q.id} · ${q.text.slice(0, 34)}`]);
    const openC = Object.values(st.challenges).filter((c) => c.open).map((c) => [c.id, `${c.id} · ${c.text.slice(0, 34)}`]);
    const allQC = [...openQ, ...openC];
    if (!allQC.length) {
      for (const q of Object.values(st.questions)) allQC.push([q.id, `${q.id} (answered)`]);
      for (const c of Object.values(st.challenges)) allQC.push([c.id, `${c.id} (closed)`]);
    }
    setSelectOptions($("#post-target"), allQC.length ? allQC : [["", "No Q-n or C-n on board"]]);
  } else if (typ === "CHALLENGE") {
    const tgtOpts = [["-", "The plan (-)"],
      ...Object.values(st.tasks).reverse().map((t) => [t.id, `${t.id} · ${t.title.slice(0, 32)}`]),
      ...Object.values(st.props).reverse().map((p) => [p.id, `${p.id} · ${p.text.slice(0, 32)}`])];
    setSelectOptions($("#post-target"), tgtOpts);
  }
}
function renderComposer(st) {
  const form = $("#post-form"), demoNote = $("#composer-demo"), setup = $("#composer-setup"), who = $("#composer-who");
  if (!form) return;
  const isDemo = Boolean(board?.demo), human = board?.human || "";
  if (demoNote) demoNote.hidden = !isDemo;
  if (setup) setup.hidden = isDemo || Boolean(human);
  form.hidden = isDemo;
  if (who) who.textContent = isDemo ? "Read-only" : human ? `Posting as ${human}` : "Human not joined";
  syncComposerFields(st);
}
function setComposerOpen(open) {
  const c = $("#composer"), b = $("#composer-toggle");
  if (!c) return;
  c.classList.toggle("open", open);
  if (b) { b.setAttribute("aria-expanded", String(open)); b.textContent = open ? "Hide" : "Write"; }
}
let postStatusTimer = null;
function setPostStatus(msg, cls = "") {
  const el = $("#post-status");
  if (!el) return;
  clearTimeout(postStatusTimer);
  el.textContent = msg;
  el.className = "post-status" + (cls ? " " + cls : "");
  if (cls === "ok") postStatusTimer = setTimeout(() => { if (el.textContent === msg) el.textContent = ""; }, 3000);
}
async function submitPost(e) {
  e.preventDefault();
  if (posting || !board || board.demo) return;
  const typ = $("#post-type").value, to = $("#post-to").value, target = $("#post-target").value;
  let payload;
  if (typ === "ASSIGN") {
    const title = $("#post-title").value.trim(), done = $("#post-done").value.trim();
    if (!SAFE_NAME.test(to)) return setPostStatus("Pick a machine.", "err");
    if (!title) return setPostStatus("Write a task title.", "err");
    payload = { type: "ASSIGN", to, title, done };
  } else {
    const text = $("#post-text").value.trim();
    if (!text) return setPostStatus("Write a message first.", "err");
    if (text.length > 600) return setPostStatus("Message must be 600 characters or fewer.", "err");
    if (typ === "ANSWER" && !SAFE_ID.test(target)) return setPostStatus("Pick an existing Q-n or C-n.", "err");
    if (typ === "LIMIT" && !SAFE_NAME.test(to)) return setPostStatus("Pick a machine.", "err");
    payload = { type: typ, to: typ === "ANSWER" ? "-" : to, target: ["ANSWER", "CHALLENGE"].includes(typ) ? target : "-", text };
  }
  posting = true; $("#post-submit").disabled = true; setPostStatus("Posting…");
  try {
    const res = await apiPost(payload);
    if (!res.ok) { setPostStatus(res.data.error || `Failed (${res.status})`, "err"); return; }
    $("#post-text").value = ""; $("#post-title").value = ""; $("#post-done").value = ""; $("#post-count").textContent = "";
    setPostStatus("Posted.", "ok");
    await load();
  } catch { setPostStatus("Can't reach fleet ui. Is it still running?", "err"); }
  finally { posting = false; $("#post-submit").disabled = false; }
}

// ------------------------------------------------------------------ Render & polling
function render() {
  if (!board) return;
  const all = board.messages, msgs = all.slice(0, pos);
  const at = live && !board.demo ? new Date(board.now) : new Date(msgs.at(-1)?.t || board.now);
  const st = computeState(msgs, board.config, at, live && !board.demo ? (board.tamper || []) : [], live && !board.demo ? (board.sessions || {}) : {}, live && !board.demo ? (board.conflicts || []) : []);
  lastState = st; lastMsgs = msgs;
  renderNeeds(st); renderComposer(st); renderRows(st); renderNet(st, msgs); renderLower(st, msgs);
  if (!$("#view-connections").hidden) renderMap(st, msgs);
  if (!$("#view-history").hidden) renderHistory(st, all);
  if (!$("#view-settings")?.hidden) renderSettings(st);
  if (drawerMachine) renderDrawer();
  if (msgs.length > lastMsgCount && lastMsgCount) pulseNew(msgs.slice(lastMsgCount));
  lastMsgCount = msgs.length;
  hydrated = true;

  const isLive = live && !board.demo;
  $(".live-dot").className = "live-dot" + (isLive ? " on" : " replay");
  $("#live-text").textContent = isLive ? `Live · ${hhmm(board.now)}` : board.demo && live ? `Demo · ${hhmm(msgs.at(-1)?.t)}` : `Replay · ${hhmm(msgs.at(-1)?.t)}`;
  const dl = board.config.deadline;
  $("#dl-wrap").hidden = !dl; $("#left-wrap").hidden = !dl;
  if (dl) {
    const left = new Date(dl) - at, h = Math.floor(left / 3600e3), mm = Math.floor((left % 3600e3) / 60000);
    $("#deadline").textContent = hhmm(dl);
    $("#left").textContent = left > 0 ? `${h} h ${String(mm).padStart(2, "0")} m` : "Passed";
    $("#left").classList.toggle("tight", left < 30 * 60000);
  }
}

async function load() {
  try {
    const r = await fetch("api/board", { cache: "no-store" });
    if (!r.ok) throw new Error(String(r.status));
    const data = await r.json();
    board = data;
    $("#title").textContent = data.config.title || "Board";
    if (live) pos = data.messages.length;
  } catch {
    $("#live-text").textContent = "Can't reach fleet ui. Is it still running?";
    $(".live-dot").className = "live-dot";
    return;
  }
  render();
}

// ------------------------------------------------------------------ Interactions
function selectTab(id) {
  for (const t of document.querySelectorAll(".tabs [role=tab]")) {
    const on = t.id === id;
    t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1;
    $("#" + t.getAttribute("aria-controls")).hidden = !on;
  }
  render();
}
document.querySelector(".tabs").addEventListener("click", (e) => { const b = e.target.closest("[role=tab]"); if (b) selectTab(b.id); });
document.querySelector(".tabs").addEventListener("keydown", (e) => {
  const tabs = [...document.querySelectorAll(".tabs [role=tab]")], k = tabs.indexOf(document.activeElement);
  if (k < 0 || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  const n = tabs[(k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length]; n.focus(); selectTab(n.id);
});
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-copy]"); if (b) return copy(b.dataset.copy, b.dataset.what);
  const t = e.target.closest("[data-tab]"); if (t) { selectTab(t.dataset.tab); $("#" + t.dataset.tab).focus(); return; }
  const dr = e.target.closest("[data-drawer]"); if (dr) return openDrawer(dr.dataset.drawer, dr);
  const inv = e.target.closest("[data-open-invite]"); if (inv) return openInviteDrawer(inv);
  const ex = e.target.closest("[data-expand]");
  if (ex) { const id = ex.dataset.expand; if (expanded.has(id)) expanded.delete(id); else expanded.add(id); render(); return; }
  const qa = e.target.closest("[data-quick-answer]");
  if (qa) {
    qa.disabled = true;
    const res = await apiPost({ type: "ANSWER", target: qa.dataset.quickAnswer, text: qa.dataset.answerVal });
    if (!res.ok) toast(res.data.error || "Failed"); else await load();
    return;
  }
  const rep = e.target.closest("[data-reply-target]");
  if (rep && !board?.demo) {
    setComposerOpen(true); $("#post-type").value = "ANSWER"; syncComposerFields(lastState);
    if ($("#post-target")) $("#post-target").value = rep.dataset.replyTarget;
    setPostStatus(`Replying to ${rep.dataset.replyTarget}`);
    $("#composer")?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
    $("#post-text")?.focus(); return;
  }
  const asg = e.target.closest("[data-assign-to]");
  if (asg && !board?.demo) {
    setComposerOpen(true); $("#post-type").value = "ASSIGN"; syncComposerFields(lastState);
    if ($("#post-to")) $("#post-to").value = asg.dataset.assignTo;
    setPostStatus(`Assigning to ${asg.dataset.assignTo}`);
    $("#composer")?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
    $("#post-title")?.focus(); return;
  }
  const reas = e.target.closest("[data-reassign-title]");
  if (reas && !board?.demo) {
    setComposerOpen(true); $("#post-type").value = "ASSIGN"; syncComposerFields(lastState);
    if ($("#post-title")) $("#post-title").value = reas.dataset.reassignTitle;
    setPostStatus("Pick a machine for the reassigned task");
    $("#composer")?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
    $("#post-to")?.focus(); return;
  }
  const lf = e.target.closest("[data-limit-for]");
  if (lf && !board?.demo) {
    setComposerOpen(true); $("#post-type").value = "LIMIT"; syncComposerFields(lastState);
    if ($("#post-to")) $("#post-to").value = lf.dataset.limitFor;
    setPostStatus(`Reporting usage for ${lf.dataset.limitFor}`);
    $("#composer")?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
    $("#post-text")?.focus(); return;
  }
  const op = e.target.closest("[data-open-prop]");
  if (op) {
    selectWorkTab("proposals");
    const pid = op.dataset.openProp; expanded.add("prop:" + pid); render();
    $("#prop-item-" + pid)?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
    return;
  }
  const vb = e.target.closest("[data-vote-id]");
  if (vb) {
    const pid = vb.dataset.voteId, choice = vb.dataset.voteChoice;
    const reason = document.querySelector(`[data-prop-reason="${pid}"]`)?.value.trim() || choice;
    const res = await apiPost({ type: "VOTE", target: pid, choice, text: reason });
    if (!res.ok) toast(res.data.error || "Vote failed"); else await load();
    return;
  }
  const db = e.target.closest("[data-decide-id]");
  if (db) {
    const pid = db.dataset.decideId, reason = document.querySelector(`[data-prop-reason="${pid}"]`)?.value.trim() || "";
    const res = await apiPost({ type: "DECIDE", target: pid, text: reason });
    if (!res.ok) toast(res.data.error || "Decide failed"); else await load();
    return;
  }
  const ov = e.target.closest("[data-overrule-id]");
  if (ov) {
    const pid = ov.dataset.overruleId, verdict = ov.dataset.overruleVerdict;
    const inp = document.querySelector(`[data-prop-reason="${pid}"]`), reason = inp?.value.trim() || "";
    if (!reason) { toast("Overruling requires a reason"); inp?.focus(); return; }
    const res = await apiPost({ type: "DECIDE", target: pid, verdict, text: reason });
    if (!res.ok) toast(res.data.error || "Overrule failed"); else await load();
    return;
  }
});
document.addEventListener("submit", async (e) => {
  const da = e.target.closest("[data-drawer-assign]");
  if (da) {
    e.preventDefault();
    const to = da.dataset.drawerAssign, inp = da.querySelector('input[name="title"]'), title = inp.value.trim();
    if (!title) return;
    const res = await apiPost({ type: "ASSIGN", to, title });
    if (!res.ok) toast(res.data.error || "Assign failed"); else { inp.value = ""; await load(); }
    return;
  }
  const dl = e.target.closest("[data-drawer-limit]");
  if (dl) {
    e.preventDefault();
    const to = dl.dataset.drawerLimit, inp = dl.querySelector('input[name="text"]'), text = inp.value.trim();
    if (!text) return;
    const res = await apiPost({ type: "LIMIT", to, text });
    if (!res.ok) toast(res.data.error || "Limit update failed"); else { inp.value = ""; await load(); }
  }
});
$("#drawer-close")?.addEventListener("click", closeDrawer);
$("#invite-drawer-close")?.addEventListener("click", closeDrawer);
$("#drawer-backdrop")?.addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (drawerMachine || inviteDrawerOpen) return closeDrawer();
    const act = document.activeElement;
    if (act && (act.id === "rec-q" || act.id === "hist-q")) {
      if (act.value) { act.value = ""; board && render(); }
      else act.blur();
      return;
    }
  }
  if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
    if ($("#view-history").hidden) selectWorkTab("recent");
    const q = !$("#view-history").hidden ? $("#hist-q") : $("#rec-q");
    if (q) { e.preventDefault(); q.focus(); }
  }
});
function selectWorkTab(name) {
  for (const t of document.querySelectorAll(".work-tabs [role=tab]")) {
    const on = t.dataset.workTab === name;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    const p = $("#" + t.getAttribute("aria-controls"));
    if (p) p.hidden = !on;
  }
}
document.querySelector(".work-tabs")?.addEventListener("click", (e) => {
  const b = e.target.closest("[role=tab]");
  if (b && b.dataset.workTab) selectWorkTab(b.dataset.workTab);
});
document.querySelector(".work-tabs")?.addEventListener("keydown", (e) => {
  if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
  const tabs = [...document.querySelectorAll(".work-tabs [role=tab]")];
  const k = tabs.indexOf(document.activeElement);
  if (k < 0) return;
  const n = tabs[(k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
  n.focus();
  if (n.dataset.workTab) selectWorkTab(n.dataset.workTab);
});
$("#composer-toggle")?.addEventListener("click", () => {
  const open = !$("#composer")?.classList.contains("open");
  setComposerOpen(open);
  if (open) ($("#post-type").value === "ASSIGN" ? $("#post-title") : $("#post-text"))?.focus();
});
$("#post-type")?.addEventListener("change", () => { syncComposerFields(lastState); setPostStatus(""); });
$("#post-form")?.addEventListener("submit", submitPost);
$("#post-text")?.addEventListener("input", (e) => { const n = e.target.value.length; $("#post-count").textContent = n > 250 ? `${n} / 600` : ""; });
$("#post-text")?.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") $("#post-form")?.requestSubmit(); });

for (const id of ["#rec-who", "#rec-type", "#rec-q", "#hist-who", "#hist-type", "#hist-q"]) {
  $(id)?.addEventListener("input", () => board && render());
  $(id)?.addEventListener("change", () => board && render());
}
$("#rec-clear")?.addEventListener("click", () => {
  $("#rec-who").value = ""; $("#rec-type").value = ""; $("#rec-q").value = "";
  if (board) render();
});
$("#hist-clear")?.addEventListener("click", () => {
  $("#hist-who").value = ""; $("#hist-type").value = ""; $("#hist-q").value = "";
  if (board) render();
});
$("#theme-toggle")?.addEventListener("click", () => {
  const next = isDarkActive() ? "light" : "dark";
  setPref("fleet-theme", next, () => { prefTheme = next; });
});
$("#board-edit-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const stEl = $("#edit-board-status");
  const title = $("#edit-title").value.trim(), deadline = $("#edit-deadline").value.trim();
  const res = await apiPost({ type: "UPDATE", title, deadline });
  if (!res.ok) { stEl.textContent = res.data.error || "Save failed"; stEl.className = "post-status err"; }
  else { stEl.textContent = "Saved."; stEl.className = "post-status ok"; await load(); }
});
async function submitInvite(nameSel, privSel, outWrapSel, outSel, statusSel) {
  const stEl = $(statusSel);
  if (board?.demo) { stEl.textContent = "Demo board is read-only. Start a real board with fleet init."; stEl.className = "post-status err"; return; }
  const name = $(nameSel).value.trim(), priv = $(privSel).checked ? "1" : "0";
  if (!SAFE_NAME.test(name)) { stEl.textContent = "Use lowercase letters, digits, - or _ (1–24 chars)."; stEl.className = "post-status err"; return; }
  const r = await fetch(`api/invite?name=${encodeURIComponent(name)}&private=${priv}`, { headers: { "X-Fleet-Token": board?.post_token || "" } });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { stEl.textContent = data.error || "Invite failed"; stEl.className = "post-status err"; return; }
  $(outSel).textContent = data.invite; $(outWrapSel).hidden = false;
  stEl.textContent = `Ready for ${data.name}.`; stEl.className = "post-status ok";
}
$("#invite-form")?.addEventListener("submit", (e) => { e.preventDefault(); submitInvite("#invite-name", "#invite-private", "#invite-out-wrap", "#invite-out", "#invite-status"); });
$("#invite-copy")?.addEventListener("click", () => copy($("#invite-out").textContent, "the invite prompt"));
$("#invite-drawer-form")?.addEventListener("submit", (e) => { e.preventDefault(); submitInvite("#invite-drawer-name", "#invite-drawer-private", "#invite-drawer-out-wrap", "#invite-drawer-out", "#invite-drawer-status"); });
$("#invite-drawer-copy")?.addEventListener("click", () => copy($("#invite-drawer-out").textContent, "the invite prompt"));

function setPref(key, val, apply) { try { localStorage.setItem(key, val); } catch {} apply(); applyPrefs(); render(); }
$("#pref-clock-12")?.addEventListener("click", () => setPref("fleet-clock", "12", () => { prefClock = "12"; }));
$("#pref-clock-24")?.addEventListener("click", () => setPref("fleet-clock", "24", () => { prefClock = "24"; }));
$("#pref-theme-auto")?.addEventListener("click", () => setPref("fleet-theme", "auto", () => { prefTheme = "auto"; }));
$("#pref-theme-light")?.addEventListener("click", () => setPref("fleet-theme", "light", () => { prefTheme = "light"; }));
$("#pref-theme-dark")?.addEventListener("click", () => setPref("fleet-theme", "dark", () => { prefTheme = "dark"; }));
$("#pref-clamp-on")?.addEventListener("click", () => setPref("fleet-clamp", "on", () => { prefClamp = true; }));
$("#pref-clamp-off")?.addEventListener("click", () => setPref("fleet-clamp", "off", () => { prefClamp = false; }));
$("#pref-alerts-btn")?.addEventListener("click", () => $("#alerts-btn")?.click());
applyPrefs();

function stop() { if (playing) clearInterval(playing); playing = null; $("#play").textContent = "Replay from start"; }
$("#scrub").addEventListener("input", (e) => { if (!board) return; stop(); live = false; pos = Number(e.target.value); for (const k in prevLane) delete prevLane[k]; render(); });
$("#to-now").addEventListener("click", () => { if (!board) return; stop(); live = true; pos = board.messages.length; render(); });
$("#play").addEventListener("click", () => {
  if (!board || !board.messages.length) return;
  if (playing) return stop();
  live = false; pos = 0; for (const k in prevLane) delete prevLane[k];
  $("#play").textContent = "Pause replay";
  playing = setInterval(() => { if (pos >= board.messages.length) return stop(); pos++; render(); }, 700);
});
let resizeTimer;
window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => { if (board && lastState) { placeMagnets(lastState, false); if (!$("#view-connections").hidden) renderMap(lastState, lastMsgs); } }, 150); });

load();
document.fonts?.ready.then(() => { if (board && lastState) placeMagnets(lastState, false); });
setInterval(() => { if ((!document.hidden || alertsOn) && !board?.demo) load(); }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden && !board?.demo) load(); });
