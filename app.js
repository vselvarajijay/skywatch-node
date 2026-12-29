"use strict";
const $=selector=>document.querySelector(selector);
const $$=selector=>[...document.querySelectorAll(selector)];
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const icon=id=>`<svg class="ic" aria-hidden="true"><use href="vendor/icons.svg#${id}"/></svg>`;
const base="https://github.com/vselvarajijay/skywatch-node/blob/313abe6c19ce187fc5179da1ec9b3e2a8c2d1ca8/";
const docUrl=id=>base+"docs/rev-e/"+id+".md";
const fetchJSON=async file=>{const r=await fetch(file);if(!r.ok)throw Error(r.status);return r.json()};
const data=Promise.all(["results","nets"].map(f=>fetchJSON("data/"+f+".json")));
$$("[data-i]").forEach(el=>el.outerHTML=icon(el.dataset.i));
$$("[data-doc]").forEach(a=>a.href=docUrl(a.dataset.doc));
const toDoc=(name,title)=>`<a href="${docUrl(name)}" data-doc="${name}">${title}</a>`;
const link=(path,title)=>`<a target="_blank" rel="noopener" href="${path}">${title}</a>`;
const file=(path,title)=>link("files/"+path,title);
const figure=(name,title)=>`<a href="media/${name}" data-figure="${esc(title)}">${title}</a>`;
const fold=(title,body)=>`<details class="fold"><summary>${title}${icon("chevron-down")}</summary><div class="prose">${body}</div></details>`;
const menu=$(".menu"), nav=$("#nav");
function menuOpen(on){if(!on&&!nav.classList.contains("open"))return;nav.classList.toggle("open",on);menu.setAttribute("aria-expanded",String(on));menu.innerHTML=icon(on?"x":"menu")}
menu.onclick=()=>menuOpen(!nav.classList.contains("open"));
document.addEventListener("click",e=>{if(!e.composedPath().includes(menu)&&nav.classList.contains("open")) menuOpen(false)});
function navUpdate(){
 let current="#current";
 for(const a of $$("nav a")) if($(a.hash).getBoundingClientRect().top<=130)current=a.hash;
 if(innerHeight+scrollY>=document.documentElement.scrollHeight-4)current="#files";
 $$("nav a").forEach(a=>a.classList.toggle("current",a.hash===current));
}
addEventListener("scroll",navUpdate,{passive:true});navUpdate();
const slides=[
 ["trial-assembled.jpg","Six-layer trial · Assembled top"],
 ["trial-angle.jpg","Six-layer trial · Angled assembly"],
 ["trial-top.png","Six-layer trial · Top traces"],
 ["trial-bottom.png","Six-layer trial · Underside traces"],
 ["comparison.png","Four vs. six layers · Top view"],
 ["changes.png","Top copper · Changes highlighted"],
 ["control-top.png","Four-layer control · Top traces"],
 ["control-bottom.png","Four-layer control · Underside traces"],
 ["board-assembled.jpg","Rev D · Reference assembly"],
 ["skywatch-angle.png","Rev D · Angled reference"],
 ["skywatch-detail.png","Rev D · RF shield detail"],
 ["skywatch-top.png","Rev D · Top view"],
 ["case-open.jpg","Enclosure concept · Open"],
 ["case-board.jpg","Enclosure concept · Board fit"],
 ["case-antennas.jpg","Enclosure concept · Antenna ports"],
 ["case-front.jpg","Enclosure concept · Exterior"]
];
const gallery=$("#gallery"),viewer=$("#viewer"),pane=$(".zoom-pane");
const thumbs=slides.map(([src,title],i)=>`<button title="${title}" data-index="${i}" aria-label="${title}"><img loading="lazy" alt="" src="media/thumbs/${src}.webp"></button>`);
$(".thumbs").innerHTML=thumbs.join("");
$(".grid-gallery").innerHTML=thumbs.map((html,i)=>html.replace('</button>',slides[i][1]+'</button>')).join("");
let slide=0;
function choose(n){
 slide=(n+slides.length)%slides.length;
 const [src,title]=slides[slide],view=$(".hero-view");
 view.src="media/"+src+(slide<2?".webp":"");view.alt=title;
 view.classList.toggle("technical",slide>=2&&slide<=7);
 $("#current-view").textContent=title;
 $(".all-images").title="See all 16 views and rendering notes";
 $(".counter").textContent=String(slide+1).padStart(2,"0")+" / "+slides.length;
 const rail=$(".thumbs"),current=rail.children[slide];
 [...rail.children].forEach((b,i)=>b.setAttribute("aria-current",i===slide));
 rail.scrollLeft+=current.getBoundingClientRect().left-rail.getBoundingClientRect().left-(rail.clientWidth-current.offsetWidth)/2;
}
choose(0);
$(".all-images").onclick=()=>gallery.showModal();
$(".prev").onclick=()=>choose(slide-1);
$(".next").onclick=()=>choose(slide+1);
$$("[data-index]").forEach(b=>b.onclick=()=>{choose(+b.dataset.index);if(gallery.open){gallery.close();showSlide()}});
$$("dialog").forEach(d=>{
 d.querySelector(".close").onclick=()=>d.close();
 d.addEventListener("click",e=>{if(e.target===d&&!(e.clientX>=d.getBoundingClientRect().left&&e.clientX<=d.getBoundingClientRect().right&&e.clientY>=d.getBoundingClientRect().top&&e.clientY<=d.getBoundingClientRect().bottom))d.close()});
});
function zoomable(host,element,max,capture=false){
 let scale=1,x=0,y=0,pan=null,drag=false;
 function set(amount=1,cx=0,cy=0){
  const k=Math.max(1,Math.min(max,amount));
  x=cx+(x-cx)*k/scale;y=cy+(y-cy)*k/scale;scale=k;
  const W=host.clientWidth*(k-1)/2,H=host.clientHeight*(k-1)/2;
  x=Math.max(-W,Math.min(W,x));y=Math.max(-H,Math.min(H,y));
  element.style.transformOrigin="center";
  element.style.transform=`translate(${x}px,${y}px) scale(${scale})`;
  host.style.touchAction=k>1||capture?"none":"pan-y";
  host.style.cursor=k>1?"grab":"zoom-in";
  host.classList.toggle("zoomed",k>1);
 }
 function near(event,amount){const rect=host.getBoundingClientRect();set(amount,event.clientX-rect.left-rect.width/2,event.clientY-rect.top-rect.height/2)}
 host.onwheel=e=>{if(capture||scale>1||e.ctrlKey){e.preventDefault();near(e,scale*Math.exp(-Math.max(-250,Math.min(250,e.deltaY))*.002))}};
 let points=new Map(),gap=0;
 host.onpointerdown=e=>{if(e.button!==0)return;points.set(e.pointerId,e);host.setPointerCapture(e.pointerId);pan=[e.clientX-x,e.clientY-y];drag=false;gap=0};
 host.onpointermove=e=>{
  if(!points.has(e.pointerId))return;points.set(e.pointerId,e);
  if(points.size===2){let [a,b]=points.values();const next=Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
   if(gap&&next)near({clientX:(a.clientX+b.clientX)/2,clientY:(a.clientY+b.clientY)/2},scale*next/gap);
   gap=next;drag=true;pan=null;return}
  if(!pan)return;
  const dx=e.clientX-pan[0],dy=e.clientY-pan[1];
  if(Math.abs(dx-x)+Math.abs(dy-y)>3)drag=true;
  if(drag){x=dx;y=dy;set(scale)}
 };
 host.onpointerup=host.onpointercancel=e=>{points.delete(e.pointerId);if(pan&&!drag&&e.type==="pointerup")near(e,scale>1?1:2.4);pan=null};
 set();return action=>set(action==="minus"?scale/1.55:action==="plus"?scale*1.55:1);
}
let lens;
function show(src,title,fromGallery=false,svg=null){
 const image=svg||new Image();if(!svg){image.src=src;image.alt=title}
 $("#viewer strong").textContent=title;
 $(".original").href=src;
 $(".back").hidden=$(".forward").hidden=!fromGallery;
 pane.replaceChildren(image);
 if(!viewer.open)viewer.showModal();
 lens=zoomable(pane,image,12,true);
}
function showSlide(delta=0){choose(slide+delta);show("media/"+slides[slide][0],slides[slide][1],true)}
$(".open-photo").onclick=$(".full").onclick=()=>showSlide();
$(".back").onclick=()=>showSlide(-1);$(".forward").onclick=()=>showSlide(1);
$$("[data-zoom]").forEach(b=>b.onclick=()=>lens(b.dataset.zoom));
viewer.onclose=()=>pane.replaceChildren();
document.addEventListener("keydown",e=>{
 if(e.key==="Escape")menuOpen(false);
 const move=e.key==="ArrowLeft"?-1:e.key==="ArrowRight"?1:0;
 if(move&&viewer.open&&!$(".back").hidden)showSlide(move);
 else if(move&&e.target.closest(".showcase"))choose(slide+move);
 if(viewer.open&&["=","+","-","0"].includes(e.key))lens(e.key==="-"?"minus":e.key==="0"?"fit":"plus");
});
const model=$("#model"),note=$("#model-note");
let camera,loadId=0;
$("[data-model]").onclick=async()=>{
 const id=++loadId;
 model.showModal();note.hidden=false;note.textContent="Loading 3D assembly · 28 MB";
 try{
   const m=await import("./vendor/model.js");
   if(id!==loadId)return;
   const scene=await m.mount($("#modelStage"));
   if(id!==loadId){scene.destroy();return}
   camera=scene;note.hidden=true;
 }catch(err){if(id===loadId)note.textContent="3D unavailable in this browser. Try the assembled photos or download the GLB."}
};
model.onclose=()=>{loadId++;camera?.destroy();camera=null;$("#modelStage").replaceChildren()};
$$("[data-camera]").forEach(b=>b.onclick=()=>{if(camera){const op=b.dataset.camera;if(["plus","minus"].includes(op))camera.zoom(op==="plus"?1.35:.74);else camera[op]()}});
const reader=$("#reader");let reports;
async function read(name){
 const label=$("#reader strong");
 $("#doc-link").href=docUrl(name);$(".paper").textContent="Opening report…";
 if(!reader.open)reader.showModal();
 try{
  reports??=await fetchJSON("data/reports.json");if(!reports[name])throw Error();
  $(".paper").innerHTML=reports[name];reader.scrollTop=0;
  label.textContent="Engineering report";
 }catch{ $(".paper").textContent="Open this report on GitHub using the link above." }
}
document.addEventListener("click",e=>{
 const a=e.target.closest("a");
 if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
 if(a?.dataset.figure){e.preventDefault();show(a.href,a.dataset.figure)}
 else if(a?.dataset.doc||a?.getAttribute("href")?.startsWith("#report/")){e.preventDefault();read(a.dataset.doc||a.hash.slice(8))}
 else if(e.target.closest(".paper img")){e.preventDefault();show(e.target.src,e.target.alt)}
});

