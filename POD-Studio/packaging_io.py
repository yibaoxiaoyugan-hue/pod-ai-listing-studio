"""Generate reviewable, typed Excel data and ZIP packages in memory."""
import io, zipfile, unicodedata, math
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

def table(book,name,columns,rows):
    sheet=book.create_sheet(name)
    sheet.sheet_view.showGridLines=False
    sheet.freeze_panes="B2"
    sheet.sheet_properties.pageSetUpPr.fitToPage=True
    sheet.page_setup.orientation="landscape"
    sheet.page_setup.fitToWidth=1
    sheet.page_setup.fitToHeight=0
    sheet.sheet_properties.tabColor="F86B38"
    for i,(_,width) in enumerate(columns,1):
        sheet.column_dimensions[get_column_letter(i)].width=width
    for n,values in enumerate([[c[0] for c in columns],*rows],1):
        lines=1
        for i,val in enumerate(values,1):
            s=ILLEGAL_CHARACTERS_RE.sub('',str(val))
            cell=sheet.cell(n,i,s)
            cell.data_type='s' # imported titles are always literal strings, never formulas
            cell.font=Font(name="Microsoft YaHei",size=10,b=True if n==1 else False,color="FFFFFF" if n==1 else "233141")
            cell.fill=PatternFill("solid",fgColor="273345" if n==1 else ("F2F5F9" if n%2 else "FFFFFF"))
            cell.alignment=Alignment(wrap_text=True,vertical="center",horizontal="left",indent=1)
            width=columns[i-1][1]
            units=sum(2 if unicodedata.east_asian_width(x) in ('W','F') else 1 for x in s)
            lines=max(lines,math.ceil(units*1.18/(width-4))+s.count('\n'))
        sheet.row_dimensions[n].height=30 if n==1 else min(405,12+lines*19)
    sheet.auto_filter.ref=sheet.dimensions
    return sheet

def excel(sheets):
    book=Workbook()
    book.remove(book.active)
    for args in sheets: table(book,*args)
    buff=io.BytesIO()
    book.save(buff)
    return buff.getvalue()

def catalog_excel(c,kind):
    fields=(dict(id=15,name=20,material=26,size=25,color=18) if kind=='products'
            else dict(product=18,pattern=18,site=15,word=44))
    return excel([("商品资料" if kind=="products" else "关键词",list(fields.items()),[[r[k] for k in fields] for r in c[kind]])])

def sheets_for(b,items):
    common=[('SKU',23),('站点',12)]
    data=[]; keys=[]; report=[]; listings={}
    for r in items:
        p=r['product']; art=r['pattern']; c=r['copy']; ids=[r["sku"],r["site"]]
        path=f"Images/{r['sku']}/main.png"
        data.append(ids+[p['id'],p['name'],p['material'],p['size'],p['color'],art['id'],art['name'],art['license'],path])
        keys.append(ids+['\n'.join(c['keywords']),c['search']])
        report.append(ids+['终审通过',r['decisionTime'],r['source'],r["sha256"],'\n'.join(x['message'] for x in r['issues']) or "程序检查通过","演示检查，商用需复核授权、品类与站点规则",r["decisionNote"],"、".join(x['name'] for x in r['ip']),"\n".join(str(t[1])+" "+("退回" if t[2]=="reject" else "通过")+" "+"、".join(t[4])+" "+t[3] for t in b.get("decisions",[]) if t[0]==r['id'])])
        listings.setdefault(r["site"],[]).append(ids+[c["title"],*c["bullets"],c["description"],c['search'],p['material'],p['size'],p['color'],path])
    facts=("商品资料",common+[("模板",13),("商品名称",19),("面料",24),("尺寸",25),("颜色",15),("图案编号",18),("图案",21),("授权备注",30),("图片路径",46)],data)
    words=("Keywords",common+[("目标关键词",42),("Search terms",60)],keys)
    audit=("质量审核",common+[("状态",14),("确认时间",25),("文案来源",29),("图片 SHA-256",42),("审核结果",38),("说明",40),("终审备注",35),("人工复核范围",42),("终审记录",56)],report)
    copycols=common+[("Title",54)]+[(f"Bullet {i}",44) for i in range(1,6)]+[("Description",70),("Search terms",52),("Material",22),("Size",25),("Color",17),("Image",46)]
    market=[(s+"-Listing",copycols,rows) for s,rows in listings.items()]
    return [*market,facts,words,audit]

def package(batch,items,folder,fmt):
    sheets=sheets_for(batch,items)
    if fmt=="xlsx": return excel(sheets)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        prefix=batch['id']+"/" if fmt=='all' else ""
        if fmt=='all':
            for s in sheets:
                z.writestr(prefix+("Amazon/" if s[0].endswith('-Listing') else "")+s[0]+".xlsx",excel([s]))
        for sku in dict.fromkeys(r['sku'] for r in items):
            z.write(folder/(sku+'.png'),prefix+f"Images/{sku}/main.png")
    return buf.getvalue()
