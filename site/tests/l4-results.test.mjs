import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
const read = async p => JSON.parse(await readFile(new URL(p, import.meta.url), 'utf8'));
const data = await read('../data/l4_results.json');
const report = key => read('../../'+data.sources[key]);
test('L4 results use the valid plain sweep and corrected conditions exclusively', async () => {
  const plain=await report('plain'), corrected=await report('conditions');
  assert.match(data.sources.conditions,/2026-12-15_conditions_corrected/);
  assert.equal(data.status,'EXPERIMENTAL');
  for(const row of data.sweep.plain) assert.ok(Math.abs(row.mean_mn9_hz-plain.breaking_point_sweep.by_p.find(x=>x.p===row.p).mean_mn9_hz)<1e-6);
  assert.deepEqual(data.conditions.map(x=>x.condition),['cross_individual_upper_bound','transmitter_sign_flip','combined']);
  for(const row of data.conditions) {
    const orig=corrected.conditions[row.condition], d=orig.mn9_diffs_hz;
    const mean=d.reduce((a,b)=>a+b,0)/d.length;
    const sd=Math.sqrt(d.reduce((a,b)=>a+(b-mean)**2,0)/(d.length-1));
    assert.ok(Math.abs(row.mean_change_hz-mean)<1e-6);
    assert.ok(Math.abs(row.sd_change_hz-sd)<1e-6);
    assert.equal(row.verdict,orig.verdict.verdict);
  }
});
test('replication data and rescaled sweep match archived sources',async()=>{
  const rep=await report('replication'), resc=await report('rescaled');
  assert.deepEqual(data.nt_scan.replication.map(n=>n.cell_type),['DNge031','CB0051']);
  for(const n of data.nt_scan.replication) {
    const orig=rep.nt_scan.neurons.find(x=>x.neuron_id===n.neuron_id);
    assert.equal(n.top_nt,orig.top_nt); assert.equal(n.known_nt,orig.known_nt);
    assert.ok(Math.abs(n.top_nt_conf-orig.top_nt_conf)<1e-6);
    assert.equal(n.seeds,orig.mn9_diffs_hz.length);
    assert.ok(Math.abs(n.percent_change-100*orig.mn9_diff_hz/orig.mn9_baseline_hz)<1e-6);
  }
  for(const r of data.sweep.rescaled) assert.ok(Math.abs(r.mean_mn9_hz-resc.rescaled_thinning_sweep.by_p.find(x=>x.p===r.p).mean_mn9_hz)<1e-6);
});
