/**
 * BRISE C200 Lovelace card.
 * Bundled with the BRISE Cloud backend; no button-card/HACS frontend dependency.
 *
 * type: custom:brise-c200-card                    # all linked C200 devices
 * type: custom:brise-c200-card
 * entity: fan.my_c200                            # one C200 device
 *
 * The sensor entity IDs are discovered through the Home Assistant entity and
 * device registries, so renaming entities does not break the card.
 */
(() => {
  const TAG = 'brise-c200-card';
  if (customElements.get(TAG)) return;

  const MODES = [
    { name: 'Auto', icon: 'mdi:autorenew', color: '#269ff0' },
    { name: 'Eco', icon: 'mdi:leaf', color: '#53bc5e' },
    { name: 'Turbo', icon: 'mdi:weather-windy', color: '#ff9b0f' },
    { name: 'BRISE', icon: 'mdi:creation', color: '#05bfdc' },
  ];

  const css = `
    :host { display:block; container-type:inline-size; }
    .units { display:flex; flex-direction:column; gap:14px; }
    .unit { min-width:0; }
    ha-card { border-radius:16px; overflow:hidden; }
    .header { padding:13px; display:grid; gap:10px;
              grid-template-columns:54px minmax(0,1fr) auto; align-items:center; }
    .power { border:none; width:52px; height:52px; border-radius:50%; cursor:pointer;
             background:rgba(30,153,229,.17); display:grid;place-items:center; }
    .power ha-icon { --mdc-icon-size:31px; color:#31aeec; }
    .power.off {background:var(--secondary-background-color)}
    .power.off ha-icon {color:var(--secondary-text-color)}
    .details { display:flex; flex-direction:column; min-width:0; gap:5px; }
    .title { border:none;background:none; color:var(--primary-text-color);
             font:500 16px var(--paper-font-body1_-_font-family,inherit);
             cursor:pointer;text-align:left; padding:0; overflow:hidden;
             text-overflow:ellipsis;white-space:nowrap; }
    .subtitle {font-size:13px;color:var(--secondary-text-color);}
    .measurements { display:flex;align-items:center;gap:13px;justify-content:end; }
    .measurement { display:flex;flex-direction:column;align-items:center;gap:3px;min-width:39px;
                   font-size:12px;white-space:nowrap; }
    .measurement ha-icon {--mdc-icon-size:19px;}
    .measurement strong {font-size:13px;color:var(--primary-text-color);font-weight:600;}
    .measurement small {font-size:10px;color:var(--secondary-text-color);}
    .actions {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:10px;}
    .mode {border:1px solid var(--divider-color);border-radius:16px;
           background:var(--ha-card-background,var(--card-background-color,#1c1c1c));
           min-width:0;padding:12px 2px 9px;display:flex;flex-direction:column;
           align-items:center;gap:7px; cursor:pointer;color:var(--primary-text-color);
           font:inherit; font-size:15px; }
    .mode ha-icon {--mdc-icon-size:36px;color:var(--mode-color);pointer-events:none;}
    .mode[aria-pressed='true'] {border-color:var(--mode-color);box-shadow:inset 0 0 0 1px var(--mode-color);
                                 background:color-mix(in srgb,var(--mode-color) 10%, var(--ha-card-background,var(--card-background-color,#1c1c1c)));}
    .mode:disabled, .power:disabled {opacity:.5;cursor:not-allowed;}
    .mode[data-busy='true'], .power[data-busy='true'] {cursor:progress;}
    button:focus-visible {outline:2px solid var(--primary-color);outline-offset:2px;}
    .notice {padding:12px;color:var(--secondary-text-color);background:var(--card-background-color);
             border-radius:12px;}
    .error {font-size:12px;color:var(--error-color,#eb5757);padding:8px 4px 0;}
    @container (max-width:500px) {
       .header {grid-template-columns:45px minmax(0,1fr) auto;gap:7px;padding:10px;}
       .power {height:42px;width:42px;}.power ha-icon {--mdc-icon-size:26px;}
       .measurements {gap:8px;}.measurement{min-width:30px;}.measurement strong{font-size:12px;}
       .measurement small{font-size:9px;}.measurement ha-icon{--mdc-icon-size:17px;}
       .title{font-size:14px;}.subtitle{font-size:12px;}
       .actions{gap:7px;margin-top:8px;}.mode{font-size:13px;border-radius:12px;}
       .mode ha-icon{--mdc-icon-size:29px;}
    }
    @container (max-width:390px) {
      .header {grid-template-columns:40px minmax(0,1fr);}
      .measurements {grid-column:1/-1;justify-content:space-around;}
    }
  `;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function icon(name) {
    const node = document.createElement('ha-icon');
    node.setAttribute('icon', name);
    return node;
  }

  function deviceFor(hass, id) {
    return hass.devices?.[hass.entities?.[id]?.device_id];
  }

  function isBriseFan(hass, id) {
    if (!id.startsWith('fan.')) return false;
    const entry = hass.entities?.[id];
    const device = deviceFor(hass, id);
    return entry?.platform === 'brise_cloud' ||
      (String(device?.manufacturer || '').toLowerCase().includes('brise') &&
        String(device?.model || '').toUpperCase().includes('C200'));
  }

  function classifySensor(state) {
    if (state?.attributes?.brise_measurement === 'voc_level') return 'voc';
    const cls = state?.attributes?.device_class;
    if (cls === 'pm25') return 'pm25';
    if (cls === 'temperature') return 'temperature';
    if (cls === 'humidity') return 'humidity';
    const text = String(state?.attributes?.friendly_name || '').toLowerCase();
    if (text.includes('pm2.5') || text.includes('pm2_5')) return 'pm25';
    if (text.includes('temperatuur') || text.includes('temperature')) return 'temperature';
    if (text.includes('luchtvochtigheid') || text.includes('humidity')) return 'humidity';
    return null;
  }

  function sensorsFor(hass, fanEntityId) {
    const deviceId = hass.entities?.[fanEntityId]?.device_id;
    const result = {};
    if (!deviceId) return result;
    // Registry association prevents mixing sensor values from different C200s.
    for (const [id, reg] of Object.entries(hass.entities || {})) {
      if (!id.startsWith('sensor.') || reg.device_id !== deviceId) continue;
      if (reg.platform && reg.platform !== 'brise_cloud') continue;
      const key = classifySensor(hass.states[id]);
      if (key && !result[key]) result[key] = id;
    }
    return result;
  }

  function reading(hass, entityId, digits = 0) {
    const raw = entityId ? hass.states?.[entityId]?.state : null;
    if (raw == null || raw === 'unknown' || raw === 'unavailable' || raw === '') return '—';
    const value = Number(raw);
    if (!Number.isFinite(value)) return '—';
    return value.toLocaleString(hass.language || 'nl-NL', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  class BriseC200Card extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({mode: 'open'});
      this._config = {};
      this._hass = null;
      this._busy = new Set();
      this._errors = new Map();
      this._units = new Map();
      this._renderedIds = [];
      this._collection = null;
      this._notice = null;
    }

    static getStubConfig() { return {}; }
    static getConfigForm() {
      return {
        schema: [
          {
            name: 'entity',
            selector: { entity: { filter: [{domain:'fan'}] } },
          },
        ],
        computeHelper: (item) => item.name === 'entity'
          ? 'Optioneel: kies één BRISE C200; leeg betekent alle C200-apparaten.' : undefined,
      };
    }

    setConfig(config) {
      if (config.entity && (typeof config.entity !== 'string' || !config.entity.startsWith('fan.'))) {
        throw new Error('entity moet een fan.* entiteits-ID zijn');
      }
      this._config = {...config};
      this.render();
    }

    set hass(value) {
      this._hass = value;
      this.render();
    }
    get hass() { return this._hass; }
    getCardSize() { return Math.max(3, this._fanIds().length * 3); }

    _fanIds() {
      const hass = this._hass;
      if (!hass) return [];
      if (this._config.entity) return [this._config.entity];
      return Object.keys(hass.entities || {})
        .filter(id => isBriseFan(hass, id) && hass.states?.[id])
        .sort((a,b) => {
          const n = id => String(hass.states[id]?.attributes?.friendly_name || id);
          return n(a).localeCompare(n(b));
        });
    }

    _moreInfo(entityId) {
      this.dispatchEvent(new CustomEvent('hass-more-info', {
        bubbles:true, composed:true, detail:{entityId},
      }));
    }

    async _act(entityId, mode) {
      // Do not issue two overlapping requests for the same C200. Other units
      // remain independently controllable while this command completes.
      if (this._busy.has(entityId) || !this._hass) return;
      const state = this._hass.states?.[entityId]?.state;
      // Fan state is 'unknown' after a restart because the C200 does not
      // report its real operating mode. This MUST NOT block commands.
      // A successful command establishes the assumed state.
      if (state == null || state === 'unavailable') return;
      this._busy.add(entityId);
      this._errors.delete(entityId);
      this.render();
      try {
        if (mode === 'toggle') {
          const isOn = this._hass.states?.[entityId]?.state === 'on';
          await this._hass.callService('fan', isOn ? 'turn_off' : 'turn_on', {entity_id:entityId});
        } else {
          // fan.turn_on with a preset powers on when currently off.
          await this._hass.callService('fan', 'turn_on', {
            entity_id: entityId, preset_mode: mode,
          });
        }
      } catch (error) {
        this._errors.set(entityId, String(error?.message || error));
      } finally {
        this._busy.delete(entityId);
        this.render();
      }
    }

    _initShell() {
      // The crucial fix: attach the style/collection once. Home Assistant can
      // assign a new `hass` object many times per second. Replacing the button
      // nodes during pointerdown/pointerup cancels mobile taps and mouse clicks.
      if (this._collection) return;
      const style = el('style');
      style.textContent = css;
      this._notice = el('div', 'notice',
        'Geen BRISE C200-apparaten gevonden. Controleer of de integratie geladen is.');
      this._notice.hidden = true;
      this._collection = el('div', 'units');
      this.shadowRoot.append(style, this._notice, this._collection);
    }

    _createUnit(entityId) {
      // Create each button and its click handler exactly once. No backend
      // identifiers, user names or sensor entity IDs are embedded in the UI.
      const unit = el('div', 'unit');
      const card = el('ha-card');
      const header = el('div', 'header');
      const power = el('button', 'power');
      power.type = 'button';
      power.title = 'AirCleaner aan/uit';
      power.append(icon('mdi:air-purifier'));
      power.addEventListener('click', (event) => {
        event?.stopPropagation?.();
        return this._act(entityId, 'toggle');
      });

      const details = el('div', 'details');
      const title = el('button', 'title');
      title.type = 'button';
      title.title = 'Meer informatie';
      title.addEventListener('click', (event) => {
        event?.stopPropagation?.();
        this._moreInfo(entityId);
      });
      const subtitle = el('div', 'subtitle');
      details.append(title, subtitle);

      const measures = el('div', 'measurements');
      const values = {};
      for (const [key, iconName, color, label] of [
        ['pm25', 'mdi:blur', '#36B6F6', 'PM2.5'],
        ['temperature', 'mdi:thermometer', '#FFA726', 'Temp'],
        ['humidity', 'mdi:water-percent', '#55BEFF', 'Vocht'],
        ['voc', 'mdi:flask-outline', '#B793F6', 'VOC'],
      ]) {
        const item = el('div', 'measurement');
        const pictogram = icon(iconName);
        pictogram.style.color = color;
        const value = el('strong', '', '—');
        item.append(pictogram, value, el('small', '', label));
        values[key] = value;
        measures.append(item);
      }
      header.append(power, details, measures);
      card.append(header);
      unit.append(card);

      const actions = el('div', 'actions');
      const buttons = new Map();
      for (const config of MODES) {
        const button = el('button', 'mode');
        button.type = 'button';
        button.style.setProperty('--mode-color', config.color);
        button.append(icon(config.icon), el('span', '', config.name));
        button.addEventListener('click', (event) => {
          event?.stopPropagation?.();
          return this._act(entityId, config.name);
        });
        buttons.set(config.name, button);
        actions.append(button);
      }
      unit.append(actions);
      const error = el('div', 'error');
      error.hidden = true;
      unit.append(error);
      const refs = {unit, power, title, subtitle, values, buttons, error};
      this._units.set(entityId, refs);
      return refs;
    }

    _updateUnit(hass, entityId) {
      const refs = this._units.get(entityId);
      if (!refs) return;
      const state = hass.states?.[entityId];
      // Unlike 'unavailable', 'unknown' means the last commanded mode is not
      // yet known. Turning on / selecting a preset must still be possible.
      const valid = Boolean(state && state.state !== 'unavailable');
      refs.unit.hidden = !state;
      if (!state) return;
      const isOn = state.state === 'on';
      const unavailable = !valid;
      const busy = this._busy.has(entityId);
      const mode = state.attributes?.preset_mode;
      const name = state.attributes?.friendly_name || deviceFor(hass, entityId)?.name_by_user ||
        deviceFor(hass, entityId)?.name || 'BRISE C200 AirCleaner';
      refs.power.classList.toggle('off', !isOn);
      refs.power.disabled = busy || unavailable;
      refs.power.dataset.busy = String(busy);
      refs.power.setAttribute('aria-label',
        `Schakel ${name} ${isOn ? 'uit' : 'in'}`);
      refs.power.title = state.state === 'unknown'
        ? 'Stand niet uitgelezen; ga voorlopig uit van Uit'
        : 'AirCleaner aan/uit';
      refs.title.textContent = this._config.name && this._config.entity ? this._config.name : name;
      // Backend v0.10.3 explicitly assumes OFF after restart. Also show
      // OFF as a safe UI fallback with old cached 'unknown' fan states.
      // This is an *assumption*, not evidence of actual motor power.
      const stateText = unavailable ? 'Niet beschikbaar' : isOn ? 'Aan' : 'Uit';
      refs.subtitle.textContent = isOn && mode ? `${stateText} · ${mode}` : stateText;
      const sensors = sensorsFor(hass, entityId);
      refs.values.pm25.textContent = reading(hass, sensors.pm25);
      const temp = reading(hass, sensors.temperature, 1);
      refs.values.temperature.textContent = temp === '—' ? '—' : `${temp}°`;
      const hum = reading(hass, sensors.humidity);
      refs.values.humidity.textContent = hum === '—' ? '—' : `${hum}%`;
      refs.values.voc.textContent = reading(hass, sensors.voc);
      for (const config of MODES) {
        const button = refs.buttons.get(config.name);
        button.disabled = busy || unavailable;
        button.dataset.busy = String(busy);
        button.setAttribute('aria-pressed', String(isOn && mode === config.name));
        button.setAttribute('aria-label', `Zet ${name} op ${config.name}`);
      }
      const error = this._errors.get(entityId);
      refs.error.hidden = !error;
      refs.error.textContent = error ? `BRISE: ${error}` : '';
    }

    render() {
      if (!this.shadowRoot) return;
      this._initShell();
      const hass = this._hass;
      if (!hass) return;
      const ids = this._fanIds();

      // Only reconcile DOM when the actual set/order of devices changes.
      // On normal state/sensor updates never detach or replace buttons.
      if (ids.length !== this._renderedIds.length ||
          ids.some((id, index) => id !== this._renderedIds[index])) {
        const keep = new Set(ids);
        for (const id of this._units.keys()) {
          if (!keep.has(id)) this._units.delete(id);
        }
        const nodes = ids.map(id => (this._units.get(id) || this._createUnit(id)).unit);
        this._collection.replaceChildren(...nodes);
        this._renderedIds = [...ids];
      }
      this._notice.hidden = ids.length !== 0;
      for (const id of ids) this._updateUnit(hass, id);
    }
  }

  customElements.define(TAG, BriseC200Card);
  window.customCards = window.customCards || [];
  if (!window.customCards.some(item => item.type === TAG)) {
    window.customCards.push({
      type: TAG,
      name: 'BRISE C200',
      description: 'BRISE C200 bediening en metingen (alle apparaten of één gekozen C200)',
      preview: false,
      documentationURL: 'https://github.com/FLeXO21/ha-brise-cloud',
      getEntitySuggestion: (hass, entityId) => isBriseFan(hass, entityId)
        ? {config: {type:'custom:brise-c200-card', entity:entityId}}
        : null,
    });
  }
})();
