const $ = id => document.getElementById(id);
const fmt = (x, digits = 1) => Number.isFinite(x) ? x.toFixed(digits) : '—';
const signed = (x, digits = 1) => Number.isFinite(x) ? (x >= 0 ? '+' : '') + fmt(x, digits) : '—';
const pct = p => fmt(p * 100, 0) + '%';
const change = r => signed(r.mean_change_hz) + ' ± ' + fmt(r.sd_change_hz);
const ns = 'http://www.w3.org/2000/svg';
function svg(tag, attrs, value) {
  const node = document.createElementNS(ns, tag);
  for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
  if (value !== undefined) node.textContent = value;
  return node;
}
function table(target, heads, rows) {
  const t = document.createElement('table');
  t.setAttribute('role', 'table');
  const thead = t.createTHead(), h = thead.insertRow();
  thead.setAttribute('role', 'rowgroup'); h.setAttribute('role', 'row');
  heads.forEach(label => {
    const th = document.createElement('th'); th.scope = 'col'; th.textContent = label;
    th.setAttribute('role', 'columnheader'); h.append(th);
  });
  const body = t.createTBody(); body.setAttribute('role', 'rowgroup');
  rows.forEach(values => {
    const tr = body.insertRow(); tr.setAttribute('role', 'row');
    values.forEach((value, i) => {
      const td = tr.insertCell(); td.textContent = value; td.dataset.label = heads[i]; td.setAttribute('role', 'cell');
    });
  });
  $(target).replaceChildren(t);
}
function chart(sweep) {
  const root = $('loss-chart');
  const width = root.clientWidth < 520 ? 360 : 720;
  const height = width === 360 ? 265 : 320;
  const left = 43, right = width - 25, top = 20, bottom = height - 48;
  const points = [...sweep.plain, ...sweep.rescaled];
  const minP = Math.min(...points.map(r => r.p)), maxP = Math.max(...points.map(r => r.p));
  const maxY = Math.ceil(Math.max(...points.map(r => r.mean_mn9_hz)) / 20) * 20 || 20;
  const x = p => left + (p - minP) / (maxP - minP || 1) * (right - left);
  const y = hz => bottom - hz / maxY * (bottom - top);
  root.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  root.replaceChildren(svg('title', {id:'chart-title'}, 'MN9 versus percentage of synapses kept'),
    svg('desc', {id:'chart-desc'}, 'Plain and rescaled thinning sweeps. The rescaled series has no measured full-connectivity point. Exact values are in the chart data table.'));
  for (let i=0; i<=4; i++) {
    const v = maxY*i/4;
    root.append(svg('line',{x1:left,y1:y(v),x2:right,y2:y(v),stroke:'var(--plot-grid)'}),
      svg('text',{x:left-7,y:y(v)+4,'text-anchor':'end'},fmt(v,0)));
  }
  // Keep the endpoints; thin only labels, never measured points.
  const ticks = [...new Set(points.map(r=>r.p))].sort((a,b)=>a-b);
  const visibleTicks = [ticks[0]];
  for (const p of ticks.slice(1,-1)) {
    if (x(p)-x(visibleTicks.at(-1)) >= 40 && x(maxP)-x(p) >= 40) visibleTicks.push(p);
  }
  if (ticks.length > 1) visibleTicks.push(maxP);
  for (const p of visibleTicks) {
    root.append(svg('text',{x:x(p),y:bottom+17,'text-anchor':'middle',class:'loss-x-tick'},pct(p)));
  }
  root.append(svg('text',{x:left,y:14},'MN9 (Hz)'),
    svg('text',{x:(left+right)/2,y:height-9,'text-anchor':'middle'},'Synapses kept'));
  for (const [key,color,dash] of [['plain','var(--accent)',''],['rescaled','var(--warm)','6 4']]) {
    const series=sweep[key];
    root.append(svg('polyline',{points:series.map(r=>x(r.p)+','+y(r.mean_mn9_hz)).join(' '),fill:'none',stroke:color,'stroke-width':3,'stroke-dasharray':dash,'stroke-linejoin':'round'}));
    for (const r of series) {
      const point=svg('circle',{cx:x(r.p),cy:y(r.mean_mn9_hz),r:3.5,fill:color});
      point.append(svg('title',{},key+' · '+pct(r.p)+' kept · '+fmt(r.mean_mn9_hz)+' Hz'));
      root.append(point);
    }
  }
}
async function render() {
  const response = await fetch('data/l4_results.json');
  if (!response.ok) throw Error('Results data unavailable');
  const data = await response.json();
  if (data.status !== 'EXPERIMENTAL') throw Error('Unexpected results status');
  const {sweep, conditions, nt_scan:{replication}} = data;
  const loss = 1-Math.min(...sweep.rescaled.map(r=>r.p));
  $('loss-caption').textContent = 'Missing synapses lower total input; with weights rescaled the prediction holds even at '+pct(loss)+' loss.';
  $('conditions-caption').textContent = 'Realistic transmitter-label errors usually weaken the sugar response, with large run-to-run spread.';
  const dn = replication.find(r=>r.cell_type==='DNge031');
  $('replication-caption').textContent = 'Flipping one uncertain label ('+dn.cell_type+', confidence '+fmt(dn.top_nt_conf,2)+') changes MN9 by about half in every seed.';
  const ps = [...new Set([...sweep.plain,...sweep.rescaled].map(r=>r.p))].sort((a,b)=>b-a);
  table('sweep-table',['Synapses kept','Plain MN9 (Hz)','Rescaled MN9 (Hz)'],ps.map(p=>[pct(p),fmt(sweep.plain.find(r=>r.p===p)?.mean_mn9_hz),fmt(sweep.rescaled.find(r=>r.p===p)?.mean_mn9_hz)]));
  table('condition-table',['Condition','Mean ± SD (Hz)','Verdict'],conditions.map(r=>[r.condition,change(r),r.verdict]));
  table('replication-table',['Cell type','Mean ± SD (Hz)','Change (%)','Seeds','Predicted NT (confidence)','Known NT'],replication.map(r=>[r.cell_type,change(r),signed(r.percent_change,0)+'%',String(r.seeds),r.top_nt+' ('+fmt(r.top_nt_conf,2)+')',r.known_nt || 'Not recorded']));
  $('l4-content').hidden=false;
  $('l4-loading').hidden=true;
  chart(sweep);
  new ResizeObserver(()=>chart(sweep)).observe($('loss-chart').parentElement);
}
const menu=document.querySelector('.menu');
menu.addEventListener('click',()=>menu.setAttribute('aria-expanded',String($('primary-nav').classList.toggle('open'))));
render().catch(error=>{ $('l4-loading').textContent='Results unavailable. '+error.message; });
