"""Offline, script-free A+ concept sheet. All factual values come from one SKU."""
from html import escape
import re
import unicodedata

import engine


_SENSITIVE = re.compile(
    r"\b(?:cur(?:e[ds]?|ing)|guarantee(?:d|s|ing)?|guaranty|f\.?\s*d\.?\s*a\.?|"
    r"medically|clinically|miracle|risk.free|money.back|best|safest|superior|"
    r"heilmittel|heilt|garantie|garantiert|garantieren)\b|"
    r"治愈|治療|治疗|保证|保證|保証|返金|包退|无风险|零风险|百分之百|绝对|最好|最佳|最优|第一名|"
    r"(?:https?://|www\.)", re.I)

_TEXT = {
    "en": {
        "heads": ["Design story", "Three details to notice", "Out and about", "Product details",
                  "Side by side", "A closer look", "Common questions"],
        "fields": ["Material", "Size", "Color", "Print"],
        "cmp": ["Feature", "Our design", "Standard product", "Not provided"],
        "questions": ["What fabric is used?", "Which size is shown?", "Where is the print?"],
        "places": ["On the front of the bag.", "On the front pocket.", "On the front of the shirt."],
        "names": ["Tote bag", "Backpack", "T-shirt"],
        "headers": ["A garden in bloom", "Follow the sun", "Ready to pounce", "Meet the print"],
        "story": ["Our floral design starts with three poppies. White daisies and small golden flowers fill the spaces between the petals.",
                  "We paired a striped arch with an orange sun, borrowing the bold shapes of 1970s poster art.",
                  "Our black cat holds still for a second, eyes wide and tail curled, just before the leap.",
                  "The front of this piece puts the artwork in focus."],
        "scene": ["At the market", "Across town", "A day off"],
        "facts": "Check the size, fabric and print for the item shown.",
        "compare": "The table shows only the specifications supplied for each item.",
        "detail": ["Fine lines sweep out from the dark centers of the poppies. Look between the leaves for unopened buds.",
                   "The outer navy band curves around stripes of orange, mustard and blue. Small arcs repeat the curve of the rainbow.",
                   "Follow the whiskers to the tiny pink tongue, then look up for the gold stars around the tail.",
                   "This close-up shows the artwork on the front of the product."],
        "art": "Original artwork", "zoom": "Print preview",
    },
    "de": {
        "heads": ["Designidee", "Drei Details", "Unterwegs", "Produktdaten",
                  "Im Vergleich", "Aus der Nähe", "Häufige Fragen"],
        "fields": ["Material", "Größe", "Farbe", "Motiv"],
        "cmp": ["Merkmal", "Unser Modell", "Standardmodell", "Keine Angabe"],
        "questions": ["Aus welchem Stoff besteht das Modell?", "Welche Größe ist abgebildet?", "Wo ist das Motiv?"],
        "places": ["Vorne auf der Tasche.", "Auf der Vordertasche.", "Vorne auf dem Shirt."],
        "names": ["Stofftasche", "Freizeitrucksack", "T-Shirt"],
        "headers": ["Ein Garten in Blüte", "Der Sonne nach", "Gleich springt sie", "Das Motiv"],
        "story": ["Drei Mohnblüten stehen im Mittelpunkt. Dazwischen wachsen weiße Margeriten und kleine goldgelbe Blüten.",
                  "Ein gestreifter Bogen und eine orangefarbene Sonne erinnern an Plakate der Siebzigerjahre.",
                  "Mit runden Augen und eingerolltem Schwanz wartet die schwarze Katze auf den Sprung.",
                  "Das Motiv steht auf der Vorderseite im Mittelpunkt."],
        "scene": ["Auf dem Wochenmarkt", "Quer durch die Stadt", "Ein freier Tag"],
        "facts": "Hier stehen die Angaben zu Größe, Material und Motiv des gezeigten Modells.",
        "compare": "Die Tabelle enthält nur die vorliegenden Angaben zu beiden Modellen.",
        "detail": ["Feine Linien durchziehen die Blütenblätter. Zwischen den grünen Blättern verstecken sich kleine Knospen.",
                   "Streifen in Orange, Senfgelb und Blau folgen dem dunkelblauen Bogen.",
                   "Zwischen den Schnurrhaaren blitzt eine rosa Zunge hervor. Über der Katze funkeln goldene Sterne.",
                   "Die Nahaufnahme zeigt das Motiv auf der Vorderseite."],
        "art": "Illustration", "zoom": "Druckvorschau",
    },
    "ja": {
        "heads": ["デザインの背景", "3つのポイント", "お出かけに", "商品仕様",
                  "仕様を比較", "細部まで楽しむ", "よくある質問"],
        "fields": ["素材", "サイズ", "本体色", "柄"],
        "cmp": ["項目", "本商品", "一般的な商品", "情報なし"],
        "questions": ["素材は何ですか？", "掲載商品のサイズは？", "プリントの位置は？"],
        "places": ["バッグの正面です。", "前面のポケットです。", "シャツの前面です。"],
        "names": ["トートバッグ", "デイパック", "Tシャツ"],
        "headers": ["小さな花園", "太陽を追いかけて", "飛び出す瞬間", "柄を楽しむ"],
        "story": ["朱色のポピーを三輪。花びらの間に白いデイジーと小さな黄色い野花をちりばめました。",
                  "70年代のポスターをイメージして、カラフルなアーチにオレンジ色の太陽を添えました。",
                  "目を丸くして、しっぽをくるり。今にも飛び出しそうな黒猫の姿を描きました。",
                  "正面のプリントを主役にしたデザインです。"],
        "scene": ["週末の市場へ", "街を歩く日", "休日のお出かけ"],
        "facts": "掲載商品のサイズや素材、柄をご確認ください。",
        "compare": "それぞれの商品について、提供された仕様だけを掲載しています。",
        "detail": ["花の中心から広がる細い線や、葉の間に隠れたつぼみにもご注目ください。",
                   "ネイビーのアーチの内側にオレンジ、マスタード、ブルーの帯を重ねました。",
                   "ひげの間からのぞくピンクの舌。しっぽのそばには金色の星がきらめきます。",
                   "正面のプリントを拡大したイメージです。"],
        "art": "原画", "zoom": "プリント見本",
    }
}