function inspector(planes,nets){
 const art=$("#art"),search=$("#net-search"),list=$("#matches");
 const wrap=document.createElement("div");wrap.className="art-wrap";
 art.before(wrap);wrap.append(art);
 let board="trial",layer="F.Cu",selected="ANT2",artZoom;
 const roles={control:["Front · RF and signals","Ground","Power and ground","Back · Signals"],trial:["Front · RF and signals","Ground reference","+3V3 and ground","+5V and ground","Ground reference","Back · Signals"]};
 const palette=["#ca424b","#c99127","#b68115","#509669","#8865bf","#3972ac"];
 function render(){
  const all=planes[board],idx=all.findIndex(r=>r.layer===layer);
  const name="L"+(idx+1)+" / "+layer;
  $("#layer-name").textContent=name;
  $("#layer-overline").textContent=selected||"All nets";
  $("#net-count").textContent=nets[board].length+" nets";
  $(".stack").innerHTML=all.map((r,i)=>`<button data-layer="${r.layer}" aria-pressed="${r.layer===layer}"><span class="dot" style="background:${palette[i===all.length-1?5:i]}"></span><span class="mono">L${i+1}</span>${roles[board][i]}<span class="fill">${(+r.poured_percent).toFixed(1)}% pour</span></button>`).join("");
  $$(".revision-toggle button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.board===board));
  const net=nets[board].find(n=>n.net===selected);
  const path=`files/${board}/skywatch_receiver-${layer.replace('.','_')}.svg`;
  $("#layer-link").href=path;
  art.setAttribute('aria-label',name+(net?", highlighting "+net.net:""));
  // KiCad SVG export measures 64.8208 x 104.3178 mm with Edge.Cuts at (0.05,10.045).
  // Map that corner to (.41,.90). Board items are referenced to (100,93) in pcbnew.
  let overlay='';
  if(net){
   const tracks=net.tracks.filter(([ly])=>ly===layer);
   const pads=net.pads.filter(([ly])=>ly===layer);
   const length=segs=>segs.reduce((s,[,x,y,a,b])=>s+Math.hypot(a-x,b-y),0);
   const widths=[...new Set(tracks.map(t=>t[5]))].sort((a,b)=>a-b);
   const line=tracks.map(([,x,y,a,b])=>`M${x},${y}L${a},${b}`).join("");
   const point=(x,y,r,paint)=>`<circle cx="${x}" cy="${y}" r="${r}" stroke="#092238" stroke-width=".115" fill="${paint}"/>`;
   overlay=`<g transform="translate(-99.59 -92.1)" stroke-linecap="round" fill="none"><path d="${line}" stroke="#0a2442" stroke-width=".68"/><path d="${line}" stroke="#03e4f6" stroke-width=".36"/>${net.vias.map(([x,y])=>point(x,y,.29,"#00eccb")).join('')}${pads.map(([,x,y])=>point(x,y,.48,"#ffbd30")).join('')}</g>`;
   const noTracks=net.vias.length||pads.length?"Pads and via centers only":"No routed features here";
   $(".net-detail").innerHTML=`<div class="between"><b>${esc(net.net)}</b><small>${net.category} · ${net.vias.length} vias</small></div>
   <p>${length(net.tracks).toFixed(3)} mm total · ${net.pins.length} connected pins</p>
   <p>${layer} · ${tracks.length?length(tracks).toFixed(3)+' mm at '+widths.join(' / ')+' mm width':noTracks}</p><p class="pins">${net.pins.map(esc).join(" · ")}</p>`;
  }else{
   $(".net-detail").innerHTML=`<b>${layer} · ${roles[board][idx]}</b><p>${(+all[idx].poured_area_mm2).toFixed(1)} mm² of zone fill. Select a net to see lengths, widths, pads and via locations.</p>`;
  }
  const active=net&&(net.tracks.some(t=>t[0]===layer)||net.pads.some(p=>p[0]===layer)||net.vias.length);
  art.innerHTML=`<rect x=".41" y=".9" width="64" height="88" fill="${active?'#233349':'white'}"/><image x=".36" y="-9.145" width="64.8208" height="104.3178" opacity="${active?.43:1}" href="${path}"/>${overlay}`;
  $(".quick").innerHTML=["ANT","ANT2","ANT3","IF2","USB_DP_C","GND"].map(n=>`<button data-quick="${n}" aria-pressed="${selected===n}">${n}</button>`).join("");
  search.value=selected;
  $("#clear-net").hidden=!selected;
  if(!artZoom)artZoom=zoomable(wrap,art,14);
 }
 function pick(name){
  selected=name;list.hidden=true;search.blur();
  const n=nets[board].find(n=>n.net===name);
  if(n&&!n.tracks.some(t=>t[0]===layer)&&!n.pads.some(t=>t[0]===layer))layer=n.tracks[0]?.[0]||n.pads[0]?.[0]||"F.Cu";
  artZoom?.("fit");render();
 }
 function options(){
  const q=search.value.toUpperCase().trim();
  const rows=nets[board].filter(n=>[n.net,...n.pins].some(v=>v.toUpperCase().includes(q))).sort((a,b)=>Number(b.net.toUpperCase()===q)-Number(a.net.toUpperCase()===q));
  list.innerHTML=rows.length?rows.map(n=>`<button data-match="${esc(n.net)}"><b>${esc(n.net)}</b><small>${esc(n.pins.find(p=>q&&p.toUpperCase().includes(q))||n.category)}</small></button>`).join(""):'<p>No matching net or pin</p>';
  list.hidden=false;list.scrollTop=0;
 }
 search.oninput=options;search.onclick=()=>{if(list.hidden)options()};search.onfocus=()=>{search.select();options()};
 search.onkeydown=e=>{
   if(e.key==="Enter"&&list.firstElementChild?.dataset.match){e.preventDefault();pick(list.firstElementChild.dataset.match)}
   if(e.key==="ArrowDown"){e.preventDefault();list.querySelector("button")?.focus()}
 };
 list.onkeydown=e=>{if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();(e.key==="ArrowDown"?e.target.nextElementSibling:e.target.previousElementSibling)?.focus()}};
 list.onclick=e=>{const b=e.target.closest('button');if(b)pick(b.dataset.match)};
 document.addEventListener("keydown",e=>{if(e.key==="Escape"){list.hidden=true;search.value=selected;search.blur()}});
 document.addEventListener("click",e=>{if(!e.target.closest(".explorer .search")){list.hidden=true;search.value=selected}});
 $("#clear-net").onclick=()=>pick("");
 $(".quick").onclick=e=>{if(e.target.dataset.quick)pick(e.target.dataset.quick)};
 $(".stack").onclick=e=>{const b=e.target.closest("[data-layer]");if(b){layer=b.dataset.layer;render()}};
 $$("[data-board]").forEach(b=>b.onclick=()=>{

  board=b.dataset.board;
  if(!planes[board].some(r=>r.layer===layer))layer="In2.Cu";render();
 });
 $$("[data-net]").forEach(a=>a.onclick=()=>{board="trial";layer="F.Cu";pick(a.dataset.net)});
 $$("[data-lens]").forEach(b=>b.onclick=()=>artZoom(b.dataset.lens));
 $("#enlarge-layer").onclick=()=>{
  const copy=art.cloneNode(true);copy.removeAttribute('id');copy.removeAttribute('style');
  show($("#layer-link").href,art.getAttribute('aria-label'),false,copy);
 };
 render();
}
function measurements(rows){
 function view(freq){
  const get=(model,port)=>Number(rows.find(r=>r.model===model&&+r.response_port===port&&+r.frequency_hz===freq*1e6).amplitude_db);
  const db=(num,p=2)=>num.toFixed(p).replace('-','−')+' dB';
  const power=v=>(100*10**(v/10)).toFixed(2)+'%';
  const row=(title,values)=>`<tr><td>${title}</td><td>${values[0]}</td><td>${values[1]}</td></tr>`;
  const versions=['control','trial'];
  $("#em-table").innerHTML=`<div class="table-wrap"><table><thead><tr><th>${freq} MHz</th><th>Control</th><th>Trial</th></tr></thead><tbody>${row("Launch S11",versions.map(n=>db(get(n+"launch",1))))}${row("Reflected power",versions.map(n=>power(get(n+"launch",1))))}${row("Launch S21",versions.map(n=>db(get(n+"launch",2),3)))}${row("Near end S31",versions.map(n=>db(get(n,3))))}${row("Far end S41",versions.map(n=>db(get(n,4))))}</tbody></table></div>`;
  $$(".freq button").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.freq===freq));
 }
 $$(".freq button").forEach(b=>b.onclick=()=>view(+b.dataset.freq));
 view(1090);
}
function plan(checks){
 const stage=$("#stage"),search=$("#query");
 [...new Set(checks.map(r=>r.When))].forEach(x=>stage.add(new Option(x,x)));
 function update(){
   const q=search.value.trim().toLowerCase();
   const rows=checks.filter(r=>(!stage.value||r.When===stage.value)&&Object.values(r).join(" ").toLowerCase().includes(q));
   $("#total").textContent=rows.length+" of "+checks.length;
   $("#tasks").innerHTML=rows.map(r=>{
    const target=r["Result link"];
    let s=`<p><b>Current evidence</b> · ${esc(r.Status)}</p>`;
    for(const field of ["Equipment or evidence","Comparison","Record","Decision rule","Precedent"])s+=`<p><b>${field}</b> · ${esc(r[field])}</p>`;
    s+='<div class="links">'+(target.endsWith(".csv")?file(target,"Supporting CSV"):toDoc(target.slice(0,-3),"Supporting report"))+'</div>';
    return fold(`<span class="mono">${r.ID}</span><span class="task-name">${esc(r.Decision)}</span><small>${esc(r.Status)}</small>`,s);
   }).join("")||'<p>No matching question. Change the phase or search term.</p>';
   $("#expand-all").hidden=!rows.length;$("#expand-all").textContent='Expand all questions';
 }
 search.oninput=stage.onchange=update;
 $("#expand-all").onclick=e=>{
  e.preventDefault();let open=!!$("#tasks details:not([open])");
  $$("#tasks details").forEach(d=>d.open=open);e.target.textContent=open?"Collapse all questions":"Expand all questions";
 };
 update();
}

