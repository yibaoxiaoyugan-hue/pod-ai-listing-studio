"""POD Studio — local catalog, queue, review and export service."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs,unquote,quote
from concurrent.futures import ThreadPoolExecutor,as_completed
from threading import RLock,Timer
from datetime import datetime
import base64, hashlib, io, json, os, re, secrets, sys, webbrowser, argparse, traceback
from PIL import Image,ImageOps
import engine
import mockup
import packaging_io
import planning,guard,visualplan
from catalog import ROOT, ASSETS, PRODUCTS, SITES, TOPICS, default_catalog, load_table, check_zip, default_words

DATA=Path(os.getenv("POD_DATA",ROOT/"data")).resolve()
WEB=ROOT/"web"
LOCK=RLock()
QUEUE=ThreadPoolExecutor(max_workers=2)
CAT={}
BATCHES={}
BUSY=set()
Image.MAX_IMAGE_PIXELS=24000000

def stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=1),'utf-8')
    os.replace(tmp,path)

def save_batch(b): save(DATA/b['id']/'batch.json',b)

def init():
    global CAT
    DATA.mkdir(parents=True,exist_ok=True)
    src=DATA/'catalog.json'
    CAT=json.loads(src.read_text('utf-8')) if src.exists() else default_catalog()
    for f in sorted(DATA.glob('POD-Batch-*/batch.json')):
        batch=json.loads(f.read_text('utf-8'))
        if batch["status"]=="running":
            batch.update(status="error",error="上次运行被中断，请重新创建任务。")
            save_batch(batch)
        BATCHES[batch["id"]]=batch

def image_path(pid):
    if pid in TOPICS: return ASSETS/(pid+'.png')
    if re.fullmatch('d[0-9a-f]{8}',pid): return DATA/(pid+'.png')
    raise ValueError("图案编号无效")

def find(rows,key):
    result=next((r for r in rows if r["id"]==key),None)
    if result is None: raise ValueError("找不到对应记录")
    return result

def record_summary(b):
    keys=['id','name','created','total','count','done','stage','status','online','sites','error']
    info={key:b[key] for key in keys}
    info['approved']=sum(r['status']=='approved' for r in b['items'])
    info['passed']=sum(r.get('decision')=='pass' for r in b['items'])
    info['blocked']=sum(r['status'] in ('fix','risk') for r in b['items'])
    return info

def state():
    return dict(CAT,templates=CAT.get('templates',visualplan.TEMPLATES),sites=SITES,online=engine.online_available(),model=os.getenv('POD_MODEL','gpt-4.1-mini'),
                batches=[record_summary(b) for b in reversed(list(BATCHES.values()))],nextId=next_id())

def next_id():
    return 'POD-Batch-%03d'%(max([0]+[int(i.rsplit('-',1)[1]) for i in BATCHES])+1)

def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def safety(r,b):
    path=DATA/b['id']/(r['sku']+'.png')
    if not path.is_file() or digest(path)!=r['sha256']:
        return "商品图已缺失或被修改，请重新合成"
    if r['sku']!=sku_for(r["pattern"],r["product"]) or r["id"]!=r["sku"]+'-'+r['site']:
        return "SKU、图案、商品或站点不匹配"
    if not r['pattern'].get('license','').strip():
        return "缺少图案授权记录，请在素材库补充并重新创建任务"
    return ''

def sku_for(pattern,product):
    return "POD-"+pattern['id'].upper()+'-'+product['id'].upper()

def inspect(r,b):
    issues=engine.review(r['pattern'],r['product'],r['site'],b['words'],r['analysis'],r['copy'],b['online'])
    issues.extend(guard.classify(r))
    guard.mark(r)
    if r.get('printIssue'):
        issues.append(dict(field='印花比对',message=r['printIssue'],level='fix'))
    reason=safety(r,b)
    if reason: issues.append(dict(field="素材检查",message=reason,level="risk"))
    levels={x['level'] for x in issues}
    r.update(issues=issues,status='risk' if 'risk' in levels else 'fix' if 'fix' in levels else 'pending',approvedAt='')

def content_for(b,p,q,site,a,rev=0):
    sample=ASSETS/"sample.json"
    if not b["online"] and rev==0 and site=="US" and p['id'] in TOPICS and q in PRODUCTS and b["words"]==default_words() and sample.exists():
        return json.loads(sample.read_text('utf-8'))[p['id']][q['id']],"AI 示例文案"
    return engine.generate(p,q,site,b['words'],a,b['online'],rev),("在线 AI" if b["online"] else "本地规则")

def run_job(b,patterns,products):
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(engine.analyze,p,image_path(p['id']),b['online']):p for p in patterns}
            analysis={}
            for f in as_completed(futures):
                p=futures[f]
                analysis[p['id']]=f.result()
                with LOCK: b["stage"]=f"分析图案 · {len(analysis)} / {len(patterns)}"
            with LOCK: b["stage"]="合成商品图与生成文案"
            jobs=[]; photos={}
            for p in patterns:
                for q in products:
                    sku=sku_for(p,q)
                    photos[sku]=pool.submit(mockup.render,image_path(p['id']),q['id'],DATA/b['id']/(sku+'.png'),1.0)
                    for s in b['sites']:
                        a=analysis[p['id']]
                        r=dict(id=sku+'-'+s,sku=sku,site=s,pattern=p,product=q,analysis=a,revision=0,scale=1.0)
                        jobs.append((r,pool.submit(content_for,b,p,q,s,a)))
            checks=[]; dimensions={}
            for r,f in jobs:
                sku=r['sku']
                r["copy"],r["source"]=f.result()
                r['printIssue']=photos[sku].result()
                if sku not in dimensions: dimensions[sku]=mockup.info(DATA/b['id']/(sku+'.png'))
                r['imageInfo']=dimensions[sku]
                r['sha256']=digest(DATA/b['id']/(sku+'.png'))
                checks.append(pool.submit(inspect,r,b))
                with LOCK: b['done']+=1
            with LOCK: b['stage']='核对商品事实、图片与 SKU'
            for f in as_completed(checks):
                f.result()
                with LOCK: b['done']+=1
        with LOCK:
            b.update(items=[r for r,f in jobs],status='ready',stage="生成完成")
            save_batch(b)
    except Exception as err:
        with LOCK:
            b.update(status='error',stage="生成失败",error=error_msg(err))
            save_batch(b)

def error_msg(e):
    message=str(e)[:280]
    key=os.getenv('OPENAI_API_KEY')
    if key: message=message.replace(key,'***')
    return message or "生成失败，请检查输入和模型配置"

def create(d):
    patterns=[find(CAT["patterns"],i) for i in dict.fromkeys(d["patterns"])]
    products=[find(CAT["products"],i) for i in dict.fromkeys(d["products"])]
    sites=list(dict.fromkeys(d["sites"]))
    if not patterns or not products or not sites or not set(sites)<=set(SITES): raise ValueError("请选择图案、商品与站点")
    online=bool(d.get("online"))
    if online and not engine.online_available(): raise ValueError("请先配置 API 密钥并重启")
    count=len(patterns)*len(products)
    if count*len(sites)>120: raise ValueError("单批最多 120 条 Listing")
    if sum(b['status']=='running' for b in BATCHES.values())>=2: raise ValueError("已有两个任务在运行，请稍后重试")
    bid=next_id()
    b=dict(id=bid,name=str(d.get("name","")).strip()[:50] or bid,created=stamp(),sites=sites,online=online,count=count,
           total=count*len(sites),done=0,stage='分析图案',error='',items=[],status="running",words=CAT["words"],
           templates=CAT.get('templates',visualplan.TEMPLATES))
    (DATA/bid).mkdir(exist_ok=True)
    BATCHES[bid]=b
    save_batch(b)
    QUEUE.submit(run_job,b,patterns,products)
    return dict(id=bid)

def import_data(d):
    kind=d["kind"]
    if kind in ("words","products"):
        items=load_table(base64.b64decode(d['data']),d['name'],kind,CAT)
        CAT[kind]=items
        save(DATA/'catalog.json',CAT)
        return dict(count=len(items))
    if kind!='patterns': raise ValueError("资料类型无效")
    files=[]
    for f in d['files']:
        data=base64.b64decode(f['data'])
        if f["name"].lower().endswith('.zip'):
            with check_zip(data) as z:
                for info in z.infolist():
                    if info.filename.lower().endswith(('.png','.jpg','.jpeg','.webp')) and not info.filename.startswith('__MACOSX/'):
                        files.append((Path(info.filename).stem,z.read(info)))
        else: files.append((Path(f['name']).stem,data))
    if not 1<=len(files)<=20: raise ValueError("请选择 1 至 20 张 PNG、JPEG 或 WebP 图案")
    fresh=[]
    for name,data in files:
        with Image.open(io.BytesIO(data),formats=["PNG","JPEG","WEBP"]) as im:
            if im.width*im.height>24000000 or min(im.size)<32: raise ValueError("图片应至少 32 像素，且不超过 2400 万像素")
            im=ImageOps.exif_transpose(im).convert('RGBA')
            if not im.getbbox(): raise ValueError("图案不能为空")
            im.thumbnail((2400,2400),Image.Resampling.LANCZOS)
            pid='d'+hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest()[:8]
            if any(p['id']==pid for p in CAT['patterns']+fresh): continue
            im.save(image_path(pid))
            p=dict(id=pid,name=name[:32] or pid,license=str(d.get('license','')).strip()[:120])
            p["analysis"]=engine.analyze(p,image_path(pid),False)
            fresh.append(p)
    CAT['patterns'].extend(fresh)
    save(DATA/'catalog.json',CAT)
    return dict(count=len(fresh),ids=[p['id'] for p in fresh])

def ready(d):
    b=BATCHES[d['batch']]
    if b["status"]!="ready": raise ValueError("批次尚未完成")
    if b["id"] in BUSY: raise ValueError("正在保存当前批次，请稍后重试")
    return b

def edit(d):
    with LOCK:
        b=ready(d)
        r=find(b['items'],d['id'])
        BUSY.add(b['id'])
    try:
        # Never expose a half-written record or approve text that has changed.
        new=dict(r)
        if d['action']=='config':
            new['config']=planning.settings(d['config'])
        elif d['action']=='copy':
            new['revision']+=1
            new['copy'],new['source']=content_for(b,r['pattern'],r['product'],r['site'],r['analysis'],new['revision'])
        elif d['action']=='save':
            c=d["copy"]
            if not isinstance(c['bullets'],list) or len(c['bullets'])!=5 or not isinstance(c["keywords"],list) or len(c["keywords"])>40:
                raise ValueError("请填写五条卖点，关键词最多 40 个")
            if not all(isinstance(x,str) and len(x)<=3000 for x in [c['title'],c['search'],c['description'],*c['bullets'],*c["keywords"]]):
                raise ValueError("文案格式错误或超长")
            new.update(copy={k:c[k] for k in ['title','bullets','description','search','keywords']},source='人工编辑')
        elif d['action']=='image':
            scale=float(d['scale'])
            if scale not in (.75,.85,1.0,1.1): raise ValueError("印花比例无效")
            folder=DATA/b['id']
            dst=folder/(r['sku']+'.png')
            tmp=folder/'new.png'
            issue=mockup.render(image_path(r["pattern"]["id"]),r['product']['id'],tmp,scale)
            sha=digest(tmp)
            measures=mockup.info(tmp)
            with LOCK:
                os.replace(tmp,dst)
                for sibling in b['items']:
                    if sibling['sku']==r['sku']:
                        sibling.update(sha256=sha,scale=scale,approvedAt='',printIssue=issue)
                        sibling["imageInfo"]=measures
                        guard.mark(sibling)
                        checks=[x for x in sibling['issues'] if x['field']!='印花比对']
                        if issue: checks.append(dict(field='印花比对',message=issue,level='fix'))
                        levels={x['level'] for x in checks}
                        sibling.update(issues=checks,status='risk' if 'risk' in levels else 'fix' if 'fix' in levels else 'pending')
                save_batch(b)
                return {"ok":True}
        else: raise ValueError("操作无效")
        inspect(new,b)
        with LOCK:
            r.update(new)
            save_batch(b)
        return dict(ok=True)
    finally:
        with LOCK: BUSY.discard(b['id'])

def post(path,d):
    if path=='/api/edit': return edit(d)
    with LOCK:
        if path=='/api/create': return create(d)
        if path=='/api/templates':
            templates={}
            for k in visualplan.TEMPLATES:
                labels=d['templates'][k]
                if len(labels)!=7 or not all(isinstance(v,str) and 0<len(v.strip())<=24 for v in labels):
                    raise ValueError("每个模板需填写七个位置，每格 1 至 24 字")
                templates[k]=[v.strip() for v in labels]
            CAT['templates']=templates
            save(DATA/'catalog.json',CAT)
            return dict(ok=True)
        if path=='/api/final':
            b=ready(d)
            r=find(b['items'],d['id'])
            if d.get("token")!=guard.signature(r): raise ValueError('记录已变更，请刷新后重新核对')
            flags=[int(i) for i in d.get('flags',[]) if i in range(6)]
            note=str(d.get("note","")).strip()[:400]
            if d['decision']=='pass':
                if flags or r['status'] not in ('pending','approved') or safety(r,b) or any(i['level']!='info' for i in r['issues']):
                    raise ValueError("请先处理高风险、标记项和待修改问题")
                r.update(status='approved',approvedAt=stamp())
            elif d['decision']=='reject':
                r.update(status='risk' if flags or r['status']=='risk' else 'fix',approvedAt='')
                if not note: note="请重新核对图案与文案"
            else: raise ValueError('请选择通过或退回')
            guard.mark(r,d['decision'],note,flags,stamp())
            b.setdefault('decisions',[]).append([r['id'],r['decisionTime'],r['decision'],note,[guard.CHECKS[i][0] for i in flags]])
            save_batch(b)
            return dict(ok=True)
        if path=='/api/import': return import_data(d)
        if path=='/api/license':
            p=find(CAT['patterns'],d['id'])
            if p["id"] in TOPICS: raise ValueError("示例授权不可修改")
            # Replace the object so old batches keep their original authorization.
            CAT['patterns']=[dict(i,license=d['license'].strip()[:120]) if i==p else i for i in CAT['patterns']]
            save(DATA/'catalog.json',CAT)
            return dict(ok=True)
        if path=='/api/approve':
            b=ready(d)
            records=[find(b['items'],i) for i in set(d['ids'])]
            if not records or any(r['status']!='pending' or safety(r,b) for r in records): raise ValueError("只能确认通过检查的待确认条目")
            for r in records: r.update(status='approved',approvedAt=stamp())
            save_batch(b)
            return dict(count=len(records))
    raise ValueError("未知接口")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def respond(self,data,kind='application/json; charset=utf-8',filename=None,status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","private, max-age=1800" if kind.startswith("image") else "no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; object-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'")
        if filename: self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(filename))
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        host=self.headers.get('Host')
        if host not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)): return False
        return self.headers.get('Origin','http://'+host)=='http://'+host

    def do_POST(self):
        if not self.valid() or self.headers.get_content_type()!="application/json": return self.respond(dict(error="不允许的来源"),status=403)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<36000000: raise ValueError("请求过大，文件总大小请控制在 25 MB 以内")
            data=json.loads(self.rfile.read(n))
            self.respond(post(self.path,data))
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception as e: self.respond(dict(error=error_msg(e)),status=400)

    def do_GET(self):
        if not self.valid(): return self.respond({},status=403)
        try:
            url=urlparse(self.path)
            path=unquote(url.path)
            args={k:v[0] for k,v in parse_qs(url.query).items()}
            if path=='/': path='/index.html'
            if path in ('/index.html','/style.css','/icons.js','/app.js','/logo.svg','/tools.js','/tools.css'):
                kind={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml'}[Path(path).suffix]
                return self.respond((WEB/path[1:]).read_bytes(),kind)
            if path=='/api/state':
                with LOCK: return self.respond(state())
            if path=='/api/batch':
                with LOCK:
                    b=BATCHES[args['id']]
                    return self.respond(dict(**record_summary(b),items=b['items'],decisions=b.get('decisions',[])))
            if path=='/api/art':
                key=args['id']
                img=ASSETS/(key+'.png') if key in {p['id'] for p in PRODUCTS} else image_path(key)
                return self.respond(mockup.thumb(img),'image/png')
            if path=='/api/preview':
                return self.respond(mockup.preview(image_path(args["pattern"]),args["product"],args.get('size','sm')),'image/jpeg')
            if path=='/api/image':
                b=BATCHES[args['batch']]
                r=find(b['items'],args['id'])
                img=DATA/b["id"]/(r['sku']+'.png')
                if args.get('small'): return self.respond(mockup.thumb(img,r['sha256']),'image/png')
                return self.respond(img.read_bytes(),'image/png')
            if path=='/api/table' and args['kind'] in ('products','words'):
                return self.respond(packaging_io.catalog_excel(CAT,args['kind']),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',args['kind']+'.xlsx')
            if path in ('/api/plan','/api/plus'):
                b=ready(args)
                r=find(b['items'],args['id'])
                if path=='/api/plus':
                    html=planning.plus(r,DATA/b['id']/(r['sku']+'.png'),image_path(r['pattern']['id']))
                else:
                    sections=planning.build(r,b['templates'][r['product']['id']])
                    if not args.get('download'):return self.respond(sections)
                    html=planning.document(r,sections)
                return self.respond(html.encode('utf-8'),'text/html; charset=utf-8',r['id']+'-'+path[5:]+'.html' if args.get('download') else None)
            if path=='/api/export':
                fmt=args['fmt']
                if fmt not in ('all','images','xlsx'): raise ValueError("不支持的导出类型")
                with LOCK:
                    b=ready(args)
                    items=[r for r in b['items'] if r['status']=='approved' and r.get('decision')=='pass' and r['token']==guard.signature(r)]
                    if not items: raise ValueError("请在导出中心逐条审查并勾选通过")
                    for r in items:
                        problem=safety(r,b)
                        if problem: raise ValueError(problem)
                    out=packaging_io.package(b,items,DATA/b["id"],fmt)
                ext={'xlsx':'.xlsx','images':'-Images.zip','all':'.zip'}[fmt]
                kind='application/zip' if fmt!='xlsx' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                return self.respond(out,kind,b['id']+ext)
            self.respond(dict(error="资源不存在"),status=404)
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception as e: self.respond(dict(error=error_msg(e)),status=400)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=18786)
    p.add_argument('--open',action='store_true')
    args=p.parse_args()
    init()
    addr='http://127.0.0.1:'+str(args.port)+'/'
    try:
        server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        if args.open:
            from urllib.request import urlopen
            with urlopen(addr+'api/state',timeout=3) as r:
                if 'nextId' in json.load(r):
                    webbrowser.open(addr)
                    sys.exit()
        raise
    print('POD Studio   '+addr+'   |   Ctrl+C to stop',flush=True)
    if args.open: Timer(.4,webbrowser.open,args=[addr]).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

