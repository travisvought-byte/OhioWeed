#!/usr/bin/env python3
"""Build tax-money.html: where Ohio's adult-use cannabis tax goes to local governments.

Owner request, December 7, 2026 (Travis, after Gerald Moore Jr. of Ohio Cannabis Report pointed out how much
cities have collected): follow the host community money with public records, published on OhioWeed.

Inputs, all in data/cannabis-tax/:
- host-community-totals.csv and host-community-payments.csv: built from the Ohio Department of Taxation's
  distribution workbooks (links on every row).
- spending.json: what each local government has said or done with the money, each with its own source.

To update after a new monthly workbook, rebuild the two CSVs, then run: python3 scripts/build_tax_money.py
The page keeps the shared head, header and footer of homegrown.html so it matches the rest of the site.
"""
import csv
import html
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data/cannabis-tax'
OUT = ROOT / 'tax-money.html'
NAME = 'tax-money.html'
TITLE = 'Where Ohio’s cannabis tax money goes | OhioWeed'
DESC = ('Ohio sends 36% of its adult-use cannabis tax to the cities, villages and townships that host a dispensary. '
        'See how much each one got, what they are doing with it, and how to ask your own community.')
ODT_PAGE = 'https://tax.ohio.gov/government/resources/adult-use-marijuana'
LAW = 'https://codes.ohio.gov/ohio-revised-code/section-3796.40'
AUDITOR = 'https://ohioauditor.gov/publications/bulletins/2025/2025-003.pdf'
RECORDS_LAW = 'https://codes.ohio.gov/ohio-revised-code/section-149.43'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
GROUPS = [
    ('fund', 'Kept in its own fund', 'The money sits in a separate fund, and council decides each use.'),
    ('use', 'Set aside for a named use', 'The government has said what the money pays for.'),
    ('proposed', 'Still being decided', 'A plan or ordinance has been proposed, or officials say they have not decided.'),
    ('general', 'Into the general fund', 'Mixed with other revenue, so no record shows exactly what it buys.'),
    ('none', 'No public record found yet', 'Big recipients with no council or trustee record, budget line or news report we could find.'),
]
esc = html.escape


def short(name):
    """Columbus City -> Columbus; Ravenna City (Portage County) -> Ravenna (Portage County). Townships keep the word."""
    return re.sub(r' (City|Village)(?= \(|$)', '', name)


def money(v, digits=0):
    return f'${v:,.{digits}f}'


def millions(v):
    return f'${v / 1e6:.1f}M' if v >= 1e6 else f'${v / 1e3:,.0f}K'


def nice_date(iso):
    parts = iso.split('-')
    if len(parts) == 3:
        return f'{MONTHS[int(parts[1]) - 1]} {int(parts[2])}, {parts[0]}'
    if len(parts) == 2:
        return f'{MONTHS[int(parts[1]) - 1]} {parts[0]}'
    return iso


def shell():
    """Head, header and footer from homegrown.html, with this page's own title, description and address."""
    page = (ROOT / 'homegrown.html').read_text(encoding='utf-8')
    head, rest = page.split('<main id="main-content">', 1)
    foot = rest[rest.index('</main>') + len('</main>'):]
    old_title = re.search(r'<title>(.*?)</title>', head).group(1)
    old_desc = re.search(r'<meta name="description" content="(.*?)">', head).group(1)
    head = head.replace(old_title, esc(TITLE, quote=False)).replace(old_desc, esc(DESC))
    head = head.replace('https://ohioweed.org/homegrown.html', 'https://ohioweed.org/' + NAME)
    head = head.replace('"name":"Homegrown Farm Stand Act"', '"name":"Where the cannabis tax money goes"')
    # Before easy-read.css, which reefer_family.py keeps last so its larger, easier text wins.
    head = head.replace('<link rel="stylesheet" href="assets/easy-read.css">',
                        '<link rel="stylesheet" href="assets/tax-money.css"><link rel="stylesheet" href="assets/easy-read.css">', 1)
    assert 'assets/tax-money.css' in head
    assert 'homegrown' not in head.lower(), 'the shared head still names the homegrown page'
    return head + '<main id="main-content">', '</main>' + foot


def load():
    totals = list(csv.DictReader((DATA / 'host-community-totals.csv').open(encoding='utf-8')))
    payments = list(csv.DictReader((DATA / 'host-community-payments.csv').open(encoding='utf-8')))
    spending = json.loads((DATA / 'spending.json').read_text(encoding='utf-8'))
    return totals, payments, spending


