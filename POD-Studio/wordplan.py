"""Offline, reviewable title, bullet and keyword proposals for one studio record."""
from collections import Counter
from html import escape
import re
import unicodedata

import engine


def clean(value):
    return " ".join(unicodedata.normalize("NFKC", str(value or "")).split())


def norm(value):
    return clean(value).casefold()


def number(value, default, minimum, maximum):
    try:
        return max(minimum, min(maximum, int(value)))
    except (ValueError, TypeError):
        return default


_STOP = set(("a an the and or of with on in to for from into by at as is it its this your you those that "
             "der die das ein eine und aus von im am vom für auf zum mit dem den des zu einer einem als bei "
             "cm mm の を は が で に と も へ").split())
_TOKEN = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)
_JP = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
_PROMO = re.compile(
    r"\b(?:best|perfect|premium|free|cheap|cheapest|amazing|ultimate|superior|unbeatable|sale|discount|"
    r"guarantee|unmatched|luxury|guaranteed|newest|bestseller|beste|perfekt|kostenlos|angebot)\b|"
    r"首选|第一|顶级|最高|最安|激安|無料|一番|[!$%^<>|{}]|[\U0001f000-\U0001ffff\u2600-\u27bf]", re.I)
_OTHER = re.compile(r"\b(?:mugs?|bottles?|shoes?|pillowcases?|tumblers?|hoodies|hoodie|stickers?|"
                    r"keychains?|posters?|phone cases?|sweatshirts?|aprons?|socks?|wallets?|hats?)\b|"
                    r"马克杯|手机壳|マグカップ|スマホケース|Kaffeetasse", re.I)


def root(t):
    t = norm(t).strip("'’")
    if t.endswith(("'s", "’s")):
        t = t[:-2]
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith(("ches", "xes", "shes", "sses")):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is", "as", "esque")):
        return t[:-1]
    return t


def tokens(value):
    return [t for t in _TOKEN.findall(norm(value)) if t not in _STOP and not t.isdigit() and len(t) > 1]


def hits(text, phrase):
    """Contiguous matches, preserving word boundaries except for Japanese."""
    phrase = clean(phrase)
    if not phrase:
        return []
    rx = re.escape(phrase).replace(r"\ ", r"[\s‐‑–-]+")
    if not _JP.search(phrase):
        rx = r"(?<!\w)" + rx + r"(?!\w)"
    return list(re.finditer(rx, text, re.I))


def unsafe(word, r):
    return bool(_PROMO.search(word) or engine._BRANDS.search(word) or engine._UNSUPPORTED.search(word)
                or engine._PROMOS.search(word) or engine._conflict(word, r["product"], r["pattern"])
                or engine._bad_size(word, r["product"]["size"]) or engine._bad_color(word, r["product"]))


def terms_for(r, config):
    terms = {}
    blocked = [norm(s) for s in config.get("blocked", []) if clean(s)]
    for source, entries in (("输入", config.get("terms") or []),
                            ("匹配词", [{"word": w} for w in r["copy"]["keywords"]])):
        for entry in entries:
            word = clean(entry.get("word", "")).strip(" ,，、")
            volume = entry.get("volume")
            if not word:
                continue
            key = norm(word)
            if key not in terms:
                reject = unsafe(word, r) or bool(_OTHER.search(word)) or any(x in key for x in blocked)
                terms[key] = dict(word=word, volume=None, source=source, blocked=reject)
            if isinstance(volume, int) and volume >= 0:
                terms[key]["volume"] = max(volume, terms[key]["volume"] or 0)
    return sorted(terms.values(), key=lambda t: (t["volume"] is None, -(t["volume"] or 0)))


def cap(phrase):
    return " ".join(w.lower() if i and w.lower() in _STOP else
                    "-".join(part.capitalize() for part in w.split("-"))
                    for i, w in enumerate(phrase.split()))


