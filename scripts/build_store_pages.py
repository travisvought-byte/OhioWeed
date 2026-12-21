#!/usr/bin/env python3
"""Build one page per Ohio dispensary location (dispensary-<name>-<city>.html).

Dispensaries are the records people search for most (December 21, 2026), so each store on the Ohio
government dispensary map gets its own page, built from data/public-locations.json (mirrored from
ohio-cannabis-directory). Each page shows only what the records say:
- the store's name, street address, county, phone and the hours the state map lists;
- its license number and type, as the map gives them, with the map snapshot and its retrieval date;
- the store's own web page and menu pages, where the directory has reviewed them (each with its date);
- links that open the street address in Google Maps and OpenStreetMap;
- the nearest other Ohio dispensaries, in straight-line miles between the map's own points;
- Store structured data (schema.org): PostalAddress, telephone, the map's coordinates, the hours when every
  day reads cleanly, and sameAs the store's own page when the directory has one. Nothing else is claimed.

It also keeps sitemap.xml in step: every store page is listed, and a page that is no longer built is taken off.
seo.py, run last in the refresh, stamps each page's lastmod.

Run: python3 scripts/build_store_pages.py   (idempotent; refresh-ohio-pages.yml runs it after the mirror)
"""
import html
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
SITE = 'https://ohioweed.org'
PREFIX = 'dispensary-'
NEARBY = 5
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']  # hours_week[0] is Sunday
# The license kinds the directory records, worded as the dispensary finder (locations.html) words them.
KIND = {'adult-use': 'Adult-use', 'medical': 'Medical', 'dual-use': 'Dual-use (adult-use and medical)', 'other': 'Other'}
DCC = 'https://com.ohio.gov/divisions-and-programs/cannabis-control'
esc = html.escape


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')


def nice_date(iso):
    y, m, d = iso.split('-')
    return f'{MONTHS[int(m) - 1]} {int(d)}, {y}'


def load_locations():
    data = json.loads((DATA / 'public-locations.json').read_text(encoding='utf-8'))
    locs = data['locations'] if isinstance(data, dict) else data
    return [l for l in locs if l.get('state') == 'OH' and l.get('address')]


def page_names(locs):
    """{location id: page name}. A name and town shared by more than one store gets each one's street on the end
    (or its record id, when the streets match too), so no page depends on the order the records came in."""
    groups = defaultdict(list)
    for l in locs:
        base = '-'.join(p for p in (slug(l.get('name'))[:60].strip('-'), slug(l.get('city'))) if p)
        groups[PREFIX + base].append(l)
    out = {}
    for base, group in groups.items():
        tails = [''] if len(group) == 1 else ['-' + slug(l['address'])[:40].strip('-') for l in group]
        if len(set(tails)) < len(group):
            tails = ['-' + slug(l['id']) for l in group]
        for l, tail in zip(group, tails):
            out[l['id']] = f'{base}{tail}.html'
    assert len(set(out.values())) == len(out), 'two store pages share a name'
    return out


def address(l):
    return ', '.join(x for x in [l.get('address'), l.get('city'), ('OH ' + l['postal_code']) if l.get('postal_code') else 'OH'] if x)


def has_point(l):
    return l.get('latitude') is not None and l.get('longitude') is not None


def miles(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a['latitude'], a['longitude'], b['latitude'], b['longitude']))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def nearby(l, locs):
    others = [o for o in locs if o['id'] != l['id']]
    if has_point(l):
        return sorted(((miles(l, o), o) for o in others if has_point(o)), key=lambda x: (x[0], (x[1].get('name') or '').lower()))[:NEARBY], True
    town = (l.get('city') or '').lower()
    return [(None, o) for o in sorted((o for o in others if (o.get('city') or '').lower() == town),
                                      key=lambda o: (o.get('name') or '').lower())[:NEARBY]], False


def county_page(county):
    return f'county-{slug(county)}.html'


def snapshot(l):
    return next((s for s in l.get('sources', []) if s.get('claim') == 'government-location-snapshot'), None)


def own_pages(l):
    """The store's own web page and menu pages, as the directory reviewed them: [(label, url, source)]."""
    out = []
    contact = l.get('contact') or {}
    by_claim = {s.get('claim'): s for s in l.get('sources', [])}
    if contact.get('website'):
        out.append(('Store website', contact['website'], by_claim.get('location-contact')))
    menu = by_claim.get('location-menu')
    if menu:
        for i, url in enumerate(u.strip() for u in (menu.get('value') or '').split('|')):
            if url.startswith('https://'):
                out.append(('Menu' if i == 0 else f'Menu {i + 1}', url, menu))
    return out


