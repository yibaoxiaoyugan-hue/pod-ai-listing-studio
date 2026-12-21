"use strict";
document.addEventListener("error",event=>{
 const el=event.target;
 if(el.tagName==="IMG" && !el.dataset.retried){el.dataset.retried="1";setTimeout(()=>{if(el.isConnected)el.src=el.src},550)}
},true);
document.addEventListener("input",event=>{
 if(event.target.closest(".decision")){
  const pass=$(".decision [data-key=pass]"),r=rowById(selectedRow);
  if(pass)pass.disabled=["risk","fix"].includes(r.status)||!!$(".risk-line input:checked");
  for(const el of document.querySelectorAll(".download-bar button"))el.disabled=true;
  $(".download-bar p").textContent="终审尚未保存。请点击通过或退回后再导出。";
 }
});
let selectedRow='',activePlan='title-forge',planRow=null,planData=null;
const planNames={'title-forge':'标题生成','bullet-writer':'五点描述','keyword-layout':'关键词布局','aplus-designer':'A+ 页面','main-image':'主图规划','sub-image':'七图模板','video-script':'视频脚本','config':'输入设置'};
const apiLink=(key,r)=>'/api/'+key+'?batch='+bid+'&id='+r.id;
const decisionBadge=r=>r.decision==='pass'?'<span class="chip approved">终审通过</span>':r.decision==='reject'?'<span class="chip risk">已退回</span>':['risk','fix'].includes(r.status)?statusChip(r.status):'<span class="chip pending">待终审</span>';
const rowById=id=>batch.items.find(r=>r.id===id);
function reviewNote(r){
 return r.decision==='reject'?tips('退回原因　'+esc(r.decisionNote)+' '+esc(r.flags.map(i=>r.ip[i].name).join('、')),'danger'):'';
}
function templatesPage(tabs){
 const names={tote:'帆布包',pack:'双肩背包',tee:'T 恤',mug:'马克杯'};
 return titlebar('素材库',btn('nav','新建批量任务','Plus','btn','create'))+`<div class="card padded"><div class="flex wrap"><div class="tabs">${tabs}</div>${btn('saveTemplates','保存模板','Save','btn primary slim')}</div>
 ${tips('创建任务时，按商品类型自动匹配七个图位。修改图位名称会更新后续批次的策划稿，已创建的任务保留原模板。马克杯仅提供策划模板。')}
 <div class="table-wrap"><table class="matrix"><thead><tr><th>图片位置</th>${Object.values(names).map(n=>'<th>'+n+'</th>').join('')}</tr></thead><tbody>
 ${Array.from({length:7},(_,i)=>'<tr><td>图 '+(i+1)+'</td>'+Object.entries(names).map(([key,name])=>'<td><input type="text" maxlength="24" id="slot-'+key+i+'" aria-label="'+name+' 图'+(i+1)+'" value="'+esc(data.templates[key][i])+'"></td>').join('')+'</tr>').join('')}
 </tbody></table></div><p class="sub">图 1 为程序合成主图，图 2–7 提供构图、配文、注意事项和生成提示词。在质量审核或导出中心打开「内容工具」查看。</p></div>`;
}
function auditHub(){
 const items=batch.items;
 const r=rowById(selectedRow)||items.find(i=>!i.decision)||items[0];
 selectedRow=r.id;
 const n=items.indexOf(r),passed=items.filter(x=>x.decision==='pass'),rejected=items.filter(x=>x.decision==='reject').length;
 const count=passed.length,imgs=new Set(passed.map(x=>x.sku)).size;
 const p=r.product,c=r.copy;
 const issues=r.issues.filter(i=>i.level!=='info');
 const blocked=issues.length||['fix','risk'].includes(r.status);
 const labels=({DE:['Produktinformationen','Produktbeschreibung','Material','Größe','Farbe'],JP:['この商品について','商品説明','素材','サイズ','カラー'],UK:['About this item','Product description','Material','Size','Colour']})[r.site]||['About this item','Product description','Material','Size','Color'];
 const thumb=photo(r,true);
 const rejectedBefore=(batch.decisions||[]).filter(t=>t[0]===r.id&&t[2]==='reject').at(-1);
 return titlebar('导出中心',batchSelect()+btn('nav','返回质量审核','ShieldCheck','btn','review'))+`
 <section class="card proof">
 <div class="proof-title flex wrap"><div class="row wrap"><h2>Listing 页面审查</h2><span class="chip">Amazon · ${r.site}</span>${decisionBadge(r)}</div>
 <div class="actions"><span class="muted">${n+1} / ${items.length}</span>${btn('step','','ChevronLeft','btn slim','-1',false,'上一条')+btn('step','','ChevronRight','btn slim','1',false,'下一条')}</div></div>
 <div class="strip">${items.map((x,i)=>`<button class="audit-thumb ${x===r?'chosen':''}" data-act="gotoRow" data-key="${x.id}" title="${esc(x.id)}">
 <img src="${photo(x,true)}" alt="${esc(x.id)}" loading="lazy"><small>${x.site}</small>${x.decision?'<i class="'+x.decision+'">'+icon(x.decision==='pass'?'Check':'X',13,3)+'</i>':''}</button>`).join('')}</div>
 <div class="proof-layout">
 <div class="product-page">
 <div class="product-pane"><button data-act="viewPhoto" data-key="${r.id}" title="查看主图"><img id="prod-image" src="${thumb}" alt="${esc(p.name)}"></button>
 <div class="row center muted small">${icon('ZoomIn',14)}点击放大主图 · ${r.imageInfo.width} × ${r.imageInfo.height}</div>
 <div class="row center"><button class="tiny" data-act="viewPhoto" data-key="${r.id}"><img src="${thumb}" alt="主图"></button><button class="tiny" data-act="seeArt" data-key="${r.id}" title="核对图案"><img src="${art(r.pattern.id)}" alt="原始图案"></button></div>
 <div class="notice">${esc(r.pattern.name)} · ${esc(p.name)}<br>${r.sku}</div></div>
 <div class="product-copy"><h2>${esc(c.title||'请补充商品标题')}</h2>
 <div class="byline">${flag(r.site)} ${esc(data.sites[r.site])} · ${esc(r.source)}</div>
 <div class="facts">${[p.material,p.size,p.color].map((v,i)=>'<b>'+labels[i+2]+'</b><span>'+esc(v)+'</span>').join('')}</div>
 <h3>${labels[0]}</h3><ul>${c.bullets.map(t=>'<li>'+esc(t)+'</li>').join('')}</ul>
 <h3>${labels[1]}</h3><p>${esc(c.description)}</p>
 <details><summary>后台关键词与 Search Terms</summary>${chips(c.keywords)}<p>${esc(c.search)} · ${new TextEncoder().encode(c.search).length} 字节</p></details></div>
 </div>
 <aside class="decision"><div class="flex"><h2>人工终审</h2>${btn('edit','编辑','PencilLine','link orange',r.id)}</div>
 <p class="sub">逐项核对，勾选以下有风险的项目。没有勾选的项目仍需人工判断。</p>
 <div class="risks">${r.ip.map((risk,i)=>`<div><label class="risk-line"><input type="checkbox" value="${i}" ${r.flags.includes(i)||risk.alert?'checked':''} ${risk.alert?'disabled':''}><span>${esc(risk.name)}</span>${risk.alert?'<small class="risk-text">命中</small>':''}</label>
 <p>${esc(risk.alert||risk.hint)}</p></div>`).join('')}</div>
 <div class="sub">授权记录　${esc(r.pattern.license||'缺失')}</div>
 ${rejectedBefore&&!r.decision?tips('上次退回　'+esc([...rejectedBefore[4],rejectedBefore[3]].join(' · ')),'warn'):''}
 ${issues.length?tips(esc(issues.map(i=>i.message).join(' · ')),'danger'):''}
 <textarea id="reason" maxlength="400" aria-label="终审备注或退回原因" placeholder="填写终审备注或退回原因" rows="2">${esc(r.decisionNote)}</textarea>
 <div class="row">${btn('vote','退回','X','btn reject','reject')+btn('vote','通过','Check','btn pass','pass',!!blocked)}</div>
 <p class="sub">${blocked?'请先处理问题并保存复审。':'通过即确认已人工核对页面及六项风险。'}</p>
 ${btn('plans','内容工具与 A+ 预览','Sparkles','btn toolbox',r.id)}
 </aside></div></section>
 <section class="card download-bar flex wrap">
 <div><h3>可导出 ${count} 条 Listing · ${imgs} 张主图</h3><p class="sub">待终审 ${items.length-count-rejected} 条　已退回 ${rejected} 条　仅打勾通过的商品进入资料包</p></div>
 <div class="actions">${btn('download','Excel','FileSpreadsheet','btn','xlsx',!count)}${btn('download','图片 ZIP','Images','btn','images',!count)}${btn('download','下载完整 ZIP','Download','btn primary','all',!count)}</div></section>
 <p class="sub">商品详情页为本地审查模拟。店铺未连接，演示字段需按实际站点与品类模板核对。</p>`;
}
function revealSelected(){
 const strip=$('.strip'),active=$('.chosen');
 if(strip&&active)strip.scrollLeft=Math.max(0,active.offsetLeft-strip.clientWidth/2+active.clientWidth/2);
}
function selectRow(id){selectedRow=id;render();revealSelected()}
async function vote(kind){
 const r=rowById(selectedRow),list=batch.items,idx=list.indexOf(r);
 const flags=Array.from(document.querySelectorAll('.risk-line input:checked'),el=>Number(el.value));
 const note=$('#reason').value;
 if(kind==='pass'&&flags.length)throw Error('有勾选的风险项，请退回或先核实处理');
 await api('/api/final',{batch:bid,id:r.id,decision:kind,token:r.token,flags,note});
 selectedRow=[...list.slice(idx+1),...list.slice(0,idx)].find(x=>!x.decision)?.id||r.id;
 await go('export',false);revealSelected();
 if(selectedRow!==r.id)document.querySelector('.proof-title').scrollIntoView({block:'start'});
 toast(kind==='pass'?'已打勾通过，可加入导出包':'已退回，原因已保存');
}
function configPanel(r){
 const conf=r.config||{},ref=conf.reference||{};
 const field=(k,text,v,ph='',rows=0)=>`<label class="field"><span>${text}</span>${rows?'<textarea id="cfg-'+k+'" rows="'+rows+'" placeholder="'+esc(ph)+'">'+esc(v)+'</textarea>':'<input type="text" id="cfg-'+k+'" value="'+esc(v)+'" placeholder="'+esc(ph)+'">'}</label>`;
 return `<h3>当前 Listing 的策划输入</h3><p>保留空白时以当前商品资料和图案分析为准。保存会重新审核并取消原终审结果。</p><div class="cfg-grid">
 ${field('brand','品牌名',conf.brand,'已获授权的品牌')}${field('scene','使用场景',conf.scene,'如 Weekend shopping')}${field('spec','规格与件数',conf.spec,'只填有依据的规格')}
 ${field('limit','标题字符上限（最多 200）',conf.limit||200)}${field('st_limit','ST 字节上限（最多 249）',conf.st_limit||249)}${field('max_repeat','重复预警次数',conf.max_repeat||3)}
 ${field('terms','核心词与搜索量（每行一个，量可留空）',conf.terms?.map(t=>t.word+(t.volume==null?'':'|'+t.volume)).join('\n'),'主词放第一行，可按 词|搜索量 填写',4)}
 ${field('pains','评论痛点（最多 5 行）',conf.pains?.join('\n'),'粘贴真实评论提炼出的痛点',4)}
 ${field('points','核心卖点（最多 3 行）',conf.points?.join('\n'),'与商品事实一致',4)}
 ${field('tone','品牌调性',conf.tone,'简洁自然')}${field('blocked','补充风险词（每行一个）',conf.blocked?.join('\n'),'',2)}
 ${field('competitor','竞品文案（仅本地比对）',conf.competitor,'粘贴需排查相似度的文案',2)}
 </div><h3>同类商品对照资料</h3><div class="cfg-grid">${['material','size','color','style'].map((k,i)=>field(k,['材质','尺寸','底色','印花'][i],ref[k],'未提供')).join('')}</div>
 ${btn('savePlan','保存输入并复审','Save','btn primary')}`;
}
function readConfig(){
 const value=k=>$('#cfg-'+k).value.trim();
 const lines=k=>value(k).split('\n').map(x=>x.trim()).filter(Boolean);
 const config={reference:{}};
 for(const key of ['brand','scene','spec','tone','competitor'])config[key]=value(key);
 for(const key of ['limit','st_limit','max_repeat']){
  config[key]=Number(value(key));if(!Number.isInteger(config[key])||config[key]<1||config[key]>({limit:200,st_limit:249,max_repeat:30})[key])throw Error('请检查标题、ST 和重复次数的数值范围');
 }
 for(const k of ['material','size','color','style'])config.reference[k]=value(k);
 for(const k of ['points','blocked','pains'])config[k]=lines(k);
 config.terms=lines('terms').map(line=>{const [word,v]=line.split('|');return {word:word.trim(),volume:v?.trim()||null}});
 return config;
}

