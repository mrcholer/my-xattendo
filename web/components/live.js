(() => {
'use strict';
let socket=null,retry=null,watch=null,attempt=0,lastSample=0,lastMessage=0,handler=null,started=false,stopped=false,nextId=0;
const pending=new Map();
let timer=null,timerAt=0;
function setTimer(value){timer=value;timerAt=value?Date.now():0;window.dispatchEvent(new CustomEvent('my42:timer',{detail:value}));}
const timerFor=(report,day)=>timer&&Date.now()-timerAt<3500&&timer.login===report?.username&&timer.date===day&&timer.base===report?.accounted_through?timer:null;
const healthy=()=>!!socket&&socket.readyState===WebSocket.OPEN&&lastSample>0&&Date.now()-lastSample<100000&&Date.now()-lastMessage<25000;
function status(label,state){
 const badge=document.getElementById('my42-live-state');
 if(badge){badge.textContent=label;badge.dataset.state=state;}
 if(document.getElementById('overview')?.hidden){
  const message=document.getElementById('session-status');
  if(message&&state!=='live')message.textContent=label;
 }
}
function settle(id,error,data){
 const entry=pending.get(id);if(!entry)return;
 pending.delete(id);clearTimeout(entry.timer);
 entry.signal?.removeEventListener('abort',entry.abort);
 if(error)entry.reject(error);else entry.resolve(data);
 pump();
}
function pump(){
 if(!socket||socket.readyState!==WebSocket.OPEN)return;
 let active=[...pending.values()].filter(x=>x.sent).length;
 for(const [id,entry] of pending){
  if(active>=3)break;if(entry.sent)continue;
  try{socket.send(JSON.stringify({id,method:entry.method,params:entry.params}));entry.sent=true;active++;}
  catch(e){socket.close();break;}
 }
}
function request(method,params={},signal){
 if(signal?.aborted)return Promise.reject(new DOMException('Aborted','AbortError'));
 if(pending.size>=16)return Promise.reject(Error('Too many pending live requests.'));
 return new Promise((resolve,reject)=>{
  const id=++nextId;
  const abort=()=>settle(id,new DOMException('Aborted','AbortError'));
  const timer=setTimeout(()=>settle(id,Error('Live request timed out. Reconnect or try again.')),120000);
  pending.set(id,{method,params,signal,abort,timer,resolve,reject,sent:false});
  signal?.addEventListener('abort',abort,{once:true});pump();
 });
}
function connect(){
 if(stopped||socket)return;
 if(!('WebSocket' in window)){status('WebSocket unavailable','fallback');return;}
 clearTimeout(retry);
 status('Connecting','connecting');
 const protocol=location.protocol==='https:'?'wss:':'ws:';
 let ws;
 try{ws=new WebSocket(protocol+'//'+location.host+'/api/live');}catch{schedule();return;}
 socket=ws;lastSample=0;lastMessage=Date.now();
 ws.onopen=()=>{if(socket!==ws)return;status('Waiting for data','connecting');pump();};
 ws.onmessage=event=>{
  if(socket!==ws||typeof event.data!=='string')return;
  lastMessage=Date.now();
  let message;try{message=JSON.parse(event.data);}catch{return;}
  if(message.type==='reply'){settle(message.id,message.error?Error(message.error):null,message.data);return;}
  if(message.type==='snapshot'){
   timer=null;timerAt=0;lastSample=Date.now();attempt=0;
   status(message.sessions?.active===true&&message.dashboard?.report?'Live':'Live · waiting','live');
   try{handler(message);}catch(e){console.error('My 42 live update:',e);}
   window.dispatchEvent(new CustomEvent('my42:snapshot',{detail:message}));
  }else if(message.type==='timer'){
   setTimer(message);
  }else if(message.type==='sample-error'){
   setTimer(null);
   lastSample=0;status('Live data unavailable','fallback');
  }else if(message.type==='heartbeat'){
   window.dispatchEvent(new Event('my42:heartbeat'));
  }
 };
 ws.onerror=()=>{if(socket===ws)ws.close();};
 ws.onclose=()=>{if(socket!==ws)return;socket=null;lastSample=0;setTimer(null);
  for(const [id,entry] of [...pending])if(entry.sent)settle(id,Error('Live connection interrupted.'));
  if(!stopped)schedule();
 };
}
function schedule(){
 status('Reconnecting','fallback');
 clearTimeout(retry);retry=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempt++,5)));
}
function start(onSnapshot){
 if(started)return;started=true;handler=onSnapshot;connect();
 watch=setInterval(()=>{
  if(!socket)return;
  const now=Date.now();
  if(timerAt&&now-timerAt>=3500)setTimer(null);
  if(now-lastMessage>25000){socket.close();return;}
  if(lastSample&&now-lastSample>=100000)status('Waiting for fresh data','connecting');
 },1000);
 window.addEventListener('online',()=>{if(!socket&&!stopped)connect();});
 window.addEventListener('pagehide',()=>{stopped=true;setTimer(null);clearTimeout(retry);clearInterval(watch);socket?.close();socket=null;for(const id of [...pending.keys()])settle(id,Error('Page closed.'));});
 window.addEventListener('pageshow',e=>{if(e.persisted&&stopped){stopped=false;connect();watch=setInterval(()=>{if(timerAt&&Date.now()-timerAt>=3500)setTimer(null);if(socket&&Date.now()-lastMessage>25000)socket.close();},1000);}});
}
window.my42Live=Object.freeze({start,healthy,request,timerFor,diagnostics:()=>({state:socket?.readyState===WebSocket.OPEN?'connected':'disconnected',pending:pending.size,age:lastMessage?Math.round((Date.now()-lastMessage)/1000):'—'})});
})();
