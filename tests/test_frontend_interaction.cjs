'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

class FakeNode {
  constructor(tag='div') {
    this.tagName=tag;
    this.className='';
    this.attributes={};
    this.children=[];
    this.listeners={};
    this.textContent='';
    this.disabled=false;
    this.dataset={};
    this.hidden=false;
    this.style={setProperty:(key,value)=>{this.style[key]=value}};
    this.classList={toggle:(name, enabled)=>{
      const parts=new Set(this.className.split(' ').filter(Boolean));
      if(enabled) parts.add(name); else parts.delete(name);
      this.className=[...parts].join(' ');
    }};
  }
  attachShadow(){this.shadowRoot = new FakeNode('shadow'); return this.shadowRoot;}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=[...nodes]}
  setAttribute(k,v){this.attributes[k]=String(v)}
  addEventListener(type,listener){this.listeners[type]=listener}
  dispatchEvent(){}
}
class FakeElement extends FakeNode {}
const registry = new Map();
const context = {
  HTMLElement: FakeElement,
  document: {createElement: tag=>new FakeNode(tag)},
  customElements: {get: tag=>registry.get(tag), define: (tag,clazz)=>registry.set(tag,clazz)},
  window: {},
};
const js=fs.readFileSync(path.join(__dirname, '../custom_components/brise_cloud/frontend/brise-c200-card.js'), 'utf8');
vm.runInNewContext(js, context);
const Card=registry.get('brise-c200-card');
function find(n, predicate, found=[]) {
  if (predicate(n)) found.push(n);
  for (const child of n.children || []) find(child,predicate,found);
  return found;
}
const states={}, entities={}, devices={};
for(let i=1;i<=3;i++) {
  const device_id=`device_${i}`;
  const fan=`fan.brise_${i}`;
  devices[device_id]={model:'C200',manufacturer:'BRISE'};
  entities[fan]={device_id, platform:'brise_cloud'};
  states[fan]={state:'on',attributes:{friendly_name:`C200 ${i}`,preset_mode:'Auto'}};
  for (const [key,cls] of [['pm','pm25'],['temp','temperature'],['rh','humidity']]) {
    const id=`sensor.${key}_${i}`;
    entities[id]={device_id, platform:'brise_cloud'};
    states[id]={state:'12', attributes:{device_class:cls}};
  }
}
let resolvers=[];
const calls=[];
let pending=true;
const hass={states,entities,devices, language:'nl-NL',callService:(...args)=>{
  calls.push(args);
  if(!pending)return Promise.resolve();
  return new Promise((resolve,reject)=>{resolvers.push({resolve,reject})});
}};
const card=new Card();
card.setConfig({});
card.hass=hass;
const button=(i,kind)=>find(card.shadowRoot,node=>
  kind==='power'
    ? node.className.includes('power') && node === card._units.get(`fan.brise_${i}`).power
    : node === card._units.get(`fan.brise_${i}`).buttons.get(kind))[0];
