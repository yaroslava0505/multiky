#!/usr/bin/env python3
"""Генератор статичного сайту «Мультфільми за темами».

Читає data.json і src/style.css, складає готові HTML-сторінки в docs/.
Нічого доінсталювати не треба — лише Python 3.

    python3 build.py

Щоб додати мультфільм: допишіть обʼєкт у масив "items" у data.json і запустіть збірку.
Адресу сайту задайте у SITE_URL — від неї залежать canonical і sitemap.xml.
"""
import hashlib, io, json, os, re, shutil, html
from urllib.parse import urljoin
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs")
# Власний домен. Після купівлі впишіть його сюди — наприклад "multyky.com.ua" —
# і запустіть збірку: адреса, canonical, sitemap і файл CNAME оновляться самі.
DOMAIN = "multyky.com.ua"
SITE_URL = f"https://{DOMAIN}" if DOMAIN else "https://yaroslava0505.github.io/multiky"

# Аналітика без куків і без банера згоди. Впишіть код сайту з goatcounter.com
# (наприклад "multyky") — лічильник зʼявиться на всіх сторінках.
ANALYTICS = "multyky"
# Навчальні картки ще в розробці: поки False, сторінки /kartky/ і пункту меню на сайті немає.
CARDS_PUBLIC = False
# «Розвивашки»: False прибирає сторінки /rozvyvashky/ і пункт меню із сайту.
ACTIVITIES_PUBLIC = True
SITE_NAME = "Мультики українською"
FONTS = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;"
         "12..96,700;12..96,800&family=Spectral:ital,wght@0,400;0,600;1,400&"
         "family=IBM+Plex+Mono:wght@400;500&display=swap")

def load_data_js():
    """data.js — єдине джерело даних. Дістаємо з нього два JSON-літерали."""
    return load_js_const("data.js", "CATALOG_META"), load_js_const("data.js", "MOVIES")


def load_js_const(filename, name):
    """Читає JSON-літерал `const NAME = [...]` або `{...}` із файлу в src/."""
    src = io.open(os.path.join(ROOT, "src", filename), encoding="utf-8").read()
    start = src.index("const %s = " % name) + len("const %s = " % name)
    depth, i = 0, start
    while i < len(src):
        if src[i] in "[{":
            depth += 1
        elif src[i] in "]}":
            depth -= 1
            if depth == 0:
                return json.loads(src[start:i + 1])
        i += 1
    raise ValueError("не вдалося розібрати " + name)


def first_still(slug):
    """Перший кадр із stills.json — ним підміняємо постер, якщо свого малюнка нема."""
    return (STILLS.get(slug) or {}).get("images", [None])[0]


def has_art(it):
    """Картинка є: свій малюнок, зовнішня адреса або кадр із фільму."""
    return (it["poster"].startswith("http") or it["slug"] in POSTERS
            or bool(first_still(it["slug"])))


def poster_src(it, prefix=""):
    if it["poster"].startswith("http"):
        return it["poster"]
    if it["slug"] in POSTERS:
        return f'{prefix}{it["poster"]}?v={ASSET_V}'
    return first_still(it["slug"]) or ""


def available_posters():
    art = os.path.join(ROOT, "src", "art")
    if not os.path.isdir(art):
        return set()
    return {os.path.splitext(f)[0] for f in os.listdir(art) if f.endswith(".webp")}


def asset_version():
    """Короткий хеш усіх ресурсів. Підставляється до адрес як ?v=…,
    щоб після зміни стилів чи картинок браузер не показував стару версію."""
    h = hashlib.sha1()
    for name in ("style.css", "app.js", "data.js", "cards.js", "cards-data.js", "play.js"):
        h.update(open(os.path.join(ROOT, "src", name), "rb").read())
    for folder in ("art", "audio"):
        base = os.path.join(ROOT, "src", folder)
        for dirpath, dirnames, files in sorted(os.walk(base)):
            dirnames.sort()
            for f in sorted(files):
                full = os.path.join(dirpath, f)
                h.update(os.path.relpath(full, base).encode("utf-8"))
                h.update(open(full, "rb").read())
    return h.hexdigest()[:8]


ASSET_V = asset_version()
with open(os.path.join(ROOT, "src", "stills.json"), encoding="utf-8") as gallery_file:
    STILLS = json.load(gallery_file)
POSTERS = available_posters()
META, MOVIES = load_data_js()
CARD_SETS = load_js_const("cards-data.js", "CARD_SETS")
THEMES = META["themes"]
SERVICES = META["services"]

# генератор сторінок працює зі старими короткими ключами — перекладаємо
ITEMS = [{
    "slug": m["id"], "t": m["title"], "o": m["originalTitle"], "y": m["year"],
    "co": m["country"], "f": "series" if m["format"] in ("short", "series") else "film",
    "d": m["duration"], "age": m["ageMin"], "th": m["themes"], "desc": m["description"],
    "more": m["value"], "ask": m["question"], "story": m.get("story", ""), "sv": m["service"], "poster": m["poster"], "yt": m.get("youtubeId"), "links": m.get("watchLinks", []), "format": m["format"],
    "ytlang": m.get("videoLang", "uk"), "agegrp": m["age"],
    "seo_t": m.get("seoTitle"), "seo_d": m.get("seoDescription"),
    "guide": m.get("parentGuide"), "trailer": m.get("trailerId"),
} for m in MOVIES]
TH = {t["k"]: t for t in THEMES}
pages = []  # (шлях, пріоритет) для sitemap


def e(s):
    return html.escape(str(s), quote=True)


def plural(n, forms=("назва", "назви", "назв")):
    a, b = n % 10, n % 100
    if a == 1 and b != 11:
        return forms[0]
    if 2 <= a <= 4 and not (12 <= b <= 14):
        return forms[1]
    return forms[2]


MULTYK = ("мультик", "мультики", "мультиків")


def theme_count(k):
    return sum(1 for i in ITEMS if k in i["th"])


