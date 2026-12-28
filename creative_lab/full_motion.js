// Continuation of the V3 illustration vocabulary. Every action follows the recorded word clock.
function storyDrawing({cue,t,hit,n,group,path,trace,line,dot,star,heart,palm,twinkle,pt,gold,white,red,dark,aqua,ease,out,ramp}){
 const circle=(x,y,r,fill,edge=dark,w=3)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" stroke="${edge}" stroke-width="${w}"/>`
 const pop=(start,end)=>out(start,end)
 const arc=(d,p,color,w)=>trace(d,p,dark,w+4)+trace(d,p,color,w)
 const check=(x,y,k)=>group(x,y,trace('M-7 0 L-2 5 L7 -6',k,dark,3.5))
 let art=''
 if(cue.key==='thought'){
   // A thought bubble turns into a clock and match cuts to the live clock face.
   const grow=out(3,hit+2),turn=ease(hit, n-7)
   const face=Array.from({length:12},(_,i)=>group(0,0,trace('M0 -30 L0 -26',1,dark,2.3),1,1,i*30)).join('')
   const clock=circle(0,0,36,white,dark,3.5)+face+group(0,0,trace('M0 3 V-16',1,dark,4),1,1,-40+42*turn)+
       group(0,0,trace('M0 5 V-22',1,red,3.5),1,1,33+245*turn)+dot(0,0,4,dark)
   const cloud=path('M-37 43 C-90 59 -93 -13 -57 -14 Q-51 -52 -17 -44 Q11 -75 39 -42 Q72 -45 70 -9 C104 19 77 55 47 44 Q30 62 0 47 Q-23 58 -37 43Z','#173135',gold,3.6)
   art+=line('M32 126 Q70 144 91 111',out(0,10),gold,2.5)
   art+=dot(95,117,4*out(0,6),white)+dot(108,104,7*out(3,10),aqua)
   art+=group(184,73+(1-grow)*14,cloud+clock,grow,grow,-9*(1-grow))
   art+=star(279,45,12,hit-3)+star(262,98,7,hit,white)
 }else if(cue.key==='paths'){
   // None of the three open routes is given a positive or negative label.
   const q=arc('M162 87 C162 60 204 62 201 86 C199 99 180 98 180 112',out(0,hit-4),gold,8)+dot(180,128,5.4*pop(7,13),gold)
   art+=q
   const branches=[
    ['M180 62 C164 34 140 62 109 41 Q95 32 80 40',80,40,aqua],
    ['M180 62 C177 43 197 34 182 16',182,16,gold],
    ['M180 62 C208 39 221 64 246 49 Q261 39 280 45',280,45,white]]
   for(const [i,[d,x,y,c]] of branches.entries()){
     const p=ease(7+i*2,hit+8+i*2)
     art+=line(d,p,c,4)
     if(p>.96)art+=circle(x,y,5+1.1*Math.sin(t*.22+i),dark,c,3)
   }
 }else if(cue.key==='ellipsis'){
   const speech='M153 108 Q112 108 112 71 Q112 35 159 35 H204 Q250 35 250 73 Q250 108 205 108 H190 Q182 121 159 127 L164 108'
   art+=group(0,3*(1-out(0,10)),path(speech,'#273130')+trace(speech,out(0,hit),gold,4),1,1,0,out(-1,6))
   for(let j=0;j<3;j++){
     const p=out(3+j*3,hit+j*3)
     art+=dot(151+j*29,73-4*Math.sin(t*.16-j*.77),8*p,[aqua,white,gold][j])
   }
 }else if(cue.key==='unravel'){
   // Unwind a scribble by damping successive loops into a single gentle wave.
   const settle=ease(4,hit+11)
   let d=''
   for(let i=0;i<=128;i++){
     const p=i/128,f=p*2*Math.PI,env=Math.sin(p*Math.PI)
     const x=25+310*p+(1-settle)*env*(34*Math.sin(6*f)+19*Math.cos(f*11))
     const y=77+11*Math.sin(1.75*f+t*.09)+(1-settle)*env*(36*Math.cos(6*f)-13*Math.sin(11*f))
     d+=(i?' L':'M')+pt(x)+' '+pt(y)
   }
   art+=line(d,out(-3,7),gold,4.2)
   art+=group(180,53,heart,.54*out(hit-3,hit+6))+star(211,47,7,hit+1,white)
 }else if(cue.key==='list'){
   const reveal=ease(12,hit+7),clip=path('M-31 -46 H31 Q39 -46 39 -38 V44 Q39 52 31 52 H-31 Q-39 52 -39 44 V-38 Q-39 -46 -31 -46Z',white,dark,3)+
       path('M-15 -51 H15 L19 -38 H-19Z',gold,dark,3)
   let items=clip
   for(let i=0;i<3;i++){
      const y=i*23-20,k=out(3+i*4,10+i*4)
      items+=circle(-20,y,9,aqua,dark,1.7)+check(-20,y,k)+trace(`M-3 ${y} H23`,k,'#86633b',3)
   }
   art+=line('M15 106 Q75 79 131 105 T263 104 Q292 91 348 103',out(1,hit),gold,3)
   art+=group(180-50*reveal,77+18*(1-pop(0,10)),items,.9,.9,-9*reveal,pop(-1,6))
   art+=group(224,77,heart,1.07*reveal,1.07*reveal,8*reveal)+star(274,39,12,hit-2)+star(282,76,6,hit+1,white)
 }else if(cue.key==='crayon'){
   // A small drawn mark sits above the activity, leaving hands and captions clear.
   const p=ease(0,n-8),coords=[]
   for(let i=0;i<=100;i++){
      const k=(i/100)*Math.PI*2
      coords.push([180+50*Math.pow(Math.sin(k),3),71-3*(13*Math.cos(k)-5*Math.cos(2*k)-2*Math.cos(3*k)-Math.cos(4*k))])
   }
   const end=Math.round(p*100),[x,y]=coords[end]
   const d=coords.slice(0,end+1).map(([x,y],i)=>(i?'L':'M')+pt(x)+' '+pt(y)).join(' ')
   art+=line(d,1,gold,8)
   const pen=path('M0 0 L-9 -16 V-61 H9 V-16Z',aqua,dark,3)+path('M0 0 L-8 -16 H8Z',gold,dark,2)+
          trace('M-7 -24 H7 M-7 -51 H7',1,'#235457',4)
   art+=group(x,y,pen,.8,.8,38+14*p,1-ease(n-12,n-5))
   art+=star(110,47,11,hit+2)+star(124,95,6,hit+5,white)
 }else if(cue.key==='tree'){
   const grow=out(0,hit+5)
   art+=line('M36 124 Q86 108 135 122 T237 122 Q278 114 327 126',out(0,13))
   art+=arc('M180 123 Q174 72 181 26',grow,'#ffbb7b',7)
   const leaf=(x,y,ang,k,c)=>group(x,y,path('M0 0 Q-30 -23 0 -50 Q31 -23 0 0Z',c,dark,2.8)+trace('M0 -2 L0 -32',1,white,2),k,k,ang)
   for(const [j,[x,y,angle,size]] of [[177,90,-58,1.05],[177,87,59,1.07],[179,64,-44,.98],[180,55,37,.91],[142,98,-90,.78],[216,93,87,.8]].entries()){
      const k=size*ease(2+j*1.5,hit+4+j)
      art+=leaf(x,y,angle+Math.sin(t*.11+j)*3,k,[aqua,'#b7e588','#a3dc8e'][j%3])
   }
   art+=group(180,119,path('M-29 -8 H29 L22 23 H-22Z','#f28557',dark,3)+path('M-34 -11 H34 V-1 H-34Z','#ffc079',dark,2.5))
   art+=group(180,33,heart,.54*out(hit-4,hit+5))+star(242,54,10,hit)+star(116,50,7,hit+3,white)
 }else if(cue.key==='give'){
   const arrive=out(-1,hit+3),lift=ease(-1,hit),rest=1-ease(hit+27,n-4)
   const dx=(1-arrive)*46+(1-rest)*30
   const amount=arrive*rest
   art+=line('M-12 123 C27 124 41 96 72 113',arrive,aqua,4)
   art+=line('M372 123 C333 124 319 96 288 113',arrive,gold,4)
   art+=group(113-dx,101+8*(1-rest),palm(aqua),.83,.83,10,amount)
   art+=group(247+dx,101+8*(1-rest),palm(gold),-.83,.83,-10,amount)
   const s=lift*(1.08+.045*Math.sin(t*.22))
   art+=group(180,50+14*(1-lift)+9*(1-rest),heart,s,s,0,lift)
   art+=twinkle(180,52,.99,hit-4)
 }else throw new Error('Unknown motif '+cue.key)
 return art
}