# Only illustration and layout choices vary by style. No physical claims depend on tone.
_PALETTES = {
    "floral": ("#193f35", "#b7431c", "#f9e9d2", "#efac61"),
    "cat": ("#2d2730", "#b53225", "#fae5d6", "#ffa258"),
    "geo": ("#122e4c", "#b93e0a", "#e1edf1", "#ffc243"),
    "quiet": ("#343b39", "#624f3c", "#eae9e2", "#cebda5"),
    "bright": ("#382649", "#ad253b", "#fae0da", "#ffa666"),
}

def _clean(value, limit=240):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"A+ 字段需要是文字，长度不超过 {limit} 个字符。")
    value = " ".join(value.split())
    norm = unicodedata.normalize("NFKC", value).replace("\u200b", "")
    if any(check.search(norm) for check in (_SENSITIVE, engine._UNSUPPORTED, engine._PROMOS, engine._BRANDS)):
        raise ValueError("A+ 文案包含敏感承诺、促销、品牌风险词或未经核实的功能，请修改后再预览。")
    return value


def _image_uri(uri):
    # Never introduce arbitrary third-party requests in an exported document.
    if not isinstance(uri, str) or not re.match(
            r"^(?:data:image/(?:png|jpeg|webp);base64,[a-zA-Z0-9+/=]+$|/(?![/\\])|https?://(?:localhost|127\.0\.0\.1)(?::\d+)?/)", uri):
        raise ValueError("A+ 图片需使用本地图片地址或内嵌 PNG、JPEG、WebP。")
    return escape(uri)


def _image(kind, label, box="0 0 1000 1000", cls=""):
    # Reference the two embedded files instead of repeating their base64 in every module.
    return (f'<svg role="img" aria-label="{escape(label)}" class="{cls}" '
            f'viewBox="{box}" preserveAspectRatio="xMidYMid slice">'
            f'<use href="#{kind}" width="1000" height="1000"/></svg>')