# Each row holds a short label, a specific detail, and secondary vocabulary.
# The last group is semantic vocabulary, not a claim of measured popularity.
_DESIGNS = {
    "US": {
        "floral": ("Floral", "Poppies and Daisies", "red poppies, white daisies and golden wildflowers",
                   "botanical print", "flower market", "wildflower bouquet garden spring bloom nature petals illustration"),
        "geo": ("Retro Geometric", "Rainbow and Sun", "a striped rainbow arch and an orange sun",
                "retro print", "record shop", "seventies abstract mustard navy stripes circles midcentury artwork"),
        "cat": ("Black Cat", "Gold Stars and Red Sun", "a curled tail, golden eyes and a red sun",
                "cat print", "coffee shop", "kitty feline kitten starlight playful whiskers animal illustration"),
    },
    "DE": {
        "floral": ("Blumenmuster", "Mohnblumen und Margeriten", "rote Mohnblumen und weiße Margeriten",
                   "Blumenmotiv", "Blumenmarkt", "Garten Wiesenblumen Frühlingsblüten Natur Botanik"),
        "geo": ("Retro-Geometrie", "Regenbogen und Sonne", "einen gestreiften Regenbogen und eine orangefarbene Sonne",
                "Retro-Motiv", "Plattenladen", "Siebzigerjahre Grafik Streifen Kreise Abstraktion"),
        "cat": ("Schwarze Katze", "Sterne und Sonne", "goldene Augen und eine rote Sonne",
                "Katzenmotiv", "Lieblingscafé", "Kätzchen Tiermotiv Samtpfote Sternenglanz"),
    },
    "JP": {
        "floral": ("花柄", "ポピーとデイジー", "赤いポピーと白いデイジー", "ボタニカル柄",
                   "花市場", "草花 春 ガーデン 植物画 花束"),
        "geo": ("レトロ幾何学柄", "虹と太陽", "縞模様の虹とオレンジの太陽", "幾何学模様",
                "レコード店", "抽象画 曲線 配色 ストライプ"),
        "cat": ("黒猫", "星と太陽", "丸い金色の目と赤い太陽", "猫柄",
                "カフェ", "ネコ 子猫 動物 イラスト 星屑 しっぽ"),
    },
}
_SCENE = {
    "US": {"tote": ("Market Days", "Weekend Shopping", "shopper carryall errands"),
           "pack": ("City Walks", "Daily Commutes", "daypack outings travel"),
           "tee": ("Weekend Wear", "Casual Outfits", "shirt casualwear graphic")},
    "DE": {"tote": ("für den Wochenmarkt", "für den Einkauf", "Beutel Einkaufstasche Tragetasche"),
           "pack": ("für die Stadt", "für den Arbeitsweg", "Tagesrucksack Ausflug Reise"),
           "tee": ("für die Freizeit", "für das Wochenende", "Shirt Freizeitmode Oberteil")},
    "JP": {"tote": ("買い物用", "休日のお出かけ", "手提げ ショッピング お買い物"),
           "pack": ("街歩き", "通勤用", "リュック バックパック お出かけ"),
           "tee": ("週末コーデ", "普段着", "カジュアル トップス コーデ")},
}


def context(r, config):
    site, product, pat = r["site"], r["product"], r["pattern"]
    lang = "US" if site == "UK" else site
    lex = engine._L[site]
    pid = product["id"]
    name = clean(r["analysis"]["names"][site])
    detail = _DESIGNS[lang].get(pat["id"])
    if detail is None:
        detail = (name, name, name, name, {"US": "local café", "JP": "カフェ", "DE": "Café"}[lang], "")
    short, art, motif, alt, place, extra = detail
    first, second, more = _SCENE[lang][pid]
    if re.search(r"通勤|日常|平日|commut|daily|casual|everyday|work", norm(config.get("scene"))):
        first, second = second, first
    for cue, us, de, jp in [
        ("生日|送礼|赠礼|gift|birthday", "Gifting", "als Geschenk", "贈り物に"),
        ("出行|旅行|旅游|travel|trip", "Day Trips", "für Tagesausflüge", "日帰り旅行"),
        ("公园|户外|散步|park|outdoor", "Park Walks", "für Spaziergänge", "公園の散歩"),
        ("上学|校园|school|campus", "Campus Days", "für den Campus", "通学用"),
    ]:
        if re.search(cue, norm(config.get("scene"))):
            first = {"US": us, "DE": de, "JP": jp}[lang]
            break
    mat, color = (lex.get(norm(product[k]), clean(product[k])) for k in ("material", "color"))
    noun = lex[pid]
    if site == "UK" and pat["id"] == "floral":
        short = "Botanical"
    size = clean(product["size"])
    brand = clean(config.get("brand"))
    if brand.isupper() or brand.islower():
        brand = cap(brand)
    return dict(site=site, lang=lang, pid=pid, noun=noun, mat=mat, color=color, size=size,
                brand=brand, art=art, short=short, motif=motif, alt=alt, place=place, name=name,
                first=first, second=second, extra=extra + " " + more,
                blocked=[norm(v) for v in config.get("blocked", []) if clean(v)])