def split_bar():
    return ('<figure class="tm-split" aria-labelledby="tm-split-cap">'
            '<div class="tm-split-bar" aria-hidden="true"><span class="tm-local" style="width:36%">36%</span>'
            '<span class="tm-state" style="width:64%">64%</span></div>'
            '<figcaption id="tm-split-cap"><span class="tm-key tm-local"></span><strong>36%</strong> goes to the '
            'cities, villages and townships that have at least one licensed dispensary, by how much tax was collected there. '
            '<span class="tm-key tm-state"></span><strong>64%</strong> goes to the state’s general revenue fund. '
            f'Counties get no share. Source: <a href="{LAW}">Ohio Revised Code 3796.40</a>, in effect since March 20, 2026.'
            '</figcaption></figure>')


def bars(rows, label, note):
    top = max(v for _, v in rows)
    items = ''.join(f'<li><span class="tm-bar-name">{esc(n)}</span><span class="tm-bar-track" aria-hidden="true">'
                    f'<span class="tm-bar-fill" style="width:{v / top * 100:.1f}%"></span></span>'
                    f'<span class="tm-bar-value">{money(v)}</span></li>' for n, v in rows)
    return f'<figure class="tm-bars-fig"><figcaption class="tm-fig-title">{label}</figcaption><ol class="tm-bars">{items}</ol><p class="result-meta">{note}</p></figure>'


def monthly(payments):
    by = defaultdict(float)
    for p in payments:
        m = re.match(r'(\d{4})-(\d{2}) \(month\)', p['tax_period'])
        if m and m.group(1) == '2026':
            by[int(m.group(2))] += float(p['amount_usd'])
    return [(MONTHS[k - 1], by[k]) for k in sorted(by)]


def spending_cards(spending, totals_by):
    out = []
    for key, title, blurb in GROUPS:
        entries = [e for e in spending['entries'] if e['group'] == key]
        if not entries:
            continue
        entries.sort(key=lambda e: -float(totals_by[e['name']]['total_usd']))
        cards = []
        for e in entries:
            t = totals_by[e['name']]
            src = ''
            if e.get('url'):
                links = [(e['source'], e['url'], e['date'])] + [(a['source'], a['url'], a['date']) for a in e.get('also', [])]
                src = '<p class="tm-src">Source: ' + '; '.join(
                    f'<a href="{esc(u, quote=True)}">{esc(s)}</a>, {nice_date(d)}' for s, u, d in links) + '</p>'
            text = e.get('text') or 'No council or trustee record, budget line or news report found yet.'
            cards.append(f'<article class="tm-card tm-{key}"><h4>{esc(short(e["name"]))}</h4>'
                         f'<p class="tm-amt">{money(float(t["total_usd"]))} received · {esc(t["county"])} County</p>'
                         f'<p>{esc(text)}</p>{src}</article>')
        out.append(f'<section class="tm-group" aria-labelledby="g-{key}"><h3 id="g-{key}">{esc(title)} '
                   f'<span class="tm-count">({len(entries)})</span></h3><p class="tm-blurb">{esc(blurb)}</p>'
                   f'<div class="tm-cards">{"".join(cards)}</div></section>')
    return ''.join(out)


def table(totals):
    rows = []
    for t in totals:
        nm = short(t['local_government'])
        oct_v = float(t['oct_2026_usd'] or 0)
        rows.append(f'<tr data-q="{esc((nm + " " + t["all_counties"] + " " + t["type"]).lower(), quote=True)}">'
                    f'<td>{t["rank"]}</td><th scope="row">{esc(nm)}</th><td>{esc(t["county"])}</td>'
                    f'<td>{esc(t["type"])}</td><td class="num">{money(float(t["total_usd"]))}</td>'
                    f'<td class="num">{money(oct_v) if oct_v else "–"}</td></tr>')
    return ('<div class="toolbar tm-toolbar"><div class="field"><label for="tm-q">Find your city, village, township or county</label>'
            '<input id="tm-q" type="search" autocomplete="off" placeholder="For example: Dayton or Hamilton"></div>'
            '<p id="tm-q-count" class="result-meta" role="status" aria-live="polite"></p></div>'
            '<div class="tm-table-wrap" tabindex="0" role="region" aria-labelledby="tm-table-cap">'
            '<table class="guide-table tm-table"><caption id="tm-table-cap">Host community cannabis payments to every Ohio '
            'local government, August 2024 through October 2026 sales. Source: Ohio Department of Taxation distribution workbooks.</caption>'
            '<thead><tr><th scope="col">Rank</th><th scope="col">Community</th><th scope="col">County</th><th scope="col">Type</th>'
            '<th scope="col" class="num">Total received</th><th scope="col" class="num">October 2026</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p id="tm-none" class="empty-state" hidden>No community by that name has received a payment. It may have no '
            'licensed dispensary, or it may not allow them.</p>')


