const $=id=>document.getElementById(id);
let token='', preview=null, busy=false;
const session=crypto.randomUUID();
async function post(path,data){
  const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-App-Token':token},body:JSON.stringify(data)});
  const value=await res.json();
  if(!res.ok) throw new Error(value.error||'Request failed');
  return value;
}
function tool(name,args){return post('/api/tool',{session,id:crypto.randomUUID(),name,args});}
function select(id,values){const el=$(id);el.replaceChildren();for(const value of values){const opt=document.createElement('option');opt.value=value;opt.textContent=value;el.append(opt);}}
function lock(on){busy=on;for(const id of ['prepare','ai','confirm','edit'])$(id).disabled=on;}
function display(result){
  preview=result.preview_token; $('empty').hidden=true;$('preview').hidden=false;
  $('pr-room').textContent=result.order.room;$('pr-item').textContent=result.order.item;$('pr-qty').textContent=result.order.quantity;
  $('status').textContent='Please verify these details before confirming.';
}
$('login').addEventListener('submit',async event=>{
  event.preventDefault();token=$('token').value;
  try{const options=await post('/api/options',{});$('token').value='';$('access').hidden=true;$('app').hidden=false;
    select('room',options.rooms);select('item',options.items);$('mode').textContent=options.submission_enabled?'SIMULATION MODE':'PREVIEW ONLY';
    $('voice').hidden=!options.voice_enabled;
    if(!options.rooms.length){$('status').textContent='No active rooms configured. Staff must set up the registry.';$('prepare').disabled=true;$('ai').disabled=true;}
  }catch(error){token='';$('access-status').textContent=error.message;}
});
async function prepare(name,args){
  if(busy)return;
  preview=null;$('preview').hidden=true;$('empty').hidden=false;lock(true);$('status').textContent='Preparing request…';
  try{display(await tool(name,args));}catch(error){$('status').textContent=error.message;}finally{lock(false);}
}
$('order').addEventListener('submit',event=>{event.preventDefault();prepare('prepare_delivery',{room:$('room').value,item:$('item').value,quantity:Number($('qty').value)});});
$('ai').addEventListener('click',()=>{if(!$('transcript').value.trim()){$('status').textContent='Describe your request first.';return;}prepare('interpret_delivery',{transcript:$('transcript').value});});
$('edit').addEventListener('click',()=>{preview=null;$('preview').hidden=true;$('empty').hidden=false;$('status').textContent='Edit the request and review it again.';});
$('confirm').addEventListener('click',async()=>{if(busy||!preview)return;lock(true);const current=preview;preview=null;$('status').textContent='Waiting for acknowledgement…';
  try{const result=await tool('submit_delivery',{preview_token:current,confirmed:true});$('status').textContent=result.message;}
  catch(error){$('status').textContent='Acknowledgement unavailable. Ask staff before placing another request.';}
  finally{$('preview').hidden=true;$('empty').hidden=false;lock(false);}
});
