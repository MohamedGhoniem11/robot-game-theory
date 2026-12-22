const $ = id => document.getElementById(id)
const policies = ['BeliefLearner','MixedNE','FCFSRobot','BeliefRobot','AlwaysGo','AlwaysYield','Custom']
const names = {G:'Go',Y:'Yield',S:'Slow'}
const pct = n => (100*n).toFixed(2)+'%'
const palette = ['#64e2ff','#ffae61','#b599ff','#64efbd','#ff829e','#ffe470']
let frames=[], t=0, lane=null, timer, seed, request=0
let tracked=null, bots=[]
const tips={
 BeliefLearner:'Remembers each opponent and updates its estimate after every round.',
 MixedNE:'Chooses Go 28.57% of the time. Otherwise it waits.',
 FCFSRobot:'Go first. If second, yield to Go and take the aisle if the first robot yields. Lower ID wins simultaneous ties.',
 BeliefRobot:'Chooses the best move using a fixed estimate of how often the opponent goes.',
 AlwaysGo:'Always enters. Two of these robots will collide every time they meet.',
 AlwaysYield:'Always waits when opposed. Two of these robots can wait forever.',
 Custom:'Uses the Custom Go slider to choose how often to enter.'
}
const settings=$('settings').elements
function explain(input,description){
 const hint=()=>{
  const text=description()
  input.setAttribute('aria-description',text)
  $('hint').textContent=text
 }
 input.closest('label').onmouseenter=hint
 input.onfocus=hint
 input.addEventListener('input',hint)
 input.addEventListener('change',hint)
 input.setAttribute('aria-description',description())
}
$('advanced').onclick=()=>{
 const open=$('more').hidden
 $('more').hidden=!open
 $('advanced').setAttribute('aria-expanded',String(open))
 $('advanced').textContent=open?'Advanced −':'Advanced ＋'
}
settings.balanced.onchange=load
explain(settings.balanced,()=>settings.balanced.value==='1'?
 'Less crowded aisles get priority when robots are scarce.':'Assigns robots in aisle order, starting with aisle 1.')
function control(id,label,value,tip,min,max){
  const field=document.createElement('label')
  field.innerHTML=label+(min===undefined?
    '<select name="'+id+'">'+policies.map(p=>'<option>'+p+'</option>').join('')+'</select>':
    '<output></output><input type="range" name="'+id+'" min="'+min+'" max="'+max+'">')
  const container=['slow','belief','prior_g','prior_y','seed'].includes(id)?$('more'):$('basic')
  container.append(field)
  const input=field.querySelector('select,input')
  input.value=value
  input.setAttribute('aria-label',label)
  explain(input,()=>min===undefined?input.value+' · '+tips[input.value]:tip)
  input.oninput=()=>{if(field.querySelector('output')) field.querySelector('output').value=input.value}
  input.oninput()
  input.onchange=load
  return ()=>{input.value=value;input.oninput()}
}
const defaults=[
 control('first','Group A','BeliefLearner'),
 control('second','Group B','MixedNE'),
 control('mix','Group A (%)',50,'Share of robots in A, rounded to a whole robot. The rest use B.',0,100),
 control('fleet','Robots',20,'Robots shared across four aisles. Each robot can take one task at a time.',2,48),
 control('traffic','Traffic (%)',35,'Chance of a request per entrance per tick when a robot is available. The experiment default is 20%.',0,100),
 control('go','Custom Go (%)',50,'Only Custom robots use this chance. Two independent Custom robots collide with probability p squared.',0,100),
 control('slow','Slow creep (%)',0,'Each robot independently tries Slow this often. Otherwise it follows its usual rule. At 100% both wait forever.',0,100),
 control('belief','Believed Go (%)',20,'Only BeliefRobot uses this fixed estimate. It assumes the remaining chance is Yield.',0,100),
 control('prior_g','Initial Go count',1,'A learner starts each opponent history with this many imagined Go moves.',1,20),
 control('prior_y','Initial Yield count',1,'A learner estimates Go as Go count divided by all counts. Slow starts at zero.',1,20),
 control('seed','Random seed',7,'Repeat a seed and settings to replay the same fleet, arrivals and choices.',0,999)]