REQUEST = '''Subject: Public records request: cannabis tax money

Hello,

Under Ohio Revised Code 149.43, I am requesting copies of these records of [CITY, VILLAGE OR TOWNSHIP] from January 1, 2026 to today:

1. Records of each adult-use cannabis (host community) payment received from the Ohio Department of Taxation, showing the date, the amount and the fund or account it was posted to.
2. Any ordinance or resolution that receives, sets aside, restricts or spends this money, including any that creates a fund for it, with the vote.
3. Spending and appropriation reports for that fund or account.
4. Meeting agendas, minutes or staff memos where council or the trustees discussed how to use it.

Electronic copies by email are fine. If any part is withheld, please cite the legal reason, as ORC 149.43(B)(3) requires. If there is a fee, please tell me the amount first.

Thank you,
[YOUR NAME]'''


def body(totals, payments, spending):
    total = sum(float(t['total_usd']) for t in totals)
    back = sum(float(t['back_pay_aug2024_dec2025_usd']) for t in totals)
    oct_total = sum(float(t['oct_2026_usd'] or 0) for t in totals)
    by_type = defaultdict(lambda: [0, 0.0])
    for t in totals:
        by_type[t['type']][0] += 1
        by_type[t['type']][1] += float(t['total_usd'])
    totals_by = {t['local_government']: t for t in totals}
    top = [(short(t['local_government']), float(t['total_usd'])) for t in totals[:15]]
    top15_share = sum(v for _, v in top) / total
    months = monthly(payments)
    checked = nice_date(totals[0]['retrieved_on'])
    wb_back = totals[0]['source_url_back_pay']
    wb_2026 = totals[0]['source_url_2026']
    found = len([e for e in spending['entries'] if e['group'] != 'none'])
    return f'''
<section class="page-hero"><div class="wrap"><div class="breadcrumbs"><a href="index.html">Home</a> / Where the cannabis tax money goes</div><div class="eyebrow">Follow the money · Public records · Checked {checked}</div><h1>Where Ohio’s cannabis<br><em>tax money goes.</em></h1><p>Every adult-use cannabis sale in Ohio carries a 10% state tax. Part of it goes back to the cities, villages and townships that host a dispensary, and they can spend it on anything legal. Here is how much each one has received, what the ones we could trace are doing with it, and how to ask your own.</p>
<div class="stat-row tm-stats"><div class="stat"><strong>{millions(total)}</strong><span>paid to local governments so far</span></div><div class="stat"><strong>{len(totals)}</strong><span>cities, villages and townships paid</span></div><div class="stat"><strong>{millions(oct_total)}</strong><span>paid for October 2026 sales alone</span></div></div></div></section>
<section class="main-content"><div class="wrap guide-body">
<nav class="tm-jump" aria-label="On this page"><a href="#split">How it is split</a><a href="#biggest">Biggest recipients</a><a href="#spending">What they spend it on</a><a href="#all">Every community</a><a href="#ask">Ask your community</a><a href="#sources">Sources</a></nav>

<h2 id="split">How the tax is split</h2>
{split_bar()}
<p>The state paid the first {millions(back)} in January 2026, covering sales from August 2024 through December 2025. Monthly payments started after that. To see what else changed from what voters passed in Issue 2, read <a href="advocacy.html#what-changed">everything SB 56 changed</a>.</p>
<p>Of the {millions(total)} paid so far, cities got {millions(by_type["City"][1])} ({by_type["City"][0]} cities), townships {millions(by_type["Township"][1])} ({by_type["Township"][0]}) and villages {millions(by_type["Village"][1])} ({by_type["Village"][0]}).</p>
{bars(months, 'Paid to all local governments, by month of sales, 2026', f'Each month is paid out by the end of the next. Source: <a href="{esc(wb_2026, quote=True)}">Ohio Department of Taxation, October 2026 distribution workbook</a>.')}

<h2 id="biggest">The biggest recipients</h2>
<p>The money follows the dispensaries, so a few places get most of it. These 15 received {top15_share:.0%} of everything paid so far.</p>
{bars(top, 'Total received, August 2024 through October 2026 sales', f'Sources: Ohio Department of Taxation <a href="{esc(wb_back, quote=True)}">January 2026 back-pay workbook</a> and <a href="{esc(wb_2026, quote=True)}">October 2026 workbook</a>.')}

<h2 id="spending">What they are spending it on</h2>
<p>The law lets each community use the money for “any lawful purpose.” The <a href="{AUDITOR}">Ohio Auditor of State</a> told local governments they can put it in their general fund or in a separate fund. Most put it in the general fund, where it mixes with other money, so no record shows exactly what it buys. Here is what {found} of them have said or done, from their own records where we found them and local news otherwise.</p>
<div class="notice"><strong>Know something we missed?</strong> If your council or trustees voted on this money, <a href="mailto:VeteranHomeGuardians@gmail.com?subject=Cannabis%20tax%20money%3A%20a%20vote%20in%20my%20community">send us the record</a> and we will add it.</div>
{spending_cards(spending, totals_by)}

<h2 id="all">Every community that has been paid</h2>
<p>Type a name to find your community. If it is not here, it has no licensed dispensary yet, so it gets nothing.</p>
{table(totals)}
<p class="result-meta">Download the data: <a href="data/cannabis-tax/host-community-totals.csv">totals for every community (CSV)</a> · <a href="data/cannabis-tax/host-community-payments.csv">every payment by month (CSV)</a> · <a href="data/cannabis-tax/spending.json">spending records with sources (JSON)</a>. Every row links to its state source.</p>

<h2 id="ask">Ask your community where it went</h2>
<p>Ohio’s <a href="{RECORDS_LAW}">public records law</a> lets anyone ask a city, village or township for its records. You don’t have to give your name or say why. Send this to your city’s finance director or auditor, or your township’s fiscal officer. Their contact is on the government’s own website.</p>
<div class="tm-letter"><pre id="tm-request">{esc(REQUEST, quote=False)}</pre></div>
<div class="guide-links"><button type="button" class="button dark" id="tm-copy">Copy the request</button><span id="tm-copy-status" role="status" aria-live="polite"></span></div>
<p>Government offices must answer within a reasonable time. If they refuse, they have to tell you why in writing. When you get an answer, <a href="mailto:VeteranHomeGuardians@gmail.com?subject=Cannabis%20tax%20money%3A%20records%20from%20my%20community">send it to us</a> and we will add it to this page.</p>

<h2 id="sources">Sources and how this was built</h2>
<ul>
<li>Payment amounts: Ohio Department of Taxation, <a href="{ODT_PAGE}">adult-use marijuana distributions</a>: the <a href="{esc(wb_back, quote=True)}">January 2026 back-pay workbook</a> (August 2024 to December 2025 sales) and the <a href="{esc(wb_2026, quote=True)}">October 2026 workbook</a> (January to October 2026 sales). Read {checked}.</li>
<li>How the tax is split: <a href="{LAW}">Ohio Revised Code 3796.40</a>, as in effect March 20, 2026.</li>
<li>How local governments should book it: <a href="{AUDITOR}">Auditor of State Bulletin 2025-003</a>.</li>
<li>Spending: each card above names its own source and date.</li>
<li>Counties are listed by the county where most of a community sits, using U.S. Census 2020 place records. The CSV lists every county a community touches.</li>
</ul>
<p class="result-meta">This page reports public records and news. It does not judge any community’s choices. Totals through October 2026 sales, paid November 30, 2026. Checked {checked}.</p>
</div></section>
<script>(()=>{{const q=document.getElementById("tm-q"),rows=[...document.querySelectorAll(".tm-table tbody tr")],c=document.getElementById("tm-q-count"),none=document.getElementById("tm-none");const f=()=>{{const v=q.value.trim().toLowerCase();let n=0;rows.forEach(r=>{{const s=!v||r.dataset.q.includes(v);r.hidden=!s;if(s)n++}});c.textContent=v?n+" of "+rows.length+" communities":rows.length+" communities";none.hidden=n>0}};q.addEventListener("input",f);f();const b=document.getElementById("tm-copy"),st=document.getElementById("tm-copy-status");b.addEventListener("click",async()=>{{try{{await navigator.clipboard.writeText(document.getElementById("tm-request").textContent);st.textContent="Copied. Paste it into an email."}}catch(e){{st.textContent="Select the text above and copy it."}}}})}})();</script>
'''


