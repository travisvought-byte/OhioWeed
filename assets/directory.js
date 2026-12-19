/* Ohio business directory: search, category chips with counts, shareable links (?q= and ?category=)
   and a "show more" button in place of a hard cap. */
(()=>{const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),$=id=>document.getElementById(id),PAGE=40;
const card=r=>'<article class="listing-card"><div class="listing-top"><h2>'+esc(r.name)+'</h2><span class="tag">'+esc(r.category)+'</span></div><p class="coverage"><strong>Coverage:</strong> '+esc(r.coverage||'Not stated')+'</p>'+(r.capabilities?'<p><strong>Services:</strong> '+esc(r.capabilities)+'</p>':'')+'<div class="listing-actions">'+(r.website?'<a href="'+esc(r.website)+'" target="_blank" rel="noopener">Organization website ↗</a>':'')+(r.email?'<a href="mailto:'+esc(r.email)+'">Email</a>':'')+(r.phone?'<a href="tel:'+esc(r.phone.replace(/[^+\d]/g,''))+'">'+esc(r.phone)+'</a>':'')+'</div><div class="listing-foot"><span>Reviewed in source: '+esc(r.reviewed||'date not stated')+'</span><span>'+esc(r.verification||'')+'</span>'+((r.sources||[]).length?'<span>Sources: '+r.sources.map((u,i)=>'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+(i+1)+'<span class="sr-only"> for '+esc(r.name)+'</span></a>').join(' · ')+'</span>':'')+'</div></article>';
const render=async()=>{const rows=await (await fetch('data/ohio-directory.json')).json();const input=$('search'),cat=$('category'),list=$('results'),meta=$('result-count'),chips=$('dir-chips'),more=$('dir-more');
const counts={};rows.forEach(r=>{counts[r.category]=(counts[r.category]||0)+1});const categories=Object.keys(counts).sort();
cat.innerHTML='<option value="">All categories ('+rows.length+')</option>'+categories.map(c=>'<option value="'+esc(c)+'">'+esc(c)+' ('+counts[c]+')</option>').join('');
const params=new URLSearchParams(location.search);input.value=params.get('q')||'';if(counts[params.get('category')])cat.value=params.get('category');
if(chips){chips.innerHTML='<li><button type="button" data-c="" aria-pressed="false">All <span>'+rows.length+'</span></button></li>'+categories.slice().sort((a,b)=>counts[b]-counts[a]).map(c=>'<li><button type="button" data-c="'+esc(c)+'" aria-pressed="false">'+esc(c)+' <span>'+counts[c]+'</span></button></li>').join('');chips.hidden=false;
chips.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;cat.value=b.dataset.c;update()})}
let shown=PAGE,found=[];
const draw=()=>{list.innerHTML=found.length?found.slice(0,shown).map(card).join(''):'<div class="empty-state">No matches. Try a shorter search or choose another category.</div>';
const left=found.length-Math.min(shown,found.length);if(more){more.hidden=left<=0;more.textContent='Show '+Math.min(PAGE,left)+' more ('+left+' left)'}
meta.textContent=(found.length===rows.length?'All '+rows.length+' Ohio organizations':found.length+' of '+rows.length+' organizations')+(cat.value?' in '+cat.value:'')+(input.value.trim()?' matching “'+input.value.trim()+'”':'')+(found.length>shown?' · showing the first '+shown:'')};
const update=()=>{const q=input.value.toLowerCase().trim(),c=cat.value;found=rows.filter(r=>(!c||r.category===c)&&(!q||[r.name,r.category,r.capabilities,r.coverage,r.publishedCoverage,r.website].join(' ').toLowerCase().includes(q)));shown=PAGE;
if(chips)chips.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.c===c)));
const p=new URLSearchParams();if(q)p.set('q',input.value.trim());if(c)p.set('category',c);history.replaceState(null,'',p.toString()?'?'+p:location.pathname);draw()};
if(more)more.addEventListener('click',()=>{const first=shown;shown+=PAGE;draw();const next=list.children[first];if(next){next.setAttribute('tabindex','-1');next.focus()}});
input.addEventListener('input',update);cat.addEventListener('change',update);update()};
render().catch(()=>{$('results').innerHTML='<div class="empty-state">The directory did not load. Try refreshing this page.</div>'})})();