def own_site(l):
    """The store's own page, for sameAs: the reviewed store page, or the operator page its menus came from."""
    contact = l.get('contact') or {}
    if (contact.get('website') or '').startswith('https://'):
        return contact['website']
    menu = next((s for s in l.get('sources', []) if s.get('claim') == 'location-menu'), None)
    return menu['source_url'] if menu and (menu.get('source_url') or '').startswith('https://') else None


def hhmm(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


def clock(minutes):
    h, m = divmod(minutes, 60)
    h12 = h % 12 or 12
    return f'{h12}{":%02d" % m if m else ""} {"AM" if h < 12 or h == 24 else "PM"}'


def week_rows(week):
    rows = []
    for i, day in enumerate(week):
        if day is None:
            text = 'Not clear on the state map; call the store'
        elif not day:
            text = 'Closed'
        else:
            text = ', '.join(f'{clock(a)} to {clock(b)}' for a, b in day)
        rows.append(f'<tr><th scope="row">{DAYS[i]}</th><td>{esc(text)}</td></tr>')
    return ''.join(rows)


def store_ld(l, url, site):
    store = {'@type': 'Store', '@id': url + '#store', 'name': l['name'], 'url': url,
             'address': {k: v for k, v in {'@type': 'PostalAddress', 'streetAddress': l.get('address'), 'addressLocality': l.get('city'),
                                           'addressRegion': 'OH', 'postalCode': l.get('postal_code'), 'addressCountry': 'US'}.items() if v}}
    if l.get('snapshot_phone'):
        store['telephone'] = l['snapshot_phone']
    if has_point(l):
        store['geo'] = {'@type': 'GeoCoordinates', 'latitude': l['latitude'], 'longitude': l['longitude']}
    week = l.get('hours_week')
    if week and len(week) == 7 and all(d is not None for d in week):
        store['openingHoursSpecification'] = [
            {'@type': 'OpeningHoursSpecification', 'dayOfWeek': f'https://schema.org/{DAYS[i]}', 'opens': hhmm(a), 'closes': hhmm(b if b < 1440 else 1439)}
            for i, day in enumerate(week) for a, b in day]
    if site:
        store['sameAs'] = [site]
    if (l.get('license') or {}).get('number'):
        store['identifier'] = {'@type': 'PropertyValue', 'propertyID': 'Ohio Division of Cannabis Control license number',
                               'value': l['license']['number']}
    return store


def shell(title, desc, name):
    """Head, header and footer from homegrown.html, with this page's own title, description and address."""
    page = (ROOT / 'homegrown.html').read_text(encoding='utf-8')
    head, rest = page.split('<main id="main-content">', 1)
    foot = rest[rest.index('</main>') + len('</main>'):]
    old_title = re.search(r'<title>(.*?)</title>', head).group(1)
    old_desc = re.search(r'<meta name="description" content="(.*?)">', head).group(1)
    head = head.replace(old_title, esc(title, quote=False)).replace(old_desc, esc(desc))
    head = head.replace('https://ohioweed.org/homegrown.html', f'{SITE}/{name}')
    head = re.sub(r'<script type="application/ld\+json"[^>]*>.*?</script>', '', head, flags=re.S)
    head = head.replace('<link rel="stylesheet" href="assets/easy-read.css">',
                        '<link rel="stylesheet" href="assets/counties.css"><link rel="stylesheet" href="assets/stores.css">'
                        '<link rel="stylesheet" href="assets/easy-read.css">', 1)
    assert 'assets/stores.css' in head and 'homegrown' not in head.lower(), name
    return head, '</main>' + foot


def build_page(l, locs, names):
    name = names[l['id']]
    url = f'{SITE}/{name}'
    full = address(l)
    lic = l.get('license') or {}
    kind = KIND.get(lic.get('kind'), (lic.get('kind') or '').capitalize())
    snap = snapshot(l)
    label = re.search(r'source license label ([^;]+)', snap['value']).group(1).strip() if snap and 'source license label' in snap.get('value', '') else ''
    county = (l.get('county') or '').strip()
    town = l.get('city') or ''
    title = f'{l["name"]}, {town}, Ohio: dispensary address, phone and hours | OhioWeed'
    desc = (f'{l["name"]} at {full}: ' + ('phone, ' if l.get('snapshot_phone') else '') + ('hours, ' if l.get('snapshot_hours') else '')
            + (f'license {lic["number"]}, ' if lic.get('number') else '') + 'a map link and the nearest dispensaries, from the Ohio state dispensary map.')
    head, foot = shell(title, desc, name)
    graph = [{'@type': 'ItemPage', '@id': url, 'url': url, 'name': title.replace(' | OhioWeed', ''), 'description': desc, 'inLanguage': 'en-US',
              'isPartOf': {'@type': 'WebSite', '@id': f'{SITE}/#website', 'name': 'OhioWeed', 'url': f'{SITE}/'}},
             {'@type': 'BreadcrumbList', 'itemListElement': [
                 {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': f'{SITE}/'},
                 {'@type': 'ListItem', 'position': 2, 'name': 'Dispensaries', 'item': f'{SITE}/dispensaries.html'},
                 *([{'@type': 'ListItem', 'position': 3, 'name': f'{county} County', 'item': f'{SITE}/{county_page(county)}'}] if county else []),
                 {'@type': 'ListItem', 'position': 4 if county else 3, 'name': l['name'], 'item': url}]},
             store_ld(l, url, own_site(l))]
    ld = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    head = head.replace('</head>', f'<script type="application/ld+json" id="store-ld">{ld}</script></head>', 1)

    q = quote(full)
    crumbs = '<a href="index.html">Home</a> / <a href="dispensaries.html">Dispensaries</a> / '
    if county:
        crumbs += f'<a href="{county_page(county)}">{esc(county)} County</a> / '
    p = [f'<section class="page-hero"><div class="wrap"><div class="breadcrumbs">{crumbs}{esc(l["name"])}</div>'
         '<div class="eyebrow">Ohio, the Heart of America · Licensed dispensary</div>'
         f'<h1>{esc(l["name"])}</h1><p>{esc(kind + " dispensary" if kind else "Dispensary")} at {esc(full)}.</p></div></section>',
         '<section class="main-content"><div class="wrap guide-body">']
    acts = []
    if l.get('snapshot_phone'):
        acts.append(f'<a class="button dark" href="tel:{esc(re.sub(r"[^0-9+]", "", l["snapshot_phone"]))}"><span aria-hidden="true">☎</span> Call {esc(l["snapshot_phone"])}</a>')
    acts.append(f'<a class="button dark" href="https://www.google.com/maps/search/?api=1&amp;query={q}"><span aria-hidden="true">📍</span> Open in Google Maps</a>')
    acts.append(f'<a class="button dark" href="https://www.openstreetmap.org/search?query={q}"><span aria-hidden="true">🗺</span> Open in OpenStreetMap</a>')
    p.append('<div class="store-acts" role="group" aria-label="Call or get directions">' + ''.join(acts) + '</div>')

    facts = [('Address', esc(full))]
    if county:
        facts.append(('County', f'<a href="{county_page(county)}">{esc(county)} County</a>'))
    if l.get('snapshot_phone'):
        facts.append(('Phone', esc(l['snapshot_phone'])))
    if l.get('snapshot_hours'):
        facts.append(('Hours on the state map', esc(l['snapshot_hours'])))
    if lic.get('number'):
        facts.append(('License number', esc(lic['number'])))
    if kind:
        facts.append(('License type', esc(kind)))
    if lic.get('regulator'):
        facts.append(('Regulator', f'<a href="{DCC}">{esc(lic["regulator"])}</a>'))
    if label:
        facts.append(('Label on the state map', esc(label)))
    for lbl, link, _src in own_pages(l):
        facts.append((esc(lbl), f'<a href="{esc(link, quote=True)}" rel="noopener nofollow">{esc(re.sub(r"^https?://(www[.])?", "", link).rstrip("/")[:60])}</a>'))
    p.append('<h2 id="details"><span aria-hidden="true">🏪</span> Store details</h2><dl class="store-facts">'
             + ''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in facts) + '</dl>')
    week = l.get('hours_week')
    if week and len(week) == 7:
        p.append('<div class="table-scroll" tabindex="0" role="region" aria-labelledby="store-hours-cap"><table class="guide-table store-week">'
                 f'<caption id="store-hours-cap">Hours by day, read from the state map’s text</caption><thead><tr><th scope="col">Day</th>'
                 f'<th scope="col">Hours</th></tr></thead><tbody>{week_rows(week)}</tbody></table></div>')
    p.append(f'<p class="result-meta">Hours, menus and prices change, so call the store before you go. License status can be confirmed with the '
             f'<a href="{DCC}">Division of Cannabis Control</a>. Listings are factual records, not endorsements or paid placements.</p>')

    near, by_distance = nearby(l, locs)
    if near:
        p.append('<h2 id="nearby"><span aria-hidden="true">🧭</span> ' + ('Nearest other dispensaries' if by_distance else f'Other dispensaries in {esc(town)}') + '</h2>'
                 '<ul class="cty-list">' + ''.join(
                     f'<li><a href="{names[o["id"]]}"><strong>{esc(o.get("name") or "Unnamed location")}</strong></a>, {esc(address(o))}'
                     + (f', about {d:.1f} miles' if d is not None else '') + '</li>' for d, o in near) + '</ul>')
        if by_distance:
            p.append('<p class="result-meta">Straight-line miles between the points on the state map. Driving distance is longer. '
                     'Sort every store by distance from your ZIP code in the <a href="locations.html">dispensary finder</a>.</p>')

    p.append('<h2 id="more"><span aria-hidden="true">🤝</span> More free help</h2><ul class="cty-links">'
             '<li><a href="medical.html">Medical card steps</a> and <a href="rules.html">Ohio’s cannabis rules</a>.</li>'
             + (f'<li><a href="{county_page(county)}">{esc(county)} County</a>: local cannabis tax money and court lookups for record sealing.</li>' if county else '')
             + '<li><a href="https://guide.vethomeguard.org/">Veteran Resource Guide</a>: veterans and families, plus '
               '<a href="https://the-reefer.com/cannabis-veterans.html">what cannabis means for VA benefits</a>.</li>'
               '<li><a href="https://mobilitytalk.org/">Mobility Talk</a>: disability help, including getting to a dispensary or a doctor.</li>'
               '<li><a href="https://afromaps.org/">Afromaps</a>: Black communities in Ohio and beyond.</li>'
               '<li><a href="https://ninas-map.com/">Nina’s Map</a>: Native and Indigenous people.</li>'
               '<li><a href="https://www.yogamomtalk.com/ohio/">OhioMom on Yoga Mom Talk</a>: moms, parents and families.</li>'
               '<li><a href="https://www.findbingo.org/ohio/">Ohio Bingo Finder</a>: bingo games and senior centers near you.</li>'
               '<li><a href="https://the-reefer.com/">The Reefer</a>: cannabis laws and licensed businesses in every state.</li></ul>')

    src = ['<h2 id="sources"><span aria-hidden="true">📄</span> Sources</h2><ol class="store-sources">']
    if snap:
        src.append(f'<li><a href="{esc(snap["source_url"], quote=True)}">Ohio government dispensary map</a> (Ohio Division of Cannabis Control data), '
                   f'snapshot retrieved {nice_date(snap["recorded_on"])}. <span class="result-meta">{esc(snap.get("limitations") or "")}</span></li>')
    seen = set()
    for _lbl, _link, s in own_pages(l):
        if s and s['id'] not in seen:
            seen.add(s['id'])
            src.append(f'<li><a href="{esc(s["source_url"], quote=True)}">The store’s own page</a>, reviewed {nice_date(s.get("reviewed_on") or s["recorded_on"])}. '
                       f'<span class="result-meta">{esc(s.get("limitations") or "")}</span></li>')
    src.append('</ol><p class="result-meta">Something wrong? Write to <a href="mailto:travis@vethomeguard.org">travis@vethomeguard.org</a>. '
               '<a href="dispensaries.html">Every Ohio dispensary</a> · <a href="counties.html">All 88 Ohio counties</a></p>')
    p.append(''.join(src))
    p.append('</div></section>')
    return name, head + '<main id="main-content">' + '\n'.join(p) + '\n' + foot


CSS = ('.store-acts{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 20px}'
       '.store-facts{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:8px 20px;margin:0 0 18px;max-width:820px}'
       '.store-facts dt{font-weight:800}.store-facts dd{margin:0;overflow-wrap:anywhere}'
       '.store-week{max-width:520px}.store-sources li{margin:0 0 10px}'
       '@media(max-width:560px){.store-facts{grid-template-columns:1fr;gap:2px}.store-facts dt{margin-top:8px}}\n')


def sync_sitemap(names):
    """List every store page in sitemap.xml and drop store pages that are no longer built."""
    path = ROOT / 'sitemap.xml'
    text = path.read_text(encoding='utf-8')
    text = re.sub(r'\s*<url><loc>' + re.escape(SITE) + r'/' + PREFIX + r'[^<]+</loc>(?:<lastmod>[^<]*</lastmod>)?</url>', '', text)
    add = ''.join(f'  <url><loc>{SITE}/{n}</loc></url>\n' for n in sorted(names))
    text = text.replace('</urlset>', add + '</urlset>', 1)
    text = re.sub(r'(</url>)(  <url>)', r'\1\n\2', text)
    path.write_text(text, encoding='utf-8')


def main():
    locs = load_locations()
    names = page_names(locs)
    for old in ROOT.glob(PREFIX + '*.html'):
        if old.name not in names.values():
            old.unlink()
    for l in locs:
        name, text = build_page(l, locs, names)
        (ROOT / name).write_text(text, encoding='utf-8')
    (ROOT / 'assets/stores.css').write_text(CSS, encoding='utf-8')
    sync_sitemap(names.values())
    print(f'Built {len(names)} Ohio dispensary pages ({sum(1 for l in locs if has_point(l))} with map points, '
          f'{sum(1 for l in locs if l.get("snapshot_hours"))} with hours, {sum(1 for l in locs if own_site(l))} with the store’s own page)')


if __name__ == '__main__':
    main()
