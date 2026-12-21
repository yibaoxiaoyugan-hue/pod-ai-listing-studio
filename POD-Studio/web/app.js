"use strict";
const $=s=>document.querySelector(s);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon=(name,size=17,weight=1.85)=>'<svg width="'+size+'" height="'+size+'" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="'+weight+'" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24">'+icons[name]+'</svg>';
const btn=(act,label,ic='',cls='btn',key='',disabled=false,title='')=>`<button type="button" class="${cls}" data-act="${act}" data-key="${esc(key)}" ${disabled?'disabled':''} ${title?'title="'+esc(title)+'" aria-label="'+esc(title)+'"':''}>${ic?icon(ic,cls.includes('large')?19:17):''}${label}</button>`;
const navs={create:['批量创作','LayoutGrid'],library:['素材库','Images'],jobs:['任务记录','History'],review:['质量审核','ShieldCheck'],export:['导出中心','Download']};
const statuses={running:'生成中',ready:'已生成',pending:'待确认',fix:'待修改',risk:'高风险',approved:'已确认',error:'失败'};
const statusChip=s=>`<span class="chip ${s}">${statuses[s]}</span>`;
const flags={
 US:'<path fill="#fff" d="M0 0h24v16H0z"/><path stroke="#c63c47" stroke-width="1.24" d="M0 .62h24M0 3.08h24M0 5.54h24M0 8h24M0 10.46h24M0 12.92h24M0 15.38h24"/><path fill="#344977" d="M0 0h11v8.62H0z"/><path stroke="white" stroke-width=".8" stroke-dasharray="1 1" d="M1 1.6h10M2 3.4h9M1 5.2h10M2 7h9"/>',
 JP:'<path fill="#fff" d="M0 0h24v16H0z"/><circle cx="12" cy="8" r="4.7" fill="#bf002d"/>',
 DE:'<path d="M0 0h24v16H0z"/><path fill="#ffcb02" d="M0 10h24v6H0z"/><path fill="#db171d" d="M0 5.3h24v5.4H0z"/>',
 UK:'<path fill="#213e86" d="M0 0h24v16H0z"/><path stroke="#fff" stroke-width="3.6" d="m0 0 24 16m0-16L0 16"/><path stroke="#ca213c" stroke-width="1.6" d="m0 0 24 16m0-16L0 16"/><path stroke="#fff" stroke-width="5.4" d="M12 0v16M0 8h24"/><path stroke="#ca213c" stroke-width="3" d="M12 0v16M0 8h24"/>'
};
const flag=s=>`<span class="flag"><svg viewBox="0 0 24 16" preserveAspectRatio="none" aria-hidden="true">${flags[s]}</svg></span>`;
const art=id=>'/api/art?id='+id;
const preview=(combo,large=false)=>'/api/preview?pattern='+combo[0].id+'&product='+combo[1].id+(large?'&size=lg':'');
const photo=(r,small=false)=>`/api/image?batch=${batch.id}&id=${r.id}&v=${r.sha256}${small?'&small=1':''}`;
const check='<span class="check">'+icon('Check',14,3)+'</span>';
const tips=(t,c='')=>`<p class="note ${c}">${t}</p>`;
const chips=items=>`<div class="tags">${items.map(x=>'<span class="tag">'+esc(x)+'</span>').join('')}</div>`;
let data,sel,tab='create',batch=null,bid='',index=0,online=false,taskName='',libTab='patterns',filter='all',siteFilter='all',editing=null,toastTimer,pollTimer,version=0,working=false;
let dlg=$('#dialog'), page=$('#page');
async function api(url,body){
 const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
 const obj=await res.json(); if(!res.ok)throw Error(obj.error||'请求未完成');return obj;
}
function toast(text,bad=false){
 const target=dlg.open?$('#modal-error'):null;
 if(target){target.textContent=text;return}
 clearTimeout(toastTimer);$('#flash').innerHTML=`<div class="toast">${icon(bad?'CircleAlert':'CircleCheck')}${esc(text)}</div>`;
 toastTimer=setTimeout(()=>$('#flash').innerHTML='',3300);
}
function modal(title,body,footer='',cls=''){
 dlg.className=cls;
 dlg.innerHTML=`<div class="modal-header"><h2>${title}</h2>${btn('close','','X','xbtn','',false,'关闭')}</div>
 <div class="modal-body">${body}</div>${footer?'<div class="modal-footer"><span id="modal-error"></span>'+footer+'</div>':''}`;
 if(!dlg.open)dlg.showModal();dlg.scrollTop=0;
}
function zoom(src,title){modal(esc(title),'<img src="'+src+'" alt="'+esc(title)+'">','','picture')}
const cancel=btn('close','取消');
const titlebar=(title,actions='',addon='')=>`<div class="titlebar"><div class="row"><h1>${title}</h1>${addon}</div><div class="actions">${actions}</div></div>`;
function reset(){sel={patterns:data.patterns.slice(0,3).map(x=>x.id),products:data.products.map(x=>x.id),sites:['US']};index=0;taskName=''}
function combos(){return data.patterns.filter(p=>sel.patterns.includes(p.id)).flatMap(p=>data.products.filter(q=>sel.products.includes(q.id)).map(q=>[p,q]))}
function nav(){
 $('#nav').innerHTML=Object.entries(navs).map(([k,[label,ic]])=>btn('nav',label,ic,tab===k?'active':'',k)).join('');
 $('#tools').innerHTML=btn('settings','<i class="dot"></i>'+(online?'在线 AI':'本地模式')+icon('ChevronDown',14),'','mode')+'<span class="sep"></span>'+btn('help',icon('CircleHelp',20),'','','',false,'使用说明')+btn('settings',icon('Settings',20),'','','',false,'生成设置');
}
function section(n,title,extra,body,count=''){
 return `<section class="section"><div class="sec-title"><div class="row"><span class="num">${n}</span><h2>${title}</h2>${count?'<span class="count">'+count+'</span>':''}</div><div class="row">${extra}</div></div>${body}</section>`;
}
function tiles(kind){
 const designs=kind==='patterns';
 return '<div class="tile-grid '+(data[kind].length>3?'extra':'')+'">'+data[kind].map((p,i)=>{
 const on=sel[kind].includes(p.id);
 return `<button data-act="toggle" data-key="${kind}/${p.id}" class="tile ${designs?'design':'product'} ${on?'on':''}" aria-pressed="${on}" title="${esc(p.name)}">
 <span class="face ${p.id}"><img src="${art(p.id)}" alt="" draggable="false"></span>${check}
 <span class="caption"><span class="ellipsis">${esc(p.name)}</span><small>${designs?'D':'T'}-${String(i+1).padStart(3,'0')}</small></span></button>`
 }).join('')+'</div>';
}
function builder(){
 const all=k=>btn('all',sel[k].length===data[k].length?'取消全选':'全部选择','','link',k);
 const countries=Object.entries(data.sites).map(([s,name])=>{
  const on=sel.sites.includes(s);
  return `<button class="site ${on?'on':''}" data-act="toggle" data-key="sites/${s}" aria-pressed="${on}">${flag(s)}${name}${check}</button>`;
 }).join('');
 const batchName='<i class="line"></i>'+btn('rename','<span>'+esc(taskName||data.nextId)+'</span>'+icon('PencilLine',15),'','batch-name','',false,'修改任务名称');
 return titlebar('新建批量任务',btn('reset','重置选择','RotateCcw','reset'),batchName)+`
 <div class="workspace"><div class="card builder">
 ${section('01','选择设计图案',all('patterns')+'<i class="mini-sep"></i>'+btn('upload','上传图案','Upload','link orange','patterns'),tiles('patterns'),'已选 '+sel.patterns.length)}
 ${section('02','选择商品模板',all('products'),tiles('products'),'已选 '+sel.products.length)}
 ${section('03','选择目标站点','<div class="row market"><span>销售平台</span><b>Amazon</b></div>','<div class="site-grid">'+countries+'</div>')}
 </div><aside class="card right-card" id="preview">${previewBox()}</aside></div>`;
}
function previewBox(){
 const list=combos(),n=list.length,qty=n*sel.sites.length;
 if(index>=n||index<0)index=0;
 const current=list[index],shown=list.slice(0,n>6?5:6);
 if(index>=5&&n>6)shown[4]=current;
 return `<div class="preview-title"><h2>商品合成预览</h2><span class="num-pic"><strong>${n?index+1:0}</strong> &nbsp;/&nbsp; ${n}</span></div>
 ${!n?'<div class="preview"><div class="empty">'+icon('Images',32)+'请至少选择一个图案和商品模板</div></div>':`
 <div class="preview"><img data-act="zoom" src="${preview(current)}" alt="${esc(current[0].name+current[1].name)}">
 ${n>1?btn('cycle','','ChevronLeft','arrow','-1',false,'上一张')+btn('cycle','','ChevronRight','arrow next','1',false,'下一张'):''}
 ${btn('zoom','','Maximize2','zoom','',false,'放大预览')}</div>
 <div class="preview-caption">${esc(current[0].name)}<span>×</span>${esc(current[1].name)}</div>
 <div class="preview-list">${shown.map(c=>btn('slide',`<img src="${preview(c)}" alt="">`,'','thumb '+(c===current?'on':''),list.indexOf(c),false,c[0].name+' × '+c[1].name)).join('')}
 ${n>6?btn('gallery','<img src="'+preview(list[5])+'" alt=""><span>+'+(n-5)+'</span>','','thumb more','',false,'查看全部组合'):''}</div>`}
 <div class="stats">${stat('商品组合',n)}<span class="line"></span>${stat('目标站点',sel.sites.length)}<span class="line"></span>${stat('Listing 任务',qty)}</div>
 ${btn('create',online?'使用在线 AI 生成':'创建批量任务','Sparkles','btn primary large','',qty===0||qty>120)}
 ${qty>120?tips('单批最多 120 条 Listing，请减少选择。','warn'):''}`;
}
const stat=(label,n)=>'<div class="stat"><strong>'+n+'</strong>'+label+'</div>';
function drawPreview(){$('#preview').innerHTML=previewBox()}
function gallery(){
 modal('全部商品组合 · '+combos().length,'<div class="gallery">'+combos().map((c,i)=>btn('slide','<img loading="lazy" src="'+preview(c)+'" alt="">'+esc(c[0].name)+' × '+esc(c[1].name),'','tile '+(i===index?'on':''),i)).join('')+'</div>','','wide')
}
function library(){
 const tabbar=Object.entries({patterns:'设计图案',products:'商品模板',words:'关键词库',templates:'图片模板库'}).map(([key,name])=>btn('lib',name+' <small>'+Object.keys(data[key]).length+'</small>','',libTab===key?'active':'',key)).join('');
 if(libTab==='templates')return templatesPage(tabbar);
 const patterns=libTab==='patterns',words=libTab==='words';
 const actions=(patterns?'':'<a class="btn slim" href="/api/table?kind='+libTab+'">'+icon('FileSpreadsheet')+'下载当前表格</a>')+btn('upload',patterns?'上传图案':words?'导入关键词':'导入商品资料','Upload','btn primary slim',libTab);
 const body=words?`<div class="table-wrap"><table><thead><tr><th>关键词</th><th>适用商品</th><th>适用图案</th><th>站点</th></tr></thead><tbody>${data.words.map(w=>`<tr><td>${esc(w.word)}</td><td>${esc(data.products.find(q=>q.id===w.product)?.name||'全部')}</td><td>${esc(data.patterns.find(p=>p.id===w.pattern)?.name||'全部')}</td><td>${esc(w.site)}</td></tr>`).join('')}</tbody></table></div>`:
 '<div class="library">'+data[libTab].map(p=>`<article><div class="swatch ${p.id} ${patterns?'':'template'}"><img src="${art(p.id)}" alt="${esc(p.name)}"></div>
 <div class="info"><div class="flex"><h3>${esc(p.name)}</h3><small class="muted">${p.id}</small></div>
 ${patterns?`<p>${esc(p.analysis.theme)} · ${esc(p.analysis.style)}<br>${esc(p.analysis.colors.join('、'))}</p>${chips(p.analysis.tags)}
 <p>${esc(p.license||'缺少授权记录')} ${p.id.startsWith('d')?btn('license','修改','','link orange',p.id):''}</p>`:
 `<p>材质　${esc(p.material)}<br>尺寸　${esc(p.size)}<br>颜色　${esc(p.color)}</p>`}</div></article>`).join('')+'</div>';
 return titlebar('素材库',btn('nav','新建批量任务','Plus','btn','create'))+`<div class="card padded"><div class="flex wrap"><div class="tabs">${tabbar}</div><div class="actions">${actions}</div></div>
 ${!patterns?tips(words?'按商品、图案和站点匹配。当前词表不含搜索量和排名。':'内置商品参数仅供演示。下载当前表格，保留模板编号、商品名和颜色，修改面料或尺寸后重新导入。'):''}
 ${body}</div>`;
}
function uploadModal(kind){
 const art=kind==='patterns',word=kind==='words';
 modal(art?'上传设计图案':word?'导入关键词':'导入商品资料',
 `<label class="drop">${icon('CloudUpload',28)}<b>选择文件或拖到这里</b><span class="small muted">${art?'PNG、JPG、WebP 或 ZIP，最多 20 张':'Excel (.xlsx) 或 CSV，首行需保留原表头'}</span><input type="file" id="file" ${art?'multiple accept=".png,.jpeg,.jpg,.webp,.zip"':'accept=".xlsx,.csv"'}></label>
 ${art?'<label class="field"><span>授权记录</span><input id="license" type="text" maxlength="120" placeholder="填写原创或授权凭证编号，可稍后补充"></label>'+tips('未填写授权记录的图案会进入高风险队列。推荐使用透明 PNG，本地模式根据文件名与主色生成基础分析。'):
 tips((word?'导入会替换当前词库，自动去重。product、pattern、site 可用 * 表示全部。':'按 id 更新对应商品。请使用英文面料、尺寸等参数。')+'历史任务保持原样。<br><a class="text-link orange" href="/api/table?kind='+kind+'">下载当前表格作为模板</a>')}`,
 cancel+btn('import','确认导入','Upload','btn primary',kind));
 const drop=$('.drop');
 drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
 drop.ondragleave=()=>drop.classList.remove('over');
 drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');$('#file').files=e.dataTransfer.files};
}
async function importFile(kind){
 const files=Array.from($('#file').files);
 if(!files.length)throw Error('请先选择文件');
 if(files.reduce((s,f)=>s+f.size,0)>25*1024*1024)throw Error('文件总大小不能超过 25 MB');
 const read=file=>new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});reader.onerror=reject;reader.readAsDataURL(file)});
 const body=kind==='patterns'?{kind,files:await Promise.all(files.map(read)),license:$('#license').value}:{kind,...await read(files[0])};
 const result=await api('/api/import',body);
 if(result.ids)sel.patterns.push(...result.ids);
 dlg.close();await go(tab);
 toast(kind==='products'?'商品资料已更新':kind==='patterns'?'已新增 '+result.count+' 张图案，重复图案自动跳过':'已保存 '+result.count+' 个关键词');
}