CSS = '''.tm-stats{max-width:760px}.tm-jump{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 26px}.tm-jump a{display:inline-flex;align-items:center;min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:999px;background:var(--paper);text-decoration:none;font-weight:700;font-size:.9rem;color:var(--pine)}.tm-jump a:hover,.tm-jump a:focus-visible{border-color:var(--pine)}
.guide-body h2{scroll-margin-top:90px}
.tm-split{margin:14px 0 22px}.tm-split-bar{display:flex;height:54px;border-radius:14px;overflow:hidden;font-weight:850;font-size:1.05rem}.tm-split-bar span{display:flex;align-items:center;justify-content:center}.tm-split-bar .tm-local{background:var(--lime);color:var(--pine)}.tm-split-bar .tm-state{background:var(--pine);color:#fff}
.tm-split figcaption{margin-top:12px;font-size:.95rem;max-width:80ch}.tm-key{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin:0 6px 0 2px;border:1px solid var(--pine)}.tm-key.tm-local{background:var(--lime)}.tm-key.tm-state{background:var(--pine)}
.tm-bars-fig{margin:18px 0 28px;background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:20px}.tm-fig-title{font-weight:800;color:var(--pine);margin-bottom:12px}
.tm-bars{list-style:none;margin:0;padding:0;display:grid;gap:8px}.tm-bars li{display:grid;grid-template-columns:minmax(120px,15rem) 1fr 8.5rem;align-items:center;gap:12px;font-size:.95rem}.tm-bar-track{height:18px;background:#e9efdb;border-radius:999px;overflow:hidden}.tm-bar-fill{display:block;height:100%;background:var(--pine-2);border-radius:999px}.tm-bar-value{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
@media(max-width:650px){.tm-bars li{grid-template-columns:1fr auto}.tm-bar-track{grid-column:1/-1;order:3}}
.tm-group{margin:26px 0}.tm-group h3{font-size:1.35rem;margin:0 0 4px;color:var(--pine)}.tm-count{font-weight:600;color:var(--muted);font-size:1rem}.tm-blurb{color:var(--muted);margin:0 0 12px}
.tm-cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}.tm-card{background:var(--paper);border:1px solid var(--line);border-left:6px solid var(--pine-2);border-radius:14px;padding:16px 18px}.tm-card h4{margin:0 0 2px;font-size:1.1rem}.tm-card p{margin:6px 0;font-size:.93rem}.tm-amt{color:var(--muted);font-weight:700}.tm-src{font-size:.85rem;color:var(--muted)}.tm-src a{color:var(--pine-2)}
.tm-card.tm-fund{border-left-color:#173e34}.tm-card.tm-use{border-left-color:#4f7a1f}.tm-card.tm-proposed{border-left-color:#a85a1f}.tm-card.tm-general{border-left-color:#5c6862}.tm-card.tm-none{border-left-color:#9a3b2e;border-left-style:dashed}
.tm-toolbar{grid-template-columns:1fr auto;align-items:end}.tm-toolbar .result-meta{margin:0 0 12px}
.tm-table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--paper)}.tm-table{margin:0}.tm-table caption{text-align:left;padding:12px;font-size:.9rem;color:var(--muted)}.tm-table th[scope=row]{background:none;color:var(--ink)}.tm-table .num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tm-letter pre{white-space:pre-wrap;font:inherit;background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:18px;margin:12px 0}#tm-copy-status{margin-left:12px;font-weight:700;color:var(--pine-2)}
'''


def main():
    totals, payments, spending = load()
    names = {t['local_government'] for t in totals}
    missing = [e['name'] for e in spending['entries'] if e['name'] not in names]
    assert not missing, f'spending.json names communities with no payment: {missing}'
    head, foot = shell()
    OUT.write_text(head + body(totals, payments, spending) + foot, encoding='utf-8')
    (ROOT / 'assets/tax-money.css').write_text(CSS, encoding='utf-8')
    print(f'Built {NAME}: {len(totals)} communities, {len(spending["entries"])} spending records')


if __name__ == '__main__':
    main()
