import shutil
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=shutil.which('chromium'))
 t=b.new_page()
 errors=[]
 t.on('pageerror',lambda e:errors.append(e))
 import http.server,threading
 s=http.server.ThreadingHTTPServer(("127.0.0.1",0),http.server.SimpleHTTPRequestHandler)
 threading.Thread(target=s.serve_forever,daemon=True).start()
 t.goto(f'http://127.0.0.1:{s.server_port}/index.html',wait_until='domcontentloaded',timeout=8000)
 t.wait_for_selector("#imagefile:enabled",state="attached",timeout=8000)
 # Synthetic panels based on the observed divider and leader coordinates.
 t.evaluate("""async()=>{
 const atlas=await loadImage(packedSrc);
 window.fixture=(n,h,gear,x,y,s,len)=>{
 const c=canvas(1400,2100),g=c.getContext('2d');
 function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
 rect(0,0,1400,2100,'#313131');
 rect(x,y-Math.round(20*s),len,2,'white');
 g.translate(x,y);g.scale(s,s);
 rect(0,0,104,144,'#bc9834');
 if(n)rect(113,19,16+n*80,125,'#8c7e58');
 let hx=n?140+n*80:114;
 if(h)rect(hx,0,100,144,'#bababa');
 function draw(i,u,v){
  const tile=(id,x,y,w)=>g.drawImage(atlas,(id-1)%100*24,Math.floor((id-1)/100)*24,24,24,x,y,w,w);
  tile(1201+i,u,v,80);
  if(gear.includes(i)) {rect(u+2,v+69,52,52,'white');rect(u+4,v+71,48,48,'#393939');rect(u+10,v+88,28,4,'orange');}
 }
 draw(0,12,42);
 for(let i=0;i<n;i++)draw(i+1,121+i*80,40);
 if(h)draw(5,hx+10,42);
 return c;
 };
 }""")
 for a in [[4,1,[3],72,1014,1.55,1017],[4,1,[2],269,719,.90,743],[4,1,[],46,589,1,627],[4,1,[0,1,2,3,4,5],176,472,.59,486]]:
  print(a,t.evaluate("""a=>{let r=detectResult(fixture(...a));return r&&[r.n,+r.helper,r.slots.flatMap((v,i)=>v?.[1]?[i]:[])]}""",a))
  assert t.evaluate("a=>detectResult(fixture(...a)).slots.flatMap((v,i)=>v?.[1]?[i]:[])",a)==a[2]
 # Synthetic panels based on the observed divider and leader coordinates.
 t.evaluate("""async()=>{
 const atlas=await loadImage(packedSrc);
 window.fixture=(n,h,gear,x,y,s,len)=>{
 const c=canvas(960,1300),g=c.getContext('2d');
 function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
 rect(0,0,960,1300,'#313131');
 rect(x,y-Math.round(20*s),len,2,'white');
 g.translate(x,y);g.scale(s,s);
 rect(0,0,104,144,'#bc9834');
 if(n)rect(113,19,16+n*80,125,'#8c7e58');
 let hx=n?140+n*80:114;
 if(h)rect(hx,0,100,144,'#bababa');
 function draw(i,u,v){
  const tile=(id,x,y,w)=>g.drawImage(atlas,(id-1)%100*24,Math.floor((id-1)/100)*24,24,24,x,y,w,w);
  tile(1201+i,u,v,80);
  if(gear.includes(i))tile(1301+i,u+2,v+69,52);
 }
 draw(0,12,42);
 for(let i=0;i<n;i++)draw(i+1,121+i*80,40);
 if(h)draw(5,hx+10,42);
 return c;
 };
 }""")
 for n,h,gear,x,y,s,length in [(3,1,[],12,86,1.04,521),(2,1,[1,5],48,580,1.04,654),(2,0,[1],46,589,1,627),(4,0,list(range(5)),46,578,1,627),(3,1,[],46,673,1,627),(4,1,list(range(6)),46,931,1,627),(4,1,[5],176,472,.59,486),(4,1,[5],54,361,1.125,792),(4,1,[5],34,599,.75,500),(0,0,[],48,321,1.04,654),(0,1,[5],46,454,1,627)]:
  a=[n,h,gear,x,y,s,length]
  got=t.evaluate("""a=>{let r=detectResult(fixture(...a));return r&&[r.n,+r.helper,r.slots.flatMap((v,i)=>v?.[1]?[i]:[])]}""",a)
  print(a,got)
  assert got==a[:3]
  t.evaluate("a=>setImage(fixture(...a))",a)
  t.wait_for_selector('#qrimg[src]',timeout=3000)
  assert t.is_hidden("#qrstatus")
  assert t.locator("#qrmode").input_value()=="J2"
  assert t.locator("#mask394").input_value()=="auto"
  assert t.evaluate("""()=>{const q=new QRCode(-1,0);const text=build();q.addData(text);q.make();
   q.makeImpl(false,Number($('original393').download.match(/mask([0-7])/)[1]));return check395(q,text)}""")
  rows=t.evaluate("""()=>build().split('}').slice(1).map(row=>!row?{}:Object.fromEntries(row.split(',').map(k=>[parseInt(k.slice(0,2),36),parseInt(k.slice(2),36)])))""")
  for i,row in enumerate(rows):
   active=i<=n or (i==5 and h)
   if not active:
    assert row=={},row
    continue
   assert row['0']==1201+i,row
   assert row['15']==i,row
   assert ('9' in row)==(i in gear),row
   assert row.get('9',0)==(1301+i if i in gear else 0),row
   if active:assert [row[str(k)] for k in [3,4,5,6]]==[[120,50,99,50,120,120][i],297,297,297]
   if i in gear:assert [row[str(k)] for k in [10,11,12,13]]==[50 if i==5 else 99,99,99,99]
 t.evaluate('()=>setImage(canvas(720,1280))')
 assert t.locator('#id5_1').count()==0

 # Synthetic panels based on the observed divider and leader coordinates.
 t.evaluate("""async()=>{
 const atlas=await loadImage(packedSrc);
 window.fixture=(n,h,gear,x,y,s,len)=>{
 const c=canvas(1280,1950),g=c.getContext('2d');
 function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
 rect(0,0,1280,1950,'#313131');
 rect(x,y-Math.round(20*s),len,2,'white');
 g.translate(x,y);g.scale(s,s);
 rect(0,0,104,144,'#bc9834');
 if(n)rect(113,19,16+n*80,125,'#8c7e58');
 let hx=n?140+n*80:114;
 if(h)rect(hx,0,100,144,'#bababa');
 function draw(i,u,v){
  const tile=(id,x,y,w)=>g.drawImage(atlas,(id-1)%100*24,Math.floor((id-1)/100)*24,24,24,x,y,w,w);
  tile(1201+i,u,v,80);
  if(gear.includes(i))tile(1301+i,u+2,v+69,52);
 }
 draw(0,12,42);
 for(let i=0;i<n;i++)draw(i+1,121+i*80,40);
 if(h)draw(5,hx+10,42);
 g.resetTransform();
 return c;
 };
 }""")
 check=t.evaluate("""async()=>{
 const c=fixture(4,1,[0,1,2,3,4,5],269,360,.90,743),g=c.getContext('2d');
 g.drawImage(fixture(4,1,[],269,1268,.90,743),0,1175,1280,775,0,1175,1280,775);
 g.fillStyle='black';g.fillRect(0,0,248,1950);g.fillRect(1032,0,248,1950);
 g.fillStyle='#aa763e';g.fillRect(248,1000,784,164);
 const mini=canvas(750,1150),gc=mini.getContext('2d');
 gc.fillStyle='#191919';gc.fillRect(0,0,750,1150);
 for(let j=0;j<14;j++)for(let i=0;i<47;i++){
 let off=(j*47+i)*3;
 gc.fillStyle='rgb('+PANEL_EDGE.slice(off,off+3).join(',')+')';
 gc.fillRect(23+i*15,375+j,15,1)
 }
 gc.fillStyle='#ffe392';gc.fillRect(375,380,1,1);
 g.drawImage(mini,0,375,750,14,240,994,800,15);
 let team=detectPanel(c),res=detectResult(c);
 await setImage(c);
 return [team,res?.bounds,!!historyTeam,panel]
 }""")
 assert check[0] and check[1] and check[2] and 350 < check[3][1] < 370,check

 check=t.evaluate("""async()=>{
 const c=canvas(750,1150),g=c.getContext('2d');
 g.fillStyle='#191919';g.fillRect(0,0,750,1150);
 g.fillStyle='#a37948';g.fillRect(0,380,750,330);
 for(let j=0;j<14;j++)for(let i=0;i<47;i++){
 let off=(j*47+i)*3;
 g.fillStyle='rgb('+PANEL_EDGE.slice(off,off+3).join(',')+')';
 g.fillRect(23+i*15,375+j,15,1)
 }
 g.fillStyle='#272727';g.fillRect(375,376,1,1);
 g.fillStyle='#ffe392';g.fillRect(375,380,1,1);
 g.fillStyle='#313131';g.fillRect(50,508,65,28);
 g.fillStyle='#e1be86';g.fillRect(55,510,209,2);
 g.fillStyle='#cfac41';g.fillRect(55,517,35,48);
 const panelBox=detectPanel(c),res=detectResult(c);
 await setImage(c);
 return [panelBox,res?.bounds,!!historyTeam,panel]
 }""")
 assert check[0] and not check[2] and check[3]==check[0],check

 words=t.evaluate("""()=>{
 let out=[];
 for(let font of ['Noto Sans CJK JP','Noto Serif CJK JP'])for(let scale of [.59,.9,1,1.6]){
 const c=canvas(Math.ceil(850*scale),Math.ceil(900*scale)),g=c.getContext('2d');
 g.scale(scale,scale);g.fillStyle='#303030';g.fillRect(0,0,850,900);
 function draw(str,x,y,size,color='white',step=size){
  g.font='bold '+size+'px "'+font+'"';g.textBaseline='middle';g.fillStyle=color;
  for(let i=0;i<str.length;i++)g.fillText(str[i],x+i*step,y)
 }
 draw('プレイ結果',48,352,32);draw('クリアタイム：',48,591,26);
 draw('チーム編成',118,90,40);draw('まとめて',637,76,24,'#ffd542');draw('選択',647,108,34,'#ffd542',52);
 let team=[0,250*scale,750*scale],hist={bounds:[48*scale,400*scale],slots:[[[0,0,80*scale]]]};
 let a=surroundingWords(c,team,false),b=surroundingWords(c,hist,true);
 g.fillStyle='#303030';g.fillRect(0,0,850,900);
 draw('プレイ履歴',48,352,32);draw('ダンジョン名',48,591,26);draw('モンスター',118,90,40);
 out.push([font,scale,a,b,surroundingWords(c,team,false),surroundingWords(c,hist,true)])
 }
 return out
 }""")
 assert len(words)==8 and all(a==['チーム編成','まとめて選択'] and b==['プレイ結果','クリアタイム'] and not c and not d for _,_,a,b,c,d in words)
 assert not errors,errors
 # The divider length alone suggests three slots in the first layout.
 # Validate coordinates as well as counts for both leader widths.
 for wide in (False,True):
  actual=t.evaluate("""wide=>{
   const c=canvas(591,1280),g=c.getContext('2d');
   function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
   rect(0,0,591,1280,'#303030');
   const l=wide?45:33,t=wide?391:595,y=wide?433:624,p=wide?68:58;
   rect(l,wide?371:580,wide?501:525,2,'white');
   rect(l,t,wide?99:75,wide?131:104,'#bc9834');
   rect(wide?153:114,wide?413:609,wide?288:244,wide?109:90,'#8c7e58');
   rect(wide?451:365,t,wide?86:71,wide?131:104,'#bababa');
   for(const x of (wide?[61,161,229,297,365,460]:[41,120,178,236,294,372])){
    rect(x+4,y,p-8,2,'white');rect(x,y+2,p,p-2,'#573148');
    if(wide){rect(x+2,y+56,49,49,'white');rect(x+4,y+58,45,45,'#391028')}
   }
   const r=detectResult(c);
   return r&&[r.n,r.helper,r.slots.map(pair=>pair&&[...pair[0],!!pair[1]])]
  }""",wide)
  assert actual and actual[:2]==[4,True],actual
  for slot,x in zip(actual[2],[61,161,229,297,365,460] if wide else [41,120,178,236,294,372]):
   assert slot and abs(slot[0]-x)<4 and abs(slot[1]-(433 if wide else 624))<4 and abs(slot[2]-(68 if wide else 58))<3 and slot[3]==wide,actual
 # Sparse artwork should match a gray composite even at the first pass.
 blades=t.evaluate("""async()=>{
  const atlas=await loadImage(packedSrc);
  return [13711,13725].map(id=>{
   const n=id-1,c=canvas(24,24),ctx=c.getContext('2d');
   ctx.fillStyle='#4c4c4c';ctx.fillRect(0,0,24,24);
   ctx.drawImage(atlas,n%100*24,Math.floor(n/100)*24,24,24,0,0,24,24);
   return ['main','result','assist'].map(kind=>atlasMatch(c,kind,kind==='assist')[0]);
  });
 }""")
 for expected,hits in zip([13711,13725],blades):
  assert all(hit==expected and distance<.01 for hit,distance in hits),hits
 assert not errors,errors