def counts(fields, terms):
    words = Counter(root(t) for text in fields for t in tokens(text) if not _JP.search(t))
    phrases = Counter()
    for t in terms:
        w = t["word"]
        if len(tokens(w)) >= 2 or _JP.search(w):
            phrases[w] = sum(len(hits(text, w)) for text in fields)
    return words, phrases


def titles_for(r, config, d, terms, limit, repeat):
    n, m, c, z, brand = (d[k] for k in ("noun", "mat", "color", "size", "brand"))
    short, art, name, f, s = (d[k] for k in ("short", "art", "name", "first", "second"))
    if d["lang"] == "US":
        default = f"{short} {n}"
        # Choose a high-priority product phrase only if its attributes can be
        # traced to the catalog, image or supported everyday-use vocabulary.
        vocab = set(tokens(f"{default} {m} {art} {c} {name} {d['alt']} {d['motif']} {d['extra']} "
                           "everyday casual print graphic design patterned shopping market vintage backpack rucksack"))
        core = next((cap(t["word"]) for t in terms if not t["blocked"] and len(t["word"]) <= 43
                     and re.search(engine._PRODUCTS[d["pid"]], t["word"], re.I)
                     and set(tokens(t["word"])) <= vocab and not re.search(r"[^\w -]", t["word"])), default)
        material_noun = f"{m} {n}"
        feature = f"{c}" if set(tokens(core)) & set(tokens(m)) else m
        templates = [
            f"{core} with {art}, {feature}, {z}",
            f"{material_noun} for {f}, {short} Print, {z}",
            f"{name} {n}, {c} {m}, {z}",
            f"{default} for {s}, {c}, {z}",
            f"{n} with {art}, {c} {m}",
        ]
        compact = [f"{core}, {c}, {z}", f"{material_noun} for {f}, {short} Print",
                   f"{name} {n}, {c}, {z}", f"{default} for {s}, {z}", f"{n} with {art}, {m}"]
    elif d["lang"] == "JP":
        core = f"{short}{m}{n}"
        templates = [f"{core} {art} {c} {z}", f"{m}{n} {f} {short} {z}",
                     f"{name} {n} {m} {c} {z}", f"{short}{n} {s} {c} {z}",
                     f"{n} {art}プリント {c} {m}"]
        compact = templates
    else:
        core = f"{n} {short}"
        templates = [f"{core}, {m}, {z}", f"{n} aus {m} {f}, Motiv „{short}“",
                     f"{n} mit Motiv „{name}“, {c}, {z}", f"{n} {s}, {short}, {z}",
                     f"{n} mit Aufdruck „{art}“, {m} in {c}"]
        compact = [f"{core}, {z}", f"{n} aus {m} {f}", f"{n} „{name}“, {c}",
                   f"{n} {s}, {z}", f"{n} „{art}“, {m}"]
    explain = [
        ("搜索优先", "商品词前置，便于在小屏上辨认品类。"),
        ("转化优先", "先交代面料和使用情境，方便买家按用途筛选。"),
        ("图案差异化", "保留图案名称和底色，区分同款的不同印花。"),
        ("场景优先", "突出日常搭配场景并保留规格。"),
        ("细节优先", "把图案细节与面料放在一起，帮助想象成品效果。"),
    ]
    choices = []
    for (focus, rationale), template, fallback in zip(explain, templates, compact):
        title = clean(brand + " " + template)
        if len(title) > limit and len(fallback) < len(template):
            title = clean(brand + " " + fallback)
        positions, missing = [], []
        for t in terms:
            matches = hits(title, t["word"])
            if matches:
                pos = matches[0]
                positions.append(dict(word=t["word"], start=pos.start() + 1, end=pos.end(), front=pos.end() <= 80))
            else:
                missing.append(t["word"])
        words, phrases = counts([title], terms)
        repeated = [w for w, total in (words | phrases).items() if total > repeat]
        over = len(title) > limit
        problems = []
        if over:
            problems.append(f"超出 {len(title)-limit} 字符")
        if repeated:
            problems.append("重复过多 " + "、".join(repeated))
        if unsafe(title, r) or any(b in norm(title) for b in d["blocked"]):
            problems.append("含风险词或资料未证实的属性")
        if re.search(r"\b[A-Z]{3,}\b", title):
            problems.append("检查全大写单词")
        front = bool(hits(title[:80], core))
        readability = max(1, 10 - (len(title) > 70) - (len(title) > 100)
                          - max(0, title.count(",") - 2) - len(problems) * 2)
        choices.append(dict(title=title, focus=focus, rationale=rationale, positions=positions, length=len(title),
                            over=over, front=front, main=core, readability=readability, unplaced=missing,
                            warnings=problems, recommended=False))
    tone = norm(config.get("tone"))
    preferred = 1 if re.search("转化|conversion", tone) else 2 if re.search("设计|差异|创意|art", tone) else 0
    best = max(range(5), key=lambda i: (
        not choices[i]["warnings"], not choices[i]["over"],
        3 * choices[i]["front"] + 3 * (preferred == i) + choices[i]["readability"] + len(choices[i]["positions"])))
    choices[best]["recommended"] = True
    return choices, best


