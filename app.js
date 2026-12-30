"use strict";
// Gallery, zoom, 3D view and net explorer. Loads after site.js and before the page's own script.
// A slide is {src, title, view, thumb, technical}. The page's own script calls gallerySetup.
let slides=[],slide=0;
const gallery=$("#gallery"),viewer=$("#viewer"),pane=$(".zoom-pane");
function choose(n){
 slide=(n+slides.length)%slides.length;
 const {title,technical,view:src}=slides[slide],view=$(".hero-view");
 view.src=src;view.alt=title;
 view.classList.toggle("technical",!!technical);
 $("#current-view").textContent=title;
 $(".counter").textContent=String(slide+1).padStart(2,"0")+" / "+String(slides.length).padStart(2,"0");
 const rail=$(".thumbs"),current=rail.children[slide];
 [...rail.children].forEach((b,i)=>b.setAttribute("aria-current",i===slide));
 rail.scrollLeft+=current.getBoundingClientRect().left-rail.getBoundingClientRect().left-(rail.clientWidth-current.offsetWidth)/2;
}
function gallerySetup(list){
 slides=list;
 const thumbs=slides.map(({title,thumb},i)=>`<button title="${title}" data-index="${i}" aria-label="${title}"><img loading="lazy" alt="" src="${thumb}"></button>`);
 $(".thumbs").innerHTML=thumbs.join("");
 $(".thumbs").style.setProperty("--shown",Math.min(7,slides.length));
 $(".grid-gallery").innerHTML=thumbs.map((html,i)=>html.replace('</button>',slides[i].title+'</button>')).join("");
 $(".all-images").title=`See all ${slides.length} views and rendering notes`;
 $(".all-images").onclick=()=>gallery.showModal();
 $(".prev").onclick=()=>choose(slide-1);
 $(".next").onclick=()=>choose(slide+1);
 $$("[data-index]").forEach(b=>b.onclick=()=>{choose(+b.dataset.index);if(gallery.open){gallery.close();showSlide()}});
 $(".open-photo").onclick=$(".full").onclick=()=>showSlide();
 choose(0);
}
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
function showSlide(delta=0){choose(slide+delta);show(slides[slide].src,slides[slide].title,true)}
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
if($("[data-model]"))$("[data-model]").onclick=async()=>{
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
const reader=$("#reader");let reports; // The six-layer study's reports open in this dialog. Other pages have none.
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
 else if(reader&&(a?.dataset.doc||a?.getAttribute("href")?.startsWith("#report/"))){e.preventDefault();read(a.dataset.doc||a.hash.slice(8))}
 else if(e.target.closest(".paper img")){e.preventDefault();show(e.target.src,e.target.alt)}
});

function inspector(planes,nets,{roles,board:first,layerPath}){
 const art=$("#art"),search=$("#net-search"),list=$("#matches");
 const wrap=document.createElement("div");wrap.className="art-wrap";
 art.before(wrap);wrap.append(art);
 let board=first,layer="F.Cu",selected="ANT2",artZoom;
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
  const path=layerPath(board,layer.replace('.','_'));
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
 $$("[data-net]").forEach(a=>a.onclick=()=>{board=first;layer="F.Cu";pick(a.dataset.net)});
 $$("[data-lens]").forEach(b=>b.onclick=()=>artZoom(b.dataset.lens));
 $("#enlarge-layer").onclick=()=>{
  const copy=art.cloneNode(true);copy.removeAttribute('id');copy.removeAttribute('style');
  show($("#layer-link").href,art.getAttribute('aria-label'),false,copy);
 };
 render();
}
