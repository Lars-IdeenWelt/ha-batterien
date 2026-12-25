// Batterie-Karte: Liste aller Geräte mit Batterie, dahinter Anzahl und Typ.
// Die Daten kommen aus der Integration „Batterien“.

const STYLE = `
  ha-card { padding: 16px 16px 8px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 44px; }
  .title { font-size: 20px; font-weight: 500; color: var(--primary-text-color); }
  button { font: inherit; cursor: pointer; border: 0; background: none; color: var(--primary-text-color); }
  .action { min-height: 44px; padding: 0 8px; font-weight: 500; color: var(--primary-color); }
  .action[disabled] { opacity: 0.5; }
  .row { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 48px; box-sizing: border-box;
    padding: 8px 4px; font-size: 16px; text-align: left; color: var(--primary-text-color);
    border-top: 1px solid var(--divider-color, rgba(127, 140, 155, 0.3)); cursor: pointer; }
  button:focus-visible, input:focus-visible { outline: 2px solid var(--primary-color); }
  .name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .battery { flex: none; max-width: 50%; text-align: right; font-weight: 500; }
  .missing, .note { font-weight: 400; color: var(--secondary-text-color); }
  .note { padding: 8px 4px 12px; }
  .error { padding: 8px 4px; color: var(--error-color, #db4437); }
  input { flex: none; width: 22px; height: 22px; margin: 0; accent-color: var(--primary-color); }
`;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

class BatterieKarte extends HTMLElement {
  setConfig(config) {
    this._config = { title: "Batterien", ...config };
    this._signature = undefined;
    if (this._hass) this._update();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._config) this._update();
  }

  getCardSize() {
    return 1 + (this._batteries?.filter((b) => !b.hidden).length || 1);
  }

  static getStubConfig() {
    return { title: "Batterien" };
  }

  _update() {
    const { states, entities = {} } = this._hass;
    const id = Object.keys(entities).find((e) =>
      entities[e].platform === "batterien" && Array.isArray(states[e]?.attributes.batteries));
    this._batteries = id ? states[id].attributes.batteries : undefined;
    // Beim Auswählen nicht neu zeichnen, sonst springt die Liste.
    if (this._selected) return;
    const signature = JSON.stringify([this._batteries, this._hass.user?.is_admin]);
    if (signature === this._signature) return;
    this._signature = signature;
    this._render();
  }

  _render(error) {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const all = this._batteries;
    const card = el("ha-card");
    const head = el("div", "head");
    head.append(el("div", "title", this._config.title));
    card.append(head);

    if (!all) {
      card.append(el("div", "note", "Bitte zuerst die Integration „Batterien“ einrichten."));
    } else if (this._selected) {
      const done = this._button("Fertig", () => this._save(done));
      head.append(done);
      const allOn = all.every((b) => this._selected.has(b.key));
      card.append(this._button(allOn ? "Keine auswählen" : "Alle auswählen", () => {
        this._selected = new Set(allOn ? [] : all.map((b) => b.key));
        this._render();
      }));
      for (const battery of all) card.append(this._selectRow(battery));
    } else {
      if (this._hass.user?.is_admin && all.length) {
        head.append(this._button("Auswählen", () => {
          this._selected = new Set(all.filter((b) => !b.hidden).map((b) => b.key));
          this._render();
        }));
      }
      const visible = all.filter((b) => !b.hidden);
      for (const battery of visible) card.append(this._row(battery));
      if (!visible.length) {
        card.append(el("div", "note", all.length ? "Kein Gerät ausgewählt." : "Keine Geräte mit Batterie gefunden."));
      }
    }
    if (error) card.append(el("div", "error", error));
    this.shadowRoot.replaceChildren(el("style", "", STYLE), card);
  }

  _button(text, onClick) {
    const button = el("button", "action", text);
    button.type = "button";
    button.addEventListener("click", onClick);
    return button;
  }

  _content(row, battery) {
    row.append(
      el("span", "name", battery.name),
      battery.type
        ? el("span", "battery", `${battery.quantity}× ${battery.type}`)
        : el("span", "battery missing", "Typ fehlt"),
    );
    return row;
  }

  _row(battery) {
    const row = el("button", "row");
    row.type = "button";
    row.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info", {
      bubbles: true, composed: true, detail: { entityId: battery.entity_id },
    })));
    return this._content(row, battery);
  }

  _selectRow(battery) {
    const row = el("label", "row");
    const box = el("input");
    box.type = "checkbox";
    box.checked = this._selected.has(battery.key);
    box.addEventListener("change", () => {
      if (box.checked) this._selected.add(battery.key);
      else this._selected.delete(battery.key);
    });
    row.append(box);
    return this._content(row, battery);
  }

  async _save(button) {
    button.disabled = true;
    const visible = [...this._selected];
    try {
      await this._hass.callWS({ type: "batterien/select", visible });
    } catch (err) {
      this._render(`Speichern hat nicht geklappt: ${err.message || err}`);
      return;
    }
    // Sofort zeigen, der Sensor meldet sich gleich danach.
    this._batteries = this._batteries?.map((b) => ({ ...b, hidden: !visible.includes(b.key) }));
    this._selected = undefined;
    this._signature = JSON.stringify([this._batteries, this._hass.user?.is_admin]);
    this._render();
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
    description: "Liste aller Geräte mit Batterie, dahinter Anzahl und Typ",
  });
}
