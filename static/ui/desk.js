/* Staff-only UI. The server independently checks the permission for each command. */
let db,
  channel,
  connected = false,
  current,
  activeId = "",
  filterText = "",
  group = "",
  period = 7,
  speaker,
  lastFetch = 0;
dark = true;
const sections = {
  overview: ["layout-dashboard", "Мониторинг"],
  users: ["users", "Клиенты"],
  accounts: ["wallet", "Счета и карты"],
  funding: ["wallet", "Пополнения"],
  transactions: ["arrow-left-right", "Все переводы"],
  fraud: ["shield-alert", "Расследования"],
  alerts: ["bell", "Уведомления"],
  developer: ["code-xml", "Разработчик"],
  simulate: ["flask-conical", "Симулятор"],
  rules: ["sliders-horizontal", "Правила"],
  audit: ["scroll-text", "Журнал"],
  roles: ["key-round", "Сотрудники"],
  presentation: ["presentation", "Презентация"],
};
const roles = {
  super: "Super Admin",
  admin: "Администратор",
  security: "Аналитик",
  disabled: "Отключён",
};
const classes = {
  normal: "Обычная",
  suspicious: "Подозрительная",
  high: "Высокий риск",
  fraud: "Мошенничество",
  false: "Ложное срабатывание",
};
const reasons = {
  AmountLimitHandler: "Превышен лимит",
  BalanceCheckHandler: "Недостаточно средств",
  DeviceAndTimeHandler: "Ночь и новое устройство",
  GeoLocationHandler: "Рискованный IP",
  AccountAccessProxy: "Доступ запрещён",
};
const kind = {
  APPROVED: "Перевод выполнен",
  BLOCKED: "Перевод отклонён",
  REVIEW: "Решение аналитика",
  REPORT: "Жалоба клиента",
  SUSPEND: "Профиль заблокирован",
  RESTORE: "Доступ восстановлен",
  ROLE: "Роль изменена",
  FREEZE: "Карта заморожена",
  UNFREEZE: "Карта разморожена",
  RULES: "Обновлены лимиты",
  REGISTER: "Регистрация",
  JOIN: "Новый гость",
  LOGIN: "Вход",
  LOGOUT: "Выход",
  NEW_DEVICE: "Новое устройство",
  STAFF_LOGIN: "Вход сотрудника",
  STAFF_LOGOUT: "Выход сотрудника",
  TOPUP: "Заявка на пополнение",
  TOPUP_APPROVED: "Пополнение одобрено",
  TOPUP_REJECTED: "Отказ в пополнении",
  RECEIVED: "Поступление",
  ANSWER: "Ответ клиента",
  CASE_NOTICE: "Статус расследования",
  CARD: "Новая карта",
  PROFILE: "Профиль изменён",
  STATE: "Действие с картой",
  READ: "Уведомления прочитаны",
  ENABLE: "Подключена 2FA",
  DISABLE: "Отключена 2FA",
  PASSWORD: "Смена пароля",
  SETUP: "Настройка 2FA",
};
const key = (x) => encodeURIComponent(x).replaceAll("'", "%27");
const person = (login) => db.people.find((p) => p.login === login);
const who = (p) => esc(p?.name || "Система");
const isBoss = () => db.role === "super";
const controls = (k) =>
  !["roles", "rules", "simulate", "developer", "presentation"].includes(k) ||
  isBoss();
const badge = (v, cls = "") => `<span class="pill ${cls}">${esc(v)}</span>`;
const stat = (n, s, v) =>
  panel(
    `<div class="between"><small>${s}</small>${I(n)}</div><div class="num">${v}</div>`,
  );
const none = (s = "Событий пока нет") => `<div class="empty">${s}</div>`;
const optionList = (obj) =>
  Object.entries(obj)
    .map(([k, v]) => opt(k, v))
    .join("");
