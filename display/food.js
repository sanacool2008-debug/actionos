const simulationQR=["111111101010111110111101101111111", "100000100101011100100110001000001", "101110100011010010011101001011101", "101110100000011000110011101011101", "101110101101000111001101001011101", "100000101101010011010100101000001", "111111101010101010101010101111111", "000000000101110010011101100000000", "011111110111010011110010100110001", "100000000110110111101101010000111", "101100111001011111000110000011010", "001001000011010101100110000011110", "001110101000010100001011010111000", "010101011111101001100011001100001", "101101100001011001101010000101110", "111101000101001011000111011001110", "110010100011101010000011100100000", "011000001000100000110101001001101", "011001110100000101100000011110110", "110101001010001010111100011011100", "110100100101110000110000110010000", "110011011010111010001001011001000", "100111100010011100110010100111110", "101000010111001011111100100011100", "101000110101110000010010111110001", "000000001011011110110000100010011", "111111101111100101101011101011110", "100000101111001110000101100011100", "101110101111110001110100111110000", "101110101101010010100000110111101", "101110101110100110100111101001100", "100000101010000001000100000011100", "111111100000001110101010101010010"];
const food=document.querySelector('#food')
let latestMenu, lastFood, pendingFood=false
const rupees=p=>'₹'+(p/100).toLocaleString('en-IN',{minimumFractionDigits:p%100?2:0})
function closeFood(){food.hidden=true;food.replaceChildren()}
function foodNode(parent,tag,text,cls){
 const el=document.createElement(tag)
 if(text!==undefined)el.textContent=text
 if(cls)el.className=cls
 parent.append(el)
 return el
}
function action(parent,text,fn,cls){
 const btn=foodNode(parent,'button',text,cls)
 btn.onclick=fn
 return btn
}
function foodView(title,tag){
 document.querySelector('main').className='inner'
 document.querySelector('section').replaceChildren()
 food.hidden=false
 food.replaceChildren()
 const head=foodNode(food,'header',title)
 foodNode(head,'span',tag)
}
async function findDish(text){
 if(pendingFood||!text.trim())return
 pendingFood=true
 openFood({status:'loading',query:text,items:[]})
 try{
  const res=await fetch('/menu',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:text.trim()})})
  if(!res.ok)throw Error()
  const state=await res.json()
  if(state&& !food.hidden && food.querySelector('input:disabled'))openFood(state.food)
 }catch{if(!food.hidden)openFood({status:'unavailable',items:[]})}
 finally{pendingFood=false}
}
function openFood(data=latestMenu||{status:'start',items:[]} ,offset=0){
 const busy=data.status==='loading'
 if(!busy)latestMenu=data
 const items=data.items
 foodView('Zomato',window.guestDemo?'SAMPLE MENU  /  SIMULATION':items.length?'LIVE MENU   /   '+items.length+' OPTIONS':'FOOD SEARCH')
 const form=foodNode(food,'form')
 const input=foodNode(form,'input')
 input.type='search';input.placeholder='Search for a dish';input.maxLength=100
 input.value=data.query||'';input.disabled=busy
 form.onsubmit=e=>{e.preventDefault();findDish(input.value)}
 action(form,'Search',null,'gold').disabled=busy
 const list=foodNode(food,'div',undefined,'scroll')
 list.tabIndex=0
 const messages={start:'Search for a dish or pick a favourite.',empty:'No priced dishes found. Try a different search.',loading:'Finding nearby dishes…',token:'Add your Zomato token in Connect.',unavailable:'Zomato is unavailable. Check your connection or token.'}
 if(!items.length){
  foodNode(list,'p',messages[data.status]||'Try another search.')
  if(!busy)for(const name of ['Masala Dosa','Idli','Veg Biryani','Pongal']){
   action(list,name,()=>findDish(name)).style.marginRight='10px'
  }
 }
 items.forEach((item,i)=>{
  const row=action(list,'',()=>window.guestDemo?guestDemo.add(item):bill(item,0,list.scrollTop),'meal')
  foodNode(row,'span',String(i+1).padStart(2,'0'),'num')
  const name=foodNode(row,'strong',item.dish)
  foodNode(name,'small',restaurantInfo(item))
  foodNode(row,'span',rupees(item.paise)+'   ›','price')
 })
 list.scrollTop=offset
 const footer=foodNode(food,'footer')
 action(footer,'Home',()=>show(0))
 foodNode(footer,'span','Demo checkout only   ·   No order will be sent')
 if(window.guestDemo)action(footer,guestDemo.cartLabel(),guestDemo.cart,'gold')
 else action(footer,'Sample menu',()=>show(4))
}
function restaurantInfo(item){
 return [item.rating && item.rating+'/5',item.store,item.eta].filter(Boolean).join('   ·   ')
}
function bill(item,step,offset){
 foodView(['Review your meal','Demo QR','Simulation complete'][step],'NO LIVE PAYMENT')
 const list=foodNode(food,'div',undefined,'scroll')
 const card=foodNode(list,'div',undefined,'bill')
 const info=foodNode(card,'div')
 foodNode(info,'h2',item.dish)
 foodNode(info,'p',restaurantInfo(item),'tip')
 for(const [label,value] of [['Item price',item.paise],['Simulated delivery',3000],['Demo total',item.paise+3000]]){
  foodNode(foodNode(info,'p',label),'b',rupees(value))
 }
 foodNode(info,'p',step===2?'No payment or order was sent.':'One serving. Taxes and offers excluded.')
 if(step===1){
  const canvas=foodNode(card,'canvas',undefined,'qr')
  canvas.width=canvas.height=246
  const ctx=canvas.getContext('2d')
  ctx.fillStyle='white';ctx.fillRect(0,0,246,246);ctx.fillStyle='black'
  simulationQR.forEach((r,y)=>[...r].forEach((b,x)=>{if(b==='1')ctx.fillRect((x+4)*6,(y+4)*6,6,6)}))
 }
 const footer=foodNode(food,'footer')
 action(footer,step===2?'Done':'Cancel',()=>show(0))
 action(footer,'Back to menu',()=>openFood(latestMenu,offset))
 if(step<2)action(footer,step?'Simulate payment':'Show demo QR',()=>bill(item,step+1,offset),'gold')
}
