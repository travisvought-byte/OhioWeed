#!/usr/bin/env python3
"""Build a page for each of Ohio's 88 counties (county-<name>.html) and an index (counties.html).

Each county page brings together what OhioWeed already publishes, filtered to that county:
- licensed dispensaries from data/public-locations.json (the Ohio government map snapshot), or the
  nearest ones when the county has none;
- host community cannabis tax paid to local governments in the county, from
  data/cannabis-tax/host-community-totals.csv (Ohio Department of Taxation workbooks);
- clerk of courts and court lookups for record clearing, from data/record-clearing-courts.json
  (mirrored from ohio-cannabis-directory);
- links to the statewide pages and to the matching county page of the Veteran Resource Guide.

County centers in data/ohio-county-centers.json are averages of ZIP-code center points
(GeoNames, CC BY 3.0); they are only used for approximate "nearest store" distances.

Run: python3 scripts/build_county_pages.py   (idempotent; refresh-ohio-pages.yml runs it every refresh)
"""
import csv
import html
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_store_pages  # noqa: E402
STORE_PAGES = build_store_pages.page_names(build_store_pages.load_locations())
DATA = ROOT / 'data'
TRIAL_COURTS = 'https://www.supremecourt.ohio.gov/courts/judicial-system/ohio-trial-courts/'
VET_GUIDE = 'https://guide.vethomeguard.org/counties/oh/{slug}-county.html'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
esc = html.escape


def slug(county):
    return re.sub(r'[^a-z0-9]+', '-', county.lower()).strip('-')


def page_name(county):
    return f'county-{slug(county)}.html'


def nice_date(iso):
    y, m, d = iso.split('-')
    return f'{MONTHS[int(m) - 1]} {int(d)}, {y}'


def money(v):
    return f'${float(v):,.0f}'


