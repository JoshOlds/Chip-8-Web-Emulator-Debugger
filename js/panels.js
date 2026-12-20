// js/panels.js — debugger panel registry: open/close state, layout order,
// DOM sections, and refresh fan-out. The state logic is unit-testable
// (web-tests/panels.test.mjs) without a DOM; DOM work happens only when a
// container is provided.

export class PanelRegistry {
  #container;
  #deps;
  #onChange;
  #createElement;
  #panels = new Map(); // id -> { id, title, api, section }
  #layoutOrder = []; // all registered ids, current display order
  #open = new Set(); // open ids

  constructor({ container = null, deps = {}, onChange = null, createElement = null } = {}) {
    this.#container = container;
    this.#deps = deps;
    this.#onChange = onChange;
    this.#createElement = createElement ?? ((tag) => document.createElement(tag));
  }

  /**
   * Register a panel. `create({ rootEl, ...deps })` builds the panel's DOM
   * inside `rootEl` and returns { refresh() }.
   */
  register({ id, title, create }) {
    if (this.#panels.has(id)) {
      throw new Error(`duplicate panel id: ${id}`);
    }
    // DOM sections exist only with a container; logic-only mode (tests) never
    // touches document.
    let section = null;
    let rootEl = null;
    if (this.#container) {
      section = this.#createElement('section');
      section.className = 'panel';
      section.dataset.panel = id;
      const header = this.#createElement('h3');
      header.textContent = title;
      rootEl = this.#createElement('div');
      rootEl.className = 'panel-body';
      section.appendChild(header);
      section.appendChild(rootEl);
      this.#container.appendChild(section);
    }
    const api = create({ rootEl, ...this.#deps });
    this.#panels.set(id, { id, title, api, section });
    this.#layoutOrder.push(id);
    this.render();
    return api;
  }

  open(id) {
    if (!this.#panels.has(id) || this.#open.has(id)) return;
    this.#open.add(id);
    this.#changed();
  }

  close(id) {
    if (!this.#panels.has(id) || !this.#open.has(id)) return;
    this.#open.delete(id);
    this.#changed();
  }

  toggle(id) {
    if (this.#open.has(id)) this.close(id);
    else this.open(id);
  }

  isOpen(id) {
    return this.#open.has(id);
  }

  /** Open panel ids in the current layout order. */
  order() {
    return this.#layoutOrder.filter((id) => this.#open.has(id));
  }

  /** All registered panel ids in the current layout order. */
  allIds() {
    return [...this.#layoutOrder];
  }

  /** Persistable snapshot of the open panels (== order()). */
  snapshot() {
    return this.order();
  }

  /**
   * Open exactly the known ids, in the given order (open panels come first,
   * in saved order; closed panels follow in their current relative order).
   * Unknown ids are ignored.
   */
  restore(panelsOpen) {
    const known = [];
    const seen = new Set();
    for (const id of Array.isArray(panelsOpen) ? panelsOpen : []) {
      if (this.#panels.has(id) && !seen.has(id)) {
        seen.add(id);
        known.push(id);
      }
    }
    const rest = this.#layoutOrder.filter((id) => !seen.has(id));
    this.#layoutOrder = [...known, ...rest];
    this.#open = new Set(known);
    this.#changed();
  }

  /** Refresh every open panel (throttled running refresh / immediate refresh). */
  refreshAll() {
    for (const id of this.order()) {
      this.#panels.get(id).api.refresh();
    }
  }

  /** Sync DOM sections with the current layout order and open state. */
  render() {
    if (!this.#container) return;
    for (const id of this.#layoutOrder) {
      const panel = this.#panels.get(id);
      panel.section.hidden = !this.#open.has(id);
      this.#container.appendChild(panel.section); // re-append moves the node
    }
  }

  #changed() {
    this.render();
    if (this.#onChange) this.#onChange(this.snapshot());
  }
}
