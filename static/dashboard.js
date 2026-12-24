
// D = history/model-score summary from /api/summary; the live model answers come from /api/predict, /api/curve, /api/rank
let D;
const jget=url=>fetch(url).then(r=>r.json().then(j=>{if(!r.ok)throw new Error(j.error||('Server error '+r.status));return j}));
const MN=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const $=id=>document.getElementById(id),css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
let S='Assam',M=7,lag=0,tab='predict',ch={};
const mk=(id,cfg)=>{if(ch[id])ch[id].destroy();cfg.options=Object.assign({responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}}},cfg.options||{});ch[id]=new Chart($(id),cfg)};
const COL={'Low':'#3aa66b','Moderate':'#d99a1f','High':'#e8803a','Very high':'#d1495b'};
let reqId=0,timer;
const predictSoon=()=>{clearTimeout(timer);timer=setTimeout(predict,80)};
const sum=a=>a.reduce((x,y)=>x+y,0),pc=x=>Math.round(x*100);
function setBase(){Chart.defaults.color=css('--mut');Chart.defaults.borderColor=css('--grid')}
async function predict(){setBase();const id=++reqId,pct=+$('rs').value,acc=css('--acc'),or=css('--acc2');
 const q='state='+encodeURIComponent(S)+'&month='+M+'&rain='+pct+'&lag1='+lag;
 try{
  const [pr,cu,rk]=await Promise.all([jget('/api/predict?'+q),jget('/api/curve?'+q),jget('/api/rank?'+q)]);
  if(id!==reqId)return;                                   // a newer request already started, ignore this old answer
  const p=pr.probability,col=COL[pr.label];
  $('rv').textContent=pct+'%';$('pp').textContent=pc(p)+'%';$('pp').style.color=col;$('pl').textContent=pr.label;$('pl').style.background=col;$('mk').style.left=(p*100)+'%';
  $('mm').textContent='Normal rain for '+S+' in '+MN[M-1]+' is about '+pr.normal_rain_mm+' mm, so '+pct+'% ≈ '+pr.rain_mm+' mm.';
  $('sent').innerHTML='In <b>'+S+'</b> in <b>'+MN[M-1]+'</b>, with rain at <b>'+pct+'%</b> of normal and '+(lag?'a flood':'no flood')+' reported last month, the model estimates a <b>'+pc(p)+'%</b> chance that at least one flood is reported. Across past years, the usual chance for this state and month is <b>'+pc(pr.typical_probability)+'%</b>.';
  mk('c-curve',{type:'line',data:{labels:cu.rain_percent,datasets:[{data:cu.probability.map(v=>v*100),borderColor:acc,pointRadius:0,tension:.3},{type:'scatter',data:[{x:pct,y:p*100}],pointRadius:8,backgroundColor:or}]},
   options:{scales:{x:{type:'linear',min:0,max:300,title:{display:true,text:'Rain compared with normal (%)'}},y:{min:0,max:100,title:{display:true,text:'Chance of flood report (%)'}}}}});
  mk('c-rank',{type:'bar',data:{labels:rk.map(x=>x.state),datasets:[{data:rk.map(x=>x.probability*100),backgroundColor:rk.map(x=>x.state===S?or:acc)}]},options:{indexAxis:'y',scales:{x:{min:0,max:100,title:{display:true,text:'Chance (%)'}}}}});
  setBadge(true);
 }catch(e){setBadge(false,e.message)}}
function setBadge(ok,msg){const b=$('badge');b.className='badge '+(ok?'ok':'bad');b.textContent=ok?'● Live model (Flask)':'Server problem: '+msg}
function explore(){setBase();const yr=D.stateYear[S],mo=D.stateMonth[S],tot=sum(mo),pk=mo.indexOf(Math.max(...mo)),py=yr.indexOf(Math.max(...yr)),acc=css('--acc');
 $('kpis').innerHTML=[[tot.toLocaleString(),'reported floods'],[MN[pk],'busiest month'],[D.years[py],'busiest year'],[Math.round(100*sum(mo.slice(5,9))/tot)+'%','start in Jun–Sep'],['#'+(D.states.indexOf(S)+1),'rank by reports (of 25)']].map(k=>'<div class="card kpi"><b>'+k[0]+'</b><span>'+k[1]+'</span></div>').join('');
 $('t1').textContent='Floods reported per year · '+S;$('t2').textContent='Floods by month · '+S;
 mk('c-year',{type:'bar',data:{labels:D.years,datasets:[{data:yr,backgroundColor:D.years.map(y=>y>=2021?'#d1495b':acc)}]},options:{scales:{x:{ticks:{maxTicksLimit:10}}}}});
 mk('c-mon',{type:'bar',data:{labels:MN,datasets:[{data:mo,backgroundColor:acc}]}});
 const mx=Math.max(...D.states.flatMap(t=>D.stateMonth[t]));let h='<div></div>'+MN.map(m=>'<div>'+m+'</div>').join('');
 D.states.slice(0,15).forEach(t=>{h+='<div class="l" data-s="'+t+'" style="'+(t===S?'color:#e08a1e;font-weight:700':'')+'">'+t+'</div>'+D.stateMonth[t].map((v,i)=>'<div title="'+t+', '+MN[i]+': '+v+'" style="background:'+acc+';color:'+(v/mx>.5?'#fff':'inherit')+';opacity:'+(.12+.88*v/mx).toFixed(2)+'">'+v+'</div>').join('')});$('hm').innerHTML=h}
