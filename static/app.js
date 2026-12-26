document.querySelector('#print')?.addEventListener('click',()=>window.print());
document.querySelector('#find')?.addEventListener('input',e=>{
 for(const card of document.querySelectorAll('.searchable')) card.hidden=!card.textContent.toLowerCase().includes(e.target.value.toLowerCase().trim())
});

for(const select of document.querySelectorAll('select[name=track]')){
 const form=select.form;
 function refresh(){
  for(const el of form.querySelectorAll('[data-team]')){
   el.hidden=!!el.dataset.team && el.dataset.team!==select.value;
   (el.querySelector('input')||el).disabled=el.hidden;
  }
  const owner=form.elements.owner;
  if(owner.selectedOptions[0]?.disabled) owner.value=owner.querySelector('option:not(:disabled)').value;
 }
 select.addEventListener('change',refresh);refresh()
}

const modal=document.querySelector('#newProject');
for(const btn of document.querySelectorAll('[data-new]'))btn.onclick=()=>{
 modal.querySelector('details').open=true;
 modal.showModal();
 modal.querySelector('[name=title]').focus();
};
if(modal){
 modal.querySelector('.close').onclick=()=>modal.close();
 modal.querySelector('summary').onclick=e=>e.preventDefault();
 const team=modal.querySelector('[name=track]'),owner=modal.querySelector('[name=owner]');
 function assignLead(){
 const lead=team.selectedOptions[0].text.split(' — ')[1];
 const match=Array.from(owner.options).find(o=>o.text===lead&&!o.disabled);
 if(match)owner.value=match.value;
 }
 team.addEventListener('change',assignLead);assignLead();
}
const jobs=document.querySelector('#jobs');
if(jobs){
 const cards=[...jobs.querySelectorAll('.job')],statusSelect=document.querySelector('#statusFilter'),ownerFilter=document.querySelector('#ownerFilter'),query=document.querySelector('#taskSearch'),urgent=document.querySelector('#urgent');
 const buttons=document.querySelectorAll('[data-view]');
 let view=localStorage.getItem('tisView')||'list';
 const wanted=new URLSearchParams(location.search).get('state');
 if(wanted)statusSelect.value=wanted;
 function draw(){
 const match=cards.filter(c=>(!statusSelect.value||c.dataset.state===statusSelect.value)&&(!ownerFilter.value||ownerFilter.value===c.dataset.owner)&&(!urgent.classList.contains('on')||c.dataset.urgent==='yes')&&c.querySelector('summary').textContent.toLowerCase().includes(query.value.trim().toLowerCase()));
 jobs.replaceChildren();
 jobs.classList.toggle('lanes',view==='kanban');
 buttons.forEach(b=>b.classList.toggle('on',b.dataset.view===view));
 document.querySelector('#noJobs').hidden=match.length>0;
 if(view==='kanban'&&match.length){
 for(const o of Array.from(statusSelect.options).slice(1)){
 if(statusSelect.value&&statusSelect.value!==o.value)continue;
 const group=match.filter(c=>c.dataset.state===o.value);
 const lane=document.createElement('section');lane.className='lane';
 const title=document.createElement('b');title.textContent=o.value+' · '+group.length;
 lane.append(title,...group);jobs.append(lane);
 }
 }else jobs.append(...match);
 }
 for(const b of buttons)b.onclick=()=>{view=b.dataset.view;localStorage.setItem('tisView',view);draw()};
 for(const el of [query,statusSelect,ownerFilter])el.oninput=draw;
 urgent.onclick=()=>{urgent.classList.toggle('on');draw()};
 draw();
}