_PARTS = ["品牌故事横幅", "核心卖点图文", "场景应用图", "参数规格表", "同类对比表", "细节工艺图", "常见问题"]
_SIZES = ["970×600", "300×300", "970×600", "970×300", "970×300", "300×300", "970×300"]


def _brief(i, shot, composition, lettering, tone):
    return f"""<aside lang="zh-CN"><details>
      <summary>{i+1:02}　{_PARTS[i]}　·　{_SIZES[i]} px<span>配图说明</span></summary>
      <dl><dt>画面</dt><dd>{escape(shot)}</dd><dt>构图</dt><dd>{composition}</dd>
      <dt>叠字</dt><dd>{lettering}</dd><dt>调性</dt><dd>{escape(tone)}</dd></dl>
      </details></aside>"""


def render(r, config, photo_uri, art_uri):
    """Make an independent, mobile-first HTML file. Pass two data URIs to export."""
    config = config or {}
    site = r.get("site", "US")
    lang = {"DE": "de", "JP": "ja"}.get(site, "en")
    t = _TEXT[lang]
    product, motif, copy = r["product"], r["pattern"], r["copy"]
    if r.get("status") in {"risk", "fix"}:
        raise ValueError("请先处理该商品的高风险或待修改项。")
    pid, pattern = product["id"], motif["id"]
    k = ("tote", "pack", "tee").index(pid)
    m = {"floral": 0, "geo": 1, "cat": 2}.get(pattern, 3)
    analysis = r["analysis"]
    # Also validate user-edited listing fields before carrying them into a new layout.
    title = _clean(copy["title"], 300)
    desc = _clean(copy["description"], 3000)
    art = _clean(analysis["names"][site])
    noun = "Rucksack" if site == "UK" and pid == "pack" else t["names"][k]
    brand = _clean(config.get("brand"), 120) or "POD STUDIO"
    tone = _clean(config.get("tone")) or "简洁、自然，主色取自原图案"
    palette = pattern
    if re.search(r"克制|极简|简约|素雅|minimal|neutral|quiet", tone, re.I):
        palette = "quiet"
    elif re.search(r"缤纷|俏皮|活泼|鲜艳|playful|vivid|bright", tone, re.I):
        palette = "bright"
    ink, accent, base, sun = _PALETTES.get(palette, _PALETTES["quiet"])
    scene = _clean(config.get("scene"), 500) or (
        "周末市集上，把商品搭在肩头，保留摊位与街道的环境线索。",
        "城市通勤途中，从背后展示肩背效果和正面印花。",
        "周末街头自然光下，正面呈现穿搭与胸前图案。")[k]
    point_data = config.get("points") or config.get("sellingPoints") or []
    if not isinstance(point_data, list) or len(point_data) > 3:
        raise ValueError("A+ 核心卖点最多三条。")
    # The UI permits a partial override. Fill unprovided slots from the reviewed listing.
    point_data = list(dict.fromkeys([*point_data, *copy["bullets"]]))[:3]
    points = [_clean(v, 3000) for v in point_data]
    if len(points) != 3 or not all(points):
        raise ValueError("请填写完整的三条 A+ 核心卖点。")
    for text in points:
        if engine._conflict(text, product, motif) or engine._bad_size(text, product["size"]):
            raise ValueError("A+ 卖点与商品资料或图案不一致，请核对。")
    lex = engine._L[site]
    def localized(v):
        v = _clean(v)
        return lex.get(v.lower(), v)
    facts = [localized(product["material"]), _clean(product["size"]), localized(product["color"]), art]
    fields = list(t["fields"])
    if site == "UK":
        fields[2] = "Colour"
    ref = config.get("reference") or {}
    if not isinstance(ref, dict):
        raise ValueError("请核对普通产品的对比参数。")
    other = [localized(ref.get(key)) or t["cmp"][3] for key in ("material", "size", "color", "style")]
    if any(re.search(r"\b(?:better|worse|poor|inferior|superior|cheap|premium|low.quality)\b|"
                     r"较差|更差|更好|劣质|优质|廉价|一般般|明显优于|不如|不耐用", v, re.I) for v in other):
        raise ValueError("普通产品请填写具体的面料、尺寸、底色和图案，去掉主观评价。")
    used = "\n".join([brand, tone, scene, title, desc, motif["name"], *points, *facts, *other]).casefold()
    if any(term and term.casefold() in used for term in config.get("blocked", [])):
        raise ValueError("A+ 使用了自定义风险词，请检查文案和模板参数。")
    e = escape
    def heading(i):
        return f'<div class="eyebrow">{i+1:02}　/　{e(t["heads"][i])}</div>'
    def brief(i, shot, composition, lettering="图上不叠字，标题和正文使用可缩放文本。"):
        return _brief(i, shot, composition, lettering, tone)
    def table(compare=False):
        header = ('<thead><tr>' + ''.join(f'<th scope="col">{e(s)}</th>' for s in t["cmp"][:3])
                  + '</tr></thead>') if compare else ''
        rows = ''.join(f'<tr><th scope="row">{e(name)}</th><td>{e(value)}</td>'
                       + (f'<td>{e(b)}</td>' if compare else '') + '</tr>'
                       for name, value, b in zip(fields, facts, other))
        return f'<table>{header}<tbody>{rows}</tbody></table>'
    detail_box = ("326 520 348 348", "366 596 268 268", "335 262 330 330")[k]
    shape_box = ("250 260 500 500", "133 410 430 430", "262 0 476 476")[k]
    shot = _image("photo", title)
    original = _image("art", art)
    crops = (original, _image("photo", t["zoom"], detail_box), _image("photo", noun, shape_box))
    highlights = ''.join(f'<figure><div class="square">{crop}</div><figcaption><b>0{i+1}</b>'
                         f'<p>{e(text)}</p></figcaption></figure>' for i, (crop, text) in enumerate(zip(crops, points)))
    qa = ''.join(f'<div><dt>{e(q)}</dt><dd>{e(a)}</dd></div>' for q, a in
                 zip(t["questions"], [facts[0], facts[1], t["places"][k]]))
    story = t["story"][m]
    detail = t["detail"][m]
    if site == "UK":
        detail = detail.replace("centers", "centres")
    info = f'{art} · {noun}'
    if lang == "en" and m < 3:
        info = ("Floral", "Retro geometric", "Black cat")[m] + " " + noun.lower()
    html = f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{e(brand)} · {e(title)}</title>
