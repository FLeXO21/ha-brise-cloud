'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

class Node {
  constructor(tag='div') {
    this.tagName = tag;
    this.children = [];
    this.textContent = '';
    this.attributes = {};
    this.dataset = {};
    this.listeners = {};
    this.style = { setProperty: (k, v) => { this.style[k] = v; } };
    this.className = '';
    this.classList = {
      toggle: (name, on) => {
        if (on && !this.className.split(' ').includes(name)) this.className += ' ' + name;
      },
    };
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = [...items]; }
  setAttribute(k,v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
  addEventListener(type, cb) { this.listeners[type] = cb; }
  dispatchEvent() { }
  attachShadow() { this.shadowRoot = new Node('shadowroot'); return this.shadowRoot; }
}
class Element extends Node { constructor() { super('custom-element'); } }
const registry = new Map();
const context = {
  HTMLElement:Element,
  document: {createElement: name => new Node(name)},
  customElements: {get:name=>registry.get(name),define:(name,cls)=>registry.set(name,cls)},
  window: {},
  console,
};
const src = fs.readFileSync(path.join(__dirname,'../custom_components/brise_cloud/frontend/brise-c200-card.js'),'utf8');
vm.runInNewContext(src,context);
const Card = registry.get('brise-c200-card');
assert.ok(Card);

const states = {};
const entities = {};
const devices = {};
for (let i = 1; i <= 3; i++) {
  const device = `dev-${i}`;
  devices[device] = {manufacturer: 'BRISE / Aether Services', model:'C200', name:`Unit ${i}`};
  const fan = `fan.own_name_${i}`;
  states[fan] = {state: 'on', attributes:{friendly_name:`Luchtreiniger ${i}`,preset_mode:'Eco'}};
  entities[fan] = {platform:'brise_cloud', device_id:device};
  for (const [suffix, cls, value] of [['dust','pm25',i*2],['heat','temperature',i+20],['wet','humidity',40+i]]) {
    const id = `sensor.renamed_${i}_${suffix}`;
    states[id] = {state:String(value),attributes:{device_class:cls,friendly_name:`Unit ${i} ${suffix}`}};
    entities[id] = {platform:'brise_cloud', device_id:device};
  }
  const rawVoc = `sensor.raw_${i}`;
  states[rawVoc] = {state:'512',attributes:{friendly_name:'VOC ruwe sensorwaarde'}};
  entities[rawVoc] = {platform:'brise_cloud',device_id:device};
  const vocLevel = `sensor.renamed_${i}_gas`;
  states[vocLevel] = {state:String(i - 1),attributes:{brise_measurement:'voc_level',friendly_name:'Eigen naam'}};
  entities[vocLevel] = {platform:'brise_cloud',device_id:device};
}
// Unrelated fan/sensor must not appear in the automatically generated card.
states['fan.ceiling'] = {state:'on',attributes:{friendly_name:'Ceiling'}};
entities['fan.ceiling'] = {platform:'other',device_id:'other'};
const calls = [];
const hass = {states,entities,devices,language:'nl-NL',callService:async (...args) => { calls.push(args); }};
function find(root,fn,out=[]) { if(fn(root))out.push(root); for(const c of root.children||[]) find(c,fn,out); return out; }
function renderCard(config) { const card = new Card();card.setConfig(config);card.hass = hass;return card; }

(async () => {
  const auto = renderCard({});
  assert.equal(find(auto.shadowRoot,n=>n.className === 'unit').length, 3,'auto should create 3 cards');
  const one = renderCard({entity:'fan.own_name_2'});
  assert.equal(find(one.shadowRoot,n=>n.className === 'unit').length,1,'explicit entity limits to one');
  const labels = find(one.shadowRoot, n=>n.tagName==='strong').map(n=>n.textContent);
  assert.deepEqual(labels,['4','22,0°','42%','1'],'sensor lookup stays on the same device');
  assert.equal(auto._units.get('fan.own_name_1').values.voc.textContent, '0');
  states['sensor.renamed_2_gas'].state = 'unavailable';
  one.hass = {...hass};
  assert.equal(one._units.get('fan.own_name_2').values.voc.textContent, '—');
  states['sensor.renamed_2_gas'].state = '3';
  one.hass = {...hass};
  assert.equal(one._units.get('fan.own_name_2').values.voc.textContent, '3');
  const suggested = context.window.customCards[0].getEntitySuggestion(hass,'fan.own_name_2');
  assert.equal(suggested.config.entity,'fan.own_name_2');
  assert.equal(context.window.customCards[0].getEntitySuggestion(hass,'fan.ceiling'),null);
  const turbo = find(one.shadowRoot,n=>n.className==='mode' && n.attributes['aria-label']?.includes('Turbo'))[0];
  assert.ok(turbo,'Turbo button exists');
  await turbo.listeners.click();
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0])),['fan','turn_on',{entity_id:'fan.own_name_2',preset_mode:'Turbo'}]);
  // The power button should turn off when the entity is already on.
  const power = find(one.shadowRoot,n=>n.className.startsWith('power'))[0];
  await power.listeners.click();
  assert.deepEqual(JSON.parse(JSON.stringify(calls[1])),['fan','turn_off',{entity_id:'fan.own_name_2'}]);
  assert.ok(!src.includes('accountId') && !src.includes('password='),'frontend must not contain credentials');
  console.log('Frontend smoke tests: 10 passed');
})();
