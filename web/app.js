import {icon} from './icons.js'
import {inspect} from './chart.js'
import {pages,sources,actions,esc,btn,date,navigation,header,view,warnings,details,passwordForm,confirmation} from './views.js'

const $ = selector => document.querySelector(selector)
const dialog = $('dialog')
const mobile = matchMedia('(max-width: 860px)')
let session, status, page, pending, timer, toastTimer, request
let stale = false, hours = 1

function notify(message) {
  clearTimeout(toastTimer)
  $('#toast').textContent = message
  $('#toast').hidden = false
  toastTimer = setTimeout(()=> $('#toast').hidden = true, 5000)
}

async function api(path,body) {
  const owner = session
  const post = body !== undefined
  let response
  try {
    response = await fetch('/api/' + path,{
      credentials:'same-origin', cache:'no-store', redirect:'error',
      signal:AbortSignal.timeout(post ? 120000 : 14000),
      ...(post ? {method:'POST',headers:{'Content-Type':'application/json','X-PiControl':'1'},body:JSON.stringify(body)} : {})
    })
  } catch {
    throw new Error(post ? 'Keine Antwort. Prüfe den aktuellen Zustand, bevor du den Vorgang wiederholst.' : 'Keine Verbindung zum Server.')
  }
  const data = await response.json().catch(()=>null)
  if (owner !== session) throw new Error('Sitzung beendet.')
  if (response.status===401 && path !== 'login') setSession({authenticated:false},data?.error || 'Bitte erneut anmelden.')
  if (!response.ok || !data) throw new Error(data?.error || 'Ungültige Serverantwort.')
  return data
}

function showError(form,text) {
  const error = form.querySelector('[role=alert]')
  error.textContent = text
  error.hidden = !text
}

function setSession(next,message='') {
  clearInterval(timer)
  clearTimeout(toastTimer)
  closeModal()
  nav(false)
  session=next
  status=request=null
  stale=false
  $('#toast').hidden = $('#notice').hidden = $('#connecting').hidden = true
  $('#content').replaceChildren()
  $('#account').replaceChildren()
  $('#login').reset()
  $('#setup')?.remove()
  document.title='PiControl'
  const ready = next.authenticated && !next.setup
  $('#shell').hidden = !ready
  $('#auth').hidden = ready
  $('#login').hidden = !!next.authenticated
  if (!next.authenticated) {
    showError($('#login'),message)
    $('#login input').focus()
  } else if (next.setup) {
    $('.auth-box').insertAdjacentHTML('beforeend',`<div id="setup"><h1>Ersteinrichtung</h1>
      <p>Lege am freigegebenen Gerät ein neues Passwort fest, um PiControl zu verwenden.</p>${passwordForm()}</div>`)
    $('#setup input').focus()
  } else {
    $('#account').innerHTML = `<span>${esc(next.username.slice(0,2).toUpperCase())}</span>${esc(next.username)}`
    route()
    refresh()
    timer = setInterval(refresh,15000)
  }
}

function nav(open) {
  $('#sidebar').classList.toggle('open',open)
  $('#sidebar').inert = mobile.matches && !open
  $('main').inert = open
  $('#shade').hidden = !open
  if (open) $('nav a[aria-current]')?.focus()
}

function route() {
  if ($('#shell').hidden) return
  closeModal()
  nav(false)
  const hash = location.hash.slice(1)
  page = Object.hasOwn(pages,hash) ? hash : 'overview'
  document.title = pages[page] + ' · PiControl'
  $('header').innerHTML = header(page)
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#' + page) link.setAttribute('aria-current','page')
    else link.removeAttribute('aria-current')
  }
  render()
  window.scrollTo(0,0)
}