const decisions=[
 ["Aircraft gain and blocking","The linear estimate puts about 12 dB of gain in front of U24. Establish maximum input and pulse limits before testing. Compare passive, shared gain and preselection options at 978 and 1090 MHz, with strong signals on both inputs.",toDoc("aircraft","J3 overload"),toDoc("rf-model","Gain and leakage"),figure("amplifier-returns.svg","Control amplifier returns")],
 ["Airband sensitivity and oscillator leakage","Measure high-gain sensitivity through the 21.4 MHz IF. The proposed J2 target is 1 µV RMS at 10 dB recovered audio SNR. Check LO leakage at J2 and the seventh harmonic where it crosses the two aircraft bands.",toDoc("voice","Airband review"),toDoc("if-threshold","IF budget"),file("noise-checks.csv","Spur list")],
 ["USB startup, supply noise and switch control","Verify source permission and load shedding before enabling the receivers. Capture U24 voltage, U6 bias and CTRL relative to SW_VDD through startup, brownout and shutdown. The lower modeled rail drop does not prove startup margin.",toDoc("startup-options","Startup options"),toDoc("switch-options","Gain control"),file("copper-check.txt","Rail calculations")],
 ["Remote ID and phone coexistence","In this study U40 streams to the phone while U41 monitors Wi-Fi and BLE. Current firmware does both on U41. Test all 17 diagnostic profiles against independent traffic. Measure lost listening time separately from packet loss. The provisional limit for concurrent sensitivity degradation is 1 dB per receiver.",toDoc("c5-bench","C5 tests"),toDoc("scan-experiment","Timing"),toDoc("reception","Scoring")],
 ["Connector protection, vias and enclosure fit","Check the J3 footprint and ground return with an assembled launch and VNA. Review surge exposure, the J4 cable, U40 edge clearance and 33 inherited drill overlaps, including FL2 and FL3. The archived case blocks J2 and J3.",figure("antenna-protection.svg","Control protection paths"),file("trial/land-check.csv","Via contacts"),figure("module-vias.svg","Module pads")]
];
$("#concerns").innerHTML=decisions.map(([title,body,...links])=>fold(title,'<p>'+body+'</p><div class="links">'+links.join("")+'</div>')).join("");
const contents=[
 ["Design, schematic and validation",toDoc("six-layer/README","Six-phase review"),toDoc("engineering-review","Engineering brief"),toDoc("README","Operating requirements"),toDoc("plan","Plan and bring-up"),toDoc("performance","Performance goals"),file("schematic.svg","Schematic SVG"),file("parts-list.csv","BOM"),file("pin-nets.csv","Pin map"),file("proof.json","Netlist comparison"),file("rev-e-tests.csv","Review worksheet"),file("acceptance.csv","Acceptance tests"),file("module-vias.csv","Module via data"),link(base+"hardware/README.md","Cable notes ↗")],
 ...["trial","control"].map(name=>[name==="trial"?"Six-layer trial · copper and checks":"Four-layer control · copper and checks",...["F","In1","In2",...(name==="trial"?["In3","In4"]:[]),"B"].map(ly=>file(name+"/skywatch_receiver-"+ly+"_Cu.svg",ly+".Cu")),file(name+"/drc.json","DRC and parity"),file(name+"/erc.json","ERC"),...["summary","references","planes","feeds","edges","keepouts","land-check","lands","transitions-all","transitions-reference","parallel","proximity"].map(k=>file(name+"/"+k+".csv",k.replaceAll('-',' ')))]),
 ["RF, IF and isolation studies",toDoc("aircraft","Aircraft path"),toDoc("rf-model","RF model"),toDoc("em-trial","openEMS"),toDoc("voice","Airband"),toDoc("if-threshold","IF sensitivity"),toDoc("trace-field","Impedance"),toDoc("isolation-review","Ground returns"),file("field.txt","Solver output"),file("field-geometry.txt","Field samples"),file("em-responses.csv","EM responses"),file("noise-checks.csv","Noise checks")],
 ["Power, firmware and bench tests",toDoc("power","Supply budget"),toDoc("startup-options","Startup"),toDoc("usb-attach","USB-C"),toDoc("switch","Switch sequencing"),toDoc("switch-options","Switch options"),toDoc("remote-id","Remote ID"),toDoc("c5-bench","C5 bench"),toDoc("scan-experiment","Channel dwell"),toDoc("reception","Reception scoring"),file("timing.txt","Timing output"),file("copper-check.txt","Copper checks")],
 ["Drawings and earlier layout studies",figure("changes.svg","Change map"),figure("isolation-comparison.svg","Ground comparison"),figure("rf-floorplan.svg","Control RF paths"),figure("proposal.svg","Proposed zones"),figure("module-vias.svg","Module vias"),figure("antenna-protection.svg","Protection paths"),figure("amplifier-returns.svg","Amplifier returns"),figure("return-paths.svg","Return paths"),figure("edge-returns.svg","Edge vias"),figure("rail-options.svg","Rail options"),figure("routing-details.svg","Earlier routing"),figure("sma-plan.svg","SMA study"),figure("earlier-feedback.svg","Early feedback"),toDoc("returns","Control returns"),toDoc("edge-stitching","Edge study"),toDoc("rail-study","Rail study")]
];
$("#library").innerHTML=contents.map(([title,...items])=>fold(title,'<div class="library-links">'+items.join("")+'</div>')).join("");
data.then(([results,nets])=>{inspector(results.planes,nets);measurements(results.em);plan(results.checks)}).catch(err=>{
 console.error(err);$(".net-detail").textContent="Unable to load the data. Reload the page or open the downloadable reports below.";
});
