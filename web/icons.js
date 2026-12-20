// All icons use the same 24 × 24 grid and inherit their button's color.
const paths = {
  overview: 'M3 10 12 2l9 8v10q0 2-2 2h-4v-9H9v9H5q-2 0-2-2Z',
  system: 'M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2ZM12 17v4m-5 0h10',
  docker: 'M2 12h14q3 0 3-4 2 1 2 3l2 1-3 1q-3 8-11 7-6-1-7-8ZM4 12V9h12v3M7 9V6h6v6M10 12V3h3v3',
  storage: 'M3 6a9 4 0 1 0 18 0A9 4 0 1 0 3 6Zm0 0v12a9 4 0 0 0 18 0V6M3 12a9 4 0 0 0 18 0',
  network: 'M9 5a3 3 0 1 0 6 0 3 3 0 1 0-6 0ZM2 19a3 3 0 1 0 6 0 3 3 0 1 0-6 0Zm14 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0ZM12 8v4M5 16v-2q0-2 2-2h10q2 0 2 2v2',
  backups: 'm1 7 11-5 11 5-11 5ZM2 12l10 5 10-5M2 17l10 5 10-5',
  refresh: 'M21 3v6h-6M3 21v-6h6M3 10a9 9 0 0 1 17.5-1M21 14a9 9 0 0 1-17.5 1',
  domains: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0Zm0 0h20M12 2q-9 10 0 20 9-10 0-20Z',
  adguard: 'M12 2 3 6v4q0 7 9 12 9-5 9-12V6ZM8.5 11.5l2.5 2.7 4.5-5',
  caddy: 'M4 3h16q2 0 2 2v3q0 2-2 2H4q-2 0-2-2V5q0-2 2-2Zm0 11h16q2 0 2 2v3q0 2-2 2H4q-2 0-2-2v-3q0-2 2-2ZM6 6.5h.1M6 17.5h.1',
  monitoring: 'M1 12h5l4-10 5 20 3-10h5',
  logs: 'M5 2h14q1 0 1 1v18q0 1-1 1H5q-1 0-1-1V3q0-1 1-1ZM8 8h8m-8 4h8m-8 4h5',
  settings: 'M9.8 2h4.4l.7 2.8 2.1 1.3 2.8-.8 2.2 3.8-2.1 2v2l2.1 2-2.2 3.8-2.8-.8-2.1 1.2-.7 2.7H9.8l-.7-2.7L7 18.1l-2.8.8L2 15.1l2.1-2v-2L2 9.1l2.2-3.8 2.8.8 2.1-1.3ZM8.5 12a3.5 3.5 0 1 0 7 0 3.5 3.5 0 1 0-7 0Z',
  power: 'M12 2v9M6 5a9 9 0 1 0 12 0',
  bell: 'M10 20q2 4 4 0M12 1v2M2 18q3-3 3-6V10a7 7 0 0 1 14 0v2q0 3 3 6Z',
  arrow: 'M3 12h17m-8-8 8 8-8 8', external: 'M5 19 19 5M7 5h12v12',
  down: 'm5 9 7 7 7-7', check: 'm5 12 5 5 9-10',
  ok: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0Zm5 0 3.5 3.5L17 9',
  more: 'M4 12h.1M12 12h.1M20 12h.1', menu: 'M2 5h20M2 12h20M2 19h20',
  close: 'M5 5l14 14M5 19 19 5', warning: 'M12 3 1 21h22ZM12 10v4m0 3v.2',
  logout: 'M10 3H3v18h7M8 12h14m-5-5 5 5-5 5',
}

export function icon(name) {
  return `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="${name === 'more' ? 4 : 1.7}" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
}
