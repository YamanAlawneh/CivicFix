const $ = s => document.querySelector(s)
const ar = localStorage.language !== 'en'
const t = (a, b) => ar ? a : b
document.documentElement.lang = t('ar', 'en')
document.documentElement.dir = t('rtl', 'ltr')
$('#lang').lang=t('en','ar')
$('#lang').textContent = t('English', 'العربية')
$('#lang').onclick = () => {
    localStorage.language = t('en', 'ar');
    location.reload()
}
const labels = {
    Resident: 'مواطن',
    Dispatcher: 'منسّق البلاغات',
    Supervisor: 'مشرف',
    Admin: 'مدير النظام',
    Crew: 'طاقم الصيانة',
    Pothole: 'حفرة',
    'Broken light': 'عطل إنارة',
    Garbage: 'نفايات',
    'Blocked drain': 'انسداد مصرف',
    'District does not match location': 'المنطقة لا تطابق الموقع',
    'Fresh precise location required': 'يلزم موقع حديث ودقيق. فعّل الموقع الدقيق وأعد المحاولة.',
    'Report must be within 100 m of your location': 'اختر موقع بلاغ ضمن ١٠٠ متر من موقعك الحالي.',
    North: 'الشمال',
    South: 'الجنوب',
    Roads: 'الطرق',
    Lighting: 'الإنارة',
    Sanitation: 'النظافة',
    Drainage: 'التصريف',
    High: 'عالية',
    Medium: 'متوسطة',
    Low: 'منخفضة',
    Submitted: 'مقدّم',
    Assigned: 'تم الإسناد',
    'In progress': 'قيد التنفيذ',
    Resolved: 'تم الإصلاح',
    Closed: 'مغلق',
    Merged: 'مدمج',
    Rejected: 'مرفوض',
    create: 'تقديم البلاغ',
    assign: 'إسناد',
    reassign: 'إعادة إسناد',
    capacity: 'الطاقم ممتلئ، اختر طاقمًا آخر',
    reject: 'رفض',
    merge: 'دمج',
    accept: 'قبول المهمة',
    reminder: 'تذكير',
    'manual-warning': 'تحذير يدوي',
    'Already accepted': 'تم قبول المهمة مسبقًا',
    'Accept task first': 'اقبل المهمة أولًا',
    'Crew changed': 'تغيّر الطاقم، حدّث النتائج',
    start: 'بدء العمل',
    resolve: 'توثيق الإصلاح',
    confirm: 'تأكيد وإغلاق',
    reopen: 'طلب إعادة الفتح',
    dispute: 'اعتراض للمشرف',
    warning: 'انقضى ٨٠٪ من المهلة',
    breach: 'تجاوز المهلة',
    'auto-close': 'إغلاق تلقائي',
    follow: 'أنا أيضًا',
    'Too many attempts': 'محاولات كثيرة، انتظر دقيقة',
    'Daily limit': 'وصلت للحد الأقصى خلال ٢٤ ساعة',
    'Crew full': 'الطاقم عند حد السعة',
    'Already registered': 'البريد مسجّل',
    'Invalid input': 'تحقق من الحقول وحالة البلاغ',
    'Invalid photo': 'تعذّر فتح الصورة. جرّب تصديرها بصيغة JPG أو PNG.',
    'Photo too large': 'حجم الصورة يتجاوز 25 ميغابايت. اختر صورة أصغر.',
    'Photo dimensions too large': 'أبعاد الصورة كبيرة جدًا. اختر دقة أقل.',
    'Email delivery unavailable': 'تعذّر إرسال رابط التفعيل، راجع إعدادات البريد',
    'Choose a location inside Jordan': 'اختَر موقعًا داخل حدود الأردن',
    'Invalid link': 'رابط غير صالح أو منتهي',
    'Check credentials and verification': 'تحقق من بيانات الدخول وتفعيل البريد',
    'Already following': 'تتابع هذا البلاغ بالفعل',
    'Already disputed': 'تم إرسال الاعتراض سابقًا',
    Forbidden: 'غير مصرح، حدّث الصفحة أو سجّل الدخول'
}
const l = x => ar && labels[x] || (x === 'capacity' ? 'Crew full. Choose another crew' : x)
const esc = x => String(x ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
const when = x => new Date(x * 1000).toLocaleString(t('ar-JO', 'en-GB'))
const today = new Date().toISOString().slice(0, 10)
const input = (name, label, type = 'text', extra = '') => `<label>${label}<input required name="${name}" type="${type}" ${extra}></label>`
const select = (name, label, options) => `<label>${label}<select name="${name}">${options.map(v=>`<option value="${v}">${name==='crew'?t('طاقم ','Crew ')+v:l(v)}</option>`).join('')}</select></label>`
const form = (url, body, label) => `<form data-url="${url}">${body}<button>${label}</button></form>`
let me, points, map, pin

function notice(s) {
    $('#msg').textContent = s
}
async function preparePhoto(data,key){
    const file=data.get(key)
    if(!file || !file.name) return
    if(file.size>25*1024*1024) throw Error(l('Photo too large'))
    if(!file.size) throw Error(l('Invalid photo'))
    if(file.size<3*1024*1024 || !window.createImageBitmap || !/^image\/(jpeg|png|webp|heic|heif|avif)$/i.test(file.type)) return
    let bitmap
    try {
        bitmap=await createImageBitmap(file,{imageOrientation:'from-image'})
        const scale=Math.min(1,1800/Math.max(bitmap.width,bitmap.height))
        const canvas=document.createElement('canvas')
        canvas.width=Math.max(1,Math.round(bitmap.width*scale))
        canvas.height=Math.max(1,Math.round(bitmap.height*scale))
        const ctx=canvas.getContext('2d')
        ctx.fillStyle='#fff'
        ctx.fillRect(0,0,canvas.width,canvas.height)
        ctx.drawImage(bitmap,0,0,canvas.width,canvas.height)
        const blob=await new Promise(done=>canvas.toBlob(done,'image/jpeg',.88))
        if(blob?.size && blob.size<file.size)data.set(key,blob,'camera.jpg')
    } catch { /* Let the server decode formats unavailable in this browser. */ }
    finally { bitmap?.close() }
}
async function api(path, data) {
    const r = await fetch('/api/' + path, data ? {
        method: 'POST',
        body: data,
        headers: {
            'X-CSRF-Token': $('meta[name=csrf]').content
        }
    } : {})
    if(r.status===413) throw Error(l('Photo too large'))
    const result = await r.json()
    if (!r.ok && !result.matches) throw Error(l(result.error))
    return result
}

function passwordField() {
    const show = t('إظهار كلمة المرور', 'Show password')
    return `<div>
        <label for="resident-password">${t('كلمة المرور · ٨ خانات على الأقل', 'Password · 8+ characters')}</label>
        <div class="password-field">
            <input id="resident-password" name="password" type="password" required minlength="8" maxlength="128" autocapitalize="none" spellcheck="false">
            <button id="toggle-password" type="button" aria-controls="resident-password" aria-label="${show}" title="${show}">
                <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/>
                    <circle cx="12" cy="12" r="3.2"/>
                    <path class="eye-slash" d="M3 3L21 21"/>
                </svg>
            </button>
        </div>
    </div>`
}

document.addEventListener('click', event => {
    const button = event.target.closest('#toggle-password')
    if (!button) return
    const field = $('#resident-password')
    const reveal = field.type === 'password'
    const start = field.selectionStart, end = field.selectionEnd
    field.type = reveal ? 'text' : 'password'
    field.setSelectionRange(start, end)
    button.title = reveal ? t('إخفاء كلمة المرور', 'Hide password') : t('إظهار كلمة المرور', 'Show password')
    button.setAttribute('aria-label', button.title)
})

function account() {
    const fields = input('email', t('البريد الإلكتروني', 'Email'), 'email') + passwordField()
    return `<article><h2>${t('حساب المواطن','Resident access')}</h2><form data-url="account/login">${fields}<button>${t('دخول','Sign in')}</button><button class="alt" value="register">${t('إنشاء حساب','Register')}</button></form></article><article id="staff">
        <h2>${t('دخول الموظفين','Staff sign-in')}</h2>
        <form action="/staff" method="get">
            <input type="hidden" name="lang" value="${document.documentElement.lang}">
            <label>${t('القسم أو الوظيفة','Department or role')}
                <select name="group" required>
                    <option value="" disabled selected>${t('اختر القسم','Choose department')}</option>
                    ${Object.entries(me.staffGroups).map(([key,names])=>`<option value="${key}">${esc(names[document.documentElement.lang])}</option>`).join('')}
                </select>
            </label>
            <button class="alt">${t('عرض حسابات القسم','View department accounts')}</button>
            <small>${t('حسابات تجريبية فقط','Demo accounts only')}</small>
        </form></article>`
}

let queueDistrict = ''
function districtSelect(filter = false) {
    const placeholder = filter ? t('كل المناطق','All districts') : t('اختر منطقة أو حدّد نقطة على الخريطة','Choose a district or tap the map')
    return `<label>${t('المنطقة','District')}<select name="district" ${filter?'':'required'}>
        <option value="">${placeholder}</option>
        ${me.districts.map(d=>`<option value="${d}">${l(d)}</option>`).join('')}
    </select></label>`
}

function compose() {
    const coords = input('lat', t('خط العرض', 'Latitude'), 'number', 'step=any min=-90 max=90') + input('lon', t('خط الطول', 'Longitude'), 'number', 'step=any min=-180 max=180')
    return `<article><h2>${t('بلاغ جديد','New report')}</h2>${form('reports',select('category',t('الفئة','Category'),Object.keys(me.depts))+districtSelect()+`<small>${t('اضغط «تحديد موقعي» أو أدخل الإحداثيات. يلزم إذن الموقع عند الإرسال، والحد ١٠٠ متر من موقعك.','Use Locate me or enter coordinates. Location permission is required on submission. Stay within 100 m.')}</small><div class="row">${coords}</div><label>${t('الوصف','Description')}<textarea required maxlength=1000 name=description></textarea></label><label>${t("صورة الموقع (اختياري) · 25 MB","Site photo (optional) · 25 MB")}<input name=original type=file accept="image/*,.heic,.heif,.avif,.tif,.tiff"></label>`,l('create'))}</article>`
}

function card(r) {
    const act = (a, fields = '') => form('reports/' + r.id + '/' + a, fields, l(a))
    let controls = ''
    if (me.role === 'Dispatcher') {
        const crews = me.crews.filter(c => c.department === me.depts[r.category]).map(c => c.id)
        if (r.status === 'In progress') {
            controls = act('reassign', select('crew',l(me.depts[r.category])+' · '+l('Crew'),crews))
        } else controls = act('assign', select('priority', t('الأولوية', 'Priority'), ['High', 'Medium', 'Low']) + select('crew', l(me.depts[r.category]) + ' · ' + l('Crew'), crews)) +
            (r.matches.length ? act('merge', select('master', t('البلاغ الرئيسي', 'Master report'), r.matches)) : '') + act('reject', input('reason', t('سبب الرفض', 'Reason for rejection')))
    }
    if (me.role === 'Crew') controls = r.status === 'Assigned' ? (r.accepted ? act('start') : form('reports/'+r.id+'/accept','',t('قبول المهمة','Accept task'))) : act('resolve', input('note', t('ملاحظة الإصلاح', 'Repair note')) + input('photo', t('صورة الإصلاح', 'Repair photo') + ' · ≤ 25 MB', 'file', 'accept="image/*,.heic,.heif,.avif,.tif,.tiff"'))
    if (me.role === 'Resident' && r.status === 'Resolved') controls = act('confirm') + (r.disputed ? '' : act('reopen'))
    return `<article><span class="badge">${me.role==='Crew' && r.status==='Assigned' ? (r.accepted?t('مقبولة · بانتظار البدء','Accepted · Awaiting start'):t('بانتظار القبول','Awaiting acceptance')) : l(r.status)}</span><h3>#${r.id} · ${l(r.category)} · ${l(r.district)}</h3><p>${esc(r.description)}</p><small dir=ltr>${r.lat}, ${r.lon}</small>
 ${r.due?`<p>${l(r.priority)} · ${t('الموعد','Due')} ${when(r.due)}</p>`:''}
 ${r.master?' → #'+r.master:''}<p>${esc(r.reason||r.note)}</p>
 ${r.original?`<a target="_blank" href="/api/original/${r.id}">${t("صورة الموقع","Site photo")}</a> `:""}${r.photo?`<a target="_blank" href="/api/photo/${r.id}">${t('صورة الإصلاح','Repair photo')}</a>`:''}
 ${controls}</article>`
}

function board() {
    return `<article><a href="/sla-demo?lang=${ar?'ar':'en'}" style="display:inline-block;background:#e0f4ee;color:#005e52;padding:8px 15px;border-radius:9px;font-weight:600">${t('تجربة التحذير والتصعيد · SLA','SLA demo · Warning and escalation')}</a><h2>${t('أداء القسم حسب تاريخ الإسناد','Department performance by assignment date')}</h2>${form('dashboard',select('department',t('القسم','Department'),Object.values(me.depts))+districtSelect(true)+input('from',t('من','From'),'date','value='+today.slice(0,7)+'-01')+input('to',t('إلى','To'),'date','value='+today),t('عرض النتائج','Show results'))}<output aria-live="polite"></output></article><div id="activeTasks"></div>`
}

function activeTasks(tasks) {
    const title=t('المهام النشطة','Active tasks')
    return '<h2>'+title+'</h2>'+ (tasks.map(r=>{
        const state=r.status==='In progress'?l(r.status):r.accepted?
            t('مقبولة · بانتظار البدء','Accepted · Awaiting start'):t('بانتظار القبول','Awaiting acceptance')
        const action=r.overdue?t('إرسال تحذير','Send warning'):t('إرسال تذكير','Send reminder')
        const fields=`<input type="hidden" name="crew" value="${r.crew}">
            <label>${t('رسالة للطاقم','Message to crew')}<textarea required maxlength="500" name="message"></textarea></label>`
        return `<article><h3>#${r.id} · ${l(r.category)} · ${l(r.district)}</h3>
            <strong>${r.crew?t('طاقم ','Crew ')+r.crew:t('بانتظار إعادة الإسناد','Awaiting reassignment')}</strong> · ${state}
            ${r.overdue?'<b style="color:#a32a13"> · '+t('متأخرة','Overdue')+'</b>':''}
            <p>${t('الموعد','Due')} · ${when(r.due)}</p>
            ${r.crew?form('reports/'+r.id+'/message',fields,action):''}</article>`
    }).join('') || t('لا توجد مهام نشطة','No active tasks'))
}

function eventLabel(event){
    if(event==='dispatch-warning')return t('تحذير للمنسّق · انقضى 80٪ من مهلة التوزيع','Dispatcher warning · 80% of assignment time elapsed')
    if(event==='dispatch-overdue')return t('تأخر المنسّق في توزيع البلاغ','Dispatcher missed the assignment deadline')
    return l(event)
}

let dispatchTimer
function monitorDispatch(){
    clearTimeout(dispatchTimer)
    const panel=$('#dispatchMonitor')
    if(!panel)return
    async function refresh(){
        if(!panel.isConnected)return
        try {
            const {items,limit}=await api('dispatch')
            if(!panel.isConnected)return
            const late=items.filter(r=>r.state==='overdue').length
            const warning=items.filter(r=>r.state==='warning').length
            const status={
                pending:t('بانتظار التوزيع','Awaiting dispatch'),
                warning:t('تحذير · قاربت المهلة على الانتهاء','Warning · deadline approaching'),
                overdue:t('تأخّر المنسّق','Dispatcher overdue')
            }
            panel.innerHTML=`<h2>${t('متابعة توزيع البلاغات','Dispatcher monitoring')}</h2>
            <p>${t('المهلة من تقديم البلاغ','Time from submission')} · ${limit/60} ${t('دقيقة','min')}</p>
            <strong>${t('بانتظار التوزيع','Waiting')} · ${items.length} | ${t('تحذير','Warning')} · ${warning} | ${t('متأخر','Overdue')} · ${late}</strong>
            ${items.map(r=>`<div class="item">#${r.id} · ${l(r.category)} · ${l(r.district)}
            <br><strong style="color:${r.state==='overdue'?'#a32a13':r.state==='warning'?'#915000':'#006353'}">${status[r.state]}</strong>
            · ${t('الانتظار','Wait')} <bdi>${Math.floor(r.elapsed/60)}:${String(r.elapsed%60).padStart(2,'0')}</bdi> ${t('د:ث','min:sec')}
            <br>${t('آخر موعد','Due')} · ${when(r.deadline)}</div>`).join('')}`
        }catch{
            panel.textContent=t('تعذّر تحديث متابعة التوزيع. أعد تحميل الصفحة.','Unable to update dispatch monitoring. Reload the page.')
            return
        }
        if(panel.isConnected)dispatchTimer=setTimeout(refresh,30000)
    }
    refresh()
}

function historyList(list) {
    return list.map(n => `<div class="item">#${n.report} · ${eventLabel(n.event)} ${esc(n.reason)}${n.message?` · ${l(n.sender)} → ${t('طاقم','Crew')} ${n.crew}<p style="overflow-wrap:anywhere">${esc(n.message)}</p>`:''} ${n.status?`· ${n.actor??t('النظام','System')} · ${n.due?when(n.due):""} · ${l(n.previous||'—')} → ${l(n.status)}`:''}<br><time>${when(n.created)}</time></div>`).join('') || t('لا توجد سجلات', 'No records')
}

function publicMap() {
    return `<article><h2>${t('البلاغات المفتوحة','Open reports')} · ${points.length}</h2><div class="areaKey">
        <span>${t('الشمال','North')}</span><span>${t('الجنوب','South')}</span>
        <small>${t('حدّ الخدمة عند خط عرض','Service boundary at')} <bdi>${me.districtLat}° N</bdi></small>
    </div><div id="map" dir="ltr" role="region" aria-label="${t('خريطة البلاغات','Issue map')}"></div><div class="mapLine"><button id="resetJordan" class="alt">${t('عرض الأردن','Show Jordan')}</button>${me.role==='Resident'?`<button id="locateMe" type="button">${t('تحديد موقعي','Locate me')}</button><button id="clearPoint" type="button" class="alt">${t('مسح الموقع','Clear location')}</button>`:''}<small id="mapHint"  role="status">${t('كبّر الخريطة لعرض الشوارع','Zoom in for streets')}</small></div><small>${t('المواقع تقريبية لحماية الخصوصية','Locations are approximate for privacy')}</small>
 ${points.map(p=>`<div class="item"><button class="alt" data-focus="${p.id}">#${p.id} · ${l(p.category)}</button> ${l(p.status)} · ${t('متابعون','Followers')} ${p.followers}
 ${me.role==='Resident'?(me.reports.some(x=>x.id===p.id)||me.following.includes(p.id)?'✓':form('reports/'+p.id+'/follow','',l('follow'))):''}</div>`).join('')}</article>
 <details><summary>${t('بيانات البلاغات المغلقة','Closed report data')}</summary><form action="/api/month.csv">${input('month',t('الشهر','Month'),'month','value='+today.slice(0,7))}<button>CSV</button></form></details>`
}

let jordan, checkReportLocation
function deviceFix(signal,progress) {
    const geo=navigator.geolocation
    if(!geo) throw Error(t('الموقع غير متاح. افتح الموقع باتصال آمن.','Location unavailable. Use HTTPS.'))
    return new Promise((resolve,reject)=>{
        let id,done=false
        const stop=()=>{
            done=true
            clearTimeout(timer)
            if(id!==undefined) geo.clearWatch(id)
            signal.removeEventListener('abort',cancel)
        }
        const cancel=()=>{stop(); resolve(null)}
        const fail=message=>{stop(); reject(Error(message))}
        const timer=setTimeout(()=>fail(t('لم نحصل على موقع بدقة 100 متر أو أفضل. فعّل الموقع الدقيق أو جرّب من هاتفك.','No fix within 100 m accuracy. Enable precise location or try your phone.')),25000)
        signal.addEventListener('abort',cancel)
        try {
            id=geo.watchPosition(pos=>{
                if(done)return
                const {latitude,longitude,accuracy}=pos.coords
                const age=Date.now()-pos.timestamp
                if(!(accuracy>0 && accuracy<=me.reportRadius && age>=-10000 && age<=60000 && Number.isFinite(latitude) && Number.isFinite(longitude))){
                    progress(t('بانتظار دقة 100 متر أو أفضل…','Waiting for accuracy of 100 m or better…'))
                    return
                }
                stop()
                resolve({latitude,longitude,accuracy,stamp:pos.timestamp/1000})
            },err=>{
                if(done)return
                if(err.code===1)fail(t('اسمح بالوصول للموقع من إعدادات المتصفح.','Allow location access in browser settings.'))
                else progress(t('تعذّر تحديد موقعك. جارٍ إعادة المحاولة…','Location unavailable. Retrying…'))
            },{enableHighAccuracy:true,maximumAge:0,timeout:25000})
            if(done)geo.clearWatch(id)
        } catch(err){fail(err.message)}
    })
}
function insideJordan(lat, lon) {
    let inside = false
    const ring = jordan.border
    for (let i = 1; i < ring.length; i++) {
        const [y,x] = ring[i-1], [v,u] = ring[i]
        if ((y > lat) !== (v > lat) && lon < x+(lat-y)*(u-x)/(v-y)) inside = !inside
    }
    return inside
}

function draw() {
    pin = null
    const bounds=L.latLngBounds(jordan.border)
    map=L.map('map',{zoomControl:false,zoomSnap:0.25,maxZoom:19,maxBounds:bounds.pad(.04),maxBoundsViscosity:1})
    map.fitBounds(bounds,{padding:[15,18]})
    map.setMinZoom(map.getZoom())
    L.control.zoom({zoomInTitle:t('تكبير','Zoom in'),zoomOutTitle:t('تصغير','Zoom out')}).addTo(map)
    const base=map.createPane('local')
    base.style.zIndex=150
    const style={pane:'local',interactive:false}
    // Clip the same Jordan outline at the service latitude for both views.
    const cut = me.districtLat
    const sections = {North:[], South:[]}
    const side = lat => lat >= cut ? 'North' : 'South'
    jordan.border.forEach(([y,x],i,ring)=>{
        const [v,u] = ring[(i+1)%ring.length]
        sections[side(y)].push([y,x])
        if(side(y)!==side(v)){
            const cross = [cut,x+(u-x)*(cut-y)/(v-y)]
            sections.North.push(cross)
            sections.South.push(cross)
        }
    })
    for(const d of me.districts) {
        L.polygon(sections[d],{...style,stroke:false,fillColor:d==='North'?'#c8e8de':'#ffe2b6',fillOpacity:1}).addTo(map)
    }
    L.polyline(jordan.roads,{...style,color:'#d4ac70',weight:1.5,opacity:.85}).addTo(map)
    L.polyline([[cut,bounds.getWest()],[cut,bounds.getEast()]],{
        color:'#483760',weight:3,dashArray:'7 5',interactive:false
    }).addTo(map)
    const outer=[[8,10],[8,65],[55,65],[55,10]]
    L.polygon([outer,jordan.border],{interactive:false,stroke:false,fillColor:'#deecec',fillOpacity:1,smoothFactor:0}).addTo(map)
    L.polyline(jordan.border,{color:'#39796d',weight:1.6,interactive:false}).addTo(map)
    map.attributionControl.addAttribution('Natural Earth')
    const cities=[
        [31.954,35.911,'عمّان','Amman',0],
        [32.555,35.85,'إربد','Irbid',0],
        [29.532,35.007,'العقبة','Aqaba',0],
        [30.194,35.735,'معان','Ma’an',0],
        [31.18,35.705,'الكرك','Karak',0],
        [31.834,36.82,'الأزرق','Azraq',0],
        [32.34,36.21,'المفرق','Mafraq',7.5],
        [32.07,36.09,'الزرقاء','Zarqa',8.5],
        [31.72,35.795,'مادبا','Madaba',8],
        [30.84,35.60,'الطفيلة','Tafilah',8],
        [32.274,35.89,'جرش','Jerash',9],
        [32.332,35.75,'عجلون','Ajloun',9.5],
        [32.04,35.73,'السلط','Salt',9],
        [30.33,35.44,'البتراء','Petra',8]
    ]
    map.createPane('townLabels').style.zIndex=425
    const labels=L.layerGroup().addTo(map)
    function placeNames() {
        labels.clearLayers()
        for(const [lat,lon,arabic,english,min] of cities) {
            if(map.getZoom()<min || map.getZoom()>=10) continue
            L.marker([lat,lon],{pane:'townLabels',interactive:false,keyboard:false,
                icon:L.divIcon({className:'town',iconSize:[7,7],html:'<span>'+t(arabic,english)+'</span>'})}).addTo(labels)
        }
    }
    placeNames()
    map.on('zoomend',placeNames)
    const streets=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
        attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        referrerPolicy:'strict-origin-when-cross-origin',noWrap:true,bounds,minZoom:10,maxZoom:19
    })
    streets.on('tileerror', e=>{
        e.tile.style.display='none'
        if(!map || !map.hasLayer(streets)) return
        map.removeLayer(streets)
        if(!$('#locateMe')) map.fitBounds(bounds,{padding:[15,18],animate:false})
        if(!$('#locateMe')) $('#mapHint').textContent=t('تعذّر تحميل الشوارع. خريطة الأردن المحلية متاحة.','Street tiles unavailable. Showing the local Jordan map.')
    })
    streets.addTo(map)
    for (const p of points) L.circleMarker([p.lat,p.lon],{color:'#005847',fillOpacity:.85,radius:8})
        .bindPopup('#'+p.id+' · '+l(p.category)).addTo(map)
    if (me.role==='Resident') {
        const area=$('[name=district]'), lat=$('[name=lat]'), lon=$('[name=lon]')
        const hint=$('#mapHint'), initial=hint.textContent
        const locateButton=$('#locateMe')
        let device, zone, dot, tracking, revision=0
        const distance=(y,x)=>device ? map.distance(device,[y,x]) : 0
        const tooFar=(y,x)=>distance(y,x)>me.reportRadius+1e-7
        const rangeError=()=>l('Report must be within 100 m of your location')
        async function refreshFix(){
            const current=++revision
            locateButton.disabled=true
            dot?.remove()
            tracking?.abort()
            zone?.remove()
            device=null
            hint.textContent=t('جارٍ تحديد موقعك…','Locating…')
            try {
                tracking=new AbortController()
                const fix=await deviceFix(tracking.signal,msg=>hint.textContent=msg)
                if(!fix || current!==revision || !locateButton.isConnected) return
                const point=[fix.latitude,fix.longitude]
                if(!insideJordan(...point)) throw Error(t('قراءة الجهاز خارج الأردن. تأكد من إعدادات الموقع.','Device location is outside Jordan. Check location settings.'))
                const color='#1262c9'
                const label=t('أنت هنا','You are here')
                const accuracy=' ±'+Math.ceil(fix.accuracy)+t(' م',' m')
                const marker=L.circleMarker(point,{radius:8,weight:3,color:'white',fillColor:color,fillOpacity:1,interactive:false}).addTo(map)
                marker.bindTooltip(label+accuracy,{permanent:true,direction:'top',offset:[0,-12]})
                device=point
                zone=L.circle(device,{radius:me.reportRadius,color,fillOpacity:.12,weight:2,interactive:false}).addTo(map)
                dot=marker.bringToFront()
                return fix
            } catch(err) {
                if(current!==revision) return
                hint.textContent=err.message
                throw err
            } finally {
                if(current===revision) locateButton.disabled=false
            }
        }
        locateButton.onclick=async()=>{
            reset()
            try {
                const fix=await refreshFix()
                if(!fix) return
                map.invalidateSize()
                map.fitBounds(zone.getBounds(),{padding:[25,25],animate:false})
                lat.value=device[0].toFixed(6)
                lon.value=device[1].toFixed(6)
                locate(false)
            } catch(err) { notice(err.message) }
        }
        checkReportLocation=async data=>{
            const fix=await refreshFix()
            if(!fix) return false
            const y=Number(data.get('lat')), x=Number(data.get('lon'))
            locate(false)
            if(tooFar(y,x)){
                map.fitBounds(zone.getBounds(),{padding:[25,25],animate:false})
                throw Error(rangeError())
            }
            data.set('deviceLat',fix.latitude)
            data.set('deviceLon',fix.longitude)
            data.set('accuracy',fix.accuracy)
            data.set('fixTime',fix.stamp)
            return true
        }
        function unpin(){
            pin?.remove()
            pin=null
            hint.textContent=initial
        }
        function reset(){
            ++revision
            locateButton.disabled=false
            tracking?.abort()
            zone?.remove()
            dot?.remove()
            device=null
            unpin()
            lat.value=lon.value=area.value=''
            notice('')
        }
        function locate(pan){
            unpin()
            const y=lat.valueAsNumber, x=lon.valueAsNumber
            if(!Number.isFinite(y)||!Number.isFinite(x)) return
            if(!insideJordan(y,x)){
                area.value=''
                hint.textContent=l('Choose a location inside Jordan')
                return
            }
            area.value=side(y)
            hint.textContent=t('الموقع المحدد · ','Selected location · ')+l(area.value)
            if(tooFar(y,x)){
                hint.textContent=rangeError()
                return
            }
            if(device) hint.textContent+=' · '+Math.round(distance(y,x))+t(' متر من موقعك',' m from you')
            pin=L.circleMarker([y,x],{color:'#a6320b',radius:10,fillOpacity:0.1,interactive:false}).addTo(map)
            if(pan) map.panTo([y,x],{animate:false})
        }
        map.on('click',e=>{
            const y=e.latlng.lat.toFixed(6), x=e.latlng.lng.toFixed(6)
            if(!insideJordan(+y,+x)){
                unpin()
                lat.value=lon.value=area.value=''
                hint.textContent=l('Choose a location inside Jordan')
                return notice(hint.textContent)
            }
            if(tooFar(+y,+x)){
                unpin()
                lat.value=lon.value=area.value=''
                hint.textContent=rangeError()
                return notice(rangeError())
            }
            notice('')
            lat.value=y
            lon.value=x
            locate(false)
        })
        lat.oninput=lon.oninput=()=>{notice(''); locate(true)}
        area.onchange=()=>{
            const d=area.value
            reset()
            area.value=d
            map.fitBounds(d?sections[d]:bounds,{padding:[15,18],animate:false})
            if(d) hint.textContent=t('حدّد نقطة في ','Choose a point in ')+l(d)
        }
        $('#clearPoint').onclick=()=>{
            reset()
            map.fitBounds(bounds,{padding:[15,18],animate:false})
        }
    }
    document.querySelectorAll('[data-focus]').forEach(btn=>btn.onclick=()=>{
        const p=points.find(x=>x.id==btn.dataset.focus)
        map.setView([p.lat,p.lon],17)
        $('#map').scrollIntoView({block:'center'})
    })
    $('#resetJordan').onclick=()=>map.fitBounds(bounds,{padding:[15,18]})
}

