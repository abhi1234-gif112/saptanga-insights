(function(){
var i=document.getElementById('gs'),o=document.getElementById('gr'),D,w;if(!i)return;
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function plain(t){return t.toLowerCase().replace(/[.,'()]/g,' ').replace(/\s+/g,' ').trim()}
function variants(q,G){var v=[q];G.forEach(function(g){g.forEach(function(a){a=a.toLowerCase();var hit=q.indexOf(a)>=0?a:q.length>3&&a.indexOf(q)===0?q:'';if(hit)g.forEach(function(b){b=b.toLowerCase();if(b!==a)v.push(q.replace(hit,b))})})});return v}
function load(){if(w)return;w=1;fetch(i.getAttribute('data-src')).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){D=j;D.rows.forEach(function(r){r.n=plain(r[0]);r.t=plain(r[0]+' '+r[3])});go()}).catch(function(){w=0;o.innerHTML='<p class="sm">The search list could not be loaded. Please try again.</p>'})}
function go(){var q=plain(i.value);if(q.length<2){o.innerHTML='';return}if(!D){o.innerHTML='<p class="sm">Loading…</p>';load();return}
var V=variants(q,D.alt).map(function(x){return{q:x,w:x.split(' ')}}),L=[];
D.rows.forEach(function(r,k){var s=0;V.forEach(function(v){var z=r.n===v.q?4:r.n.indexOf(v.q)===0?3:r.n.indexOf(v.q)>0?2:v.w.every(function(x){return r.t.indexOf(x)>=0})?1:0;if(z>s)s=z});if(s)L.push([s,k,r])});
L.sort(function(a,b){return b[0]-a[0]||a[1]-b[1]});
o.innerHTML=L.length?'<ul class="links">'+L.slice(0,12).map(function(x){var r=x[2];return'<li><a href="/insights/directory/'+esc(r[2])+'">'+esc(r[0])+'<small>'+esc(D.kinds[r[1]])+(r[3]?' · '+esc(r[3]):'')+'</small></a></li>'}).join('')+'</ul>'+(L.length>12?'<p class="sm">'+L.length.toLocaleString('en-IN')+' results. Type more letters to narrow the list.</p>':''):'<p class="sm">Nothing found. Try another spelling, or a nearby town.</p>'}
i.addEventListener('focus',load);i.addEventListener('input',go);if(i.value)go()
})();
