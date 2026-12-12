const $ = (id) => document.getElementById(id);
const fmt = (n, d = 2) =>
  n == null ? "—" : n.toLocaleString("ru", { maximumFractionDigits: d });
const labels = {
  sp: "Уставка, мм",
  disturb: "Возмущение, мм/с",
  level: "Начальный уровень, мм",
  delay: "Задержка расхода, с",
  tau: "Фильтр расхода, с",
  opening: "Начальное открытие, %",
  openTime: "Полное открытие, с",
  closeTime: "Полное закрытие, с",
  backlash: "Люфт, с",
  coast: "Выбег, с",
  pulse: "Импульс, с",
  kp: "Kp, п.п./мм",
  ti: "Ti, с",
  dead: "Полуширина зоны, мм",
};
const channels = {
  FeedFlow: "Расход воды",
  FeedPressIn: "Давление до",
  FeedPressOut: "Давление после",
  SteamFlow: "Расход пара",
  SteamPress: "Давление пара",
  StemPos: "Шток",
};
let defaults,
  profiles,
  sid,
  source = "model",
  records = [],
  running = false,
  epoch = 0,
  fresh = true,
  csv = "",
  candidate,
  previous,
  tuneId = 0;
function notify(text = "") {
  $("notice").textContent = text;
}
function config() {
  const c = {};
  for (const k of Object.keys(defaults)) {
    if ($(k).value === "") throw Error("Заполните поле «" + labels[k] + "»");
    c[k] = Number($(k).value);
  }
  c.enabled = $("mode").selectedIndex !== 2;
  c.manual = $("mode").selectedIndex === 1 ? Number($("manual").value) : null;
  return c;
}
async function api(action, body = {}) {
  const response = await fetch("/" + action, {
    method: "POST",
    headers: { "X-Session": token },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw Error("Ошибка сервера " + response.status);
  const result = await response.json();
  if (result.error) throw Error(result.error);
  return result;
}
function click(id, fn) {
  $(id).onclick = async () => {
    notify();
    try {
      await fn();
    } catch (e) {
      notify(e.message);
    }
  };
}
function trialHint() {
  const step = Number($("disturb").value) || -1.2;
  $("trialHint").textContent =
    "Новый сеанс. Возмущение " +
    fmt(step, 4) +
    " мм/с" +
    (Number($("disturb").value) ? "" : " (при нуле подставится −1,2)") +
    ". График за 600 с появится сразу, затем расчёт остановится.";
}
function trialSummary(rows, step) {
  let peak = 0,
    starts = 0,
    moving = false;
  for (const row of rows) {
    peak = Math.max(peak, Math.abs(row.sp - row.pv));
    if (!moving && (row.up || row.down)) starts++;
    moving = row.up || row.down;
  }
  $("trialResult").textContent =
    "Проба завершена · 600 с · " +
    fmt(step, 4) +
    " мм/с · Пик ошибки " +
    fmt(peak) +
    " мм · Пусков " +
    starts +
    " · Итоговый уровень " +
    fmt(rows.at(-1).pv) +
    " мм";
  $("trialResult").hidden = false;
}
function plot(id, rows, keys, min, max) {
  const canvas = $(id),
    w = canvas.clientWidth,
    h = canvas.clientHeight,
    dpr = devicePixelRatio;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const duration = +$("window").value,
    end = Math.max(duration, rows.at(-1)?.t || 0);
  const x = (t) => 48 + ((t - end + duration) * (w - 68)) / duration;
  const y = (n) => 12 + ((max - n) * (h - 42)) / (max - min);
  ctx.font = "12px system-ui";
  ctx.fillStyle = "#647a90";
  ctx.strokeStyle = "#e4ebf1";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const val = min + ((max - min) * i) / 4,
      t = end - duration + (i * duration) / 4;
    ctx.textAlign = "right";
    ctx.fillText(fmt(val, 1), 40, y(val) + 4);
    ctx.textAlign = "center";
    ctx.fillText(fmt(t, 0) + " с", x(t), h - 7);
    ctx.beginPath();
    ctx.moveTo(48, y(val));
    ctx.lineTo(w - 20, y(val));
    ctx.moveTo(x(t), 12);
    ctx.lineTo(x(t), h - 30);
    ctx.stroke();
  }
  if (!rows.length) return;
  ctx.beginPath();
  ctx.rect(48, 12, w - 68, h - 42);
  ctx.clip();
  if (id === "top" && source === "model") {
    const dead = +$("dead").value;
    ctx.fillStyle = "#dff5ee";
    ctx.beginPath();
    for (const p of rows) ctx.lineTo(x(p.t), y(p.sp + dead));
    for (let i = rows.length - 1; i >= 0; i--)
      ctx.lineTo(x(rows[i].t), y(rows[i].sp - dead));
    ctx.fill();
  }
  keys.forEach((key, i) => {
    ctx.lineWidth = i ? 1.7 : 2.3;
    ctx.strokeStyle = i ? "#195ccd" : "#008876";
    ctx.setLineDash(i ? [6, 4] : []);
    ctx.beginPath();
    for (const p of rows) ctx.lineTo(x(p.t), y(p[key]));
    ctx.stroke();
  });
  if (id === "bottom")
    for (const p of rows)
      if (p.up || p.down) {
        ctx.fillStyle = p.up ? "#008876" : "#ed8243";
        ctx.fillRect(
          x(p.t),
          p.up ? h - 40 : h - 35,
          Math.max(1, ((w - 68) / duration) * 0.1),
          4,
        );
      }
}
function render() {
  const last = records.at(-1),
    time = last?.t || 0;
  const rows = records.filter((r) => r.t >= time - Number($("window").value));
  const metrics = [
    ["Уровень · мм", last?.pv],
    ["Уставка · мм", last?.sp],
    ["Ошибка · мм", last ? last.sp - last.pv : null],
    ["Открытие · %", last?.pos],
    ["Задание CV · %", last?.cv],
  ];
  $("metrics").innerHTML = metrics
    .map(
      ([title, val]) =>
        "<div><small>" + title + "</small><b>" + fmt(val) + "</b></div>",
    )
    .join("");
  $("time").textContent = "Время сеанса · " + fmt(time, 1) + " с";
  $("band").textContent = fmt(+$("dead").value);
  $("band").parentElement.hidden = source !== "model";
  for (const k of ["up", "down"]) $(k).classList.toggle("on", !!last?.[k]);
  let min = -10,
    max = 10;
  for (const r of rows) {
    min = Math.min(min, r.pv, r.sp);
    max = Math.max(max, r.pv, r.sp);
  }
  plot(
    "top",
    rows,
    ["pv", "sp"],
    Math.floor(min / 5) * 5 - 5,
    Math.ceil(max / 5) * 5 + 5,
  );
  plot("bottom", rows, ["pos", "cv"], 0, 100);
  for (const [k, label] of Object.entries(channels))
    $(k).textContent = label + " · " + fmt(last?.[k]);
}
function pause() {
  running = false;
  epoch++;
  $("start").textContent = "▶ Пуск";
}
function reset() {
  pause();
  $("trialResult").hidden = true;
  fresh = true;
  records = [];
  $("analysis").replaceChildren();
  $("log").hidden = true;
  render();
}
async function sample(count) {
  const now = epoch;
  const data = {
    config: source === "model" ? config() : defaults,
    sid,
    source,
    count,
    reset: fresh,
  };
  if (source === "csv" && fresh) data.csv = csv;
  for (const key of ["host", "port", "unit", "address", "device", "baud"])
    data[key] = $(key).value;
  const reply = await api("sample", data);
  if (now !== epoch) return;
  fresh = false;
  if (reply.finished) {
    pause();
    notify("Конец записи");
  }
  if (!reply.rows.length) return;
  records = records.concat(reply.rows).slice(-18001);
  $("log").href = "/records/" + reply.file;
  $("log").hidden = false;
  render();
}
async function run() {
  if (running) {
    pause();
    return;
  }
  $("trialResult").hidden = true;
  running = true;
  $("start").textContent = "Ⅱ Пауза";
  const now = ++epoch;
  while (now === epoch && running) {
    try {
      await sample(2 * Number($("speed").value));
    } catch (e) {
      if (now === epoch) {
        pause();
        notify(e.message);
      }
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
}
function fill(values) {
  for (const k of Object.keys(defaults)) $(k).value = values[k];
}
function showProfiles() {
  $("saved").replaceChildren();
  for (const [name, p] of Object.entries(profiles)) {
    const b = document.createElement("button");
    b.className = "full";
    b.textContent = name;
    b.onclick = () => {
      fill(p.config);
      $("drive").value = p.drive;
      $("vessel").value = p.vessel;
      $("name").value = name;
      $("mode").selectedIndex = 0;
      $("hand").hidden = true;
      reset();
      clearTune();
      previous = null;
      $("rollback").hidden = true;
      trialHint();
      $("calResult").replaceChildren();
      notify("Загружен профиль " + name);
    };
    $("saved").append(b);
  }
}
function clearTune() {
  tuneId++;
  candidate = null;
  $("comparison").replaceChildren();
  for (const k of ["apply", "cancel", "report"]) $(k).hidden = true;
  $("tune").disabled = false;
  $("tune").textContent = "Подобрать коэффициенты";
}
function compare(result) {
  const names = {
    kp: "Kp",
    ti: "Ti, с",
    iae: "Ошибка, мм·с",
    peak: "Пик, мм",
    starts: "Включения",
    final: "Итог, мм",
  };
  $("comparison").innerHTML =
    "<table><tr><th>Показатель</th><th>Сейчас</th><th>Подбор</th></tr>" +
    Object.entries(names)
      .map(
        ([k, n]) =>
          "<tr><td>" +
          n +
          "</td><td>" +
          fmt(result.before[k]) +
          "</td><td>" +
          fmt(result.after[k]) +
          "</td></tr>",
      )
      .join("") +
    "</table>";
  $("report").hidden = false;
  $("apply").hidden = result.before.iae === result.after.iae;
  if ($("apply").hidden)
    notify("Подходящего улучшения нет. Сохранены текущие коэффициенты.");
}
async function init() {
  const data = await api("init");
  defaults = data.defaults;
  profiles = data.profiles;
  sid = data.sid;
  const groups = {
    control: ["sp"],
    pid: ["kp", "ti", "dead", "pulse"],
    process: ["disturb", "level", "delay", "tau"],
    driveFields: ["opening", "backlash", "openTime", "closeTime", "coast"],
  };
  for (const [group, keys] of Object.entries(groups))
    for (const k of keys) {
      const [low, high] = data.limits[k];
      $(group).insertAdjacentHTML(
        "beforeend",
        "<label>" +
          labels[k] +
          '<input type="number" id="' +
          k +
          '" min="' +
          low +
          '" max="' +
          high +
          '" step="any"></label>',
      );
    }
  fill(defaults);
  showProfiles();
  trialHint();
  $("disturb").oninput = trialHint;
  for (const k of Object.keys(channels)) {
    const b = document.createElement("button");
    b.id = k;
    b.onclick = () => {
      $("hint").textContent =
        "В FB_TuneMonitor подайте «" +
        channels[k] +
        "» на " +
        k +
        ", задайте " +
        k +
        "Valid и включите Use" +
        k +
        ". Для отключения снимите Use" +
        k +
        ". Прочерк означает отсутствие данных.";
    };
    $("channels").append(b);
  }
  $("FeedFlow").click();
  $("panel").oninput = () => {
    clearTune();
    $("calResult").replaceChildren();
  };
  $("mode").onchange = () => {
    $("hand").hidden = $("mode").selectedIndex !== 1;
  };
  document.querySelectorAll("[data-sp]").forEach(
    (b) =>
      (b.onclick = () => {
        $("sp").value = b.dataset.sp;
        clearTune();
      }),
  );
  $("window").onchange = render;
  window.onresize = render;
  click("analyse", analyse);
  click("start", run);
  click("reset", () => {
    reset();
    clearTune();
    $("calResult").replaceChildren();
  });
  click("trial", async () => {
    const c = config();
    for (const id of Object.keys(defaults)) {
      if (!$(id).reportValidity()) return;
    }
    if (c.manual !== null && !$("manual").reportValidity()) return;
    reset();
    const trialEpoch = epoch;
    const step = c.disturb || -1.2;
    $("disturb").value = step;
    $("window").value = "600";
    $("trial").disabled = true;
    $("trial").textContent = "Расчёт…";
    try {
      await sample(6000);
      if (epoch === trialEpoch) trialSummary(records, step);
    } finally {
      $("trial").disabled = false;
      $("trial").textContent = "Рассчитать 10 минут";
    }
  });
  click("calibrate", async () => {
    const measured = await api("calibrate", { config: config() });
    $("calResult").innerHTML =
      "<table>" +
      Object.entries(measured)
        .map(
          ([k, v]) =>
            "<tr><td>" + labels[k] + "</td><td>" + fmt(v) + "</td></tr>",
        )
        .join("") +
      "</table>";
  });
  click("tune", async () => {
    pause();
    clearTune();
    const id = tuneId,
      c = config();
    $("tune").disabled = true;
    $("tune").textContent = "Расчёт…";
    $("cancel").hidden = false;
    try {
      const result = await api("tune", { config: c });
      if (id !== tuneId) return;
      candidate = { ...result, config: c, disturb: c.disturb || -1.2 };
      compare(result);
    } finally {
      if (id === tuneId) {
        $("tune").disabled = false;
        $("tune").textContent = "Подобрать коэффициенты";
        $("cancel").hidden = true;
      }
    }
  });
  click("cancel", clearTune);
  click("apply", () => {
    previous = config();
    $("kp").value = candidate.after.kp;
    $("ti").value = candidate.after.ti;
    $("apply").hidden = true;
    $("rollback").hidden = false;
    reset();
    notify("Параметры применены к модели. Запустите новый сеанс.");
  });
  click("rollback", () => {
    $("kp").value = previous.kp;
    $("ti").value = previous.ti;
    $("rollback").hidden = true;
    clearTune();
    reset();
    notify("Исходные коэффициенты восстановлены");
  });
  click("report", () => {
    const a = document.createElement("a");
    a.download = "REG_UR.json";
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(candidate, null, 2)]),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  click("save", async () => {
    const name = $("name").value.trim();
    if (
      Object.hasOwn(profiles, name) &&
      !confirm("Обновить профиль " + name + "?")
    )
      return;
    profiles = await api("save", {
      config: config(),
      drive: $("drive").value,
      vessel: $("vessel").value,
      name,
    });
    showProfiles();
    notify("Профиль сохранён на ПК");
  });
  $("source").onchange = () => {
    const value = $("source").value;
    for (const k of ["csv", "tcp", "rtu"]) $(k).hidden = k !== value;
    $("bus").hidden = ["model", "csv"].includes(value);
  };
  click("connect", () => {
    $("source").value = source;
    $("source").onchange();
    $("connection").showModal();
  });
  click("closeDialog", () => $("connection").close());
  click("change", async () => {
    const value = $("source").value;
    if (value === "csv" && !$("file").files.length) {
      alert("Выберите запись CSV");
      return;
    }
    csv = value === "csv" ? await $("file").files[0].text() : "";
    source = value;
    $("connection").close();
    clearTune();
    reset();
    for (const id of ["panel", "trialBox", "actions"])
      $(id).hidden = source !== "model";
    $("layout").style.gridTemplateColumns =
      source === "model" ? "" : "minmax(0,1fr)";
    $("speed").hidden = ["tcp", "rtu"].includes(source);
    $("status").textContent =
      $("source").selectedOptions[0].text +
      (source === "model" ? "" : " · чтение");
    render();
  });
  $("status").textContent = "● Виртуальный стенд";
  render();
}
init().catch((e) => notify(e.message));

function analyse() {
  pause();
  const rows = records.filter(
    (r) => r.t >= records.at(-1).t - Number($("window").value),
  );
  if (rows.length < 2) throw Error("Для анализа нужна запись");
  const delays = [],
    travel = { 1: [], "-1": [] };
  let last = 0,
    start = null,
    active = 0,
    wait = false,
    starts = 0,
    missed = 0,
    iae = 0;
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i - 1],
      b = rows[i],
      dt = b.t - a.t;
    if (Math.abs(dt - 0.1) > 0.001) {
      missed++;
      last = 0;
      start = null;
      wait = false;
      continue;
    }
    iae += Math.abs(b.sp - b.pv) * dt;
    const dir = a.up - a.down;
    if (!dir) continue;
    if (i > 1 && !rows[i - 2].up && !rows[i - 2].down) starts++;
    if (dir !== last) {
      wait = last !== 0;
      start = a.pos;
      active = 0;
      last = dir;
    }
    active++;
    if (wait && dir * (b.pos - start) > 0.01) {
      delays.push((active - 1) * 0.1);
      wait = false;
    }
    if (
      start !== null &&
      ((dir === 1 && start <= 0.01 && b.pos >= 99.99) ||
        (dir === -1 && start >= 99.99 && b.pos <= 0.01))
    ) {
      travel[dir].push(active * 0.1);
      start = null;
      wait = false;
    }
  }
  const mean = (values) =>
    values.length
      ? fmt(values.reduce((a, b) => a + b, 0) / values.length) +
        " с · " +
        values.length +
        " изм."
      : "нет полных измерений";
  const stats = {
    "Интервал, с": fmt(rows[0].t) + " … " + fmt(rows.at(-1).t),
    "Разрывы шага 100 мс": missed,
    "Ошибка, мм·с": fmt(iae),
    "Наблюдаемые пуски": starts,
    "Открытие 0 → 100 %": mean(travel[1]),
    "Закрытие 100 → 0 %": mean(travel[-1]),
    "До хода после реверса": mean(delays),
  };
  for (const [key, name] of Object.entries(channels)) {
    const values = rows.map((r) => r[key]).filter(Number.isFinite);
    if (values.length)
      stats[name] = fmt(Math.min(...values)) + " … " + fmt(Math.max(...values));
  }
  $("analysis").innerHTML =
    "<table>" +
    Object.entries(stats)
      .map(
        ([name, value]) =>
          "<tr><td>" + name + "</td><td>" + value + "</td></tr>",
      )
      .join("") +
    "</table><p>Время суммируется по активным командам. Порог движения 0,01 п.п. Разрывы исключены. Задержка включает отклик датчика. Для диагностики нужна измеренная позиция.</p>";
}