async function deskCall(k, d) {
  const r = await fetch(
    "/desk/" + k,
    d
      ? {
          method: "POST",
          headers: { "X-Yulduz": "1", "Content-Type": "application/json" },
          body: JSON.stringify(d),
        }
      : {},
  );
  if (!r.ok) {
    if (r.status === 401 && db) location.reload();
    throw Error(
      {
        400: "Проверь поля и лимиты",
        401: "Проверь логин и пароль",
        403: "Действие недоступно",
        409: "Данные изменились. Открой запись заново.",
      }[r.status] || "Нет ответа от сервера",
    );
  }
  return r.json();
}
async function initDesk() {
  const { setup } = await deskCall("status");
  if (!setup)
    try {
      db = await deskCall("data");
      mount();
      watchStaff();
      return;
    } catch (e) {
      if (!e.message.includes("пароль")) throw e;
    }
  app.innerHTML = `<div class="login"><div class="between">${brand}${badge("STAFF")}</div>${panel(form(setup ? "setup" : "login", "<h1>" + (setup ? "Главный администратор" : "Вход сотрудника") + "</h1><p>" + (setup ? "Первый запуск на Mac. Придумай отдельный логин и пароль от 8 символов. Сохрани их для следующих входов." : "Управление учебным банком с этого компьютера.") + "</p>" + input("name", "Логин сотрудника", "text", "required minlength=3 maxlength=35 autocomplete=username") + pwd(setup) + send(setup ? "Создать Super Admin" : "Войти", "arrow-right") + link("dashboard", "Клиентский кабинет", "user")))}</div>`;
  refresh();
}
function allEvents() {
  return db.people
    .flatMap((p) => p.events.map((e) => ({ ...e, p })))
    .sort((a, b) =>
      b.transaction.timestamp.localeCompare(a.transaction.timestamp),
    );
}
function isCase(e) {
  return (
    caseOf(e) ||
    !e.approved ||
    e.reported ||
    e.review ||
    e.fraud_pipeline.total_risk_score >= 50
  );
}
function classification(e) {
  return e.review?.decision || "";
}
function reason(e) {
  if (e.topup) return "Пополнение";
  return (
    reasons[e.fraud_pipeline.blocked_by] ||
    (e.reported ? "Жалоба клиента" : "Проверки пройдены")
  );
}
function byRef(id) {
  return allEvents().find((e) => txid(e) === id);
}
function unreadAdmin() {
  return db.log.filter((l) => l.alert && l.seq > db.seen).length;
}
function mount() {
  if (!db) return;
  dlg.close();
  const next = location.hash.slice(1).split("/")[0] || "overview";
  if (next !== page) {
    filterText = "";
    group = "";
  }
  page = Object.hasOwn(sections, next) && controls(next) ? next : "overview";
  if (page === "presentation") {
    showSlide();
    return;
  }
  document.title = sections[page][1] + " · Yulduz Bank";
  app.innerHTML = `<aside>${brand}<div class="navlabel">УПРАВЛЕНИЕ БАНКОМ</div><nav>${Object.entries(
    sections,
  )
    .filter(([k]) => controls(k))
    .map(
      ([k, [n, s]]) =>
        (k === "developer" || k === "audit"
          ? '<div class="divider"></div>'
          : "") + link("admin#" + k, s, n, k === page ? "on" : ""),
    )
    .join(
      "",
    )}</nav><div class="foot"><div class="row profile"><span class="avatar">${I("shield-check")}</span><div class="grow"><b class="clip">${esc(db.login)}</b><small>${roles[db.role]}</small></div>${icon("log-out", "perform('logout')", "Выйти")}</div></div></aside>
 <main onclick="$('aside').classList.remove('show')"><div class="content"><header class="between"><div class="row">${icon("menu", "event.stopPropagation();$('aside').classList.add('show')", "Меню", "menu")}<div><h1>${sections[page][1]}</h1><p>Yulduz Bank · Учебная среда</p></div></div><div class="row"><span id="live"></span><a class="icon" href="/dashboard" target="_blank" title="Клиентский кабинет">${I("user")}</a>${icon(speaker ? "volume-2" : "volume-x", "sound(this)", "Звук предупреждений")}${icon("qr-code", "pair()", "Подключить телефон")}<a class="icon" href="#alerts" aria-label="Уведомления">${I("bell")}<span id="count"></span></a></div></header><div id="body"></div></div></main>`;
  render();
  window.scrollTo(0, 0);
}
function render() {
  if (!db || page === "presentation") return;
  $("#live").innerHTML = badge(
    connected ? "● В сети" : "Подключение…",
    connected ? "" : "warn",
  );
  $("#count").innerHTML = unreadAdmin()
    ? '<b class="counter">' + unreadAdmin() + "</b>"
    : "";
  if (!$("#body")) return;
  const fund = document.querySelector('nav a[href="/admin#funding"]');
  if (fund) {
    fund.querySelector("b")?.remove();
    const total = requests().filter((a) => a.status === "pending").length;
    if (total)
      fund.insertAdjacentHTML("beforeend", '<b class="pill">' + total + "</b>");
  }

  if (["rules", "roles", "simulate"].includes(page) && $("#body form")) {
    refresh();
    return;
  }
  const active = document.activeElement?.id;
  const at = active === "query" ? $("#query").selectionStart : null;
  $("#body").innerHTML = {
    overview,
    users: customers,
    accounts: allCards,
    funding: fundingDesk,
    transactions: listing,
    fraud: listing,
    developer: listing,
    alerts: () => logs(true),
    audit: () => logs(false),
    simulate: simulator,
    rules: limits,
    roles: team,
  }[page]();
  if (page === "simulate") sync();
  if (at !== null && $("#query")) {
    $("#query").focus();
    $("#query").setSelectionRange(at, at);
  }
  refresh();
}
function pairHTML() {
  return db.url
    ? `<div class="center"><img class="qr" src="data:image/svg+xml;base64,${db.qr}" alt="QR для входа гостя"><b class="address">${esc(db.url)}</b><small>Одна сеть Wi-Fi с Mac. Вводи только вымышленные данные.</small></div>`
    : none("Нет адреса Wi-Fi. Подключи Mac к сети и перезапусти сервер.");
}
function pair() {
  modal("Подключить телефон", pairHTML());
}
function overview() {
  const all = allEvents(),
    pending = all.filter((e) => isPending(e)),
    online = new Set(db.online.map((o) => o[0])).size;
  const bins = Array.from({ length: period }, (_, i) => {
    let d = new Date();
    d.setDate(d.getDate() - period + 1 + i);
    return { d, total: 0, blocked: 0, fraud: 0 };
  });
  const counts = {};
  for (const e of all) {
    let b = bins.find(
      (b) =>
        b.d.toDateString() === new Date(e.transaction.timestamp).toDateString(),
    );
    if (!b) continue;
    b.total++;
    if (classification(e) === "fraud") b.fraud++;
    if (!e.approved) {
      b.blocked++;
      counts[reason(e)] = (counts[reason(e)] || 0) + 1;
    }
  }
  const max = Math.max(1, ...bins.map((b) => b.total)),
    sum = bins.reduce((s, b) => s + b.blocked, 0);
  const plot = `<div class="between"><h2>Активность</h2><select class="tiny" aria-label="Период" onchange="period=+this.value;render()">${[7, 30].map((n) => `<option value="${n}" ${period === n ? "selected" : ""}>${n} дней</option>`).join("")}</select></div><div class="row gap wrap">${badge("Всего " + bins.reduce((s, b) => s + b.total, 0))}${badge("Отклонено " + sum, "bad")}${badge("Мошенничество " + bins.reduce((n, b) => n + b.fraud, 0), "warn")}</div><div class="bars">${bins.map((b, i) => `<div title="${b.d.toLocaleDateString()} · всего ${b.total}, отказов ${b.blocked}, мошенничество ${b.fraud}"><span style="height:${(100 * b.total) / max}%"><b style="height:${(100 * b.blocked) / (b.total || 1)}%"></b></span><i style="height:${(100 * b.fraud) / max}%"></i><small>${period === 7 || i % 5 === 0 ? b.d.getDate() : ""}</small></div>`).join("")}</div>`;
  return `<div class="stats">${stat("users", "Клиенты", db.people.length)}${stat("radio", "Онлайн", online)}${stat("shield-alert", "Ждут проверки", pending.length)}${stat("arrow-left-right", "Оборот за всё время", money(all.reduce((n, e) => n + (e.approved ? e.transaction.amount : 0), 0)))}</div><div class="duo gap"><div class="stack">${panel(plot)}${panel(head("Лента операций", link("admin#transactions", "Все →")) + all.slice(0, 6).map(entry).join(""))}</div><div class="stack">${panel(head("Вход с телефона") + pairHTML())}${panel(head("Подключения") + (db.online.map(([l, ip, d]) => `<div class="item">${I("smartphone")}<div class="grow">${who(person(l))}<small>${esc(d)} · ${esc(ip)}</small></div></div>`).join("") || none("Ожидаем клиента")))}${panel(
    head("Причины отказов") +
      (Object.entries(counts)
        .map(
          ([k, v]) =>
            `<div class="between full gap">${k}<b>${v}</b></div><progress max="${sum}" value="${v}"></progress>`,
        )
        .join("") || none()),
  )}</div></div>`;
}
const phases = {
  open: "Открыто",
  investigating: "В работе",
  waiting: "Ждём клиента",
  fraud: "Мошенничество",
  false: "Ложное срабатывание",
  closed: "Закрыто",
};
const levels = {
  low: "Низкий",
  medium: "Средний",
  high: "Высокий",
  critical: "Критический",
};
const caseId = (a) => "INC-" + String(a.id).padStart(6, "0");
const caseOf = (e) => db.cases?.[txid(e)];
const isPending = (e) => isCase(e) && caseOf(e)?.status !== "closed";
let phaseFilter = "",
  ownerFilter = "",
  priorityFilter = "";
