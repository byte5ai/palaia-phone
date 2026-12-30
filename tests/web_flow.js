// Bundled after web/phone.js inside an offline, temporary Firefox profile.
async function exercisePanel() {
  document.body.style="margin:0";
  const state={v:1,scene:"first",revision:0,actions:["check"],browser:false,levels:[Array(100).fill(0),Array(100).fill(0)],routes:["waiting","waiting"],packets:0,active:0,remainingMs:10000}
  const host=document.createElement("div");
  document.body.replaceChildren(host)
  const sockets=[]
  const instances=[]
  const assert=(v,msg)=>{if(!v)throw new Error(msg)}
  class Channel extends EventTarget{
    readyState=1;
    sent=[]
    send(msg){this.sent.push(msg)}
    close(){this.readyState=3; this.dispatchEvent(new Event("close"))}
  }
  class Vnc extends EventTarget {
   constructor(){super();instances.push(this)}
   disconnect(){this.off=true}
  }
  const dispose=mount(host,async()=>{const ws=new Channel;sockets.push(ws);return ws},Vnc)
  const root=host.firstChild.shadowRoot
  const $=id=>root.getElementById(id)
  const channel=()=>sockets.filter(s=>s.sent.length)[0]
  const emit=change=>channel().dispatchEvent(new MessageEvent("message",{data:JSON.stringify(Object.assign(state,change))}))
  await Promise.resolve()
  assert(sockets.length===1 && instances.length===0,"unexpected VNC start")
  assert(channel().sent[0]==="palaia.phone/v1","bad greeting")
  channel().dispatchEvent(new MessageEvent("message",{data:new TextEncoder().encode("RFB 003.008\n").buffer}))
  emit({})
  assert($("go").textContent==="Audiotest starten","first")
  $("go").click()
  assert(JSON.parse(channel().sent[1]).action==="check","check command")
  emit({scene:"login",revision:3,actions:["firefox","check","chromium"],routes:["checked","checked"]})
  $("go").click()
  emit({scene:"voice",revision:4,browser:true,actions:[],routes:["waiting","waiting"]})
  await Promise.resolve()
  assert(instances.length===1&&!$("chat").hidden,"browser not visible")
  assert(sockets[1].sent.length===0,"noVNC must wait for the server greeting")
  $("hide").click()
  assert(instances[0].off && $("chat").hidden && channel().readyState===1,"control closed with browser")
  emit({scene:"mute",revision:5,routes:["inactive","active"]})
  assert(!$("go").textContent.includes("anruf"),"call button while muted")
  emit({scene:"extra",cause:"tab",routes:["check","check"],actions:["firefox"]})
  assert($("title").textContent==="Weitere Audiostreams erkannt","second tab")
  emit({cause:"device"})
  assert($("title").textContent==="ChatGPT nutzt das falsche Audiogerät","wrong device")
  emit({scene:"ready",cause:null,revision:6,routes:["active","active"],actions:["call"]})
  $("go").click()
  assert(JSON.parse(channel().sent.at(-1)).action==="call","call command")
  emit({scene:"live",revision:7,actions:["stop"],routes:["sent","signal"],remainingMs:6400,packets:172,active:90,levels:[Array.from({length:100},(_,j)=>j===4||j===5?96:0),Array.from({length:100},(_,j)=>j>9&&j<36?Math.round(95*Math.abs(Math.sin(j*.33))):0)]})
  assert($("timer").textContent==="0:07","timer")
  $("go").click()
  assert(JSON.parse(channel().sent.at(-1)).action==="stop","stop command")
  for(const width of [320,375,430,515,560,768,1024,1280]){
    host.style.width=width+"px"
    assert($("app").scrollWidth<=$("app").clientWidth,"horizontal overflow")
  }
  emit({scene:"stopped",revision:9,actions:["call"],routes:["ended","ended"]})
  assert($("title").textContent==="Test abgebrochen","cancellation")
  emit({scene:"invalid"})
  assert($("controls").hidden,"invalid data was presented")
  dispose()
  assert(!host.firstChild,"view was not removed")
}

exercisePanel().then(
  () => { document.title = "Phone UI passed"; },
  () => { document.title = "Phone UI failed"; }
);
