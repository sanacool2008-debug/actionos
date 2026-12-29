// Served only by backend.src.demo. The desktop panel and firmware do not load this file.
window.guestDemo = (() => {
 const basket = new Map(), orders=[]
 function history(){
  foodView('Recent orders','DEMO ONLY')
  const list=foodNode(food,'div',undefined,'scroll')
  for(const line of orders)foodNode(list,'p',line)
  if(!orders.length)foodNode(list,'p','No simulated orders in this tab yet.')
  action(food,'Home',()=>show(0),'gold')
 }
 const count = () => [...basket.values()].reduce((n,item)=>n+item.qty,0)
 const cartLabel = () => 'Cart ('+count()+')'
 function add(item){
  const row=basket.get(item.dish)||{...item,qty:0}
  row.qty++
  basket.set(item.dish,row)
  cart()
 }
 function cart(){
  foodView('Your cart','SIMULATED CHECKOUT')
  const list=foodNode(food,'div',undefined,'scroll')
  let total=0
  for(const item of basket.values()){
   const row=foodNode(list,'div',undefined,'bill')
   foodNode(row,'div',item.dish+' × '+item.qty+'   ·   '+rupees(item.paise*item.qty))
   total+=item.paise*item.qty
   action(row,'−',()=>{if(--item.qty===0)basket.delete(item.dish);cart()})
   action(row,'+',()=>add(item))
  }
  if(!total)foodNode(list,'p','Choose a dish from the sample menu.')
  const footer=foodNode(food,'footer')
  action(footer,'Back to menu',()=>openFood())
  if(total){
   foodNode(footer,'span','Demo total  '+rupees(total))
   action(footer,'Simulate checkout',()=>{
    orders.unshift([...basket.values()].map(i=>i.dish+' × '+i.qty).join(', ')+' · '+rupees(total))
    basket.clear()
    foodView('Demo complete','NO LIVE PAYMENT')
    foodNode(food,'p','No order was placed and no money was charged.')
    action(food,'Home',()=>show(0),'gold')
   },'gold')
  }
 }
 function edit(state){
  const box=document.querySelector('section article div div')
  const input=document.createElement('textarea')
  input.value=state.research.text
  input.maxLength=1500
  input.style.cssText='width:100%;height:245px;padding:12px;font:20px Segoe UI;color:#fff4da;background:#211727'
  box.replaceChildren(input)
  input.focus()
  const footer=document.querySelector('section article footer')
  const [cancel,save,publish]=footer.children
  publish.remove()
  cancel.textContent='Cancel'
  cancel.onclick=()=>review(state)
  save.textContent='Save draft'
  save.onclick=async()=>{
   if(!input.value.trim())return
   save.disabled=true
   try{
    const res=await fetch('/draft',{method:'POST',headers:{'Content-Type':'application/json'},
     body:JSON.stringify({event:state.event,text:input.value})})
    if(!res.ok)throw Error('Could not save. Reload the demo.')
    review(await res.json())
   }catch(e){save.disabled=false;document.querySelector('#reply').textContent=e.message}
  }
 }
 document.addEventListener('DOMContentLoaded',()=>{
  document.title='ActionOS · Browser demo | Arduino UNO Q'
  document.querySelector('#art header small').textContent='Browser demo'
  const style=document.createElement('style')
  style.textContent=`
    body{overflow:auto;min-height:100dvh;display:grid;align-content:center;justify-items:center;gap:14px;padding:14px}
    #intro{width:min(100%,1024px);font-size:16px;line-height:1.45;color:#f3ddc4}
    #intro strong{color:#ffca7c}
    #stage{position:relative;width:100%;max-width:1024px}
    #console{width:min(100%,940px);min-width:0}
    #console form{display:flex;gap:8px}
    #console input,#console button{font:600 16px 'Segoe UI',sans-serif;border-radius:14px;padding:14px 18px;background:#ffca7c;color:#251625}
    #console input{min-width:0;flex:1;color:#fff4da;background:#251a2a;border:1px solid #735354}
    #console button:disabled{opacity:.55}
    #console #mic{color:#ffe1ab;background:#432c3d}
    #console #mic.live{background:#932d42;color:white}
    #console p{font-size:14px;margin:8px 0;color:#d9c4b4}
    #console #reply{font-size:17px;max-height:110px;overflow:auto;color:#ffdda5;overflow-wrap:anywhere}
    #console audio{width:100%;height:36px}
    @media(max-width:600px){#console form{flex-wrap:wrap}#console input{flex-basis:100%}#console button{flex:1}}
  `
  document.head.append(style)
  const mobile=document.createElement('link')
  mobile.rel='stylesheet'
  mobile.href='demo.css'
  document.head.append(mobile)
  const intro=document.createElement('p')
  intro.id='intro'
  intro.innerHTML='<strong>ActionOS browser demo</strong> · The original ActionOS runs on an <strong>Arduino UNO Q</strong> with custom firmware for its touchscreen and voice controls. Try it here without the hardware. Speak or type a request and watch the display respond.'
  document.body.append(intro)
  const stage=document.createElement('div')
  stage.id='stage'
  stage.append(document.querySelector('main'))
  document.body.append(stage)
  const bar=document.createElement('div')
  bar.id='console'
  bar.innerHTML=`<form><input required maxlength="500" aria-label="Ask Aparna" placeholder="Ask Aparna in English or Tamil"><button>Send</button><button type="button" id="mic">Speak</button></form>
   <p id="reply" role="status">Try “Get me the latest world news” or “Write a LinkedIn post about robotics”.</p>
   <audio controls hidden></audio>
   <p>Food orders and LinkedIn publishing are simulated. Maps start in Madurai. Voice and text use third-party AI services. Avoid private information. <span id="remaining"></span></p>`
  document.body.append(bar)
  window.onresize=()=>{
   const scale=Math.min(stage.clientWidth/1024,Math.max(260,innerHeight-238-intro.offsetHeight)/600)
   document.documentElement.style.setProperty('--zoom',scale)
   stage.style.height=600*scale+'px'
  }
  window.onresize()
  const form=bar.querySelector('form'), input=form.querySelector('input')
  const mic=bar.querySelector('#mic'), reply=bar.querySelector('#reply'), player=bar.querySelector('audio')
  let recorder,timer
  function busy(value){for(const el of form.elements)el.disabled=value}
  async function submit(audio){
   busy(true)
   player.pause()
   player.hidden=true
   reply.textContent='Aparna is working on your request…'
   try{
    const res=await fetch(audio?'/voice':'/ask',{method:'POST',
     headers:{'Content-Type':audio?'audio/webm':'application/json'},
     body:audio||JSON.stringify({text:input.value})})
    const data=await res.json()
    if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Try another request.')
    input.value=''
    reply.textContent=(audio?data.transcript+' — ':'')+data.answer
    if(data.audio){
     player.src='data:audio/wav;base64,'+data.audio
     player.hidden=false
     player.play().catch(()=>{})
    }
   }catch(e){reply.textContent=e.message}
   finally{busy(false)}
  }
  form.onsubmit=e=>{e.preventDefault();if(input.value.trim())submit()}
  mic.onclick=async()=>{
   if(recorder?.state==='recording'){recorder.stop();return}
   busy(true)
   player.pause()
   let stream
   try{
    if(!window.MediaRecorder?.isTypeSupported('audio/webm'))throw Error()
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    recorder=new MediaRecorder(stream,{mimeType:'audio/webm'})
    const chunks=[]
    recorder.ondataavailable=e=>chunks.push(e.data)
    recorder.onstop=()=>{
     clearTimeout(timer)
     stream.getTracks().forEach(track=>track.stop())
     mic.className='';mic.textContent='Speak'
     submit(new Blob(chunks,{type:'audio/webm'}))
    }
    recorder.start()
    mic.disabled=false;mic.className='live';mic.textContent='Stop and send'
    reply.textContent='Listening for up to 15 seconds…'
    timer=setTimeout(()=>{if(recorder.state==='recording')recorder.stop()},15000)
   }catch{
    stream?.getTracks().forEach(track=>track.stop())
    busy(false)
    reply.textContent='Allow microphone access in Chrome or Edge, or type your request.'
   }
  }
 })
 return {cart,cartLabel,add,edit,history}
})()
