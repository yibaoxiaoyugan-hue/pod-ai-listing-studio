"""Deterministic image briefs and a bilingual storyboard. No generated media or remote calls."""
from html import escape
from math import isfinite
import re


def _text(value):
    return str(value or "").strip()


def _e(value):
    return escape(str(value), quote=True)


def _p(text, kind=""):
    attr = f' class="{kind}"' if kind in ("note", "ok", "warn") else ""
    return f"<p{attr}>{_e(text)}</p>"


def _table(headers, rows):
    head = "".join(f"<th>{_e(value)}</th>" for value in headers)
    body = "".join("<tr>" + "".join(f"<td>{_e(value)}</td>" for value in row) + "</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _prompt(text, title="English prompt"):
    return f'<details><summary>{_e(title)}</summary><p lang="en">{_e(text)}</p></details>'


def _num(value):
    try:
        x = float(value)
        if isfinite(x):
            return x
    except (TypeError, ValueError):
        pass
    return None


def _context(r, config):
    product, art = r["product"], r["pattern"]
    analysis = r.get("analysis") or art.get("analysis") or {}
    pid = product["id"]
    us_name = _text((analysis.get("names") or {}).get("US"))
    # A custom filename is not approved shopper-facing text. Keep it out of
    # proposed captions and prompt text even when it resembles an English title.
    demo = art.get("id") in {"floral","geo","cat"}
    return dict(
        pid=pid,
        sku=_text(r.get("sku")) or pid,
        product=_text(product["name"]),
        pattern=_text(analysis.get("theme")) or art["name"],
        style=_text(analysis.get("style")),
        motif=us_name if demo and us_name and us_name.isascii() else "The Print Up Close",
        art_caption=_text(analysis.get("theme"))[:24] if demo else "近看印花",
        audience=_text(analysis.get("audience")),
        colors="、".join(analysis.get("colors", [])),
        brand=_text(config.get("brand")),
        tone=_text(config.get("tone")),
        scene=_text(config.get("scene")),
        reference=config.get("reference") or {},
        material=_text(product.get("material")),
        color=_text(product.get("color")),
        size=_text(product.get("size")),
    )

# Each position is a repeatable brief. Titles are copied per job so users can rename
# them without changing the product facts, placement restrictions or model inputs.
TEMPLATES = {
    "tote": ["商品主图", "印花展示", "正反面展示", "材质与缝线", "尺寸容量", "购物场景", "赠礼场景"],
    "pack": ["商品主图", "印花展示", "多角度", "功能与材质", "尺寸容量", "出行场景", "赠礼场景"],
    "tee": ["商品主图", "印花展示", "模特上身", "面料细节", "尺码表", "穿搭场景", "风格展示"],
    "mug": ["商品主图", "印花展示", "多角度", "杯身与杯柄", "尺寸容量", "饮用场景", "赠礼场景"],
}

_NOUN = {"tote": "tote bag", "pack": "backpack", "tee": "T-shirt", "mug": "mug"}
_MATERIAL = {"cotton canvas": "棉帆布", "polyester": "聚酯纤维", "cotton": "棉", "ceramic": "陶瓷"}
_COLOR = {"natural": "原色", "white": "白色", "ivory": "象牙白"}
_FACE = {
    "tote": ("正面平视，双提手自然竖起，袋口平行画框", "straight on, with both handles upright and the top edge level",
             "镜头高于袋口约 5°，保持袋身平整", "from five degrees above the top edge with the front panel flat",
             "正面略偏左 8°，不展开侧褶", "eight degrees off center, with no forced gusset or bulge"),
    "pack": ("正面平视，提环完整，前袋居中", "straight on with the top loop fully visible and the front pocket centered",
             "镜头略高 6°，拉链线与前袋清楚分离", "from six degrees above center to separate the zip line from the front pocket",
             "向右偏转 12°，保留前袋完整轮廓", "turned twelve degrees to the right, keeping the full pocket outline in sight"),
    "tee": ("垂直俯拍，平铺正面，领口与下摆对齐", "in an overhead flat lay with neckline and hem aligned",
            "正面垂直悬挂，支撑物完全隐藏", "hanging naturally, straight on, with all supports hidden",
            "垂直俯拍，袖口自然展开，保留轻微下摆褶皱", "directly overhead with sleeves spread naturally and gentle folds near the hem"),
    "mug": ("杯身正面平视，杯柄完整露出", "front on at mid-height with the entire handle in frame",
            "俯视约 10°，仅露出少量杯口", "from ten degrees above center, showing a shallow arc of the rim",
            "绕杯身轻转 12°，杯柄和印花不重叠", "rotated twelve degrees with the handle clear of the print"),
}
_LIGHT = [
    ("左前 45° 大柔光箱，右侧白板回填，脚下轻影", "a large softbox at 45 degrees on the left, white fill on the right, delicate contact shadow", "优先看清完整轮廓和印花，作为对照组"),
    ("顶部大面积漫射光，正面弱补光，抑制高光", "broad diffused overhead light and subtle frontal fill with controlled highlights", "让浅色商品与白底分开，保留表面纹理"),
    ("双侧条形柔光，正前方弱填充，边缘保留层次", "two side strip lights and gentle frontal fill to define the edges", "展示自然立体感，检查小图中印花是否仍清晰"),
]


def _source(c):
    attrs = ", ".join(s for s in (c["color"], c["material"], c["size"]) if s and s.isascii() and len(s) <= 60)
    fact = f" Recorded variant: {attrs}." if attrs else ""
    return (f"Use the attached {c['sku']} {_NOUN[c['pid']]} and matching source artwork ({c['motif']}) as locked references."
            f"{fact} Preserve the actual shape, base color, material, print placement, dimensions and every contour of the design."
            " Do not retype, recolor, mirror or redraw the artwork. Use only supplied views; request a real view if an angle is missing.")


def _brief(c):
    facts = " · ".join(v for v in (c["sku"], c["product"], c["pattern"], c["material"], c["color"], c["size"]) if v)
    notes = [f"{label} {c[key]}" for key, label in (("brand","品牌"),("tone","语气"),("style","图案风格")) if c[key]]
    ref = c["reference"]
    differences = [f"{label} {_text(ref[key])}" for key, label in (("material","材质"),("size","规格"),("color","颜色"),("style","风格"))
                   if _text(ref.get(key)) and _text(ref[key]).casefold() != c[key].casefold()]
    out = _p(facts, "note")
    if notes:
        out += _p(" · ".join(notes))
    if differences:
        out += _p("参考资料另有 " + "、".join(differences) + "。本方案沿用当前 SKU 的资料，请核实差异。", "warn")
    return out


def _checks(info):
    w, h, occ = (_num(info.get(k)) for k in ("width","height","occupancy"))
    if w and h and min(w,h) > 0:
        long = max(w,h)
        pixels = f"{w:g} × {h:g} px"
        size = ("☑ 达标" if long >= 2000 else "☑ 达标，建议补至 2000 px") if long >= 1600 else "□ 不足，请用高清原片重制"
    else:
        pixels, size = "未获取尺寸", "□ 待测"
    valid = occ is not None and 0 < occ <= 100
    occupancy = ("☑ 估算达标，需核准轮廓" if occ >= 85 else "□ 估算不足，调整构图") if valid else "□ 待测"
    white = info.get("white")
    background = "☑ 抽检符合，仍需复查边缘" if white is True else ("□ 抽检未达纯白" if white is False else "□ 待抽检")
    return _table(("当前主图", "实测或待核内容", "核验结果"), [
        ("纯白背景", "四角抽样 RGB (255, 255, 255)", background),
        ("主体占比 ≥ 85%", f"估计 {occ:.2f}%" if valid else "未识别主体", occupancy),
        ("最长边 ≥ 1600 px", pixels, size),
        ("无文字与边框", "只保留实物原有印花", "□ 人工放大检查"),
        ("无水印", "角落及浅色区域", "□ 人工放大检查"),
        ("无配件误导", "销售清单与画面逐项核对", "□ 人工确认"),
        ("无模特且如实呈现", "对照实拍、商品资料与源图", "□ 人工确认"),
    ])


def _main(c, title, info):
    view = _FACE[c["pid"]]
    out = f"<h3>01 · {_e(title)}</h3>" + _brief(c)
    out += _p(f"拍摄要求为{view[0]}。{_LIGHT[0][0]}。画面只放一件在售商品，无模特、额外配件或道具。"
              "建议正方形 2000 × 2000 px，主体长边占 90% 左右，两端各留约 5%，四边不得裁切。背景纯白，按实物校色。")
    out += _checks(info)
    out += _p("四角抽样不能覆盖全部背景。按近白阈值估算主体长边占比时，浅色面料或阴影可能干扰结果。"
              "尺寸按输出文件统计，放大原片不会增加实物细节。下列方案需在成片后逐项核对。", "note")
    for n,(light,illumination,reason) in enumerate(_LIGHT):
        label = ("A · 标准正面","B · 漫射光细节","C · 轮廓与层次")[n]
        angle, framing = view[n*2:n*2+2]
        out += f"<h3>方案 {label}</h3>"
        out += _p(f"{angle}。{light}。无道具或附赠品。{reason}。")
        out += _p("□ 白底 RGB (255, 255, 255)　□ 占比 ≥ 85%　□ 长边 ≥ 1600 px，建议 ≥ 2000 px　"
                  "□ 无附加文字或边框　□ 无水印　□ 无配件误导　□ 无模特　□ 与实物一致", "note")
        out += _prompt(f"Photorealistic ecommerce product photography. {_source(c)} "
                       f"Show exactly one item {framing}. Use studio lighting with {illumination}. "
                       "Pure white background, RGB (255, 255, 255). Center the complete silhouette at 90% of the frame's long edge, "
                       "leaving visible margins. Square 2000 x 2000 pixels, high detail, realistic texture, color accurate. "
                       "No people, hands, props, extra accessories, packaging, overlays, text, added logos, borders or watermarks.",
                       f"方案 {'ABC'[n]} · English prompt")
    out += "<h3>A/B 测试建议</h3>"
    out += _p("如 ASIN 支持 Amazon Manage Your Experiments，先用 A 对照 B 的布光版本，固定 A 的角度、裁切和商品状态。"
              "再沿用胜出布光，仅比较 A 与 C 的构图。每轮保持标题、价格与活动一致，观察转化率和每访客售出件数。"
              "等实验结束并检查不确定性，差异不明确时保留原图。")
    return out

# zh composition, English direction, overlay in two languages, evidence needed, visual role
_ANGLE = {
    "tote": ("正反面各居一半，正对镜头齐底排列。米灰底，无道具。", "Front and back, level and equally scaled, on warm gray. No props.",
             "Front and back", "正面与背面", "取得同款背面实拍再拼图，勿用镜像代替。"),
    "pack": ("正面置左，侧面与背面实拍上下放右。平视浅灰棚拍，无道具。", "Front at left, matched side and back views stacked at right on light gray. Eye level, no props.",
             "A closer look from every side", "换个角度看背包", "补齐实拍角度，勿猜测背带、隔层或侧袋结构。"),
    "tee": ("已授权的成人模特居中正面站立，颈下取景，暖灰背景，无道具。", "Consenting adult model centered, photographed frontally from below the chin. Warm gray wall, no accessories.",
            "The print, worn", "穿上看印花", "留存模特肖像授权，使用实物同码试穿照，不承诺上身效果。"),
    "mug": ("中间正视图，两侧各放实拍转角。浅灰无缝背景，不加杯垫。", "Centered frontal cup with smaller verified rotations on each side. Gray sweep, no coaster.",
            "One mug, three angles", "同一只杯的三个角度", "用同一只杯实拍拼版，不推断另一侧图案或整圈印刷。"),
}
_DETAIL = {
    "tote": ("上方放大袋口走线，下方平铺布面。自然布底，微距斜拍，无道具。", "Macro of the actual top seam above a fabric crop. Oblique soft light, no props.",
             "A closer look at the stitching", "细看袋口走线", "不推断承重、针数、加固或防撕裂性能。"),
    "pack": ("左侧平视前袋拉链，右侧斜光微距展示表面。素色底，无道具。", "Front pocket zipper on the left and an oblique macro texture crop on the right. Neutral surface, no props.",
             "Front pocket and fabric", "前袋与面料", "仅展示底图可见的结构，不宣称防水、防盗、容量或收纳电脑。"),
    "tee": ("左上实拍领口，右下微距展示印花和布面交界。素色底，无道具。", "Neckline detail at upper left and macro fabric-to-print transition at lower right. Plain backdrop, no props.",
            "From collar to print", "从领口到印花", "不推断克重、透气性、弹性或水洗效果。"),
    "mug": ("杯身在左，右侧微距展示杯柄连接处。中灰底，侧前方斜拍，无道具。", "Body at left, handle joint macro at right. Three-quarter angle against medium gray, no props.",
            "Body and handle", "杯身与杯柄", "不承诺隔热、耐高温或可用洗碗机。"),
}
_SCENE = {
    "tote": ("果蔬摊前，包在右下，左侧留白。腰部平视，虚化蔬果，手提空包。", "At a market stall, hold the empty tote at waist height on the right. Soft fruit shapes behind, left clear.",
             "A trip to the market", "一起去逛市集", "蔬果仅作背景，避免暗示容量或赠品。"),
    "pack": ("车站外，背包位于中央，低机位拍成人背影。模糊建筑，不加行李。", "Centered backpack worn by a consenting adult seen from behind near a station. Low camera, soft architecture, no luggage.",
             "Out in the city", "走进城市街巷", "不用航司标识，不宣称符合随身行李标准。"),
    "tee": ("浅灰墙前，半身正视，主体偏右。成人模特外搭敞开牛仔衫，不遮印花。", "Half-length frontal photo, consenting adult on the right against a pale wall. Unbranded denim overshirt open, graphic exposed.",
            "Layer it with denim", "用牛仔外套叠穿", "外套只示范穿搭，不暗示成套出售。"),
    "mug": ("窗边餐桌，杯子靠右前景，轻俯拍。成人手握杯柄，素色餐巾在远处。", "At a window table, mug at front right with adult hand on handle. Slight overhead view, linen blurred behind.",
            "A moment at the table", "桌边片刻", "不示范高温使用，不暗示餐巾随附。"),
}
_GIFT = {
    "tote": ("日光窗边，从侧面近拍双手递包。包居中，后方一张无字卡片。", "Centered tote passing between adult hands near a window, side view, one blurred blank card behind.",
             "For someone who loves this print", "送给喜欢这幅图的人", "礼卡仅作背景，不展示未随附礼盒。"),
    "pack": ("玄关浅色墙前平视，前袋朝向镜头，成人双手从两侧交接提环，无道具。", "Eye-level handoff in a light entryway. Adult hands at each side, front pocket facing camera, no props.",
             "A gift for their next outing", "送给下一次出行", "不展示未随附包装或臆测赠品。"),
    "tee": ("浅色桌面俯拍，衣身居中，边角点缀两张与印花呼应的纯色色卡。", "Overhead flat lay centered on a pale table, two small unbranded swatches at corners echoing the original print.",
            "Colors drawn from the print", "从印花里找配色", "色卡为搭配灵感，不代表另有可售颜色。"),
    "mug": ("正面略俯拍，杯子居中，成人双手在桌面交接。米白布景，背景远处放素色丝带。", "Slight overhead view, centered mug handed across a cream table between adult hands. A distant out-of-focus ribbon.",
            "A small gift for their day", "给日常的一份小礼物", "丝带仅作氛围道具，不承诺礼盒包装。"),
}


def _lines(c):
    pid = c["pid"]
    size = c["size"] if len(c["size"].split()) <= 8 and re.fullmatch(
        r"(?:[0-9xX× .,/\-]+(?:cm|in|mm|ml|mL|oz|fl oz|L|l)?|[XSML0-9]{1,6})", c["size"]) else ""
    measurement = ("正面平铺置左，右侧尺码表只填已知尺码。垂直俯拍，浅色底，不放量尺。" if pid=="tee" else
                   "左侧正视全貌，右侧留规格栏。浅灰背景，无道具，实测后标尺寸线。")
    warning = ("无胸围或衣长实测值时，只列现有尺码，不推算其他码数。" if pid=="tee" else
               "尺寸顺序与容量须经实测。不换算容积，不用参照物暗示容量。")
    detail = _DETAIL[pid]
    material = c["material"]
    overlay = {4:[(material,_MATERIAL[material.casefold()])]} if material.casefold() in _MATERIAL else {}
    rows = [
        ("印花占画面中央约三分之二，保留一圈商品底色。垂直微距实拍，背景为原表面，无道具。",
         "Tight straight-on crop of the actual print, filling two thirds of the frame, with the base surface visible all around. No props.",
         c["motif"] if len(c["motif"].split()) <= 8 else "The print up close", c["art_caption"], "原印花直接裁切，不补画、不改配色。"),
        _ANGLE[pid], detail,
        (measurement, "Front product view on the left on a pale background. No props. Reserve the right half for verified specifications in postproduction.",
         ("Size " + size if pid=="tee" else "Specification · "+size) if size else "Product overview",
         ("尺码 " if pid=="tee" else "商品规格 ")+size if size else "商品概览",warning),
        _SCENE[pid], _GIFT[pid]]
    return rows, overlay


def _subs(c, slots):
    rows, overlay = _lines(c)
    reasons = ("先认清在售商品","放大图案，确认风格","核对外观与比例","看清材质和结构","核实所选规格","代入使用情境","以穿搭灵感收尾" if c["pid"]=="tee" else "以赠礼想法收尾")
    out = "<h3>六张附图拍摄单</h3>" + _brief(c)
    out += _p("每组中英短句是两套文案，出图时按站点选一种语言。英文提示词用于制作无字底片，文字另行排版。"
              "需要新视角、上身图或微距时，先补拍实物，再按下列要求合成。", "note")
    if c["scene"]:
        out += _p("场景偏好为 " + c["scene"] + "。图 6 优先参考此布景，画面仍需符合商品用途。")
    for i,(zh,en,line,translation,warning) in enumerate(rows,2):
        out += f"<h3>{i:02d} · {_e(slots[i-1])}</h3>" + _p(zh)
        out += _table(("英文叠字","中文对照"),[(line,translation),*overlay.get(i,[])])
        out += _p("2000 px 方图用 110–130 px 粗体，文字与背景对比度建议 ≥ 4.5∶1，四周留 8%。缩至 320 px 复查。")
        out += _p(warning+" 禁用竞品标识、虚假对比或未授权肖像。","note")
        out += _prompt(f"High-detail square editorial product photograph. {_source(c)} {en} "
                       "Natural light, clean negative space for later captions. Use authorized adult talent only if called for. "
                       "No text overlays, logos, misleading comparisons or watermarks. Composite verified product pixels onto the scene.")
    out += "<h3>七张图的排列与理由</h3>"
    out += _table(("图位","主题","作用"),[(i,title,reasons[i-1]) for i,title in enumerate(slots,1)])
    return out

_MOVE = {
    "tote": ("镜头沿提手向下，移到正面印花。", "Track from the handles down to the print.", "果蔬摊、空包、授权手模", "市集", "腰高侧跟"),
    "pack": ("从提环缓慢下移至前袋，定格拉链和印花。", "Tilt down from the top loop to the front pocket. Pause at the zip and print.", "实物背包、授权成人", "车站外", "低位后跟"),
    "tee": ("从领口向下移动，在胸前图案停住。", "Tilt gently from the collar to the chest print.", "素色牛仔外套、授权成人", "浅色墙前", "半身正拍"),
    "mug": ("沿杯口缓慢移到杯柄，保持印花朝前。", "Slide from the rim to the handle with the print facing forward.", "餐巾、授权手模", "窗边餐桌", "高位斜拍"),
}


def _video(c):
    pid = c["pid"]
    rows, _ = _lines(c)
    move, camera, props, place, rig = _MOVE[pid]
    captions = [
        ("Can you spot the design?", "看出是什么图案了吗？"),
        (f"The {_NOUN[pid]} in full", f"看清{c['product']}全貌"),
        (rows[0][2],rows[0][3]), (rows[2][2],rows[2][3]), (rows[3][2],rows[3][3]),
        (rows[4][2],rows[4][3]), (rows[5][2],rows[5][3]),
    ]
    # start, duration, action, camera direction, sound, difficulty, props, set, camera position
    shots = [
        (0,3,f"从「{c['pattern']}」最醒目的局部快速拉远，第三秒露出完整印花。",
         "Start on a tight crop. Pull back smoothly to reveal the entire graphic by the third second.",
         "轻击两拍，揭晓时落点","低","印花实物","白棚","正对印花微距"),
        (3,5,move+"拉远至整件商品。", camera+" Pull out to the entire product.",
         "轻快木吉他进入","低","商品、柔光板","白棚","正面滑轨"),
        (8,5,"沿图案外轮廓横移，停在印花与底色交界。","Track slowly along the artwork edge, holding where the ink meets the original surface.",
         "保留轻柔节拍","中","实物、侧光灯","近摄台","微距横移"),
        (13,5,rows[2][0]+"切到细节，光线缓慢掠过表面。",rows[2][1]+" Move a soft light gently over the actual surface.",
         "轻微环境拟音","中","实物、柔光箱","近摄台","斜侧微距"),
        (18,5,rows[3][0]+"固定画面供读数。",rows[3][1]+" Hold still for a readable spec card added later.",
         "音乐减弱一拍","低","实物、定位标记","浅色台面","固定正拍或俯拍"),
        (23,7,rows[4][0]+"缓慢跟拍，始终能看清印花。",rows[4][1]+" A gentle tracking shot; keep the graphic clearly visible.",
         "加入现场环境声","高",props,place,rig),
        (30,6,rows[5][0]+"缓慢推进，最后两秒定格商品。",rows[5][1]+" Push in gently, then hold on the item for two seconds.",
         "旋律自然收束","中","两张纯色色卡" if pid=="tee" else "实物、授权手模","柔光室内","俯拍" if pid=="tee" else "近景固定"),
    ]
    out = "<h3>36 秒无声分镜 · 7 个镜头</h3>" + _brief(c)
    out += _p("字幕中英任选一种烧录，保留画面与行动信息。配乐只辅助节奏，使用已授权音轨。"
              "不出现竞品标识、联系方式、价格、促销语或未授权人物。规格仅使用已核实的值。", "note")
    out += "<h3>前 3 秒 · 两个备选开场</h3>"
    out += _p(f"A　从「{c['pattern']}」的局部拉远到完整图案。Can you spot the design? ／ 看出是什么图案了吗？")
    out += _p(f"B　第一秒先看{c['product']}全貌，后两秒切进图案边缘。Look closer. ／ 靠近一点看。")
    out += _table(("镜头","时长","画面描述","英文字幕 ／ 中文对照","音效或配乐","难度"),
                  [(i, f"{a:02d}–{a+length:02d} 秒（{length} 秒）", zh," ／ ".join(captions[i-1]),sound,diff)
                   for i,(a,length,zh,en,sound,diff,*_) in enumerate(shots,1)])
    out += "<h3>逐镜拍摄清单</h3>"
    out += _table(("镜头","道具与人员","场地","机位"),[(i,*s[-3:]) for i,s in enumerate(shots,1)])
    out += "<h3>逐镜生成提示词</h3>"
    for i,(_,length,_,direction,*_) in enumerate(shots,1):
        out += _prompt(f"Create one continuous {length}-second product video shot. {_source(c)} {direction} "
                       "Keep the product stable across frames, with consistent color and natural motion. "
                       "Frame for both landscape and square with space for subtitles added in post. Authorized adults only. "
                       "No logos, baked-in captions, prices, sales claims, contact details or watermarks.",
                       f"镜头 {i} · English prompt")
    out += "<h3>双画幅剪辑</h3>"
    out += _p("16:9　1920 × 1080。将印花和手部动作放在中央 1080 × 1080 区域，横向空间留给场景。字幕距底部 10%，最多两行。")
    out += _p("1:1　1080 × 1080。按主体位置逐镜重构。第 4 镜改为顺序特写，第 5 镜规格移到商品下方，第 6 镜复查手部与印花无遮挡。字幕另排，静音回看。")
    return out


def render(r, config, slots, image_info):
    c = _context(r,config or {})
    defaults = TEMPLATES[c["pid"]]
    titles = [_text(v) or defaults[i] for i,v in enumerate(slots)] if isinstance(slots,(list,tuple)) and len(slots)==7 else defaults
    return {"main-image":_main(c,titles[0],image_info or {}), "sub-image":_subs(c,titles), "video-script":_video(c)}