<style>:root{{--ink:{ink};--accent:{accent};--base:{base};--sun:{sun}}}{_CSS}</style></head>
<body><svg aria-hidden="true" class="defs" width="0" height="0">
<defs><image id="photo" width="1000" height="1000" href="{_image_uri(photo_uri)}"/>
<image id="art" width="1000" height="1000" href="{_image_uri(art_uri)}"/></defs></svg>
<main>
<section class="hero"><div class="banner">
  <div class="lead"><div class="brand"><i></i>{e(brand)}</div><h1>{e(t["headers"][m])}</h1>
  <strong>{e(info)}</strong><p>{e(story)}</p></div>
  <div class="poster">{shot}</div></div>
  {brief(0, brand+" · "+motif["name"]+"图案"+product["name"]+"正面，底色与实物一致。", "商品居右，左侧留白放标题。窄屏上下排列，保留完整商品轮廓。", "只放品牌名一行、主标题至多两行。故事文案独立排版。")}
</section>
<section><div class="panel highlights"><h2>{e(t["heads"][1])}</h2><div class="row">{highlights}</div></div>
  {brief(1, "三张方图，依次呈现原图案、印花近景和商品结构细节。", "每张 300×300 px，按卖点顺序并列。手机上转为图文纵列。")}
</section>
<section><div class="outing">
  <div class="land"><div class="sky"></div><div class="cut {pid}">{shot}</div></div>
  <div class="copy">{heading(2)}<h2>{e(t["scene"][k])}</h2><p>{e(desc)}</p></div></div>
  {brief(2, scene+" 当前用商品合成图与插画背景示意场景，实拍时保留原图案和款式。", "左侧为使用场景，右侧安放正文，商品正面不被道具遮挡。")}
</section>
<section><div class="panel facts"><div><h2>{e(t["heads"][3])}</h2><p>{e(t["facts"])}</p></div>{table()}</div>
  {brief(3, "以所选 SKU 资料为准，表格列出材质、尺寸、底色、图案。", "左侧放商品规格标题，右侧按行对齐项目与数值。", "表格使用可选文字，不把参数烧录到图片。")}