def bullet_copy(d):
    n, m, c, z = (d[k] for k in ("noun", "mat", "color", "size"))
    short, motif, alt, place = (d[k] for k in ("short", "motif", "alt", "place"))
    pid = d["pid"]
    if d["lang"] == "US":
        n, m, c, short = n.lower(), m.lower(), c.lower(), short.lower()
        primary = f"{short} {n}"
        kind = dict(tote=f"{m} {n}", pack=f"everyday {n}", tee=f"{m} {n}")[pid]
        sizing = (f"Check the label size before you order. This {kind} comes in size {z}." if pid == "tee"
                  else f"Skip the guesswork. Compare this {kind} at {z} with one you already use.")
        action = dict(tote="Carry it on a weekend shopping trip", pack="Take it on a city walk",
                      tee="Wear it on a casual weekend")[pid]
        styling = dict(tote="a denim jacket", pack="a plain jacket", tee="dark denim")[pid]
        if d["site"] == "UK":
            action = action.replace("weekend shopping", "Saturday shopping")
        rows = [
            ("PRINT DETAILS", f"Spot your {primary} at a glance. Look for {motif}."),
            ("CHECK THE SIZE", sizing),
            ("FABRIC AND COLOUR" if d["site"] == "UK" else "FABRIC AND COLOR",
             f"Plan your outfit without guessing the background shade. The {alt} sits on {c} {m}."),
            ("OUT AND ABOUT", f"{action} with a stop at the {place}."),
            ("EASY TO STYLE", f"Let the design take the lead. Pair this {n} with {styling} for a simple contrast."),
        ]
        add = [primary, *motif.replace(" and ", ", ").split(", "), kind, m, alt, f"{c} {m}", place,
               styling.removeprefix("a "), n, dict(tote="shopping trip", pack="city walk", tee="casual weekend")[pid]]
    elif d["lang"] == "DE":
        rows = [
            ("MOTIV IM BLICK", f"Entdecke {motif}. So erkennst du das Motiv „{short}“ auf den ersten Blick."),
            ("GRÖSSE VORAB PRÜFEN", f"Statt zu schätzen, vergleiche die Größe mit deinem Lieblingsstück. {n} in Größe {z}."),
            ("FARBE UND MATERIAL", f"Plane dein Outfit mit der tatsächlichen Grundfarbe. Das {alt} trifft auf {m} in {c}."),
            ("IDEEN FÜR UNTERWEGS", f"Ein Begleiter {d['first']}, etwa für einen Besuch im {place}."),
            ("EINFACH ZU KOMBINIEREN", f"Mit dunklem Denim kommt der Aufdruck zur Geltung. {n} {short} für einen lässigen Look."),
        ]
        add = [short, *motif.split(" und "), n, m, c, alt, place, "Denim", "Aufdruck", d["first"]]
    else:
        kind = {"tote": "キャンバストートバッグ" if "キャンバス" in m else f"{m}{n}", "pack": n, "tee": f"{m}{n}"}[pid]
        rows = [
            ("柄の 特徴", f"{short}{kind}の目印は{motif}。お気に入りの柄がひと目でわかります。"),
            ("サイズ 確認", f"大きさは見た目に頼らず、お手持ちの品と比べられます。サイズは{z}です。"),
            ("生地と 配色", f"コーデを考えるときは、柄と生地の色を分けてチェック。{c}の{m}に{alt}を合わせました。"),
            ("使用 シーン", f"{place}に立ち寄る日にも、お気に入りの柄で外出を楽しめます。"),
            ("コーデの ヒント", f"濃い色のデニムと合わせて、{n}のプリントを引き立てるコーディネートに。"),
        ]
        add = [short, *motif.split("と"), n, m, c, kind, alt, place, "デニム", "プリント", d["first"]]
    return [f"【{hook}】{text}" for hook, text in rows], add


