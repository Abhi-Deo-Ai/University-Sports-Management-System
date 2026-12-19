"use strict";
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = v => Number.isFinite(Number(v)) ? Number(v) : 0;
const money = v => "₹" + num(v).toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2});
const roleName = v => String(v || "").replaceAll("_"," ");
const date = v => esc(v ? String(v).replace(/ GMT$/, "") : "—");
const isAdmin = () => state.user?.role === "sports_admin" || state.user?.role === "system_admin";
const state = {user:null, page:"dashboard", rows:[], register:false, busy:false, renderId:0, editorSubmit:null};
const pages = [
  ["dashboard","Dashboard","▦"],["equipment","Equipment","◈"],
  ["borrowings","Borrowings","↔"],["waiting","Waiting list","◷"],
  ["fines","Fines & payments","₹"],["events","Sports events","◆"],
  ["notices","Notices","▤"]
];
async function api(path, method="GET", body) {
  const options = {method,credentials:"same-origin",headers:{"Accept":"application/json"}};
  options.headers["X-USMS-Request"] = "1";
  if(method !== "GET"){options.headers["Content-Type"]="application/json"; options.body=JSON.stringify(body ?? {});}
  const res = await fetch("/api"+path,options);
  const data = await res.json().catch(()=>({message:"Unexpected server response"}));
  if(!res.ok){const e = new Error(data.message || "Request failed"); e.status=res.status; throw e;}
  return data;
}
function flash(message, error=false){$("flash").textContent=message;$("flash").className="alert"+(error?" error":"");$("flash").hidden=false;}
function errorMessage(el,message){el.textContent=message;el.hidden=!message;}
function showAuth(message=""){
  state.user=null; state.renderId++; $("loading").hidden=true;$("shell").hidden=true;$("auth").hidden=false;
  $("auth-form").reset(); state.register=false; authMode();errorMessage($("auth-error"),message);
  if($("editor").open)$("editor").close();
}
function showShell(user){
  state.user=user;$("loading").hidden=true;$("auth").hidden=true;$("shell").hidden=false;
  $("user-chip").innerHTML='<div class="avatar">'+esc(user.full_name?.[0] || "U")+'</div><div><strong>'+esc(user.full_name)+'</strong><small>'+esc(roleName(user.role))+'</small></div>';
  $("role-label").textContent=roleName(user.role);
  navigate("dashboard");
}
async function authMode(){
  $("auth-heading").textContent=state.register?"Create student account":"Welcome back";
  $("auth-subtitle").textContent=state.register?"Register to access campus sports facilities.":"Sign in to your university sports account.";
  $("register-fields").hidden=!state.register;
  const form=$("auth-form");
  form.elements.full_name.required=state.register;
  form.elements.department_id.required=state.register;
  form.elements.password.minLength=state.register?12:1;
  form.elements.password.autocomplete=state.register?"new-password":"current-password";
  $("auth-submit").textContent=state.register?"Create account":"Sign in";
  $("auth-prompt").textContent=state.register?"Already registered?":"New student?";
  $("auth-toggle").textContent=state.register?"Sign in":"Create account";
  if(state.register){
    try{
      const departments=await api("/departments");
      $("department").innerHTML='<option value="">Select department</option>'+departments.data.map(d=>'<option value="'+num(d.department_id)+'">'+esc(d.department_name)+'</option>').join("");
    }catch(e){if(state.register)errorMessage($("auth-error"),e.message);}
  }
}
$("auth-toggle").addEventListener("click",()=>{state.register=!state.register;errorMessage($("auth-error"),"");authMode();});
$("auth-form").addEventListener("submit",async e=>{
  e.preventDefault();const btn=$("auth-submit");btn.disabled=true;errorMessage($("auth-error"),"");
  const raw=Object.fromEntries(new FormData(e.target));
  try{
    if(state.register){
      await api("/auth/register","POST",{full_name:raw.full_name,email:raw.email,password:raw.password,department_id:Number(raw.department_id)});
      state.register=false;authMode();e.target.elements.password.value="";
      errorMessage($("auth-error"),"");$("auth-subtitle").textContent="Account created. Sign in with your new credentials.";
    }else{
      const result=await api("/auth/login","POST",{email:raw.email,password:raw.password});
      e.target.reset();showShell(result.user);
    }
  }catch(err){errorMessage($("auth-error"),err.message);}finally{btn.disabled=false;}
});
$("logout").addEventListener("click",async()=>{
  try{await api("/auth/logout","POST");showAuth();}catch(e){flash(e.message,true);}
});
function pill(s){let v=String(s);return '<span class="pill '+(["waiting","issued","upcoming","registered"].includes(v)?"warn":["returned","fulfilled","completed","paid"].includes(v)?"":"closed")+'">'+esc(v.replaceAll("_"," "))+'</span>';}
function button(action,id,label,style="small"){return '<button class="'+style+'" data-action="'+action+'" data-id="'+num(id)+'">'+esc(label)+'</button>';}
function table(headers,rows){return rows.length?'<div class="surface table-wrap"><table><thead><tr>'+headers.map(x=>'<th>'+esc(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>':'<div class="empty">No records yet.</div>';}
function toolbar(title,add="",search=false){return '<div class="toolbar"><h2>'+esc(title)+'</h2><div class="actions">'+(search?'<input class="search" id="search" type="search" aria-label="Search equipment" placeholder="Search equipment…">':'')+add+'</div></div>';}
function noticeCard(n,controls=false){return '<article class="notice"><h3>'+esc(n.title)+'</h3><small>'+date(n.created_at)+(n.author?' · '+esc(n.author):'')+'</small><p>'+esc(n.content)+'</p>'+(controls?'<div class="actions">'+button("notice-edit",n.notice_id,"Edit")+button("notice-delete",n.notice_id,"Delete","danger small")+'</div>':'')+'</article>';}
const statNames={active_borrowings:"Active borrowings",overdue_borrowings:"Overdue borrowings",waiting_requests:"Waiting requests",outstanding_fines:"Outstanding fines",registered_events:"Registered events",equipment_types:"Equipment types",total_stock:"Total stock",available_stock:"Available stock",issued_stock:"Issued stock",total_payments:"Recorded payments",upcoming_events:"Upcoming events",total_users:"Total users",total_students:"Students",total_admins:"Administrators",total_departments:"Departments"};
function dashboard(data){
  const name=state.user.full_name?.split(" ")[0] || "there";
  return '<div class="hero"><div><h2>Welcome, '+esc(name)+'</h2><p>'+ (isAdmin()?"Manage campus sports operations and inventory.":"View equipment, track your borrowings and join sports events.")+'</p></div>'+button("navigate-equipment",0,isAdmin()?"Manage inventory":"Browse equipment","primary")+'</div><dl class="stats">'+Object.entries(data.stats).map(([k,v])=>'<div class="stat"><dt>'+esc(statNames[k] || k.replaceAll("_"," "))+'</dt><dd>'+esc(["outstanding_fines","total_payments"].includes(k)?money(v):num(v).toLocaleString("en-IN"))+'</dd></div>').join("")+'</dl><div class="section-heading"><h2>Recent notices</h2>'+button("navigate-notices",0,"View all")+'</div><div class="notice-list">'+(data.recent_notices.length?data.recent_notices.map(n=>noticeCard(n)).join(""):'<div class="empty">No announcements yet.</div>')+'</div>';
}
function equipmentTable(rows){return table(["Equipment","Category","Total","Available","Issued","Actions"],rows.map(r=>{
  const total=num(r.total_quantity), available=num(r.available_quantity);
  return [esc(r.equipment_name),esc(r.category),total,available+'<div class="stock-meter"><i style="width:'+Math.min(100,Math.max(0,total?available/total*100:0))+'%"></i></div>',total-available,
  '<div class="actions">'+(isAdmin()?button("equipment-edit",r.equipment_id,"Edit")+button("equipment-delete",r.equipment_id,"Delete","danger small"):button("borrow",r.equipment_id,available>0?"Borrow":"Join queue"))+'</div>'];}));}
function borrowingTable(rows){return table(["ID",...(isAdmin()?["Student"]:[]),"Equipment","Borrowed","Due","Returned","Status",...(isAdmin()?["Action"]:[])],rows.map(r=>[num(r.borrowing_id),...(isAdmin()?[esc(r.full_name)]:[]),esc(r.equipment_name),date(r.borrowed_at),date(r.due_at),date(r.returned_at),pill(r.status),...(isAdmin()?[r.status==="issued"?button("return",r.borrowing_id,"Verify return"):"—"]:[])]));}
function waitingTable(rows){return table(["ID",...(isAdmin()?["Student"]:[]),"Equipment","Requested","Status",...(!isAdmin()?["Action"]:[])],rows.map(r=>[num(r.waiting_id),...(isAdmin()?[esc(r.full_name)]:[]),esc(r.equipment_name),date(r.requested_at),pill(r.status),...(!isAdmin()?[r.status==="waiting"?button("waiting-cancel",r.waiting_id,"Cancel"):"—"]:[])]));}
function finesTable(rows){return table(["Fine ID",...(isAdmin()?["Student"]:[]),"Equipment","Overdue days","Fine","Paid","Balance",...(isAdmin()?["Action"]:[])],rows.map(r=>[num(r.fine_id),...(isAdmin()?[esc(r.full_name)]:[]),esc(r.equipment_name),num(r.overdue_days),money(r.fine_amount),money(r.paid_amount),money(r.balance),...(isAdmin()?[num(r.balance)>0?button("payment",r.fine_id,"Record payment"):"Settled"]:[])]));}
function eventTable(rows,registrations){
  const activeIds=new Set(registrations.filter(r=>r.status==="registered").map(r=>Number(r.event_id)));
  return table(["Event","Venue","Date","Capacity","Status","Actions"],rows.map(r=>{
    const live=r.status==="upcoming";
    return [esc(r.event_name),esc(r.venue),date(r.event_date),num(r.registered_count)+" / "+num(r.max_participants),pill(r.status),
    '<div class="actions">'+(isAdmin()?button("event-participants",r.event_id,"Participants")+(live?button("event-edit",r.event_id,"Edit")+button("event-cancel",r.event_id,"Cancel","danger small")+button("event-complete",r.event_id,"Complete"):""):live?(activeIds.has(Number(r.event_id))?button("event-withdraw",r.event_id,"Cancel registration"):button("event-register",r.event_id,"Register")):"—")+'</div>'];}));
}
async function navigate(page, keepFlash=false){
  if(!state.user)return;
  state.page=page;const current=++state.renderId;state.rows=[];
  $("page-title").textContent=pages.find(p=>p[0]===page)?.[1] || "Dashboard";
  $("nav").innerHTML=pages.map(p=>'<button class="nav-item '+(p[0]===page?"active":"")+'" data-nav="'+p[0]+'"><span aria-hidden="true">'+p[2]+'</span>'+p[1]+'</button>').join("");
  if(!keepFlash)$("flash").hidden=true;
  $("content").innerHTML='<div class="empty">Loading…</div>';
  try{
    let html="";
    if(page==="dashboard"){const data=await api("/dashboard");if(current!==state.renderId)return; html=dashboard(data);}
    else if(page==="equipment"){const result=await api("/equipment");if(current!==state.renderId)return;state.rows=result.data;html=toolbar("Sports equipment",isAdmin()?button("equipment-add",0,"+ Add equipment","primary"):"",true)+'<div id="equipment-table">'+equipmentTable(state.rows)+'</div>';}
    else if(page==="borrowings"){const r=await api(isAdmin()?"/borrowings":"/borrowings/my");if(current!==state.renderId)return;state.rows=r.data;html=borrowingTable(r.data);}
    else if(page==="waiting"){const r=await api(isAdmin()?"/waiting-list":"/waiting-list/my");if(current!==state.renderId)return;state.rows=r.data;html=waitingTable(r.data);}
    else if(page==="fines"){const r=await api(isAdmin()?"/fines":"/fines/my");if(current!==state.renderId)return;state.rows=r.data;html=finesTable(r.data);}
    else if(page==="events"){
      const [r,m]=await Promise.all([api("/events"),isAdmin()?Promise.resolve({data:[]}):api("/events/my-registrations")]);
      if(current!==state.renderId)return;state.rows=r.data;
      html=toolbar("Sports events",isAdmin()?button("event-add",0,"+ Create event","primary"):"")+eventTable(r.data,m.data);
      if(!isAdmin())html+='<div class="section-heading" style="margin-top:28px"><h2>My registrations</h2></div>'+table(["Event","Venue","Date","Registration","Event status"],m.data.map(x=>[esc(x.event_name),esc(x.venue),date(x.event_date),pill(x.status),pill(x.event_status)]));
    }
    else if(page==="notices"){const r=await api("/notices");if(current!==state.renderId)return;state.rows=r.data;html=toolbar("Announcements",isAdmin()?button("notice-add",0,"+ Publish notice","primary"):"")+'<div class="notice-list">'+(r.data.length?r.data.map(x=>noticeCard(x,isAdmin())).join(""):'<div class="empty">No announcements yet.</div>')+'</div>';}
    if(current!==state.renderId)return;
    $("content").innerHTML=html;
    if(page==="equipment")$("search").addEventListener("input",e=>{$("equipment-table").innerHTML=equipmentTable(state.rows.filter(r=>(r.equipment_name+" "+r.category).toLowerCase().includes(e.target.value.toLowerCase())));});
  }catch(e){if(current!==state.renderId)return;if(e.status===401)showAuth("Please sign in again.");else $("content").innerHTML='<div class="alert error">'+esc(e.message)+'</div>';}
}
$("nav").addEventListener("click",e=>{const b=e.target.closest("[data-nav]");if(b)navigate(b.dataset.nav);});

function field(f){
  const attrs=' name="'+esc(f.name)+'" '+(f.required===false?"":"required")+(f.min!==undefined?' min="'+esc(f.min)+'"':"")+(f.max!==undefined?' max="'+esc(f.max)+'"':"")+(f.step?' step="'+esc(f.step)+'"':"")+(f.length?' maxlength="'+esc(f.length)+'"':"");
  let input;
  if(f.type==="textarea")input='<textarea'+attrs+'>'+esc(f.value)+'</textarea>';
  else if(f.options)input='<select'+attrs+'>'+f.options.map(v=>'<option value="'+esc(v)+'"'+(v===f.value?" selected":"")+'>'+esc(v)+'</option>').join("")+'</select>';
  else input='<input type="'+esc(f.type || "text")+'"'+attrs+' value="'+esc(f.value)+'">';
  return '<label>'+esc(f.label)+input+'</label>';
}
function openEditor(title,fields,submit){
  $("editor-title").textContent=title;$("editor-fields").innerHTML=fields.map(field).join("");
  $("save-editor").hidden=false;state.editorSubmit=submit;errorMessage($("editor-error"),"");
  $("editor").showModal();
}
$("editor-form").addEventListener("submit",async e=>{
  e.preventDefault();if(!state.editorSubmit)return;
  const b=$("save-editor");b.disabled=true;errorMessage($("editor-error"),"");
  try{const result=await state.editorSubmit(Object.fromEntries(new FormData(e.target)));$("editor").close();flash(result.message || "Saved successfully");await navigate(state.page,true);}
  catch(err){if(err.status===401)showAuth("Please sign in again.");else errorMessage($("editor-error"),err.message);}
  finally{b.disabled=false;}
});
for(const id of ["close-editor","cancel-editor"])$(id).addEventListener("click",()=>$("editor").close());
function toLocalInput(value){
  if(!value)return "";
  const d=new Date(value);
  return Number.isNaN(d.valueOf())?"":d.toISOString().slice(0,16);
}
function editEquipment(row){
  openEditor(row?"Edit equipment":"Add equipment",[
    {name:"equipment_name",label:"Equipment name",value:row?.equipment_name,length:100},
    {name:"category",label:"Category",value:row?.category,length:50},
    {name:"total_quantity",label:"Total quantity",value:row?.total_quantity ?? 1,type:"number",min:row?num(row.total_quantity)-num(row.available_quantity):1,max:2147483647,step:"1"}
  ],v=>api(row?"/equipment/"+row.equipment_id:"/equipment",row?"PATCH":"POST",{...v,total_quantity:Number(v.total_quantity)}));
}
function editEvent(row){
  const f=[{name:"event_name",label:"Event name",value:row?.event_name,length:150},{name:"description",label:"Description",type:"textarea",value:row?.description,required:false,length:10000},{name:"venue",label:"Venue",value:row?.venue,length:150},{name:"event_date",label:"Event date and time",type:"datetime-local",value:toLocalInput(row?.event_date)},{name:"max_participants",label:"Maximum participants",type:"number",min:1,max:2147483647,step:"1",value:row?.max_participants ?? 20}];
  openEditor(row?"Edit event":"Create event",f,v=>{
    const body={...v,max_participants:Number(v.max_participants)};
    if(row && v.event_date===toLocalInput(row.event_date))delete body.event_date;
    return api(row?"/events/"+row.event_id:"/events",row?"PATCH":"POST",body);
  });
}
function editNotice(row){openEditor(row?"Edit notice":"Publish notice",[{name:"title",label:"Title",value:row?.title,length:200},{name:"content",label:"Content",type:"textarea",value:row?.content,length:10000}],v=>api(row?"/notices/"+row.notice_id:"/notices",row?"PATCH":"POST",v));}
function editPayment(row){openEditor("Record payment",[{name:"amount",label:"Amount (₹)",type:"number",min:0.01,max:num(row.balance),step:"0.01",value:row.balance},{name:"payment_method",label:"Payment method",value:"cash",options:["cash","upi","card"]}],v=>api("/fines/"+row.fine_id+"/payments","POST",{...v,amount:v.amount}));}
async function action(name,id){
  const row = state.rows.find(r=>Number(r.equipment_id)===id && state.page==="equipment" || Number(r.event_id)===id && state.page==="events" || Number(r.notice_id)===id && state.page==="notices" || Number(r.fine_id)===id && state.page==="fines");
  if(name.startsWith("navigate-"))return navigate(name.slice(9));
  if(name==="equipment-add")return editEquipment();
  if(name==="equipment-edit"&&row)return editEquipment(row);
  if(name==="event-add")return editEvent();
  if(name==="event-edit"&&row)return editEvent(row);
  if(name==="notice-add")return editNotice();
  if(name==="notice-edit"&&row)return editNotice(row);
  if(name==="payment"&&row)return editPayment(row);
  if(name==="event-participants"){
    const r=await api("/events/"+id+"/registrations");
    $("editor-title").textContent="Event participants";
    $("editor-fields").innerHTML=table(["Student","Email","Status"],r.data.map(x=>[esc(x.full_name),esc(x.email),pill(x.status)]));
    $("save-editor").hidden=true;state.editorSubmit=null;errorMessage($("editor-error"),"");$("editor").showModal();return;
  }
  const ops={
    "borrow":["/borrowings","POST",{equipment_id:id},null],
    "return":["/borrowings/"+id+"/return","POST",{},"Confirm that the equipment has been physically returned?"],
    "waiting-cancel":["/waiting-list/"+id+"/cancel","POST",{},"Cancel this waiting request?"],
    "equipment-delete":["/equipment/"+id,"DELETE",{},"Permanently delete this equipment record?"],
    "event-register":["/events/"+id+"/register","POST",{},null],
    "event-withdraw":["/events/"+id+"/cancel-registration","POST",{},"Cancel your registration?"],
    "event-cancel":["/events/"+id,"PATCH",{status:"cancelled"},"Cancel the event and its registrations?"],
    "event-complete":["/events/"+id,"PATCH",{status:"completed"},"Mark this event completed?"],
    "notice-delete":["/notices/"+id,"DELETE",{},"Delete this notice?"]
  };
  const o=ops[name];if(!o)return;
  if(o[3]&&!window.confirm(o[3]))return;
  const r=await api(o[0],o[1],o[2]);flash(r.message || "Operation successful");await navigate(state.page,true);
}
$("content").addEventListener("click",async e=>{
  const b=e.target.closest("[data-action]");if(!b||state.busy)return;
  state.busy=true;b.disabled=true;
  try{await action(b.dataset.action,Number(b.dataset.id));}catch(err){if(err.status===401)showAuth("Please sign in again.");else flash(err.message,true);}finally{state.busy=false;b.disabled=false;}
});
(async()=>{
  try{const result=await api("/auth/me");showShell(result.user);}catch(e){if(e.status===401)showAuth();else showAuth("Could not reach the backend: "+e.message);}
})();
