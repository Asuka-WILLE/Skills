/* Plain SVG factories. All coordinates in plate units. */
globalThis.Eva = (() => {
const ink='#030303', orange='#ff921b', green='#55f4ac', red='#f20836', blue='#58a0dc'
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('')
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const group=(tf,inner)=>`<g transform="${tf}">${inner}</g>`
const box=(x,y,w,h,c='none',s='none',b=1,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}" stroke="${s}" stroke-width="${b}"/>`
const path=(d,c,s='none',b=1)=>`<path d="${d}" fill="${c}" stroke="${s}" stroke-width="${b}"/>`
const line=(d,s=orange,b=1)=>path(d,'none',s,b)
const label=(x,y,w,h,t,c=orange,font='latin',weight=700)=>`<text class="${font}" x="${x}" y="${y}" font-size="${h}" font-weight="${weight}" textLength="${w}" lengthAdjust="spacingAndGlyphs" fill="${c}">${esc(t)}</text>`
const jp=(x,y,w,h,t,c=orange)=>label(x,y,w,h,t,c,'jp',800)
const ticks=(x,y,n,step,c=orange)=>seq(n,i=>line(`M${x+i*step} ${y}v${i%10?i%5?3:6:12}`,c))
function vote({title='提訴',decision='決議',code='239',status='否決',colors=[blue,blue,'#b00608'],names=['DELTA・3','CENTRAL・2','ALPHA・1'],details=['FILE : CORE_SYS','EXTENTION : 4088','EX_MODE : OFF','PRIORITY : AAA']}={}){
 const ribbon=(x,w,t)=>seq(4,i=>line(`M${x} ${23+i*2}h${w}M${x} ${89+i*2}h${w}`,'#136050'))+jp(x+12,80,w-24,55,t,'#f5791c')
 return group('translate(28 -34) skewY(9) skewX(-4) scale(1.03 1.03)',
 box(-9,-4,700,424,'none','#94371f',2)+ribbon(2,231,title)+ribbon(462,215,decision)+
 label(17,126,198,35,'CODE : '+code)+details.map((v,i)=>label(48,146+17*i,Math.min(175,v.length*11),17,v)).join('')+
 box(515,142,145,55,'none',colors[2],3)+box(519,146,137,47,'none',colors[2])+jp(527,186,120,38,status,colors[2])+
 line('M134 309L345 141L558 309Z','#eb6d08',9)+
 path('M5 227H175L289 304V396H5Z',colors[0],'#ae5537',2)+
 path('M235 21H460V215L397 265H301L235 215Z',colors[1],'#ae5537',2)+
 path('M405 304L506 227H678V396H405Z',colors[2],'#ae5537',2)+
 label(47,333,205,39,names[0],ink)+label(243,199,208,41,names[1],ink)+label(422,333,238,38,names[2],ink)+label(303,295,92,29,'CORE',orange,'roman'))
}
function digit(n,c){
 const h='M3 5L8 0H39L44 5L39 10H8Z',v='M0 8L5 13V61L0 66L-5 61V13Z'

 return seq(7,i=>group(i===0?'':i===3?'translate(0 132)':i===6?'translate(0 66)':`translate(${i<3?42:5} ${i===2||i===4?66:0})`,path(i%3===0?h:v,['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg'][n].includes('abcdefg'[i])?c:'#180909')))
}
function clock({cs=29987,caption='活動限界まで',source='内部',power='INTERNAL',mode=3,skin='tv'}={}){
 cs=Math.max(0,Math.min(59999,Math.floor(cs)))
 const digits=Math.floor(cs/6000)+String(Math.floor(cs/100)%60).padStart(2,'0')+String(cs%100).padStart(2,'0')
 const c=cs<1000?'#ff3013':skin==='fan'?'#f0eeff':'#ff9f16'
 const rail=skin==='fan'?['#ee368d','#4b2ced','#261676']:['#ba7237','#b4bf11','#24661c']
 return `<defs><linearGradient id="rail-${skin==="fan"?1:0}"><stop stop-color="${rail[0]}"/><stop offset=".42" stop-color="${rail[1]}"/><stop offset="1" stop-color="${rail[2]}"/></linearGradient></defs>`+
 group('matrix(.91 -.035 .41 .86 -69 130)',
 path('M-60 19L950 -348V-230L73 69V312H650V384H64L0 456Z',skin==='fan'?'url(#rail-1)':'url(#rail-0)')+
 group('translate(5 90) skewY(-19)',ticks(65,-9,150,6,'#fff9ac')+box(62,-4,150,48,ink)+jp(69,32,136,36,caption,c)+label(214,32,186,24,'ACTIVE TIME REMAINING:',c))+
 group('translate(93 51) scale(1.36 1.72)',seq(5,i=>group(`translate(${[0,66,119,184,237][i]} 142) scale(1 ${[.77,.9,1.04,.85,.93][i]}) translate(0 -142)`,digit(digits[i],c)))+
 [54,172].map(x=>box(x,51,7,10,c,'none',0,2)+box(x,97,7,10,c,'none',0,2)).join(''))+
 group('translate(0 120) skewY(-19)',box(496,14,234,121,ink,c,2)+jp(506,95,147,79,source,c)+label(506,128,143,34,power,c,'latin',500)+
 seq(3,i=>path(`M${682+i*16} 24h11l-26 100h-11Z`,'#ed260e'))+
 box(496,140,234,70,ink,c)+jp(502,181,220,36,'主電源供給システム',c)+label(504,203,215,21,'MAIN ENERGY SUPPLY SYSTEM',c))+
 line('M77 311H950',c,2)+['STOP','SLOW','NORMAL','RACING'].map((s,i)=>box(118+122*i,317,108,43,ink,c)+label(125+122*i,338,93,21,s,c)+box(120+122*i,342,104,16,i===mode?'#ff280a':'#291012')).join('')+ticks(84,368,100,6,'#aba872'))
}
function border({limits=[12,5,0],tags=['A','D','C'],mark='BORDER · LINE'}={}){
 return seq(3,j=>group(`translate(${60+j*245} 0)`,line('M18 -30V550M168 -30V550','#bc622a',2)+seq(12,i=>{
 const y=i*65-75, edge=i===limits[j], live=i<limits[j]
 return group(`translate(0 ${y})`,label(-34,j===2?-79:15,30,16,tags[j]+(i+20))+
 group(j===2?'translate(0 -94) scale(.76 1)':'',group(j===2?'skewY(27)':'skewY(-27)',
 box(0,0,186,40,live?green:edge?'#ce1011':'#94030b')+box(0,0,29,14,'#e99132')+
 (edge?label(11,31,164,32,mark,'#ffbc60')+seq(4,k=>line('M0 '+k*10+'l9 8M176 '+k*10+'l9 8','#ffc04e',4)):'')))+
 (edge?group(j===2?'translate(0 -94)':'',line('M-25 31H-10V60H-25V128','#8e080e',6)):''))
 })))
}
function verdict({header='SPECTRUM : BLUE',subject='SECTOR 17',result='IDENTIFIED',footer='CORE - 1・2・3',bits='010011101101010011101001001010010011101001011101101001010101101000011'}={}){
 return group('rotate(-15 352 240)',seq(4,i=>label(-55,i*20-6,820,22,bits,orange))+
 line('M-100 65H810M-100 148H810M-100 455H810',orange,7)+
 label(30,136,591,83,header)+label(24,290,650,165,subject)+
 box(139,304,506,106,'none',red,7,10)+label(147,398,490,112,result,red)+label(275,446,235,35,footer)+label(-50,480,830,22,bits))
}
function warning({head='WARNING',word='REFUSED',system='LINK STATUS',id='TX-00'}={}){
 const c='#390205'
 return box(0,0,704,480,'#200104')+box(0,48,704,385,'#e61b08')+line('M0 98H231M475 98H704M0 410H258M466 410H704',c,27)+
 label(244,121,218,55,head,c)+box(96,144,512,156,'none',c,2)+box(101,149,502,146,'none',c)+
 label(117,276,470,144,word,c)+line('M0 325H704',c,11)+
 path('M0 210L80 145V201L0 266ZM28 300L80 252V300ZM704 210L624 145V201L704 266ZM676 300L624 252V300Z',c)+
 label(201,381,302,54,system,c)+label(274,423,179,44,id,c)
}
function wave({phase=0,readout='+ 0 : 01 : 970',amplitude=131}={}){
 const c='#e9d1c8'
 return line('M0 60H704M0 416H704',c,3)+label(535,42,157,26,readout,c,'mono',400)+
 seq(12,i=>label(32+i*62,450,15,14,i-5,c))+ticks(8,421,112,6.2,c)+
 seq(12,i=>line(`M${114+i%4*149} ${86+Math.floor(i/4)*144}h18m-9 -9v18`,c,1.3))+
 group('translate(92 64) rotate(90)',ticks(0,0,88,4,c))+
 '<g style="mix-blend-mode:screen" fill="none">'+seq(42,i=>{
 const pts=seq(142,k=>``+(k?'L':'M')+k*5+' '+(232+amplitude*Math.sin(k*.048+phase+(i%14)*.145+Math.floor(i/14)*.346+.95)).toFixed(1))
 return `<path d="${pts}" stroke="${['#4554cb','#b1539c','#da4533'][Math.floor(i/14)]}" stroke-width="3.4" opacity=".56"/><path d="${pts}" stroke="#ffd5bd" stroke-dasharray="5 17" opacity=".55"/>`
 })+'</g>'
}
function psych({heading='PSYCHOGRAPHIC DISPLAY',sub='Phase 4',name='CHANNEL A  /  SUBJECT 02',phase=0}={}){
 return box(17,25,254,51,'none',orange,3,6)+label(22,68,243,45,heading)+label(282,48,97,28,sub)+label(282,74,398,29,name)+
 line('M0 85H704M0 446H704',orange,3)+ticks(0,450,140,5)+
 seq(11,i=>label(24+64*i,476,24,15,(i-5)*10))+seq(10,i=>label(36,400-i*31,76,15,'LINK  A-'+(i+1))+
 line(`M0 ${408-i*31}H260q18 0 25 14L404 437`,'#ffdc98',1.6))+
 seq(9,j=>line(seq(250,i=>{
 let t=i/249,a=t*13+j*2+phase
 return (i?'L':'M')+(404+Math.pow(t,.72)*(167+142*Math.sin(a)+38*Math.sin(5*a))).toFixed(1)+' '+(437-Math.pow(t,.72)*(180+149*Math.cos(1.32*a)+29*Math.sin(6*a))).toFixed(1)
 }),['#f3c574','#fff2b4','#ad6b3e'][j%3],1.55))
}
function route({active=-1,bus='RELAY',rows=[6,6,9,9,8,6,7,5]}={}){
 const c='#686264'
 return box(0,0,1200,504,'#030303')+box(72,63,1050,372,'#1e1a1b')+
 seq(2,i=>ticks(80,i?436:57,130,8,'#403d3b')+seq(13,k=>label(79+80*k,i?458:55,18,6,'R.'+k,c)))+
 seq(8,j=>{
 let x=100+126*j,dir=j%2?1:-1,dy=[0,0,-40,-40,-49,8,14,14][j]
 return group(`translate(${x} ${176+dy})`,seq(rows[j],i=>{
 const y=i*29, col=j===active?'#efa33a':c
 return line(`M-12 ${y-dir*29}L7 ${y-dir*16}L60 ${y+dir*16}L79 ${y+dir*29}H114`,col,.75)+
 group(`translate(33 ${y}) rotate(${dir*32})`,box(-31,-4,62,8,col,'none',0,3)+
 seq(3,k=>box(-26+k*18,-5,14,10,'#4a4847',col,.8,2)+box(-23+k*18,-3,6,4,'#282528')))+
 label(80,y+dir*29-2,26,5,bus+' '+j+i,col)
 })+line(`M-12 ${-dir*29}V${226-dy-j*5}h61`,c,.7))
 })
}
const plates={vote,clock,border,verdict,warning,wave,psych,route}
function draw(kind,options={}){
 if(!Object.hasOwn(plates,kind))throw Error('Unknown instrument')
 const size=kind==='route'?'1200 504':'704 480'
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size}" role="img" aria-label="${esc(options.alt||kind).replaceAll('"','&quot;')}"><rect width="100%" height="100%" fill="${ink}"/>${plates[kind](options)}</svg>`
}
return {draw,plates,label,jp,box,line,path,group,ticks,digit}
})()