def bullet_plan(d, terms, config):
    bullets, add = bullet_copy(d)
    if any(len(b) > 200 for b in bullets):
        # Avoid partially displaying a very long imported value as a fact.
        raise ValueError("商品资料或图案名太长，无法在 200 字内完整呈现，请缩短资料后再试。")
    words = {norm(t["word"]): t["word"] for t in terms}
    density, inserted = [], 0
    for word in [*words.values(), *add]:
        if not word or any(norm(x["word"]) == norm(word) for x in density):
            continue
        indices = [i for i, b in enumerate(bullets, 1) if hits(b, word)]
        supplied = norm(word) in words
        if not supplied and (inserted >= 12 or not indices):
            continue
        density.append(dict(word=word, points=indices, source="目标词" if supplied else "语义补充"))
        inserted += bool(indices)
    concerns = []
    for pain in config.get("pains") or []:
        text = norm(pain)
        index = 0
        if re.search(r"防水|褪色|耐用|掉色|退色|退货|异味|起球|断裂|洗涤|脱落|fade|durabil|wash|waterproof|quality", text):
            index = 0
        elif re.search(r"尺寸|尺码|大小|规格|容量|size|fit|small|big|größe|サイズ", text):
            index = 2
        elif re.search(r"颜色|色差|材质|面料|布料|底色|colo[u]?r|material|fabric|farbe|素材", text):
            index = 3
        elif re.search(r"印花|图案|图样|图示|图形|print|design|pattern|motiv|柄", text):
            index = 1
        elif re.search(r"搭配|穿搭|搭不上|style|outfit|コーデ", text):
            index = 5
        elif re.search(r"用途|使用场景|occasion|用途", text):
            index = 4
        concerns.append(dict(text=clean(pain), point=index))
    return bullets, density, concerns


