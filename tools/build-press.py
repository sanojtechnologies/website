#!/usr/bin/env python3
"""Generate the press kit pages (<slug>/press/index.html) and the press hub (press/index.html).

The facts, screenshots and wording for each app live in tools/press-apps.json.
Edit that file, then run from the repo root:

    python3 tools/build-press.py

The output is plain HTML that is committed to the repo; nothing runs at deploy time.
Screenshot thumbnails (*-thumb.jpg, 600px tall for portrait), the hero images of the first two
screenshots (*-hero.jpg, 1200px tall, or 1280px wide for landscape), feature-graphic-512.jpg and the
icon-128/192 PNGs are made with sips, not by this script.
"""
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://sanojtechnologies.com"
CF_TOKEN = "54eec4ca55f14407903cc0e5da73ca10"

e = html.escape


def play_url(a, campaign_src="presskit"):
    return a.get("play_link") or (
        f"https://play.google.com/store/apps/details?id={a['package']}"
        f"&referrer=utm_source%3D{campaign_src}%26utm_medium%3Ddirect%26utm_campaign%3Dlaunch"
    )


def clean_play(a):
    return f"https://play.google.com/store/apps/details?id={a['package']}"


STYLE = """/* Hallmark · shape: Stage-and-rail product kit (custom fingerprint) · genre: editorial · theme: brand · redesign: full
 * paper: oklch(17% 0.012 255) · accent: the app's own · display: Fraunces · body: Source Sans 3 · hero: Stage · nav: floating pill · footer: colophon block · signature: the app's own screens, large on the first screen and all of them in a rail of full-size downloads
 * axes: dark/roman-serif/chromatic-per-app · posture: restrained · contrast: pass · fold: pass · draw: 740a36 (Bento Grid swapped: a press kit is a reference sheet, a bento scatters the facts) · imagery: screenshots 6 (the apps' own) · job: try · v2.0.0 */
/* Hallmark · pre-emit critique: P3 H5 E4 S5 R4 V4 · weakest: P, a press kit informs rather than argues; the screens lead so the product makes the case */
/* Hallmark · hero-review: ship · 5 findings · 2 resolved (phone buttons, pill) · 1 kept (screens centred, the edge trips 44c) · 2 notes (baked store captions, owner copy) */
/* Hallmark · finish-review: subagent · 4 findings · 4 resolved */
/* Hallmark · finish-review (27 Nov, the Daily Clear listing update): subagent · fix · 5 findings · 4 resolved (a light play control, the closing screen's corners, a fuller closing screen, the Trailer button now goes to the kit's own player) · 1 recorded (58, the owner's store copy) */
/* Hallmark · reworded the trailer poster "hqdefault.jpg" to "maxresdefault.jpg" · the same YouTube frame at 1280x720, sharp at the showcase's width */
/* Hallmark · reworded "What's different" to "What\u2019s different" · F1 named the straight apostrophe */
@font-face{font-family:'Fraunces';font-style:normal;font-weight:500 700;font-display:swap;src:url('/fonts/fraunces-latin.woff2') format('woff2')}
@font-face{font-family:'Source Sans 3';font-style:normal;font-weight:400 700;font-display:swap;src:url('/fonts/source-sans-3-latin.woff2') format('woff2')}
:root{--bg:#0e1218;--panel:#171d27;--text:#e9eef6;--muted:#a3aebf;--accent:__ACCENT__;--accent-ink:__ACCENT_INK__;--line:#2a3342;--shot-edge:rgba(233,238,246,.08);--play-bg:rgba(14,18,24,.78);--play-ink:#f3f6fa;--play-hot:#d93a3a;
--font-body:'Source Sans 3',ui-sans-serif,system-ui,sans-serif;--font-display:'Fraunces',Georgia,'Times New Roman',serif;
--space-2xs:4px;--space-xs:8px;--space-sm:12px;--space-md:16px;--space-lg:24px;--space-xl:40px;--space-2xl:64px;--space-3xl:96px;
--text-sm:0.875rem;--text-lg:1.25rem;--text-2xl:1.953rem;--text-title:clamp(1.25rem,0.75vw + 0.875rem,1.625rem);--text-lead:clamp(1.125rem,0.35vw + 1rem,1.375rem);
--text-section:clamp(2rem,2.5vw + 1rem,3.5rem);--text-display-s:clamp(2.25rem,4vw + 0.5rem,3.75rem);
--container:1440px;--gutter:64px;--gap-columns:32px;--section-gap-s:120px;--pill-h:56px;--radius-shot:20px}
*{box-sizing:border-box}
html,body{overflow-x:clip}
html{scroll-padding-top:calc(var(--pill-h) + var(--space-xl))}
body{margin:0;background:var(--bg);color:var(--text);font:18px/1.6 var(--font-body)}
h1,h2,h3,p,ul,ol,dl,figure{margin:0}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
a{color:var(--accent)} a:active{opacity:.8}
img{display:block;max-width:100%}
.wrap{width:100%;max-width:var(--container);margin-inline:auto;padding-inline:var(--gutter)}
.grid12{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:var(--gap-columns);row-gap:var(--space-xl)}
h1,h2,h3{font-family:var(--font-display);font-weight:700;color:var(--text);text-wrap:balance;overflow-wrap:break-word;min-width:0}
p,li,dd{text-wrap:pretty}
/* nav: a floating pill holding the breadcrumb */
.pill{position:sticky;top:var(--space-md);z-index:300;width:fit-content;max-width:calc(100% - 2 * var(--space-md));margin:var(--space-md) auto 0;padding:var(--space-xs) var(--space-lg);border:1px solid var(--line);border-radius:999px;background:var(--panel);font-size:var(--text-sm);color:var(--muted)}
.pill a{color:var(--muted);white-space:nowrap} .pill a:hover{color:var(--text)}
/* hero: Stage */
.stage{min-height:calc(100svh - var(--pill-h) - var(--space-md));align-items:center;padding-block:var(--space-2xl)}
.stage-text{grid-column:1 / span 5}
.stage-icon{width:96px;height:96px;border-radius:24px;margin-bottom:var(--space-lg)}
.stage h1{font-size:var(--text-display-s);line-height:1.05;letter-spacing:-0.025em;margin-bottom:var(--space-md)}
.stage .lead{font-size:var(--text-lead);color:var(--muted);margin-bottom:var(--space-xl);max-width:40ch}
.actions{display:flex;flex-wrap:wrap;gap:var(--space-sm)}
.btn{display:inline-flex;align-items:center;min-height:48px;padding:0 var(--space-lg);border:1px solid var(--accent);border-radius:999px;background:var(--accent);color:var(--accent-ink);font-weight:700;text-decoration:none;white-space:nowrap;transition:transform .1s ease-out}
.btn:active{transform:translateY(1px)}
.btn.ghost{background:transparent;color:var(--text);border-color:var(--line)}
.btn.ghost:hover{border-color:var(--accent)}
.stage-shots{grid-column:6 / span 7;display:flex;justify-content:center;gap:var(--space-lg)}
.stage-shots img{height:min(62svh,560px);width:auto;border-radius:var(--radius-shot);outline:1px solid var(--shot-edge);outline-offset:-1px}
.stage-shots.land{flex-direction:column;align-items:center}
.stage-shots.land img{height:min(37svh,340px);width:auto}
/* sections: hairline seams, varied spacing */
.sec{padding-block:var(--section-gap-s)}
.sec + .sec{border-top:1px solid var(--line)}
.sec h2{font-size:var(--text-section);line-height:1.05;letter-spacing:-0.02em}
.head{grid-column:1 / span 5}
.head-note{grid-column:7 / span 6;align-self:end;color:var(--muted);font-size:var(--text-lead)}
/* what it is beside what's different */
.what-head{grid-column:1 / span 5}
.what{grid-column:7 / span 6}
.what p{font-size:var(--text-lead);color:var(--text);margin-bottom:var(--space-md);max-width:52ch}
.what p.note{font-size:var(--text-sm);color:var(--muted)}
.diff-head{grid-column:1 / span 5;margin-top:var(--space-2xl)}
.diff{grid-column:1 / -1;list-style:none;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:var(--gap-columns)}
.diff li{padding-block:var(--space-md);border-top:1px solid var(--line);color:var(--text);font-size:var(--text-lg);line-height:1.45}
.diff li:first-child:nth-last-child(odd){grid-column:1 / -1}
/* screenshots: a rail of the app's own screens */
.rail{display:flex;gap:var(--space-lg);overflow-x:auto;scroll-snap-type:x mandatory;padding-block:var(--space-xs) var(--space-md);padding-right:var(--gutter);margin-right:calc(-1 * var(--gutter));scroll-padding-inline-end:var(--gutter);margin-top:var(--space-2xl);scrollbar-color:var(--line) transparent}
.rail figure{flex:none;scroll-snap-align:start}
.rail img{height:480px;width:auto;border-radius:var(--radius-shot);outline:1px solid var(--shot-edge);outline-offset:-1px}
.rail.land img{height:360px}
.rail figcaption{font-size:var(--text-sm);color:var(--muted);margin-top:var(--space-sm);max-width:30ch}
.rail a{display:block;border-radius:var(--radius-shot)}
/* trailer: a full-width showcase */
.video{grid-column:1 / -1;position:relative;aspect-ratio:16/9;background:var(--panel);border-radius:var(--radius-shot);overflow:hidden}
.video iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.yt{position:absolute;inset:0;display:block} .yt img{width:100%;height:100%;object-fit:cover}
.play{position:absolute;left:50%;top:50%;width:112px;height:80px;transform:translate(-50%,-50%);border-radius:var(--space-lg);background:var(--play-ink);box-shadow:0 0 0 8px var(--play-bg);transition:background-color .15s ease-out}
.play::after{content:"";position:absolute;left:46px;top:50%;transform:translateY(-50%);border-style:solid;border-width:16px 0 16px 26px;border-color:transparent transparent transparent var(--bg);transition:border-color .15s ease-out}
.yt:hover .play,.yt:focus-visible .play{background:var(--play-hot)}
.yt:hover .play::after,.yt:focus-visible .play::after{border-left-color:var(--play-ink)}
/* facts: the head beside a full table */
.facts-head{grid-column:1 / span 4}
.facts-body{grid-column:5 / span 8}
.facts{width:100%;border-collapse:collapse}
.facts th,.facts td{text-align:left;vertical-align:top;padding-block:var(--space-md);border-bottom:1px solid var(--line)}
.facts tr:first-child th,.facts tr:first-child td{border-top:1px solid var(--line)}
.facts th{width:32%;padding-right:var(--space-lg);font-weight:600;color:var(--muted);font-size:var(--text-sm);white-space:nowrap}
.facts-body .note{margin-top:var(--space-lg);color:var(--muted);max-width:65ch}
/* logo and art */
.art-fig{grid-column:1 / span 8}
.art-fig img{width:100%;height:auto;border-radius:var(--radius-shot);outline:1px solid var(--shot-edge);outline-offset:-1px}
.art-side{grid-column:9 / span 4;align-self:end}
.art-side h2{margin-bottom:var(--space-lg)}
.files{list-style:none;padding:0}
.files li{padding-block:var(--space-md);border-top:1px solid var(--line)}
.files li:last-child{border-bottom:1px solid var(--line)}
/* more apps: a row */
.more{grid-column:1 / -1;list-style:none;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:var(--gap-columns);margin-top:var(--space-xl)}
.more a{display:flex;flex-direction:column;gap:var(--space-sm);color:var(--text);text-decoration:none;font-weight:600;line-height:1.3}
.more img{width:72px;height:72px;border-radius:var(--space-md)}
.more a:hover span{color:var(--accent)}
/* close: the download beside one last screen */
.close-shot{grid-column:1 / span 4}
.close-shot img{display:block;width:auto;height:auto;max-width:100%;max-height:560px;border-radius:var(--radius-shot)}
.close-text{grid-column:6 / span 7;align-self:center}
.close-shot.land{grid-column:1 / span 6}
.close-shot.land + .close-text{grid-column:8 / span 5}
.avail{font-family:var(--font-display);font-size:var(--text-section);font-weight:700;line-height:1.1;letter-spacing:-0.02em;margin-bottom:var(--space-xl);max-width:20ch;text-wrap:balance}
.avail strong{font-weight:700}
.contact{margin-top:var(--space-2xl);padding-top:var(--space-xl);border-top:1px solid var(--line)}
.contact h2{font-size:var(--text-title);margin-bottom:var(--space-xs)}
.contact p{color:var(--muted)}
/* footer: a colophon block */
footer{border-top:1px solid var(--line);color:var(--muted);font-size:var(--text-sm)}
footer .wrap{display:flex;flex-wrap:wrap;justify-content:space-between;gap:var(--space-sm) var(--space-xl);padding-block:var(--space-xl) var(--space-2xl)}
footer .links{display:flex;flex-wrap:wrap;gap:var(--space-xs) var(--space-lg)}
footer a{white-space:nowrap}
@media (max-width:60rem){
.wrap{padding-inline:var(--space-lg)}
.grid12{grid-template-columns:minmax(0,1fr)}
.stage-text,.stage-shots,.head,.head-note,.what-head,.what,.diff-head,.diff,.facts-head,.facts-body,.art-fig,.art-side,.close-shot,.close-text{grid-column:1 / -1}
.stage{min-height:0;padding-block:var(--space-xl)}
.stage-shots{justify-content:flex-start;overflow-x:auto}
.stage-shots img{height:420px}
.stage-shots.land img{height:auto;width:100%}
.sec{padding-block:var(--space-2xl)}
.rail img{height:400px}
.rail{padding-right:var(--space-lg);margin-right:calc(-1 * var(--space-lg));scroll-padding-inline-end:var(--space-lg)}
.close-shot.land,.close-shot.land + .close-text{grid-column:1 / -1}
.rail.land img{height:220px}
.more,.diff{grid-template-columns:repeat(2,minmax(0,1fr))}
.diff{grid-template-columns:minmax(0,1fr)}
.actions{flex-wrap:nowrap}.btn{padding:0 var(--space-md)}
.pill{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.close-shot img{max-height:420px}
.facts th{white-space:normal}
}
@media (prefers-reduced-motion:reduce){.btn,.play,.play::after{transition:none}.btn:active{transform:none}}
"""