def head(title, desc, prefix, path, extra="", image=None, image_alt=None):
    canon = SITE_URL.rstrip("/") + "/" + path if "ЗАМІНІТЬ" not in SITE_URL else ""
    image = image or f"{SITE_URL}/art/hero.webp"
    image_alt = image_alt or SITE_NAME
    tags = [
        '<!doctype html>',
        '<html lang="uk">',
        '<head>',
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<title>{e(title)}</title>',
        f'<meta name="description" content="{e(desc)}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{e(SITE_NAME)}">',
        '<meta property="og:locale" content="uk_UA">',
        f'<meta property="og:image" content="{e(image)}">',
        f'<meta property="og:image:alt" content="{e(image_alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
        f'<meta name="twitter:image" content="{e(image)}">',
        f'<meta name="twitter:image:alt" content="{e(image_alt)}">',
    ]
    if canon:
        tags += [f'<link rel="canonical" href="{e(canon)}">',
                 f'<meta property="og:url" content="{e(canon)}">']
    tags += [
        (f'<script data-goatcounter="https://{ANALYTICS}.goatcounter.com/count" '
         f'async src="//gc.zgo.at/count.js"></script>' if ANALYTICS else ''),
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        f'<link rel="stylesheet" href="{FONTS}">',
        f'<link rel="stylesheet" href="{prefix}style.css?v={ASSET_V}">',
        f'<link rel="icon" href="{prefix}favicon.svg?v={ASSET_V}" type="image/svg+xml">',
        f'<link rel="icon" href="{prefix}favicon.ico?v={ASSET_V}" sizes="any">',
        f'<link rel="icon" href="{prefix}favicon-192.png?v={ASSET_V}" type="image/png" sizes="192x192">',
        f'<link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png?v={ASSET_V}">',
        extra,
        '</head>',
        '<body>',
    ]
    return "\n".join(t for t in tags if t)


def bar(prefix, current=""):
    nav = [("Мультики", prefix + "index.html" if prefix else "index.html", "home"),
           ("Ігри", prefix + "ihry/", "ihry")]
    if ACTIVITIES_PUBLIC:
        nav.append(("Розвивашки", prefix + "rozvyvashky/", "rozvyvashky"))
    if CARDS_PUBLIC:
        nav.append(("Картки", prefix + "kartky/", "kartky"))
    nav.append(("Як обираємо", prefix + "pro/", "pro"))
    parts = []
    for t, u, k in nav:
        cur = ' aria-current="page"' if k == current else ''
        parts.append('<a href="%s"%s>%s</a>' % (e(u), cur, e(t)))
    links = "".join(parts)
    home = prefix if prefix else "./"
    icon = (
        '<svg viewBox="0 0 40 40" aria-hidden="true" fill="currentColor">'
        '<path d="M4 15 34 5l-2-5L2 10zM3 17h34v18a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3z"/>'
        '<path d="m16 22 10 6-10 6z" fill="#fff8ee"/>'
        '</svg>'
    )
    name = ('<span>Мультики<br><span class="brand-accent">українською</span></span>'
            if current == "home"
            else '<span>Мультики <span class="brand-accent">українською</span></span>')
    brand = icon + name
    return (f'<div class="bar"><div class="wrap">'
            f'<a class="brand" href="{e(home)}">{brand}</a>'
            f'<form class="bar-search" role="search" action="{e(home)}">'
            f'<input type="search" name="q" placeholder="Пошук мультика" aria-label="Пошук мультика" autocomplete="off">'
            f'<button type="submit" aria-label="Шукати"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
            f'stroke="currentColor" stroke-width="2.4" aria-hidden="true"><circle cx="10" cy="10" r="6"/><path d="M15 15l5 5"/></svg></button></form>'
            f'<nav>{links}</nav></div></div>')


def site_footer(prefix):
    return (f'<footer class="site"><div class="wrap">'
            f'<p>Для батьків і вихователів: {len(ITEMS)} {plural(len(ITEMS), MULTYK)} '
            f'українською — за темами й за віком. '
            f'Вік — орієнтир, а не правило.</p>'
            f'<p class="foot-ages">За віком: '
            + " · ".join(f'<a href="{e(prefix)}vik/{a["slug"]}/">{e(a["h1"].replace("для дітей ", ""))}</a>'
                         for a in AGES)
            + f'</p>'
            f'<p><a href="{e(prefix)}pro/">Як ми обираємо мультики і де їх дивитися</a></p>'
            f'</div></footer>')


def theme_rail(prefix, active_slug=None, as_links=True):
    rows = []
    for t in THEMES:
        attrs = f'style="--c:var(--t-{t["k"]})"'
        if as_links:
            cur = ' aria-current="page"' if t["slug"] == active_slug else ""
            rows.append(f'<a class="theme-btn" {attrs}{cur} href="{prefix}temy/{t["slug"]}/">'
                        f'<span class="dot"></span><span>{e(t["label"])}</span>'
                        f'<span class="n">{theme_count(t["k"])}</span></a>')
        else:
            rows.append(f'<button type="button" class="theme-btn" {attrs} aria-pressed="false" '
                        f'data-k="{t["k"]}"><img src="art/{t["k"]}.webp" alt="" width="360" height="152">'
                        f'<span class="theme-name"><span>{e(t["label"])}</span>'
                        f'<span class="n">{theme_count(t["k"])}</span></span></button>')
    return "\n".join(rows)


def meta_line(it):
    return (f'<p class="meta"><span>{it["y"]}</span><span>·</span><span>{e(it["co"])}</span>'
            f'<span>·</span><span>{e(it["d"])}</span><span>·</span>'
            f'<span class="age">{it["age"]}+</span></p>')


def tags_line(it, prefix):
    out = []
    for k in it["th"]:
        t = TH[k]
        out.append(f'<a class="tag" style="--tc:var(--t-{k})" href="{prefix}temy/{t["slug"]}/">'
                   f'{e(t["label"])}</a>')
    return '<div class="tags">' + "".join(out) + "</div>"


def where_line(it):
    sv = SERVICES[it["sv"]]
    return (f'<p class="where"><span>Де шукати</span><b>{e(sv["n"])}</b>'
            f'<i>{e(sv["note"])}</i></p>')


def player_note(it):
    """Підпис над плеєром: якою мовою звучить вбудоване відео."""
    text = {"en": "Відео англійською — українська озвучка є на сервісах нижче",
            "none": "Відео без слів",
            "uk": "Відео українською"}.get(it["ytlang"], "")
    return f'<p class="player-lang">{e(text)}</p>' if text else ""


def also_poster(o):
    """Постер у блоці «Ще про…» — сусідні картки лежать поруч у /mult/."""
    if not has_art(o):
        return ""
    return (f'<a class="theme-poster" href="../{e(o["slug"])}/" tabindex="-1" aria-hidden="true">'
            f'<img src="{e(poster_src(o, "../../"))}" alt="" loading="lazy"></a>')


def card(it, prefix, tag="h2"):
    main = it["th"][0]
    orig = (f'<p class="orig">{e(it["o"])}</p>') if it["o"] != it["t"] else ""
    poster = (
        f'<a class="theme-poster" href="{prefix}mult/{e(it["slug"])}/" tabindex="-1" aria-hidden="true">'
        f'<img src="{e(poster_src(it, prefix))}" alt="" loading="lazy"></a>'
        if has_art(it) else ""
    )
    return (f'<article class="item" style="--c:var(--t-{main})">'
            f'{poster}{meta_line(it)}'
            f'<{tag} class="t"><a href="{prefix}mult/{it["slug"]}/">{e(it["t"])}</a></{tag}>'
            f'{orig}'
            f'<p class="desc">{e(it["desc"])}</p>'
            f'{tags_line(it, prefix)}'
            f'{where_line(it)}'
            f'<p class="ask"><span>Питання після перегляду</span>{e(it["ask"])}</p>'
            f'</article>')


