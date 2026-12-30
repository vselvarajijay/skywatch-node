"use strict";
// The archived six-layer study: Rev D as it was on December 26, 2026, against a six-layer trial.
const views=[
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
gallerySetup(views.map(([src,title],i)=>({src:"media/"+src,title,view:"media/"+src+(i<2?".webp":""),thumb:`media/thumbs/${src}.webp`,technical:i>=2&&i<=7})));
const roles={control:["Front · RF and signals","Ground","Power and ground","Back · Signals"],trial:["Front · RF and signals","Ground reference","+3V3 and ground","+5V and ground","Ground reference","Back · Signals"]};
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
 ["Design, schematic and validation",toDoc("six-layer/README","Six-phase review"),toDoc("engineering-review","Engineering brief"),toDoc("README","Operating requirements"),toDoc("plan","Plan and bring-up"),toDoc("performance","Performance goals"),file("schematic.svg","Schematic SVG"),file("parts-list.csv","BOM"),file("pin-nets.csv","Pin map"),file("proof.json","Netlist comparison"),file("review-tests.csv","Review worksheet"),file("acceptance.csv","Acceptance tests"),file("module-vias.csv","Module via data"),link(base+"hardware/README.md","Cable notes ↗")],
 ...["trial","control"].map(name=>[name==="trial"?"Six-layer trial · copper and checks":"Four-layer control · copper and checks",...["F","In1","In2",...(name==="trial"?["In3","In4"]:[]),"B"].map(ly=>file(name+"/skywatch_receiver-"+ly+"_Cu.svg",ly+".Cu")),file(name+"/drc.json","DRC and parity"),file(name+"/erc.json","ERC"),...["summary","references","planes","feeds","edges","keepouts","land-check","lands","transitions-all","transitions-reference","parallel","proximity"].map(k=>file(name+"/"+k+".csv",k.replaceAll('-',' ')))]),
 ["RF, IF and isolation studies",toDoc("aircraft","Aircraft path"),toDoc("rf-model","RF model"),toDoc("em-trial","openEMS"),toDoc("voice","Airband"),toDoc("if-threshold","IF sensitivity"),toDoc("trace-field","Impedance"),toDoc("isolation-review","Ground returns"),file("field.txt","Solver output"),file("field-geometry.txt","Field samples"),file("em-responses.csv","EM responses"),file("noise-checks.csv","Noise checks")],
 ["Power, firmware and bench tests",toDoc("power","Supply budget"),toDoc("startup-options","Startup"),toDoc("usb-attach","USB-C"),toDoc("switch","Switch sequencing"),toDoc("switch-options","Switch options"),toDoc("remote-id","Remote ID"),toDoc("c5-bench","C5 bench"),toDoc("scan-experiment","Channel dwell"),toDoc("reception","Reception scoring"),file("timing.txt","Timing output"),file("copper-check.txt","Copper checks")],
 ["Drawings and earlier layout studies",figure("changes.svg","Change map"),figure("isolation-comparison.svg","Ground comparison"),figure("rf-floorplan.svg","Control RF paths"),figure("proposal.svg","Proposed zones"),figure("module-vias.svg","Module vias"),figure("antenna-protection.svg","Protection paths"),figure("amplifier-returns.svg","Amplifier returns"),figure("return-paths.svg","Return paths"),figure("edge-returns.svg","Edge vias"),figure("rail-options.svg","Rail options"),figure("routing-details.svg","Earlier routing"),figure("sma-plan.svg","SMA study"),figure("earlier-feedback.svg","Early feedback"),toDoc("returns","Control returns"),toDoc("edge-stitching","Edge study"),toDoc("rail-study","Rail study")]
];
$("#library").innerHTML=contents.map(([title,...items])=>fold(title,'<div class="library-links">'+items.join("")+'</div>')).join("");
Promise.all(["results","nets"].map(f=>fetchJSON("data/"+f+".json"))).then(([results,nets])=>{inspector(results.planes,nets,{roles,board:"trial",layerPath:(b,l)=>`files/${b}/skywatch_receiver-${l}.svg`});measurements(results.em);plan(results.checks)}).catch(err=>{
 console.error(err);$(".net-detail").textContent="Unable to load the data. Reload the page or open the downloadable reports below.";
});