def backend_terms(r, d, terms, fields, limit):
    """Greedy, stable volume order. A missing volume always sorts after numeric inputs."""
    parts, sizes = [], []
    current = {root(t) for field in fields + [d["brand"]] for t in tokens(field)}
    for t in [*terms, {"word": d["extra"], "blocked": False}]:
        if t["blocked"]:
            continue
        for token in tokens(t["word"]):
            w = root(token)
            if w in current or len(w) < 2 or unsafe(token, r) or any(b in token for b in d["blocked"]):
                continue
            if _JP.search(token) and any(token in norm(field) for field in [*fields, *parts]):
                continue
            new = len(token.encode()) + bool(parts)
            if sum(sizes) + new <= limit:
                parts.append(token)
                sizes.append(new)
                current.add(w)
    return " ".join(parts)


def layout_for(r, d, terms, repeat, st_limit):
    cp = r["copy"]
    fields = [cp["title"], *cp["bullets"]]
    description, existing = cp["description"], cp["search"]
    st = backend_terms(r, d, terms, fields, st_limit)
    filename = re.sub(r"[^\w-]+", "-", norm(f'{r["sku"]} {d["short"]} {d["noun"]}')).strip("-") + ".png"
    if d["lang"] == "JP":
        alt = f"{d['color']}の{d['noun']}に{d['motif']}をプリント"
    elif d["lang"] == "DE":
        alt = f"{d['noun']} in {d['color']} mit Motiv „{d['art']}“"
    else:
        alt = f"{d['color']} {d['noun'].lower()} with {d['motif']}"
    labels = ["标题", *[f"五点 {i}" for i in range(1, 6)], "商品描述", "当前 ST", "建议 ST", "A+ 文案建议", "图片文件名建议", "图片 alt 建议"]
    mapping = {k: [] for k in labels}
    missing, unplaced, ads, natural, proposed = [], [], [], [], []
    data = [*fields, description, existing, st]
    for t in terms:
        w = t["word"]
        found = [bool(hits(value, w)) for value in data]
        for key, hit in zip(labels, found):
            if hit:
                mapping[key].append(w)
        if any(found[:7]):
            natural.append(w)
        elif not t["blocked"]:
            ads.append(t)
        if any(found[:7]) or found[8]:
            proposed.append(w)
        if not any(found[:8]):
            missing.append(w)
            place = ("核实相关性与授权" if t["blocked"] else "建议 ST 已收录" if found[8]
                     else "建议补入描述" if len(tokens(w)) > 1 else "检查词义后补入 A+")
            unplaced.append(dict(word=w, action=place))
        if not t["blocked"] and not any(found[:6]):
            mapping[labels[9]].append(w)
        if hits(filename.replace("-", " "), w.replace("-", " ")):
            mapping[labels[10]].append(w)
        if hits(alt, w):
            mapping[labels[11]].append(w)
    counts1, counts2 = counts(fields, terms)
    risks = {w: k for w, k in (counts1 | counts2).most_common() if k > repeat}
    return dict(fields=mapping, filename=filename, alt=alt, uncovered=missing, actions=unplaced,
                natural=natural, coverage=len(terms)-len(missing), total=len(terms), proposed=len(proposed),
                ads=ads, risks=risks, st=st, bytes=len(st.encode()), st_limit=st_limit,
                current_st=existing, current_bytes=len(existing.encode()), repeat=repeat)


def plan(r, config):
    d = context(r, config)
    terms = terms_for(r, config)
    limit = number(config.get("limit"), 180, 1, 200)
    repeat = number(config.get("max_repeat"), 3, 1, 100)
    st_limit = number(config.get("st_limit"), 240, 1, 249)
    titles, choice = titles_for(r, config, d, terms, limit, repeat)
    bullets, density, pains = bullet_plan(d, terms, config)
    layout = layout_for(r, d, terms, repeat, st_limit)
    return dict(titles=titles, recommended=choice, title=titles[choice]["title"], limit=limit, terms=terms,
                bullets=bullets, density=density, pains=pains, layout=layout, st=layout["st"])


def e(value):
    return escape(str(value), quote=True)


def joined(words, empty="—"):
    return e(" · ".join(str(w) for w in words) or empty)


def table(columns, rows):
    head = "".join(f"<th>{e(s)}</th>" for s in columns)
    body = "".join("<tr>" + "".join(f"<td>{s}</td>" for s in row) + "</tr>" for row in rows)
    return f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def button(action, label, key=0, disabled=False):
    state = " disabled" if disabled else ""
    return f"<button class='btn slim' data-act='{action}' data-key='{key}'{state}>{label}</button>"