def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)


# ---------------------------------------------------------------- головна
def build_home():
    shell = io.open(os.path.join(ROOT, "src", "index.html"), encoding="utf-8").read()
    shell = (shell.replace("__BAR__", bar("", "home")).replace("__FOOTER__", site_footer(""))
             .replace("__GAMES__", games_strip()))
    for name in ("data.js", "app.js"):
        shell = shell.replace(f'src="{name}"', f'src="{name}?v={ASSET_V}"')
    body = head(
        "Мультики українською для дітей — що подивитися з дитиною",
        f"{len(ITEMS)} мультиків українською за віком від 2 до 9 років і за темами: "
        "про дружбу, емоції, сімʼю. Повчальні та розвиваючі, частину можна "
        "дивитися безкоштовно.",
        "", "",
        extra='<script>window.POSTERS=%s;window.ASSET_V=%s;window.STILLS=%s</script>'
             % (json.dumps(sorted(POSTERS)), json.dumps(ASSET_V),
                json.dumps({k: v["images"][0] for k, v in STILLS.items() if v.get("images")},
                           ensure_ascii=False))) + "\n" + shell + "\n</body>\n</html>\n"
    write("index.html", body)
    pages.append(("", "1.0"))


# ---------------------------------------------------------------- сторінка теми
def build_theme(t):
    sel = sorted([i for i in ITEMS if t["k"] in i["th"]], key=lambda x: (x["age"], x["t"]))
    n = len(sel)
    long_title = f'Мультики про {t["gen"]} українською — {n} {plural(n, MULTYK)} для дітей'
    title = long_title if len(long_title) <= 60 else \
        f'Мультики про {t["gen"]} — {n} {plural(n, MULTYK)} українською'
    desc = f'{n} {plural(n, MULTYK)} про {t["gen"]} українською: для дітей від ' \
           f'{min(i["age"] for i in sel)} років, з тривалістю, сервісом для України ' \
           f'і питанням для розмови після перегляду.'
    body = f"""{head(title, desc, "../../", f'temy/{t["slug"]}/')}
{bar("../../")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow"><a href="../../">Усі мультики</a> · тема</p>
  <h1>Мультики про <em>{e(t["gen"])}</em></h1>
  <p class="lede">{e(t["intro"])}</p>
</header>
<div class="shell">
  <nav class="rail" aria-label="Теми">
    <p class="rail-title">Інші теми</p>
    <div class="theme-list">
{theme_rail("../../", active_slug=t["slug"])}
    </div>
  </nav>
  <section>
    <p class="count">{n} {plural(n)} · від {min(i["age"] for i in sel)}+ до {max(i["age"] for i in sel)}+</p>
    <div class="grid">
{chr(10).join(card(i, "../../") for i in sel)}
    </div>
  </section>
</div>
</div>
{site_footer("../../")}
</body>
</html>
"""
    write(f'temy/{t["slug"]}/index.html', body)
    pages.append((f'temy/{t["slug"]}/', "0.9"))



# ---------------------------------------------------------------- сторінки за віком
# Назви підібрані під те, як люди справді шукають: «мультики для дітей 4 5 років».
AGES = [
    {"slug": "2-3-roky", "lo": 0, "hi": 3, "h1": "для дітей 2–3 років",
     "query": "для дітей 2 3 роки", "gen": "наймолодших",
     "intro": "Перші мультики в житті дитини. Короткі серії без злодіїв і гучних "
              "конфліктів, повільний темп, прості сюжети про щоденні справи: погратися, "
              "поїсти, помиритися. Такі історії не перезбуджують перед сном, і їх зручно "
              "дивитися по одній серії."},
    {"slug": "4-5-rokiv", "lo": 4, "hi": 5, "h1": "для дітей 4–5 років",
     "query": "для дітей 4 5 років", "gen": "дошкільнят",
     "intro": "Вік, коли дитина вже тримає увагу на цілій історії та впізнає себе в "
              "героях. Тут зʼявляються перші справжні конфлікти — ревнощі, страх темряви, "
              "образа на друга — і разом із ними перші приклади, як із цим упоратися.",
     "seo_title": "Мультики для дітей 4–5 років українською — що подивитися",
     "seo_desc": "{n} {mult} для дітей 4–5 років українською: Моана, Тоторо, Крижане серце, "
                 "Тачки та інші. Про що кожен, скільки триває і де легально дивитися."},
    {"slug": "6-7-rokiv", "lo": 6, "hi": 7, "h1": "для дітей 6–7 років",
     "query": "для дітей 6 7 років", "gen": "молодших школярів",
     "intro": "Найбільший розділ. Дитина йде в школу, і мультики стають "
              "складнішими: тут уже є несправедливість, втрата, тиск однолітків. Саме в "
              "цьому віці історія може вперше по-справжньому зачепити — тому поруч із "
              "кожною назвою написано, що саме може налякати."},
    {"slug": "8-9-rokiv", "lo": 8, "hi": 99, "h1": "для дітей 8–9 років і старших",
     "query": "для дітей 8 9 років", "gen": "старших дітей",
     "intro": "Для тих, кому прості історії вже нудні. Тут є війна, дорослішання, "
              "складні рішення й герої, які помиляються по-справжньому. Більшість цих "
              "мультфільмів дорослим цікаво дивитися разом із дитиною."},
]

