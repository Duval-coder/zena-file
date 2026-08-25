const $=s=>document.querySelector(s);if(localStorage.getItem('gce-theme')==='dark')document.body.classList.add('dark');const savedLanguage=localStorage.getItem('gce-language');if(savedLanguage==='en'||savedLanguage==='fr')document.documentElement.lang=savedLanguage;const languageToggle=$('#languageToggle');if(languageToggle)languageToggle.textContent=document.documentElement.lang==='fr'?'EN':'FR';languageToggle?.addEventListener('click',()=>{document.documentElement.lang=document.documentElement.lang==='fr'?'en':'fr';localStorage.setItem('gce-language',document.documentElement.lang);languageToggle.textContent=document.documentElement.lang==='fr'?'EN':'FR'});fetch('/api/me').then(r=>r.json()).then(d=>{if(d.user&&$('#welcomeName'))$('#welcomeName').textContent=', '+d.user.name+'.'});
if($('#globalTutorForm'))$('#globalTutorForm').onsubmit=async e=>{e.preventDefault();let i=$('#globalTutorQuestion'),b=$('#globalTutorAnswer');if(!i.value.trim())return;b.textContent='Thinking...';let r=await fetch('/api/tutor',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:i.value,language:document.documentElement.lang||'en'})}),d=await r.json();b.textContent=d.error||d.answer+(d.notice?' '+d.notice:'');i.value=''};
if($('#paperGrid')){let load=async()=>{let p=new URLSearchParams({q:$('#paperSearch').value,level:$('#levelFilter').value}),a=await(await fetch('/api/papers?'+p)).json();$('#paperGrid').innerHTML=a.map(x=>`<article class="paper-card"><div class="paper-color ${x.accent}"></div><span class="tag">${x.level.toUpperCase()}</span><h3>${x.subject}</h3><p>${x.year} • ${x.paper} • ${x.size}</p><a class="download" target="_blank" rel="noopener" href="${x.source_url||'#'}">↗</a></article>`).join('')||'<p>No papers match.</p>'};$('#paperSearch').oninput=load;$('#levelFilter').onchange=load;load()}
if($('#generatePaper'))$('#generatePaper').onclick=async()=>{let b=$('#generatePaper');b.disabled=true;b.textContent='Generating...';let d=await(await fetch('/api/papers/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:$('#generateSubject').value,level:$('#generateLevel').value,year:$('#generateYear').value})})).json();$('#generatedPaper').textContent=d.title+'\n\n'+d.content;b.disabled=false;b.textContent='Generate another paper →'};
let quizQuestions=[];let quizIndex=0;let quizAnswers={};let quizStarted=false;

function escapeHtml(value){
  return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));
}
function quizSubject(){return $('#quizSubject')?.value||'Mathematics';}
function renderQuiz(){
  const panel=$('#quizPanel'); if(!panel||!quizQuestions.length)return;
  const q=quizQuestions[quizIndex];
  panel.hidden=false;
  $('#quizProgress').textContent=`Question ${quizIndex+1} of ${quizQuestions.length}`;
  $('#quizProgressBar').style.width=`${((quizIndex+1)/quizQuestions.length)*100}%`;
  $('#quizQuestion').textContent=q.prompt;
  $('#quizOptions').innerHTML=q.options.map((option,i)=>{
    const selected=quizAnswers[q.id]===i;
    return `<button type="button" class="quiz-option-button ${selected?'selected':''}" data-option="${i}">
      <span class="option-letter">${String.fromCharCode(65+i)}</span><span>${escapeHtml(option)}</span>
    </button>`;
  }).join('');
  $('#quizOptions').querySelectorAll('[data-option]').forEach(button=>{
    button.onclick=()=>{
      quizAnswers[q.id]=Number(button.dataset.option);
      renderQuiz();
    };
  });
  $('#quizPrev').disabled=quizIndex===0;
  $('#quizNext').hidden=quizIndex===quizQuestions.length-1;
  $('#quizFinish').hidden=quizIndex!==quizQuestions.length-1;
  const answered=Object.keys(quizAnswers).length;
  $('#quizScorePreview').textContent=`${answered} answered`;
}
async function startQuiz(){
  const subject=quizSubject();
  const button=$('#startQuiz');
  button.disabled=true; button.textContent='Loading 30 questions...';
  $('#quizResult').textContent='';
  try{
    const response=await fetch(`/api/quiz?subject=${encodeURIComponent(subject)}&level=${encodeURIComponent($('#quizLevel')?.value||'A-Level')}&count=30`);
    const data=await response.json();
    if(!response.ok||!Array.isArray(data.questions)||data.questions.length<30)throw new Error(data.error||'The question generator did not return 30 questions.');
    quizQuestions=data.questions; quizIndex=0; quizAnswers={}; quizStarted=true; window.quizToken=data.token||null; renderQuiz();
    $('#quizPanel').scrollIntoView({behavior:'smooth',block:'start'});
  }catch(error){
    $('#quizResult').textContent=error.message||'Unable to load the quiz.';
  }finally{
    button.disabled=false;button.textContent='Restart 30-question quiz →';
  }
}
async function finishQuiz(){
  if(!quizQuestions.length)return;
  if(Object.keys(quizAnswers).length<quizQuestions.length){
    $('#quizResult').textContent=`Please answer all ${quizQuestions.length} questions before finishing.`;
    return;
  }
  const payload={answers:{}}; quizQuestions.forEach(q=>payload.answers[q.id]=quizAnswers[q.id]); if(window.quizToken)payload.token=window.quizToken;
  const response=await fetch('/api/quiz/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const result=await response.json();
  if(!response.ok){$('#quizResult').textContent=result.error||'Unable to submit quiz.';return;}
  $('#quizResult').innerHTML=`<div class="quiz-total-score"><span>Total score</span><strong>${result.score} / ${result.total}</strong><b>${result.percentage}%</b></div><p>Great work. Start another subject whenever you are ready.</p>`;
  $('#quizPanel').hidden=true;
  $('#quizResult').scrollIntoView({behavior:'smooth',block:'center'});
}
if($('#startQuiz'))$('#startQuiz').onclick=startQuiz;
if($('#quizPrev'))$('#quizPrev').onclick=()=>{if(quizIndex>0){quizIndex--;renderQuiz()}};
if($('#quizNext'))$('#quizNext').onclick=()=>{if(quizIndex<quizQuestions.length-1){quizIndex++;renderQuiz()}};
if($('#quizFinish'))$('#quizFinish').onclick=finishQuiz;

if($('#generateQuiz'))$('#generateQuiz').onclick=async()=>{
  const button=$('#generateQuiz'); const output=$('#aiQuizOutput'); const list=$('#aiQuizQuestions');
  button.disabled=true; button.textContent='Generating...'; output.hidden=false; list.innerHTML='<p>Asking Mistral for original questions...</p>';
  try{
    const response=await fetch('/api/quiz/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:quizSubject(),level:$('#generateLevel')?.value||'A-Level',count:5})});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error+(data.detail?` ${data.detail}`:''));
    list.innerHTML=data.map((q,i)=>`<article class="ai-question"><strong>${i+1}. ${escapeHtml(q.prompt)}</strong>${q.options.map((o,n)=>`<div><b>${String.fromCharCode(65+n)}</b> ${escapeHtml(o)}</div>`).join('')}</article>`).join('');
    $('#aiQuizStatus').textContent='Generated by Mistral';
  }catch(error){
    list.innerHTML=`<p class="error-text">${escapeHtml(error.message||'Unable to generate questions.')}</p>`;
    $('#aiQuizStatus').textContent='Generation failed';
  }finally{button.disabled=false;button.textContent='Generate AI sample →';}
};

if($('#historyList'))fetch('/api/history').then(r=>r.ok?r.json():[]).then(a=>{$('#historyList').innerHTML=a.map(x=>`<div class="history-item"><strong>${x.subject}</strong><span>${x.year} • ${x.status}</span><b>${x.score??'—'}</b></div>`).join('')||'<span>No sessions yet.</span>'});
let activeGroup=null,groups=[];async function renderGroups(){if(!$('#groupList'))return;let r=await fetch('/api/groups');if(!r.ok)return;groups=await r.json();$('#groupList').innerHTML=groups.map(g=>`<button class="group-item" data-group="${g.id}"><strong>${g.name}</strong><span>${g.members} members • ${g.locked?'locked':'open'}</span></button>`).join('')||'<span>No groups yet.</span>';document.querySelectorAll('.group-item').forEach(b=>b.onclick=()=>{activeGroup=groups.find(g=>String(g.id)===b.dataset.group);$('#groupName').value=activeGroup.name;$('#toggleChat').textContent=activeGroup.locked?'Unlock chat':'Lock chat';$('#toggleChat').disabled=!activeGroup.creator;$('#deleteGroup').disabled=!activeGroup.creator;$('#removeMemberForm button').disabled=!activeGroup.creator;$('#groupMessage').disabled=activeGroup.locked;$('#chatState').textContent=activeGroup.locked?'Chat is locked.':'Chat is open.';loadMessages()})}async function loadMessages(){let a=await(await fetch(`/api/groups/${activeGroup.id}/messages`)).json();$('#groupChat').innerHTML=a.map(m=>`<div class="chat-message ${m.mine?'user':'bot'}"><b>${m.name}</b><br><span>${m.body}</span>${m.mine?`<div class="message-actions"><button data-edit="${m.id}">Edit</button><button data-delete="${m.id}">Delete</button></div>`:''}</div>`).join('')||'<div class="chat-message bot">No messages yet.</div>';document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=async()=>{let s=b.closest('.chat-message').querySelector('span'),i=document.createElement('input');i.value=s.textContent;i.className='message-edit-input';s.replaceWith(i);b.textContent='Save';b.onclick=async()=>{await fetch(`/api/groups/${activeGroup.id}/messages/${b.dataset.edit}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({body:i.value})});loadMessages()}});document.querySelectorAll('[data-delete]').forEach(b=>b.onclick=async()=>{await fetch(`/api/groups/${activeGroup.id}/messages/${b.dataset.delete}`,{method:'DELETE'});loadMessages()})}
if($('#createGroupForm'))$('#createGroupForm').onsubmit=async e=>{e.preventDefault();let r=await fetch('/api/groups',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:$('#newGroupName').value})}),d=await r.json();if(!r.ok)return $('#groupStatus').textContent=d.error;$('#newGroupName').value='';$('#groupStatus').textContent=`Created ${d.name}. Select it below.`;renderGroups()};if($('#addMemberForm'))$('#addMemberForm').onsubmit=async e=>{e.preventDefault();if(!activeGroup)return $('#groupStatus').textContent='Select a group first.';let r=await fetch(`/api/groups/${activeGroup.id}/members`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:$('#memberUsername').value})}),d=await r.json();$('#groupStatus').textContent=r.ok?`${d.name} was added.`:d.error;renderGroups()};if($('#removeMemberForm'))$('#removeMemberForm').onsubmit=async e=>{e.preventDefault();if(!activeGroup)return $('#groupStatus').textContent='Select a group first.';let r=await fetch(`/api/groups/${activeGroup.id}/members`,{method:'DELETE',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:$('#removeUsername').value})}),d=await r.json();$('#groupStatus').textContent=r.ok?`${d.name} was removed.`:d.error;renderGroups()};
if($('#deleteGroup'))$('#deleteGroup').onclick=async()=>{if(!activeGroup)return;let r=await fetch(`/api/groups/${activeGroup.id}`,{method:'DELETE'}),d=await r.json();$('#groupStatus').textContent=r.ok?'Group deleted.':d.error;activeGroup=null;renderGroups()};if($('#saveGroupName'))$('#saveGroupName').onclick=async()=>{if(!activeGroup)return;await fetch(`/api/groups/${activeGroup.id}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:$('#groupName').value})});renderGroups()};if($('#leaveGroup'))$('#leaveGroup').onclick=async()=>{if(!activeGroup)return;await fetch(`/api/groups/${activeGroup.id}/membership`,{method:'DELETE'});activeGroup=null;renderGroups()};if($('#toggleChat'))$('#toggleChat').onclick=async()=>{if(!activeGroup||!activeGroup.creator)return;activeGroup.locked=!activeGroup.locked;await fetch(`/api/groups/${activeGroup.id}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({locked:activeGroup.locked})});renderGroups()};if($('#groupForm'))$('#groupForm').onsubmit=async e=>{e.preventDefault();if(!activeGroup)return;let i=$('#groupMessage');let r=await fetch(`/api/groups/${activeGroup.id}/messages`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({body:i.value})}),d=await r.json();if(!r.ok)return $('#chatState').textContent=d.error;i.value='';loadMessages()};document.querySelectorAll('.emoji-row button').forEach(b=>b.onclick=()=>{if($('#groupMessage')&&!$('#groupMessage').disabled)$('#groupMessage').value+=b.textContent});renderGroups();document.querySelectorAll('.task-toggle').forEach(b=>b.onclick=()=>{let t=b.closest('.task');t.classList.toggle('done');t.querySelector('time').textContent=t.classList.contains('done')?'DONE':'UP NEXT';b.textContent=t.classList.contains('done')?'✓':''});if($('#addTaskForm'))$('#addTaskForm').onsubmit=e=>{e.preventDefault();let i=$('#newTask'),t=document.createElement('div');if(!i.value.trim())return;t.className='task';t.innerHTML=`<button class="check task-toggle"></button><div><strong>${i.value}</strong><small>Personal study task</small></div><time>UP NEXT</time>`;$('#addTaskForm').before(t);i.value='';t.querySelector('.task-toggle').onclick=()=>{t.classList.toggle('done');t.querySelector('time').textContent=t.classList.contains('done')?'DONE':'UP NEXT'}};

if($('#mistralQuizButton'))$('#mistralQuizButton').onclick=async()=>{const b=$('#mistralQuizButton'),out=$('#mistralQuizOutput');b.disabled=true;b.textContent='Generating...';out.innerHTML='<p>Generating original questions...</p>';try{const r=await fetch('/api/quiz/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:$('#mistralSubject').value,level:$('#mistralLevel').value,count:Number($('#mistralCount').value)})});const d=await r.json();if(!r.ok)throw new Error(d.error||'Generation failed.');out.innerHTML=d.map((q,i)=>`<article class="ai-question"><strong>${i+1}. ${escapeHtml(q.prompt)}</strong>${q.options.map((o,n)=>`<div><b>${String.fromCharCode(65+n)}</b> ${escapeHtml(o)}</div>`).join('')}</article>`).join('')}catch(e){out.innerHTML=`<p class="error-text">${escapeHtml(e.message)}</p>`}finally{b.disabled=false;b.textContent='Generate quiz →'}};
if($('#mistralPaperButton'))$('#mistralPaperButton').onclick=async()=>{const b=$('#mistralPaperButton'),out=$('#mistralPaperOutput');b.disabled=true;b.textContent='Generating...';try{const r=await fetch('/api/papers/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:$('#mistralPaperSubject').value,level:$('#mistralPaperLevel').value,year:$('#mistralPaperYear').value})});const d=await r.json();if(!r.ok)throw new Error(d.error||'Generation failed.');out.textContent=d.title+'\n\n'+d.content}catch(e){out.textContent=e.message}finally{b.disabled=false;b.textContent='Generate paper →'}};
if($('#mistralChatForm'))$('#mistralChatForm').onsubmit=async e=>{e.preventDefault();const q=$('#mistralQuestion'),a=$('#mistralAnswer');a.textContent='Thinking...';try{const r=await fetch('/api/tutor',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q.value,language:document.documentElement.lang||'en'})});const d=await r.json();a.textContent=d.answer||d.error||'No answer returned.'}catch(err){a.textContent='Unable to contact Mistral.'}};

async function loadSubjects(){
  const subjectSets=await (await fetch('/api/subjects')).json();
  const selectorPairs=[
    ['#quizLevel','#quizSubject','#quizSubjects'],
    ['#generateLevel','#generateSubject','#generateSubjects'],
    ['#mistralLevel','#mistralSubject','#mistralSubjects'],
    ['#mistralPaperLevel','#mistralPaperSubject','#mistralPaperSubjects']
  ];
  selectorPairs.forEach(([levelSelector,subjectSelector,listSelector])=>{
    const levelSelect=$(levelSelector),subjectInput=$(subjectSelector),subjectList=$(listSelector);
    if(!levelSelect||!subjectInput||!subjectList)return;
    const update=()=>{
      const subjects=subjectSets[levelSelect.value]||[];
      subjectList.innerHTML=subjects.map(subject=>`<option value="${escapeHtml(subject)}"></option>`).join('');
      if(!subjects.includes(subjectInput.value))subjectInput.value=subjects[0]||'';
    };
    levelSelect.addEventListener('change',update);
    update();
  });
}

loadSubjects();