def render_titles(r, config, result):
    idx = result["recommended"]
    best = result["titles"][idx]
    limit = result["limit"]
    spec = clean(config.get("spec"))
    size = r["product"]["size"]
    out = [f"<h3>标题方案 · {limit} 字符上限</h3>",
           f"<p>当前标题　{e(r['copy']['title'])}</p>"]
    if spec and norm(spec) != norm(size):
        out.append(f"<p class='note warn'>补充规格与资料未完全匹配，候选标题沿用商品尺寸 {e(size)}。请先核实差异。</p>")
    if best["warnings"]:
        out.append("<p class='note warn'>目前没有通过全部标题检查的候选项。请调整词表、品牌或长度限制。</p>")
    else:
        out.append(f"<p class='note ok'><b>推荐版本 {idx+1} · {best['focus']}</b>　{best['rationale']}"
                   f"前 80 字符{'含' if best['front'] else '未完整包含'}主词「{e(best['main'])}」，"
                   f"覆盖 {len(best['positions'])} 个目标词，余量 {limit-best['length']} 字符。</p>")
    rows = []
    for i, t in enumerate(result["titles"]):
        tag = "<span class='chip ok'>推荐</span>" if i == idx and not t["warnings"] else ""
        score = f"{t['readability']}/10"
        pos = [f"{p['word']} {p['start']}–{p['end']}" for p in t["positions"]]
        check = joined(t["warnings"]) if t["warnings"] else "未超限"
        warn = "warn" if t["warnings"] else "ok"
        rows.append([f"<b>0{i+1} · {t['focus']}</b> {tag}<p>{e(t['title'])}</p>"
                     f"<small>{t['rationale']}</small>",
                     f"<span class='chip {warn}'>{t['length']} 字符</span><p>{check}</p>可读性 {score}",
                     f"主词前 80 字符　{'是' if t['front'] else '否'}<p>{joined(pos,'无完整匹配')}</p>",
                     button("applyTitle", "采用标题", i, bool(t["warnings"]))])
    out += [table(["候选标题", "检查结果", "命中词及字符位置", "操作"], rows),
            "<h3>推荐版未覆盖词</h3>"]
    points = [x["word"] for x in result["density"] if x["points"] and x["word"] in best["unplaced"]]
    blocked = [t["word"] for t in result["terms"] if t["blocked"] and t["word"] in best["unplaced"]]
    out.append(f"<p>五点建议已包含　{joined(points)}</p>")
    out.append(f"<p>描述或 ST 补位　{joined(w for w in best['unplaced'] if w not in points+blocked)}</p>")
    if blocked:
        out.append(f"<p class='note warn'>需要核实的词　{joined(blocked)}</p>")
    out.append("<p class='note'>位置从第 1 个字符起算。可读性从 10 分起，按长度、逗号数量和规则风险扣分，属于本地检查。仅采用标题会保留现有五点和描述。</p>")
    return "".join(out)


