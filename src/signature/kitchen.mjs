// Draw from the cue's local clock so seeking, preview and export agree. Artwork
// uses a 270 × 480 grid, leaving the lower third clear for the shared captions.
const {cos,sin,PI,exp}=Math
const pop=t=>t<=0?0:1-exp(-7*t)*cos(11*t)

export function paintKitchen(ctx,scene,s,motion=true){
  const wet=scene.kind==='wash_vegetables'
  if(!wet&&scene.kind!=='vegetable_choice')return false
  const t=motion?Math.max(0,s-scene.at):1
  const items=Array.isArray(scene.items)&&scene.items.length?scene.items.slice(0,2):['greens']

  function local(x,y,size,angle,draw){
    ctx.save()
    ctx.translate(x,y)
    ctx.rotate(angle)
    ctx.scale(size,size)
    draw()
    ctx.restore()
  }
  function gradient(start,end,...colors){
    const shade=ctx.createLinearGradient(0,start,0,end)
    colors.forEach((color,i)=>shade.addColorStop(i/(colors.length-1),color))
    return shade
  }
  function circle(x,y,r,color,ry=r){
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.ellipse(x,y,r,ry,0,0,2*PI)
    ctx.fill()
  }
  // Canvas path segments contain an endpoint plus zero, one or two controls.
  // Using the native canvas methods keeps this module browser-safe.
  function path(start,...segments){
    ctx.beginPath()
    ctx.moveTo(...start)
    for(const pts of segments){
      if(pts.length===2)ctx.lineTo(...pts)
      else if(pts.length===4)ctx.quadraticCurveTo(...pts)
      else ctx.bezierCurveTo(...pts)
    }
  }
  function shape(fill,...points){
    path(...points)
    ctx.fillStyle=fill
    ctx.fill()
  }
  function line(color,width,...points){
    path(...points)
    ctx.strokeStyle=color
    ctx.lineWidth=width
    ctx.stroke()
  }
  function star(x,y,r,a){
    local(x,y,r,a,()=>shape('#fffde3',[0,-1],[.11,-.12,.8,0],[.11,.12,0,1],[-.11,.12,-.8,0],[-.11,-.12,0,-1]))
  }
  function background(){
    ctx.fillStyle=wet?gradient(0,480,'#53c2c3','#bfe8ce','#1f7f81'):gradient(0,480,'#ffb55a','#ffdf91','#ec8754')
    ctx.fillRect(0,0,270,480)
    const r=113+2*sin(t*2)
    circle(135,193,r+19,'#fffded2f')
    circle(135,193,r+9,'#fffded55')
    circle(135,193,r,wet?gradient(78,310,'#fbffe3','#e1f6d9'):gradient(78,310,'#fffbe2','#ffedb8'))
    for(let i=0;i<15;i++){
      const x=(i*73+11)%267,y=(i*133+21)%320
      if(Math.hypot(x-135,y-193)>112)star(x,y,4+2*sin(t*3+i),sin(t+i)*.24)
    }
    const hills=wet?['#328e89','#176866','#124b50']:['#e09147','#bc6539','#8b3b2b']
    hills.forEach((color,i)=>shape(color,[-10,363+34*i],[99,275+37*i+12*sin(t+i),280,345+40*i],[280,500],[-10,500]))
  }
  function carrot(){
    ctx.translate(0,-28)
    shape('#347f3d',[-10,-6],[-58,-44,-32,-55,-13,-30],[-23,-73,11,-74,6,-32],[30,-65,43,-43,14,-7])
    shape('#589844',[-3,-9],[-20,-37,-5,-54],[1,-32],[15,-49,19,-40],[6,-11])
    for(const x of [-21,-5,13])line('#2b6838',2.4,[x/4,-8],[x,x===-5?-40:-29])
    shape(gradient(-10,118,'#ff973e','#f76c26','#e64420'),[-32,8],[-42,-22,42,-22,32,8],[26,66,4,118],[-1,127,-6,116],[-24,68,-32,8])
    shape('#ffad4a',[-30,-2],[-12,-16,9,-11],[-31,-10,-5,114],[-22,81,-32,8])
    shape('#ea5721',[26,-6],[33,-3,32,8],[26,66,4,118],[24,28,26,-6])
    for(const [x,y] of [[-30,13],[28,27],[-22,49],[18,66],[-10,88]])line('#c74720',3.8,[x,y],[x*.35,y-1])
    line('#ffe0a5',3.4,[-21,2],[-15,-2,-7,-2])
    line('#ffe0a5',3.4,[-23,22],[-21,29])
  }
  function pea(x,y,r){
    circle(x,y+.9,r+1.1,'#347237')
    circle(x,y,r,gradient(y-r,y+r,'#d4ec73','#a2ce47','#70ad36'))
    circle(x-r*.32,y-r*.48,r*.22,'#edf8ba',r*.14)
  }
  function pod(){
    shape('#125d43',[0,-82],[-57,-26,-39,56,-6,82],[-3,88,3,81],[55,31,42,-37,0,-82])
    shape('#3c9951',[0,-82],[-57,-26,-39,56,-6,82],[-38,-21,0,-82])
    line('#21814b',3.3,[4,-74],[24,-82,17,-94],[12,-101,7,-93],[6,-88,11,-90])
    shape('#389954',[0,-81],[35,-70,33,-54],[9,-62],[6,-53],[-11,-70],[-21,-69],[-10,-82,0,-81])
    for(let j=0;j<3;j++)pea(-2*(j-1),-38+j*40,18.7*(.8+.1*sin(4*t+j)+.2*pop(t-.14*j-.2)))
    shape('#21844d',[-6,82],[36,23,0,-82],[55,-34,52,34,-6,82])
    line('#69a943',2,[15,-56],[50,14,5,70])
  }
  function produce(item){
    switch(item){
      case 'carrot':return carrot()
      case 'peas':return pod()
      case 'apple':
      case 'orange':
      case 'tomato':{
        const fruit=item!=='tomato'
        if(item==='apple'){
          shape(gradient(-39,57,'#ff6652','#be2540'),[0,-35],[-59,-65,-62,30,-24,52],[-9,60,0,51],[15,58,26,50],[65,26,58,-62,0,-35])
        }else{
          circle(0,7,51,item==='orange'?gradient(-43,58,'#ffbe36','#f56b1a'):gradient(-37,46,'#ff7052','#db2724'),fruit?51:41)
        }
        if(fruit){
          line('#79421d',5,[0,-34],[3,-50,-10,-61])
          shape('#3c963c',[0,-49],[5,-81,37,-75],[28,-49,0,-49])
        }else{
          shape('#388646',[0,-55],[5,-35],[30,-40],[10,-29],[18,-17],[-3,-26],[-16,-14],[-12,-29],[-35,-32],[-6,-36])
        }
        line('#ffdfb3',5,[-34,-5],[-32,-14,-26,-18])
        return
      }
      case 'potato':
      case 'cucumber':{
        const green=item==='cucumber'
        circle(0,0,green?27:45,green?gradient(-78,78,'#65ae30','#186e3c'):gradient(-60,59,'#ecc474','#b77539'),green?78:60)
        line(green?'#b1da55':'#ffe3a0',7,green?[-9,-60]:[-19,-44],green?[-25,-19,-9,53]:[-35,-28,-32,-9])
        for(let i=0;i<8;i++)circle(13*cos(i*2),i*12-43,green?1.5:2.6,green?'#337635':'#975e2d')
        return
      }
      case 'banana':
        shape('#e9931c',[18,-69],[28,-70],[50,-35,56,43,-39,65],[-59,66,-48,52],[8,20,26,-18,18,-69])
        shape('#ffcf35',[18,-69],[27,-67],[45,2,0,45,-44,61],[-49,56,-48,52],[1,9,20,-16,18,-69])
        line('#865729',7,[18,-69],[28,-70])
        line('#865729',5,[-48,54],[-42,61])
        return
      case 'broccoli':
        shape('#95bc53',[-15,61],[-9,11],[-41,-12],[-26,-29],[0,-6],[24,-36],[40,-15],[11,10],[17,61])
        for(const [x,y] of [[-26,-21],[24,-26],[0,-43],[0,-20]])circle(x,y,26,gradient(y-26,y+26,'#77b933','#237742'))
        return
      default:
        for(const i of [-1,1,0])local(i*21,0,.94,i*.54,()=>{
          circle(0,-13,26,i?'#368949':'#74aa3c',53)
          line('#c5dc70',5,[0,68],[0,-38])
        })
    }
  }
  function choice(){
    items.forEach((item,i)=>{
      const x=items.length===1?135:i?187:83
      const slim=['peas','carrot','cucumber'].includes(item)
      const scale=(slim||items.length===1?1:.86)*(.8+.19*pop(t+.05-i*.2)+.065*sin(3.1*t+2*i))
      circle(x,290,34+4*cos(3*t+i),'#d37b352b',5)
      local(x,191+5*cos(t*3+i),scale,.29+.06*sin(3.6*t+3*i),()=>produce(item))
    })
    const glints=[[49,157],[139,136],[212,233],[105,250],[165,89]]
    glints.forEach(([x,y],i)=>star(x,y,6+3*cos(i+t*4),.24*sin(t*5)))
  }
  function wash(){
    line('#16444d',22,[-19,180],[-19,108],[-19,88,20,88],[108,88],[140,88,140,119],[140,130])
    line('#418288',5,[-19,101],[-19,83,22,83],[105,83],[135,83,135,110])
    line('#16444d',9,[128,130],[151,130])
    line('#418288',2,[130,129],[146,129])
    items.forEach((item,i)=>{
      const x=items.length===1?135:i?170:101
      if(item==='peas'){
        for(const j of [-1,0,1])pea(x+33*j,231+2*cos(6*t+j),j===0?18:14)
      }else local(x,215+1.7*sin(7*t+i),.66,i?.75:-.83,()=>produce(item))
    })
    for(let j=-1;j<=1;j++){
      for(let i=0;i<5;i++){
        const u=(i*.2+t*(1.39+.1*j)+j*.042+1)%1
        const x=140+j*(6+15*u),y=141+99*u*u
        line(i%2?'#27b4d3':'#46c9dd',5.2,[x,y],[x+j*2,y+6+6*u])
      }
    }
    for(let i=0;i<14;i++){
      const u=(t*1.53+i*.841)%1
      const x=140+(i%2?1:-1)*u*(34+5*(i%9)),y=240-(150+20*(i%6))*u*(1-u)
      circle(x,y,1.6+sin(u*PI)*1.8,i%3?'#90dddf':'#29c3d1')
    }
    for(let i=0;i<8;i++)circle(66+19*i,245+sin(t*9+i)*3,10+i%4,'#63d3df')
    shape(gradient(240,315,'#24938a','#13605f'),[45,244],[225,244],[216,313,135,313],[54,313,45,244])
    shape('#135052',[175,244],[225,244],[216,313,135,313],[170,307,175,244])
    line('#144246',13,[45,244],[225,244])
    line('#256265',3.5,[45,242],[206,242])
    line('#65cba8',4,[67,264],[72,278,90,287])
    const glints=[[57,147],[199,174],[113,284],[223,216]]
    glints.forEach(([x,y],i)=>star(x,y,6+2*cos(5*t+i),.2*cos(i+t*3)))
  }
  ctx.save()
  ctx.scale(4,4)
  ctx.lineJoin='round'
  ctx.lineCap='round'
  background()
  if(wet)wash()
  else choice()
  ctx.restore()
  return true
}