function filterSelect(text, values, chosen, variable) {
  return `<select aria-label="${text}" onchange="${variable}=this.value;render()">${Object.entries(
    { "": text, ...values },
  )
    .map(
      ([k, v]) =>
        `<option value="${esc(k)}" ${chosen === k ? "selected" : ""}>${esc(v)}</option>`,
    )
    .join("")}</select>`;
}
function caseBoard() {
  let all = Object.values(db.cases || {});
  const options = Object.fromEntries((db.agents || []).map((v) => [v, v]));
  return `<div class="row wrap">${badge("Активные · " + all.filter((c) => c.status !== "closed").length)}${badge("Ждём ответа · " + all.filter((c) => c.status === "waiting").length, "warn")}${badge("Закрыто · " + all.filter((c) => c.status === "closed").length)}</div><div class="row wrap gap">${filterSelect("Все статусы", phases, phaseFilter, "phaseFilter")}${filterSelect("Все приоритеты", levels, priorityFilter, "priorityFilter")}${filterSelect("Все сотрудники", { "-": "Не назначен", ...options }, ownerFilter, "ownerFilter")}</div><br>`;
}
function caseMatch(e) {
  const a = caseOf(e);
  return (
    !!a &&
    (!phaseFilter || a.status === phaseFilter) &&
    (!priorityFilter || a.priority === priorityFilter) &&
    (!ownerFilter || (a.assignee || "-") === ownerFilter)
  );
}
function caseRow(e) {
  const a = caseOf(e);
  if (!a) return "";
  return `<div class="row wrap caseLine">${badge(caseId(a))}${badge(phases[a.status], a.status === "waiting" ? "warn" : "")}${badge(levels[a.priority], a.priority === "critical" ? "bad" : "")}<small>${esc(a.assignee || "Без ответственного")}</small></div>`;
}
function caseForm(e) {
  const a = caseOf(e);
  const opts = (db.agents || [db.login]).map((x) => opt(esc(x), x)).join("");
  const history = (a?.history || [])
    .map(
      (h) =>
        `<div class="caseStep"><small>${date(h.stamp)} · ${esc(h.actor)} · ${phases[h.status]} · ${levels[h.priority] || ""} ${h.assignee ? " → " + esc(h.assignee) : ""}</small><p>${esc(h.text)}</p></div>`,
    )
    .join("");
  return (
    head(
      a ? caseId(a) : "Новое расследование",
      badge(phases[a?.status] || "Новая проверка"),
    ) +
    form(
      "review",
      '<div class="two">' +
        select("assignee", "Ответственный", opts) +
        select("priority", "Приоритет", optionList(levels)) +
        "</div>" +
        select(
          "status",
          "Статус",
          optionList(
            a?.status === "closed"
              ? { investigating: "Возобновить расследование" }
              : phases,
          ),
          'onchange="syncCase(this.form)"',
        ) +
        select("decision", "Класс операции", "") +
        input(
          "comment",
          "Внутренний комментарий",
          "text",
          "required maxlength=500",
        ) +
        '<div id="askClient">' +
        input("question", "Вопрос клиенту", "text", "maxlength=300") +
        "</div>" +
        send(a?.status === "closed" ? "Возобновить" : "Сохранить", "check"),
    ) +
    (history ? "<h3>Хронология</h3>" + history : "")
  );
}
function syncCase(f, preferred) {
  const k = f.elements.status.value;
  const allowed =
    k === "closed"
      ? ["normal", "false", "fraud"]
      : ["fraud", "false"].includes(k)
        ? [k]
        : ["suspicious", "high"];
  const el = f.elements.decision;
  const last = preferred || el.value;
  el.innerHTML = allowed.map((i) => opt(i, classes[i])).join("");
  if (allowed.includes(last)) el.value = last;
  $("#askClient").hidden = k !== "waiting";
  f.elements.question.required = k === "waiting";
}
function initCase(e, f) {
  const a = caseOf(e);
  f.dataset.caseVersion = a?.version || 0;
  f.dataset.version = e.review?.version || 0;
  if (a?.assignee && db.agents.includes(a.assignee))
    f.elements.assignee.value = a.assignee;
  else f.elements.assignee.value = db.login;
  f.elements.priority.value = a?.priority || "medium";
  f.elements.status.value =
    !a || a.status === "closed" || a.status === "open"
      ? "investigating"
      : a.status;
  f.elements.question.value = a?.question || "";
  syncCase(f, e.review?.decision);
}
const fundingNames = {
  pending: "Ожидает",
  approved: "Одобрено",
  rejected: "Отказ",
};
function requests() {
  return db.people
    .flatMap((p) => (p.topups || []).map((a) => ({ ...a, p })))
    .sort(
      (a, b) =>
        Number(b.status === "pending") - Number(a.status === "pending") ||
        b.created.localeCompare(a.created),
    );
}
function fundingDesk() {
  const rows = requests().filter(
    (a) =>
      matches(a.id, a.p.login, a.p.name, a.card) &&
      (!group || group === a.status),
  );
  return panel(
    search({ "": "Все заявки", ...fundingNames }) +
      "<br>" +
      head(
        "Ожидают решения",
        badge(requests().filter((a) => a.status === "pending").length),
      ) +
      (rows
        .map(
          (a) =>
            `<div class="item wrap"><div class="grow"><b>${who(a.p)} · ${esc(a.p.login)}</b><small>${a.id} · ${a.card} · ${date(a.created)}</small>${a.actor ? "<small>" + esc(a.actor) + " · " + date(a.decided) + " · " + esc(a.reason) + "</small>" : ""}</div><b>${money(a.amount)}</b>${a.status === "pending" && db.role !== "security" ? btn("Рассмотреть", "openRequest('" + a.id + "')", "arrow-right", "btn") : badge(fundingNames[a.status], a.status === "rejected" ? "bad" : "")}</div>`,
        )
        .join("") || none("Нет заявок")),
  );
}
function openRequest(id) {
  const a = requests().find((a) => a.id === id);
  if (!a) return;
  modal(
    "Заявка " + id,
    form(
      "topup",
      `<input type="hidden" name="login" value="${esc(a.p.login)}"><input type="hidden" name="ref" value="${id}"><div class="num">${money(a.amount)}</div><p>${who(a.p)} · ${esc(a.p.login)} · ${a.card}</p>` +
        select(
          "status",
          "Решение",
          optionList({
            approved: "Одобрить и зачислить",
            rejected: "Отклонить",
          }),
          "onchange=\"this.form.elements.reason.required=this.value==='rejected'\"",
        ) +
        input(
          "reason",
          "Комментарий клиенту (обязателен при отказе)",
          "text",
          "maxlength=300",
        ) +
        send("Подтвердить", "check"),
    ),
  );
}

