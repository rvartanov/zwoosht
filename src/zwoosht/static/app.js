import { bindLanguageSelect, createI18n } from "./ds/i18n.js";
import { statusChipHtml } from "./ds/icons.js";
import { boot } from "./ds/nav.js";

const $ = (id) => document.getElementById(id);
const HALVES = {
  left: ["shift_up_l", "shift_dn_l", "paddle_l", "powerup_l", "up", "down", "left", "right", "onoff_l"],
  right: ["shift_up_r", "shift_dn_r", "paddle_r", "powerup_r", "y", "z", "a", "b", "onoff_r"],
};
const read = async (path) => {
  const answer = await fetch(path);
  if (!answer.ok) throw new Error(`${path}: ${answer.status}`);
  return answer.json();
};
const [nl, en, options] = await Promise.all(["nl.json", "en.json", "api/options"].map(read));
const i18n = createI18n({ catalogs: { nl, en }, onChange: () => state && draw(true) });
const t = i18n.t;
let state = null;
let tab = null; // the profile on screen; the active one until the person picks another
let pairUntil = 0;
let undoChange = null;
let toastTimer = 0;

function element(tag, attributes = {}, ...children) {
  const made = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (name in made) made[name] = value;
    else made.setAttribute(name, value);
  }
  made.append(...children);
  return made;
}

/** "key f" and "key 5" name themselves; the others are in the catalog. */
function actionName(action) {
  const [kind, name] = action.split(" ");
  if (kind === "key" && name.length === 1) return name.toUpperCase();
  return t(`action.${action.replace(" ", ".")}`);
}

async function send(what, data) {
  try {
    const answer = await fetch(`api/${what}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!answer.ok) throw new Error(String(answer.status));
    show(await answer.json());
    return true;
  } catch {
    toast(t(what === "pair" ? "pair.failed" : "failed"));
    draw(true);
    return false;
  }
}

function toast(text, undo = null) {
  clearTimeout(toastTimer);
  undoChange = undo;
  $("toast-text").textContent = text;
  $("undo").hidden = !undo;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 8000);
}

async function map(profile, buttons) {
  const before = Object.fromEntries(Object.keys(buttons).map((b) => [b, state.buttons[profile][b]]));
  if (await send("buttons", { profile, buttons })) {
    toast(t("saved"), () => send("buttons", { profile, buttons: before }));
  }
}

function statusCard(name, good, reason) {
  const card = element("article", { className: `ds-status-card ds-status-card--${good ? "healthy" : "unknown"}` });
  const head = element("div", { className: "ds-status-card__head" },
    element("h2", { className: "ds-status-card__title", textContent: t(`status.${name}`) }));
  head.insertAdjacentHTML("beforeend", statusChipHtml(good ? "success" : "info", t, t(good ? "status.on" : "status.off")));
  card.append(head, element("p", { className: "ds-status-card__reason", textContent: reason }));
  return card;
}

function drawStatus() {
  const keyboard = state.keyboard;
  const whoosh = !state.mywhoosh ? "off" : state.link_connected ? "link" : "on";
  $("status").replaceChildren(
    statusCard("handlebar", state.handlebar, t(`status.handlebar.${state.handlebar ? "on" : "off"}`)),
    statusCard("mywhoosh", state.mywhoosh, t(`status.mywhoosh.${whoosh}`)),
    statusCard("keyboard", keyboard.in_use,
      t(`status.keyboard.${!keyboard.ready ? "broken" : keyboard.in_use ? "on" : "off"}`)),
  );
}

function drawChoices() {
  $("profile-now").textContent = t("profile.now", { profile: t(`profile.${state.profile}`) });
  $("choices").replaceChildren(...["auto", ...Object.keys(state.buttons)].map((choice) => {
    const radio = element("input", { type: "radio", name: "choice", value: choice, checked: state.choice === choice });
    radio.addEventListener("change", () => send("profile", { choice }));
    return element("label", {}, radio, t(`profile.${choice}`));
  }));
}

function actionSelect(button) {
  const id = `button-${button}`;
  const select = element("select", { id, className: "ds-select" });
  select.append(...["none", "switch"].map((a) => element("option", { value: a, textContent: actionName(a) })));
  for (const [group, actions] of Object.entries(options.actions)) {
    select.append(element("optgroup", { label: t(`group.${group}`) },
      ...actions.map((a) => element("option", { value: a, textContent: actionName(a) }))));
  }
  select.value = state.buttons[tab][button];
  select.addEventListener("change", () => map(tab, { [button]: select.value }));
  return element("div", { className: "zw-button", "data-button": button },
    element("label", { htmlFor: id, textContent: t(`button.${button}`) }), select);
}

function drawButtons() {
  $("tabs").replaceChildren(...Object.keys(state.buttons).map((profile) => {
    const link = element("a", { href: `#${profile}`, textContent: t(`profile.${profile}`) });
    if (profile === tab) link.setAttribute("aria-current", "page");
    link.addEventListener("click", (event) => {
      event.preventDefault();
      tab = profile;
      drawButtons();
      $("tabs").querySelector("[aria-current]").focus();
    });
    return link;
  }));
  $("buttons").replaceChildren(...Object.entries(HALVES).map(([half, buttons]) =>
    element("div", {}, element("h3", { textContent: t(`half.${half}`) }), ...buttons.map(actionSelect))));
  $("reset").textContent = t("reset", { profile: t(`profile.${tab}`) });
  $("reset").disabled = same(state.buttons[tab], options.built_in[tab]);
  drawPressed();
}

function drawPressed() {
  for (const row of document.querySelectorAll("[data-button]")) {
    row.classList.toggle("zw-pressed", state.pressed.includes(row.dataset.button));
  }
}

function drawPairing() {
  const left = Math.max(0, Math.round((pairUntil - Date.now()) / 1000));
  const clock = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
  const text = left ? t("pair.left", { left: clock }) : "";
  if ($("pair-left").textContent !== text) $("pair-left").textContent = text;
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function show(next) {
  const before = state;
  state = next;
  pairUntil = Date.now() + state.keyboard.pairing * 1000;
  tab ??= state.profile;
  draw(false, before);
}

/** Only what changed: a new list would close a menu that is open. */
function draw(all, before = null) {
  const changed = (...keys) => all || !before || keys.some((key) => !same(before[key], state[key]));
  if (all) i18n.apply(document);
  if (changed("handlebar", "mywhoosh", "link_connected", "keyboard")) drawStatus();
  if (changed("choice", "profile")) drawChoices();
  if (changed("buttons")) drawButtons();
  else drawPressed();
  $("link").checked = state.link;
  $("pair").disabled = !state.keyboard.ready;
  drawPairing();
}

boot();
bindLanguageSelect($("language"), i18n);
$("reset").addEventListener("click", () => map(tab, options.built_in[tab]));
$("pair").addEventListener("click", () => send("pair", {}));
$("link").addEventListener("change", (event) => send("link", { on: event.target.checked }));
$("undo").addEventListener("click", () => {
  $("toast").hidden = true;
  undoChange?.();
});
setInterval(drawPairing, 1000);

const events = new EventSource("api/events");
events.onmessage = (event) => {
  $("offline").hidden = true;
  show(JSON.parse(event.data));
};
events.onerror = () => { $("offline").hidden = false; };
