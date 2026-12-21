from html import escape
from io import BytesIO
import json,base64,re
from PIL import Image
import mockup,wordplan,visualplan

def settings(raw):
    def txt(value,n=120):
        return str(value or '').strip()[:n]
    def integer(k,default,m):
        return max(1,min(m,int(raw.get(k) or default)))
    result={k:txt(raw.get(k)) for k in ['brand','spec','tone','scene']}
    result['reference']={k:txt(raw.get('reference',{}).get(k)) for k in ['material','size','color','style']}
    result['limit']=integer('limit',200,200)
    result['max_repeat']=integer('max_repeat',3,30)
    result['st_limit']=integer('st_limit',249,249)
    result['competitor']=txt(raw.get('competitor'),2800)
    for key,n in [('pains',5),('points',3),('blocked',60)]:
        result[key]=[txt(x,175) for x in raw.get(key,[])[:n] if txt(x)]
    result['terms']=[]
    for kw in raw.get("terms",[])[:80]:
        if not txt(kw.get("word")):continue
        v=kw.get("volume")
        if v is not None and (not str(v).isdecimal() or len(str(v))>12):
            raise ValueError("搜索量请填非负整数或留空")
        result['terms'].append(dict(word=txt(kw["word"]),volume=None if v is None else int(v)))
    return result

def build(r,slots):
    config=r.get('config') or settings({})
    result=wordplan.plan(r,config)
    sections=wordplan.render(r,config,result)
    sections.update(visualplan.render(r,config,slots,r['imageInfo']))
    return dict(html=sections,titles=[t['title'] for t in result['titles']],bullets=result['bullets'],st=result['st'],recommended=result['recommended'])

def uri(path,art=False):
    with Image.open(path) as img:
        img.thumbnail((840,840),Image.Resampling.LANCZOS)
        buf=BytesIO()
        img.save(buf,'PNG' if art else 'JPEG',quality=93)
    return 'data:image/'+('png' if art else 'jpeg')+';base64,'+base64.b64encode(buf.getvalue()).decode()

def plus(r,photo,art):
    import aplus
    return aplus.render(r,r.get('config') or settings({}),uri(photo),uri(art,True))

def document(r,info):
    labels={'title-forge':'标题生成','bullet-writer':'五点描述','keyword-layout':'关键词布局','main-image':'主图规划','sub-image':'附图与场景','video-script':'视频分镜'}
    parts=['<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+escape(r['id'])+'</title>',
        '<style>body{max-width:1020px;margin:30px auto;padding:20px;font:15px/1.7 system-ui;color:#183242}h2{margin-top:50px;border-bottom:2px solid #f0672a;padding-bottom:12px}h3,summary{margin:14px 0;font-weight:600}p{overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #ddd;padding:9px;text-align:left}th,.note{background:#f4f5f7;padding:12px}.table-wrap{overflow:auto}.warn{color:#a54c1e}button{display:none}summary{cursor:pointer}@media print{.table-wrap{overflow:visible}table{font-size:11px}tr{break-inside:avoid}}</style><body>',
        '<h1>POD Studio · '+escape(r['id'])+'</h1><p>'+escape(r['copy']['title'])+'</p><p>内部策划草稿，候选方案和提示词需另行核实。商用前复核授权与平台要求。</p>']
    for k,label in labels.items():
        parts+=['<h2>'+label+'</h2>',info['html'][k].replace('<details>','<details open>')]
    return ''.join(parts)+'</body></html>'
