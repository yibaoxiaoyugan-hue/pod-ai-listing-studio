"""Starter catalog and first-sheet import for the local demo."""
from pathlib import Path
import csv, io, json, zipfile
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
SITES = {"US": "美国站", "JP": "日本站", "DE": "德国站", "UK": "英国站"}
PRODUCTS = [
    dict(id="tote",name="帆布包",material="Cotton canvas",size="38 × 42 cm",color="Natural"),
    dict(id="pack",name="双肩背包",material="Polyester",size="30 × 15 × 42 cm",color="Ivory"),
    dict(id="tee",name="T 恤",material="Cotton",size="M",color="White"),
]
TOPICS = {"floral":"植物花卉", "geo":"复古几何", "cat":"可爱猫咪"}
KEYS = {
    "US": (["canvas tote bag","everyday backpack","cotton t-shirt"],["floral","retro geometric","black cat"]),
    "UK": (["canvas shopper bag","casual rucksack","cotton T-shirt"],["botanical","retro geometric","black cat"]),
    "JP": (["キャンバストートバッグ","デイパック","コットンTシャツ"],["花柄","レトロ幾何学柄","黒猫"]),
    "DE": (["Stofftasche","Freizeitrucksack","Baumwollshirt"],["Blumenmuster","Retro-Geometrie","schwarze Katze"]),
}
def default_words():
    terms=[]
    for site,(items,topics) in KEYS.items():
        for prod,word in zip(PRODUCTS,items):
            pid=prod['id']
            terms.append(dict(product=pid,pattern="*",site=site,word=word))
            for pat,tag in zip(TOPICS,topics):
                if site=="DE": combo=word+" "+tag
                elif site=="JP": combo=tag+word
                else:
                    nouns={"tote":"tote bag","pack":"backpack","tee":"t-shirt"}
                    combo=tag+" "+nouns[pid]
                terms.append(dict(product=pid,pattern=pat,site=site,word=combo))
        for pat,tag in zip(TOPICS,topics):
            terms.append(dict(product="*",pattern=pat,site=site,word=tag))
    return terms

def default_catalog():
    data = json.loads((ASSETS/"analysis.json").read_text("utf-8"))
    return dict(patterns=[dict(id=k,name=v,analysis=data[k],license="示例素材 · 仅供演示") for k,v in TOPICS.items()],
                products=PRODUCTS,words=default_words())

def check_zip(data):
    z=zipfile.ZipFile(io.BytesIO(data))
    if len(z.infolist())>300 or sum(i.file_size for i in z.infolist())>50000000:
        raise ValueError("压缩包解压后过大，或文件数量过多")
    return z

def load_table(data, name, kind, catalog):
    if name.lower().endswith('.csv'):
        try: raw=data.decode("utf-8-sig")
        except UnicodeDecodeError: raw=data.decode("gb18030")
        rows=csv.reader(io.StringIO(raw))
    elif name.lower().endswith('.xlsx'):
        check_zip(data).close()
        book=load_workbook(io.BytesIO(data), read_only=True,data_only=True,keep_links=False)
        rows=book.active.iter_rows(values_only=True, max_col=12)
    else: raise ValueError("请上传 .xlsx 或 .csv")
    fields=(['id','name','material','size','color'] if kind=="products" else ['product','pattern','site','word'])
    header=[str(x).strip().lower() for x in next(rows, [])]
    if not set(fields)<=set(header): raise ValueError("请使用示例表头 "+", ".join(fields))
    out=[]; seen=set()
    pids={p["id"] for p in PRODUCTS}
    designs={p["id"] for p in catalog["patterns"]}
    for num,row in enumerate(rows,2):
        if num>5001: raise ValueError("每次最多导入 5000 行")
        if not any(v is not None and str(v).strip() for v in row): continue
        r={key:str(row[header.index(key)] or "").strip() if header.index(key)<len(row) else "" for key in fields}
        if not all(r.values()) or any(len(v)>100 for v in r.values()): raise ValueError(f"第 {num} 行有空值或内容过长")
        if kind=="products":
            if r["id"] not in pids or r["id"] in seen: raise ValueError(f"第 {num} 行模板 id 重复或不存在")
            # Each ID is bound to a fixed photograph. Don't label a white blank as a different colour.
            base=next(p for p in PRODUCTS if p['id']==r['id'])
            if r['color'].lower()!=base['color'].lower() or r['name']!=base['name']:
                raise ValueError(f"第 {num} 行的商品名和颜色须与内置底图相符")
            seen.add(r["id"])
        else:
            r["site"]=r["site"].upper()
            r["word"]=" ".join(r["word"].split())
            if r["site"] not in {*SITES,"*"} or r["pattern"] not in {*designs,"*"} or r["product"] not in {*pids,"*"}:
                raise ValueError(f"第 {num} 行站点、图案或商品编号无效")
            key=tuple(v.casefold() for v in r.values())
            if key in seen: continue
            seen.add(key)
        out.append(r)
    if not out: raise ValueError("表中没有可导入的数据")
    if kind=="products":
        updates={p["id"]:p for p in out}
        return [updates.get(p["id"],p) for p in catalog["products"]]
    return out
