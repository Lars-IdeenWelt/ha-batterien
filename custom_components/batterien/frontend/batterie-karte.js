// Batterie-Karte für Home Assistant
// Zeigt alle Batterien der Integration „Batterien“, sortiert in: Leer, Bis 50 %, Bis 100 %.

const GROUPS = [
  { id: "empty", color: "#ff6b5e" },
  { id: "half", color: "#ffc648" },
  { id: "full", color: "#35b27a" },
  { id: "unknown", color: "#8a95a3" },
];

const STYLE = `
  ha-card { padding: 20px; display: flex; flex-direction: column; gap: 22px; }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .title { font-size: 22px; font-weight: 600; color: var(--primary-text-color); }
  .todo { font-size: 15px; font-weight: 600; color: var(--error-color, #db4437); }
  .group { display: flex; flex-direction: column; gap: 8px; }
  .group-head { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 600; color: var(--primary-text-color); }
  .dot { width: 12px; height: 12px; border-radius: 4px; background: var(--level); }
  .group-head .name { flex: 1; }
  .count { font-weight: 400; color: var(--secondary-text-color); }
  .row { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 52px; box-sizing: border-box;
    padding: 8px 14px; border: 0; border-radius: 14px; font: inherit; text-align: left; cursor: pointer;
    color: var(--primary-text-color); background: rgba(127, 140, 155, 0.13); }
  .empty .row { background: rgba(255, 107, 94, 0.2); }
  .row:focus-visible { outline: 2px solid var(--primary-color); }
  .row .name { flex: 1; min-width: 0; overflow-wrap: anywhere; font-size: 15px; font-weight: 500; }
  .detail { display: block; margin-top: 2px; font-size: 13px; font-weight: 400; color: var(--secondary-text-color); }
  .need { display: flex; flex-direction: column; gap: 4px; padding-top: 16px; font-size: 15px;
    border-top: 1px solid var(--divider-color, rgba(127, 140, 155, 0.3)); color: var(--primary-text-color); }
  .need-title { font-size: 13px; color: var(--secondary-text-color); }
  .battery { display: flex; align-items: center; gap: 3px; flex: none; }
  .body { width: 92px; height: 26px; box-sizing: border-box; padding: 3px; border: 2px solid #7d8895; border-radius: 8px; }
  .cap { width: 4px; height: 10px; border-radius: 0 3px 3px 0; background: #7d8895; }
  .empty .body { border-color: var(--level); }
  .empty .cap { background: var(--level); }
  .fill { height: 100%; border-radius: 3px; background: var(--level); }
  .value { flex: none; min-width: 58px; text-align: right; font-size: 17px; font-weight: 700; }
  .none { color: var(--secondary-text-color); }
`;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

