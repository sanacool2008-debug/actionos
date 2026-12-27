const $=s=>document.querySelector(s)
const paths=[
'M5 17h30a15 15 0 0 1-30 0ZM9 34h22M13 12c-5-6 4-5 0-10m8 10c-5-6 4-5 0-10m8 10c-5-6 4-5 0-10',
'M6 13h28l2 23H4ZM13 18V10a7 7 0 0 1 14 0v8',
'M4 16a16 16 0 1 1 2 13M4 6v10h10M20 11v10l7 4']
$('#petals').innerHTML=Array.from({length:8},(_,i)=>'<path d="M0 -20 Q10 -11 0 -4 Q-10 -11 0 -20" transform="rotate('+45*i+')"/>').join('')
paths.splice(1,0,
 'M4 6h27v28H7a3 3 0 0 1-3-3ZM31 14h5v17a3 3 0 0 1-3 3h-4M10 13h15M10 20h6v7h-6ZM21 20h4m-4 7h4',
 'M9 16v17M9 7v1M17 33V16m0 7c0-10 15-11 15 0v10M4 3h32v34H4Z',
 'M20 36S7 22 7 15a13 13 0 1 1 26 0c0 7-13 21-13 21ZM25 15a5 5 0 1 1-10 0 5 5 0 1 1 10 0')