function render() {
  if (!status) {
    $('#content').textContent = stale ? '' : 'Daten werden geladen …'
    return
  }
  const count = status.warnings.length
  const badge = $('header b')
  badge.hidden = !count
  badge.textContent = count
  badge.parentElement.setAttribute('aria-label',`Hinweise (${count})`)
  $('#refresh').title = 'Aktualisieren · Stand ' + date(status.time)
  const focus = document.activeElement
  const controls = 'button,a,select,input'
  const index = [...$('#content').querySelectorAll(controls)].indexOf(focus)
  $('#content').innerHTML = view(page,status,hours,stale)
  const replacement = $('#content').querySelectorAll(controls)[index]
  if (replacement && replacement.dataset.value===focus.dataset.value && replacement.id===focus.id)
    replacement.focus({preventScroll:true})
}

async function refresh(manual=false) {
  if (request || $('#shell').hidden) return
  // Leave native time range pickers and chart drags intact during polling.
  if (!manual && (document.querySelector('#sample:active') || (CSS.supports('selector(:open)') && document.querySelector('#range:open')))) return
  const current = request = api('status')
  $('#refresh').classList.add('spin')
  try {
    const data = await current
    if (current !== request) return
    for (const key of ['warnings','disks','history','containers','network','domains','monitors','updates','units','events'])
      if (!Array.isArray(data[key])) data[key]=[]
    status = data
    stale = false
    $('#notice').hidden=true
    if (manual) notify('Daten aktualisiert.')
  } catch (error) {
    if (current !== request) return
    stale = true
    $('#notice').hidden = false
    $('#notice').textContent = error.message + (status ? ' Letzter Stand ' + date(status.time) : '') + ' · Neuer Versuch in 15 Sekunden.'
  } finally {
    if (current === request) {
      request=null
      $('#refresh').classList.remove('spin')
      render()
    }
  }
}

function closeModal() {
  dialog.close()
  dialog.replaceChildren()
  pending=null
}
function modal(title,markup,wide=false) {
  dialog.classList.toggle('wide',wide)
  dialog.innerHTML = `<div class="row"><h2 id="modal-title">${esc(title)}</h2>
    ${btn('close',icon('close')+'<span class="sr">Schließen</span>','','square')}</div>${markup}`
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop=0
  dialog.querySelector('input')?.focus()
}

async function logs(key) {
  if (!Object.hasOwn(sources,key)) return
  modal('Protokoll · ' + sources[key],'<pre tabindex="0" role="status">Protokoll wird geladen …</pre>' +
    btn('logs',icon('refresh')+' Aktualisieren',key),true)
  const pre=$('pre')
  try {
    const data=await api('logs?name='+encodeURIComponent(key))
    pre.textContent=data.lines?.join('\n') || 'Keine Einträge vorhanden.'
    pre.scrollTop=pre.scrollHeight
  } catch (error) { pre.textContent=error.message }
}

function confirmAction(key,value='') {
  pending = {key,value}
  modal(actions[key],confirmation(key,value))
}

async function submitAction(form) {
  const {key,value} = pending
  const fields = Object.fromEntries(new FormData(form))
  const body = {action:key,password:fields.password}
  const domain = ['add','remove'].includes(key)
  if (key==='restart') body.name=value
  if (key==='remove') body.domain=value
  if (key==='add') {
    body.domain = fields.domain.trim().toLowerCase()
    body.target = fields.target.trim()
    if (!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.home\.arpa$/.test(body.domain))
      throw new Error('Bitte gib einen gültigen Namen unter .home.arpa ein.')
    const match = /^https?:\/\/(\d{1,3}(?:\.\d{1,3}){3}):([1-9]\d{0,4})$/.exec(body.target)
    if (!match || match[1].split('.').some(v=>+v>255) || +match[2]<1 || +match[2]>65535) throw new Error('Prüfe Zieladresse, Protokoll und Port.')
  }
  const result = await api(domain?'domain':'action',body)
  if (form.isConnected) closeModal()
  notify(result.message)
  request=null
  refresh()
}