# Порадник під добіркою: (заголовок, абзац). Рекомендації щодо часу — ВООЗ (2019) та AAP.
AGE_GUIDES = {
    "2-3-roky": [
        ("Скільки дивитися",
         "Всесвітня організація охорони здоровʼя радить дітям 2–4 років не більше години "
         "перед екраном на день — і чим менше, тим краще. Американська академія педіатрії "
         "радить так само: до години якісних програм, бажано разом із дорослим. Для 2–3 років "
         "це одна-дві короткі серії, а не повнометражний фільм."),
        ("Що обирати",
         "Повільний темп, мало героїв, прості щоденні ситуації й повтори. Варто уникати "
         "швидкого монтажу, різких звуків і злодіїв: у цьому віці дитина ще погано відділяє "
         "екран від реальності й лякається всерйоз. Тому в добірці переважають короткі серіали "
         "на кшталт «Блуї», «Пані Юлі» чи «Совеняти Хоп-Хопа»."),
        ("Як дивитися разом",
         "Сідайте поруч і коментуйте: «Дивись, Блуї засмутилася — як думаєш, чому?» Так "
         "дитина вчиться називати емоції. Дивитися ту саму серію вдесяте — нормально: малюки "
         "вчаться через повтор. А погратися потім у побачене дає більше, ніж нова серія."),
    ],
    "4-5-rokiv": [
        ("Скільки дивитися",
         "Рекомендація ВООЗ і педіатрів для цього віку та сама — до години на день. "
         "Повнометражний мультфільм триває 80–110 хвилин, тому його зручно ділити на два "
         "вечори. У кожній картці вказано тривалість, а для серіалів — довжину однієї серії."),
        ("Перші страшні сцени",
         "Саме тепер у мультиках зʼявляються лиходії, погоні й сумні моменти — як загибель "
         "батьків у «Крижаному серці» чи лавова істота в «Моані». Не вимикайте мультик різко: "
         "поставте на паузу, обійміть і скажіть, що далі все буде добре. На сторінках деяких "
         "мультфільмів є розділ «Для батьків» із переліком таких моментів."),
        ("Розмова після перегляду",
         "У 4–5 років дитина вже може переказати історію й пояснити, чому герой так вчинив. "
         "Під кожним мультфільмом є питання для розмови. Ставити його краще не одразу після "
         "титрів, а трохи згодом — за вечерею чи перед сном."),
    ],
    "6-7-rokiv": [
        ("Що змінюється зі школою",
         "Дитина йде до школи, і мультфільми стають розмовою про нові речі: як знайти друзів, "
         "як пережити невдачу, як бути собою серед інших. Тепер уже можна дивитися повнометражні "
         "історії цілком і говорити про складніші теми — втрату в «Коко» чи «Вперед і вгору», "
         "емоції в «Думками навиворіт»."),
        ("Скільки дивитися",
         "Для школярів педіатри не називають точної кількості годин, але радять домовитися "
         "про сталі правила: екран не замість сну, руху й живого спілкування. Фахівці зі сну "
         "радять вимикати екрани приблизно за годину до сну, тож вечірній мультфільм краще "
         "починати раніше."),
        ("Українські мультфільми",
         "У добірці багато українських стрічок — «Гуллівер повертається», «Микита Кожумʼяка», "
         "«Клара та чарівний дракон», «Викрадена принцеса». Вони звучать українською в оригіналі, "
         "а не в дубляжі, і часто спираються на наші легенди й літературу — гарний місток до "
         "книжок, які дитина читатиме в школі."),
    ],
}


def build_age(a):
    sel = sorted([i for i in ITEMS if a["lo"] <= i["age"] <= a["hi"]],
                 key=lambda x: (x["age"], x["t"]))
    n = len(sel)
    long_title = f'Мультики {a["query"]} українською — {n} {plural(n, MULTYK)}'
    title = long_title if len(long_title) <= 60 else f'Мультики {a["query"]} — {n} {plural(n, MULTYK)}'
    desc = (f'{n} {plural(n, MULTYK)} {a["query"]}, українською: про що кожен, '
            f'скільки триває, де легально дивитися в Україні та що спитати в дитини '
            f'після перегляду.')
    age_guide = ""
    if a["slug"] in AGE_GUIDES:
        age_guide = ('<section class="prose age-guide">'
                     f'<h2>Порадник для батьків дітей {e(a["h1"].replace("для дітей ", ""))}</h2>'
                     + "".join(f"<h3>{e(h)}</h3><p>{e(p)}</p>" for h, p in AGE_GUIDES[a["slug"]])
                     + "</section>")
    title = a.get("seo_title", title)
    if "seo_desc" in a:
        desc = a["seo_desc"].format(n=n, mult=plural(n, MULTYK))
    rows = []
    for o in AGES:
        cur = ' aria-current="page"' if o["slug"] == a["slug"] else ""
        cnt = sum(1 for i in ITEMS if o["lo"] <= i["age"] <= o["hi"])
        rows.append(
            '<a class="theme-btn" style="--c:var(--accent-text)"%s href="../%s/">'
            '<span class="dot"></span><span>%s</span><span class="n">%d</span></a>'
            % (cur, e(o["slug"]), e(o["h1"].capitalize()), cnt))
    others = "".join(rows)
    body = f"""{head(title, desc, "../../", f'vik/{a["slug"]}/')}
{bar("../../")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow"><a href="../../">Усі мультики</a> · вік</p>
  <h1>Мультики <em>{e(a["h1"])}</em></h1>
  <p class="lede">{e(a["intro"])}</p>
</header>
<div class="shell">
  <nav class="rail" aria-label="Вік">
    <p class="rail-title">Інший вік</p>
    <div class="theme-list">
{others}
    </div>
    <p class="rail-title" style="margin-top:18px">Теми</p>
    <div class="theme-list">
{theme_rail("../../")}
    </div>
  </nav>
  <section>
    <p class="count">{n} {plural(n)} для {e(a["gen"])}</p>
    <div class="grid">
{chr(10).join(card(i, "../../") for i in sel)}
    </div>
  </section>
</div>
{age_guide}
</div>
{site_footer("../../")}
</body>
</html>
"""
    write(f'vik/{a["slug"]}/index.html', body)
    pages.append((f'vik/{a["slug"]}/', "0.9"))


