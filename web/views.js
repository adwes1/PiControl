import {icon} from './icons.js'
import {chart} from './chart.js'

export const pages = {
  overview:'Übersicht', system:'System', docker:'Docker', storage:'Speicher', network:'Netzwerk',
  backups:'Backups', updates:'Updates', domains:'Domains', adguard:'AdGuard', caddy:'Caddy',
  monitoring:'Monitoring', logs:'Protokolle', settings:'Einstellungen',
}
export const sources = {system:'System', backup:'Backup', adguardhome:'AdGuard Home', caddy:'Caddy', 'uptime-kuma':'Uptime Kuma'}
export const actions = {restart:'Container neu starten', backup:'Backup starten', 'check-updates':'Updates prüfen',
  reboot:'Server neu starten', poweroff:'Server herunterfahren', add:'Domain hinzufügen', remove:'Domain entfernen'}

const entities = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}
export function esc(value) {
  return String(value ?? '–').replace(/[&<>"']/g, char => entities[char])
}

const nameOf = key => Object.hasOwn(sources,key) ? sources[key] : key
const num = (n, digits=1, unit='') => Number.isFinite(n) ? n.toLocaleString('de-DE',{maximumFractionDigits:digits}) + unit : '–'
const pct = n => num(n,1,' %')
const temp = n => num(n,1,' °C')
const yes = v => v == null ? '–' : (v ? 'Ja' : 'Nein')
const empty = text => `<p class="muted">${text}</p>`
const list = (items, render, text='Keine Einträge vorhanden.') => items?.length ? items.map(render).join('') : empty(text)
const panel = (title, body, link='') => `<section class="panel"><div class="row"><h2>${title}</h2>${link}</div>${body}</section>`
const group = body => `<div class="group">${body}</div>`
const toolbar = body => `<div class="toolbar">${body}</div>`
export const btn = (key,label,value='',cls='outline') => `<button type="button" class="${cls}" data-action="${key}" data-value="${esc(value)}">${label}</button>`
const go = (key, label) => `<a class="link" href="#${key}">${label} ${icon('arrow')}</a>`
const logButton = key => Object.hasOwn(sources,key) ? btn('logs',icon('logs')+' Protokoll',key) : ''
const action = key => btn('confirm', actions[key], key)
const rows = items => `<dl>${items.map(([label,value]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`
const state = (ok,on='Online',off='Offline') => `<span class="state ${ok == null ? 'muted' : ok ? 'good' : 'bad'}"><i class="dot"></i>${ok == null ? 'Unbekannt' : esc(ok ? on : off)}</span>`

function bytes(n) {
  if (!Number.isFinite(n)) return '–'
  const i = Math.max(0, Math.min(4, Math.floor(Math.log(Math.max(1,n)) / Math.log(1024))))
  return num(n / 1024**i,2,' ' + ['B','KiB','MiB','GiB','TiB'][i])
}

function uptime(n) {
  if (!Number.isFinite(n)) return '–'
  return (n >= 86400 ? Math.floor(n/86400) + ' T. ' : '') + Math.floor(n/3600%24) + ' Std. ' + Math.floor(n/60%60) + ' Min.'
}

export function date(t, now) {
  if (!Number.isFinite(t)) return '–'
  const d = new Date(t*1000)
  const day = new Date(now*1000)
  const clock = d.toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'})
  for (const label of ['Heute','Morgen']) {
    if (day.toDateString() === d.toDateString()) return label + ', ' + clock
    day.setDate(day.getDate()+1)
  }
  return d.toLocaleDateString('de-DE') + ', ' + clock
}

export function navigation() {
  const groups = {system:'Server',domains:'Heimnetz',logs:''}
  return Object.entries(pages).map(([key,title]) =>
    (Object.hasOwn(groups,key) ? (groups[key] ? `<h3>${groups[key]}</h3>` : '<hr>') : '') +
    `<a href="#${key}">${icon(key === 'updates' ? 'refresh' : key)}${title}</a>`).join('')
}

export function header(page) {
  return `<button class="square mobile" data-action="menu" aria-label="Menü öffnen" aria-controls="sidebar">${icon('menu')}</button>
    <h1>${pages[page]}</h1>
    <button class="square" id="refresh" data-action="refresh" aria-label="Aktualisieren" title="Aktualisieren">${icon('refresh')}</button>
    <button class="square" data-action="warnings" aria-label="Hinweise" title="Hinweise">${icon('bell')}<b hidden></b></button>
    <button class="outline" id="power" data-action="power" aria-label="Serveraktionen">${icon('power')}<span>Serveraktionen</span>${icon('down')}</button>`
}

function banner(s,stale) {
  const model = s.model?.replace(/ Rev [0-9.]+$/, '')
  return `<section class="hero panel">
    <div class="identity">${state(!stale,'Online','Verbindung unterbrochen')}<h2>${esc(s.host)}</h2>
      <p>${[model,s.ip].filter(Boolean).map(v=>'<span>'+esc(v)+'</span>').join('')}</p></div>
    <div class="stats">${[['System',s.os],['Laufzeit',uptime(s.uptime)],['Temperatur',temp(s.temp)]]
      .map(([k,v])=>`<div>${k}<strong>${esc(v)}</strong></div>`).join('')}</div>
    <div class="art"><img src="/board.png" alt=""></div>
  </section>`
}

function disk(d,i) {
  return `<div class="disk">${icon('storage')}<div><div class="row"><strong>${esc(d.name)}</strong><strong>${pct(d.percent)}</strong></div>
    <div class="bar">${Number.isFinite(d.percent) ? `<div class="${i%2 ? 'ram' : 'cpu'}" style="width:${Math.max(0,Math.min(100,d.percent))}%"></div>` : ''}</div>
    <small>${Number.isFinite(d.free) ? bytes(d.free)+' frei' : 'Freier Speicher unbekannt'}</small></div></div>`
}

function serviceIcon(name) {
  if (name === 'adguardhome') return `<span class="service shield">${icon('check')}</span>`
  if (name === 'caddy') return '<span class="service blue"><svg viewBox="0 0 32 32" width="80%" fill="none" stroke="white" stroke-width="2.6"><path d="M4 26 9 13 16 8 23 13 28 26M9 13h14M16 8V5"/></svg></span>'
  if (name === 'uptime-kuma') return '<svg class="service" viewBox="0 0 32 32" fill="#58eebd"><circle cx="6" cy="8" r="5"/><circle cx="26" cy="8" r="5"/><ellipse cx="16" cy="17" rx="15" ry="13"/><path stroke="#102027" stroke-width="3.7" stroke-linecap="round" d="M10 15h.1M22 15h.1M16 19h.1"/><path stroke="#102027" d="M16 19v3m-2 0h4"/></svg>'
  return `<span class="service generic">${icon('docker')}</span>`
}

function containerState(c) {
  const label = {exited:'Beendet',paused:'Pausiert',restarting:'Neustart',created:'Erstellt',dead:'Fehler'}
  return state(c.status == null ? null : c.status==='running' && c.health!=='unhealthy','Läuft',
    c.health==='unhealthy' ? 'Fehler' : Object.hasOwn(label,c.status) ? label[c.status] : c.status)
}

function containers(s,full=false) {
  return list(full ? s.containers : s.containers.slice(0,3), c =>
    `<button class="container" data-action="container" data-value="${esc(c.name)}">
      ${serviceIcon(c.name)}<strong>${esc(nameOf(c.name))}</strong><span class="version">${esc(c.version)}</span>
      ${containerState(c)}${icon('more')}</button>`, 'Keine Container gefunden.')
}

export function details(c) {
  return rows([['Name',c.name],['ID',c.id],['Image',c.image],['Version',c.version],['Status',c.status],
    ['Healthcheck',c.health],['Neustarts',num(c.restarts)],['Gestartet',date(c.started)],['Ports',c.ports?.join(', ') || '–']]) +
    toolbar(logButton(c.name) + btn('restart',icon('refresh')+' Neu starten',c.name))
}

function backup(b,now,full=false) {
  if (!b) return empty('Keine Backupdaten verfügbar.')
  const good = b.result==='success'
  const text = good ? 'Letztes Backup erfolgreich' : b.result === 'failed' || b.result === 'failure' ? 'Letztes Backup fehlgeschlagen' : b.result || 'Noch kein Ergebnis'
  return `<strong class="result ${good?'good':'warn'}">${icon(good?'ok':'warning')}${esc(text)}</strong>` +
    rows([['Letzter Lauf',date(b.last,now)],['Nächster Lauf',date(b.next,now)],['Sicherungen',num(b.count)],
      ...(full ? [['Zeitplan aktiv',yes(b.timer)],['Backup-Laufwerk eingebunden',yes(b.mounted)]] : [])]) +
    (full ? toolbar(action('backup') + logButton('backup')) : go('backups','Verlauf ansehen'))
}

function overview(s,hours,stale) {
  return banner(s,stale) + '<div class="dashboard">' + chart(s,hours) +
    panel('Speicher',list(s.disks.slice(0,2),disk,'Keine Laufwerke verfügbar.'),`<a href="#storage" aria-label="Alle Laufwerke" class="square">${icon('arrow')}</a>`) +
    panel('Docker-Container',containers(s),`<a class="link" href="#docker">Alle anzeigen ${icon('external')}</a>`) +
    panel('Datensicherung',backup(s.backup,s.time)) + '</div>'
}

function webLink(d) {
  if (!d || !/^[a-z0-9.-]+\.home\.arpa$/i.test(d.domain)) return ''
  return `<a class="link" href="https://${esc(d.domain)}/" target="_blank" rel="noopener noreferrer">${esc(d.name || d.domain)} öffnen ${icon('external')}</a>`
}
function domain(d,editable) {
  return panel(esc(d.domain),rows([['Dienst',d.name],['Ziel',d.target],['DNS',d.dns],['HTTP-Status',d.code],
    ['Zertifikat gültig bis',date(d.expires)],['Eintrag',d.custom ? 'Eigene Domain' : 'Geschützt']]) +
    toolbar(webLink(d) + (editable && d.custom === true ? btn('remove','Entfernen',d.domain,'outline bad') : '')),state(d.online))
}

export function warnings(s) {
  return list(s.warnings,w=>`<p class="warn">${icon('warning')} ${esc(w)}</p>`,'Keine aktuellen Hinweise.')
}

export function view(page,s,hours,stale) {
  switch (page) {
    case 'overview': return overview(s,hours,stale)
    case 'system': return banner(s,stale) + group(panel('Systemdaten',
      rows([['Modell',s.model],['Betriebssystem',s.os],['Kernel',s.kernel],['CPU',pct(s.cpu)],['RAM',pct(s.ram)],['Arbeitsspeicher',bytes(s.ramTotal)],
        ['Last (1 / 5 / 15 Min.)',s.load?.map(v=>num(v,2)).join(' / ')],['Datenstand',date(s.time)]]) + toolbar(logButton('system'))) +
      panel('Dienste',s.units.length ? rows(s.units.map(u=>[u.name,u.status])) : empty('Keine Dienste gemeldet.'))) + chart(s,hours)
    case 'docker': return panel('Docker-Container',containers(s,true),`<small>Docker ${esc(s.docker)}</small>`)
    case 'storage': return group(list(s.disks,(d,i)=>panel(esc(d.mount),disk(d,i) +
      rows([['Kapazität',bytes(d.total)],['Belegt',bytes(d.total != null && d.free != null ? d.total-d.free : null)],['Frei',bytes(d.free)]])),'Keine Laufwerke verfügbar.'))
    case 'network': return group(list(s.network,n=>panel(esc(n.name),rows([['IP-Adresse',n.ip],['Empfangen',bytes(n.rx)],['Gesendet',bytes(n.tx)]]),
      state(n.state == null ? null : n.state==='UP','Aktiv',n.state)),'Keine Schnittstellen verfügbar.'))
    case 'backups': return group(panel('Datensicherung',backup(s.backup,s.time,true)) + panel('Verlauf',
      s.backup?.snapshots?.length ? rows(s.backup.snapshots.map(b=>[date(b.time),b.id])) : empty('Keine Sicherungen gefunden.')))
    case 'updates': return panel('Verfügbare Updates',empty('Die Prüfung installiert keine Pakete.') +
      list(s.updates,u=>`<p class="item">${esc(u)}</p>`,'Keine verfügbaren Updates gemeldet.'),action('check-updates'))
    case 'domains': return toolbar(btn('add',actions.add,'','primary')) + group(list(s.domains,d=>domain(d,true)))
    case 'caddy': return toolbar(logButton('caddy') + go('domains','Domains verwalten')) + group(list(s.domains,d=>domain(d,false)))
    case 'adguard': {
      const a=s.adguard
      return panel('AdGuard Home',(a ? rows([['Version',a.version],['DNS-Anfragen',num(a.queries)],['Blockiert',num(a.blocked)],
        ['Anteil blockiert',pct(a.percent)]]) : empty('Keine AdGuard-Daten verfügbar.')) +
        toolbar(logButton('adguardhome') + webLink(s.domains.find(d=>!d.custom && /adguard/i.test(d.name)))), state(a?.enabled,'Schutz aktiv','Schutz aus'))
    }
    case 'monitoring': return toolbar(logButton('uptime-kuma') + webLink(s.domains.find(d=>!d.custom && /kuma|uptime/i.test(d.name)))) +
      group(list(s.monitors,m=>panel(esc(m.name),rows([['Letzte Prüfung',date(m.time)],['Antwortzeit',num(m.ping,1,' ms')]]),state(m.ok))))
    case 'logs': return panel('Protokoll öffnen',toolbar(Object.entries(sources).map(([k,v])=>btn('logs',v,k)).join(''))) +
      panel('Ereignisse',s.events.length ? rows(s.events.map(e=>[date(e.time),e.text])) : empty('Keine Ereignisse vorhanden.'))
    case 'settings': return panel('Benutzerkonto',toolbar(btn('password','Passwort ändern') + btn('logout',icon('logout')+' Abmelden')))
  }
}

export function passwordForm() {
  return `<form method="post" id="password">
    <label>Aktuelles Passwort<input type="password" name="current" autocomplete="current-password" required></label>
    <label>Neues Passwort <small>8 bis 128 Zeichen</small><input type="password" name="password" autocomplete="new-password" minlength="8" maxlength="128" required></label>
    <label>Neues Passwort wiederholen<input type="password" name="repeat" autocomplete="new-password" required></label>
    <p role="alert" class="bad" hidden></p>
    <button class="primary">Passwort speichern</button>
  </form>`
}

const dns = 'Dabei kann die DNS-Auflösung im Heimnetz vorübergehend ausfallen.'
export function confirmation(key,value) {
  const hints = {
    add:'Der Eintrag wird in Caddy und im DNS angelegt. Eventuell musst du der lokalen Zertifizierungsstelle auf deinem Gerät vertrauen.',
    remove:'Die Route in Caddy und der DNS-Eintrag werden entfernt.',
    backup:'Die Datensicherung kann Dienste kurz unterbrechen. ' + dns,
    restart:'Der Dienst ist während des Neustarts nicht erreichbar. ' + (value === 'adguardhome' ? dns : ''),
    reboot:'Alle Dienste sind während des Neustarts nicht erreichbar. ' + dns,
    poweroff:'Alle Dienste einschließlich DNS fallen aus. Der Server muss vor Ort wieder eingeschaltet werden.',
    'check-updates':'Die Paketlisten werden aktualisiert. Es werden keine Updates installiert.',
  }
  return `<form method="post" id="confirm">
    ${value ? '<strong>'+esc(value)+'</strong>' : ''}
    <p>${hints[key]}</p>
    ${key==='add' ? `
      <label>Domain<input name="domain" required autocapitalize="none" spellcheck="false" placeholder="name.home.arpa" maxlength="73"></label>
      <label>Ziel<input name="target" required autocapitalize="none" spellcheck="false" placeholder="http://192.0.2.1:8080"></label>
      <small>HTTP oder HTTPS mit freigegebener IPv4-Adresse und Port 1–65535, ohne Pfad.</small>` : ''}
    <label>Aktuelles Passwort<input type="password" name="password" autocomplete="current-password" required></label>
    <p role="alert" class="bad" hidden></p>
    <div class="toolbar">${btn('close','Abbrechen')}<button class="${['remove','reboot','poweroff'].includes(key)?'danger':'primary'}">${actions[key]}</button></div>
  </form>`
}
