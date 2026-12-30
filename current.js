"use strict";
// The main page. Every number comes from data/current.json, written by tools/build_current.py.
globalThis.SKYWATCH_MODEL="../media/current/assembled.glb";
const shot=(name,title,technical)=>({src:`media/current/${name}`,title,view:`media/current/${name}.webp`,thumb:`media/current/${name}.thumb.webp`,technical});
gallerySetup([
 shot("assembled.jpg","Assembled top"),
 shot("angle.jpg","Assembled, from the USB side"),
 shot("frontend.jpg","Aircraft front end and Remote ID"),
 shot("leds.jpg","Status LEDs"),
 shot("copper-top.png","Top copper, tracks in gold",true),
 shot("copper-bottom.png","Bottom copper, tracks in gold",true)
]);
const num=(v,p=1)=>(Math.sign(v)*Math.round(Math.abs(v)*10**p+1e-6)/10**p).toFixed(p).replace("-","−");
const signed=v=>(v>0?"+":"")+num(v,Math.abs(v)<10?1:0);
const cells=(tag,row)=>row.map(c=>`<${tag}>${c}</${tag}>`).join("");
const grid=(head,rows)=>`<thead><tr>${cells("th",head)}</tr></thead><tbody>${rows.map(r=>`<tr>${cells("td",r)}</tr>`).join("")}</tbody>`;
const STATUS={FAIL:"Fail",UNPROVEN:"Unproven",ASSUMED:"Assumed",PASS:"Pass",INFO:"Info"};
const chip=s=>`<span class="s ${s}">${STATUS[s]||s}</span>`;

function matrix(checks){
 const receivers=[["airband_voice","Voice","118–137 MHz"],["uat_978","UAT","978 MHz"],["adsb_1090","ADS-B","1090 MHz"],["c5_ble","Remote ID","Bluetooth"],["c5_wifi_2g4","Remote ID","Wi-Fi 2.4 GHz"],["c5_wifi_5g","Remote ID","Wi-Fi 5 GHz"]];
 const rows=[
  ["Phone link signal",["blocking"],"phone_link"],
  ["Phone link at its +20 dBm maximum",["max safe input"],"phone_link"],
  ["Phone link noise out of band",["in-band noise"],"phone_link_noise"],
  ["Phone link mixing with a phone 1 m away",["intermodulation"],"phone_link+"],
  ["Voice oscillator",["in-band noise"],"lo"],
  ["Audio bit clock",["in-band noise"],"i2s_bit_clock"],
  ["USB data",["in-band noise"],"usb"],
  ["Buck converter",["in-band noise"],"buck"],
  ["Flash clock, 80 MHz",["in-band noise"],"flash_80mhz"],
  ["ESP32-S3 crystal, 40 MHz",["in-band noise"],"s3_crystal"],
  ["ESP32-C5 crystal, 48 MHz",["in-band noise"],"c5_crystal"],
  ["ADSBee crystal",["in-band noise"],"m1421_crystal"],
  ["Oscillator crystal, 27 MHz",["in-band noise"],"crystal_27mhz"],
  ["Everything on, against 1 dB of lost sensitivity",["desense"],"everything"]];
 // A module or amplifier input belongs to the receiver behind it.
 const inputs={adsb_1090:["adsb_1090","adsb_1090_module","adsb_lna"],uat_978:["uat_978","uat_978_module","adsb_lna"]};
 const pool=checks.filter(c=>c.victim&&c.id.startsWith("coexistence/")&&c.margin!==null);
 const used=new Set();
 const table=rows.map(([name,groups,source])=>[name,receivers.map(([key])=>{
  const found=pool.filter(c=>groups.includes(c.group)&&(inputs[key]||[key]).includes(c.victim)&&(source.endsWith("+")?c.source.startsWith(source):c.source.split("@")[0]===source));
  found.forEach(c=>used.add(c.id));
  return found;
 })]);
 const left=pool.filter(c=>!used.has(c.id));
 if(left.length)console.error("Not shown in the matrix",left.map(c=>c.id));
 const detail=$("#cell");
 let mode="margin",picked="";
 function draw(){
  $("#matrix").innerHTML=`<thead><tr><th>Source</th>${receivers.map(([,a,b])=>`<th>${a}<small>${b}</small></th>`).join("")}</tr></thead><tbody>${table.map(([name,row])=>`<tr><th scope="row">${name}</th>${row.map(found=>{
   const c=[...found].sort((a,b)=>a[mode]-b[mode])[0];
   if(!c)return '<td class="none">·</td>';
   const v=c[mode],state=mode==="margin"?c.status:v<0?"FAIL":"ASSUMED";
   return `<td><button class="s ${state}" data-check="${esc(c.id)}" aria-pressed="${picked===c.id}">${signed(v)}</button></td>`}).join("")}</tr>`).join("")}</tbody>`;
  const c=pool.find(c=>c.id===picked);
  detail.innerHTML=c?`<div class="between"><b>${esc(c.id.replace("coexistence/",""))}</b>${chip(c.status)}</div><p>${esc(c.summary)}</p><p>Margin ${num(c.margin)} dB with conservative inputs, ${num(c.best_margin)} dB with the best plausible ones.</p>`:"";
 }
 $("#matrix").onclick=e=>{const b=e.target.closest("[data-check]");if(b){picked=picked===b.dataset.check?"":b.dataset.check;draw();$(`[data-check="${CSS.escape(b.dataset.check)}"]`)?.focus()}};
 $$("[data-case]").forEach(b=>b.onclick=()=>{mode=b.dataset.case;$$("[data-case]").forEach(x=>x.setAttribute("aria-pressed",x===b));draw()});
 draw();
}