# ---------------------------------------------------------------- сторінка мультфільму
def build_item(it):
    main = TH[it["th"][0]]
    sv = SERVICES[it["sv"]]
    kind = {"series": "Серіал", "short": "Короткі серії", "full": "Мультфільм"}.get(
        it["format"], "Мультфільм"
    )
    kind_word = "мультсеріал" if it["f"] == "series" else "мультик"
    # у пошуку видно близько 60 символів — для довгих назв беремо коротший варіант
    if it.get("yt") and it["ytlang"] == "uk":
        variants = [f'{it["t"]} ({it["y"]}) — дивитися українською, {it["age"]}+',
                    f'{it["t"]} — дивитися українською, {it["age"]}+',
                    f'{it["t"]} — українською, {it["age"]}+',
                    f'{it["t"]} — {it["age"]}+']
    else:
        variants = [f'{it["t"]} ({it["y"]}) — {kind_word} від {it["age"]} років, де дивитися',
                    f'{it["t"]} — {kind_word} від {it["age"]} років, де дивитися',
                    f'{it["t"]} — {kind_word} {it["age"]}+, де дивитися',
                    f'{it["t"]} — {it["age"]}+, де дивитися']
    title = next((v for v in variants if len(v) <= 60), variants[-1])
    intro = f'{kind_word.capitalize()} українською, {it["age"]}+, {it["d"]}. '
    summary = " ".join(it["desc"].split())
    if len(intro + summary) > 158:
        summary = summary[:157 - len(intro)].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    desc = intro + summary
    # для назв, які часто шукають, заголовок і опис у пошуку підібрані вручну (seoTitle у data.js)
    title = it["seo_t"] or title
    desc = it["seo_d"] or desc
    path = f'mult/{it["slug"]}/'
    canonical = f"{SITE_URL}/{path}"
    gallery = STILLS.get(it["slug"], {})
    frames = gallery.get("images", [])
    poster = urljoin(f"{SITE_URL}/", poster_src(it)) if has_art(it) else None
    share = frames[0] if frames else poster
    if frames:
        source = gallery["source"]
        host = source.split("/")[2]
        source_name = {
            "www.ghibli.jp": "Studio Ghibli",
            "www.themoviedb.org": "TMDB",
            "www.youtube.com": "відео на YouTube",
        }.get(host, "Джерело")
    image_alt = f'Кадр — {it["t"]}' if frames else f'Ілюстрація — {it["t"]}'
    media = {
        "@type": "TVSeries" if it["f"] == "series" else "Movie",
        "name": it["t"],
        "alternateName": it["o"],
        "datePublished": str(it["y"]),
        "countryOfOrigin": {"@type": "Country", "name": it["co"]},
        "genre": ["Animation"],
        "description": it["desc"],
    }
    if share:
        media["image"] = frames or [share]
    minutes = re.search(r"(\d+)\s*хв", it["d"])
    if minutes and it["f"] != "series":
        media["duration"] = f"PT{minutes[1]}M"
    crumbs = [
        ("Усі мультики", f"{SITE_URL}/"),
        (main["label"], f'{SITE_URL}/temy/{main["slug"]}/'),
        (it["t"], canonical),
    ]
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": canonical, "url": canonical, "name": title,
         "inLanguage": "uk", "description": desc, "mainEntity": media,
         "breadcrumb": {"@id": canonical + "#breadcrumbs"}},
        {"@type": "BreadcrumbList", "@id": canonical + "#breadcrumbs", "itemListElement": [
            {"@type": "ListItem", "position": index, "name": name, "item": url}
            for index, (name, url) in enumerate(crumbs, 1)
        ]},
    ]}
    ld = ('<script type="application/ld+json">'
          + json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c") + '</script>')
    others = [x for x in ITEMS if x["slug"] != it["slug"] and it["th"][0] in x["th"]]
    others = sorted(others, key=lambda x: abs(x["age"] - it["age"]))[:3]
    also = ""
    if others:
        also = (f'<section class="also"><h2>Ще про {e(main["gen"])}</h2><div class="also-grid">'
                + "".join(
                    f'<article style="--c:var(--t-{o["th"][0]})">'
                    f'{also_poster(o)}{meta_line(o)}'
                    f'<h3 class="t"><a href="../{o["slug"]}/">{e(o["t"])}</a></h3>'
                    f'<p class="desc">{e(o["desc"])}</p></article>' for o in others)
                + '</div></section>')
    orig = f'<p class="orig">{e(it["o"])}</p>' if it["o"] != it["t"] else ""
    player = (
        f'<div class="player-static">{player_note(it)}<iframe loading="lazy" '
        f'src="https://www.youtube-nocookie.com/embed/{e(it["yt"])}?rel=0&amp;modestbranding=1&amp;hl=uk&amp;cc_lang_pref=uk&amp;cc_load_policy=1" '
        f'title="Відеоплеєр YouTube" allowfullscreen '
        f'allow="accelerometer; autoplay; encrypted-media; picture-in-picture; fullscreen">'
        f'</iframe></div>') if it.get("yt") else ""
    story = f'<p>{e(it["story"])}</p>' if it["story"] else ""
    guide = ""
    if it["guide"]:
        parts = [(k, h) for k, h in (("scary", "Що може налякати або засмутити"),
                                     ("talk", "Про що ще поговорити"),
                                     ("know", "Корисно знати"))
                 if it["guide"].get(k)]
        guide = ('<section class="film-description film-guide"><h2>Для батьків</h2>'
                 + "".join(f'<h3>{h}</h3><ul>'
                           + "".join(f"<li>{e(x)}</li>" for x in it["guide"][k]) + "</ul>"
                           for k, h in parts)
                 + "</section>")
    shots = frames if frames else ([poster] if poster else [])
    cover = ""
    if shots:
        imgs = []
        for n, url in enumerate(shots):
            attrs = ' class="is-active" fetchpriority="high"' if n == 0 else ' loading="lazy"'
            alt = e(image_alt) if n == 0 else ""
            imgs.append('<img src="%s" alt="%s"%s>' % (e(url), alt, attrs))
        dots = ""
        if len(shots) > 1:
            dots = '<div class="shot-dots" role="group" aria-label="Кадри">' + "".join(
                '<button type="button" aria-label="Кадр %d"%s></button>'
                % (n + 1, ' aria-current="true"' if n == 0 else "")
                for n in range(len(shots))) + "</div>"
        if frames:
            caption = "Кадр"
        elif it["poster"].startswith("http"):
            caption = "Обкладинка відео"
        else:
            caption = "Ілюстрація"
        if frames:
            caption += ' · <a href="%s">%s</a>' % (e(source), e(source_name))
        if len(shots) > 1:
            caption += " · %d кадри" % len(shots) if len(shots) < 5 else " · %d кадрів" % len(shots)
        cover = ('<figure class="film-cover film-shots">'
                 '<div class="shots">%s%s</div>'
                 '<figcaption>%s</figcaption></figure>' % ("".join(imgs), dots, caption))
    trailer = (
        '<div class="film-trailer"><h2>Офіційний трейлер</h2><div class="player-static">'
        f'<iframe loading="lazy" src="https://www.youtube-nocookie.com/embed/{e(it["trailer"])}?rel=0&amp;hl=uk" '
        f'title="Офіційний трейлер: {e(it["t"])}" allow="encrypted-media; picture-in-picture; fullscreen" '
        'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div></div>') if it.get("trailer") else ""
    stills = ""
    watch_links = "".join(
        f'<a class="btn-watch" href="{e(link["url"])}">{e(link["name"])}</a>'
        for link in it["links"]
    )
    body = f"""{head(title, desc, "../../", path, extra=ld, image=share, image_alt=image_alt)}
{bar("../../")}
<main class="wrap film-page">
<header class="page-head film-heading">
  <nav class="eyebrow" aria-label="Навігаційний шлях"><a href="../../">Усі мультики</a> · <a href="../../temy/{main["slug"]}/">{e(main["label"])}</a></nav>
  <h1>{e(it["t"])}</h1>
  {orig}
  <ul class="film-facts" aria-label="Про мультфільм">
    <li>{it["age"]}+ <span>орієнтир</span></li><li>{e(it["d"])}</li><li>{kind}</li><li>{it["y"]}</li><li>{e(it["co"])}</li>
  </ul>
</header>
<div class="film-layout">
  <div class="film-main">
    {cover}
    {trailer}
  </div>
  <aside class="film-aside">
    <section class="film-question" style="--c:var(--t-{it["th"][0]})">
      <h2>Після перегляду</h2>
      <p>{e(it["ask"])}</p>
    </section>
    <section class="film-watch">
      <h2>Де дивитися в Україні</h2>
      <p><strong>{e(sv["n"])}</strong></p>
      <p>{e(sv["note"])}</p>
      <div class="film-watch-links">{watch_links}</div>
    </section>
    {game_hint(it["age"], "../../")}
  </aside>
</div>
<div class="film-wide">
  {player}
  <section class="film-description">
    <h2>Про що історія</h2>
    <p>{e(it["desc"])}</p>
    {story}
    <p>{e(it["more"])}</p>
    {tags_line(it, "../../")}
  </section>
  {guide}
  {stills}
</div>
{also}
</main>
{site_footer("../../")}
<script src="../../film.js?v={ASSET_V}" defer></script>
</body>
</html>
"""
    write(f'mult/{it["slug"]}/index.html', body)
    pages.append((f'mult/{it["slug"]}/', "0.8"))


# ---------------------------------------------------------------- про каталог
def build_about():
    rows = {}
    for i in ITEMS:
        rows.setdefault(SERVICES[i["sv"]]["g"], []).append(i)
    names = {"ua": "sweet.tv або Megogo", "nf": "Netflix", "atv": "Apple TV",
             "free": "YouTube, безкоштовно", "rent": "Прокат поштучно"}
    svc_list = "".join(
        f'<li><b>{e(names[g])}</b> — {len(v)} назв: '
        + ", ".join(e(x["t"]) for x in sorted(v, key=lambda x: x["t"])[:6])
        + ("…" if len(v) > 6 else "") + "</li>"
        for g, v in sorted(rows.items(), key=lambda kv: -len(kv[1])))
    body = f"""{head("Як обрати мультик дитині — за віком і темою",
        "Як обрати мультик за віком дитини, що означають вікові позначки й де мультики "
        "українською легально доступні: sweet.tv, Megogo, Netflix, Apple TV, YouTube.", "../", "pro/")}
{bar("../", "pro")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow"><a href="../">Усі мультики</a> · про проєкт</p>
  <h1>Як ми обираємо мультики</h1>
  <p class="lede">Коротко про принцип відбору, про те, що означає вік у карточках,
  і про те, де мультфільми легально доступні українському глядачеві.</p>
</header>
<div class="prose">
  <h2>Принцип відбору</h2>
  <p>У каталозі немає рейтингів і немає «найкращих мультфільмів усіх часів». Є один критерій:
  після цієї історії з дитиною можна поговорити про щось важливе — і буде про що. Тому тем вісім,
  а не двадцять, і кожна назва має не більше трьох тем: та, що стоїть першою, — головна,
  вона й задає колір картки.</p>
  <p>Теми позначені так, як їх бачить дитина, а не як їх описує студія. «Вперед і вгору»
  формально пригода, фактично — розмова про втрату. «Енканто» формально мюзикл про магію,
  фактично — про тиск очікувань у родині.</p>

  <h2>Що означає вік</h2>
  <p>Вік у картці — орієнтир, а не правило. Він враховує не складність мови, а силу емоційних
  сцен: дитина, яка легко лякається, і в шість років може не бути готова до «Коко», а інша
  спокійно подивиться у чотири. Для назв із напруженими епізодами це сказано прямо в описі
  на сторінці мультфільму.</p>
  <p>Тривалість серіалів указана на одну серію — це допомагає планувати вечір, коли
  домовленість «одна серія» має залишитися домовленістю.</p>

  <h2>Питання після перегляду</h2>
  <p>До кожної назви є одне питання. Воно сформульоване так, щоб не перевіряти, чи дитина
  зрозуміла сюжет, а щоб запросити її говорити про себе. Питати краще не одразу після фінальних
  титрів, а трохи згодом — за вечерею або перед сном.</p>

  <h2>Де це дивитися в Україні</h2>
  <p><b>Disney+ в Україні офіційно не працює</b>, тому мультфільми Disney і Pixar шукайте на
  <b>sweet.tv</b> — у сервісу прямий контракт із Disney на територію України, і український
  дубляж входить у підписку — або на <b>Megogo</b>, який продовжив контракт із Disney
  у 2025 році.</p>
  <p><b>Netflix</b> працює в Україні, має український інтерфейс і права на всю бібліотеку
  Studio Ghibli поза США, Канадою та Японією. Але український дубляж там є не в кожної назви —
  часто це англійська мова з субтитрами.</p>
  <p><b>Apple TV</b> з вересня 2026 входить у будь-який платний план iCloud+, від $0.99 на місяць;
  окремою підпискою його в Україні не продають.</p>
  <ul>{svc_list}</ul>
  <p>Доступність змінюється щомісяця. Перед переглядом конкретної назви варто перевірити її
  на justwatch.com/ua — він показує всі легальні сервіси для України одним списком. Піратські
  сайти з «безкоштовно онлайн» не раджу: там немає стабільного українського дубляжу й повно
  рекламних вікон, на які дитина натисне раніше за вас.</p>

  <h2>Як додати мультик</h2>
  <p>Усі дані лежать в одному файлі <b>data.json</b>: вісім тем і масив назв. Щоб додати
  мультфільм, допишіть обʼєкт у «items» і запустіть <b>python3 build.py</b> — сторінки,
  перелінковка між темами і sitemap перезберуться самі.</p>
</div>
</div>
{site_footer("../")}
</body>
</html>
"""
    write("pro/index.html", body)
    pages.append(("pro/", "0.6"))


GAMES = [
    {
        "slug": "neuronchyk", "name": "Нейрончик",
        "tagline": "Щоденні нейроігри для дітей 4–8 років",
        "benefit": "Чим корисна: щодня в ігровій формі тренує сім навичок, які важко "
                   "розвинути просто розмовами, — увагу, пам’ять, самоконтроль, гнучкість "
                   "мислення, просторову уяву, логіку й координацію обох рук. Без оцінок "
                   "і тиску: дитина грає у своєму темпі, а прогрес видно в застосунку.",
        "desc": "27 ігор у семи напрямах. З кожного напряму перші дві гри безкоштовні, "
                "решта відкривається однією покупкою «Повна версія» — без підписки. "
                "Працює офлайн, без реклами й акаунтів; вхід у батьківські налаштування "
                "захищено прикладом на додавання.",
        "short": "Увага, пам’ять і самоконтроль — по кілька хвилин щодня. 4–8 років.",
        "age": "4–8 років", "price": "Безкоштовно + одна покупка «Повна версія»",
        "appstore": "https://apps.apple.com/ua/app/%D0%BD%D0%B5%D0%B9%D1%80%D0%BE%D0%BD%D1%87%D0%B8%D0%BA/id6833910355",
    },
    {
        "slug": "foxi", "name": "Фоксі. Вчимося разом",
        "tagline": "Навчальна гра для дітей 3–5 років українською",
        "benefit": "Чим корисна: закладає базу перед школою — літери, цифри, мовлення "
                   "й дрібну моторику — а заразом логіку, увагу й уважність до кольору "
                   "та форми. Лисеня Фоксі хвалить за кожен крок, тож дитина звикає "
                   "пробувати, а не боятися помилитися.",
        "desc": "Вісім напрямів: літери, цифри, кольори й форми, логіка та увага, "
                "мовлення, дрібна моторика, читання з 5 років і нейроігри. Застосунок "
                "питає вік і улюблені теми дитини й сам підбирає наступну гру. "
                "Повністю офлайн, без реклами, акаунтів і збору даних.",
        "short": "Літери, цифри й мовлення перед школою — разом із лисеням. 3–5 років.",
        "age": "3–5 років", "price": "Повністю безкоштовно",
        "appstore": "https://apps.apple.com/ua/app/%D1%84%D0%BE%D0%BA%D1%81%D1%96-%D0%B2%D1%87%D0%B8%D0%BC%D0%BE%D1%81%D1%8F-%D1%80%D0%B0%D0%B7%D0%BE%D0%BC/id6823554529",
    },
]


def games_strip():
    items = "".join(f"""
    <article class="game-mini">
      <img src="art/game-{g["slug"]}-icon.webp?v={ASSET_V}" alt="" width="52" height="52" loading="lazy">
      <div class="game-mini-text">
        <h3><a href="ihry/">{e(g["name"])}</a></h3>
        <p>{e(g["short"])}</p>
      </div>
      <a class="btn-primary" href="{e(g["appstore"])}" rel="noopener">App Store</a>
    </article>""" for g in GAMES)
    return f"""<section class="theme-picker games-strip" aria-labelledby="games-heading">
    <div class="theme-picker-heading">
      <h2 id="games-heading">Окрім мультиків — розвивальні ігри</h2>
      <a class="games-more" href="ihry/">Чим корисні <span aria-hidden="true">→</span></a>
    </div>
    <div class="games-strip-list">{items}
    </div>
  </section>"""


def build_games():
    games = GAMES
    cards = "".join(f"""
<article class="game-card">
  <img class="game-shot" src="../art/game-{g["slug"]}-shot.webp?v={ASSET_V}" alt="Скриншот гри «{e(g["name"])}»"
       width="640" height="400" loading="lazy">
  <div class="game-head">
    <img class="game-icon" src="../art/game-{g["slug"]}-icon.webp?v={ASSET_V}" alt="" width="40" height="40">
    <div><h2>{e(g["name"])}</h2><p class="game-tagline">{e(g["tagline"])}</p></div>
  </div>
  <p>{e(g["benefit"])}</p>
  <p>{e(g["desc"])}</p>
  <div class="game-meta">
    <span class="pill">{e(g["age"])}</span>
    <span class="pill">{e(g["price"])}</span>
  </div>
  <div class="game-actions">
    <a class="btn-primary" href="{e(g["appstore"])}" rel="noopener">Завантажити в App Store</a>
    <span class="game-soon">Google Play — на розгляді</span>
  </div>
</article>""" for g in games)
    body = f"""{head("Наші ігри для дітей — Нейрончик і Фоксі",
        "Дві навчальні гри для дітей 3–8 років від авторки каталогу: Нейрончик — щоденні "
        "нейроігри, і Фоксі — навчальна гра з лисеням-провідником. Безкоштовно в App Store.",
        "../", "ihry/")}
{bar("../", "ihry")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow"><a href="../">Усі мультики</a> · наші ігри</p>
  <h1>Наші ігри для дітей</h1>
  <p class="lede">Окрім мультиків — до вашої уваги розвивальні ігри.
  Обидві українською, без реклами й без збору даних.</p>
</header>
<div class="games-grid">{cards}
</div>
</div>
{site_footer("../")}
</body>
</html>
"""
    write("ihry/index.html", body)
    pages.append(("ihry/", "0.5"))


def build_activities():
    """Головна «Розвивашки» та по сторінці на кожен вік: ігри в браузері й заняття без екрана."""
    with open(os.path.join(ROOT, "src", "activities.json"), encoding="utf-8") as f:
        ages = json.load(f)

    def page(path, prefix, title, desc, inner, script=""):
        body = f"""{head(title, desc, prefix, path)}
{bar(prefix, "rozvyvashky")}
<div class="wrap">
{inner}
</div>
{site_footer(prefix)}
{script}
</body>
</html>
"""
        write(path + "index.html", body)
        pages.append((path, "0.7"))

    tiles = "".join(
        f'<a class="play-age" href="{a["slug"]}/"><strong>{e(a["age"])}</strong>'
        f'<span>{e(", ".join(g[1] for g in a["games"]))}</span><em>{e(a["skills"])}</em></a>'
        for a in ages)
    page("rozvyvashky/", "../", "Розвивашки для дітей 2–6 років — ігри українською",
         "Безкоштовні розвивальні ігри українською для дітей 2–3, 3–4, 4–5 і 5–6 років: "
         "кольори, лічба, логіка, літери та заняття вдома без екрана.",
         f"""<header class="page-head"><h1>Розвивашки</h1>
<p class="lede">Короткі ігри українською прямо в браузері та ідеї занять без екрана.
Оберіть вік дитини.</p></header>
<div class="play-ages">{tiles}</div>""")

    for a in ages:
        others = "".join(
            f'<a href="../{o["slug"]}/"{" aria-current=page" if o is a else ""}>{e(o["age"])}</a>' for o in ages)
        kids = a["age"].replace("роки", "років")
        aloud = "1" if a["slug"] in ("2-3", "3-4") else "0"
        games = "".join(
            f'<section class="play" data-game="{g}" data-aloud="{aloud}"><h2>{e(name)}</h2>'
            f'<p class="play-skill">{e(skill)}</p><div class="play-stage">'
            '<p>Щоб грати, увімкніть JavaScript.</p></div></section>'
            for g, name, skill in a["games"])
        home = "".join(
            f'<li><h3>{e(t)}</h3><p>{e(text)}</p><span class="pill">{e(skill)}</span></li>'
            for t, text, skill in a["home"])
        page(f'rozvyvashky/{a["slug"]}/', "../../",
             f'Розвивашки для дітей {kids} — ігри онлайн українською',
             f'Ігри для дітей {kids}: {", ".join(g[1].lower() for g in a["games"])}. '
             "І чотири заняття вдома без екрана.",
             f"""<header class="page-head">
<p class="eyebrow"><a href="../">Розвивашки</a></p>
<h1>Розвивашки для дітей {e(kids)}</h1>
<p class="lede">{e(a["lead"])}</p>
<nav class="play-switch" aria-label="Інший вік">{others}</nav>
</header>
<div class="play-grid">{games}</div>
<section class="play-home"><h2>Заняття без екрана</h2><ul>{home}</ul></section>
<p class="play-parent">Порада батькам: грайте поруч і не довше ніж {e(a["time"])} за раз.
Помилка — це нормально, підкажіть і спробуйте разом.
<a href="../../">Підібрати мультик за віком →</a></p>""",
             f'<script src="../../play.js?v={ASSET_V}" defer></script>')


def game_hint(age, prefix):
    """Тиха підказка під мультфільмом: малечі — Фоксі (3–5), старшим — Нейрончик (4–8)."""
    name, skill = ("Фоксі", "літери й мовлення") if age <= 5 else ("Нейрончик", "увагу й памʼять")
    return (f'<a class="game-hint" href="{prefix}ihry/">Подивилися мультик? '
            f'Потренуйте {skill} у грі «{name}» <span aria-hidden="true">→</span></a>')


def card_art(c, cls, prefix):
    if c.get("image"):
        return f'<img class="{cls}" src="{e(prefix + c["image"])}" alt="" loading="lazy">'
    return f'<span class="{cls}" aria-hidden="true">{e(c["emoji"])}</span>'


def build_cards():
    covers = []
    for s in CARD_SETS:
        n = len(s["cards"])
        preview = "".join(card_art(c, "set-preview-art", "../") for c in s["cards"][:4])
        words = ", ".join(c["word"] for c in s["cards"])
        covers.append(f"""
<article class="set-card" id="{e(s["slug"])}">
  <div class="set-preview">{preview}</div>
  <div class="set-body">
    <h2>{e(s["title"])}</h2>
    <p class="set-meta"><span class="pill">{e(s["age"])}</span><span class="pill">{n} {plural(n, ("картка", "картки", "карток"))}</span></p>
    <p>{e(s["intro"])}</p>
    <p class="set-words">{e(words)}</p>
    <div class="set-actions">
      <button type="button" class="btn-primary" data-set-open="{e(s["slug"])}">Відкрити картки</button>
      <button type="button" class="btn-ghost" data-set-print="{e(s["slug"])}">Версія для друку</button>
    </div>
  </div>
</article>""")
    body = f"""{head("Навчальні картки для дітей українською — тварини, фрукти, емоції",
        "Безкоштовні навчальні картки українською для дітей 1–6 років: тварини, фрукти "
        "й овочі, емоції. Гортайте на телефоні з озвученням або роздрукуйте.",
        "../", "kartky/")}
{bar("../", "kartky")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow"><a href="../">Усі мультики</a> · навчальні картки</p>
  <h1>Навчальні картки</h1>
  <p class="lede">Великі картинки й слова українською. Гортайте на телефоні чи планшеті —
  картку можна послухати, — або роздрукуйте набір і розріжте.</p>
</header>
<div class="sets-grid">{"".join(covers)}
</div>
<noscript><p class="lede">Щоб гортати картки й друкувати їх, увімкніть JavaScript.</p></noscript>
</div>
{site_footer("../")}
<dialog class="cards-viewer" id="cards-viewer" aria-labelledby="cv-title">
  <div class="cv-top">
    <p class="cv-title" id="cv-title"></p>
    <p class="cv-count" id="cv-count" aria-live="polite"></p>
    <button type="button" class="cv-close" id="cv-close" aria-label="Закрити">&times;</button>
  </div>
  <div class="cv-stage" id="cv-stage">
    <figure class="cv-card" id="cv-card"></figure>
  </div>
  <div class="cv-nav">
    <button type="button" class="cv-btn" id="cv-prev">← Назад</button>
    <button type="button" class="cv-btn cv-say" id="cv-say" hidden>🔊 Послухати</button>
    <button type="button" class="cv-btn cv-next" id="cv-next">Далі →</button>
  </div>
</dialog>
<div class="print-area" id="print-area"></div>
<script src="../cards-data.js?v={ASSET_V}"></script>
<script src="../cards.js?v={ASSET_V}"></script>
</body>
</html>
"""
    write("kartky/index.html", body)
    pages.append(("kartky/", "0.6"))


def build_404():
    noindex = '<meta name="robots" content="noindex">'
    body = f"""{head("Сторінку не знайдено", "Такої сторінки немає.", "", "404.html", extra=noindex)}
{bar("")}
<div class="wrap">
<header class="page-head">
  <p class="eyebrow">404</p>
  <h1>Такої сторінки <em>немає</em></h1>
  <p class="lede">Можливо, адреса змінилася. Усі мультики —
  <a href="./">на головній</a>.</p>
</header>
</div>
{site_footer("")}
</body>
</html>
"""
    write("404.html", body)


def build_sitemap():
    if "ЗАМІНІТЬ" in SITE_URL:
        print("  ! SITE_URL не задано — sitemap.xml і canonical пропущено")
        return
    base = SITE_URL.rstrip("/")
    today = date.today().isoformat()
    urls = "".join(
        f'<url><loc>{base}/{p}</loc><lastmod>{today}</lastmod>'
        f'<priority>{pr}</priority></url>' for p, pr in pages)
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + urls + '</urlset>')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    cards_files = ("cards.js", "cards-data.js") if CARDS_PUBLIC else ()
    if ACTIVITIES_PUBLIC:
        cards_files += ("play.js",)
    for f in ("style.css", "data.js", "app.js", "film.js", *cards_files,
              "favicon.svg", "favicon.ico", "favicon-16.png", "favicon-32.png",
              "favicon-48.png", "favicon-192.png", "favicon-512.png", "apple-touch-icon.png"):
        shutil.copy(os.path.join(ROOT, "src", f), os.path.join(OUT, f))
    for folder in ("art", "audio"):
        src_dir = os.path.join(ROOT, "src", folder)
        if os.path.isdir(src_dir):
            shutil.copytree(src_dir, os.path.join(OUT, folder))
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    if DOMAIN:
        with open(os.path.join(OUT, "CNAME"), "w", encoding="utf-8") as f:
            f.write(DOMAIN + "\n")
    build_home()
    for t in THEMES:
        build_theme(t)
    for a in AGES:
        build_age(a)
    for i in ITEMS:
        build_item(i)
    build_about()
    build_games()
    if CARDS_PUBLIC:
        build_cards()
    if ACTIVITIES_PUBLIC:
        build_activities()
    build_404()
    build_sitemap()
    print(f"  адреса: {SITE_URL}" + ("" if DOMAIN else "  (власний домен не задано)"))
    print(f"  готово: {len(THEMES)} сторінок тем, {len(AGES)} сторінок за віком, {len(ITEMS)} сторінок мультфільмів, "
          f"головна, «про каталог», 404 → docs/")


if __name__ == "__main__":
    main()
