const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert");
const D=JSON.parse(fs.readFileSync("artifacts/evidence/review.json","utf8"));
const script=fs.readFileSync("dashboard/replay.html","utf8").split("<script>")[1].split("</script>")[0];
for(const c of D.cases){
 const fields={}, rows=D.traces[c.case_id];
 let callback;
 const ctx={document:{getElementById:id=>fields[id]??={style:{},setAttribute(k,v){this[k]=v}}},
   setInterval:f=>{callback=f;return 1},clearInterval:()=>{callback=null}};
 vm.runInNewContext(script.replace("__TRACE__",JSON.stringify({...c,rows})),ctx);
 assert.equal(fields.clock.textContent,'0.0 s');
 assert.equal(fields.gap.textContent,c.gap_m.toFixed(2)+' m');
 assert.equal(fields.state.textContent,({both:"Both flagged",neither:"Neither flagged"})[c.screen]||c.screen);
 fields.seek.oninput({target:{value:0}});
 fields.play.onclick();
 for(let i=1;i<rows.length;i++)callback();
 assert.equal(callback,null);
 assert.equal(fields.clock.textContent,(c.future_ticks/10).toFixed(1)+' s');
 fields.zero.onclick();
 assert.equal(fields.clock.textContent,'0.0 s');
}
console.log('Replay checks passed for',D.cases.length,'events');