function rainTab(){setBase();const a=D.rainVsFloods[S],r=D.corr[S],acc=css('--acc');$('t3').textContent='Monsoon rain vs floods · '+S;
 mk('c-rv',{data:{labels:D.years2,datasets:[{type:'bar',label:'Floods reported',data:a.floods,backgroundColor:acc,yAxisID:'y'},{type:'line',label:'Monsoon rain (% of average)',data:a.jjas,borderColor:'#e08a1e',pointRadius:0,tension:.25,yAxisID:'y2'}]},
  options:{plugins:{legend:{display:true,labels:{boxWidth:12}}},scales:{x:{ticks:{maxTicksLimit:9}},y:{title:{display:true,text:'Floods'},beginAtZero:true},y2:{position:'right',grid:{display:false},title:{display:true,text:'Rain %'}}}}});
 $('corr').innerHTML='Correlation between monsoon rain and flood reports per year (1980–2017): <b>'+r.toFixed(2)+'</b>. '+(r>.2?'In wetter monsoons this state tends to have more flood reports.':r<-.2?'Here wetter monsoons do not bring more reports. Floods also depend on single storms, rivers, dams and how events were recorded.':'There is no clear year-to-year link here. Floods also depend on single storms, rivers and how events were recorded.')+' Yearly totals are a coarse view; the Predict tab works month by month.';
 mk('c-band',{type:'bar',data:{labels:D.rainBands.map(b=>b[0]),datasets:[{data:D.rainBands.map(b=>b[1]*100),backgroundColor:acc}]},options:{scales:{y:{beginAtZero:true,title:{display:true,text:'% of state-months with a flood'}},x:{title:{display:true,text:'Rain compared with normal'}}}}})}
function model(){setBase();const best=D.A.reduce((b,r,i)=>r[2]>D.A[b][2]?i:b,0),bb=D.B.reduce((b,r,i)=>r[1]>D.B[b][1]?i:b,0);
 const tbl=(id,h,rows,bi)=>{$(id).innerHTML='<tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map((r,i)=>'<tr class="'+(i===bi?'best':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')};
 tbl('ta',['Model','ROC-AUC','PR-AUC','F1'],D.A,best);tbl('tb',['Model','ROC-AUC','PR-AUC','Capture@20%'],D.B.map(r=>[r[0],r[1],r[2],Math.round(r[3]*100)+'%']),bb);
 const im=Object.entries(D.imp).reverse();mk('c-imp',{type:'bar',data:{labels:im.map(x=>x[0]),datasets:[{data:im.map(x=>x[1]),backgroundColor:css('--acc')}]},options:{indexAxis:'y',scales:{x:{title:{display:true,text:'Drop in ROC-AUC'}}}}});
 const c=D.cm,rec=c[1][1]/(c[1][0]+c[1][1]),pre=c[1][1]/(c[0][1]+c[1][1]);
 $('cmt').textContent='Of '+(c[1][0]+c[1][1])+' real flood-months in the test years, the model caught '+Math.round(rec*100)+'%. When it warned, it was right '+Math.round(pre*100)+'% of the time.';
 $('cm').innerHTML='<div></div><div>Predicted: no flood</div><div>Predicted: flood</div><div>Actually no flood</div><div style="background:#3aa66b44">'+c[0][0]+'</div><div style="background:#d1495b44">'+c[0][1]+'</div><div>Actually flood</div><div style="background:#d1495b44">'+c[1][0]+'</div><div style="background:#3aa66b44">'+c[1][1]+'</div>'}
const T={predict:['🎯 Predict',predict],explore:['📊 Explore floods',explore],rain:['🌧️ Rain vs floods',rainTab],model:['✅ How good is it?',model],about:['ℹ️ About',()=>{}]};
function show(t){tab=t;Object.keys(T).forEach(k=>{$('p-'+k).hidden=k!==t;});document.querySelectorAll('#tabs button').forEach(b=>b.setAttribute('aria-selected',b.dataset.t===t));T[t][1]()}
Object.keys(T).forEach(k=>{const b=document.createElement('button');b.textContent=T[k][0];b.dataset.t=k;b.setAttribute('role','tab');b.onclick=()=>show(k);$('tabs').appendChild(b)});
[['Drought',30],['Below normal',70],['Normal',100],['Wet',150],['Extreme',250]].forEach(([n,v])=>{const b=document.createElement('button');b.className='chip';b.textContent=n+' ('+v+'%)';b.onclick=()=>{$('rs').value=v;predict()};$('presets').appendChild(b)});
$('st').onchange=e=>{S=e.target.value;show(tab)};$('mo').onchange=e=>{M=+e.target.value;predict()};$('rs').oninput=()=>{$('rv').textContent=$('rs').value+'%';predictSoon()};
[0,1].forEach(v=>$('l'+v).onclick=()=>{lag=v;$('l0').setAttribute('aria-pressed',v===0);$('l1').setAttribute('aria-pressed',v===1);predict()});
$('hm').onclick=e=>{const t=e.target.dataset&&e.target.dataset.s;if(t){S=t;$('st').value=t;explore()}};
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',()=>show(tab));
async function init(){
 try{
  const [meta,summary]=await Promise.all([jget('/api/meta'),jget('/api/summary')]);
  D=summary;meta.states.forEach(s=>$('st').add(new Option(s,s)));$('st').value=S;MN.forEach((m,i)=>$('mo').add(new Option(m,i+1)));$('mo').value=M;
  show('predict');
 }catch(e){setBadge(false,e.message)}
}
init();
