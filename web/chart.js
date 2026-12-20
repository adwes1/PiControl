const ranges = [[1, 'Letzte Stunde'], [6, 'Letzte 6 Stunden'], [24, 'Letzte 24 Stunden']]
const series = ['ram', 'cpu']
const clamp = value => Math.max(0, Math.min(100, value))
const clock = time => new Date(time * 1000).toLocaleTimeString('de-DE', {hour:'2-digit', minute:'2-digit'})
const percent = value => Number.isFinite(value) ? Math.round(value) + ' %' : '–'

export function chart(status, hours) {
  const end = status.time
  const duration = hours * 3600
  const start = end - duration
  const samples = status.history.filter(p => Number.isFinite(p.time) && p.time >= start && p.time <= end)
  const max = samples.reduce((m,p) => Math.max(m, ...series.map(k => Number.isFinite(p[k]) ? clamp(p[k]) : 0)), 60)
  const scale = Math.ceil(max / 20) * 20
  const x = t => Math.max(0, Math.min(100, (t-start) * 100 / duration))
  const y = v => 100 - clamp(v) * 100 / scale
  // Break the line on missing values or long interruptions, including server reboots.
  const intervals = samples.slice(1).map((p,i) => p.time - samples[i].time).sort((a,b) => a-b)
  const gap = intervals.length < 3 ? 90 : Math.max(90, 3 * intervals[Math.floor(intervals.length/2)])
  function trace(key) {
    const groups = []
    let last = -Infinity
    for (const p of samples) {
      if (!Number.isFinite(p[key])) { last = -Infinity; continue }
      if (p.time - last > gap) groups.push([])
      groups.at(-1).push([x(p.time).toFixed(3), y(p[key]).toFixed(2)])
      last = p.time
    }
    const dots = [], lines = [], areas = []
    for (const g of groups) {
      if (g.length === 1) {
        dots.push(`<i class="sample" style="left:${g[0][0]}%;top:${g[0][1]}%"></i>`)
        continue
      }
      const line = 'M' + g.join('L')
      lines.push(line)
      areas.push(line + 'V100H' + g[0][0] + 'Z')
    }
    return `<div class="trace ${key}">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <defs><linearGradient id="${key}" x1="0" x2="0" y1="0" y2="100%">
          <stop stop-color="currentColor" stop-opacity=".32"/><stop offset="1" stop-color="currentColor" stop-opacity=".04"/>
        </linearGradient></defs>
        <path d="${areas.join('')}" fill="url(#${key})"/>
        <path d="${lines.join('')}" vector-effect="non-scaling-stroke" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>
      </svg>${dots.join('')}</div>`
  }

  return `<section class="panel chart">
    <div class="row"><h2>Systemauslastung</h2>
      <select aria-label="Zeitraum" id="range">${ranges.map(([h,label]) =>
        `<option value="${h}" ${hours === h ? 'selected' : ''}>${label}</option>`).join('')}</select>
    </div>
    <div class="legend">${series.slice().reverse().map(k =>
      `<span><i class="dot ${k}"></i>${k.toUpperCase()} &nbsp;${percent(status[k])}</span>`).join('')}</div>
    <div class="plot">
      ${Array.from({length:scale/20 + 1}, (_,i) =>
        `<div class="gridline" style="bottom:${i*2000/scale}%"><span>${20*i} %</span></div>`).join('')}
      <div class="ticks">${Array.from({length:5}, (_,i) => `<span>${clock(start + i*duration/4)}</span>`).join('')}</div>
      ${series.map(trace).join('')}
      ${samples.length === 1 ? '<small class="collecting">Verlauf wird aufgebaut …</small>' : ''}
      ${samples.length ? `<input type="range" id="sample" min="0" max="${duration}" value="${duration}" aria-label="Messzeitpunkt"><output hidden></output>` : '<span class="muted">Noch keine Messwerte</span>'}
    </div>
  </section>`
}

export function inspect(input, status) {
  const time = status.time - Number(input.max) + Number(input.value)
  const nearest = status.history.filter(p => p.time >= status.time - Number(input.max) && p.time <= status.time)
    .reduce((a,b) => Math.abs(a.time-time) < Math.abs(b.time-time) ? a : b)
  const temperature = Number.isFinite(nearest.temp) ? ' · ' + nearest.temp.toLocaleString('de-DE') + ' °C' : ''
  const label = `${clock(nearest.time)} · CPU ${percent(nearest.cpu)} · RAM ${percent(nearest.ram)}${temperature}`
  input.setAttribute('aria-valuetext', label)
  const output = input.nextElementSibling
  output.hidden = false
  output.textContent = label
  const x = 100 * (1 - (status.time - nearest.time) / Number(input.max))
  output.style.left = x + '%'
  output.style.transform = `translateX(-${x}%)`
}