def render_bullets(result):
    checks = result["density"]
    count = sum(bool(x["points"]) for x in checks)
    out = [f"<h3>五点草案 · {count} 个关键词与短语</h3>",
           "<p>前三点先讲印花、尺寸和材质，后两点补充使用场景与搭配。</p>"]
    concerns = result["pains"]
    rows = []
    for i, text in enumerate(result["bullets"], 1):
        hook, rest = text.split("】", 1)
        pain = [p["text"] for p in concerns if p["point"] == i]
        hint = {2: "用明确尺寸回应选购疑问", 3: "将底色和印花分开说明"}.get(i, "")
        rows.append([f"0{i}", f"<b>{e(hook)}】</b> {e(rest)}", f"{len(text)}/200", joined(pain, hint or "—")])
    out += [table(["顺序", "钩子与正文", "字符", "回应的顾虑"], rows),
            button("applyBullets", "采用五点")]
    unverified = [x["text"] for x in concerns if not x["point"]]
    if unverified:
        out.append(f"<p class='note warn'>资料不足，未写成承诺　{joined(unverified)}</p>")
    if not concerns:
        out.append("<p class='note'>未输入竞品差评。用尺寸和面料两个常见选购问题示范，不代表真实顾客反馈。</p>")
    else:
        out.append("<p class='note'>只回应与商品资料相符的顾虑，不推断竞品缺陷或虚构性能。</p>")
    out.append("<h3>关键词密度检查 · 五点草案</h3>")
    out.append(table(["目标词", "依据", "出现位置", "状态"], [
        [e(t["word"]), t["source"], joined(f"第 {n} 点" for n in t["points"]),
         "<span class='chip ok'>已覆盖</span>" if t["points"] else "<span class='chip warn'>未覆盖</span>"]
        for t in checks]))
    blocked = {t["word"] for t in result["terms"] if t["blocked"]}
    out.append(f"<p>描述或 ST 补位　{joined(t['word'] for t in checks if not t['points'] and t['word'] not in blocked)}</p>")
    if blocked:
        out.append(f"<p class='note warn'>核实后再使用　{joined(sorted(blocked))}</p>")
    return "".join(out)


def render_layout(result):
    L = result["layout"]
    total = L["total"]
    pct = f"{100 * L['coverage']/total:.1f}%" if total else "无目标词"
    rows = [[e(key), joined(value)] for key, value in L["fields"].items()]
    out = [f"<h3>当前覆盖率 {pct} · {L['coverage']}/{total}</h3>",
           f"<p>按当前标题、五点、描述和 ST 的完整短语覆盖计数。仅替换为建议 ST 后，预计覆盖 {L['proposed']}/{total}。</p>",
           f"<p>当前 ST · {L['current_bytes']} 字节</p><p>{e(L['current_st'])}</p>",
           f"<h3>建议 Search Terms · {L['bytes']}/{L['st_limit']} 字节</h3>",
           f"<p class='note'>{e(L['st']) or '没有适合补充的词，建议保留现有内容。'}</p>",
           button("applyST", "采用 ST", disabled=not L["st"]),
           "<p class='note'>按输入搜索量从高到低筛选，未知量按输入顺序排后，剩余空间补充相关语义词。按 UTF-8 计数，过滤标题和五点中的词、常见介词及近似单复数。拆开的短语不算完整覆盖。</p>",
           "<h3>字段埋词地图</h3>", table(["字段", "完整命中的词或建议分配"], rows),
           f"<p>文件名草案　{e(L['filename'])}</p><p>alt 草案　{e(L['alt'])}</p>",
           "<p class='note'>A+、文件名和 alt 为规划建议，不改动现有文件，也不计入当前覆盖率。</p>",
           "<h3>未覆盖词与补位</h3>"]
    if L["actions"]:
        out.append(table(["未覆盖", "下一步"], [[e(t["word"]), t["action"]] for t in L["actions"]]))
    else:
        out.append("<p>目前没有遗漏的目标词。</p>")
    out.append(f"<h3>堆砌检查 · 标题与五点合计超过 {L['repeat']} 次</h3>")
    if L["risks"]:
        out.append(f"<p class='note warn'>{joined(f'{w} × {n}' for w,n in L['risks'].items())}</p>")
    else:
        out.append("<p class='note ok'>未发现超出设置次数的词根或目标短语。</p>")
    out.append("<h3>广告候选 · 自然文案未覆盖</h3>")
    if L["ads"]:
        out.append(table(["候选词", "输入搜索量", "建议"], [
            [e(t["word"]), e(t["volume"]) if t["volume"] is not None else "未知",
             "优先核实相关性后小额测试" if t["volume"] else "先验证需求"]
            for t in L["ads"]]))
    else:
        out.append("<p>暂无适合补投的未覆盖词。</p>")
    return "".join(out)


def render(r, config, result):
    return {"title-forge": render_titles(r, config, result),
            "bullet-writer": render_bullets(result),
            "keyword-layout": render_layout(result)}