function entry(e) {
  let v = e.transaction;
  return `<button class="item" onclick="inspectTx('${txid(e)}')"><span class="ico ${e.approved ? "" : "bad"}">${I(e.approved ? "arrow-up-right" : "shield-alert")}</span><div class="grow"><b class="clip">${who(e.p)}</b>${page === "fraud" ? caseRow(e) : ""}<small>${date(v.timestamp)} · ${esc(txid(e))}</small></div><div class="desk right">${e.review ? badge(classes[classification(e)], classification(e) === "fraud" ? "bad" : "") : isCase(e) ? badge("На проверке", "warn") : ""}<small>${reason(e)}</small></div><div class="right"><strong>${money(v.amount)}</strong><small class="${e.approved ? "good" : "bad"}">${e.approved ? "Одобрено" : "Отказ"} · ${e.fraud_pipeline.total_risk_score}</small></div>${I("chevron-right")}</button>`;
}
function search(options) {
  return `<div class="row"><input id="query" type="search" placeholder="Имя, логин, карта или ID" value="${esc(filterText)}" oninput="filterText=this.value;render()">${
    options
      ? `<select class="tiny" aria-label="Категория" onchange="group=this.value;render()">${Object.entries(
          options,
        )
          .map(
            ([k, v]) =>
              `<option value="${k}" ${group === k ? "selected" : ""}>${v}</option>`,
          )
          .join("")}</select>`
      : ""
  }</div>`;
}
const matches = (...a) =>
  a.join(" ").toLowerCase().includes(filterText.trim().toLowerCase());