function empty(title,desc){return `<div class="card empty">${icon('Layers',37)}<h2>${title}</h2><p>${desc}</p>${btn('nav','新建批量任务','Plus','btn primary','create')}</div>`}
function jobs(){
 return titlebar('任务记录',btn('nav','新建批量任务','Plus','btn primary','create'))+(!data.batches.length?empty('还没有生产任务','选择图案、模板和站点，生成第一批商品。'):'<div class="batch-list">'+data.batches.map(b=>`
 <div class="batch-card card"><div><div class="row"><h2>${esc(b.name)}</h2>${statusChip(b.status)}</div><p class="sub">${b.created}　·　${b.online?'在线 AI':'本地模式'}　·　${b.sites.join(' / ')}</p>
 ${b.status==='error'?tips(esc(b.error),'danger'):b.status==='running'?'<p class="sub">'+esc(b.stage)+'</p>':''}</div>
 <div class="stats">${stat('商品组合',b.count)}${stat('Listing',b.total)}${stat('已确认',b.approved)}${stat('需处理',b.blocked)}</div>
 <div class="actions">${btn('openBatch','查看审核','ShieldCheck','btn',b.id,b.status==='error')}${btn('exportBatch','终审导出','Download','btn',b.id,b.status!=='ready')}</div></div>`).join('')+'</div>');
}
function batchSelect(){
 return `<select id="batchSelect" aria-label="选择任务">${data.batches.map(b=>`<option value="${b.id}" ${bid===b.id?'selected':''}>${esc(b.name)}${b.name===b.id?'':' · '+b.id}</option>`).join('')}</select>`;
}
const queues={all:'全部',pending:'待确认',fix:'待修改',risk:'高风险',approved:'已确认'};
function visible(){return batch.items.filter(r=>(siteFilter==='all'||r.site===siteFilter)&&(filter==='all'||r.status===filter))}
function review(){
 const head=titlebar('质量审核',batchSelect()+btn('nav','Listing 终审','PanelRightOpen','btn primary','export'));
 const tabs=Object.entries(queues).map(([k,v])=>btn('filter',v+' <small>'+batch.items.filter(r=>(siteFilter==='all'||r.site===siteFilter)&&(k==='all'||r.status===k)).length+'</small>','',filter===k?'active':'',k)).join('');
 const sites='<select aria-label="审核站点" id="siteSelect"><option value="all">全部站点</option>'+batch.sites.map(s=>'<option value="'+s+'" '+(siteFilter===s?'selected':'')+'>'+data.sites[s]+'</option>').join('')+'</select>';
 const rows=visible();
 const pending=rows.filter(r=>r.status==='pending');
 return head+`<div class="card padded"><div class="flex wrap"><div class="tabs">${tabs}</div><div class="actions">${sites}${btn('approveAll','批量确认 ('+pending.length+')','CheckCheck','btn slim','',!pending.length)}</div></div>
 ${tips('已检查图片与 SKU 对应关系、商品事实、文案完整性和风险词。请人工核对印花、授权与目标站点要求，初审后请到导出中心逐条终审。')}
 ${rows.length?`<div class="table-wrap"><table><thead><tr><th>商品与文案</th><th>站点</th><th>目标关键词</th><th>审核状态</th><th>操作</th></tr></thead>
 <tbody>${rows.map(r=>`<tr><td><div class="row"><button class="tiny" data-act="viewPhoto" data-key="${r.id}"><img loading="lazy" src="${photo(r,true)}" alt="${esc(r.product.name)}"></button><div><div class="list-title">${esc(r.copy.title||'（标题为空）')}</div><div class="sub">${r.sku}　·　${esc(r.source)}</div></div></div></td>
 <td><div class="row">${flag(r.site)}${r.site}</div></td><td style="max-width:235px">${chips(r.copy.keywords)}</td>
 <td style="max-width:185px">${r.decision==='reject'?'<span class="chip risk">终审退回</span><div class="sub">'+esc(r.decisionNote)+'</div>':r.decision==='pass'?'<span class="chip approved">终审通过</span>':statusChip(r.status)}${r.issues.length?'<p class="sub">'+esc(r.issues[0].message)+'</p>':''}</td>
 <td><div class="actions">${btn('edit','查看编辑','','link',r.id)}${btn('plans','内容工具','','link orange',r.id)}${r.status==='pending'?btn('approve','确认','','link orange',r.id):''}</div></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">'+icon('CircleCheck',30)+'此队列暂无商品</div>'}</div>`;
}
function exportsPage(){return auditHub()}
async function download(fmt){
 const result=await fetch('/api/export?batch='+batch.id+'&fmt='+fmt);
 if(!result.ok)throw Error((await result.json()).error);
 const a=document.createElement('a');a.href=URL.createObjectURL(await result.blob());
 a.download=batch.id+({all:'.zip',xlsx:'.xlsx',images:'-Images.zip'}[fmt]);document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(a.href),60000);toast('已生成 '+a.download);
}
function batchPage(){
 if(!batch)return titlebar(navs[tab][0])+empty('暂无批量任务','创建任务后，可以在这里查看和处理商品。');
 if(batch.status==='ready')return tab==='review'?review():exportsPage();
 return titlebar(esc(batch.name),batchSelect())+(batch.status==='error'?empty('本次生成未完成',esc(batch.error)):`
 <div class="card empty"><div class="spin orange">${icon('LoaderCircle',38)}</div><h2>${esc(batch.stage)}</h2>
 <progress max="${2*batch.total}" ${batch.done?'value="'+batch.done+'"':''}></progress>
 <p>共 ${batch.count} 张商品图 · ${batch.total} 条 Listing · ${batch.online?'在线 AI':'本地模式'}</p>
 <p>生成后将自动进入审核，离开此页不影响任务。</p>${btn('nav','查看任务记录','History','btn','jobs')}</div>`);
}
function editRow(id){
 const r=batch.items.find(x=>x.id===id),a=r.analysis,p=r.product,c=r.copy;
 editing=id;
 const textfield=(k,label,val,lines)=>`<label class="field"><span>${label}</span><textarea id="copy-${k}" rows="${lines}" maxlength="3000">${esc(val)}</textarea></label>`;
 modal(`<div class="row wrap">${flag(r.site)} ${r.id} ${statusChip(r.status)}</div>`,
 `<div class="editor"><aside class="editor-aside">
 <button class="swatch" data-act="viewPhoto" data-key="${id}"><img src="${photo(r)}" alt="商品合成图"></button>
 <div class="row wrap"><select id="scale" aria-label="印花尺寸">${[.75,.85,1,1.1].map(v=>`<option value="${v}" ${v===r.scale?'selected':''}>印花 ${Math.round(100*v)}%</option>`).join('')}</select>${btn('regenImage','重新合成','RefreshCw','btn slim')}</div>
 <p class="sub">改图将同步更新该 SKU 的所有站点。</p>
 <div class="note"><b>商品事实</b>　${esc(p.name)}<br>${esc([p.material,p.size,p.color].join(' · '))}<br>
 <b>图案分析</b>　${esc(a.theme)} · ${esc(a.style)}<br>${esc(a.colors.join('、'))}<br>${esc(a.audience)} · ${esc(a.scenes.join('、'))}
 ${chips(a.tags)}<p class="sub">授权　${esc(r.pattern.license||'未记录')}</p></div>
 </aside><section><div class="flex wrap"><h2>Listing 文案</h2><div class="actions"><small class="muted">${esc(r.source)}</small>${btn('regenCopy','重新生成文案','Sparkles','btn slim')}</div></div>
 ${reviewNote(r)}${r.issues.length?r.issues.map(x=>tips('<b>'+esc(x.field)+'</b>　'+esc(x.message),x.level==='risk'?'danger':'warn')).join(''):tips('基础检查通过，请核对商品信息和图案授权。','ok')}
 ${textfield('title','商品标题',c.title,2)}
 <div class="field"><span>五点描述</span>${c.bullets.map((x,i)=>`<textarea id="bullet-${i}" aria-label="卖点 ${i+1}" rows="2" maxlength="3000">${esc(x)}</textarea>`).join('')}</div>
 ${textfield('description','商品描述',c.description,5)}${textfield('search','搜索词',c.search,2)}${textfield('keywords','目标关键词（用逗号分隔）',c.keywords.join(', '),2)}
 </section></div>`,
 cancel+btn('save','保存并复审','Save','btn '+(r.status==='pending'?'':'primary'))+(r.status==='pending'&&tab==='review'?btn('approve','确认通过','Check','btn primary',id):''),'wide');
 dlg.dataset.dirty='';dlg.oninput=e=>{if(e.target.tagName==='TEXTAREA'){dlg.dataset.dirty='1';const ok=dlg.querySelector('[data-act=approve]');if(ok){ok.disabled=true;$('#modal-error').textContent='文案已修改，请先保存并复审。'}}};
}
async function update(action){
 const body={batch:bid,id:editing,action};
 if(action==='image')body.scale=Number($('#scale').value);
 if(action==='save'){
 const value=id=>$('#'+id).value.trim();
 body.copy={title:value('copy-title'),bullets:Array.from({length:5},(_,i)=>value('bullet-'+i)),search:value('copy-search'),description:value('copy-description'),keywords:[...new Set(value('copy-keywords').split(/[,，\n]/).map(v=>v.trim()).filter(Boolean))]};
 }else if(dlg.dataset.dirty)throw Error('有未保存的修改，请先保存并复审');
 await api('/api/edit',body);
 await go(tab,false);editRow(editing);
}
async function approve(ids){
 await api('/api/approve',{batch:bid,ids});dlg.close();await go('review',false);toast('已初审 '+ids.length+' 条，前往导出中心逐条终审');
}
function settings(){
 modal('生成设置',`<div class="explain"><h3>本地模式</h3><p>内置图案使用预先生成的 AI 分析结果。默认美国站可回放 9 套示例文案，其他站点、重新生成或资料变更使用本地规则。上传图案在本地读取文件名和主色。</p>
 <h3>在线 AI · ${esc(data.model)}</h3><p>启用后，生成时会发送所选图案、商品资料及候选词至配置的模型服务，并分别请求图案分析、生成文案和独立复核。调用可能产生费用。</p></div>
 ${data.online?tips('检测到服务端密钥。请确认素材允许发送后再选择在线模式。'):tips('未检测到服务端密钥。可在启动前配置 OPENAI_API_KEY、OPENAI_BASE_URL 和 POD_MODEL，详见使用说明。','warn')}
 <label class="field"><span>新任务的生成方式</span><select id="mode"><option value="local">本地模式</option><option value="online" ${online?'selected':''} ${data.online?'':'disabled'}>在线 AI</option></select></label>`,cancel+btn('saveSettings','应用设置','','btn primary'));
}
function help(){
 modal('使用说明',`<div class="explain">
 <h3>1　选图案、商品和目标站点</h3><p>默认 3 张图案搭配 3 款商品，在美国站生成 9 条 Listing。可切换站点或在素材库导入自有资料。点击预览缩略图查看组合。</p>
 <h3>2　创建任务并检查结果</h3><p>商品图由程序合成。默认本地模式回放 AI 分析与美国站示例，其他文案使用本地规则。点击顶部设置可切换至已配置的在线模型。</p>
 <h3>3　审核与导出</h3><p>可逐项编辑文案、调整印花比例，或打开内容工具选择标题、生成五点、查看七图与 A+ 方案。最后在导出中心逐条打勾通过或打叉退回。待修改和高风险记录无法导出。授权记录在素材库补充后，需重新创建任务。</p>
 <p>仅用于作品演示。请人工核实商品、图片授权和平台要求。数据保存在本机应用的 data 目录中。</p></div>`,btn('close','知道了','','btn primary'));
}

function render(){
 nav();page.innerHTML=tab==='create'?builder():tab==='library'?library():tab==='jobs'?jobs():batchPage();
}
async function go(name,scroll=true){
 clearTimeout(pollTimer);const ver=++version;
 const result=await api('/api/state');if(ver!==version)return;
 data=result;
 if(!sel)reset();
 if(tab!==name){filter='all';siteFilter='all'}
 tab=name;
 if(['review','export'].includes(tab)){
 if(!data.batches.some(b=>b.id===bid))bid=data.batches[0]?.id||'';
 batch=bid?await api('/api/batch?id='+bid):null;
 if(ver!==version)return;
 }
 render();if(scroll)window.scrollTo(0,0);
 if((tab==='jobs'&&data.batches.some(b=>b.status==='running'))||(['review','export'].includes(tab)&&batch?.status==='running')){
   pollTimer=setTimeout(()=>go(tab,false).catch(e=>toast(e.message,true)),750);
 }
}
function textModal(title,value,action,key='',limit=50){
 modal(title,`<input id="value" aria-label="${esc(title)}" type="text" value="${esc(value)}" maxlength="${limit}">`,cancel+btn(action,'保存','','btn primary',key));$('#value').select();
}
async function execute(act,k){
 switch(act){
 case 'nav':await go(k);break;
 case 'settings':settings();break;
 case 'saveSettings':online=$('#mode').value==='online';dlg.close();nav();if(tab==='create')drawPreview();break;
 case 'help':help();break;
 case 'close':dlg.close();break;
 case 'reset':reset();render();toast('已恢复默认组合');break;
 case 'rename':textModal('任务名称',taskName||data.nextId,'setName');break;
 case 'setName':taskName=$('#value').value.trim();dlg.close();render();break;
 case 'toggle':{
 const [key,id]=k.split('/');
 if(sel[key].includes(id))sel[key]=sel[key].filter(i=>i!==id);else sel[key].push(id);
 index=0;render();break}
 case 'all':sel[k]=sel[k].length===data[k].length?[]:data[k].map(r=>r.id);index=0;render();break;
 case 'cycle':index=(index+Number(k)+combos().length)%combos().length;drawPreview();break;
 case 'slide':index=Number(k);dlg.close();drawPreview();break;
 case 'gallery':gallery();break;
 case 'zoom':{const c=combos()[index];zoom(preview(c,true),c[0].name+' × '+c[1].name);break}
 case 'viewPhoto':{
 const r=batch.items.find(x=>x.id===k);
 if(dlg.open){const im=$('.editor-aside img');im.parentElement.classList.toggle('magnified');break}
 zoom(photo(r),r.sku);break}
 case 'lib':libTab=k;render();break;
 case 'upload':uploadModal(k);break;
 case 'import':await importFile(k);break;
 case 'license':textModal('编辑授权记录',data.patterns.find(p=>p.id===k).license,'saveLicense',k,120);break;
 case 'saveLicense':await api('/api/license',{id:k,license:$('#value').value});dlg.close();await go('library');toast('授权记录已更新，请重新创建任务');break;
 case 'create':{
 const r=await api('/api/create',{...sel,online,name:taskName});
 bid=r.id;taskName='';await go('review');break}
 case 'openBatch':case 'exportBatch':bid=k;await go(act==='openBatch'?'review':'export');break;
 case 'filter':filter=k;render();break;
 case 'edit':editRow(k);break;
 case 'regenImage':await update('image');break;
 case 'regenCopy':await update('copy');break;
 case 'save':await update('save');break;
 case 'approveAll':{
  const ids=visible().filter(r=>r.status==='pending').map(r=>r.id);
  modal('批量确认 '+ids.length+' 条 Listing',`<p>确认已核对当前筛选范围内的待确认商品、图片、文案与授权信息？</p>${tips('完成初审后，请在导出中心逐条核对 Listing 页面。待修改或高风险条目不在本次确认范围内。')}`,cancel+btn('doApprove','确认通过','CheckCheck','btn primary',ids.join(',')));break}
 case 'doApprove':await approve(k.split(','));break;
 case 'approve':await approve([k]);break;
 case 'download':await download(k);break;
 default:await toolAction(act,k);
 }
}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-act]');
 if(!el||working)return;
 const act=el.dataset.act,k=el.dataset.key,old=el.innerHTML;
 const pending=['create','import','save','regenImage','regenCopy','download','doApprove','approve','plans','vote','savePlan','applyTitle','applyBullets','applyST','saveTemplates'].includes(act);
 try{
  if(pending){working=true;el.disabled=true;el.innerHTML='<span class="spin">'+icon('LoaderCircle',17)+'</span>处理中…'}
  await execute(act,k);
 }catch(err){toast(err.message,true)}
 finally{if(pending){working=false;el.disabled=false;el.innerHTML=old}}
});
document.addEventListener('change',e=>{
 if(e.target.id==='batchSelect'){bid=e.target.value;filter='all';siteFilter='all';go(tab).catch(err=>toast(err.message,true))}
 if(e.target.id==='siteSelect'){siteFilter=e.target.value;render()}
});
dlg.addEventListener('cancel',e=>{if(working)e.preventDefault()});
dlg.addEventListener('click',e=>{if(e.target===dlg&&!working){const b=dlg.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)dlg.close()}});
dlg.addEventListener('close',()=>{dlg.oninput=null;dlg.dataset.dirty=''});
document.addEventListener('DOMContentLoaded',()=>go(location.hash==='#export'?'export':'create').catch(e=>{page.innerHTML='<div class="empty">启动失败，'+esc(e.message)+'</div>'}));
