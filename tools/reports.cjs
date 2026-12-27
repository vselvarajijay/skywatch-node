// NODE_PATH should contain markdown-it 14.1.1. Run in the site checkout with a pinned source root.
const fs=require('fs'), path=require('path'), src=path.resolve(process.argv[2]||'../..');
const dir='docs/rev-e/', git='https://github.com/vselvarajijay/skywatch-node/blob/313abe6c19ce187fc5179da1ec9b3e2a8c2d1ca8/';
const html=require('markdown-it')({html:false,linkify:false});
const docs=[...fs.readdirSync(path.join(src,dir)).filter(p=>p.endsWith('.md')),'six-layer/README.md'];
const data={};let file;
function resolve(url,img){
 if(/^(https?:|mailto:)/.test(url))return url;
 let [ref,anchor]=url.split('#'),loc=ref?path.normalize(path.join(path.dirname(dir+file),ref)):dir+file;
 let local=loc.slice(dir.length);
 if (loc.startsWith(dir) && docs.includes(local) && !anchor) return '#report/'+local.slice(0,-3);
 const mapped = loc.replace(/^docs\/rev-e\/six-layer\//,'files/').replace(/^docs\/rev-e\/(.*\.csv)$/,'files/$1').replace(/^docs\/images\/schematic.pdf$/,'files/schematic.pdf').replace(/^hardware\/parts-list.csv$/,'files/parts-list.csv').replace(/^docs\/rf-audit\/after\/pin-nets.csv$/,'files/pin-nets.csv');
 if(mapped.startsWith('files/')&&fs.existsSync(mapped)) return mapped;
 if(loc.startsWith(dir)&&fs.existsSync('media/'+local)) return 'media/'+local;
 if(!fs.existsSync(path.join(src,loc))) throw Error('Broken target '+loc);
 if(img){const id='media/'+loc.replaceAll('/','-');fs.copyFileSync(path.join(src,loc),id);return id;}
 return git+loc+(anchor?'#'+anchor:'');
}
html.renderer.rules.link_open=(tokens,i,o,e,self)=>{
 const t=tokens[i],url=resolve(t.attrGet('href'),false);
 t.attrSet('href',url);
 if(!url.startsWith('#')){t.attrSet('target','_blank');t.attrSet('rel','noopener');}
 return self.renderToken(tokens,i,o);
};
const draw=html.renderer.rules.image;
html.renderer.rules.image=(tokens,i,...args)=>{let t=tokens[i];t.attrSet('src',resolve(t.attrGet('src'),true));return draw(tokens,i,...args)};
for(file of docs){
 const text=fs.readFileSync(path.join(src,dir,file),'utf8');
 const body=html.render(text).replace(/<table>/g,'<div class="table-wrap"><table>').replace(/<\/table>/g,'</table></div>');
 data[file.slice(0,-3)]=body;
}
fs.writeFileSync('data/reports.json',JSON.stringify(data));
console.log(docs.length+' reports');
