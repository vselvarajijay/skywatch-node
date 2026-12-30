"use strict";
const $=selector=>document.querySelector(selector);
const $$=selector=>[...document.querySelectorAll(selector)];
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const icon=id=>`<svg class="ic" aria-hidden="true"><use href="vendor/icons.svg#${id}"/></svg>`;
const base="https://github.com/vselvarajijay/skywatch-node/blob/313abe6c19ce187fc5179da1ec9b3e2a8c2d1ca8/";
// The study is pinned to the commit it was made from, where its folder was still called docs/rev-e.
const docUrl=id=>base+"docs/rev-e/"+id+".md";
const fetchJSON=async file=>{const r=await fetch(file);if(!r.ok)throw Error(r.status);return r.json()};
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
 const here=$$("nav a,.subnav a").filter(a=>a.hash&&a.pathname===location.pathname&&$(a.hash));
 if(!here.length)return;
 let current=here[0];
 for(const a of here) if($(a.hash).getBoundingClientRect().top<=130)current=a;
 if(innerHeight+scrollY>=document.documentElement.scrollHeight-4)current=here.at(-1);
 here.forEach(a=>a.classList.toggle("current",a===current));
}
addEventListener("scroll",navUpdate,{passive:true});navUpdate();
