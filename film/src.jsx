import React from 'react'
import {AbsoluteFill, Audio, Composition, Img, staticFile, registerRoot, useCurrentFrame} from 'remotion'
import timeline from './scenes.json'
const ink='#181c20',paper='#f4efdf',yellow='#ffd32d',red='#f45137',mint='#80ddbb',blue='#233ccb'
const pos=(left,top,width,height)=>({position:'absolute',left,top,width,height})
const heavy='Impact, "Arial Black",sans-serif', serif='Georgia,serif',mono='Consolas,monospace'
const clamp=x=>Math.min(1,Math.max(0,x))
const ease=x=>1-(1-clamp(x))**3
const strip=(color=yellow)=>({display:'inline-block',background:color,color:ink,padding:'3px 19px 8px',lineHeight:1.02})
const seq=n=>Array.from({length:n},(_,i)=>i)
const rot=a=>'rotate('+a+'deg)'
const shadow='10px 14px 0 #16191d'
function Text({x,y,s=55,w=1600,c=ink,font=heavy,style={},children}){
 return <div style={{...pos(x,y,w),fontFamily:font,fontSize:s,lineHeight:1.03,color:c,...style}}>{children}</div>
}
function Tag({x,y,children,c=ink,s=30}){
 return <Text x={x} y={y} font={mono} s={s} c={c} style={{fontWeight:700,letterSpacing:2}}>{children}</Text>
}
function Reveal({t,d=0,children,x=0,y=80,a=0}){
 const u=ease((t-d)*2.6)
 return <AbsoluteFill style={{opacity:u,transform:'translate('+((1-u)*x)+'px,'+((1-u)*y)+'px) '+rot((1-u)*a)}}>{children}</AbsoluteFill>
}
function Sheet({x,y,w,h,angle=0,bg=paper,children,style={}}){
 return <div style={{...pos(x,y,w,h),background:bg,boxShadow:shadow,border:'4px solid '+ink,transform:rot(angle),...style}}>{children}</div>
}
function Disc({x,y,r,bg=yellow,children}){
 return <div style={{...pos(x,y,r,r),borderRadius:'50%',background:bg}}>{children}</div>
}
function Clock({t,x,y,r=660}){
 return <Disc x={x} y={y} r={r} bg={paper}><svg viewBox="0 0 660 660">
  <circle cx="330" cy="330" r="316" fill="none" stroke={ink} strokeWidth="24"/>
  {seq(60).map(i=><path key={i} d={'M330 38v'+(i%5?15:38)} stroke={ink} strokeWidth={i%5?4:12} transform={'rotate('+i*6+' 330 330)'}/>)}
  {[12,3,6,9].map((n,i)=><text key={n} x={330+208*Math.sin(i*Math.PI/2)} y={355-208*Math.cos(i*Math.PI/2)} textAnchor="middle" fontFamily={heavy} fontSize="72">{n}</text>)}
  {[225+t*3,28+t*36,t*151].map((a,i)=><path key={i} d={'M330 355V'+[178,98,58][i]} stroke={i===2?red:ink} strokeWidth={[29,16,7][i]} transform={'rotate('+a+' 330 330)'}/>)}
  <circle cx="330" cy="330" r="17" fill={red}/></svg></Disc>
}
function Clip({x,y,d,t,angle,n,head}){
 return <Reveal t={t} d={d} y={-390} a={-6}><Sheet x={x} y={y} w={570} h={355} angle={angle} bg="#fffefa">
 <Tag x={28} y={25} s={23}>DAILY DISPATCH     /     0{n}</Tag>
 <Text x={26} y={70} s={52} font={serif} w={535} style={{fontWeight:700}}>{head}</Text>
 <div style={{...pos(30,207,177,109),background:'repeating-linear-gradient(45deg,#282c31 0px 5px,#c6c3b9 6px 8px)'}}/>
 {seq(6).map(i=><div key={i} style={{...pos(230,208+i*19,295-(i%3)*22,7),background:ink}}/>)}</Sheet></Reveal>
}
function Wave({x,y,t,color=ink}){
 return <div style={{...pos(x,y,680,235),display:'flex',alignItems:'center',gap:8}}>{seq(44).map(i=><div key={i} style={{width:8,borderRadius:6,background:color,height:12+Math.sin(i*.073)**2*(40+175*Math.abs(Math.sin(i*1.53+t*7)*Math.cos(i*.17+t*2)))}}/>)}</div>
}
function Editor({t,filled=false}){
 const str='What caught my attention this morning'
 return <Sheet x={1030} y={167} w={690} h={610} angle={-3+Math.sin(t)*.6} bg="#fffefa">
 <div style={{...pos(0,0,682,83),background:ink}}/>
 {seq(3).map(i=><Disc key={i} x={25+i*34} y={27} r={20} bg={[red,yellow,mint][i]}/>)}
 <Tag x={430} y={25} c={paper} s={27}>NEW POST</Tag>
 <Text x={50} y={135} font={serif} s={55} w={590}>{filled?str.slice(0,Math.round(ease(t/2)*str.length)):' '}<b style={{opacity:Math.floor(t*2)%2,color:blue}}>|</b></Text>
 {filled?seq(5).map(i=><div key={i} style={{...pos(52,300+i*34,(i===4?350:560)*ease((t-1-i*.2)*2),13),background:'#c5c5be'}}/>):null}
 <Tag x={52} y={526} s={26}>{filled?'DRAFT   /   PRIVATE':'0 WORDS'}</Tag></Sheet>
}
function Device({t}){
 return <div style={{...pos(470,207,1100,672),borderRadius:46,background:ink,padding:38,transform:rot(-4+t*.48),boxShadow:'0 22px 0 #545351,0 45px 50px #160e0844'}}>
 <Img src={staticFile('home.png')} style={{width:1024,height:600,borderRadius:14}}/></div>
}
function Bowl({t}){
 return <div style={{...pos(1020,130,760,760),transform:rot(t*2)}}>
 <svg viewBox="0 0 760 760"><circle cx="380" cy="380" r="370" fill={ink}/><circle cx="370" cy="365" r="355" fill="#fffdf3" stroke={ink} strokeWidth={6}/><circle cx="370" cy="365" r="309" fill="#f4be18" stroke={ink} strokeWidth="5"/>
 {seq(460).map(i=>{const a=i*2.4,r=288*Math.sqrt(i/460);return <ellipse key={i} cx={370+Math.cos(a)*r} cy={365+Math.sin(a)*r} rx={i%13?13:7} ry={i%13?5:7} fill={i%13?['#ffe078','#f6ac14','#fff2b8'][i%3]:ink} transform={'rotate('+(i*79)+' '+(370+Math.cos(a)*r)+' '+(365+Math.sin(a)*r)+')'}/>})}
 {seq(13).map(i=><path key={i} d="M320 185Q380 112 425 166Q377 219 320 185" fill="#23563e" transform={'rotate('+i*137+' 370 365) translate(0 '+(i%4)*38+')'}/>)}
 <g transform="translate(499 475) rotate(-24)"><circle r="107" fill={yellow} stroke="#fff9cd" strokeWidth="16"/>{seq(8).map(i=><path key={i} d="M0 0V-101" stroke="#fff9cd" strokeWidth="8" transform={'rotate('+45*i+')'}/>)}</g></svg></div>
}
function Map({t}){
 return <Sheet x={890} y={134} w={876} h={690} angle={-3} bg="#dfdbc8">
 <svg viewBox="0 0 870 680">
 <path d="M0 310C360 580 570 125 870 190" stroke="#86c8e4" fill="none" strokeWidth="85"/>
 {seq(24).map(i=><path d={i%2?'M0 '+i*30+'L870 '+(i*31-165):'M'+i*38+' 0l140 680'} key={i} stroke="#fffdf2" strokeWidth={i%4?11:24}/>)}
 <path d="M190 583L165 458 444 401 410 250 721 182" pathLength="1" strokeDasharray="1" strokeDashoffset={1-ease((t-2.9)/2.5)} stroke={blue} strokeWidth="26" fill="none" strokeLinejoin="round"/>
 <circle cx="190" cy="583" r="23" stroke="#fff" strokeWidth="8" fill={blue}/>
 <path d="M721 184Q602 57 721 30Q840 57 721 184" fill={red} stroke={ink} strokeWidth="6"/><circle cx="721" cy="89" r="18" fill={paper}/>
 </svg>
 <Tag x={40} y={41}>MADURAI</Tag><Tag x={460} y={612} s={23}>ILLUSTRATIVE ROUTE</Tag></Sheet>
}
function Board({t}){
 return <Sheet x={1110} y={200} w={575} h={681} angle={6-Math.sin(t)*2} bg="#097970" style={{borderRadius:35}}>
 {seq(2).map(j=><div key={j} style={{...pos(j?485:22,51,59,570),background:ink}}>{seq(18).map(i=><Disc key={i} x={20} y={10+i*31} r={18} bg="#c5ad76"/>)}</div>)}
 {seq(10).map(i=><div key={i} style={{...pos(105+i*12,80+i*12,340-i*24,480-i*24),border:'3px solid #e4f5d844'}}/>)}
 <div style={{...pos(205,-15,153,100),background:'#c3c6c5',border:'6px solid '+ink}}/>
 <div style={{...pos(137,176,294,255),background:ink}}/>
 <Text x={168} y={263} s={75} c={paper}>UNO Q</Text>
 <Tag x={132} y={530} c={paper} s={32}>ARDUINO</Tag>
 {seq(4).map(i=><Disc key={i} x={130+55*i} y={480} r={21} bg={Math.floor(t*5)%4===i?yellow:'#193f36'}/>)}</Sheet>
}
const chapters=['THE BLANK PAGE','THE DETOUR','THE PATTERN','RESOLUTION 05','THE REQUEST','RESEARCH','CONTEXT','THE DRAFT','KITCHEN','FOOD SEARCH','MAPS','THE DECISION','THE HARDWARE','LANGUAGE','THE PAYOFF','LIVE DEMO']
const colors=[paper,yellow,ink,yellow,ink,paper,blue,paper,mint,paper,yellow,ink,paper,blue,paper,ink]
function Slide({i,t}){
 const dark=[2,4,6,11,13,15].includes(i),fg=dark?paper:ink,accent=dark?yellow:red
 const title=(first,second,third=null,size=139)=> <><Reveal t={t}><Text x={107} y={233} s={size} c={fg}>{first}</Text></Reveal><Reveal t={t} d={.24}><Text x={107} y={243+size} s={size} c={accent}>{second}</Text></Reveal>{third&&<Reveal t={t} d={1.3}><Text x={112} y={300+size*2} s={48} font={serif} w={770} c={fg} style={{lineHeight:1.2,fontStyle:'italic'}}>{third}</Text></Reveal>}</>
 switch(i){
 case 0:return <><Disc x={914} y={67} r={895} bg={yellow}/><Editor t={t}/>{title('ONE SMALL','TASK.','Write a post before breakfast.')}<Reveal t={t} d={3.5} x={-90} y={0}><Tag x={115} y={763}>07:00  /  TODAY</Tag></Reveal></>
 case 1:return <><Clock x={86} y={139} r={720} t={t}/>{['One more story','Related reading','Another update'].map((head,j)=><Clip key={j} x={883+148*j} y={138+156*j} d={j*.75} t={t} n={j+1} head={head} angle={[-7,4,-3][j]}/>)}<Reveal t={t} d={3.65} a={7}><Disc x={1540} y={375} r={160} bg={red}><Text x={52} y={28} s={90} c={paper}>1</Text></Disc></Reveal><Reveal t={t} d={5.5}><Text x={240} y={567} s={144} style={{transform:rot(-5)}}><span style={{...strip(ink),color:paper}}>STILL 0 WORDS.</span></Text></Reveal></>
 case 2:return <><Text x={105} y={166} s={113} c={paper}>THE FIRST STEP</Text><svg style={pos(0,0,1920,1080)}><path d="M135 505 H570 Q830 505 835 345 Q845 195 1020 302 C1240 490 698 750 1250 740 C1740 740 1330 162 1200 513 Q1100 840 1760 473" fill="none" stroke={yellow} strokeWidth="18" strokeLinecap="round" pathLength="1" strokeDasharray="1" strokeDashoffset={1-clamp((t-.3)/5.4)}/></svg><Disc x={112} y={477} r={56} bg={mint}/><Tag x={114} y={590} c={paper}>START</Tag><Reveal t={t} d={4.5}><Text x={188} y={665} s={80} font={serif} c={paper} style={{fontStyle:'italic'}}>…and the detours.</Text></Reveal><Disc x={1727} y={437} r={68} bg={red}/></>
 case 3:return t<5.7?<><Text x={80} y={80} s={850} c="#ecb408">05</Text><Reveal t={t}><Text x={298} y={220} s={212}>STOP</Text></Reveal><Reveal t={t} d={1.8}><Text x={230} y={441} s={166} style={{transform:rot(-2)}}><span style={{...strip(ink),color:paper}}>PROCRASTINATING</span></Text></Reveal><Tag x={1130} y={756}>SARVAM YEAR-END HACKATHON</Tag></>:<><Device t={t}/><Text x={112} y={345} s={179} style={{transform:rot(-4)}}><span style={{...strip(ink),color:paper}}>Action<span style={{color:yellow}}>OS</span></span></Text></>
 case 4:return <><Wave x={103} y={470} t={t} color={yellow}/><Tag x={106} y={345} c={mint}>07:05  /  ASK APARNA</Tag><Reveal t={t} d={1.35}><Text x={858} y={202} s={107} font={serif} w={910} c={paper} style={{lineHeight:1.15}}>“What’s<br/>happening in<br/>the <i style={{color:yellow}}>world</i><br/>today?”</Text></Reveal></>
 case 5:return <>{[0,1,2].map(j=><Clip key={j} x={125+j*97} y={148+j*160} d={.2+j*.45} t={t} n={j+1} head={['World news','Economy','Science'][j]} angle={[-3,5,-2][j]}/>)}<Reveal t={t} d={2.2} x={150}><Text x={1040} y={223} s={119}>ONE SHORT<br/><span style={strip()}>BRIEFING.</span></Text><Wave x={1035} y={524} t={t}/></Reveal></>
 case 6:return <><Tag x={114} y={198} c={mint}>FOLLOW-UP  /  02</Tag><Text x={105} y={282} s={130} font={serif} c={paper} w={1730} style={{lineHeight:1.18}}>“Turn <span style={t>1.05?strip():{}}>that</span> into a<br/>LinkedIn post.”</Text><Reveal t={t} d={3.6}><svg style={pos(0,0,1920,1080)}><path d="M525 609 Q640 760 970 710" stroke={yellow} strokeWidth={9} fill="none"/><path d="M937 682l40 26-32 42" stroke={yellow} fill="none" strokeWidth={9}/></svg><Text x={1024} y={625} w={730} s={68} c={yellow}>THE SAME SOURCES<br/>FROM THE BRIEFING</Text></Reveal></>
 case 7:return <><Editor t={t} filled/>{title('MY POST.','MY CALL.')} {['Review','Edit','Discard'].map((txt,j)=><Reveal key={j} t={t} d={2.8+j*.6}><Text x={113+j*264} y={662} s={52} font={serif}><span style={strip(j===1?mint:yellow)}>{txt}</span></Text></Reveal>)}</>
 case 8:return <><Bowl t={t}/><Text x={109} y={166} s={134}>LEMON RICE</Text><Text x={112} y={321} s={71} font={serif} style={{fontStyle:'italic'}}>For four, please.</Text>{['Cooked rice','Lemons','Mustard seeds'].map((v,j)=><Reveal key={j} t={t} d={2.6+j*.55}><Sheet x={123} y={474+116*j} w={698} h={92} angle={j-1}><Text x={20} y={14} s={49} font={serif}><b style={{color:blue}}>{t>4.4+j*.65?'✓':'□'}</b>　{v}</Text></Sheet></Reveal>)}</>
 case 9:return <>{title('DOSA','UNDER ₹100','Filter the menu by price.',130)}<Sheet x={1005} y={163} w={706} h={637} angle={3} bg="#fffefa"><Tag x={44} y={64}>SAMPLE MENU     /     INR</Tag>{[['Masala dosa',95],['Onion dosa',125],['Rava dosa',80]].map(([v,p],j)=><div key={j} style={{...pos(30,171+j*128,636,98),padding:14,background:t>3.5&&p<100?mint:'transparent',font:'48px '+serif}}>{v}<b style={{float:'right'}}>{p}</b>{p>100&&<div style={{...pos(0,50,630*ease((t-3.4)*2),8),background:red,transform:rot(-4)}}/>}</div>)}<Tag x={43} y={553} s={24}>NO ORDER PLACED</Tag></Sheet></>
 case 10:return <><Map t={t}/>{title('CHECK IT.','TAP GO.',null,138)}<Reveal t={t} d={2.65}><Text x={110} y={600} s={73} font={mono}><span style={{...strip(ink),color:paper}}>GO →</span></Text></Reveal></>
 case 11:return <><Text x={108} y={157} s={116} c={paper}>FROM VOICE TO ACTION</Text>{[['01','SPEECH','Sarvam Saaras'],['02','INTENT','Sarvam 105B'],['03','DETAILS','Dish + budget']].map(([n,h,v],j)=><Reveal key={j} t={t} d={[.6,2.8,5.25][j]} x={140} y={0}><Sheet x={108+j*581} y={371} w={531} h={383} bg={[mint,yellow,paper][j]} angle={j-1}><Tag x={35} y={47}>{n}</Tag><Text x={30} y={115} s={97}>{h}</Text><Text x={34} y={269} s={44} font={serif}>{v}</Text></Sheet></Reveal>)}</>
 case 12:return <><Board t={t}/><Text x={106} y={178} s={122}>ARDUINO UNO Q</Text>{[['Agent','Selects a service'],['Touchscreen','Shows the result'],['Sarvam Bulbul','Speaks the reply']].map(([a,b],j)=><Reveal key={j} t={t} d={[.65,4.95,7.55][j]}><Text x={112} y={373+154*j} s={64}><span style={strip([yellow,mint,yellow][j])}>{a}</span></Text><Tag x={133} y={458+154*j} s={29}>{b}</Tag></Reveal>)}</>
 case 13:return <>{[['ENGLISH','Show me the route.'],['TAMIL','வழி காட்டு.'],['TANGLISH','Chennai ku route sollu.']].map(([label,val],j)=><Reveal key={j} t={t} d={[0,1.3,2.5][j]} x={-160} y={0}><Tag x={127} y={256+192*j} c={mint}>{label}</Tag><Text x={436} y={209+j*192} c={paper} s={102} w={1350} font={j===1?'Nirmala UI':serif}>{val}</Text></Reveal>)}<Reveal t={t} d={4.85}><Tag x={440} y={811} c={yellow}>FOLLOW-UP  /  SAME CONVERSATION</Tag></Reveal></>
 case 14:return <><Disc x={915} y={75} r={875} bg={mint}/><Editor filled t={t*1.45}/>{title('A DRAFT','IS READY.','What do I want to say?')}</>
 default:return <><AbsoluteFill style={{opacity:.29}}><Img style={{width:'100%',height:'100%',objectFit:'cover'}} src={staticFile('madurai.webp')}/></AbsoluteFill><Reveal t={t}><Text x={112} y={220} s={235} c={paper}>Action<span style={{color:yellow}}>OS</span></Text></Reveal><Reveal t={t} d={2.45}><Text x={120} y={533} s={101}><span style={strip()}>LIVE HARDWARE DEMONSTRATION</span></Text><Tag x={127} y={734} c={paper}>ARDUINO UNO Q   ×   SARVAM AI</Tag></Reveal></>
 }
}
function Film({captions=true}){
 const frame=useCurrentFrame(),time=frame/30
 const i=timeline.findLastIndex(a=>a.start<=time),scene=timeline[i],t=time-scene.start
 const dark=[2,4,6,11,13,15].includes(i),fg=dark?paper:ink
 const sub=scene.lines.find(([a,b])=>time>=a&&time<b)
 return <AbsoluteFill style={{background:colors[i],overflow:'hidden',fontFamily:'Arial'}}>
 <Audio src={staticFile('mix.m4a')}/>
 <AbsoluteFill style={{transform:'scale('+(1+.018*t/scene.dur)+')'}}><Slide i={i} t={t}/></AbsoluteFill>
 <div style={{...pos(108,58,1704,48),borderBottom:'3px solid '+fg,font:'bold 26px '+mono,color:fg,letterSpacing:3}}>ACTIONOS　/　RESOLUTION 05<span style={{float:'right'}}>{String(i+1).padStart(2,'0')}　{chapters[i]}</span></div>
 <Img style={{...pos(0,0,1920,1080),opacity:.087}} src={staticFile('grain.jpg')}/>
 {captions&&sub&&<div style={{...pos(0,925,1920),textAlign:'center',fontSize:45,fontWeight:600}}><span style={{display:'inline-block',color:'white',background:'#111419f5',padding:'12px 24px 15px'}}>{sub[2]}</span></div>}
 {i>0&&t<.225&&<AbsoluteFill style={{background:i===3?red:yellow,transform:'translateX('+100*ease(t/.225)+'%)'}}/>}
 </AbsoluteFill>
}
registerRoot(()=> <Composition id="Resolution05" component={Film} defaultProps={{captions:true}} durationInFrames={3750} fps={30} width={1920} height={1080}/>)