paths[4]='M5 15h30v12a6 6 0 0 1-6 6H11a6 6 0 0 1-6-6ZM2 15h36M14 10c-6-5 3-4 0-8m12 8c-6-5 3-4 0-8'
const tiles=[['Zomato','Food',4],['News','Read',91],['LinkedIn','Create',92],['Maps','Explore',93],['Kitchen','Cook',1],['History','Recent',3]]
$('.dock').innerHTML=tiles.map(([name,desc],i)=>'<div class="tile"><svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[i]+'"/></svg><div><strong>'+name+'</strong><div>'+desc+'</div></div><b>›</b></div>').join('')
const cream='fff1d9',gold='ffca7c',muted='e2cbbb',plum='392636',ink='2a1823'
function layout(id){
 const nodes=[]
 function box(x,y,w,h,bg,to=-1,label=''){nodes.push({x,y,w,h,bg,to,label})}
 function text(x,y,w,label,size=18,fg=cream,align=0){nodes.push({x,y,w,h:size+10,label,size,fg,align})}
 function btn(x,y,w,label,to,primary=false){
  box(x,y,w,60,primary?gold:plum,to,label)
  text(x,y+16,w,label,18,primary?ink:cream,1)
 }
 if(!id){
  tiles.forEach(([name,,to],i)=>box(48+i*156,446,148,108,'',to,name))
  box(812,31,164,54,"",94,"Connect")
  return nodes
 }
 const title=s=>text(52,105,800,s,32)
 const home=()=>btn(48,500,156,'Home',0)
 const hint=s=>text(52,158,918,s,18,gold)
 const card=(y,topic,line,to)=>{
  box(48,y,928,76,plum,to,line)
  text(72,y+22,198,topic,16,gold)
  text(270,y+21,665,line,18)
  if(to>=0)text(930,y+20,32,'>',20,gold)
 }
 if(id===94){
  title('ActionOS Connect')
  hint('Add services and MCP connectors from your phone')
  box(48,212,580,234,plum)
  text(76,238,526,'1    Join the same Wi-Fi as ActionOS.',20)
  text(76,296,526,'2    Scan the QR with your phone.',20)
  text(76,354,526,'3    Enter the code from the setup host.',20)
  text(76,403,526,setup.url,16,gold)
  nodes.push({x:692,y:208,w:246,h:246,qr:19})
  home()
 }else if(id===91){
  title('News')
  hint('Sample headlines   /   Offline preview')
  card(210,'MADURAI','A walk through the flower market before sunrise',-1)
  card(298,'INDIA','How local languages are shaping voice technology',-1)
  card(386,'TECHNOLOGY','Inside a new generation of small AI devices',-1)
  home()
 }else if(id===92){
  title('Review LinkedIn post')
  hint('Sample draft   /   Public audience')
  box(48,209,928,226,plum)
  ;['What if planning dinner took just one conversation?', '',
    'I am building ActionOS in Madurai to explore that idea. Speak a request,',
    'review it on a small screen and decide what happens next.',
    '', '#ActionOS   #VoiceAI'].forEach((line,i)=>text(76,231+i*30,864,line,18))
  btn(48,500,184,'Discard',0)
  btn(680,500,296,'Approve demo',95,true)
 }else if(id===95){
  title('Draft approved')
  hint('Preview only. Nothing was posted to LinkedIn.')
  home()
 }else if(id===93){
  title('Meenakshi Temple')
  hint('Madurai   /   Illustrative route only')
  box(48,212,928,234,plum)
  const points=[[112,347],[410,347],[410,275],[847,275]]
  box(112,347,308,10,gold);box(410,275,10,82,gold);box(410,275,445,10,gold)
  for(const [x,y] of points)box(x-6,y-6,22,22,cream)
  text(92,378,350,'Madurai Junction',18)
  text(540,227,346,'Meenakshi Temple',18,cream,2)
  home()
 }else if(id===1||id===2){
  title(id===1?'Curd rice for two':'Shopping list')
  hint(id===1?'Kitchen   /   Sample recipe':'Pantry preview   /   Rice and curd already at home')
  if(id===1){
   card(210,'01   BASE','Mash 2 cups of cooked rice and let it cool.',-1)
   card(298,'02   MIX','Stir in 1 cup of curd and salt to taste.',-1)
   card(386,'03   FINISH','Temper mustard seeds and curry leaves in oil.',-1)
  }else{
   card(210,'1/2 TSP','Mustard seeds',-1)
   card(298,'1 SPRIG','Curry leaves',-1)
  }
  home();btn(698,500,278,id===1?'Shopping list':'Back to recipe',id===1?2:1,true)
 }else if(id===3||id>=70){
  title('Recent activity')
  text(52,180,900,id===3?'No orders yet.':id===90?'Food request cancelled.':'Demo completed   /   '+dish(id-70)+'   /   Rs. '+(menu[id-70][3]+30),20)
  text(52,236,840,'This session only. No live orders or payments.',16,muted)
  home();btn(734,500,242,'Browse food',4,true)
 }else if(id<10){
  const page=id-4
  title('Zomato   /   Demo menu')
  text(52,154,920,'Srivithya Tiffin Centre    /    10-15 min    /    Rs. 30 delivery',18,gold)
  menu.slice(page*4,page*4+4).forEach((m,i)=>{
   const y=204+70*i,k=page*4+i
   box(48,y,928,60,plum,10+k,dish(k))
   text(72,y+15,660,dish(k),20)
   text(754,y+15,190,'Rs. '+m[3]+'    >',20,gold,2)
  })
  home();text(240,516,220,'Page '+(page+1)+' of 5',18,muted)
  if(page)btn(580,500,180,'Previous',id-1)
  if(page<4)btn(776,500,200,'Next',id+1,true)
 }else{
  const i=(id-10)%20,total=menu[i][3]+30,qr=id>=30&&id<50,done=id>=50
  title(done?'Demo complete':qr?'Payment preview':'Review your order')
  box(48,176,536,292,'312131')
  text(72,196,480,'SRIVITHYA TIFFIN CENTRE',16,gold)
  text(72,246,375,dish(i),18);text(450,246,108,'Rs. '+menu[i][3],18,cream,2)
  text(72,290,370,'Delivery to Home',18);text(450,290,108,'Rs. 30',18,cream,2)
  text(72,337,460,'Demo address   /   10-15 min',16,muted)
  text(72,390,185,'Total',24);text(330,390,228,'Rs. '+total,24,gold,2)
  if(qr){
   nodes.push({x:696,y:174,w:246,h:246,qr:i})
   text(642,430,350,'Demo QR only  /  Non-payable',16,gold,1)
  }else{
   text(628,231,380,done?'Payment simulated':'Show demo QR?',24,gold)
   text(628,293,370,'No money will be transferred.',18)
   text(628,327,370,'No order will be sent.',18)
  }
  if(done){home();btn(720,500,256,'Back to menu',4,true)}
  else{
   btn(48,500,160,'Cancel',90)
   if(!qr)btn(226,500,212,'Change meal',4+Math.floor(i/4))
   btn(652,500,324,qr?'Simulate payment':'Approve Rs. '+total,qr?50+i:30+i,true)
  }
 }
 return nodes
}
function dish(i){return i===18?'Idiyappam (2 pieces)':menu[i][0]}
let recent=3
function review(state){
 show(state.page,true)
 const root=$('section'), data=state.research
 root.replaceChildren()
 const card=document.createElement('article')
 card.style.cssText='left:48px;top:102px;width:928px;height:460px;display:block;white-space:normal;color:#fff1d9'
 card.innerHTML='<strong style="font-size:30px"></strong><div style="margin:16px 0;padding:20px;background:#392636;border-radius:16px;height:294px;overflow:auto;font-size:20px;line-height:1.4"><div style="white-space:pre-wrap;overflow-wrap:anywhere"></div><aside style="font-size:16px;margin-top:18px"></aside></div><footer style="display:flex;justify-content:space-between"></footer>'
 const draft=data.status==='draft'
 card.querySelector('strong').textContent=state.tab==='news'?'Live news':draft?'Review LinkedIn post / Public':'LinkedIn'
 card.querySelector('div div').textContent=data.text
 const posting=data.status==='posting'
 if(state.tab==='linkedin' && (posting || ['published','error'].includes(data.status))){
  const body=card.querySelector('div')
  body.style.cssText+=';display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-size:24px;color:#ffca7c'
  body.setAttribute('role','status')
  body.querySelector('aside').hidden=true
  if(posting){
   const loader=document.createElement('span')
   loader.style.cssText='width:72px;height:72px;border:7px solid #714439;border-top-color:#ffca7c;border-radius:50%;margin-bottom:30px'
   loader.animate([{transform:'rotate(0deg)'},{transform:'rotate(360deg)'}],{duration:900,iterations:Infinity})
   body.prepend(loader)
  }
 }
 for(const source of data.sources){
  const a=document.createElement('a')
  a.href=source.url
  if(!['https:','http:'].includes(a.protocol))continue
  a.target='_blank';a.rel='noopener noreferrer'
  a.style.cssText='display:block;color:#ffca7c;margin-top:6px'
  a.textContent=source.title
  card.querySelector('aside').append(a)
 }
 function button(label,action){
  const b=document.createElement('button')
  b.textContent=label
  b.style.cssText='background:#ffca7c;color:#2a1823;font:600 18px sans-serif;border-radius:14px;padding:18px 26px'
  b.onclick=async()=>{
   if(!action)return show(0)
   card.querySelectorAll('button').forEach(button=>button.disabled=true)
   if(action==='approve')review({...state,research:{status:'posting',text:'Publishing to LinkedIn...',sources:[]}})
   try{
    const res=await fetch('/linkedin/decision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event:state.event,action})})
    const result=await res.json()
    if(!res.ok)throw new Error(result.detail)
    if(result.research)review(result)
    else if(result.page===0)show(0)
   }catch(error){
    review({...state,research:{status:'error',text:error.message==='Connect LinkedIn before approving.'?error.message:'Check LinkedIn before retrying.',sources:[]}})
   }
  }
  card.querySelector('footer').append(b)
 }
 if(draft){button('Discard','discard');button('Approve & publish','approve')}
 else if(!posting){
  button('Home')
  card.querySelector('footer').style.cssText='position:absolute;top:398px;left:0'
  card.querySelector('button').style.cssText='width:156px;height:60px;border-radius:16px;background:#392636;color:#fff1d9;font:18px sans-serif'
 }
 root.append(card)
}
function show(id){
 if(location.pathname==='/panel/' && (id===91||id===92) && arguments.length===1)
  return review({page:id,tab:id===91?'news':'linkedin',research:{text:id===91?'Say Give me the latest news about space.':'Say Create a LinkedIn post about space exploration.',sources:[]}})
 closeFood()
 if(id===3)id=recent
 if(id>=50&&id<70)recent=id+20
 if(id===90){recent=90;id=0}
 $('main').className=id?'inner':''
 const root=$('section')
 root.replaceChildren()
 for(const n of layout(id)){
  const b=n.to>=0,el=document.createElement(b?'button':'div')
  el.style.cssText='left:'+n.x+'px;top:'+n.y+'px;width:'+n.w+'px;height:'+n.h+'px;background:'+(n.bg?'#'+n.bg:'transparent')+';border-radius:16px;'
  if(b){el.ariaLabel=n.label;el.onclick=()=>n.to===4 && !id && location.pathname==="/panel/" ? openFood() : show(n.to)}
  else el.style.pointerEvents='none'
  if(n.size){
   el.style.cssText+='color:#'+n.fg+';font-size:'+n.size+'px;justify-content:'+['start','center','end'][n.align]
   el.textContent=n.label
  }
  if(n.qr!==undefined){
   const rows=(n.qr===19?setup.bits:demoCodes[n.qr]).split(' '),s=rows.length+8
   el.innerHTML='<svg viewBox="0 0 '+s+' '+s+'" width="246" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path d="'+rows.map((r,y)=>[...r].map((v,x)=>v==='1'?'M'+(4+x)+' '+(4+y)+'h1v1h-1z':'').join('')).join('')+'"/></svg>'
  }
  root.append(el)
 }
}
onresize=()=>document.documentElement.style.setProperty('--zoom',Math.min(innerWidth/1024,innerHeight/600))
onresize();show(location.hash==='#food'?4:0)

if(location.pathname==='/panel/'){
 let seen
 async function sync(){
  try{
   const res=await fetch('/screen',{cache:'no-store'})
   if(res.ok){
    const state=await res.json()
    if(state.event!==seen && (seen!==undefined||state.page!==0)){
     if(state.research)review(state)
     else if(state.food && state.food.status!=="demo") openFood(state.food)
     else show(state.page)
    }
    seen=state.event
   }
  }catch{}
  setTimeout(sync,650)
 }
 sync()
}