document.addEventListener('submit',async e=>{
  e.preventDefault()
  const form=e.target
  if (form.ariaBusy==='true') return
  form.ariaBusy='true'
  form.querySelectorAll('button').forEach(b=>b.disabled=true)
  showError(form,'')
  try {
    const fields = Object.fromEntries(new FormData(form))
    if (form.id==='login') setSession(await api('login',fields))
    if (form.id==='password') {
      if (fields.password!==fields.repeat) throw new Error('Die Passwörter stimmen nicht überein.')
      setSession(await api('password',{current:fields.current,password:fields.password}))
      notify('Passwort gespeichert.')
    }
    if (form.id==='confirm') await submitAction(form)
  } catch (error) {
    if (form.id==='login') form.elements.password.value=''
    if (form.isConnected) showError(form,error.message)
  } finally {
    form.ariaBusy='false'
    form.querySelectorAll('button').forEach(b=>b.disabled=false)
  }
})

document.addEventListener('click',async e=>{
  if (e.target.closest('.skip')) { e.preventDefault(); $('#content').focus(); return }
  if (e.target.closest('aside a')) nav(false)
  const button = e.target.closest('[data-action]')
  if (!button) return
  const {action,value}=button.dataset
  switch (action) {
    case 'menu': nav(true); break
    case 'close-nav': nav(false); break
    case 'close': closeModal(); break
    case 'account':
      nav(false)
      modal(session.username,`<div class="stack"><a href="#settings" data-action="close">${icon('settings')} Einstellungen</a>${btn('logout',icon('logout')+' Abmelden')}</div>`)
      break
    case 'logout':
      try { setSession(await api('logout',{})) }
      catch (error) { if (session?.authenticated) modal('Abmeldung fehlgeschlagen',esc(error.message)) }
      break
    case 'password': modal('Passwort ändern',passwordForm()); break
    case 'refresh': refresh(true); break
    case 'warnings': modal('Hinweise',status ? warnings(status) : 'Noch keine Daten verfügbar.'); break
    case 'power':
      modal('Serveraktionen','<div class="stack">' + ['backup','check-updates','reboot','poweroff'].map(k=>
        btn('confirm',icon(k==='backup'?'backups':k==='poweroff'?'power':'refresh')+actions[k],k,k==='poweroff'?'bad':'')).join('')+'</div>')
      break
    case 'logs': logs(value); break
    case 'container': {
      const c=status.containers.find(c=>c.name===value)
      if (c) modal(c.name,details(c))
      break
    }
    case 'confirm': confirmAction(value); break
    case 'restart': confirmAction('restart',value); break
    case 'add': confirmAction('add'); break
    case 'remove': if (status.domains.some(d=>d.domain===value && d.custom===true)) confirmAction('remove',value); break
  }
})

dialog.addEventListener('cancel',e=>{
  e.preventDefault()
  if (!dialog.querySelector('[aria-busy=true]')) closeModal()
})
document.addEventListener('keydown',e=>{
  if (e.key==='Escape' && !$('#shade').hidden) { nav(false); $('.mobile').focus() }
})
document.addEventListener('change',e=>{
  if (e.target.id==='range') { hours=Number(e.target.value); render() }
})
document.addEventListener('input',e=>{ if (e.target.id==='sample') inspect(e.target,status) })
document.addEventListener('pointermove',e=>{
  if (e.target.id!=='sample') return
  const rect=e.target.getBoundingClientRect()
  e.target.value=e.target.max * (e.clientX-rect.x)/rect.width
  inspect(e.target,status)
})
for (const event of ['pointerout','focusout']) document.addEventListener(event,e=>{
  if (e.target.id==='sample') e.target.nextElementSibling.hidden=true
})
mobile.addEventListener('change',()=>nav(false))
window.addEventListener('hashchange',route)
$('nav').innerHTML=navigation()
api('session').then(data=>setSession(data)).catch(error=>setSession({authenticated:false},error.message))