</section>
<section><div class="panel compare"><h2>{e(t["heads"][4])}</h2><p>{e(t["compare"])}</p>{table(True)}</div>
  {brief(4, "我们与普通产品对照，仅采用有来源的数值和属性，缺项须向供应商确认。", "左列为四项指标，中列为本品，右列为普通产品。禁止使用优劣图标。", "禁用主观评价，直接展示可核验的参数。")}
</section>
<section><div class="panel detail"><div><h2>{e(t["heads"][5])}</h2><p>{e(detail)}</p></div>
  <figure><div class="square">{_image("art", art, "165 170 580 580")}</div><figcaption>{e(t["art"])}</figcaption></figure>
  <figure><div class="square">{crops[1]}</div><figcaption>{e(t["zoom"])}</figcaption></figure></div>
  {brief(5, "两张局部图展示原稿线条及印花落在面料上的效果，工艺细节须用真实样品验证。", "每张 300×300 px，局部放大对照，保留印花边缘和织物纹理。", "原稿和印花预览各配一行图注，不标注未经验证的工艺。")}
</section>
<section><div class="panel faq"><h2>{e(t["heads"][6])}</h2><dl>{qa}</dl></div>
  {brief(6, "简洁问答列出面料、尺寸和印花位置。未提供售后条款时不写承诺。", "浅色背景留白，问句和答案分行，窄屏逐条阅读。", "使用网页文字，不将问答绘制为图片。")}
