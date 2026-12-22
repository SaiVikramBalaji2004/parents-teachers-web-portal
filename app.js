const root = document.querySelector('#root');
const modal = document.querySelector('#modal');
let state = null, csrf = '', page = 'Dashboard', demo = false, selectedStudent = null, thread = null, connectionIssue = '';
const icons = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  users:'<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.9M16 3.2a4 4 0 0 1 0 7.6"/>',
  book:'<path d="M12 6c-3-2-6-2-9-1v13c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zM12 6v13"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h2m4 0h2m-8 3h2"/>',
  bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 20h4"/>',
  chat:'<path d="M21 11a8 8 0 0 1-8 8H8l-5 3 1.5-5A8 8 0 1 1 21 11z"/>',
  settings:'<path d="M12 3l2 3 3-.5.5 3 3 2-2 2 .5 3-3 1-2 3-3-2-3 .5-1-3-3-2 2-2-.5-3 3-1z"/><circle cx="12" cy="12" r="3"/>',
  chart:'<path d="M4 20h17M7 16v-5m5 5V5m5 11V8"/>',
  check:'<path d="m5 12 5 5L20 7"/>',
  arrow:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
  download:'<path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  logout:'<path d="M10 4H4v16h6m4-13 5 5-5 5m-6-5h11"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  file:'<path d="M6 3h8l5 5v13H6zM14 3v6h5M9 13h7m-7 4h7"/>',
  cap:'<path d="m2 9 10-5 10 5-10 5zM6 11v6c4 3 8 3 12 0v-6m4-2v7"/>'
};
function icon(name, size=20) { return '<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(icons[name]||'')+'</svg>'; }
function esc(v) { return String(v ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function initials(n) { return n.split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase(); }
function avatar(n, i=0) { return '<span class="avatar tone-'+(i%6)+'">'+esc(initials(n))+'</span>'; }
function roleName(r) { return ({classroom:'Classroom teacher',subject:'Subject teacher',parent:'Parent',admin:'Administrator'})[r]; }
function avg(s) { const m=s.marks||[]; return m.length ? 100*m.reduce((a,x)=>a+x.score,0)/m.reduce((a,x)=>a+x.maximum,0) : null; }
function pct(n) { return n==null?'—':Math.round(n)+'%'; }
function toast(msg) { const t=document.querySelector('#toast'); t.textContent=msg; t.classList.add('show'); clearTimeout(toast.timer); toast.timer=setTimeout(()=>t.classList.remove('show'),3500); }
async function request(path, method='GET', data) {
  let res;
  try {
    res=await fetch(path,{method,headers:{...(data!==undefined?{'Content-Type':'application/json'}:{}),...(csrf?{'X-CSRF-Token':csrf}:{})},body:data===undefined?undefined:JSON.stringify(data)});
  } catch {
    throw Error('Cannot connect to the portal server. Make sure python portal.py is running.');
  }
  const body=await res.text();
  let json;
  try { json=JSON.parse(body); }
  catch { throw Error('The portal server returned an invalid response. Open the address printed by python portal.py.'); }
  if(!json || typeof json!=='object') throw Error('The portal server returned an invalid response.');
  if(!res.ok) throw Error(json.error||'Request failed');
  return json;
}
async function refresh() { state=await request('/api/bootstrap'); render(); }
async function connectPortal() {
  if(location.protocol==='file:') {
    connectionIssue='This page was opened as a file. The login needs the Python server.';
    loginView(); return;
  }
  try {
    const config=await request('/api/config');
    if(typeof config.demo!=='boolean') throw Error('This address is not the portal server.');
    demo=config.demo; connectionIssue='';
  } catch {
    connectionIssue='This address is not responding as the portal server. Use the address printed in the terminal.';
    loginView(); return;
  }
  try { csrf=(await request('/api/session')).csrf; await refresh(); }
  catch { loginView(); }
}
async function login(email,password) {
  const r=await request('/api/login','POST',{email,password}); csrf=r.csrf;
  page='Dashboard'; thread=null; selectedStudent=null; await refresh();
}
function brand() { return '<div class="brand"><span class="brand-mark">'+icon('cap',26)+'</span><span>Campus<span class="brand-light">Bridge</span><small>SCHOOL PORTAL</small></span></div>'; }
function loginView() {
  root.innerHTML='<main class="login-shell"><section class="login-art">'+brand()+
    '<div class="login-copy"><div class="eyebrow light">CONNECTED SCHOOL COMMUNITY</div><h1>Every student.<br>One connected portal.</h1><p>Bring teachers and families together around student progress, attendance and school updates.</p>'+
    '<div class="art-card"><span class="art-icon">'+icon('chart',28)+'</span><div><b>Student progress</b><small>Learning insights in one place</small></div><span class="art-check">'+icon('check')+'</span></div></div><div class="login-foot">CampusBridge · School communication</div></section>'+
    '<section class="login-form"><div class="login-inner"><div class="eyebrow">WELCOME BACK</div><h2>Sign in to your portal</h2><p class="muted">Use your school account to continue.</p>'+
    (connectionIssue?'<div class="connection-alert" role="alert"><b>Portal server unavailable</b><p>'+esc(connectionIssue)+'</p><p>Run <code>python portal.py</code> in the project folder, then open <a href="http://127.0.0.1:8000">http://127.0.0.1:8000</a>.</p><button class="secondary" data-action="retry-connection">Retry connection</button></div>':'')+
    '<form id="login-form"><label>Email address<input name="email" type="email" placeholder="you@school.edu" required autocomplete="username"></label>'+
    '<label>Password<input name="password" type="password" placeholder="Enter your password" required autocomplete="current-password"></label>'+
    '<p class="form-error" role="alert" hidden></p><button class="primary wide" type="submit" '+(connectionIssue?'disabled':'')+'>Sign in '+icon('arrow',18)+'</button></form>'+
    (demo?'<div class="demo-box"><b>Explore the demo</b><p>Choose a role to open its workspace.</p><div class="demo-buttons">'+
      [['Classroom teacher','classroom'],['Subject teacher','subject'],['Parent','parent'],['Administrator','admin']].map(([label,id])=>'<button data-demo="'+id+'">'+label+'</button>').join('')+'</div></div>':'')+
    '</div></section></main>';
}
const navItems=[['Dashboard','grid'],['Students','users'],['Gradebook','book'],['Attendance','calendar'],['Announcements','bell'],['Inbox','chat']];
function render() {
  if(!state) return loginView();
  const u=state.user, parent=u.role==='parent';
  const nav=navItems.concat(u.role==='admin'?[['Administration','settings']]:[]);
  if(!nav.some(x=>x[0]===page)) page='Dashboard';
  const unread=state.messages.filter(m=>m.recipient===u.id).length;
  root.innerHTML='<div class="app"><aside class="sidebar" id="sidebar">'+brand()+
    '<div class="nav-label">WORKSPACE</div><nav>'+nav.map(([name,ic])=>'<button class="nav-item '+(page===name?'active':'')+'" data-page="'+name+'">'+icon(ic)+'<span>'+name+'</span>'+
      (name==='Inbox'&&unread?'<i class="nav-count">'+unread+'</i>':'')+'</button>').join('')+'</nav>'+
    '<div class="side-bottom"><a class="guide-link" href="/guide.pdf" download>'+icon('file',18)+' Portal guide</a>'+
    '<div class="side-profile">'+avatar(u.name,u.id)+'<div><b>'+esc(u.name)+'</b><small>'+roleName(u.role)+'</small></div></div>'+
    '<button class="signout" data-action="password">'+icon('settings',18)+' Change password</button>'+
    '<button class="signout" data-action="logout">'+icon('logout',18)+' Sign out</button></div></aside>'+
    '<div class="main"><header class="topbar"><button class="menu-toggle" data-action="menu" aria-label="Toggle navigation">'+icon('menu')+'</button>'+
    '<div class="breadcrumb">Workspace <span>/</span> <b>'+page+'</b></div><div class="top-right"><span class="date">'+new Intl.DateTimeFormat('en',{weekday:'short',month:'short',day:'numeric'}).format(new Date())+'</span>'+
    '<button class="icon-button" data-page="Announcements" aria-label="Announcements">'+icon('bell')+'</button>'+avatar(u.name,u.id)+'</div></header>'+
    '<main class="content" id="content">'+(page==='Dashboard'?dashboard():page==='Students'?studentsView():page==='Gradebook'?gradebook():page==='Attendance'?attendance():page==='Announcements'?announcements():page==='Inbox'?inbox():administration())+'</main></div></div>';
}
function heading(title,subtitle,actions='') { return '<div class="page-heading"><div><div class="eyebrow">CAMPUSBRIDGE WORKSPACE</div><h1>'+title+'</h1><p>'+subtitle+'</p></div><div class="actions">'+actions+'</div></div>'; }
function btn(label,action,ic='plus',primary=false,extra='') { return '<button class="'+(primary?'primary':'secondary')+'" data-action="'+action+'" '+extra+'>'+icon(ic,17)+' '+label+'</button>'; }
function dashboard() {
  const u=state.user, ss=state.students, parent=u.role==='parent';
  const marks=ss.flatMap(s=>s.marks);
  const avgMark=marks.length?100*marks.reduce((a,m)=>a+m.score,0)/marks.reduce((a,m)=>a+m.maximum,0):null;
  const attendanceValues=ss.map(s=>s.attendance).filter(n=>n!=null);
  const att=attendanceValues.length?attendanceValues.reduce((a,n)=>a+n,0)/attendanceValues.length:null;
  const classNames=[...new Set(ss.map(s=>s.class_name))];
  const metrics=[
    ['users',parent?'Linked children':'Total students',ss.length,'Across your workspace','blue'],
    ['chart','Average score',pct(avgMark),'Based on recorded marks','violet'],
    ['calendar','Attendance',pct(att),'Average attendance','green'],
    ['bell','Announcements',state.announcements.length,'School and class updates','amber']];
  return '<div class="welcome"><div class="welcome-text"><div class="eyebrow light">YOUR '+(parent?'FAMILY':'SCHOOL')+' WORKSPACE</div>'+
    '<h1>Welcome, '+esc(u.name.split(' ')[0])+' <span class="wave">✦</span></h1><p>'+(parent?'Here is your child’s learning overview.':'Here’s what’s happening in your classroom today.')+'</p>'+
    '<div class="welcome-tags"><span>'+icon('cap',15)+' '+roleName(u.role)+'</span><span>'+icon('book',15)+' '+esc(classNames.length===1?classNames[0]:classNames.length+' classrooms')+'</span></div></div>'+
    '<div class="hero-art" aria-hidden="true"><div class="orb"></div><div class="art-sheet"><div class="sheet-top"><i></i><i></i><i></i></div><div class="sheet-line"></div><div class="sheet-bars"><i></i><i></i><i></i><i></i><i></i></div></div><div class="art-badge">'+icon('check',22)+'</div></div></div>'+
    '<div class="metric-grid">'+metrics.map(([ic,label,val,sub,col])=>'<div class="metric"><div class="metric-top"><span class="metric-icon '+col+'">'+icon(ic,21)+'</span></div><div class="metric-val">'+val+'</div><b>'+label+'</b><small>'+sub+'</small></div>').join('')+'</div>'+
    '<div class="dashboard-grid"><section class="panel"><div class="panel-head"><div><div class="eyebrow">ACADEMICS</div><h2>Subject performance</h2></div><span class="pill">All records</span></div>'+
    subjectChart(marks)+'</section><section class="panel"><div class="panel-head"><div><div class="eyebrow">SCHOOL UPDATES</div><h2>Announcements</h2></div></div>'+
    (state.announcements.slice(0,3).map(a=>announcementCard(a,true)).join('')||empty('No announcements yet.'))+
    '<button class="text-link" data-page="Announcements">View all updates '+icon('arrow',16)+'</button></section></div>'+
    '<section class="panel roster"><div class="panel-head"><div><div class="eyebrow">STUDENT RECORDS</div><h2>'+(parent?'Your children':'Class roster')+'</h2></div><button class="text-link" data-page="Students">View students '+icon('arrow',16)+'</button></div>'+studentTable(ss.slice(0,5))+'</section>';
}
function subjectChart(marks) {
  const groups={};
  marks.forEach(m=>{const g=groups[m.subject]??={score:0,max:0};g.score+=m.score;g.max+=m.maximum;});
  return Object.keys(groups).length?'<div class="chart-list">'+Object.entries(groups).map(([name,g],i)=>{
    const p=Math.round(g.score/g.max*100);
    return '<div class="chart-row"><div><b>'+esc(name)+'</b><span>'+p+'%</span></div><div class="track"><i class="bar-'+i%4+'" style="width:'+p+'%"></i></div></div>';
  }).join('')+'</div>':empty('No marks recorded yet.');
}
function empty(msg) { return '<div class="empty">'+esc(msg)+'</div>'; }
function studentTable(ss) {
  if(!ss.length) return empty('No students to display.');
  return '<div class="table-wrap"><table><thead><tr><th>Student</th><th>Classroom</th><th>Average</th><th>Attendance</th><th></th></tr></thead><tbody>'+
    ss.map((s,i)=>'<tr><td><div class="person">'+avatar(s.name,s.id+i)+'<div><b>'+esc(s.name)+'</b><small>Roll #'+s.id+'</small></div></div></td>'+
      '<td>'+esc(s.class_name)+'</td><td><span class="score">'+pct(avg(s))+'</span></td><td>'+pct(s.attendance)+'</td>'+
      '<td><button class="text-link" data-action="student" data-id="'+s.id+'">View '+icon('arrow',15)+'</button></td></tr>').join('')+'</tbody></table></div>';
}
function studentsView() {
  const can=['admin','classroom'].includes(state.user.role);
  return heading('Students','Browse the student records available to your account.',
    '<a class="secondary" href="/api/export">'+icon('download',17)+' Export CSV</a>'+(can?btn('Add student','add-student','plus',true):''))+
    '<section class="panel"><div class="toolbar"><div class="search">'+icon('search',18)+'<input id="student-search" placeholder="Search name or classroom"></div>'+
    '<select id="student-sort" aria-label="Sort students"><option value="name">Sort by name</option><option value="score">Sort by score</option><option value="roll">Sort by roll</option></select></div><div id="student-results">'+studentTable(state.students)+'</div></section>';
}
function gradebook() {
  const can=state.user.role!=='parent';
  const all=state.students.flatMap(s=>s.marks.map(m=>({...m,student:s.name})));
  return heading('Gradebook','Subject marks and assessment remarks.',can?btn('Record marks','add-mark','plus',true):'')+
    '<section class="panel"><div class="table-wrap"><table><thead><tr><th>Student</th><th>Subject</th><th>Assessment</th><th>Score</th><th>Remarks</th><th></th></tr></thead><tbody>'+
    all.map(m=>'<tr><td>'+esc(m.student)+'</td><td>'+esc(m.subject)+'</td><td>'+esc(m.exam)+'</td><td><span class="score">'+m.score+' / '+m.maximum+'</span></td><td>'+esc(m.remarks||'—')+'</td><td>'+
      (can?'<button class="text-link" data-action="edit-mark" data-id="'+m.id+'">Edit</button>':'')+'</td></tr>').join('')+'</tbody></table></div>'+(all.length?'':empty('No marks recorded.'))+'</section>';
}
function attendance() {
  const can=state.user.role!=='parent';
  return heading('Attendance','Review classroom and subject attendance percentages.',
    can?btn('Record subject attendance','add-attendance','plus',true):'')+'<section class="panel">'+
    state.students.map(s=>'<div class="attendance-row"><div class="person">'+avatar(s.name,s.id)+'<div><b>'+esc(s.name)+'</b><small>'+esc(s.class_name)+'</small></div></div>'+
      '<div class="attendance-track"><div class="track"><i class="'+(s.attendance<85?'bar-3':'bar-2')+'" style="width:'+(s.attendance??0)+'%"></i></div><b>'+pct(s.attendance)+'</b></div>'+
      (['admin','classroom'].includes(state.user.role)?'<button class="text-link" data-action="edit-student" data-id="'+s.id+'">Update</button>':'')+'</div>').join('')+'</section>';
}
function announcementCard(a,compact=false) {
  return '<article class="announcement '+(compact?'compact':'')+'"><span class="announcement-icon">'+icon('bell',17)+'</span><div><b>'+esc(a.title)+'</b>'+
    '<small>'+esc(a.subject||a.class_name||'School')+' · '+esc(a.created.slice(0,10))+'</small>'+
    (compact?'':'<p>'+esc(a.body)+'</p><small>Posted by '+esc(a.author_name)+'</small>')+'</div></article>';
}
function announcements() {
  return heading('Announcements','Important updates from your school and teachers.',
    state.user.role!=='parent'?btn('New announcement','add-announcement','plus',true):'')+
    '<section class="panel">'+(state.announcements.map(a=>announcementCard(a)).join('')||empty('No announcements yet.'))+'</section>';
}
function inbox() {
  const u=state.user;
  const options=state.students.flatMap(s=>s.contacts.map(c=>({student:s.id,recipient:c.id,subject:c.subject_id||null,
    name:c.name,detail:s.name+' · '+(c.subject||'Classroom')})));
  if(!options.some(o=>key(o)===thread)) thread=options.length?key(options[0]):null;
  const active=options.find(o=>key(o)===thread);
  const msgs=active?state.messages.filter(m=>m.student_id===active.student && m.subject_id===active.subject &&
    ((m.sender===u.id&&m.recipient===active.recipient)||(m.recipient===u.id&&m.sender===active.recipient))):[];
  return heading('Inbox','Private conversations with your school contacts.')+
    '<section class="panel inbox-layout"><div class="threads"><h3>Conversations</h3>'+
    (options.map((o,i)=>'<button class="thread '+(key(o)===thread?'chosen':'')+'" data-action="thread" data-index="'+i+'">'+avatar(o.name,i)+
      '<span><b>'+esc(o.name)+'</b><small>'+esc(o.detail)+'</small></span></button>').join('')||empty('No contacts available.'))+
    '</div><div class="conversation">'+(active?'<div class="conversation-head"><b>'+esc(active.name)+'</b><small>'+esc(active.detail)+'</small></div>'+
    '<div class="messages">'+(msgs.map(m=>'<div class="bubble '+(m.sender===u.id?'mine':'')+'">'+esc(m.body)+'<small>'+esc(m.created)+'</small></div>').join('')||empty('Start a private conversation.'))+
    '</div><form id="message-form"><input name="body" placeholder="Write a message…" maxlength="3000" required><button class="primary" type="submit">Send '+icon('arrow',16)+'</button></form>':empty('Select a contact to start chatting.'))+'</div></section>';
}
function key(o) { return [o.student,o.recipient,o.subject||0].join(':'); }
function contactsList() { return state.students.flatMap(s=>s.contacts.map(c=>({student:s.id,recipient:c.id,subject:c.subject_id||null}))); }
function administration() {
  const userName=id=>state.users.find(u=>u.id===id)?.name||'Account';
  const className=id=>state.classes.find(c=>c.id===id)?.name||'Classroom';
  const subName=id=>state.subjects.find(s=>s.id===id)?.name||'Classroom teacher';
  const studentName=id=>state.students.find(s=>s.id===id)?.name||'Student';
  return heading('Administration','Set up classrooms, subjects and account access.')+
    '<div class="admin-grid">'+[
      ['Add classroom','Create a class or section.','admin-class','cap'],
      ['Add subject','Create a subject for teaching assignments.','admin-subject','book'],
      ['Add account','Create a teacher, parent or administrator account.','admin-user','users'],
      ['Assign teacher','Grant a teacher classroom or subject access.','admin-assign','settings'],
      ['Link parent','Connect a parent account to a student.','admin-link','chat']
    ].map(([title,desc,action,ic])=>'<section class="panel admin-card"><span class="metric-icon blue">'+icon(ic)+'</span><h2>'+title+'</h2><p>'+desc+'</p>'+
      btn('Open',action,'arrow')+'</section>').join('')+'</div>'+
    '<section class="panel"><h2>Accounts</h2><div class="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th></tr></thead><tbody>'+
    state.users.map(u=>'<tr><td>'+esc(u.name)+'</td><td>'+esc(u.email)+'</td><td>'+roleName(u.role)+'</td>'+
      '<td><button class="text-link" data-action="reset-password" data-id="'+u.id+'">Reset password</button></td></tr>').join('')+'</tbody></table></div></section>'+
    '<section class="panel section-gap"><h2>Teaching assignments</h2>'+
    state.assignments.map(a=>'<div class="result-line"><span>'+esc(userName(a.user_id)+' · '+className(a.class_id)+' · '+subName(a.subject_id))+'</span>'+
      '<button class="text-link" data-action="unassign" data-user="'+a.user_id+'" data-class="'+a.class_id+'" data-subject="'+(a.subject_id||'')+'">Remove</button></div>').join('')+'</section>'+
    '<section class="panel section-gap"><h2>Parent links</h2>'+
    state.links.map(a=>'<div class="result-line"><span>'+esc(userName(a.parent_id)+' · '+studentName(a.student_id))+'</span>'+
      '<button class="text-link" data-action="unlink" data-user="'+a.parent_id+'" data-student="'+a.student_id+'">Remove</button></div>').join('')+'</section>';
}
function field(label,name,type='text',value='',extra='') {
  return '<label>'+label+'<input name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+extra+' required></label>';
}
function select(label,name,items,value='') {
  return '<label>'+label+'<select name="'+name+'" required>'+items.map(([id,n])=>'<option value="'+esc(id)+'" '+(String(id)===String(value)?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select></label>';
}
function textarea(label,name,value='',required=true) {
  return '<label>'+label+'<textarea name="'+name+'" maxlength="3000" '+(required?'required':'')+'>'+esc(value)+'</textarea></label>';
}
function openForm(title,fields,endpoint,method='POST') {
  modal.innerHTML='<div class="modal-head"><h2>'+title+'</h2><button class="icon-button" data-action="close" aria-label="Close">×</button></div>'+
    '<form id="modal-form">'+fields+'<div class="modal-actions"><button type="button" class="secondary" data-action="close">Cancel</button>'+
    '<button class="primary" type="submit">Save changes</button></div></form>';
  modal.dataset.endpoint=endpoint; modal.dataset.method=method; modal.showModal();
  filterSubjects(modal.querySelector('form'));
}
function studentDetails(id) {
  const s=state.students.find(x=>x.id===id);
  if(!s) return;
  const can=['admin','classroom'].includes(state.user.role);
  modal.innerHTML='<div class="modal-head"><h2>Student profile</h2><button class="icon-button" data-action="close" aria-label="Close">×</button></div>'+
    '<div class="profile-title">'+avatar(s.name,s.id)+'<div><h2>'+esc(s.name)+'</h2><p>'+esc(s.class_name)+' · Roll #'+s.id+'</p></div></div>'+
    '<div class="profile-stats"><div><small>Average score</small><b>'+pct(avg(s))+'</b></div><div><small>Attendance</small><b>'+pct(s.attendance)+'</b></div></div>'+
    '<h3>Academic results</h3>'+(s.marks.map(m=>'<div class="result-line"><span>'+esc(m.subject)+' · '+esc(m.exam)+'</span><b>'+m.score+' / '+m.maximum+'</b></div>').join('')||empty('No results recorded.'))+
    (s.subject_attendance.length?'<h3 class="section-gap">Subject attendance</h3>'+s.subject_attendance.map(a=>'<div class="result-line"><span>'+esc(a.subject)+'</span><b>'+pct(a.percentage)+'</b></div>').join(''):'')+
    '<div class="modal-actions"><a class="secondary" href="/api/report/'+s.id+'">'+icon('download',17)+' PDF report</a>'+
    (can?btn('Edit student','edit-student','settings',false,'data-id="'+s.id+'"'):'')+'</div>';
  modal.showModal();
}
function openStudent(id) {
  const s=state.students.find(x=>x.id===id);
  if(modal.open) modal.close();
  const classes=state.classes.map(c=>[c.id,c.name]);
  openForm(s?'Edit student':'Add student',field('Student name','name','text',s?.name||'','maxlength="100"')+
    (s?'':select('Classroom','class_id',classes))+field('Attendance (%)','attendance','number',s?.attendance??100,'min="0" max="100" step="0.01"'),
    '/api/students'+(s?'/'+s.id:''),s?'PUT':'POST');
  if(s) {
    const del=document.createElement('button'); del.type='button'; del.className='danger'; del.dataset.action='delete-student'; del.dataset.id=s.id; del.textContent='Delete student';
    modal.querySelector('.modal-actions').prepend(del);
  }
}
function openMark(id) {
  const s=state.students.find(x=>x.marks.some(m=>m.id===id));
  const m=s?.marks.find(x=>x.id===id);
  const students=state.students.map(x=>[x.id,x.name]);
  const subjects=state.subjects.map(x=>[x.id,x.name]);
  openForm(m?'Edit marks':'Record marks',select('Student','student_id',students,s?.id)+select('Subject','subject_id',subjects,m?.subject_id)+
    field('Assessment name','exam','text',m?.exam||'','maxlength="100"')+field('Score','score','number',m?.score??'','min="0" step="0.01"')+
    field('Maximum score','maximum','number',m?.maximum??100,'min="0.01" step="0.01"')+textarea('Remarks','remarks',m?.remarks||'',false),'/api/marks');
  if(m) {
    for(const name of ['student_id','subject_id','exam']) modal.querySelector('[name="'+name+'"]').readOnly=true;
    for(const name of ['student_id','subject_id']) {
      const el=modal.querySelector('[name="'+name+'"]'); el.disabled=true;
      const hidden=document.createElement('input'); hidden.type='hidden'; hidden.name=name; hidden.value=el.value; el.after(hidden);
    }
  }
}
function openAttendance() {
  openForm('Record subject attendance',select('Student','student_id',state.students.map(s=>[s.id,s.name]))+
    select('Subject','subject_id',state.subjects.map(s=>[s.id,s.name]))+
    field('Attendance (%)','percentage','number','','min="0" max="100" step="0.01"'),'/api/attendance');
}
function filterSubjects(form) {
  if(state?.user.role!=='subject'||!form) return;
  const subject=form.querySelector('[name="subject_id"]');
  if(!subject || subject.disabled) return;
  const student=form.querySelector('[name="student_id"]');
  const classroom=form.querySelector('[name="class_id"]');
  const allowed=student?state.students.find(s=>s.id===Number(student.value))?.allowed_subjects:
    state.classes.find(c=>c.id===Number(classroom?.value))?.allowed_subjects;
  const old=subject.value;
  if(allowed) {
    subject.innerHTML=state.subjects.filter(s=>allowed.includes(s.id)).map(s=>'<option value="'+s.id+'">'+esc(s.name)+'</option>').join('');
    if(allowed.includes(Number(old))) subject.value=old;
  }
}
function adminForm(action) {
  const users=state.users||[], classes=state.classes.map(c=>[c.id,c.name]), subjects=state.subjects.map(c=>[c.id,c.name]);
  const userOptions=role=>users.filter(u=>role.includes(u.role)).map(u=>[u.id,u.name+' · '+roleName(u.role)]);
  if(action==='admin-class') openForm('Add classroom',field('Classroom name','name'),'/api/admin/classrooms');
  if(action==='admin-subject') openForm('Add subject',field('Subject name','name'),'/api/admin/subjects');
  if(action==='admin-user') openForm('Add account',field('Full name','name')+field('Email','email','email')+
    field('Initial password','password','password','','minlength="12" autocomplete="new-password"')+
    select('Role','role',[['classroom','Classroom teacher'],['subject','Subject teacher'],['parent','Parent'],['admin','Administrator']]),'/api/admin/users');
  if(action==='admin-assign') openForm('Assign teacher',select('Teacher','user_id',userOptions(['classroom','subject']))+
    select('Classroom','class_id',classes)+select('Subject (used for subject teachers)','subject_id',subjects),'/api/admin/assign');
  if(action==='admin-link') openForm('Link parent',select('Parent','user_id',userOptions(['parent']))+
    select('Student','student_id',state.students.map(s=>[s.id,s.name+' · '+s.class_name])),'/api/admin/link');
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-page],[data-action],[data-demo]'); if(!b) return;
  try {
    if(b.dataset.demo) {
      const emails={classroom:'classroom',subject:'subject',parent:'parent',admin:'admin'};
      b.disabled=true; await login(emails[b.dataset.demo]+'@school.test','PortalDemo123!'); return;
    }
    if(b.dataset.page) { page=b.dataset.page; document.querySelector('#sidebar')?.classList.remove('open'); render(); return; }
    const a=b.dataset.action, id=Number(b.dataset.id);
    if(a==='retry-connection') { await connectPortal(); return; }
    if(a==='logout') { await request('/api/logout','POST',{}); state=null; csrf=''; page='Dashboard'; render(); }
    if(a==='password') openForm('Change password',field('Current password','current','password','','autocomplete="current-password"')+
      field('New password','password','password','','minlength="12" autocomplete="new-password"'),'/api/password');
    if(a==='reset-password') openForm('Reset account password',field('New password','password','password','','minlength="12" autocomplete="new-password"'),'/api/admin/reset-password');
    if(a==='reset-password') modal.dataset.userId=id;
    if(a==='unassign' && confirm('Remove this teaching assignment?')) {
      await request('/api/admin/unassign','POST',{user_id:b.dataset.user,class_id:b.dataset.class,subject_id:b.dataset.subject||null}); await refresh(); toast('Assignment removed.');
    }
    if(a==='unlink' && confirm('Remove this parent link?')) {
      await request('/api/admin/unlink','POST',{user_id:b.dataset.user,student_id:b.dataset.student}); await refresh(); toast('Parent link removed.');
    }
    if(a==='menu') document.querySelector('#sidebar').classList.toggle('open');
    if(a==='close') modal.close();
    if(a==='student') studentDetails(id);
    if(a==='add-student') openStudent();
    if(a==='edit-student') openStudent(id);
    if(a==='delete-student' && confirm('Delete this student and all associated records and messages?')) {
      await request('/api/students/'+id,'DELETE',{}); modal.close(); await refresh(); toast('Student deleted.');
    }
    if(a==='add-mark') openMark();
    if(a==='edit-mark') openMark(id);
    if(a==='add-attendance') openAttendance();
    if(a==='add-announcement') {
      const u=state.user;
      openForm('New announcement',select('Classroom','class_id',state.classes.map(c=>[c.id,c.name]))+
        (u.role==='subject'?select('Subject','subject_id',state.subjects.map(s=>[s.id,s.name])):'')+
        field('Title','title')+textarea('Message','body'),'/api/announcements');
    }
    if(a==='thread') { thread=key(contactsList()[Number(b.dataset.index)]); render(); }
    if(a.startsWith('admin-')) adminForm(a);
  } catch(err) { toast(err.message); b.disabled=false; }
});
document.addEventListener('submit',async e=>{
  const form=e.target; if(!['login-form','modal-form','message-form'].includes(form.id)) return;
  e.preventDefault(); const data=Object.fromEntries(new FormData(form));
  const submit=form.querySelector('[type="submit"]'); submit.disabled=true;
  const errorBox=form.querySelector('.form-error');
  if(errorBox) { errorBox.hidden=true; errorBox.textContent=''; }
  try {
    if(form.id==='login-form') await login(data.email,data.password);
    else if(form.id==='modal-form') {
      if(modal.dataset.endpoint==='/api/admin/reset-password') data.user_id=modal.dataset.userId;
      await request(modal.dataset.endpoint,modal.dataset.method,data); modal.close(); await refresh(); toast('Changes saved.');
    } else {
      const active=contactsList().find(o=>key(o)===thread);
      await request('/api/messages','POST',{...data,student_id:active.student,recipient:active.recipient,subject_id:active.subject});
      await refresh(); toast('Message sent.');
    }
  } catch(err) {
    if(errorBox) { errorBox.textContent=err.message; errorBox.hidden=false; }
    else toast(err.message);
  } finally { submit.disabled=false; }
});
document.addEventListener('input',e=>{
  if(e.target.id==='student-search'||e.target.id==='student-sort') {
    const q=(document.querySelector('#student-search')?.value||'').toLowerCase();
    const sort=document.querySelector('#student-sort')?.value;
    const ss=state.students.filter(s=>(s.name+' '+s.class_name).toLowerCase().includes(q));
    ss.sort((a,b)=>sort==='score'?(avg(b)??-1)-(avg(a)??-1):sort==='roll'?a.id-b.id:a.name.localeCompare(b.name));
    document.querySelector('#student-results').innerHTML=studentTable(ss);
  }
});
document.addEventListener('change',e=>{
  if(['student_id','class_id'].includes(e.target.name)) filterSubjects(e.target.closest('form'));
});
modal.addEventListener('click',e=>{if(e.target===modal) modal.close();});
connectPortal();
if('serviceWorker' in navigator && window.isSecureContext && location.protocol!=='file:') {
  navigator.serviceWorker.register('/sw.js').catch(()=>{});
}
setInterval(async()=>{
  if(!state||page!=='Inbox'||document.hidden||modal.open) return;
  try {
    const latest=await request('/api/bootstrap');
    if(JSON.stringify(latest.messages)===JSON.stringify(state.messages)) return;
    state.messages=latest.messages;
    const active=contactsList().find(o=>key(o)===thread);
    const box=document.querySelector('.messages');
    if(!active||!box) return;
    const msgs=state.messages.filter(m=>m.student_id===active.student&&m.subject_id===active.subject&&
      ((m.sender===state.user.id&&m.recipient===active.recipient)||(m.recipient===state.user.id&&m.sender===active.recipient)));
    box.innerHTML=msgs.map(m=>'<div class="bubble '+(m.sender===state.user.id?'mine':'')+'">'+esc(m.body)+'<small>'+esc(m.created)+'</small></div>').join('')||empty('Start a private conversation.');
    box.scrollTop=box.scrollHeight;
  } catch {}
},8000);