def miles(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def shell(title, desc, name, crumb):
    """Head, header and footer from homegrown.html, with this page's own title, description and address."""
    page = (ROOT / 'homegrown.html').read_text(encoding='utf-8')
    head, rest = page.split('<main id="main-content">', 1)
    foot = rest[rest.index('</main>') + len('</main>'):]
    old_title = re.search(r'<title>(.*?)</title>', head).group(1)
    old_desc = re.search(r'<meta name="description" content="(.*?)">', head).group(1)
    head = head.replace(old_title, esc(title, quote=False)).replace(old_desc, esc(desc))
    head = head.replace('https://ohioweed.org/homegrown.html', 'https://ohioweed.org/' + name)
    # seo.py writes this page's own structured data, because the page is in sitemap.xml.
    head = re.sub(r'<script type="application/ld\+json"[^>]*>.*?</script>', '', head, flags=re.S)
    head = head.replace('<link rel="stylesheet" href="assets/easy-read.css">',
                        '<link rel="stylesheet" href="assets/counties.css"><link rel="stylesheet" href="assets/easy-read.css">', 1)
    assert 'assets/counties.css' in head and 'homegrown' not in head.lower(), name
    return head + '<main id="main-content">', '</main>' + foot


def load():
    locs = json.loads((DATA / 'public-locations.json').read_text(encoding='utf-8'))
    locs = [l for l in (locs['locations'] if isinstance(locs, dict) else locs) if l.get('state') == 'OH']
    centers = json.loads((DATA / 'ohio-county-centers.json').read_text(encoding='utf-8'))
    courts = json.loads((DATA / 'record-clearing-courts.json').read_text(encoding='utf-8'))
    tax = list(csv.DictReader((DATA / 'cannabis-tax/host-community-totals.csv').open(encoding='utf-8')))
    return locs, centers, courts, tax


def store_line(l, show_county=False, dist=None):
    addr = ', '.join(x for x in [l.get('address'), l.get('city'), ('OH ' + l['postal_code']) if l.get('postal_code') else 'OH'] if x)
    label = f'<strong>{esc(l.get("name") or "Unnamed location")}</strong>'
    page = STORE_PAGES.get(l['id'])  # each store's own page (build_store_pages.py)
    bits = [f'<a href="{page}">{label}</a>' if page else label, esc(addr)]
    if show_county and l.get('county'):
        bits.append(f'{esc(l["county"])} County')
    if dist is not None:
        bits.append(f'about {dist:.0f} miles')
    out = ', '.join(bits)
    if l.get('snapshot_phone'):
        out += f'. <span aria-hidden="true">☎</span> Phone: {esc(l["snapshot_phone"])}'
    if l.get('snapshot_hours'):
        out += f'. Hours listed: {esc(l["snapshot_hours"])}'
    return f'<li>{out}</li>'


def county_page(county, ctx):
    locs, centers, courts, tax, snapshot = ctx
    here = sorted([l for l in locs if (l.get('county') or '').strip() == county], key=lambda l: ((l.get('city') or ''), (l.get('name') or '').lower()))
    center = centers['counties'][county]
    name = page_name(county)
    n = len(here)
    title = f'{county} County, Ohio: dispensaries, tax money and record clearing | OhioWeed'
    if n:
        desc = (f'{n} licensed cannabis dispensar{"y" if n == 1 else "ies"} in {county} County, Ohio, '
                'with the local cannabis tax money, court lookups for record sealing and links to statewide help.')
    else:
        desc = (f'{county} County, Ohio has no licensed dispensary on the state map. See the nearest ones, '
                'court lookups for record sealing and links to statewide help.')
    head, foot = shell(title, desc, name, county)
    p = [f'<section class="page-hero"><div class="wrap"><div class="breadcrumbs"><a href="index.html">Home</a> / '
         f'<a href="counties.html">Ohio counties</a> / {esc(county)} County</div>'
         '<div class="eyebrow">Ohio, the Heart of America · County guide</div>'
         f'<h1>{esc(county)} County</h1>'
         f'<p>Where to buy, where the local cannabis tax goes and how to start clearing a record in {esc(county)} County. '
         'Everything here links to the public record it came from.</p></div></section>',
         '<section class="main-content"><div class="wrap guide-body">',
         '<nav class="cty-jump" aria-label="On this page"><a href="#stores">Dispensaries</a><a href="#money">Tax money</a>'
         '<a href="#records">Record clearing</a><a href="#more">More help</a></nav>',
         '<ul class="cty-stats" aria-label="At a glance">']
    county_tax = [t for t in tax if county in [c.strip() for c in t['all_counties'].split(';')]]
    county_courts = [c for c in courts['courts'] if c['county'] == county]
    p.append(f'<li><span class="cty-num">{n}</span> licensed dispensar{"y" if n == 1 else "ies"}</li>')
    p.append(f'<li><span class="cty-num">{len(county_tax)}</span> local government{"" if len(county_tax) == 1 else "s"} paid host community tax</li>')
    p.append(f'<li><span class="cty-num">{len(county_courts)}</span> court lookup{"" if len(county_courts) == 1 else "s"} listed</li></ul>')

    # Dispensaries
    p.append('<h2 id="stores"><span aria-hidden="true">🏪</span> Dispensaries</h2>')
    if here:
        p.append(f'<p>{n} location{"" if n == 1 else "s"} in {esc(county)} County on the Ohio government dispensary map '
                 f'(snapshot retrieved {nice_date(snapshot)}). See them on the <a href="dispensaries.html">dispensary map</a>.</p>')
        p.append('<ul class="cty-list">' + ''.join(store_line(l) for l in here) + '</ul>')
    else:
        near = sorted(((miles(center, (l['latitude'], l['longitude'])), l) for l in locs if l.get('latitude') and l.get('longitude')),
                      key=lambda x: x[0])[:3]
        p.append(f'<p>No licensed dispensary in {esc(county)} County is on the Ohio government map '
                 f'(snapshot retrieved {nice_date(snapshot)}). The closest ones to the middle of the county, in straight-line miles:</p>')
        p.append('<ul class="cty-list">' + ''.join(store_line(l, True, d) for d, l in near) + '</ul>')
        p.append('<p class="result-meta">Distances are approximate, measured from the average of the county’s ZIP code centers '
                 '(GeoNames, CC BY 3.0). Driving distance will be longer. Find more on the <a href="dispensaries.html">dispensary map</a>.</p>')
    p.append('<p class="result-meta">Confirm license status, hours and medical or adult-use service with the store or the '
             '<a href="https://com.ohio.gov/divisions-and-programs/cannabis-control">Division of Cannabis Control</a> before you go.</p>')

    # Tax money
    p.append('<h2 id="money"><span aria-hidden="true">💵</span> Host community tax money</h2>')
    if county_tax:
        p.append(f'<p>Ohio sends 36% of its adult-use cannabis tax to the cities, villages and townships that host a dispensary. '
                 f'Counties get no share. These local governments in {esc(county)} County have been paid:</p>')
        rows = ''.join(
            f'<tr><th scope="row">{esc(t["local_government"])}</th><td class="num">{money(t["total_usd"])}</td>'
            f'<td class="num">{money(t["oct_2026_usd"]) if t.get("oct_2026_usd") else "—"}</td>'
            f'<td><a href="{esc(t["source_url_2026"], quote=True)}">Tax department workbook</a></td></tr>'
            for t in sorted(county_tax, key=lambda t: -float(t['total_usd'])))
        cap = f'Host community cannabis tax paid to local governments in {esc(county)} County'
        p.append(f'<div class="table-scroll" tabindex="0" role="region" aria-labelledby="cty-tax-cap"><table class="guide-table">'
                 f'<caption id="cty-tax-cap" class="sr-only">{cap}</caption><thead><tr><th scope="col">Local government</th>'
                 '<th scope="col">Total paid, through October 2026</th><th scope="col">October 2026</th><th scope="col">Source</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>')
        multi = [t['local_government'] for t in county_tax if ';' in t['all_counties']]
        if multi:
            p.append('<p class="result-meta">' + esc(', '.join(multi)) + ' spans more than one county; the total shown is for the whole community.</p>')
        p.append('<p>See what each community says it does with the money on <a href="tax-money.html">where the tax money goes</a>.</p>')
    else:
        p.append(f'<p>No local government in {esc(county)} County has received host community cannabis tax money, because that money '
                 'only goes to communities with a dispensary. See <a href="tax-money.html">where the tax money goes</a> statewide.</p>')

    # Record clearing
    p.append('<h2 id="records"><span aria-hidden="true">⚖️</span> Record clearing</h2>')
    p.append('<p>To seal or expunge an Ohio record, you file in the court where the case was decided. Start by looking up your case:</p>')
    if county_courts:
        for c in county_courts:
            contact = ''.join(f'<p>{label} {esc(c[key])}</p>' for key, label in (
                ('phone', '<span aria-hidden="true">☎</span> Phone:'), ('address', '<span aria-hidden="true">📍</span> Office:')) if c.get(key))
            p.append(f'<article class="cty-court"><h3>{esc(c["name"])}</h3>'
                     f'<p><a href="{esc(c["search_url"], quote=True)}">Open the court’s page</a></p><p>{esc(c["instructions"])}</p>{contact}'
                     f'<p class="result-meta">Checked {nice_date(c.get("checked_on") or courts["reviewed_on"])} · '
                     f'<a href="{esc(c["source_url"], quote=True)}">Official source</a></p></article>')
    else:
        p.append(f'<p>We have not found an official online case lookup for {esc(county)} County yet. The Supreme Court of Ohio lists '
                 f'every county’s courts in its <a href="{TRIAL_COURTS}">directory of Ohio trial courts</a>.</p>')
    p.append('<p>Who qualifies, the forms and free legal help are on the <a href="expungement.html">record clearing page</a>. '
             'Cases in a city or village municipal court are filed there, not with the county clerk.</p>')

    # More help
    p.append('<h2 id="more"><span aria-hidden="true">🧭</span> More help</h2><ul class="cty-links">'
             '<li><a href="medical.html">Medical card steps</a>: how to register as a patient or caregiver.</li>'
             '<li><a href="rules.html">Ohio’s cannabis rules</a>: possession, home grow and driving.</li>'
             '<li><a href="events.html">Ohio cannabis events</a> and <a href="news.html">news and key dates</a>.</li>'
             '<li><a href="directory.html">Business directory</a>: services, suppliers and groups in Ohio.</li>'
             f'<li><a href="{VET_GUIDE.format(slug=slug(county))}">{esc(county)} County in the Veteran Resource Guide</a>: '
             'the county veterans service office and local benefits.</li>'
             '<li><a href="https://the-reefer.com/">The Reefer</a>: cannabis laws in every state.</li></ul>')
    p.append('<p class="result-meta">Sources: Ohio government dispensary map, Ohio Department of Taxation distribution workbooks, '
             'and each court’s own website. Listings are factual records, not endorsements or paid placements. '
             '<a href="counties.html">All 88 Ohio counties</a>.</p>')
    p.append('</div></section>')
    return name, head + '\n'.join(p) + '\n' + foot


def index_page(counties, ctx):
    locs, centers, courts, tax, snapshot = ctx
    by_store = defaultdict(int)
    for l in locs:
        by_store[(l.get('county') or '').strip()] += 1
    money_by = defaultdict(float)
    for t in tax:
        money_by[t['county']] += float(t['total_usd'])
    court_counties = {c['county'] for c in courts['courts']}
    name = 'counties.html'
    with_store = sum(1 for c in counties if by_store[c])
    title = 'Ohio cannabis by county: dispensaries, tax money and record clearing | OhioWeed'
    desc = ('A page for each of Ohio’s 88 counties: licensed dispensaries or the nearest ones, host community cannabis tax money, '
            'and where to look up a case to clear a record.')
    head, foot = shell(title, desc, name, 'Ohio counties')
    rows = ''.join(
        f'<tr><th scope="row"><a href="{page_name(c)}">{esc(c)}</a></th><td class="num">{by_store[c] or "None"}</td>'
        f'<td class="num">{money(money_by[c]) if money_by[c] else "—"}</td><td>{"Yes" if c in court_counties else "Statewide directory"}</td></tr>'
        for c in counties)
    body = ('<section class="page-hero"><div class="wrap"><div class="breadcrumbs"><a href="index.html">Home</a> / Ohio counties</div>'
            '<div class="eyebrow">Ohio, the Heart of America · 88 counties</div><h1>Ohio cannabis, county by county</h1>'
            '<p>Pick your county to see its licensed dispensaries, the cannabis tax money paid to its communities, and where to look up '
            'a case to seal a record.</p></div></section><section class="main-content"><div class="wrap guide-body">'
            f'<ul class="cty-stats" aria-label="At a glance"><li><span class="cty-num">{with_store}</span> counties with a dispensary</li>'
            f'<li><span class="cty-num">{88 - with_store}</span> counties without one</li>'
            f'<li><span class="cty-num">{len(court_counties)}</span> counties with a court lookup listed</li></ul>'
            '<label for="cty-filter">Find your county</label> <input id="cty-filter" type="search" autocomplete="off" '
            'placeholder="Type a county name">'
            '<div class="table-scroll" tabindex="0" role="region" aria-labelledby="cty-cap"><table class="guide-table" id="cty-table">'
            '<caption id="cty-cap" class="sr-only">Ohio counties: dispensaries, host community tax paid and court lookups</caption>'
            '<thead><tr><th scope="col">County</th><th scope="col">Dispensaries</th><th scope="col">Host community tax paid, through October 2026</th>'
            f'<th scope="col">Court lookup</th></tr></thead><tbody>{rows}</tbody></table></div>'
            '<p id="cty-count" class="result-meta" role="status"></p>'
            f'<p class="result-meta">Dispensaries: Ohio government map snapshot retrieved {nice_date(snapshot)}. Tax: Ohio Department of Taxation '
            'distribution workbooks, credited to each community’s main county (see <a href="tax-money.html">where the tax money goes</a>). '
            'Courts: each court’s own website.</p>'
            '<script>(()=>{const f=document.getElementById("cty-filter"),rows=[...document.querySelectorAll("#cty-table tbody tr")],'
            's=document.getElementById("cty-count");f.addEventListener("input",()=>{const q=f.value.trim().toLowerCase();let n=0;'
            'rows.forEach(r=>{const m=!q||r.cells[0].textContent.toLowerCase().includes(q);r.hidden=!m;if(m)n++});'
            's.textContent=q?n+" of 88 counties shown":""})})();</script>'
            '</div></section>')
    return name, head + body + '\n' + foot


CSS = '''.cty-jump{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}.cty-jump a{border:1px solid var(--line);border-radius:999px;padding:6px 12px;background:var(--paper);color:var(--pine-2);font-weight:700}
.cty-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;list-style:none;padding:0;margin:0 0 22px}.cty-stats li{background:var(--paper);border:1px solid var(--line);border-left:6px solid var(--pine-2);border-radius:14px;padding:14px 16px;font-weight:600}
.cty-num{display:block;font-size:2rem;line-height:1.1;color:var(--pine-2)}
.cty-list{padding-left:20px}.cty-list li{margin:0 0 10px}
.cty-court{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:0 0 12px}.cty-court h3{margin:0 0 6px;font-size:1.1rem}.cty-court p{margin:6px 0}
.cty-links li{margin:0 0 8px}.guide-table .num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
#cty-filter{display:block;margin:6px 0 14px;padding:10px 12px;font-size:1rem;width:min(100%,360px);border:1px solid var(--line);border-radius:10px}
'''


def main():
    locs, centers, courts, tax = load()
    snapshot = max(s['recorded_on'] for l in locs for s in l.get('sources', []) if s.get('recorded_on'))
    ctx = (locs, centers, courts, tax, snapshot)
    counties = sorted(centers['counties'])
    assert len(counties) == 88, f'expected 88 Ohio counties, got {len(counties)}'
    unknown = {(l.get('county') or '').strip() for l in locs} - set(counties)
    assert not unknown, f'locations name counties not in the county list: {unknown}'
    for old in ROOT.glob('county-*.html'):
        old.unlink()
    for c in counties:
        name, text = county_page(c, ctx)
        (ROOT / name).write_text(text, encoding='utf-8')
    name, text = index_page(counties, ctx)
    (ROOT / name).write_text(text, encoding='utf-8')
    (ROOT / 'assets/counties.css').write_text(CSS, encoding='utf-8')
    with_store = len({(l.get('county') or '').strip() for l in locs})
    print(f'Built counties.html and 88 county pages: {with_store} counties with a dispensary, '
          f'{len({c["county"] for c in courts["courts"]})} with a court lookup')


if __name__ == '__main__':
    main()