async function plans(id,active='title-forge'){
 planRow=rowById(id);
 planData=await api(apiLink('plan',planRow));
 activePlan=active;drawPlan();
}
function drawPlan(){
 const r=planRow,plus=activePlan==='aplus-designer';
 const titles=Object.entries(planNames).map(([key,label])=>btn('toolTab',label,key==='config'?'Settings2':'',activePlan===key?'active':'',key)).join('');
 const url=apiLink(plus?'plus':'plan',r);
 const content=plus?`<div id="paper" class="loading">准备版式预览…</div>`:activePlan==='config'?configPanel(r):planData.html[activePlan];
 modal('内容工具 · '+r.id,`<div class="tabs plan-tabs">${titles}</div><div class="plan-fragment">${content}</div>`,
 `<a class="btn slim" href="${apiLink('plan',r)}&download=1">${icon('Download')}下载策划稿</a>${plus?btn('printPlus','打印 / PDF','','btn slim')+'<a class="btn slim" href="'+url+'&download=1">下载 A+ HTML</a>':''}${btn('close','完成','','btn primary slim')}`,'wide plan');
 if(plus)plusPreview(url).catch(e=>toast(e.message,true));
}
async function plusPreview(url){
 const res=await fetch(url);
 if(!res.ok)throw Error((await res.json()).error);
 const html=await res.text();
 if(!$('#paper'))return;
 const frame=document.createElement('iframe');frame.title='A+ 页面预览';frame.srcdoc=html;frame.setAttribute('sandbox','allow-same-origin allow-modals');$('#paper').replaceWith(frame);
}
async function applyPlan(act,k){
 const id=planRow.id;
 const changes={id,batch:bid,action:'save',copy:{...planRow.copy}};
 if(act==='savePlan'){
  changes.action='config';changes.config=readConfig();
 }else if(act==='applyTitle')changes.copy.title=planData.titles[Number(k)];
 else if(act==='applyBullets')changes.copy.bullets=planData.bullets;
 else if(act==='applyST')changes.copy.search=planData.st;
 await api('/api/edit',changes);await go(tab,false);await plans(id,act==='savePlan'?'title-forge':activePlan);
 const msg=$('#modal-error');msg.style.color='#147c59';msg.textContent='已保存并复审 · '+statuses[rowById(id).status];
}
async function toolAction(act,k){
 switch(act){
 case 'saveTemplates':{
  const templates={};
  for(const key of Object.keys(data.templates))templates[key]=Array.from({length:7},(_,i)=>$('#slot-'+key+i).value);
  await api('/api/templates',{templates});await go(tab,false);toast('已保存，新任务将自动调用');break}
 case 'gotoRow':selectRow(k);break;
 case 'step':{const a=batch.items;selectRow(a[(a.indexOf(rowById(selectedRow))+Number(k)+a.length)%a.length].id);break}
 case 'seeArt':{const r=rowById(k);zoom(art(r.pattern.id),r.pattern.name);break}
 case 'vote':await vote(k);break;
 case 'plans':await plans(k);break;
 case 'toolTab':activePlan=k;drawPlan();break;
 case 'savePlan':case 'applyTitle':case 'applyBullets':case 'applyST':await applyPlan(act,k);break;
 case 'printPlus':if($('.plan iframe'))$('.plan iframe').contentWindow.print();break;

 }
}