function pause(){
 for(const b of bots){
  if(b.trip){
   const x=getComputedStyle(b).left
   b.trip.cancel()
   b.trip=null
   b.style.transition='none'
   b.style.left=x
   b.getBoundingClientRect()
   b.style.transition=''
  }
 }
 clearInterval(timer);timer=null;$('play').textContent='▶ Play'
}
async function load(){
 pause()
 const rules=[settings.first.value,settings.second.value]
 for(const [key,rule] of Object.entries({go:'Custom',belief:'BeliefRobot',prior_g:'BeliefLearner',prior_y:'BeliefLearner'})){
  settings[key].closest('label').hidden=!rules.includes(rule)
 }
 const token=++request
 const params=new URLSearchParams(new FormData($('settings')))
 $('state').textContent='Building replay…'
 try{
  const response=await fetch('/frames?'+params)
  if(!response.ok) throw Error()
  const result=await response.json()
  if(token!==request)return
  frames=result;seed=Number(params.get('seed'))
  tracked=null
  bots.forEach(b=>b.remove())
  bots=frames[0].policies.map((policy,id)=>{
   const b=document.createElement('button')
   b.className='bot';b.dataset.id=id;b.innerHTML=robot(id)
   b.setAttribute('aria-label','Track R'+id+' · '+policy)
   b.onclick=()=>follow(tracked===id?null:id)
   $('lanes').append(b)
   return b
  })
  const size=Number(params.get('fleet'))
  const raw=size*Number(params.get('mix'))/100
  const group=raw%1===.5?2*Math.round(raw/2):Math.round(raw)
  $('fleet').textContent=size+' robots · '+group+' A / '+(size-group)+' B'
  $('state').textContent='●  Local replay  /  300 ticks'
  show(0)
 }catch{if(token===request)$('state').textContent='Replay unavailable · check local server'}
}
function robot(id){
 const hash=Math.floor(Math.abs(Math.sin(753*id+seed+1))*1e8)
 const color=palette[hash%6], shape=Math.floor(hash/6)%4
 const body=['<rect x="6" y="5" width="38" height="32" rx="7"/>','<ellipse cx="25" cy="21" rx="20" ry="17"/>','<path d="M6 15L15 4H35L44 15V28L35 37H15L6 28Z"/>','<path d="M4 29L13 5H37L46 29L37 37H13Z"/>'][shape]
 return `<svg viewBox="0 0 50 44"><rect x="2" y="14" width="46" height="23" rx="6" fill="#050c18"/>
 <g fill="${color}">${body}</g><g fill="#0005" transform="translate(0 4)">${body}</g>
 <g fill="${color}" transform="translate(0 -1)">${body}</g><path d="M16 7H33" stroke="#fff9" stroke-width="2"/>
 <rect x="11" y="13" width="28" height="14" rx="7" fill="#102139"/>
 <path d="M19 18v4M31 18v4" stroke="#f5ffff" stroke-width="3" stroke-linecap="round"/>
 <path d="M21 31h8" stroke="#0006" stroke-width="2"/></svg><b>R${id}</b>`
}
const lanes=Array.from({length:4},(_,i)=>{
 const el=document.createElement('button')
 el.className='lane'
 el.innerHTML='<em></em><div class="track"></div><small></small>'
 el.onclick=()=>{
  tracked=null
  highlight()
  lane=lane===i?null:i
  lanes.forEach((button,j)=>{
   button.classList.toggle('selected',j===lane)
   button.setAttribute('aria-pressed',j===lane)
  })
  if(frames.length)updateStory(frames[t])
 }
 $('lanes').append(el)
 return el
})
function highlight(){
 bots.forEach((b,id)=>{
  b.classList.toggle('tracked',tracked===id)
  b.setAttribute('aria-pressed',String(tracked===id))
 })
}
function follow(id){
 tracked=id
 lane=null
 lanes.forEach(el=>{el.classList.remove('selected');el.setAttribute('aria-pressed','false')})
 highlight()
 updateStory(frames[t])
}
function drawLane(i,f,put){
 const el=lanes[i],move=f.moves[i],q=f.queues[i]
 const y=el.offsetTop+el.offsetHeight*.46
 const event=f.events.find(e=>e.lane===i)
 const status=move?(move.crash?'Collision · blocked':'R'+move.ids[0]+' crossing')+' · '+(move.end-t)+' ticks left':
  event?(event.pair[0].action==='S'?'Both creep':'Both yield')+' · retry next tick':'Open'
 el.className='lane'+(lane===i?' selected':'')+(move?.crash?' crash':'')
 el.setAttribute('aria-pressed',lane===i)
 el.setAttribute('aria-label','Follow aisle '+(i+1)+' · '+status)
 el.querySelector('em').textContent=`Aisle ${i+1}　·　${q[0].length} W / ${q[1].length} E`
 el.querySelector('small').textContent=status
 el.querySelectorAll('.extra').forEach(node=>node.remove())
 q.forEach((line,s)=>{
  line.forEach((id,j)=>{
   const x=j<3?24-j*9:3+((j-3)%6)*4.3
   put(id,s?100-x:x,j<3?y:y+34+Math.floor((j-3)/6)*39,j<3?'':'overflow')
  })
 })
 if(move)move.ids.forEach((id,j)=>{
  const s=move.crash?j:move.side
  const x=move.crash?45:32+36*(t-move.start)/(move.end-move.start)
  put(id,s?100-x:x,y)
 })
}
function positionFleet(f){
 const available=new Set(bots.keys())
 function put(id,x,y,kind=''){
  available.delete(id)
  const b=bots[id]
  b.classList.toggle('parked',kind==='parked')
  b.classList.toggle('overflow',kind==='overflow')
  if(b.trip&&b.trip.move!==f.moves.find(m=>m?.ids.includes(id))?.start){
   b.trip.cancel()
   b.trip=null
  }
  if(!b.trip)b.style.left=x+'%'
  b.style.top=y+'px'
 }
 lanes.forEach((el,i)=>{
  const extra=Math.max(0,...f.queues[i].map(line=>Math.ceil((line.length-3)/6)))
  el.style.marginBottom=extra*39+'px'
 })
 lanes.forEach((_,i)=>drawLane(i,f,put))
 const perRow=Math.max(5,Math.floor($('lanes').clientWidth*.8/35))
 const rows=Math.max(1,Math.ceil(available.size/perRow))
 $('lanes').style.paddingBottom=(rows*44+12)+'px'
 const last=lanes.at(-1)
 Array.from(available).forEach((id,j)=>put(id,18+79*(j%perRow)/perRow,
  last.offsetTop+last.offsetHeight+parseInt(last.style.marginBottom)+26+44*Math.floor(j/perRow),'parked'))
}
function glide(f){
 if(!timer||matchMedia('(prefers-reduced-motion: reduce)').matches)return
 for(const move of f.moves){
  if(!move||move.crash)continue
  const b=bots[move.ids[0]]
  if(b.trip?.move===move.start)continue
  const from=getComputedStyle(b).left
  const end=move.side?'32%':'68%'
  const duration=(move.end-t)*950/parseFloat($('speed').value)
  const path=[{left:from}]
  if(t===move.start&&Math.abs(parseFloat(from)/$('lanes').clientWidth-(move.side?.68:.32))>.1){
   path.push({left:move.side?'68%':'32%',offset:1/(move.end-t)})
  }
  path.push({left:end})
  b.trip=b.animate(path,{duration,easing:'linear'})
  b.trip.move=move.start
  b.style.left=end
 }
}
function robotStory(f){
 const id=tracked, policy=frames[0].policies[id]
 let status='Available for a new task'
 f.queues.forEach((lines,i)=>lines.forEach((line,s)=>{
  if(line.includes(id))status='Aisle '+(i+1)+' · '+(s?'east':'west')+' queue · place '+(line.indexOf(id)+1)
 }))
 f.moves.forEach((move,i)=>{
  if(move?.ids.includes(id))status='Aisle '+(i+1)+(move.crash?' · blocked':' · crossing')+' until tick '+move.end
 })
 const history=[], memory=new Map()
 let score=0
 for(let j=0;j<=t;j++)for(const e of frames[j].events){
  const me=e.pair.find(r=>r.id===id)
  if(!me)continue
  const other=e.pair.find(r=>r.id!==id)
  score+=me.payoff
  const change=me.after?pct(me.belief[0])+' → '+pct(me.after[0]/me.after.reduce((a,b)=>a+b)):''
  if(change)memory.set(other.id,me.after)
  history.push({e,me,other,change})
 }
 const last=history.at(-1)
 const next=frames.findIndex((frame,j)=>j>t&&frame.events.some(e=>e.pair.some(r=>r.id===id)))
 const learning=policy==='BeliefLearner'
 const summary=last?`At tick ${last.e.tick}, R${id} chose ${names[last.me.action]} against R${last.other.id}’s ${names[last.other.action]} and earned ${last.me.payoff} points.`:'No decisions yet. Solo crossings need no opponent.'
 $('story').innerHTML=`<h2>R${id} · ${status}</h2>${summary} ${last?.change?'Its estimate that R'+last.other.id+' will Go changed from '+last.change+'.':''}`
 const scroll=$('detail').querySelector('.history')?.scrollTop||0
 $('detail').innerHTML=`<h2>Tracking R${id}<button id="untrack">Stop tracking</button></h2>
 <strong>${policy}</strong> · ${history.length} rounds · ${score} points
 <div class="box">${learning?'Estimated chance each opponent goes':'This rule does not learn from past rounds.'}
 ${learning?'<p>Go count ÷ total observations, including starting counts</p>':''}
 ${[...memory].map(([opp,c])=>`<div class="row">R${opp} <span>${c[0]} / ${sum(c)} · ${pct(c[0]/sum(c))}</span></div>`).join('')}</div>
 <p>Decision history · select a round to rewind</p>
 <div class="history">${history.reverse().map(({e,me,other,change})=>`<button data-tick="${e.tick}">T${e.tick} · A${e.lane+1} · ${names[me.action]} vs R${other.id} ${names[other.action]} · ${me.payoff} pts${change?'<span>Opponent Go '+change+'</span>':''}</button>`).join('')||'No rounds yet'}</div>
 ${next>=0?'<button id="jump">Next decision · Tick '+next+'</button>':'No further rounds'}`
 $('untrack').onclick=()=>follow(null)
 if($('jump'))$('jump').onclick=()=>{pause();show(next)}
 const list=$('detail').querySelector('.history')
 list.scrollTop=scroll
 list.onclick=event=>{
  const row=event.target.closest('button')
  if(row){pause();show(Number(row.dataset.tick))}
 }
 return last?.e.tick===t
}
const sum=values=>values.reduce((a,b)=>a+b,0)
const signed=value=>value>0?'+'+value:String(value)
function renderPayoffs(f){
 const changes=new Map(f.events.flatMap(e=>e.pair.map(r=>[r.id,r.payoff])))
 $('scores').innerHTML=f.totals.map((score,id)=>{
  const delta=changes.get(id)
  const badge=delta===undefined?'':signed(delta)
  const cls=delta<0?'loss':''
  bots[id].querySelector('.delta')?.remove()
  if(badge)bots[id].insertAdjacentHTML('beforeend',`<span class="delta ${cls}">${badge}</span>`)
  return `<button data-robot="${id}" aria-pressed="${tracked===id}">R${id}<span class="${cls}">${badge}</span><b>${score}</b></button>`
 }).join('')
 let event
 for(let j=t;j>=0&&!event;j--){
  event=frames[j].events.find(e=>tracked!==null?e.pair.some(r=>r.id===tracked):lane===null||lane===e.lane)
 }
 const [west,east]=event?.pair??[]
 const actions=['G','Y','S']
 function heading(player,i){
  const key=actions[i]
  return `<th class="${player?.action===key?'chosen':''}">${names[key]}${player?`<small>σ ${pct(player.sigma[i])}</small>`:''}</th>`
 }
 const rows=frames[0].matrix.map((row,i)=>`<tr>${heading(west,i)}${row.map(([w,e],j)=>{
  const hit=west?.action===actions[i]&&east?.action===actions[j]
  return `<td class="${hit?'hit':''}">(${signed(w)}, ${signed(e)})</td>`
 }).join('')}</tr>`).join('')
 const beliefs=(event?.pair??[]).map(r=>`<span>R${r.id} · θ</span><span>${r.belief?r.belief.map(pct).join(' / '):'No belief model'}</span>`).join('')
 $('matrix').innerHTML=`<h2>Normal form <small>${event?(event.tick===t?'Now':'Last')+' · A'+(event.lane+1)+' / T'+event.tick:'Awaiting a pair'}</small></h2>
 ${event?`<strong>R${west.id} rows ↓　R${east.id} columns →</strong>`:'West rows ↓　East columns →'}
 <table aria-label="West and East payoffs"><tr><th>W / E</th>${actions.map((_,i)=>heading(east,i)).join('')}</tr>${rows}</table>
 ${event?`<div class="row">${event.pair.map(r=>`<span>R${r.id} total <b>${f.totals[r.id]}</b> <strong>${event.tick===t?signed(r.payoff):''}</strong></span>`).join('')}</div>`:''}
 <p>Payoffs (West, East) · σ = choice probability</p>
 ${event?`<p>θ = opponent estimate · Go / Yield / Slow</p><div class="beliefs">${beliefs}</div>`:''}
 <p><strong>Why remove Slow?</strong> Yield earns 1 more point against every move.</p>`
}
$('scores').onclick=event=>{
 const button=event.target.closest('button')
 if(button){const id=Number(button.dataset.robot);follow(tracked===id?null:id)}
}
function updateStory(f){
 renderPayoffs(f)
 if(tracked!==null)return robotStory(f)
 const e=f.events.find(x=>lane===null||x.lane===lane)
 if(e){detail(e);return true}
 const i=lane??f.moves.findIndex(Boolean)
 if(i<0){detail(null);return false}
 const move=f.moves[i], [west,east]=f.queues[i]
 const prior=frames[t-1]?.moves[i]
 const finished=prior?.end===t&&!prior.crash?'R'+prior.ids[0]+' finished its delivery. ':''
 const state=move?.crash?'R'+move.ids.join(' and R')+' collided. The aisle is blocked.':
  move?'R'+move.ids[0]+' is crossing from the '+(move.side?'east':'west')+'.':
  'The aisle is open. No robots are waiting.'
 const timing=move?' The aisle reopens at tick '+move.end+'.':''
 const next=frames.findIndex((frame,j)=>j>t&&frame.events.some(event=>event.lane===i))
 $('story').innerHTML=`<h2>Aisle ${i+1} · Tick ${t}</h2>${finished}${state}${timing} West queue · ${west.length}　East queue · ${east.length}`
 const last=move&&frames[move.start].events.find(event=>event.lane===i)
 if(last){
  const story=$('story').innerHTML
  detail(last)
  $('story').innerHTML=story
 }else{
  $('detail').innerHTML=`<h2>Aisle ${i+1}<small>Tick ${t}</small></h2><div class="box">${state}${timing}</div>
  <p>${move?'A solo crossing needs no opponent or risk calculation.':'Press Play to advance the clock.'}</p>`
 }
 if(lane!==null){
  if(next>=0){
   const jump=document.createElement('button')
   jump.textContent='Next decision · Tick '+next
   jump.onclick=()=>{pause();show(next)}
   $('detail').append(jump)
  }else $('detail').insertAdjacentHTML('beforeend','<p>No further decisions here in this replay.</p>')
 }
 return false
}
function detail(e){
 const title=lane===null?'Latest decision':'Following aisle '+(lane+1)
 if(!e){
  $('detail').innerHTML='<h2>'+title+'</h2><p>Waiting for two robots at opposite entrances. A solo crossing needs no decision.</p>'
  $('story').innerHTML='<h2>How the queue works</h2>Each line moves toward the aisle. Only the two robots at the front can play. Click an aisle to follow it.'
  return
 }
 const [a,b]=e.pair
 const order=a.arrival===b.arrival?'Both arrived together and chose privately.':
  'R'+(a.arrival<b.arrival?a:b).id+' arrived first. The other robot saw its move.'
 const winner=e.pair.find(x=>x.action==='G')
 const slow=e.pair.find(x=>x.action==='S')
 const result=e.crash?'Both entered. Each loses 10 points and the aisle closes for five ticks.':
  slow&&winner?'R'+winner.id+' crosses in three ticks. R'+slow.id+' backs off.':
  slow&&a.action===b.action?'Both creep and earn zero. They try again next tick.':
  slow?'R'+slow.id+' creeps across in five ticks. The other robot waits.':
  winner?'R'+winner.id+' enters for three ticks. The other robot stays at the front.':'Both wait, earn one point each and try again next tick.'
 $('story').innerHTML=`<h2>Aisle ${e.lane+1} · Tick ${e.tick} · Round ${e.round}</h2>${order} R${a.id} chose ${names[a.action]} and R${b.id} chose ${names[b.action]}. ${result}`
 $('detail').innerHTML=`<h2>${title}<small>A${e.lane+1} / T${e.tick}</small></h2>
 <div class="risk">${pct(e.risk)}</div>Collision risk before this round
 <p>West Go × East Go<br>${pct(a.p)} × ${pct(b.p)} ≈ ${pct(e.risk)}</p>
 <table><tr><th>Robot / rule</th><th>P(Go)</th><th>Move</th><th>Score</th></tr>${e.pair.map((r,i)=>`<tr><td>${i?'E':'W'} · R${r.id}<small>${r.policy}</small></td><td>${pct(r.p)}</td><td>${names[r.action]}</td><td>${r.payoff}</td></tr>`).join('')}</table>`
 for(const r of e.pair){
  const other=r===a?b:a
  const visible=r.arrival>other.arrival
  const distribution=r.belief??(visible?['G','Y','S'].map(a=>Number(a===other.action)):other.sigma)
  const p=distribution[0]
  const scores=r.scores??frames[0].matrix.map(row=>sum(row.map(([u],j)=>u*distribution[j])))
  const points=scores.map(x=>Math.abs(x)<.005?'0.00':x.toFixed(2))
  const best=['Go','Yield','Slow'].filter((_,i)=>Math.abs(scores[i]-Math.max(...scores))<1e-9)
  const reason={FCFSRobot:'Earlier robot goes; later robot responds YG. Lower ID breaks simultaneous ties.',MixedNE:'Fresh random draw each round.',Custom:'Uses your custom Go chance.',AlwaysGo:'Always enters.',AlwaysYield:'Always waits.'}
  $('detail').innerHTML+=`<div class="box"><b>R${r.id}</b> · ${r.belief?'Believed':visible?'Observed':'Modelled'} opponent Go ${pct(p)}
  <p>${r.action==='S'?'The Slow trial overrode the usual rule.':reason[r.policy]||(visible?'Uses its belief even after seeing '+names[other.action]+'.':'Highest expected score. Yield wins ties.')}</p>
  <p>Go ${points[0]}　Yield ${points[1]}　Slow ${points[2]}</p>
  <strong>Best immediate move · ${best.join(' or ')}</strong>
  ${r.after?`<p>Go / Yield counts　${r.before.slice(0,2).join('/')} → ${r.after.slice(0,2).join('/')}<br>Next belief for R${(r===a?b:a).id} · ${pct(r.after[0]/r.after.reduce((x,y)=>x+y))} Go</p>`:''}</div>`
 }
}
function chart(f){
 $('stats').innerHTML=[['Delivered',f.finished],['Rounds',f.rounds],['Crashes',f.crashes]].map(([k,v])=>'<span>'+k+'<b>'+v+'</b></span>').join('')
 const history=frames.slice(0,t+1)
 let svg=[0,50,100].map(n=>`<text x="0" y="${104-n*.92}" fill="#abc" font-size="10">${n}%</text><path d="M32 ${101-n*.92}H319" stroke="#34425a"/>`).join('')
 for(const [key,color,label,id] of [['expected','#62f1c2','Predicted','pred'],['crashes','#ff8498','Observed','obs']]){
  const points=history.flatMap((frame,i)=>frame.rounds?[[32+284*i/Math.max(10,t),101-92*frame[key]/frame.rounds]]:[])
  if(points.length){
   const [x,y]=points.at(-1)
   svg+=`<polyline stroke="${color}" stroke-width="2" fill="none" points="${points.join(' ')}" stroke-dasharray="${id==='pred'?'5 3':'none'}"/><circle cx="${x}" cy="${y}" r="3" fill="${color}"/>`
  }
  $(id).textContent=label+' '+(f.rounds?pct(f[key]/f.rounds):'—')
 }
 $('chart').innerHTML=svg
}
function show(index,animate=false){
 if(!frames.length)return
 t=Math.max(0,Math.min(index,frames.length-1))
 $('time').value=t;$('tick').textContent=t
 $('dial').style.setProperty('--t',100*t/(frames.length-1)+'%')
 document.body.style.setProperty('--duration',(animate?(timer?950/parseFloat($('speed').value):420):0)+'ms')
 const f=frames[t]
 positionFleet(f)
 const deciding=updateStory(f)
 chart(f)
 if(t===frames.length-1||($('stop').checked&&deciding))pause()
 else glide(f)
}
function play(){
 if(!frames.length)return
 if(timer)return pause()
 if(t===frames.length-1)show(0)
 $('play').textContent='Ⅱ Pause'
 timer=setInterval(()=>show(t+1,true),950/parseFloat($('speed').value))
 glide(frames[t])
}
$('speed').onchange=()=>{if(timer){pause();play()}}
$('play').onclick=play
$('home').onclick=()=>{pause();show(0)}
$('prev').onclick=()=>{pause();show(t-1,true)}
window.addEventListener('resize',()=>{if(frames.length)positionFleet(frames[t])})
$('next').onclick=()=>{pause();show(t+1,true)}
$('time').oninput=()=>{pause();show(Number($('time').value))}
$('reset').onclick=()=>{defaults.forEach(fn=>fn());settings.balanced.value='1';lane=null;settings.first.focus();load()}
load()