async function render() {
    ;
    [me, points] = await Promise.all([api('me'), api('map')])
    $('#user').innerHTML = me.role ? esc(me.staffName?.[document.documentElement.lang] ?? me.name) + ' ' + form('account/logout', '', t('خروج', 'Sign out')) : ''
    if(!me.role || me.role==='Resident'){
        jordan ??= await fetch('/static/jordan.json').then(r=>r.json())
        points=points.filter(p=>insideJordan(p.lat,p.lon))
    }
    const resident = me.role === 'Resident'
    const side = !me.role ? account() : (resident ? compose() : '') + `<article><h2>${t('الإشعارات','Notifications')}</h2>${historyList(me.notices)}</article>`
    const empty = t('لا توجد بلاغات حاليًا', 'No reports yet')
    const workQueue=['Dispatcher','Crew'].includes(me.role)
    const reports = me.reports ? `<h2>${resident?t('بلاغاتي','My reports'):t('قائمة العمل','Work queue')}</h2>${workQueue?districtSelect(true)+'<div id="queue"></div>':me.reports.map(card).join('')||empty}` : ''
    const audit = me.audit ? `<article><h2>${t('سجل التدقيق · الإجراء والمستخدم والحالة','Audit · action, actor and status')}</h2><div id="auditList">${historyList(me.audit)}</div></article>` : ''
    if (map) map.remove()
    $('#view').innerHTML = `<h1>${me.role?l(me.role):t('بلاغات الخدمات البلدية','Municipal service reports')}</h1><div class="grid"><section>${['Admin','Supervisor'].includes(me.role)?board():''}${audit}${!me.role||resident?publicMap():''}${reports}</section><aside>${['Admin','Supervisor','Dispatcher'].includes(me.role)?'<article id="dispatchMonitor" aria-live="polite"></article>':''}${side}</aside></div>`
    monitorDispatch()
    if (workQueue) {
        const filter=$('#view section [name=district]')
        const queue=$('#queue')
        filter.value=queueDistrict
        filter.onchange=()=>{
            queueDistrict=filter.value
            queue.innerHTML=me.reports.filter(r=>!queueDistrict||r.district===queueDistrict).map(card).join('')||empty
        }
        filter.onchange()
    }
    const dashboard=$('[data-url="dashboard"]')
    if(dashboard) dashboard.onchange=()=>{
        $('output').textContent=''
        $('#activeTasks').replaceChildren()
    }
    if ($('#map')) draw()
    if (location.hash === '#staff' && $('#staff')) {
        $('#staff').scrollIntoView()
        history.replaceState(null, '', '/')
    }
}
document.addEventListener('submit', async e => {
    const f = e.target
    if (!f.dataset.url) return
    e.preventDefault()
    const url = e.submitter.value === 'register' ? 'account/register' : f.dataset.url
    const data = new FormData(f)
    e.submitter.disabled = true
    notice('')
    try {
        if (url === 'dashboard') {
            const d = await api('dashboard?' + new URLSearchParams(data))
            $('output').textContent = `${l('Resolved')}: ${d.resolved} · ${t('ضمن المهلة','On time')}: ${d.ontime}% · ${t('متأخرة','Overdue')}: ${d.overdue} · ${t('بانتظار البدء','Pending start')}: ${d.pending} (${t('منها بانتظار القبول','Awaiting acceptance')}: ${d.unaccepted})`
            $('#activeTasks').innerHTML=activeTasks(d.tasks)
            return
        }
        if(url==='reports' && !insideJordan(Number(data.get('lat')),Number(data.get('lon')))) return notice(l('Choose a location inside Jordan'))
        if(url==='reports') await preparePhoto(data,'original')
        if(url.endsWith('/resolve')) await preparePhoto(data,'photo')
        if(url==='reports' && !(await checkReportLocation(data))) return
        let r = await api(url, data)
        if (r.sent) {
            f.reset()
            notice(t('تم إرسال الرسالة للطاقم','Message sent to crew'))
            if(me.role==='Admin'){
                me=await api('me')
                $('#auditList').innerHTML=historyList(me.audit)
            }
            return
        }
        if (r.matches) {
            if (!confirm(t('بلاغات مشابهة ضمن ٥٠ مترًا. هل تريد تقديم بلاغ منفصل؟ ', 'Nearby matches. Submit separately? ') + r.matches.join(', '))) return
            data.set('continue', 'yes')
            if(!(await checkReportLocation(data))) return
            r = await api(url, data)
        }
        if (url === 'account/register') return notice(r.delivery === 'smtp' ? t('راجع بريدك الإلكتروني لتفعيل الحساب','Check your email to activate the account') : t('افتح رابط التفعيل الظاهر في نافذة تشغيل الخادم التجريبي', 'Open the verification link in the server console'))
        if (url.startsWith('account')) return location.reload()
        await render()
        notice(r.dispute ? l('dispute') : t('تم الحفظ', 'Saved'))
    } catch (err) {
        notice(err.message)
        if(url==='reports') {
            $('#mapHint').textContent=err.message
            $('#mapHint').scrollIntoView({block:'center'})
        }
    } finally {
        e.submitter.disabled = false
    }
})
async function boot() {
    if (location.hash.startsWith('#verify=')) {
        const d = new FormData()
        d.set('token', location.hash.slice(8))
        history.replaceState(null, '', '/')
        try {await api('account/verify', d)} catch(error) {await render();notice(error.message);return}
        return location.reload()
    }
    await render()
}
boot().catch(err => notice(err.message))


window.addEventListener('hashchange', () => {
    if (location.hash.startsWith('#verify=')) boot().catch(err => notice(err.message))
})