</section>
</main></body></html>"""
    return html


_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#eeeae3;color:var(--ink);font:16px/1.55 system-ui,'Segoe UI','Microsoft YaHei',sans-serif;overflow-wrap:anywhere}
main{max-width:970px;margin:auto;background:#fffefa}
svg{display:block;width:100%;height:auto}
.defs{position:absolute;width:0;height:0}
h1,h2{font-family:Georgia,'Yu Mincho',serif;font-weight:normal;margin:0;line-height:1.05;letter-spacing:-.04em;text-wrap:balance}
h1{font-size:clamp(42px,7.5vw,76px);margin:.6em 0 .35em}
h2{font-size:clamp(31px,4.5vw,45px)}
p{margin:.8em 0 0}strong{font-size:16px;line-height:1.3}
figure,dl,dd{margin:0}
.panel,.banner,.copy{padding:clamp(24px,5vw,52px)}
.banner{display:grid;gap:28px;align-items:center;background:var(--base)}
.brand,.eyebrow{font-weight:700;text-transform:uppercase;letter-spacing:.15em;font-size:14px;display:flex;align-items:center;gap:12px}
.brand i{background:var(--accent);width:28px;aspect-ratio:1;flex-shrink:0;border-radius:50%;box-shadow:inset 0 0 0 6px var(--base);outline:2px solid var(--accent)}
.poster{background:#fffefa;border-radius:50% 50% 7px 7px;overflow:hidden;padding:8% 1% 4%}
.poster svg{mix-blend-mode:multiply}
.row,.facts,.detail,.faq{display:grid;gap:22px}
.row{margin-top:26px}.row figure{display:grid;grid-template-columns:34% 1fr;align-items:center;gap:16px}
.row b{color:var(--accent);letter-spacing:.14em;font-size:14px}.row p{margin-top:4px}
.square{background:var(--base);overflow:hidden}.square svg{aspect-ratio:1}
.row figure:first-child .square{padding:9%}
.outing{display:grid;background:var(--ink);color:#fffefa;align-items:stretch}
.copy{align-self:center}.eyebrow{color:var(--sun);margin-bottom:16px}
.land{position:relative;overflow:hidden;isolation:isolate;min-height:310px;background:linear-gradient(var(--base),#ffefe0 80%,#d9b996 80%,#f8dbbb)}
.sky{position:absolute;inset:0 0 20% 0;background:radial-gradient(circle at 70% 28%,var(--sun) 0 17%,transparent 17.4%);overflow:hidden}
.sky:before,.sky:after{content:'';position:absolute;background:var(--ink);width:150%;height:120%;top:53%;left:-60%;border-radius:50%;opacity:.55}
.sky:after{left:18%;top:64%;background:var(--accent);opacity:.72}
.land:after{content:'';position:absolute;bottom:9%;left:22%;width:65%;height:6%;background:#2c171a59;filter:blur(8px);border-radius:100%;z-index:-1}
.cut{position:absolute;top:50%;left:50%;width:95%;height:85%;transform:translate(-50%,-53%);display:grid;place-items:center;container-type:size}
.cut svg{width:min(100cqw,100cqh);aspect-ratio:1}
.tote svg{clip-path:polygon(evenodd,21% 41%,33% 41%,35% 25%,38% 14%,43% 5%,50% 1%,57% 5%,62% 14%,65% 25%,67% 41%,78% 41%,79% 97%,21% 97%,21% 41%,39% 41%,61% 41%,59% 26%,56% 13%,53% 9%,50% 8%,47% 9%,44% 13%,41% 26%,39% 41%)}
.pack svg{clip-path:polygon(evenodd,16% 56%,23% 40%,29% 25%,39% 17%,42% 14%,44% 6%,50% 2%,56% 6%,58% 14%,65% 17%,76% 27%,82% 55%,84% 57%,83% 86%,78% 95%,22% 95%,17% 86%,16% 56%)}
.tee svg{clip-path:polygon(3% 32%,17% 14%,28% 10%,40% 4%,50% 6%,60% 4%,72% 10%,83% 14%,97% 32%,85% 47%,78% 44%,80% 95%,20% 95%,22% 44%,15% 47%)}
table{border-collapse:collapse;width:100%;text-align:left;table-layout:fixed;font-size:15px}
th,td{border-bottom:1px solid #163b3526;padding:13px 5px}th{font-weight:600}
.facts th{width:32%}
.compare{background:var(--base)}.compare table{margin-top:22px}
.compare th:first-child{width:25%}.compare th,.compare td{padding:13px 8px}
.compare thead{color:#fffefa;background:var(--ink)}.compare tbody td:nth-child(2){background:#ffffff87}
.detail{grid-template-columns:1fr 1fr;gap:16px}.detail>div{grid-column:1/-1}
.detail figcaption{font-size:14px;margin-top:8px}
.faq{background:var(--ink);color:#fffefa}.faq dt{font-weight:bold}.faq dd{margin-top:4px}
.faq dl div+div{border-top:1px solid #ffffff47;margin-top:15px;padding-top:15px}
aside{font:14px/1.65 system-ui,'Microsoft YaHei',sans-serif;color:#515961;background:#fafafa;border-block:1px solid #20202014}
summary{cursor:pointer;list-style:none;padding:11px 5%;display:flex;justify-content:space-between;gap:6px;align-items:center}
summary span{flex-shrink:0}summary span:after{content:' ＋'}details[open] summary span:after{content:' −'}
aside dl{padding:4px 5% 18px;display:grid;grid-template-columns:40px 1fr;gap:5px 10px}aside dt{font-weight:700}
@media(min-width:660px),print{
.banner,.facts,.faq{grid-template-columns:44fr 56fr;gap:5%;align-items:center}
.row{grid-template-columns:repeat(3,1fr)}.row figure{display:block}.row figcaption{margin-top:12px}
.outing{grid-template-columns:49% 51%}.land{min-height:370px}
.detail{grid-template-columns:1.35fr 1fr 1fr;align-items:center;gap:3%}.detail>div{grid-column:auto}
.compare th,.compare td{padding:15px 16px}table{font-size:16px}
}
@media(max-width:380px){.compare{padding-inline:14px}.compare th,.compare td{padding-inline:5px}summary{font-size:13px}}
@page{size:A4;margin:10mm}
@media print{
*{print-color-adjust:exact;-webkit-print-color-adjust:exact}
body{background:white;font-size:14px}
section{break-inside:avoid}section:nth-child(3),section:nth-child(6){break-before:page}
aside details:not([open]){display:none}aside{border:0}summary span{display:none}
.panel,.banner,.copy{padding:30px}h1{font-size:52px}h2{font-size:34px}
.land{min-height:310px}th,td,.compare th,.compare td{padding:9px;font-size:14px}
}
"""
