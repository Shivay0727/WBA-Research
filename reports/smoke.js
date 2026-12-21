// Append to a local test copy only. Uses the same controls as a viewer.
function ensure(condition) { if (!condition) throw Error("Dashboard check failed"); }
function select(id, value) {
    el(id).value = value;
    el(id).dispatchEvent(new Event("change"));
}
ensure(rows.length === D.cases.length && el("detail").querySelectorAll("svg").length === 2);
el("next").click();
ensure(el("pick").selectedIndex === 1);
el("prev").click();
ensure(el("pick").selectedIndex === 0);
for (const screen of ["ML only", "TTC only", "both", "neither"]) {
    select("screen", screen);
    ensure(rows.length === D.cases.filter(c => c.screen === screen).length);
}
select("screen","TTC only");
select("coverage","Incomplete");
ensure(rows.length === 0 && el("detail").textContent.includes("No matching"));
select("coverage","All");
select("screen","All");
for (const mu of ["0.25","0.55","0.85","all"]) {
    select("mu",mu);
    ensure(el("comparison").querySelectorAll("tbody tr").length === 3);
}
select("site","us-101");
select("period","later");
ensure(rows.length > 0 && rows.every(c=>c.site==="us-101" && c.period==="later"));
document.body.dataset.smoke = "passed";