class BatterieKarte extends HTMLElement {
  setConfig(config) {
    const c = { title: "Batterien", exclude: [], ...config };
    if (c.entities && !Array.isArray(c.entities)) throw new Error("entities muss eine Liste sein");
    if (!Array.isArray(c.exclude)) throw new Error("exclude muss eine Liste sein");
    this._config = c;
    this._signature = undefined;
    if (this._hass) this._update();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._config) this._update();
  }

  getCardSize() {
    return 2 + (this._count || 3);
  }

  static getStubConfig() {
    return { title: "Batterien" };
  }

  // Sensor der Integration mit Typ, Anzahl und Grenzen
  _source() {
    const { states, entities = {} } = this._hass;
    const id = Object.keys(entities).find((e) =>
      entities[e].platform === "batterien" && Array.isArray(states[e]?.attributes.batteries));
    return id ? states[id].attributes : undefined;
  }

  _name(id, state) {
    const device = this._hass.devices?.[this._hass.entities?.[id]?.device_id];
    const name = device?.name_by_user || device?.name || state.attributes.friendly_name || id;
    return name.replace(/\s+(batteriestand|batterie|akkustand|battery level|battery)$/i, "");
  }

  _collect() {
    const { states, entities = {} } = this._hass;
    const c = this._config;
    const source = this._source();
    const info = new Map((source?.batteries || []).map((b) => [b.entity_id, b]));
    this._emptyBelow = Number(c.empty_below ?? source?.empty_below ?? 10);
    this._halfBelow = Number(c.half_below ?? source?.half_below ?? 50);
    this._shopping = source?.shopping || {};
    let ids;
    if (source && !c.entities) {
      ids = [...info.keys()].filter((id) => states[id]);
    } else if (c.entities) {
      ids = c.entities.map((e) => (typeof e === "string" ? e : e.entity)).filter((id) => states[id]);
    } else {
      ids = Object.keys(states).filter((id) =>
        /^(sensor|binary_sensor)\./.test(id) &&
        states[id].attributes.device_class === "battery" &&
        !entities[id]?.hidden);
      // Liefert ein Gerät einen Prozentwert, ist sein "schwach"-Sensor überflüssig.
      const withPercent = new Set(ids.filter((id) => id.startsWith("sensor."))
        .map((id) => entities[id]?.device_id).filter(Boolean));
      ids = ids.filter((id) => id.startsWith("sensor.") || !withPercent.has(entities[id]?.device_id));
    }
    return ids.filter((id) => !c.exclude.includes(id)).map((id) => {
      const state = states[id];
      const battery = info.get(id);
      const item = {
        id,
        name: battery?.name || this._name(id, state),
        detail: !source ? "" : battery?.type ? `${battery.quantity}× ${battery.type}` : "Typ fehlt",
        // Akkus lädt man, alles andere wird gewechselt
        charge: Boolean(battery?.rechargeable),
      };
      if (id.startsWith("binary_sensor.") && (state.state === "on" || state.state === "off")) {
        const low = state.state === "on";
        return { ...item, group: low ? "empty" : "full", level: null, sort: low ? 0 : 101, value: low ? "Schwach" : "OK" };
      }
      const raw = state.state.trim() === "" ? NaN : Number(state.state);
      if (!Number.isFinite(raw)) {
        return { ...item, group: "unknown", level: null, sort: 0, value: "–" };
      }
      const level = Math.min(100, Math.max(0, raw));
      const group = level <= this._emptyBelow ? "empty" : level <= this._halfBelow ? "half" : "full";
      return { ...item, group, level, sort: level, value: `${Math.round(level)} %` };
    }).sort((a, b) => a.sort - b.sort || a.name.localeCompare(b.name, "de"));
  }

  _update() {
    const items = this._collect();
    const signature = JSON.stringify([items, this._shopping, this._halfBelow]);
    if (signature === this._signature) return;
    this._signature = signature;
    this._count = items.length;
    this._render(items);
  }

  _render(items) {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const titles = {
      empty: "Leer",
      half: `Bis ${this._halfBelow} %`,
      full: "Bis 100 %",
      unknown: "Kein Wert",
    };
    const card = el("ha-card");
    const head = el("div", "head");
    head.append(el("div", "title", this._config.title));
    const empty = items.filter((i) => i.group === "empty");
    const charge = empty.filter((i) => i.charge).length;
    const todo = [];
    if (empty.length > charge) todo.push(`${empty.length - charge} wechseln`);
    if (charge) todo.push(`${charge} laden`);
    if (todo.length) head.append(el("div", "todo", todo.join(" · ")));
    card.append(head);
    if (!items.length) card.append(el("div", "none", "Keine Batterie-Sensoren gefunden."));

    for (const { id, color } of GROUPS) {
      const rows = items.filter((i) => i.group === id);
      if (!rows.length) continue;
      const group = el("div", `group ${id}`);
      group.style.setProperty("--level", color);
      const groupHead = el("div", "group-head");
      groupHead.append(el("span", "dot"), el("span", "name", titles[id]), el("span", "count", rows.length));
      group.append(groupHead);
      for (const item of rows) {
        const row = el("button", "row");
        row.type = "button";
        const name = el("span", "name", item.name);
        if (item.detail) name.append(el("span", "detail", item.detail));
        row.append(name);
        if (item.level !== null) {
          const battery = el("span", "battery");
          battery.setAttribute("aria-hidden", "true");
          const body = el("span", "body");
          const fill = el("div", "fill");
          fill.style.width = `${item.level}%`;
          body.append(fill);
          battery.append(body, el("span", "cap"));
          row.append(battery);
        }
        row.append(el("span", "value", item.value));
        row.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info", {
          bubbles: true, composed: true, detail: { entityId: item.id },
        })));
        group.append(row);
      }
      card.append(group);
    }
    const need = Object.entries(this._shopping).map(([type, count]) => `${count}× ${type}`);
    if (need.length) {
      const box = el("div", "need");
      box.append(el("span", "need-title", "Du brauchst"), el("span", "", need.join(", ")));
      card.append(box);
    }
    this.shadowRoot.replaceChildren(el("style", "", STYLE), card);
  }
}

// Home Assistant tauscht beim Start die Element-Registry aus. Erst danach anmelden,
// sonst findet das Dashboard die Karte nicht.
function register() {
  if (!window.customElements.get("batterie-karte")) {
    window.customElements.define("batterie-karte", BatterieKarte);
  }
}
if (window.customElements.get("home-assistant")) register();
else window.customElements.whenDefined("home-assistant").then(register);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "batterie-karte")) {
  window.customCards.push({
    type: "batterie-karte",
    name: "Batterie-Karte",
    description: "Alle Batterien, sortiert nach Leer, Bis 50 % und Bis 100 %",
  });
}
