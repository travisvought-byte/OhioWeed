#!/usr/bin/env python3
"""Give every page in sitemap.xml the structured data search engines read.

Each listed page gets a WebPage and a BreadcrumbList (Home > page) unless it
already carries one of its own; the home page gets WebSite and Organization.
Everything stated here is already on the page: its title, description and
canonical address. The block this script writes carries id="ow-seo" and is
rewritten on every run, so running it again changes nothing.

Runs at the end of scripts/mirror_directory.py and as the last step of the
refresh workflow, after the pages that other scripts rebuild. It finishes by
writing each listed page's lastmod into sitemap.xml (scripts/sitemap_lastmod.py).
"""
import json
import re
import sys
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitemap_lastmod  # noqa: E402

SITE = 'https://ohioweed.org'
OURS = re.compile(r'<script type="application/ld\+json" id="ow-seo">.*?</script>', re.S)
BLOCK = re.compile(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
PAGE_TYPES = {'WebPage', 'CollectionPage', 'AboutPage', 'FAQPage', 'ItemPage', 'ContactPage',
              'SearchResultsPage', 'ProfilePage', 'MedicalWebPage', 'QAPage'}
WEBSITE = {'@type': 'WebSite', '@id': f'{SITE}/#website', 'name': 'OhioWeed', 'url': f'{SITE}/'}


def listed_pages(root: Path):
    sitemap = (root / 'sitemap.xml').read_text(encoding='utf-8')
    for url in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', sitemap):
        rel = url[len(SITE):].lstrip('/') or 'index.html'
        if rel.endswith('/'):
            rel += 'index.html'
        yield url, root / rel


def types_in(text: str) -> set:
    found = set()

    def walk(node):
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            t = node.get('@type')
            for one in (t if isinstance(t, list) else [t]):
                if one:
                    found.add(one)
            for v in node.values():
                walk(v)
    for raw in BLOCK.findall(text):
        try:
            walk(json.loads(raw))
        except ValueError:
            pass
    return found


def meta(text: str, pattern: str) -> str:
    m = re.search(pattern, text)
    return re.sub(r'\s+', ' ', unescape(m.group(1))).strip() if m else ''


def graph_for(text: str, url: str, home: bool) -> list:
    have = types_in(OURS.sub('', text))
    title = meta(text, r'<title>([^<]*)</title>')
    desc = meta(text, r'<meta name="description" content="([^"]*)"')
    url = meta(text, r'<link rel="canonical" href="([^"]+)"') or url
    short = re.sub(r'\s*\|\s*(OhioWeed|Travis Vought)\s*$', '', title) or title
    out = []
    if home:
        if 'WebSite' not in have:
            out.append({**WEBSITE, **({'description': desc} if desc else {})})
        if 'Organization' not in have:
            out.append({'@type': 'Organization', '@id': f'{SITE}/#organization', 'name': 'OhioWeed',
                        'url': f'{SITE}/', 'logo': f'{SITE}/favicon.svg'})
        return out
    if not have & PAGE_TYPES:
        page = {'@type': 'WebPage', '@id': url, 'url': url, 'name': title, 'inLanguage': 'en-US',
                'isPartOf': WEBSITE}
        if desc:
            page['description'] = desc
        out.append(page)
    if 'BreadcrumbList' not in have:
        out.append({'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': f'{SITE}/'},
            {'@type': 'ListItem', 'position': 2, 'name': short, 'item': url}]})
    return out


def finish_site(root: Path) -> int:
    changed = 0
    for url, path in listed_pages(root):
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        clean = OURS.sub('', text)
        graph = graph_for(clean, url, path.name == 'index.html' and path.parent == root)
        block = ''
        if graph:
            data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False,
                              separators=(',', ':')).replace('</', '<\\/')
            block = f'<script type="application/ld+json" id="ow-seo">{data}</script>'
        # Keep the block where it already stands, so other head finishers never trade places with it.
        first = OURS.search(text)
        if first:
            done = text[:first.start()] + block + OURS.sub('', text[first.end():])
        else:
            done = clean.replace('</head>', block + '</head>', 1)
        if done != text:
            path.write_text(done, encoding='utf-8')
            changed += 1
    # Last of all: each listed page's lastmod is the day its file last changed (sitemap_lastmod.py, page-dates.json).
    sitemap_lastmod.stamp(root)
    return changed


if __name__ == '__main__':
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
    print(f'Structured data written on {finish_site(root)} pages')