function listing() {
  let list = allEvents().filter(
    (e) =>
      (page !== "fraud" || caseMatch(e)) &&
      matches(
        e.p.name,
        e.p.login,
        e.peer_login,
        e.peer_name,
        caseOf(e) ? caseId(caseOf(e)) : "",
        txid(e),
        e.transaction.amount,
        e.transaction.sender_account_id,
        e.transaction.receiver_account_id,
      ) &&
      (!group ||
        [
          classification(e),
          e.approved ? "ok" : "blocked",
          e.reported ? "report" : "",
          isPending(e) ? "pending" : "",
          e.fraud_pipeline.blocked_by,
        ].includes(group)),
  );
  return panel(
    (page === "fraud" ? caseBoard() : "") +
      search({
        "": "Все классы",
        pending: "На проверке",
        report: "Жалоба",
        ok: "Одобрено",
        blocked: "Отклонено",
        ...classes,
        ...reasons,
      }) +
      `<p class="gap">Найдено · ${list.length} ${page === "developer" ? " · Выбери операцию для разбора по паттернам" : ""}</p>` +
      (list.map(entry).join("") || none("Нет совпадений")),
  );
}
function manageCard(p, c) {
  if (db.role === "security" || c.closed) return "";
  const act = c.is_frozen ? "unfreeze" : "freeze";
  return btn(
    c.is_frozen ? "Разморозить" : "Заморозить",
    `cardOp('${key(p.login)}','${cid(c)}','${act}')`,
    c.is_frozen ? "sun" : "snowflake",
    "soft",
  );
}
function cardOp(user, id, op) {
  if (
    confirm(
      (op === "freeze" ? "Заморозить " : "Разморозить ") +
        id +
        " · " +
        decodeURIComponent(user) +
        "?",
    )
  )
    perform(op, { login: decodeURIComponent(user), id });
}
function inspectTx(id) {
  const e = byRef(id);
  if (!e) return;
  activeId = id;
  const p = e.p,
    v = e.transaction,
    c = p.cards[v.sender_account_id] || p.cards[v.receiver_account_id];

  const info = `<div class="between wrap"><div class="num">${money(v.amount)}</div>${badge(e.approved ? "Одобрено" : "Отклонено", e.approved ? "" : "bad")}${badge("Риск · " + e.fraud_pipeline.total_risk_score, "warn")}</div><p>${who(p)} · ${date(v.timestamp)}<br>${esc(v.sender_account_id)} → ${esc(v.receiver_account_id)} ${e.peer_name ? esc(e.peer_name) + " · " + esc(e.peer_login) : ""} · ${esc(v.description)}</p><div class="hint">${reason(e)}${e.reported ? " · Есть жалоба клиента" : ""}<br>${esc(e.device || "Демо")} · IP ${esc(e.source_ip || v.ip_address)}${v.is_night_time ? " · Ночь" : ""}${v.is_new_device ? " · Новое устройство" : ""}</div>`;
  const dev = isBoss()
    ? `<details ${page === "developer" ? "open" : ""}><summary>Разработчик · путь операции</summary>${step("Factory Method", esc(c.account_type) + " · " + cid(c))}${step("BankingFacade", "execute_transfer")}${step("TransactionBuilder", esc(v.ip_address) + " · " + esc(v.geolocation))}${e.fraud_pipeline.blocked_by === "AccountAccessProxy" ? "" : step("AccountAccessProxy", "CUSTOMER") + "<h3>Chain of Responsibility</h3>"}${trace(e, true)}${e.cashback ? step("Cashback · Decorator", money(e.cashback)) : ""}${step("Observer", e.notifications.map((n) => esc(n.channel)).join(" · "))}</details>`
    : "";
  modal(
    id,
    `<div class="stack">${info}${e.topup ? "" : dev}${!isBoss() ? trace(e) : ""}${caseForm(e)}${manageCard(p, c)}</div>`,
  );
  initCase(e, dlg.querySelector("form"));
}
function customers() {
  return panel(
    search() +
      db.people
        .filter((p) => matches(p.login, p.name))
        .map(
          (p) =>
            `<div class="item wrap"><span class="avatar">${esc(p.name[0])}</span><div class="grow">${who(p)}<small>${esc(p.login)} · ${p.events.length} операций</small></div>${badge(p.blocked ? "Заблокирован" : db.online.some((a) => a[0] === p.login) ? "Онлайн" : "Офлайн", p.blocked ? "bad" : "")}${btn("История", `findUser('${key(p.login)}')`, "history")}${db.role === "security" || p.login === "demo" ? "" : btn(p.blocked ? "Вернуть доступ" : "Заблокировать", `blockUser('${key(p.login)}',${!p.blocked})`, p.blocked ? "unlock" : "lock")}</div>`,
        )
        .join(""),
  );
}
function findUser(k) {
  page = "transactions";
  filterText = decodeURIComponent(k);
  group = "";
  location.hash = "transactions";
}
function blockUser(k, blocked) {
  if (
    confirm(
      (blocked ? "Закрыть доступ для " : "Восстановить доступ для ") +
        decodeURIComponent(k) +
        "?",
    )
  )
    perform("suspend", { login: decodeURIComponent(k), blocked });
}
function allCards() {
  return panel(
    search() +
      db.people
        .map((p) =>
          Object.values(p.cards)
            .filter((c) => matches(p.login, p.name, cid(c)))
            .map(
              (c) =>
                `<div class="item wrap"><span class="mini ${color(c)}">${logo}</span><div class="grow">${who(p)}<small>${cid(c)} · ${type(c)}</small></div><strong>${money(c.balance)}</strong>${badge(c.status, c.is_frozen ? "bad" : "")}${manageCard(p, c)}</div>`,
            )
            .join(""),
        )
        .join(""),
  );
}
function logs(alerts) {
  const lines = db.log.filter(
    (l) =>
      (!alerts || l.alert) &&
      matches(
        l.actor,
        l.customer,
        l.kind,
        kind[l.kind],
        l.ref,
        l.detail,
        person(l.customer)?.name,
      ),
  );
  return panel(
    (alerts
      ? head(
          "Сигналы безопасности",
          btn("Прочитано", "perform('seen')", "check-check", "link"),
        ) + "<br>"
      : "") +
      search() +
      (lines
        .map(
          (l) =>
            `<div class="item"><div class="grow">${esc(kind[l.kind] || l.kind)} · ${esc(l.actor)} ${l.customer && l.customer !== l.actor ? " → " + esc(l.customer) : ""}<small>${date(l.stamp)} · ${esc(l.device)} · ${esc(l.ip)} · ${esc(l.detail)}</small></div>${l.alert && l.seq > db.seen ? badge("Новое", "warn") : ""}${l.ref ? btn(esc(l.ref), `inspectTx('${l.ref}')`, "arrow-up-right", "link") : ""}</div>`,
        )
        .join("") || none()),
  );
}
function limits() {
  return panel(
    form(
      "rules",
      "<h2>Лимиты для новых операций</h2><p>Изменения применяются ко всем клиентам. История сохраняет предыдущие решения.</p>" +
        input(
          "limit",
          "Максимальная сумма перевода, USD",
          "number",
          `required min=1 max=1000000 value="${db.rules.limit}"`,
        ) +
        input(
          "night",
          "Порог ночного перевода с нового устройства, USD",
          "number",
          `required min=1 max=1000000 value="${db.rules.night}"`,
        ) +
        "<small>Ночной порог не может быть выше общего. Сигналы устройства и ночи задаются в симуляторе.</small>" +
        send("Применить правила", "check"),
    ),
  );
}
function team() {
  return (
    '<div class="stack">' +
    panel(
      form(
        "role",
        "<h2>Новый сотрудник</h2><p>Администратор управляет доступом и картами. Аналитик разбирает операции. Главный администратор также меняет роли и правила.</p>" +
          input("name", "Логин", "text", "required minlength=3 maxlength=35") +
          pwd(true) +
          select(
            "role",
            "Права",
            optionList({ security: roles.security, admin: roles.admin }),
          ) +
          send("Создать", "plus"),
      ),
    ) +
    panel(
      db.staff
        .map(
          (s) =>
            `<div class="item"><div class="grow">${esc(s.name)}<small>${roles[s.role]}</small></div>${s.role === "super" ? "" : `<select class="tiny" aria-label="Права" onchange="changeRole('${key(s.name)}',this.value)">${["security", "admin", "disabled"].map((r) => `<option value="${r}" ${s.role === r ? "selected" : ""}>${roles[r]}</option>`).join("")}</select>`}</div>`,
        )
        .join(""),
    ) +
    "</div>"
  );
}
function changeRole(k, role) {
  if (confirm("Изменить права сотрудника " + decodeURIComponent(k) + "?"))
    perform("role", { name: decodeURIComponent(k), role });
  else mount();
}
function simulator() {
  me = {
    ...person("demo"),
    rates: { USD: 1, EUR: 0.92, KZT: 500, GBP: 0.78 },
    contacts: { DA: "Daniyar Akhmetov", EL: "Elena Kim" },
  };
  cards = Object.values(me.cards);
  events = me.events;
  return (
    '<div class="hint">Операции выполняются только в профиле demo. ' +
    btn("Выпустить карту", "addCard()", "plus", "link") +
    "</div><br>" +
    transfers()
  );
}
async function reloadDesk(notify = false) {
  const stamp = ++lastFetch,
    prev = db.revision;
  const next = await deskCall("data");
  if (stamp !== lastFetch) return;
  if (db.url !== next.url && dlg.open && dlg.querySelector(".qr")) {
    db = next;
    pair();
  }
  db = next;
  if (
    notify &&
    dlg.open &&
    dlg.querySelector('form[data-op="review"]') &&
    db.log.some(
      (l) => l.seq > prev && l.ref === activeId && l.kind === "ANSWER",
    )
  ) {
    const f = dlg.querySelector("form");
    if (!f.elements.comment.value) inspectTx(activeId);
    else
      f.querySelector(".error").textContent =
        "Поступил ответ клиента. Сохрани текст комментария и открой дело заново.";
  }
  if (notify) {
    const fresh = db.log.filter((l) => l.seq > prev && l.alert);
    if (fresh.length) {
      let l = fresh[0];
      const toast = $("#toast");
      toast.innerHTML = `<button onclick="openSignal('${l.ref}')">${I("shield-alert")}<span>${esc(kind[l.kind])} · ${who(person(l.customer))}<br>${esc(l.detail)} →</span></button>`;
      toast.style.pointerEvents = "auto";
      clearTimeout(timer);
      timer = setTimeout(() => (toast.innerHTML = ""), 5000);
      beep();
    }
  }
  render();
}
function openSignal(ref) {
  $("#toast").innerHTML = "";
  if (ref) inspectTx(ref);
  else location.hash = "alerts";
}
async function perform(op, d = {}, f) {
  try {
    const answer = await deskCall(op, d);
    if (["setup", "login", "logout"].includes(op)) {
      location.href = "/admin";
      return;
    }
    dlg.close();
    await reloadDesk();
    mount();
    if (op === "review") {
      inspectTx(activeId);
      return;
    }
    if (answer.ref) inspectTx(answer.ref);
    else msg("Изменения сохранены");
  } catch (e) {
    if (f && f.isConnected) f.querySelector(".error").textContent = e.message;
    else msg(e.message);
  }
}
document.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = ev.target,
    d = Object.fromEntries(new FormData(f));
  let op = f.dataset.op;
  if (op === "review") {
    d.login = byRef(activeId).p.login;
    d.ref = activeId;
    d.version = +f.dataset.version;
    d.case_version = +f.dataset.caseVersion;
  }
  if (op === "transfer") {
    if (d.src === d.dst) {
      f.querySelector(".error").textContent = err("amount");
      return;
    }
    op = "simulate";
    d.login = "demo";
  }
  if (op === "card") {
    op = "issue";
    d.login = "demo";
  }
  const b = f.querySelector("button.btn");
  b.disabled = true;
  try {
    await perform(op, d, f);
  } finally {
    b.disabled = false;
  }
});
function sound(el) {
  if (speaker) {
    speaker.close();
    speaker = null;
  } else {
    speaker = new AudioContext();
    speaker.resume();
    beep();
  }
  el.innerHTML = I(speaker ? "volume-2" : "volume-x");
  refresh();
}
function beep() {
  if (!speaker) return;
  const o = speaker.createOscillator(),
    g = speaker.createGain();
  o.frequency.value = 740;
  o.connect(g);
  g.connect(speaker.destination);
  g.gain.value = 0.07;
  g.gain.exponentialRampToValueAtTime(0.001, speaker.currentTime + 0.34);
  o.start();
  o.stop(speaker.currentTime + 0.35);
}
function watchStaff() {
  channel = new WebSocket("ws://" + location.host + "/live/staff");
  channel.onmessage = async () => {
    connected = true;
    try {
      await reloadDesk(true);
    } catch (e) {
      msg(e.message);
    }
  };
  channel.onclose = (e) => {
    connected = false;
    if (e.code === 4401) {
      location.href = "/admin";
      return;
    }
    render();
    setTimeout(watchStaff, 1800);
  };
}
window.onhashchange = mount;
initDesk().catch((e) => msg(e.message));