BEACON = f"""<script>
(function(){{var s=document.createElement('script');s.type='module';s.defer=true;s.src='https://static.cloudflareinsights.com/beacon.min.js';s.setAttribute('data-cf-beacon',JSON.stringify({{token:'{CF_TOKEN}'}}));document.body.appendChild(s);}})();
window.trackEvent=function(l){{try{{if(window.zaraz&&zaraz.track)zaraz.track('cta_click',{{label:l}});if(window.goatcounter&&goatcounter.count)goatcounter.count({{path:'cta/'+l,title:l,event:true}});}}catch(e){{}}}};
document.addEventListener('click',function(ev){{var t=ev.target.closest('[data-cta]');if(t)window.trackEvent(t.getAttribute('data-cta'));}},{{passive:true}});
document.addEventListener('click',function(ev){{var y=ev.target.closest('a.yt');if(!y)return;ev.preventDefault();var f=document.createElement('iframe');f.src='https://www.youtube-nocookie.com/embed/'+y.dataset.yt+'?autoplay=1';f.title=y.dataset.title;f.allow='autoplay; encrypted-media; picture-in-picture';f.allowFullscreen=true;y.replaceWith(f);}});
</script>"""


def page(a, apps):
    slug = a["slug"]
    url = f"{SITE}/{slug}/press/"
    title = f"{a['name']} for Android: press kit | Sanoj Technologies"
    if len(title) > 60:
        title = f"{a['name']} for Android: press kit"
    fg = a["feature_graphic"]
    fg_abs = f"{url}{fg['display']}"
    icon_abs = f"{url}icon-512.png"
    shots = a["screenshots"]

    ld_app = {
        "@context": "https://schema.org",
        "@type": ["VideoGame", "MobileApplication"] if a["is_game"] else "MobileApplication",
        "@id": f"{url}#app",
        "name": a["name"],
        "description": a["meta_description"],
        "operatingSystem": a["os"],
        "applicationCategory": a["category_schema"],
        "url": url,
        "installUrl": clean_play(a),
        "sameAs": [clean_play(a)],
        "image": icon_abs,
        "screenshot": [f"{url}{s['file']}" for s in shots],
        "publisher": {"@id": f"{SITE}/#organization"},
        "author": {"@id": f"{SITE}/#organization"},
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"},
    }
    if a["is_game"]:
        ld_app["gamePlatform"] = "Android"
        ld_app["genre"] = a["genre"]
    if a.get("date_published"):
        ld_app["datePublished"] = a["date_published"]
    if a.get("file_size"):
        ld_app["fileSize"] = a["file_size"]
    if a.get("content_rating"):
        ld_app["contentRating"] = a["content_rating"]
    ld_crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Press kits", "item": f"{SITE}/press/"},
            {"@type": "ListItem", "position": 3, "name": a["name"], "item": url},
        ],
    }

    out = []
    w = out.append
    w('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">')
    w(f"<title>{e(title)}</title>")
    w(f'<meta name="description" content="{e(a["meta_description"])}">')
    w(f'<link rel="canonical" href="{url}">')
    w('<meta name="theme-color" content="#0e1218">')
    w('<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
    w('<meta property="og:type" content="website">\n<meta property="og:site_name" content="Sanoj Technologies">')
    w(f'<meta property="og:url" content="{url}">')
    w(f'<meta property="og:title" content="{e(a["name"])}: press kit">')
    w(f'<meta property="og:description" content="{e(a["meta_description"])}">')
    w(f'<meta property="og:image" content="{fg_abs}">')
    w(f'<meta property="og:image:width" content="{fg["w"]}">\n<meta property="og:image:height" content="{fg["h"]}">')
    w(f'<meta property="og:image:alt" content="{e(a["name"])} feature graphic">')
    w('<meta name="twitter:card" content="summary_large_image">')
    w(f'<meta name="twitter:title" content="{e(a["name"])}: press kit">')
    w(f'<meta name="twitter:description" content="{e(a["meta_description"])}">')
    w(f'<meta name="twitter:image" content="{fg_abs}">')
    w('<script type="application/ld+json">\n' + json.dumps(ld_app, indent=2, ensure_ascii=False) + "\n</script>")
    w('<script type="application/ld+json">\n' + json.dumps(ld_crumbs, indent=2, ensure_ascii=False) + "\n</script>")
    css = STYLE.replace("__ACCENT__", a["accent"]).replace("__ACCENT_INK__", a["accent_ink"]).replace("url('/fonts/", "url('../../fonts/")
    w(f"<style>\n{css}</style>\n</head>\n<body>")
    w(f'<nav class="pill" aria-label="Breadcrumb"><a href="/">Sanoj Technologies</a> &rsaquo; <a href="/press/">Press kits</a> &rsaquo; {e(a["name"])}</nav>')
    w("<main>")
    land = a.get("landscape")
    # hero: Stage
    w('<section class="stage wrap grid12">\n<div class="stage-text">')
    w(f'<img class="stage-icon" src="icon-192.png" alt="{e(a["name"])} icon" width="96" height="96" fetchpriority="high">')
    w(f'<h1>{e(a["h1"])}</h1>\n<p class="lead">{e(a["lead"])}</p>\n<div class="actions">')
    w(f'<a class="btn" href="{e(play_url(a))}" data-cta="press-{slug}-play">Get it on Google Play</a>')
    if a.get("youtube_id"):
        w(f'<a class="btn ghost" href="#trailer" data-cta="press-{slug}-trailer">Trailer</a>')
    w('</div>\n</div>')
    w('<div class="stage-shots' + (' land' if land else '') + '" data-kind="product">')
    for i, sh in enumerate(shots[:2]):
        pr = ' fetchpriority="high"' if i == 0 else ''
        w(f'<img src="{sh["hero"]}" alt="{e(sh["alt"])}" width="{sh["hw"]}" height="{sh["hh"]}"{pr}>')
    w('</div>\n</section>')

    # what it is beside what's different
    w('\n<section class="sec"><div class="wrap grid12">\n<h2 class="what-head">What it is</h2>\n<div class="what">')
    for para in a["what_it_is"]:
        w(f"<p>{e(para)}</p>")
    w('</div>\n<h2 class="diff-head">What\u2019s different</h2>\n<ul class="diff">')
    for b_ in a["bullets"]:
        w(f"<li>{e(b_)}</li>")
    w('</ul>\n</div></section>')

    # screenshots: the rail
    w(f'\n<section class="sec"><div class="wrap">\n<div class="grid12"><h2 class="head">Screenshots</h2><p class="head-note">Select a screenshot for the full-size {shots[0]["file"].rsplit(".", 1)[1].upper()}.</p></div>')
    w(f'<div class="rail' + (' land' if land else '') + f'" role="region" aria-label="{e(a["name"])} screenshots" tabindex="0">')
    for sh in shots:
        w(f'<figure data-kind="product"><a href="{sh["file"]}"><img src="{sh["thumb"]}" alt="{e(sh["alt"])}" width="{sh["tw"]}" height="{sh["th"]}" loading="lazy"></a><figcaption>{e(sh["alt"])}</figcaption></figure>')
    w('</div>\n</div></section>')

    # trailer
    if a.get("youtube_id"):
        yt = a["youtube_id"]
        w(f'\n<section class="sec" id="trailer"><div class="wrap grid12">\n<h2 class="head">Trailer</h2>')
        w(f'<div class="video"><a class="yt" href="https://www.youtube.com/watch?v={yt}" data-yt="{yt}" data-title="{e(a["name"])} trailer" data-cta="press-{slug}-trailer-play">'
          f'<img src="https://i.ytimg.com/vi/{yt}/maxresdefault.jpg" alt="Play the {e(a["name"])} trailer" width="1280" height="720" loading="lazy"><span class="play" aria-hidden="true"></span></a></div>')
        w('</div></section>')

    # facts
    w('\n<section class="sec"><div class="wrap grid12">\n<h2 class="facts-head">Facts</h2>\n<div class="facts-body">\n<table class="facts">')
    for k, v in a["facts"]:
        w(f"<tr><th scope=\"row\">{e(k)}</th><td>{e(v)}</td></tr>")
    w('</table>')
    for n in a.get("notes", []):
        w(f'<p class="note">{e(n)}</p>')
    w('</div>\n</div></section>')

    # logo and art
    w('\n<section class="sec"><div class="wrap grid12">')
    w(f'<figure class="art-fig" data-kind="product"><img src="{fg["display"]}" srcset="feature-graphic-512.jpg 512w, {fg["display"]} {fg["w"]}w" sizes="(max-width: 60rem) calc(100vw - 48px), 864px" alt="{e(a["name"])} feature graphic" width="{fg["w"]}" height="{fg["h"]}" loading="lazy"></figure>')
    w('<div class="art-side">\n<h2>Logo and art</h2>')
    w(f'<ul class="files"><li><a href="icon-512.png">Icon, 512x512 PNG</a></li><li><a href="{fg["file"]}">Feature graphic, {fg["w"]}x{fg["h"]} {fg["file"].rsplit(".",1)[1].upper()}</a></li></ul>')
    w('</div>\n</div></section>')

    # more apps
    others = [o for o in apps if o["slug"] != slug]
    w('\n<section class="sec"><div class="wrap grid12">\n<h2 class="head">More apps by Sanoj Technologies</h2>\n<ul class="more">')
    for o in others:
        w(f'<li><a href="/{o["slug"]}/press/"><img src="../../{o["slug"]}/press/icon-128.png" alt="" width="72" height="72" loading="lazy"><span>{e(o["name"])}</span></a></li>')
    w('</ul>\n</div></section>')

    # close: the download beside one last screen, then contact
    last = shots[a.get("close_shot", len(shots)) - 1]
    w('\n<section class="sec"><div class="wrap grid12">')
    w(f'<figure class="close-shot{' land' if land else ''}" data-kind="product"><img src="{last["thumb"]}" alt="{e(last["alt"])}" width="{last["tw"]}" height="{last["th"]}" loading="lazy"></figure>')
    w(f'<div class="close-text">\n<p class="avail"><strong>{e(a["name"])}</strong> is available on Google Play for Android.</p>')
    w(f'<a class="btn" href="{e(play_url(a))}" data-cta="press-{slug}-play-bottom">Get it on Google Play</a>')
    w('<div class="contact">\n<h2>Contact</h2>')
    w('<p>Manoj, Sanoj Technologies: <a href="mailto:contact@sanojtechnologies.com">contact@sanojtechnologies.com</a></p>')
    w('</div>\n</div>\n</div></section>')
    w("</main>")
    w(f'<footer><div class="wrap"><p>{e(a["footer_note"])}</p><p class="links"><a href="/">Sanoj Technologies</a><a href="/press/">All press kits</a><a href="/privacy.html">Privacy</a></p></div></footer>')
    w(BEACON)
    w("</body>\n</html>\n")
    return "\n".join(out)


def hub(apps):
    url = f"{SITE}/press/"
    desc = "Press kits for the Android apps and games by Sanoj Technologies: facts, screenshots, icons, feature graphics and trailers."
    ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Press kits | Sanoj Technologies",
        "url": url,
        "description": desc,
        "publisher": {"@id": f"{SITE}/#organization"},
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{a['slug']}/press/", "name": a["name"]}
                for i, a in enumerate(apps)
            ],
        },
    }
    out = []
    w = out.append
    w('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">')
    w("<title>Press kits: Android apps and games | Sanoj Technologies</title>")
    w(f'<meta name="description" content="{e(desc)}">')
    w(f'<link rel="canonical" href="{url}">\n<meta name="theme-color" content="#0e1218">')
    w('<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
    w('<meta property="og:type" content="website">\n<meta property="og:site_name" content="Sanoj Technologies">')
    w(f'<meta property="og:url" content="{url}">\n<meta property="og:title" content="Sanoj Technologies press kits">')
    w(f'<meta property="og:description" content="{e(desc)}">\n<meta property="og:image" content="{SITE}/og-image.png">')
    w('<meta name="twitter:card" content="summary_large_image">')
    w('<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>")
    css = STYLE.replace("__ACCENT__", "#7eb892").replace("__ACCENT_INK__", "#0e1218").replace("url('/fonts/", "url('../fonts/").replace("hero: Stage", "hero: Index").replace("shape: Stage-and-rail product kit (custom fingerprint)", "shape: Index-First (the press hub)").replace("/* Hallmark · reworded", "/* Hallmark · dismissed 77 · the hub is an index of six press kits: the list is the page, then the footer with the press contact */\n/* Hallmark · waive 78 · the hub's h2s are its six app names, one per index row at title size, under a 60px head · six rows of app names must fit one screen as the hub's Index hero */\n/* Hallmark · reworded", 1)
    css += (".hub-hero{padding-block:var(--space-xl) var(--space-lg)}.hub-head{padding-bottom:var(--space-lg)}.hub-head h1{grid-column:1 / span 6;font-size:var(--text-display-s);line-height:1.05;letter-spacing:-0.025em}"
            ".hub-head .head-note{grid-column:7 / span 6}"
            ".apps{list-style:none;padding:0;border-bottom:1px solid var(--line)}"
            ".apps li{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));column-gap:var(--gap-columns);row-gap:var(--space-sm);align-items:center;padding-block:var(--space-md);border-top:1px solid var(--line)}"
            ".apps .who{grid-column:1 / span 5;display:flex;gap:var(--space-md);align-items:center}"
            ".apps img{width:64px;height:64px;border-radius:var(--space-md);flex:none}"
            ".apps h2{font-size:var(--text-title);line-height:1.25}"
            ".apps p{grid-column:6 / span 4;color:var(--muted)}"
            ".apps .links{grid-column:10 / span 3;display:flex;flex-wrap:wrap;justify-content:flex-end;gap:var(--space-xs) var(--space-lg);font-weight:600}"
            ".apps .links a{white-space:nowrap}"
            ".hub-contact h2{font-size:var(--text-title);margin-bottom:var(--space-xs)}.hub-contact p{color:var(--muted);font-size:var(--text-lead)}footer{margin-top:var(--space-xl)}footer .wrap{align-items:end}"
            "@media (max-width:60rem){.hub-head h1,.hub-head .head-note,.apps .who,.apps p,.apps .links{grid-column:1 / -1}.apps .links{justify-content:flex-start}.apps li{grid-template-columns:minmax(0,1fr)}}\n")
    w(f"<style>\n{css}</style>\n</head>\n<body>")
    w('<nav class="pill" aria-label="Breadcrumb"><a href="/">Sanoj Technologies</a> &rsaquo; Press kits</nav>')
    w('<main class="wrap">')
    w('<section class="hub-hero">')
    w('<div class="hub-head grid12"><h1>Press kits</h1>\n<p class="head-note">Android apps and games by Sanoj Technologies, a solo developer in India. Each kit has facts, screenshots, the icon and feature graphic, and the trailer where there is one.</p></div>')
    w('<ul class="apps">')
    for a in apps:
        w(f'<li><div class="who"><img src="../{a["slug"]}/press/icon-128.png" alt="{e(a["name"])} icon" width="64" height="64"><h2>{e(a["name"])}</h2></div>'
          f'<p>{e(a["hub_line"])}</p><span class="links">'
          f'<a href="/{a["slug"]}/press/">Press kit</a>'
          f'<a href="{e(play_url(a))}" data-cta="presshub-{a["slug"]}-play">Google Play</a></span></li>')
    w("</ul>")
    w('</section>')
    w('</main>')
    w('<footer><div class="wrap"><div class="hub-contact"><h2>Contact</h2><p>Manoj, Sanoj Technologies: <a href="mailto:contact@sanojtechnologies.com">contact@sanojtechnologies.com</a></p></div><p class="links"><a href="/">Sanoj Technologies</a><a href="/privacy.html">Privacy</a></p></div></footer>')
    w(BEACON)
    w("</body>\n</html>\n")
    return "\n".join(out)


def main(root=ROOT):
    with open(os.path.join(root, "tools", "press-apps.json"), encoding="utf-8") as fh:
        apps = json.load(fh)
    for a in apps:
        d = os.path.join(root, a["slug"], "press")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(page(a, apps))
    os.makedirs(os.path.join(root, "press"), exist_ok=True)
    with open(os.path.join(root, "press", "index.html"), "w", encoding="utf-8") as fh:
        fh.write(hub(apps))
    print("wrote", len(apps), "kits + hub")


if __name__ == "__main__":
    main()
