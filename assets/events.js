/* Ohio events list: upcoming only (anything whose last day has passed in Ohio is hidden),
   grouped by month, with a search box, days-to-go and add-to-calendar on every event. */
(()=>{
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const box=document.getElementById('events');
const ohioDay=t=>new Date(t).toLocaleDateString('en-CA',{timeZone:'America/New_York'});
const today=ohioDay(Date.now());
const noon=s=>new Date(s+'T12:00:00');
const long=s=>noon(s).toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'});
const daysTo=s=>Math.round((Date.parse(s+'T12:00:00Z')-Date.parse(today+'T12:00:00Z'))/864e5);
const when=e=>{const d=daysTo(e.start),last=e.end||e.start;if(d<=0&&last>=today)return d===0&&last===e.start?'Today':'Happening now';if(d===1)return 'Tomorrow';if(d<=60)return 'In '+d+' days';return 'In about '+Math.round(d/30.4)+' months'};
const next=s=>{const d=noon(s);d.setDate(d.getDate()+1);return d.toLocaleDateString('en-CA').replace(/-/g,'')};
const gcal=e=>'https://calendar.google.com/calendar/render?action=TEMPLATE&text='+encodeURIComponent(e.name)+'&dates='+e.start.replace(/-/g,'')+'/'+next(e.end||e.start)+(e.url?'&details='+encodeURIComponent('Organizer page: '+e.url):'');
const icsFor=e=>{const f=s=>s.replace(/[\\,;]/g,m=>'\\'+m).replace(/\n/g,'\\n');return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//OhioWeed//Events//EN','BEGIN:VEVENT','UID:'+e.start+'-'+e.name.replace(/[^A-Za-z0-9]+/g,'-').toLowerCase()+'@ohioweed.org','DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').slice(0,15)+'Z','DTSTART;VALUE=DATE:'+e.start.replace(/-/g,''),'DTEND;VALUE=DATE:'+next(e.end||e.start),'SUMMARY:'+f(e.name),(e.details||e.url)?'DESCRIPTION:'+f((e.details||'')+(e.url?(e.details?' ':'')+'Organizer page: '+e.url:'')):'',e.url?'URL:'+e.url:'','END:VEVENT','END:VCALENDAR'].filter(Boolean).join('\r\n')+'\r\n'};
let rows=[];
function card(e,i){const d=noon(e.start),span=long(e.start)+(e.end&&e.end!==e.start?' to '+long(e.end):'');
return '<article class="event-card"><div class="date-tile" aria-hidden="true"><small>'+d.toLocaleString('en-US',{month:'short'})+'</small><strong>'+d.getDate()+'</strong></div><div>'
+'<p class="ev-when"><span>'+when(e)+'</span></p><h3>'+esc(e.name)+'</h3><p class="ev-date"><time datetime="'+e.start+'">'+esc(span)+'</time></p>'
+'<p>'+(e.details?esc(e.details):'Event details and registration are maintained by the organizer.')+'</p>'
+'<p class="ev-actions">'+(e.url?'<a class="text-link" href="'+esc(e.url)+'" target="_blank" rel="noopener">Organizer page ↗</a>':'')
+'<button type="button" class="ev-cal" data-i="'+i+'">Add to calendar<span class="sr-only">: '+esc(e.name)+'</span></button>'
+'<a class="ev-g" href="'+esc(gcal(e))+'" target="_blank" rel="noopener">Google Calendar<span class="sr-only">: '+esc(e.name)+'</span></a></p></div></article>'}
function render(){const q=(document.getElementById('ev-q')?.value||'').trim().toLowerCase();
const shown=rows.map((e,i)=>[e,i]).filter(([e])=>!q||(e.name+' '+(e.details||'')).toLowerCase().includes(q));
let html='',month='';shown.forEach(([e,i])=>{const m=noon(e.start).toLocaleString('en-US',{month:'long',year:'numeric'});if(m!==month){month=m;html+='<h2 class="ev-month">'+m+'</h2>'}html+=card(e,i)});
box.innerHTML=html||(q?'<div class="empty-state">No upcoming event matches “'+esc(q)+'”. Try a city or a word like clinic or expo.</div>':'<div class="empty-state">No upcoming Ohio events are listed right now. Suggest one using the link above.</div>');
const c=document.getElementById('ev-count');if(c)c.textContent=shown.length+' upcoming Ohio event'+(shown.length===1?'':'s')+(q?' matching “'+q+'”':'')+'.'}
box.addEventListener('click',ev=>{const b=ev.target.closest('.ev-cal');if(!b)return;const e=rows[+b.dataset.i];const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([icsFor(e)],{type:'text/calendar'}));a.download=e.name.replace(/[^A-Za-z0-9]+/g,'-').replace(/^-|-$/g,'').toLowerCase().slice(0,60)+'.ics';document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000)});
fetch('data/ohio-events.json').then(r=>r.json()).then(all=>{rows=all.filter(e=>e.start&&(e.end||e.start)>=today).sort((a,b)=>a.start.localeCompare(b.start));
const tools=document.getElementById('ev-tools');if(tools&&rows.length>3){tools.hidden=false;document.getElementById('ev-q').addEventListener('input',render)}render()})
.catch(()=>{box.innerHTML='<div class="empty-state">Events did not load. Try refreshing this page.</div>'});
})();
