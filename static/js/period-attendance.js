/* Period attendance UI. No HTML interpolation of server-provided data. */
(() => {
    'use strict';
    const ROOT = '/api/faculty/attendance/periods';
    const STATUSES = ['Present', 'Absent', 'OD'];
    let active = null;
    const node = (tag, text, cls) => {
        const n = document.createElement(tag);
        if (text !== undefined) n.textContent = String(text ?? '');
        if (cls) n.className = cls;
        return n;
    };
    const card = (...children) => { const n = node('section', undefined, 'card pa-card'); n.append(...children); return n; };
    const button = (text, fn, primary = false) => {
        const b = node('button', text, 'btn ' + (primary ? 'btn-primary' : 'btn-outline'));
        b.type = 'button'; b.addEventListener('click', fn); return b;
    };
    const field = (label, input) => {
        const n = node('label', undefined, 'pa-field'); n.append(node('span', label), input); return n;
    };
    const select = () => node('select');
    const options = (sel, title, pairs) => {
        sel.replaceChildren(new Option(title, ''));
        for (const [value, label] of pairs) sel.add(new Option(label, value));
    };
    const today = () => {
        const d = new Date(); return [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-');
    };
    const dateInput = (value) => { const n = node('input'); n.type = 'date'; n.max = today(); n.value = value; return n; };
    const bar = (...children) => { const n = node('div', undefined, 'pa-bar'); n.append(...children); return n; };
    const message = () => { const n = node('p', '', 'pa-message'); n.setAttribute('role','status'); return n; };
    const badge = (value) => node('span', value || 'Unclassified', 'pa-badge pa-' + ({Theory:'theory',Lab:'lab',Present:'present',Absent:'absent',OD:'od'}[value] || 'neutral'));
    const table = (headers) => {
        const wrap = node('div', undefined, 'pa-table-wrap'), t = node('table');
        const h = t.createTHead().insertRow();
        for (const label of headers) h.append(node('th', label));
        const body = t.createTBody(); wrap.append(t); return {wrap,body};
    };
    const row = (body, values) => {
        const tr = body.insertRow();
        for (const value of values) { const td = tr.insertCell(); if (value instanceof Node) td.append(value); else td.textContent=String(value ?? '—'); }
        return tr;
    };
    const hours = min => (Number(min || 0)/60).toFixed(2).replace(/\.00$/, '');
    const pct = n => n == null ? '—' : Number(n).toFixed(1) + '%';
    const params = obj => new URLSearchParams(obj).toString();
    const cohort = s => `${s.department_code || s.department_id} · Year ${s.academic_year} · Sem ${s.semester} · Sec ${s.section} · ${s.batch || 'No batch'}`;
    async function api(url, config) {
        const res = await fetch(url, config);
        const result = await res.json().catch(() => ({}));
        if (!res.ok) { const e = new Error(result.error || `Request failed (${res.status}).`); e.status=res.status; throw e; }
        return result;
    }
    function link(label, url) {
        const a=node('a',label,'btn btn-outline'); a.href=url; a.target='_blank'; a.rel='noopener noreferrer'; return a;
    }
    function totals(records) {
        const mins = {Present:0,Absent:0,OD:0};
        for (const r of records) if (STATUSES.includes(r.status)) mins[r.status] += Number(r.duration_minutes);
        const total=mins.Present+mins.Absent+mins.OD;
        return {recorded_minutes:total,present_minutes:mins.Present,absent_minutes:mins.Absent,od_minutes:mins.OD,hour_percentage:total ? mins.Present*100/total : null};
    }
    const totalsCells = t => [hours(t.recorded_minutes),hours(t.present_minutes),hours(t.absent_minutes),hours(t.od_minutes),pct(t.hour_percentage)];
    const typeTables = records => {
        const t=table(['Type','Recorded h','Present h','Absent h','OD h','Attendance']);
        for (const type of ['Theory','Lab','Unclassified']) {
            const rs=records.filter(r=>(['Theory','Lab'].includes(r.subject_type)?r.subject_type:'Unclassified')===type);
            if (rs.length || type!=='Unclassified') row(t.body,[badge(type),...totalsCells(totals(rs))]);
        }
        return t.wrap;
    };
    function faculty(root) {
        if (!root) return;
        let dirty=false, busy=false, scheduleEpoch=0, sheetEpoch=0, historyEpoch=0, savedDay=today(), units=[], loaded=null, selection='', view='mark';
        const markBtn=button('Mark attendance',()=>switchView('mark'),true);
        const historyBtn=button('Attendance history',()=>switchView('history'));
        const main=node('div'), feedback=message();
        root.replaceChildren(bar(markBtn,historyBtn),feedback,main);
        active={root, canLeave:()=>!busy&&(!dirty||confirm('Discard unsaved attendance changes?')), dirty:()=>dirty||busy};
        const isLive=()=>root.isConnected;
        const say=text=>{if(isLive()) feedback.textContent=text;};
        function canLeave(){return active?.canLeave() ?? true;}
        function switchView(next){
            if (next===view || !canLeave()) return;
            dirty=false; loaded=null; scheduleEpoch++; sheetEpoch++; historyEpoch++;
            view=next; markBtn.className='btn '+(next==='mark'?'btn-primary':'btn-outline'); historyBtn.className='btn '+(next==='history'?'btn-primary':'btn-outline');
            say(''); if(next==='mark') showMark(); else showHistory();
        }
        function showMark(){
            const day=dateInput(savedDay), unitSelect=select(), roster=node('div'), scheduleNote=message();
            const search=node('input'); search.type='search'; search.placeholder='Register number or name'; search.maxLength=100;
            const singleSelect=select();
            options(singleSelect,'All periods / classes',[]);
            const selectorBar=bar(field('Date',day),field('Scheduled subject / session',unitSelect),field('Marking scope',singleSelect));
            main.replaceChildren(card(selectorBar,scheduleNote),roster);
            function reset(){dirty=false;loaded=null;sheetEpoch++;roster.replaceChildren();say('');}
            const unitKey=()=>units[Number(unitSelect.value)];
            function unitLabel(u){
                const complete=u.slots.length>0 && u.slots.every(s=>s.saved && s.student_count>0 && s.saved_count===s.student_count);
                return `${u.start_time}–${u.end_time} · P${u.period_numbers.join(' + ')} · ${u.subject_name} · ${u.subject_type||'Unclassified'}${complete?' · Saved':u.slots.some(s=>s.saved)?' · Partial':''}`;
            }
            const scopeKey=()=>singleSelect.value?{mode:'timetable_id',timetable_id:Number(singleSelect.value)}:unitKey()?.selection_key;
            async function loadSchedule(){
                reset(); const epoch=++scheduleEpoch; units=[]; options(unitSelect,'Loading scheduled periods…',[]);options(singleSelect,'All periods / classes',[]);
                unitSelect.disabled=singleSelect.disabled=true; scheduleNote.textContent='Loading scheduled classes…';
                try {
                    const result=await api(ROOT+'/schedule?'+params({date:day.value}));
                    if(epoch!==scheduleEpoch||!isLive()||view!=='mark')return;
                    units=result.units; options(unitSelect,'Select scheduled session',units.map((u,i)=>[String(i),unitLabel(u)]));
                    unitSelect.disabled=!units.length; scheduleNote.textContent=units.length?`${result.day_of_week} · ${units.length} scheduled teaching session(s)`:'No scheduled teaching periods on this date.';
                }catch(e){if(epoch===scheduleEpoch){scheduleNote.textContent=e.message;}}
            }
            day.addEventListener('change',()=>{if(!canLeave()){day.value=savedDay;return;}savedDay=day.value;selection='';loadSchedule();});
            unitSelect.addEventListener('change',()=>{
                if(!canLeave()){unitSelect.value=selection;return;}
                selection=unitSelect.value; reset();
                const u=unitSelect.value===''?null:unitKey();
                options(singleSelect,'All periods / classes',u&&u.slots.length>1?u.slots.map(s=>[s.timetable_id,`P${s.period_number} · ${cohort(s)}`]):[]);
                singleSelect.disabled=!u||u.slots.length<2; singleSelect.value=''; acceptedScope='';
                if(u){ if(u.slots.some(s=>s.batch_status!=='ok')){say('Some class batches are missing or ambiguous. Choose an authorized individual period or contact an administrator.');} loadSheet(); }
            });
            let acceptedScope='';
            singleSelect.addEventListener('change',()=>{if(!canLeave()){singleSelect.value=acceptedScope;return;}acceptedScope=singleSelect.value;reset();loadSheet();});
            async function loadSheet(){
                const key=scopeKey(); if(!key)return;
                const epoch=++sheetEpoch; const currentDate=day.value;
                roster.replaceChildren(node('p','Loading roster…')); dirty=false;
                try {
                    const data=await api(ROOT+'/sheet?'+params({session_date:currentDate,...key}));
                    if(epoch!==sheetEpoch||!isLive()||view!=='mark')return;
                    // A single-period reload must preserve the other slots in this group.
                    const unit=unitKey();
                    for(const part of data.sessions){
                        const slot=unit.slots.find(s=>s.timetable_id===part.timetable_id);
                        if(slot) Object.assign(slot,{saved:part.saved,saved_count:part.saved_count,student_count:part.total_students});
                    }
                    unitSelect.selectedOptions[0].textContent=unitLabel(unit);
                    loaded={data,key,currentDate}; renderSheet(data,key,currentDate);
                }catch(e){if(epoch===sheetEpoch){roster.replaceChildren(node('p',e.message));}}
            }
            function renderSheet(data,key,currentDate){
                const inputs=[]; const details=message();
                const save=button(data.state==='Pending'?'Save period attendance':'Save corrections',submit,true);
                const reload=button('Reload saved roster',()=>{if(canLeave())loadSheet();});
                const status=node('p',`${data.state} · ${data.saved_count}/${data.total} student-period marks saved`);
                const reason=node('input');reason.maxLength=255;reason.placeholder='Optional correction reason';
                const markAll=button('Mark all unrecorded Present',()=>{for(const x of inputs)if(!x.control.value){x.control.value='Present';}changed();});
                const sections=node('div'); roster.replaceChildren(card(status,bar(markAll,field('Find student',search),reload),sections,field('Correction reason',reason),bar(save),details));
                const bySlot=new Map(data.sessions.map(s=>[s.timetable_id,s]));
                for(const [tid,s] of bySlot){
                    const t=table(['Register no.','Student','Attendance']);
                    const rows=data.rows.filter(r=>r.timetable_id===tid);
                    const title=bar(node('h4',`P${s.period_number} · ${s.start_time}–${s.end_time} · ${s.subject_name}`),badge(s.subject_type));
                    const section=card(title,node('p',cohort(s)),t.wrap);
                    for(const r of rows){
                        const control=select();options(control,'Not marked',STATUSES.map(v=>[v,v]));control.value=r.status||'';
                        control.setAttribute('aria-label',`Attendance for ${r.register_no}, period ${s.period_number}`);
                        const tr=row(t.body,[r.register_no,r.student_name,control]);inputs.push({r,control,tr});
                        control.addEventListener('change',changed);
                    }
                    if(s.session_id){
                        const audit=node('details');audit.append(node('summary','Audit history'));
                        audit.addEventListener('toggle',async()=>{if(!audit.open||audit.dataset.loaded)return;try{
                            const result=await api(ROOT+`/sessions/${s.session_id}/changes`);
                            const changes=table(['Register no.','Action','Previous','New','Reason','Changed by','UTC']);
                            for(const c of result.changes)row(changes.body,[c.register_no,c.change_type,c.previous_status,c.new_status,c.reason,c.changed_by_name,c.changed_at]);
                            audit.append(changes.wrap);audit.dataset.loaded='1';
                        }catch(e){audit.append(node('p',e.message));}});section.append(audit);
                    }
                    sections.append(section);
                }
                search.oninput=()=>{const q=search.value.trim().toLowerCase();for(const x of inputs)x.tr.hidden=!!q&&!(x.r.register_no+' '+x.r.student_name).toLowerCase().includes(q);};
                search.oninput();
                function changed(){dirty=inputs.some(x=>x.control.value!==(x.r.status||''));save.disabled=busy||!dirty||inputs.some(x=>!x.control.value);details.textContent=`${inputs.filter(x=>x.control.value).length}/${inputs.length} marked`;}
                changed();
                async function submit(){
                    if(busy||!dirty||inputs.some(x=>!x.control.value))return;
                    const updating=data.state!=='Pending';
                    const records=inputs.map(({r,control})=>({timetable_id:r.timetable_id,student_id:r.student_id,status:control.value,...(updating?{row_version:r.row_version}:{})}));
                    let failed=false, committed=false; busy=true; save.disabled=true; for(const el of [day,unitSelect,singleSelect,markAll,reload,reason,...inputs.map(x=>x.control)])el.disabled=true;
                    details.textContent='Saving attendance…';
                    try {
                        const result=await api(ROOT+'/sheet',{method:updating?'PATCH':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_date:currentDate,...key,records,reason:reason.value.trim()})});
                        committed=true;dirty=false;busy=false;say(result.message);await loadSheet();
                    }catch(e){failed=true;details.textContent=e.status===409?e.message+' Your draft is retained. Reload before retrying.':e.message;}
                    finally{busy=false;if(isLive()){day.disabled=false;unitSelect.disabled=false;singleSelect.disabled=(unitKey()?.slots.length||0)<2;for(const el of [markAll,reload,reason,...inputs.map(x=>x.control)])el.disabled=false;if(!committed&&!failed)changed();else if(failed)save.disabled=!dirty||inputs.some(x=>!x.control.value);}}
                }
            }
            loadSchedule();
        }
        function showHistory(){
            const subject=select(), cls=select(), from=dateInput(today().slice(0,7)+'-01'), to=dateInput(today()), all=node('input');all.type='checkbox';
            const term=node('input');term.type='search';term.placeholder='Name or register number';term.maxLength=100;
            const content=node('div'), exports=bar(), note=message();let classes=[];
            options(subject,'Select assigned subject',[]);options(cls,'Select class',[]);
            const load=button('View history',loadHistory,true); const reset=()=>{historyEpoch++;content.replaceChildren();exports.replaceChildren();note.textContent='';};
            main.replaceChildren(card(bar(field('Subject',subject),field('Class',cls)),bar(field('From',from),field('To',to),field('Entire history',all),field('Find student',term),load),note,exports),content);
            all.addEventListener('change',()=>{from.disabled=to.disabled=all.checked;reset();});
            for(const e of [cls,from,to,term])e.addEventListener('input',reset);
            subject.addEventListener('change',async()=>{
                reset(); const epoch=historyEpoch;options(cls,'Select class',[]);classes=[];
                if(!subject.value)return;
                try{const result=await api('/api/faculty/attendance/manage/classes?'+params({subject_id:subject.value}));if(epoch!==historyEpoch||view!=='history')return;classes=result;options(cls,'Select class',classes.map((c,i)=>[i,`Department ${c.department_id} · Year ${c.academic_year} · Sec ${c.section} · ${c.batch}`]));}
                catch(e){if(epoch===historyEpoch)note.textContent=e.message;}
            });
            async function loadHistory(){
                reset();if(!subject.value||cls.value===''){note.textContent='Select a subject and class.';return;}
                if(!all.checked&&(!from.value||!to.value||from.value>to.value)){note.textContent='Choose a valid date range.';return;}
                const query=params({...classes[Number(cls.value)],subject_id:subject.value,...(all.checked?{}:{start_date:from.value,end_date:to.value}),...(term.value.trim()?{search:term.value.trim()}:{})});
                const epoch=++historyEpoch;note.textContent='Loading saved period history…';
                try{
                    const report=await api(ROOT+'/history?'+query);if(epoch!==historyEpoch||!isLive()||view!=='history')return;
                    note.textContent=report.note;
                    const t=table(['Register no.','Student','Recorded h','Present h','Absent h','OD h','Attendance']);
                    for(const s of report.students)row(t.body,[s.register_no,s.student_name,...totalsCells(s)]);
                    const detail=table(['Date','Period','Student','Subject','Duration','Status']);
                    for(const r of report.records)row(detail.body,[r.session_date,r.period_number,r.student_name,r.subject_name,r.duration_minutes+' min',badge(r.status)]);
                    content.replaceChildren(card(node('h3','Student totals'),t.wrap),card(node('h3','Recorded periods'),detail.wrap));
                    if(!report.records.length)content.append(node('p','No saved period records for this selection.'));
                    exports.append(link('Download XLSX',ROOT+'/history/export?'+query),link('View workbook',ROOT+'/history/view?'+query),link('Open in Google Sheets',ROOT+'/history/google?'+query));
                }catch(e){if(epoch===historyEpoch)note.textContent=e.message;}
            }
            api('/api/faculty/attendance/subjects').then(list=>{if(view==='history'&&isLive())options(subject,'Select assigned subject',list.map(s=>[s.subject_id,`${s.subject_name} · ${s.department_code||s.subject_code} · ${s.subject_type||'Unclassified'}`]));}).catch(e=>{note.textContent=e.message;});
        }
        showMark();
    }
    async function student(root){
        if(!root)return;
        const daily=card(node('h3','Overall daily attendance'),node('p','Loading…'));
        const period=card(node('h3','Period-wise subject attendance'),node('p','Loading…')); root.replaceChildren(daily,period);
        api('/api/attendance').then(data=>{
            const o=data.overall; daily.replaceChildren(node('h3','Overall daily attendance'),node('p',o.total?`${o.percentage}% · ${o.present}/${o.total} days present`:'No overall records yet.'));
            // Preserve all original daily history (including historical subject-day records).
            const legacy=table(['Date','Subject','Status']);
            for(const r of data.records)row(legacy.body,[r.date,r.subject_name,badge(r.status)]);
            daily.append(node('h4','Daily / legacy history'),legacy.wrap);
            if(data.subjects.length){const a=table(['Legacy subject','Present days','Recorded days','Attendance']);for(const s of data.subjects)row(a.body,[s.subject_name,s.present,s.total,pct(s.percentage)]);daily.append(node('h4','Legacy subject totals (not hours)'),a.wrap);}
        }).catch(e=>daily.replaceChildren(node('h3','Overall daily attendance'),node('p',e.message)));
        api('/api/attendance/periods').then(data=>{
            const t=table(['Subject','Type','Recorded h','Present h','Absent h','OD h','Attendance']);
            for(const s of data.subjects)row(t.body,[s.subject_name,badge(s.subject_type),...totalsCells(s)]);
            const history=table(['Date','Period','Time','Subject','Type','Duration','Status']);
            for(const r of data.records)row(history.body,[r.session_date,r.period_number,r.start_time+'–'+r.end_time,r.subject_name,badge(r.subject_type),r.duration_minutes+' min',badge(r.status)]);
            period.replaceChildren(node('h3','Period-wise subject attendance'),node('p','Attendance is based on recorded minutes. OD is tracked separately.'),typeTables(data.records),node('h4','Subject totals'),t.wrap,node('h4','Recorded period history'),history.wrap);
            if(!data.records.length)period.append(node('p','No period attendance has been recorded yet.'));
        }).catch(e=>period.replaceChildren(node('h3','Period-wise subject attendance'),node('p',e.message)));
    }
    window.EduPeriodAttendance={faculty,student,canLeave:()=>!active?.root.isConnected||active.canLeave()};
    window.addEventListener('beforeunload',event=>{if(active?.root.isConnected&&active.dirty()){event.preventDefault();event.returnValue='';}});
})();
