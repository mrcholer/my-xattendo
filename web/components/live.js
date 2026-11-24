(() => {
'use strict';
let socket=null,retry=null,watch=null,attempt=0,lastSample=0,lastMessage=0,handler=null,fallback=null,started=false,stopped=false;
const healthy=()=>!!socket&&socket.readyState===WebSocket.OPEN&&lastSample>0&&Date.now()-lastSample<100000&&Date.now()-lastMessage<25000;
function status(label,state){
 const badge=document.getElementById('my42-live-state');
 if(badge){badge.textContent=label;badge.dataset.state=state;}
}
function useFallback(){
 status('HTTP fallback','fallback');
 if(fallback)fallback();
}
function connect(){
 if(stopped)return;
 if(!('WebSocket' in window)){useFallback();return;}
 clearTimeout(retry);
 status('Connecting','connecting');
 const protocol=location.protocol==='https:'?'wss:':'ws:';
 let ws;
 try{ws=new WebSocket(protocol+'//'+location.host+'/api/live');}catch{schedule();return;}
 socket=ws;lastSample=0;lastMessage=Date.now();
 ws.onopen=()=>{if(socket===ws)status('Waiting for data','connecting');};
 ws.onmessage=event=>{
  if(socket!==ws||typeof event.data!=='string')return;
  lastMessage=Date.now();
  let message;try{message=JSON.parse(event.data);}catch{return;}
  if(message.type==='snapshot'){
   lastSample=Date.now();attempt=0;
   status(message.sessions?.active===true&&message.dashboard?.report?'Live':'Live · waiting','live');
   try{handler(message);}catch(e){console.error('My 42 live update:',e);}
  }else if(message.type==='sample-error'){
   lastSample=0;useFallback();
  }
 };
 ws.onerror=()=>{if(socket===ws)ws.close();};
 ws.onclose=()=>{if(socket!==ws)return;socket=null;lastSample=0;if(!stopped)schedule();};
}
function schedule(){
 useFallback();
 clearTimeout(retry);retry=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempt++,5)));
}
function start(onSnapshot,onFallback){
 if(started)return;started=true;handler=onSnapshot;fallback=onFallback;connect();
 watch=setInterval(()=>{
  if(!socket)return;
  const now=Date.now();
  if(now-lastMessage>25000){socket.close();return;}
  if(!healthy()&&now-lastMessage<25000)useFallback();
 },8000);
 window.addEventListener('online',()=>{if(!socket&&!stopped)connect();});
 window.addEventListener('pagehide',()=>{stopped=true;clearTimeout(retry);clearInterval(watch);socket?.close();socket=null;});
 window.addEventListener('pageshow',e=>{if(e.persisted&&stopped){stopped=false;started=false;start(handler,fallback);}});
}
window.my42Live=Object.freeze({start,healthy});
})();