function checklist(checks,counts){
 const status=$("#status"),group=$("#group"),query=$("#query");
 const open=counts.FAIL+counts.UNPROVEN;
 status.add(new Option(`Open · ${open}`,"FAIL UNPROVEN"));
 status.add(new Option(`Everything · ${checks.length}`,""));
 for(const s of Object.keys(STATUS))if(counts[s])status.add(new Option(`${STATUS[s]} · ${counts[s]}`,s));
 [...new Set(checks.map(c=>c.group))].sort().forEach(g=>group.add(new Option(g[0].toUpperCase()+g.slice(1),g)));
 const order=Object.keys(STATUS);
 const sorted=[...checks].sort((a,b)=>order.indexOf(a.status)-order.indexOf(b.status)||(a.margin??1e9)-(b.margin??1e9));
 function update(){
  const q=query.value.trim().toLowerCase(),want=status.value.split(" ").filter(Boolean);
  const rows=sorted.filter(c=>(!want.length||want.includes(c.status))&&(!group.value||c.group===group.value)&&(c.id+" "+c.summary+" "+c.label).toLowerCase().includes(q));
  $("#total").textContent=`${rows.length} of ${checks.length}`;
  $("#checklist").innerHTML=rows.length?grid(["Result","Check","Margin","Basis"],rows.map(c=>[chip(c.status),`<b>${esc(c.summary)}</b><code>${esc(c.id)}</code>`,c.margin===null||c.status==="INFO"?"–":`${num(c.margin,Math.abs(c.margin)<10?2:1)} ${esc(c.unit)}`,esc(c.label[0]+c.label.slice(1).toLowerCase())])):"<tbody><tr><td>No matching check. Change the filters or the search.</td></tr></tbody>";
 }
 query.oninput=status.onchange=group.onchange=update;
 update();
}

function tables(d){
 const head=d.feeds.map(f=>`${f.jack} · ${f.net}`);
 const feed=(name,f)=>[name,...d.feeds.map(f)];
 $("#feeds").innerHTML=grid(["",...head],[
  feed("Length",f=>num(f.length,2)+" mm"),
  feed("Impedance, median",f=>num(f.median_ohm)+" Ω"),
  feed("At its worst point",f=>num(f.worst_ohm)+" Ω"),
  feed("Over fabrication spread",f=>f.corners_ohm.map(v=>num(v)).join("–")+" Ω"),
  feed("Largest gap between ground vias",f=>num(f.via_gap_mm,2)+" mm"),
  feed("S11, worst",f=>{const w=f.s.reduce((a,b)=>b[1]>a[1]?b:a);return `${num(w[1])} dB <small>${w[0]} MHz</small>`}),
  feed("S21, worst",f=>{const w=f.s.reduce((a,b)=>b[2]<a[2]?b:a);return `${num(Math.min(0,w[2]),2)} dB <small>${w[0]} MHz</small>`})]);
 const names={"J4>J3":"J4 to J3","J4>J2":"J4 to J2","J3>J2":"J3 to J2"};
 const mhz=d.coupling["J4>J3"].map(p=>p[0]);
 $("#coupling").innerHTML=grid(["MHz",...mhz],Object.entries(names).map(([k,n])=>[n,...d.coupling[k].map(p=>num(p[1]))]));
 $("#stackup").innerHTML=grid(["Layer","Material","Thickness","Dk","Loss tangent"],d.stackup.map(s=>[s.name,s.kind,num(s.mm,4).replace(/0+$/,"")+" mm",s.dk??"–",s.loss??"–"]));
 const band=hz=>hz<1e6?`${hz/1e3} kHz`:`${hz/1e6} MHz`;
 const titles={airband_voice:"Voice",uat_978:"UAT, 978 MHz",adsb_1090:"ADS-B, 1090 MHz",c5_ble:"Remote ID, Bluetooth",c5_wifi_2g4:"Remote ID, Wi-Fi 2.4 GHz",c5_wifi_5g:"Remote ID, Wi-Fi 5 GHz"};
 $("#receivers").innerHTML=grid(["","Sensitivity","SNR needed","Bandwidth"],Object.entries(titles).map(([k,t])=>{const r=d.receivers[k];return [t,r.sensitivity_dbm?`${num(r.sensitivity_dbm)} dBm`:`${num(r.noise_figure_db)} dB noise figure`,r.snr_db?`${r.snr_db} dB`:"–",band(r.bandwidth_hz)]}));
 const fill=(key,text)=>$$(`[data-fill="${key}"]`).forEach(el=>el.textContent=text);
 fill("vias",d.ground_vias);fill("fitted",`${d.fitted} fitted parts · CSV`);
 fill("audit",`${d.counts.FAIL||0} fail · ${d.counts.UNPROVEN||0} unproven`);
 fill("commit",`Rev D · ${d.tag} · ${d.commit.slice(0,7)}`);
}

// Links from before the study moved to its own page.
const moved={"#overview":"six-layer-study.html","#review":"six-layer-study.html#review","#current":"#board"}[location.hash];
if(moved)location.replace(moved);

fetchJSON("data/current.json").then(d=>{
 d.counts.FAIL??=0;d.counts.UNPROVEN??=0;
 inspector({current:d.planes},{current:d.nets},{board:"current",roles:{current:["Front · RF and signals","Ground","Supplies and ground","Back · Signals and supplies"]},layerPath:(b,l)=>`files/current/skywatch_receiver-${l}.svg`});
 tables(d);matrix(d.checks);checklist(d.checks,d.counts);
}).catch(err=>{
 console.error(err);$(".net-detail").textContent="Unable to load the data. Reload the page, or open the review package below.";
});
