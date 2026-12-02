let format="mp4", connected=false;
const $=id=>document.getElementById(id);
const server=()=>$("server").value.trim().replace(/\/+$/,"");
const key=()=>$("key").value.trim();
async function api(path,opts={}) {
  const r=await fetch(server()+path,{...opts,headers:{"Content-Type":"application/json","X-API-Key":key(),...(opts.headers||{})}});
  const data=await r.json().catch(()=>({detail:"Respons server tidak valid"}));
  if(!r.ok) throw new Error(data.detail||"Permintaan gagal");
  return data;
}
document.querySelectorAll(".formatBtn").forEach(b=>b.onclick=()=>{format=b.dataset.format;document.querySelectorAll(".formatBtn").forEach(x=>x.classList.toggle("selected",x===b));});
$("connect").onclick=async()=>{try{await api("/api/health");connected=true;$("connection").textContent="Server terhubung";$("serverDot").classList.add("ok");$("notice").textContent="Koneksi berhasil.";refreshJobs();}catch(e){connected=false;$("connection").textContent=e.message;$("serverDot").classList.remove("ok");}};
$("start").onclick=async()=>{try{const urls=$("urls").value.split(/\s+/).filter(Boolean);if(!urls.length)throw Error("Masukkan minimal satu link.");if(urls.length>100)throw Error("Maksimal 100 link per batch.");const r=await api("/api/jobs",{method:"POST",body:JSON.stringify({urls,format})});$("notice").textContent=`${r.created} download ditambahkan ke antrean.`;$("urls").value="";refreshJobs();}catch(e){$("notice").textContent=e.message;}};
async function refreshJobs(){try{const r=await api("/api/jobs");const box=$("jobs");if(!r.jobs.length){box.innerHTML='<div class="empty">Belum ada aktivitas download.</div>';return;}box.innerHTML=r.jobs.map(j=>{const pct=Math.max(0,Math.min(100,Number(j.percent)||0));const title=esc(j.title||j.url);return `<article class="job"><div class="row"><span class="pill">${esc(j.format.toUpperCase())}</span><span class="hint">${esc(j.status)}</span></div><div class="jobtitle">${title}</div><div class="track"><div class="bar" style="width:${pct}%"></div></div><div class="meta"><span>${pct.toFixed(1)}% · ${esc(j.speed||"—")}</span><span>ETA ${esc(j.eta||"—")}</span></div><div class="meta"><span>${esc(j.downloaded||"—")} / ${esc(j.total||"—")}</span><span>${esc(j.error||"")}</span></div><div class="actions">${["queued","processing","cancel_requested"].includes(j.status)?`<button onclick="cancelJob('${j.id}')">Batalkan</button>`:""}${j.status==="failed"?`<button onclick="retryJob('${j.id}')">Coba lagi</button>`:""}${j.file_path?`<button onclick="copyPath('${esc(j.file_path)}')">Salin lokasi file</button>`:""}</div></article>`}).join("");}catch(e){$("jobs").innerHTML=`<div class="empty">${esc(e.message)}</div>`;}}
window.cancelJob=async id=>{try{await api(`/api/jobs/${id}/cancel`,{method:"POST"});refreshJobs()}catch(e){alert(e.message)}};
window.retryJob=async id=>{try{await api(`/api/jobs/${id}/retry`,{method:"POST"});refreshJobs()}catch(e){alert(e.message)}};
window.copyPath=async p=>{try{await navigator.clipboard.writeText(p);alert("Lokasi file disalin")}catch(e){alert(p)}};
function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
$("refresh").onclick=refreshJobs;
setInterval(()=>{if(connected)refreshJobs()},1800);
