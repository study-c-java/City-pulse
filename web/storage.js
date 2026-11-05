(() => {
  const $=id=>document.getElementById(id),dialog=$('storage-dialog');
  if(!dialog)return;
  let version=0,busy=false;
  const bytes=n=>n>=1024**3?`${(n/1024**3).toFixed(2)} GB`:`${(n/1024**2).toFixed(1)} MB`;
  const options=()=>({downloads:$('storage-downloads').checked,diagnostics:$('storage-diagnostics').checked,unused_maps:$('storage-unused-maps').checked});
  async function request(url,init){const response=await fetch(url,init),value=await response.json();if(!response.ok)throw new Error(value.error||'操作失败');return value;}
  function toggle(value){busy=value;for(const id of ['storage-scan','storage-downloads','storage-diagnostics','storage-unused-maps'])$(id).disabled=value;}
  async function scan(){
    if(busy)return;const current=++version;toggle(true);$('storage-clean').disabled=true;$('storage-summary').textContent='正在核对文件引用…';
    try{const params=new URLSearchParams(Object.entries(options()).map(([k,v])=>[k,v?'1':'0']));
      const result=await request(`/api/storage?${params}`);if(current!==version)return;
      $('storage-summary').textContent=`项目当前占用：${bytes(result.total_bytes)}\n可删除文件：${result.candidates.length} 个，共 ${bytes(result.candidate_bytes)}\n`+Object.entries(result.by_kind).map(([k,v])=>`${k}：${bytes(v)}`).join('\n')+`\n质量明细当前占用：${bytes(result.quality_detail_bytes)}（仅精简尚未处理的报告）`;
      $('storage-clean').disabled=false;
    }catch(error){$('storage-summary').textContent=error.message;}finally{toggle(false);}
  }
  document.querySelectorAll('[data-storage-open]').forEach(button=>button.addEventListener('click',()=>{dialog.showModal();scan();}));
  $('storage-close').addEventListener('click',()=>{if(!busy)dialog.close();});
  dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
  $('storage-scan').addEventListener('click',scan);
  for(const id of ['storage-downloads','storage-diagnostics','storage-unused-maps'])$(id).addEventListener('change',scan);
  $('storage-clean').addEventListener('click',async()=>{
    if(busy)return;toggle(true);$('storage-clean').disabled=true;$('storage-summary').textContent='正在清理，请稍候…';
    try{const result=await request('/api/storage/cleanup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(options())});
      $('storage-summary').textContent=`清理完成，释放 ${bytes(result.freed_bytes)}。删除 ${result.removed_count} 个文件，精简 ${result.compacted_reports} 份质量明细。\n${result.protected}`+(result.errors.length?`\n${result.errors.length} 个文件暂未处理，请稍后重试。`:'');
    }catch(error){$('storage-summary').textContent=error.message;}finally{toggle(false);}
  });
})();
