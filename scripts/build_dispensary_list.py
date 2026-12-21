#!/usr/bin/env python3
"""Write a plain list of Ohio dispensary location records into dispensaries.html.

The map and search on that page are drawn by JavaScript. This list is ordinary HTML,
grouped by county and city, so people without JavaScript and search engines can read
every location record too. It is rebuilt from data/public-locations.json each time,
between the markers <!-- location-list:start --> and <!-- location-list:end -->.
It also keeps two things in step with the data: the snapshot date in the notice at the top
(it read "October 10, 2026" long after the data had moved on), and a pointer to the full finder
(locations.html: distance from a ZIP, open now and hours), between <!-- finder-link:start/end -->.
Idempotent: running it twice gives the same page.
"""
import html, json, re, sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_store_pages  # noqa: E402
STORE_PAGES = build_store_pages.page_names(build_store_pages.load_locations())
PAGE = REPO / 'dispensaries.html'
DATA = REPO / 'data' / 'public-locations.json'
START, END = '<!-- location-list:start -->', '<!-- location-list:end -->'
# The list goes right after the source note under the map.
ANCHOR = 'Listings are factual records, not endorsements or paid placements.</p>'
FSTART, FEND = '<!-- finder-link:start -->', '<!-- finder-link:end -->'
FINDER = (FSTART + '<div class="rule-strip" style="margin:0 0 22px"><div><div class="eyebrow">Nearest first</div>'
          '<h2 style="margin:4px 0 6px">Want the closest store that is open now?</h2>'
          '<p>The dispensary finder sorts every Ohio store by distance from your ZIP code or your location, '
          'shows posted hours and which are open right now, and links each one to directions and a phone number.</p></div>'
          '<form action="locations.html" method="get" role="search" aria-label="Find the nearest dispensary" '
          'style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end"><input type="hidden" name="state" value="OH">'
          '<div class="field" style="margin:0"><label for="finder-q">Your ZIP code</label>'
          '<input id="finder-q" name="q" type="search" inputmode="numeric" autocomplete="postal-code" placeholder="43215" '
          'style="min-height:48px"></div><button class="button dark" type="submit">Open the finder</button></form></div>' + FEND)
NOTE_DATE = re.compile(r'(The state map snapshot was retrieved )[A-Z][a-z]+ \d{1,2}, \d{4}')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']


def snapshot_date(locations):
    """Newest date the state map snapshot was recorded for an Ohio location, as "December 17, 2026"."""
    days = [s.get('recorded_on') for l in locations if l.get('state') == 'OH'
            for s in l.get('sources', []) if s.get('claim') == 'government-location-snapshot' and s.get('recorded_on')]
    if not days:
        return None
    y, m, d = max(days).split('-')
    return f'{MONTHS[int(m) - 1]} {int(d)}, {y}'


def build_block(locations):
    by_county = defaultdict(lambda: defaultdict(list))
    for loc in locations:
        if loc.get('state') != 'OH':
            continue
        county = (loc.get('county') or 'County not listed').strip()
        city = (loc.get('city') or 'City not listed').strip()
        by_county[county][city].append(loc)
    esc = html.escape
    parts = [START,
             '<section aria-labelledby="by-county" style="margin-top:34px">',
             '<h2 id="by-county" style="font-size:1.6rem;letter-spacing:-.04em;margin:0 0 6px">Ohio dispensary locations by county and city</h2>',
             '<p class="result-meta">The same records as the map, from the Ohio government map snapshot. '
             'Confirm current license status, hours and medical or adult-use service with the Division of Cannabis Control before you go. '
             'Each county also has its own page with local tax money and court lookups: <a href="counties.html">Ohio counties</a>.</p>']
    for county in sorted(by_county):
        cities = by_county[county]
        count = sum(len(v) for v in cities.values())
        parts.append(f'<details><summary><strong>{esc(county)} County</strong> ({count})</summary>')
        for city in sorted(cities):
            parts.append(f'<h3 style="font-size:1rem;margin:14px 0 4px">{esc(city)}</h3><ul style="margin:0 0 6px;padding-left:20px">')
            for loc in sorted(cities[city], key=lambda l: (l.get('name') or '').lower()):
                addr = ', '.join(x for x in [loc.get('address'), loc.get('city'), ('OH ' + loc['postal_code']) if loc.get('postal_code') else 'OH'] if x)
                phone = loc.get('snapshot_phone')
                line = f'<strong>{esc(loc.get("name") or "Unnamed location")}</strong>'
                if STORE_PAGES.get(loc.get('id')):  # each store's own page (build_store_pages.py)
                    line = f'<a href="{STORE_PAGES[loc["id"]]}">{line}</a>'
                line += f', {esc(addr)}'
                if phone:
                    line += f', {esc(phone)}'
                parts.append(f'<li>{line}</li>')
            parts.append('</ul>')
        parts.append('</details>')
    parts += ['</section>', END]
    return ''.join(parts)


def main():
    page = PAGE.read_text()
    data = json.loads(DATA.read_text())
    locations = data['locations'] if isinstance(data, dict) else data
    block = build_block(locations)
    when = snapshot_date(locations)
    if when:
        page = NOTE_DATE.sub(lambda m: m.group(1) + when, page, count=1)
    if FSTART in page:
        page = re.sub(re.escape(FSTART) + '.*?' + re.escape(FEND), lambda m: FINDER, page, count=1, flags=re.S)
    else:
        notice_end = page.index('</div>', page.index('<div class="notice"><strong>Important:</strong>')) + len('</div>')
        page = page[:notice_end] + FINDER + page[notice_end:]
    if START in page:
        page = re.sub(re.escape(START) + '.*?' + re.escape(END), lambda m: block, page, count=1, flags=re.S)
    elif ANCHOR in page:
        page = page.replace(ANCHOR, ANCHOR + block, 1)
    else:
        raise SystemExit('dispensaries.html: could not find where to put the location list')
    PAGE.write_text(page)
    print('Wrote the location list into dispensaries.html')


if __name__ == '__main__':
    main()
