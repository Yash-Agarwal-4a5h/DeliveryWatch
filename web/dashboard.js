'use strict';
const $ = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const icons = {
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 map:'m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16',
 chat:'M21 14a4 4 0 0 1-4 4H9l-6 4V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4zM8 9h8M8 13h5',
 box:'m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v4',
 layers:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 book:'M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15',
 panel:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2M9 3v18',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M3 10h18M8 3v4m8-4v4',
 pin:'M20 10q0 5-8 12-8-7-8-12a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 down:'m6 9 6 6 6-6',close:'m6 6 12 12M18 6 6 18',right:'M4 12h16m-6-6 6 6-6 6',
 reset:'M3 5v6h6M3 11a9 9 0 1 1 2 7',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0m-13 0 3 3 5-6',
 star:'m12 2 3 6.5 7 1-5 5 1 7-6-3.5-6 3.5 1-7-5-5 7-1z',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6'
};
function icon(key){
 return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[key]}"/></svg>`;
}
all('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const fmt = n => n.toLocaleString('en-US');
const pct = (a,b) => b ? (100*a/b).toFixed(1)+'%' : '—';
const fixed = (n,d=1) => n == null ? '—' : n.toFixed(d);
const day = 86400000;
const stamp = s => Date.parse(s+'T00:00:00Z')/day;
const iso = n => new Date(n*day).toISOString().slice(0,10);
const shortDate = (n,year=false) => new Date(n*day).toLocaleDateString('en-US',{month:'short',day:'numeric',year:year?'numeric':undefined,timeZone:'UTC'});
const labelRange = (a,b) => a===b ? shortDate(a,true) : shortDate(a,iso(a).slice(0,4)!==iso(b).slice(0,4))+' – '+shortDate(b,true);
const blue='#3668ed',green='#13ac8c',orange='#f79b45',purple='#8662ea';
const data=snapshot.orders.map(values=>{
 const r=Object.fromEntries(snapshot.columns.map((k,i)=>[k,values[i]]));
 r.date=stamp(r.delivered);
 return r;
});
const versions=new Map(Object.entries(snapshot.versions||{}));
const runs=snapshot.runs||[], bad=snapshot.rejected;
const first=data.reduce((x,r)=>Math.min(x,r.date),Infinity);
const last=data.reduce((x,r)=>Math.max(x,r.date),-Infinity);
const stateNames=new Map(Object.entries({SP:'São Paulo',RJ:'Rio de Janeiro',MG:'Minas Gerais',PR:'Paraná',RS:'Rio Grande do Sul',BA:'Bahia',SC:'Santa Catarina',PE:'Pernambuco'}));
const regionName = code => snapshot.demo ? stateNames.get(code)||code : code;
const unique = key => [...new Set(data.map(r=>r[key]))].sort();
for(const code of unique('region')) $('region').add(new Option(regionName(code),code));
for(const topic of unique('topic')) $('topic').add(new Option(topic,topic));
$('dataset').textContent=snapshot.demo?'Synthetic demo':'Offline snapshot';
$('coverage').textContent=fmt(data.length)+' orders · '+fmt(unique('region').length)+' regions';
const pages={
 overview:'Delivery overview',regions:'Regional performance',reviews:'Review insights',
 orders:'Order explorer',pipeline:'Data pipeline'
};
let page='overview', start=first, end=last, grain='Day', target=90;
let current=[], previous=[], matches=[], offset=0, comparison=false;
const low=r=>r.days>0&&r.score<=2;
const mentions=r=>low(r)&&r.review&&['Delay','Both'].includes(r.topic);
const predicates=new Map([
 ['',()=>true],['late',r=>r.days>0],['early',r=>r.days<0],['due',r=>r.days===0],
 ['ontime',r=>r.days<=0],['low',low],['mentions',mentions],['severe',r=>r.days>=7],
 ['revised',r=>versions.has(r.order_id)]
]);

function metrics(rows){
 const n=rows.length;
 let early=0, late=0, days=0, stars=0;
 for(const r of rows){
  early+=r.days<0;
  late+=r.days>0;
  days+=Math.max(0,r.days);
  stars+=r.score;
 }
 return {n,early,late,due:n-early-late,rate:n?100*(n-late)/n:null,
         delay:late?days/late:null,rating:n?stars/n:null};
}
function group(rows,key){
 const groups=new Map();
 for(const r of rows){
  const k=key(r);
  if(!groups.has(k))groups.set(k,[]);
  groups.get(k).push(r);
 }
 return groups;
}
function table(headers,body){
 return `<div class="scroll"><table><thead><tr>${headers.map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${body.map(cells=>'<tr>'+cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
}
function card(title,body,action=''){
 return `<section class="card"><div class="between"><h2>${title}</h2>${action}</div>${body}</section>`;
}
const link=(text,attrs)=>`<button class="link" ${attrs}>${text}${icon('right')}</button>`;
const track=(width,color)=>`<div class="track"><i style="width:${width}%;--c:${color}"></i></div>`;
function bar(label,n,total,color){
 return `<div class="line"><span>${label}</span>${track(total?100*n/total:0,color)}<b>${fmt(n)}</b><small>${pct(n,total)}</small></div>`;
}
function path(points){
 return points.map(([x,y],i)=>{
  if(!i)return `M${x} ${y}`;
  const [px,py]=points[i-1],third=(x-px)/3;
  const left=points[i-2]||points[i-1], right=points[i+1]||points[i];
  const a=Math.sign(py-left[1])===Math.sign(y-py)?(y-left[1])/6:0;
  const b=Math.sign(right[1]-y)===Math.sign(y-py)?(right[1]-py)/6:0;
  return `C${px+third} ${py+a} ${x-third} ${y-b} ${x} ${y}`;
 }).join(' ');
}
function shade(id,color,opacity){
 return `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${color}" stop-opacity="${opacity}"/><stop offset="1" stop-color="${color}" stop-opacity=".015"/></linearGradient></defs>`;
}
function spark(values,color,id){
 const nums=values.filter(v=>v!=null);
 if(nums.length<2)return '';
 const min=Math.min(...nums),range=Math.max(...nums)-min;
 const d=path(nums.map((v,i)=>[100*i/(nums.length-1),range?32-28*(v-min)/range:18]));
 return `<svg class="spark" aria-hidden="true" viewBox="0 0 100 40" preserveAspectRatio="none">${shade(id,color,.2)}<path d="${d}V40H0Z" fill="url(#${id})"/><path d="${d}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
function metric(title,key,color,value,caption,chart=''){
 return `<div class="card kpi"><div class="key"><span class="tile" style="--c:${color}">${icon(key)}</span>${title}</div><div class="number">${value}</div>${chart}<div class="note">${caption}</div></div>`;
}
function kpis(now){
 const before=metrics(previous);
 const chunks=group(current,r=>Math.floor((r.date-start)*14/(end-start+1)));
 const series=[...chunks.keys()].sort((a,b)=>a-b).map(k=>metrics(chunks.get(k)));
 function change(k,unit,normal){
  if(!comparison||now[k]==null||before[k]==null)return normal;
  const diff=k==='n'?100*(now.n/before.n-1):now[k]-before[k];
  const rounded=Number(diff.toFixed(k==='rating'?2:1));
  const good=k==='delay'?rounded<0:rounded>0;
  return `<span class="delta ${rounded?(good?'up':'down'):''}">${rounded>0?'↑ ':rounded<0?'↓ ':''}${Math.abs(rounded)}${unit}</span> vs prior period`;
 }
 return '<div class="kpis">'+[
  ['Total orders','box',blue,'n',fmt(now.n),'%',fmt(now.late)+' late orders'],
  ['On-time rate','check',green,'rate',fixed(now.rate)+'%',' pp',fmt(now.n-now.late)+' on time or early'],
  ['Avg. delay','clock',orange,'delay',fixed(now.delay)+'<small>days</small>','d','Late orders only'],
  ['Avg. rating','star',purple,'rating',fixed(now.rating,2)+'<small>/ 5</small>','',fmt(current.filter(r=>r.score<=2).length)+' low ratings']
 ].map(([label,ic,color,k,value,unit,normal])=>metric(label,ic,color,value,change(k,unit,normal),spark(series.map(x=>x[k]),color,k))).join('')+'</div>';
}

function volume(){
 const span=end-start+1;
 const choices=[['Day',1],['Week',7],['30 days',30]].filter(([,n])=>span/n<=180);
 if(!choices.length)choices.push(['Grouped',Math.ceil(span/100)]);
 if(!choices.some(([k])=>k===grain))grain=choices[0][0];
 const tabs=choices.map(([k])=>`<button data-grain="${k}" aria-pressed="${grain===k}">${k}</button>`).join('');
 const legend=`<div class="legend"><span><i class="dot" style="--c:${blue}"></i>Selected period</span>${comparison?'<span><i class="dash"></i>Prior period</span>':''}</div>`;
 return card('Order volume',legend+`<svg id="chart" class="plot" role="group" aria-label="Orders by delivery date. Focus a point for counts." data-step="${choices.find(([k])=>k===grain)[1]}"></svg>`,
  `<div class="segments">${tabs}</div>`);
}
function plot(){
 const svg=$('chart');
 if(!svg)return;
 const step=Number(svg.dataset.step),span=end-start+1,n=Math.ceil(span/step);
 const buckets=(rows,base)=>{
  const counts=Array(n).fill(0);
  for(const r of rows)counts[Math.floor((r.date-base)/step)]++;
  return counts;
 };
 const a=buckets(current,start), b=buckets(previous,start-span);
 const max=Math.max(...a,...b),power=10**Math.floor(Math.log10(max/4));
 const tick=Math.max(1,[1,1.5,2,2.5,3,4,5,6,8,10].map(v=>v*power).find(v=>v*4>=max)||Math.ceil(max/4));
 const w=svg.clientWidth,h=svg.clientHeight,bottom=h-29,left=40,right=w-21;
 const x=i=>n===1?(right+left)/2:left+(right-left)*i/(n-1);
 const y=v=>bottom-(bottom-10)*v/(4*tick);
 const line=counts=>path(counts.map((v,i)=>[x(i),y(v)]));
 let html=shade('area',blue,.23);
 for(let i=0;i<=4;i++){
  const v=i*tick,py=y(v);
  html+=`<path d="M${left} ${py}H${right}" stroke="#e2e8f2" stroke-dasharray="4 4"/><text x="${left-10}" y="${py+4}" text-anchor="end">${v>=1000?Number((v/1000).toFixed(1))+'k':v}</text>`;
 }
 const labels=Math.min(n,Math.max(2,Math.floor((right-left)/70)+1));
 for(let j=0;j<labels;j++){
  const i=labels===1?0:Math.round(j*(n-1)/(labels-1));
  html+=`<text x="${x(i)}" y="${h-3}" text-anchor="middle">${shortDate(start+i*step)}</text>`;
 }
 if(n>1)html+=`<path d="${line(a)}V${bottom}H${left}Z" fill="url(#area)"/>`;
 if(comparison)html+=`<path d="${line(b)}" fill="none" stroke="#97a8c9" stroke-width="2" stroke-dasharray="5 5" stroke-linecap="round"/>`;
 html+=`<path d="${line(a)}" fill="none" stroke="${blue}" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round"/>`;
 for(let i=0;i<n;i++){
  const lo=start+i*step,hi=Math.min(end,lo+step-1);
  const info=labelRange(lo,hi)+'  ·  '+fmt(a[i])+' orders'+(comparison?'\n'+labelRange(lo-span,hi-span)+'  ·  '+fmt(b[i])+' orders':'');
  const l=i?(x(i-1)+x(i))/2:left-6,r=i<n-1?(x(i)+x(i+1))/2:right+6;
  if(n<10||i===n-1)html+=`<circle cx="${x(i)}" cy="${y(a[i])}" r="4.5" stroke="white" stroke-width="2" fill="${blue}"/>`;
  html+=`<rect class="hit" tabindex="0" role="img" aria-label="${info}" x="${l}" width="${r-l}" y="0" height="${bottom+3}"/>`;
 }
 svg.innerHTML=html;
 for(const el of svg.querySelectorAll('.hit')){
  el.onpointermove=el.onfocus=event=>{
   const rect=el.getBoundingClientRect(),tip=$('tip');
   tip.textContent=el.getAttribute('aria-label');tip.hidden=false;
   tip.style.left=Math.max(4,Math.min(innerWidth-tip.offsetWidth-5,(event.clientX||rect.x)+12))+'px';
   tip.style.top=Math.max(4,(event.clientY||rect.top)-tip.offsetHeight-12)+'px';
  };
  el.onpointerleave=el.onblur=()=>{$('tip').hidden=true};
 }
}
const observer=new ResizeObserver(plot);
function timing(m){
 let offset=0,legend='',circles='';
 for(const [label,k,color] of [['On due date','due',blue],['Early','early',green],['Late','late',orange]]){
  const n=m[k],portion=100*n/m.n,gap=portion===100?0:Math.min(.65,portion*.12);
  if(n)circles+=`<circle cx="60" cy="60" r="51" stroke="${color}" pathLength="100" stroke-dasharray="${portion-gap} 100" stroke-dashoffset="${-offset}"/>`;
  offset+=portion;
  legend+=`<button class="mix" data-orders="${k}"><span><i class="dot" style="--c:${color}"></i>${label}</span><b>${fmt(n)}</b><span>${pct(n,m.n)}</span></button>`;
 }
 return card('Delivery timing',`<div class="ring"><svg viewBox="0 0 120 120" fill="none" stroke-width="13" aria-hidden="true">${circles}</svg><div class="center"><b>${fixed(m.rate)}%</b>On time or early</div></div>`+legend);
}
function ratings(){
 const avg=metrics(current).rating;
 let html=`<div class="score">${fixed(avg,2)} <small>out of 5 · ${fmt(current.length)} ratings</small></div>`;
 for(let i=5;i>=1;i--)html+=bar(i+' <span class="star">★</span>',current.filter(r=>r.score===i).length,current.length,'#f6b449');
 return card('Customer ratings',html,link('Reviews','data-go="reviews"'));
}
function regional(compact){
 const regions=[...group(current,r=>r.region)].map(([code,rows])=>({code,...metrics(rows)}));
 regions.sort((a,b)=>b.n-a.n||a.code.localeCompare(b.code));
 const labels=['Region','Orders','On-time rate','Late'];
 if(!compact)labels.push('Avg. delay','Rating','Target');
 const rows=regions.slice(0,compact?5:regions.length).map(r=>{
  const row=[`<button class="link" data-region="${esc(r.code)}">${esc(regionName(r.code))}</button>`,fmt(r.n),
   `<div class="line">${track(r.rate,blue)}${fixed(r.rate)}%</div>`,fmt(r.late)];
  if(!compact)row.push(r.delay==null?'—':fixed(r.delay)+' d',fixed(r.rating,2),
   r.rate>=target?'<span class="badge up">Met</span>':'<span class="badge down">Below</span>');
  return row;
 });
 const actions=compact?link('View all','data-go="regions"'):`<label>On-time target <select id="target">${[80,85,90,95,98,100].map(t=>`<option value="${t}" ${t===target?'selected':''}>${t}%</option>`).join('')}</select></label>`;
 return card(compact?'Top regions by volume':'Region scorecard',table(labels,rows),actions);
}
function regionPage(m){
 const delays=current.filter(r=>r.days>0).map(r=>r.days).sort((a,b)=>a-b);
 const p90=delays.length?delays[Math.ceil(delays.length*.9)-1]+' days':'—';
 const buckets=[['1 day',1,1],['2–3 days',2,3],['4–6 days',4,6],['7+ days',7,Infinity]];
 const distribution=buckets.map(([label,lo,hi])=>bar(label,delays.filter(d=>d>=lo&&d<=hi).length,m.late,orange)).join('');
 const needed=Math.max(0,Math.ceil(target*m.n/100)-(m.n-m.late));
 const weekdays=Array.from({length:7},()=>[]);
 for(const r of current)weekdays[((r.date+3)%7+7)%7].push(r);
 const daily=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map((day,i)=>{
  const d=metrics(weekdays[i]);
  return bar(day,d.late,d.n,blue);
 }).join('');
 return regional(false)+`<div class="card cta"><div><h2>${needed?fmt(needed)+' more on-time orders needed':'Target met'} at ${target}%</h2><p>Across ${fmt(m.n)} orders at the same volume. Select a region above to inspect its orders.</p></div>${link('See late orders','data-orders="late"')}</div>`+
  '<div class="pair">'+card('Delay severity',`<p>90th percentile among late orders · ${p90}</p>`+distribution,link('7+ days','data-orders="severe"'))+
  card('Late deliveries by weekday','<p>Late count and rate by actual delivery day</p>'+daily)+'</div>';
}
function reviewsPage(m){
 const lateLow=current.filter(low),written=lateLow.filter(r=>r.review),hits=written.filter(mentions);
 const count=current.filter(r=>r.review).length;
 const topics=['Delay','Damage','Both','Other','Unclassified'].map(t=>bar(t,written.filter(r=>r.topic===t).length,written.length,purple)).join('');
 const cohorts=[['Early',r=>r.days<0],['On due date',r=>r.days===0],['1–3 days late',r=>r.days>0&&r.days<=3],['4+ days late',r=>r.days>3]].map(([label,test])=>{
  const rows=current.filter(test), lowCount=rows.filter(r=>r.score<=2).length;
  return [label,fmt(rows.length),fixed(metrics(rows).rating,2),fmt(lowCount),pct(lowCount,rows.length)];
 });
 return '<div class="kpis">'+metric('Written reviews','chat',blue,fmt(count),pct(count,m.n)+' of deliveries')+
 metric('Late · 1–2 stars','clock',orange,fmt(lateLow.length),fmt(lateLow.length-written.length)+' without text')+
 metric('Delay mentions','layers',purple,pct(hits.length,written.length),fmt(hits.length)+' of '+fmt(written.length)+' written low-rated late reviews')+
 metric('Avg. rating','star',green,fixed(m.rating,2),'Across all selected orders')+'</div>'+
 '<div class="pair">'+card('Low-rated late reviews','<p>Written reviews only · Delay mentions include “Both”.</p>'+topics,link('See mentions','data-orders="mentions"'))+ratings()+'</div>'+
 card('Ratings by delivery timing',table(['Timing','Orders','Avg. rating','1–2 stars','Low rating rate'],cohorts),link('Late with 1–2 stars','data-orders="low"'))+
 '<p>Topics use English and Portuguese keywords. A match cannot establish the cause of a rating.</p>';
}

function pipelinePage(){
 const lastRun=runs[0];
 const problems=bad.length?table(['Source line','Reason'],bad.slice(0,100).map(([line,error])=>[line,esc(error)])):'<p>No rejected rows in this import.</p>';
 const errors=card('Rejected rows · '+fmt(bad.length),'<p>'+esc(snapshot.name)+(bad.length>100?' · Showing the first 100':'')+'</p>'+problems,bad.length?link('Download all','id="rejects"'):'');
 if(!lastRun)return errors;
 const r=lastRun;
 const flow=[['New orders',r.inserted,blue],['Corrections',r.corrected,green],['Older revisions',r.historical,purple],['Duplicates',r.duplicates,'#8291ac'],['Rejected',r.rejected,orange]];
 const history=table(['Run','Source','Loaded (UTC)','Rows','New','Corrected','Older','Duplicates','Rejected','Current orders'],
  runs.map(b=>['#'+b.run_id,esc(b.source),esc(b.loaded_utc.slice(0,19).replace('T',' ')),...[b.input_rows,b.inserted,b.corrected,b.historical,b.duplicates,b.rejected,b.current_orders].map(fmt)]));
 return '<div class="kpis">'+metric('Input rows','layers',blue,fmt(r.input_rows),'Latest import')+
 metric('Valid rows','check',green,pct(r.input_rows-r.rejected,r.input_rows),'Includes identical repeats')+
 metric('Stored revisions','book',purple,fmt(snapshot.revisions),'All accepted versions')+
 metric('Current orders','box',blue,fmt(data.length),'One per order ID')+'</div>'+
 '<div class="pair">'+card('Latest import','<p>'+esc(snapshot.name)+'</p>'+flow.map(([label,n,color])=>bar(label,n,r.input_rows,color)).join(''))+
 card('Snapshot quality',table(['Check','Count'],[
  ['Orders with corrections or backfills',fmt(versions.size)],['Unique regions',fmt(unique('region').length)],
  ['Missing review text',fmt(data.filter(r=>!r.review).length)],['Latest import conflicts',fmt(bad.filter(([,s])=>s.startsWith('Conflicting')).length)]
 ]),link('Revisions','id="revisions"'))+'</div>'+
 card('Import history',history,link('Export runs','id="exportRuns"'))+errors;
}
function showDetail(title,content){
 $('detailTitle').textContent=title;
 $('detailBody').innerHTML=content;
 $('detail').showModal();
}
function inspect(r){
 const history=versions.get(r.order_id);
 const fields=[['Region',regionName(r.region)],['Delivery',r.due+' due · '+r.delivered+' delivered'],['Rating',r.score+' / 5'],['Topic',r.topic],['Current revision',r.revision]];
 showDetail('Order '+r.order_id,'<dl>'+fields.map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')+'</dl>'+
  `<blockquote>${esc(r.review||'No review text')}</blockquote>`+
  (history?'<h2>Revision history</h2><p>Highest revision first. Source lines refer to the original CSV.</p>'+
  table(['Rev','Region','Due','Delivered','Stars','Run','Line'],history.map(row=>row.map(v=>esc(v??'—')))):''));
}
function renderOrders(){
 const q=$('search').value.trim().toLowerCase(),test=predicates.get($('filter').value),topic=$('topic').value;
 matches=current.filter(r=>test(r)&&(!topic||topic===r.topic)&&(!q||(r.order_id+' '+r.review).toLowerCase().includes(q)));
 const sort=$('sort').value;
 if(sort==='date')matches.sort((a,b)=>b.date-a.date);
 if(sort==='days')matches.sort((a,b)=>b.days-a.days);
 if(sort==='score')matches.sort((a,b)=>a.score-b.score);
 offset=0;renderPage();
}
function renderPage(){
 $('orders').innerHTML=matches.slice(offset,offset+20).map((r,i)=>{
  const timing=r.days>0?r.days+'d late':r.days<0?-r.days+'d early':'On time';
  return `<tr><td><button class="link" data-index="${offset+i}">${esc(r.order_id)}</button></td><td>${esc(r.region)}</td><td>${r.due}</td><td>${r.delivered}</td><td><span class="badge ${r.days>0?'down':'up'}">${timing}</span></td><td>${r.score} / 5</td><td>${esc(r.topic)}</td><td>${esc(r.review||'—')}</td></tr>`;
 }).join('');
 $('count').textContent=matches.length?fmt(offset+1)+'–'+fmt(Math.min(offset+20,matches.length))+' of '+fmt(matches.length)+' orders':'No matching orders';
 $('prev').disabled=!offset;
 $('next').disabled=offset+20>=matches.length;
 $('export').disabled=!matches.length;
}
function csvCell(value){
 const unsafe=typeof value==='string'&&/^\s*[=+@-]/.test(value);
 return '"'+(unsafe?"'":"")+String(value).replaceAll('"','""')+'"';
}
function download(name,columns,rows){
 const lines=rows.map(row=>row.map(csvCell).join(','));
 const file=new Blob(['\uFEFF',columns.join(','),'\r\n',lines.join('\r\n')],{type:'text/csv;charset=utf-8'});
 const link=document.createElement('a');
 link.href=URL.createObjectURL(file);
 link.download='deliverywatch-'+name+'.csv';
 link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
function exportRuns(){
 download('imports',Object.keys(runs[0]),runs.map(r=>Object.values(r)));
}
$('export').onclick=()=>{
 if(page==='pipeline')return runs.length?exportRuns():download('rejected',['line','reason'],bad);
 const selected=page==='orders'?matches:current;
 download('selection',snapshot.columns,selected.map(r=>snapshot.columns.map(k=>r[k])));
};
function update(){
 observer.disconnect();
 $('tip').hidden=true;
 const region=$('region').value,span=end-start+1;
 const scoped=region?data.filter(r=>r.region===region):data;
 current=scoped.filter(r=>r.date>=start&&r.date<=end);
 previous=scoped.filter(r=>r.date>=start-span&&r.date<start);
 comparison=start-span>=first&&end<=last&&previous.length>0;
 $('title').textContent=pages[page];
 for(const btn of all('[data-page]')){
  if(btn.dataset.page===page){
   btn.setAttribute('aria-current','page');
   $('where').textContent=btn.textContent;
  }else btn.removeAttribute('aria-current');
 }
 const sub={
  overview:comparison?'Compared with '+labelRange(start-span,start-1):'Delivery performance and customer satisfaction',
  regions:'Compare delivery reliability and the severity of delays.',
  reviews:'How delivery timing relates to customer feedback',
  pipeline:'All regions and dates · Up to 50 recent committed imports',
  orders:'Select an order ID for its review and revision details.'
 };
 $('subtitle').textContent=sub[page];
 $('period').textContent=data.length?labelRange(start,end):'No dates';
 $('filters').hidden=page==='pipeline'||!data.length;
 $('reset').hidden=page==='pipeline';
 $('empty').hidden=!!current.length||page==='pipeline';
 $('explorer').hidden=page!=='orders'||!current.length;
 $('export').disabled=page==='pipeline'?!runs.length&&!bad.length:!current.length;
 $('view').innerHTML='';
 if(page==='pipeline'){
  $('view').innerHTML=pipelinePage();
  if($('rejects'))$('rejects').onclick=()=>download('rejected',['line','reason'],bad);
  if($('exportRuns'))$('exportRuns').onclick=exportRuns;
  if($('revisions'))$('revisions').onclick=()=>{reset();drill('revised')};
  return;
 }
 if(!current.length)return;
 const m=metrics(current);
 if(page==='orders')return renderOrders();
 if(page==='overview'){
  $('view').innerHTML=kpis(m)+'<div class="split">'+volume()+timing(m)+'</div><div class="split">'+regional(true)+ratings()+'</div>';
  observer.observe($('chart'));
 }else if(page==='regions'){
  $('view').innerHTML=regionPage(m);
  $('target').onchange=()=>{target=Number($('target').value);update();$('target').focus()};
 }else $('view').innerHTML=reviewsPage(m);
}
function closeNav(){
 document.body.classList.remove('open');
 $('shade').hidden=true;
}
function navigate(key){
 closeNav();page=key;update();
 window.scrollTo(0,0);$('title').focus({preventScroll:true});
}
function clearTable(){
 $('filter').value='';$('search').value='';$('topic').value='';$('sort').value='date';
}
function drill(filter){
 clearTable();$('filter').value=filter;navigate('orders');
}
function reset(){
 start=first;end=last;grain=last-first>90?'Week':'Day';
 $('region').value='';clearTable();update();
}
document.addEventListener('click',event=>{
 const el=event.target.closest('button');
 if(!el)return;
 const d=el.dataset;
 if(d.page||d.go)navigate(d.page||d.go);
 if(d.grain){grain=d.grain;update();all('[data-grain]').find(b=>b.dataset.grain===grain).focus()}
 if(d.region){$('region').value=d.region;drill('')}
 if('orders' in d)drill(d.orders);
 if('index' in d)inspect(matches[Number(d.index)]);
 if('close' in d)el.closest('dialog').close();
 if('days' in d){
  const n=Number(d.days);
  $('from').value=iso(n?Math.max(first,last-n+1):first);
  $('through').value=iso(last);$('warning').textContent='';
 }
});
$('toggle').onclick=()=>{
 if(innerWidth>1000)document.body.classList.toggle('collapsed');
 else{document.body.classList.add('open');$('shade').hidden=false;$('closeNav').focus()}
};
$('closeNav').onclick=$('shade').onclick=closeNav;
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeNav();$('tip').hidden=true}});
$('reset').onclick=$('showAll').onclick=reset;
$('region').onchange=update;
$('dates').onclick=()=>{
 $('from').value=iso(start);$('through').value=iso(end);
 $('warning').textContent='';
 $('available').textContent='Available · '+labelRange(first,last);
 for(const el of [$('from'),$('through')]){el.min=iso(first);el.max=iso(last)}
 $('calendar').showModal();
};
$('range').onsubmit=e=>{
 e.preventDefault();
 const a=stamp($('from').value),b=stamp($('through').value);
 if(a>b){$('warning').textContent='Choose an end date on or after the start date.';return}
 start=a;end=b;grain=b-a>90?'Week':'Day';$('calendar').close();update();
};
$('prev').onclick=()=>{offset-=20;renderPage()};
$('next').onclick=()=>{offset+=20;renderPage()};
for(const id of ['filter','topic','sort'])$(id).onchange=renderOrders;
$('search').oninput=renderOrders;
$('guide').onclick=()=>showDetail('Metric guide',`
 <p><b>Scope.</b> Delivery dates are inclusive. The highest valid revision per order wins. Presets end on the last delivery date in the dataset.</p>
 <p><b>Comparison.</b> Changes use the preceding equal-length period in the same region when it falls inside the snapshot and contains orders. Rates change in percentage points (pp). Volume changes are relative. Trend lines summarize up to 14 intervals with data.</p>
 <p><b>On time.</b> Delivered on or before the due date. Average delay counts late orders only. Ratings range from 1 to 5.</p>
 <p><b>Reviews.</b> Delay mentions count Delay and Both among written reviews of late deliveries rated 1 or 2.</p>
 <p><b>Export CSV.</b> Exports selected orders across every page. The pipeline view exports the displayed import history. Files include customer text. Handle privately.</p>`);
if(snapshot.demo&&data.length)start=Math.max(first,last-29);
else if(last-first>90)grain='Week';
if(!data.length)page='pipeline';
update();
