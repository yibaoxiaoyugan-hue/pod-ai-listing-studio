"""Demo triage. An empty alert list is not a licence or a legal conclusion."""
import re, json, hashlib, unicodedata
from difflib import SequenceMatcher
from engine import _BRANDS

CHECKS=[
    ("商标","核对图案及文字中的 Logo、品牌名、注册标语和关键词，留存目标市场授权。"),
    ("版权","核对插画来源、动漫角色、电影人物和二创权利，确认允许印刷。"),
    ("外观设计专利","对照商品外观、轮廓和结构，按销售地区检索或交专业人员核验。"),
    ("肖像及姓名权","核实可识别人物、明星或运动员姓名、肖像及商业使用许可。"),
    ("素材授权","核实图片、字体和模板的授权范围，明确允许 POD 印制、转售与目标市场。"),
    ("Listing 文案","检查标题、五点、描述与搜索词，去除未经授权的品牌及复制的竞品表述。")
]
def signature(r):
    blob=[r['id'],r["sha256"],r["copy"],r.get("config",{}),r.get("ip",[]),r.get("decision",'')]
    return hashlib.sha256(json.dumps(blob,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:18]

def mark(r,decision="",note="",flags=None,when=""):
    r.update(decision=decision,decisionNote=note,flags=flags or [],decisionTime=when)
    r["token"]=signature(r)

def classify(r):
    config=r.get('config',{})
    c=r["copy"]
    parts=[c["title"],*c["bullets"],c["description"],*c["keywords"],c["search"]]
    text=unicodedata.normalize("NFKC","\n".join(parts))
    design=" ".join([r["pattern"]["name"],r['analysis']['theme'],*r['analysis']['tags']])
    all_text='\n'.join([design,text,config.get('brand','')])
    alerts=[""]*6
    hits=_BRANDS.search(all_text) or re.search(r"just do it|impossible is nothing|think different|三叶草标志|品牌标志",all_text,re.I)
    if hits: alerts[0]=f"需核实标识或用语「{hits[0]}」"
    for term in config.get("blocked",[]):
        if term and term.casefold() in all_text.casefold(): alerts[0]="命中自定义风险词「"+term+"」"
    if re.search(r"mickey|pikachu|doraemon|naruto|totoro|spider[- ]?man|batman|snoopy|iron man|海贼王|哆啦A梦|皮卡丘|龙猫|史努比|蜘蛛侠|米奇|火影忍者",all_text,re.I):
        alerts[1]="出现知名角色或作品名称，核对原图及衍生品许可"
    if re.search(r"高仿|复刻同款|专利同款|一比一仿|replica|knockoff|copycat design",all_text,re.I):alerts[2]="发现外观仿制相关表述"
    if re.search(r"Taylor Swift|LeBron James|Kobe Bryant|Cristiano Ronaldo|Lionel Messi|Michael Jordan|Beyoncé|梅西|周杰伦|泰勒斯威夫特|科比|肖像照|明星同款",all_text,re.I):
        alerts[3]="发现姓名或肖像相关表述，需核对商业使用许可"
    lic=r["pattern"].get("license","").strip()
    if not lic or re.search(r"个人使用|不可商用|禁止商用|禁止印刷|仅供学习|不允许|禁止转售|未授权|无授权|personal use|non.?commercial|no (?:resale|pod)|禁止POD",lic,re.I):
        alerts[4]="缺少授权记录或记录中存在使用限制，请更换素材或补充凭证后重建批次"
    ref=config.get("competitor","")
    if _BRANDS.search(text): alerts[5]="文案或搜索词中出现品牌风险词"
    if ref:
        short=lambda x: re.sub(r'\W+', '', x.casefold())
        if any(SequenceMatcher(None,short(p),short(ref),autojunk=False).find_longest_match().size>=26 for p in parts if len(p)>=26):
            alerts[5]="与提供的竞品文案出现连续 26 个以上相同字符，请核查并改写"
    r['ip']=[dict(name=n,hint=h,alert=a) for (n,h),a in zip(CHECKS,alerts)]
    issues=[dict(field=CHECKS[i][0],level='risk',message=a) for i,a in enumerate(alerts) if a]
    if len(c["title"])>config.get('limit',200): issues.append(dict(field='标题长度',level='fix',message='超出本条设置的标题上限'))
    if len(c["search"].encode())>config.get('st_limit',249):issues.append(dict(field='搜索词',level='fix',message='超出本条设置的字节上限'))
    if any(len(s)>200 for s in c['bullets']):issues.append(dict(field='五点描述',level='fix',message='每条卖点请控制在 200 字符内'))
    if re.search(r"[\U0001F000-\U0001FAFF]|\b(?:best|ultimate|guarantee|guaranteed|perfect|cheapest)\b",c["title"],re.I):
        issues.append(dict(field='标题格式',level='fix',message='请移除表情、促销或主观夸大表述'))
    return issues