function e(){return {stopPropagation(){}}}
(async ()=>{
  assert.equal(card._units.size,3);
  const power=button(1,'power');
  const turbo=button(1,'Turbo');
  const eco=button(1,'Eco');
  const title=card._units.get('fan.brise_1').title;
  const collection=card._collection;
  const initialCollectionChildren = [...collection.children];

  // Simulate pointer down, then several background Home Assistant hass setter
  // calls (sensor polling / unrelated entities), then the resulting click.
  for(let n=0;n<15;n++) {
    states['sensor.pm_1']={state:String(n),attributes:{device_class:'pm25'}};
    card.hass={...hass,states:{...states}};
    assert.equal(button(1,'Turbo'),turbo,'Turbo node must survive hass refreshes');
    assert.equal(button(1,'Eco'),eco,'Eco node must survive hass refreshes');
    assert.equal(button(1,'power'),power,'Power node must survive hass refreshes');
    assert.equal(card._collection,collection,'Collection must remain attached');
    assert.deepEqual(card._collection.children,initialCollectionChildren,'Device nodes must not be replaced');
  }
  assert.equal(card._units.get('fan.brise_1').values.pm25.textContent,'14');
  assert.equal(card._units.get('fan.brise_1').title,title);
  // One click, one service call.
  const action=turbo.listeners.click(e());
  assert.equal(calls.length,1);
  assert.equal(calls[0][0],'fan');
  assert.equal(calls[0][1],'turn_on');
  assert.equal(calls[0][2].preset_mode,'Turbo');
  assert.equal(turbo.disabled,true,'Lock while command is pending');
  assert.equal(power.disabled,true);

  // A second tap while the command is pending must not double-send.
  await eco.listeners.click(e());
  assert.equal(calls.length,1);
  // Another purifier can be controlled independently.
  const second=button(2,'Eco');
  const action2=second.listeners.click(e());
  assert.equal(calls.length,2);
  assert.equal(calls[1][2].entity_id,'fan.brise_2');
  // Repeated hass updates must not destroy the pending controls.
  for(let n=0;n<10;n++) card.hass={...hass, states:{...states}};
  assert.equal(button(1,'Turbo'),turbo);
  assert.equal(button(2,'Eco'),second);
  resolvers.splice(0).forEach(r=>r.resolve());
  await Promise.all([action,action2]);
  assert.equal(turbo.disabled,false);
  assert.equal(power.disabled,false);

  // When backend says device is on, single click on power must turn it off.
  const action3=power.listeners.click(e());
  assert.equal(calls.length,3);
  assert.equal(calls[2][1],'turn_off');
  resolvers.splice(0).forEach(r=>r.resolve());
  await action3;

  // A rejected command should display an error without trapping the buttons.
  const bad=eco.listeners.click(e());
  resolvers.splice(0).forEach(r=>r.reject(new Error('test cloud failure')));
  await bad;
  assert.match(card._units.get('fan.brise_1').error.textContent,/test cloud failure/);
  assert.equal(power.disabled,false);
  assert.equal(eco.disabled,false);

  // State updates show current status without destroying the button.
  states['fan.brise_1']={state:'off',attributes:{friendly_name:'C200 renamed',preset_mode:null}};
  card.hass={...hass,states:{...states}};
  assert.equal(card._units.get('fan.brise_1').subtitle.textContent,'Uit');
  assert.equal(card._units.get('fan.brise_1').title.textContent,'C200 renamed');
  assert.equal(button(1,'power'),power);
  pending=false;
  await turbo.listeners.click(e());
  assert.equal(calls.at(-1)[1],'turn_on');
  assert.equal(calls.at(-1)[2].preset_mode,'Turbo');
  // Regression for v0.10.1: after a Home Assistant restart our assumed fan
  // has no last_command_mode; FanEntity.is_on is None, so HA reports 'unknown'.
  // This must not disable the card or trap the user in a waiting cursor.
  states['fan.brise_1']={state:'unknown',attributes:{friendly_name:'C200 after restart',preset_mode:null}};
  card.hass={...hass,states:{...states}};
  assert.equal(power.disabled,false,'unknown must allow the power button');
  assert.equal(turbo.disabled,false,'unknown must allow preset selection');
  assert.equal(card._units.get('fan.brise_1').subtitle.textContent,'Uit');
  assert.equal(turbo.dataset.busy,'false');
  await turbo.listeners.click(e());
  assert.equal(calls.at(-1)[1],'turn_on');
  assert.equal(calls.at(-1)[2].preset_mode,'Turbo');
  await power.listeners.click(e());
  assert.equal(calls.at(-1)[1],'turn_on','power from unknown should turn on');
  // A genuinely unavailable backend should *not* receive commands.
  states['fan.brise_1']={state:'unavailable',attributes:{friendly_name:'C200 offline'}};
  card.hass={...hass,states:{...states}};
  assert.equal(power.disabled,true,'unavailable disables power');
  assert.equal(eco.disabled,true,'unavailable disables modes');
  assert.equal(power.dataset.busy,'false','offline != pending request');
  const before=calls.length;
  await eco.listeners.click(e());
  assert.equal(calls.length,before,'no command when unavailable');
  console.log('Frontend interaction regression tests: 26 passed');
})().catch(err=>{console.error(err);process.exitCode=1});
