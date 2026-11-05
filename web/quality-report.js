/* One import report viewer, shared by health and source pages. */
window.ImportQuality = (() => {
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const actions={discarded:'已丢弃',retained:'保留并提示',ignored:'未使用',unavailable:'功能不可用',import_failed:'导入失败'};
  const number=value=>Number(value||0).toLocaleString('zh-CN');
  async function get(url){const response=await fetch(url,{cache:'no-store'});const value=await response.json();if(!response.ok)throw new Error(value.error||'报告读取失败');return value;}
  function create(root){
    let report=null,requestVersion=0,issueVersion=0,route='',table='',severity='',code='',offset=0,total=0;
    const find=name=>root.querySelector(`[data-qa="${name}"]`);
    function empty(message){root.innerHTML=`<p class="eyebrow">IMPORT QUALITY</p><h3>可解释的导入质量报告</h3><p class="quality-report-note">${esc(message)}</p>`;}
    empty('导入或更新城市后生成报告，点击异常原因可查看具体记录。');
    function render(){
      const scopedNotices=report.notices.filter(item=>(!route||item.route_id===route)&&(!table||item.table===table));
      const groups=scopedNotices.filter(item=>!severity||item.severity===severity);
      const scopedTables=route?(report.scopes[route]?.tables||{}):report.tables;
      const tables=table?(scopedTables[table]?{[table]:scopedTables[table]}:{}):scopedTables;
      const counts=Object.values(tables).reduce((all,item)=>{for(const key of ['raw','valid','discarded','ignored','unprocessed'])all[key]+=(item[key]||0);return all;},{raw:0,valid:0,discarded:0,ignored:0,unprocessed:0});
      const warnings=scopedNotices.filter(item=>item.severity==='WARNING').reduce((n,item)=>n+item.count,0);
      const errors=scopedNotices.filter(item=>item.severity==='ERROR').reduce((n,item)=>n+item.count,0);
      root.innerHTML=`<div class="quality-report-heading"><div><p class="eyebrow">IMPORT QUALITY / ${esc(report.source.kind)}</p><h3>${esc(report.region.city||'地区')} · 可解释的导入质量报告</h3><p class="quality-report-note">${esc(report.source.name||'数据源')} · ${esc(new Date(report.completed_at).toLocaleString())} · ${report.status==='failed'?'导入失败（原有城市网络继续保留）':'导入完成'}</p></div><button class="button outline" data-qa="download" type="button">下载报告摘要</button></div>
        ${report.error?`<p class="quality-report-error">${esc(report.error)}</p>`:''}
        <div class="quality-report-stats">${[['原始记录',counts.raw],['有效记录',counts.valid],['丢弃记录',counts.discarded],['未使用记录',counts.ignored],['未完成记录',counts.unprocessed],['错误事件',errors],['警告事件',warnings]].map(([label,value])=>`<div><span>${label}</span><strong>${number(value)}</strong></div>`).join('')}</div>
        <p class="quality-report-note">${esc(report.definition)}</p>${report.detail_policy?`<p class="quality-report-note">${esc(report.detail_policy.note)}</p>`:''}
        <div class="quality-report-filters"><label>线路范围<select class="input" data-qa="route"><option value="">全数据集（含无法归属线路的记录）</option>${Object.entries(report.scopes).map(([key,item])=>`<option value="${esc(key)}">${esc(item.name)}</option>`).join('')}</select></label><label>文件 / 对象<select class="input" data-qa="table"><option value="">全部</option>${Object.keys(report.tables).map(key=>`<option value="${esc(key)}">${esc(key)}</option>`).join('')}</select></label><label>级别<select class="input" data-qa="severity"><option value="">全部</option><option value="ERROR">错误</option><option value="WARNING">警告</option><option value="INFO">处理说明</option></select></label></div>
        <div class="quality-report-table-wrap"><table class="quality-report-table"><thead><tr><th>文件 / 对象</th><th>原始</th><th>有效</th><th>丢弃</th><th>未使用</th><th>未完成</th></tr></thead><tbody>${Object.entries(tables).map(([name,stats])=>`<tr><td>${esc(name)}</td>${['raw','valid','discarded','ignored','unprocessed'].map(key=>`<td>${number(stats[key])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
        <h4>处理原因 <small>点击查看记录；一个记录可有多个警告，主丢弃原因只计一次</small></h4>
        <div class="quality-reason-list">${groups.length?groups.map((item,index)=>`<button type="button" data-reason="${index}" class="quality-reason ${item.code===code?'is-selected':''}"><span class="quality-severity">${esc(item.severity)} / ${esc(actions[item.action]||item.action)}</span><span>${esc(item.message)} <small>${esc(item.table||'数据集')} · ${esc(item.code)}</small></span><strong>${number(item.count)}</strong></button>`).join(''):'<p class="quality-report-note">此范围未记录处理异常或警告。原始检查范围见上表。</p>'}</div>
        <div class="quality-issues-heading"><strong data-qa="issues-title">异常明细</strong><button type="button" class="text-button" data-qa="all-issues">查看当前范围全部事件</button></div><div class="quality-issue-list" data-qa="issues"></div>
        <div class="quality-pager"><button class="button outline" type="button" data-qa="prev">上一页</button><span data-qa="page"></span><button class="button outline" type="button" data-qa="next">下一页</button></div>
        <details class="quality-inventory"><summary>检查范围与未读取文件</summary><ul>${report.inventory.map(item=>`<li>${esc(item.name)} · ${item.read?'已读取':'未读取（不计入原始记录数量）'}</li>`).join('')}</ul><p>本项目导入规则不等同于完整 GTFS 标准校验。</p></details>
        ${report.source.kind==='gtfs'?`<details class="quality-standard"><summary>GTFS 标准校验报告</summary><p><a href="https://gtfs-validator.mobilitydata.org/" target="_blank" rel="noopener">打开 Canonical GTFS Schedule Validator</a>，使用本次数据包进行校验后，导入其 JSON 报告。标准异常单独统计，不加入本项目的丢弃数量。</p><p class="quality-report-note">数据包 SHA-256：<code>${esc(report.feed_sha256)}</code></p><label>校验结果 JSON<input data-qa="standard-file" type="file" accept=".json,application/json"></label><label class="quality-confirm"><input data-qa="standard-confirm" type="checkbox">我确认此校验结果对应上述 SHA-256 的 GTFS 数据包</label><button type="button" class="button outline" data-qa="standard-import">导入标准校验报告</button><p data-qa="standard-status" class="quality-report-note"></p><div data-qa="standard-results"></div></details>`:''}`;
      for(const [name,value] of [['route',route],['table',table],['severity',severity]]){
        find(name).value=value;
        find(name).addEventListener('change',event=>{if(name==='route')route=event.target.value;else if(name==='table')table=event.target.value;else severity=event.target.value;code='';offset=0;render();});
      }
      root.querySelectorAll('[data-reason]').forEach(button=>button.addEventListener('click',()=>{const item=groups[Number(button.dataset.reason)];code=item.code;table=item.table;severity=item.severity;route=item.route_id;offset=0;render();}));
      find('all-issues').addEventListener('click',()=>{code='';offset=0;render();});
      find('prev').addEventListener('click',()=>{offset=Math.max(0,offset-50);loadIssues();});
      find('next').addEventListener('click',()=>{offset+=50;loadIssues();});
      find('download').addEventListener('click',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=`quality-${report.id}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
      if(find('standard-import')){
        find('standard-import').addEventListener('click',importStandard);
        showStandard();
      }
      loadIssues();
    }
    async function loadIssues(){
      const version=++issueVersion,id=report.id;
      find('issues').textContent='正在读取明细…';find('prev').disabled=find('next').disabled=true;
      const params=new URLSearchParams({report_id:id,route_id:route,table,severity,code,offset:String(offset),limit:'50'});
      try{
        const result=await get(`/api/quality/issues?${params}`);
        if(version!==issueVersion||report.id!==id)return;
        total=result.total;
        find('issues-title').textContent=(code?`异常明细 · ${code}`:'异常明细')+(result.sampled?'（保留示例）':'');
        find('issues').innerHTML=result.items.length?result.items.map(item=>`<article class="quality-issue"><div><strong>${esc(item.message)}</strong><span>${esc(item.severity)} · ${esc(actions[item.action]||item.action)}</span></div><p>${esc(item.table||'数据集')} ${item.row_number!=null?`· ${report.source.kind==='gtfs'?'CSV 行号':'记录序号'} ${number(item.row_number)}`:''} ${item.record_id?`· ID ${esc(item.record_id)}`:''} ${item.route_id?`· 线路 ${esc(report.scopes[item.route_id]?.name||item.route_id)}`:''}</p><details><summary>查看原始字段与关联信息</summary><pre>${esc(JSON.stringify(item.evidence,null,2))}</pre></details></article>`).join(''):'<p class="quality-report-note">当前范围没有事件记录。</p>';
        find('page').textContent=total?`${number(offset+1)}–${number(Math.min(offset+50,total))} / ${number(total)} 条${result.sampled?`示例；完整事件 ${number(result.observed_total)} 条`:''}`:'0 条';
        find('prev').disabled=offset===0;find('next').disabled=offset+50>=total;
      }catch(error){if(version===issueVersion)find('issues').textContent=`读取失败：${error.message}`;}
    }
    function showStandard(){
      const external=report.external_validation;
      if(!external){find('standard-results').textContent='尚未附加标准校验结果；本项目不会自动上传数据或运行该校验器。';return;}
      find('standard-results').innerHTML=`<p class="quality-report-note">${esc(external.binding)}</p>${external.notices.map(item=>`<details class="quality-external-notice"><summary>${esc(item.severity)} · ${esc(item.code)} · ${number(item.count)} 条</summary><p class="quality-report-note">外部校验器提供 ${item.samples.length} 条示例；此数量不代表全部异常记录。</p><pre>${esc(JSON.stringify(item.samples,null,2))}</pre></details>`).join('')||'<p>报告未列出 notice；这不等同于本项目独立验证通过。</p>'}`;
    }
    async function importStandard(){
      const file=find('standard-file').files[0],status=find('standard-status'),button=find('standard-import');
      if(!file||!find('standard-confirm').checked){status.textContent='请选择 JSON 文件并确认它对应本次数据包。';return;}
      if(file.size>2500000){status.textContent='报告超过 2.5 MB，请提供校验器的 JSON 摘要报告。';return;}
      const id=report.id;button.disabled=true;
      try{
        const payload=JSON.parse(await file.text());
        const response=await fetch('/api/quality/canonical',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({report_id:id,feed_sha256:report.feed_sha256,report:payload})});
        const value=await response.json();if(!response.ok)throw new Error(value.error||'标准报告导入失败');
        if(report?.id!==id)return;report=value.report;showStandard();status.textContent='已附加报告；来源和数据包关联由用户确认。';
      }catch(error){if(report?.id===id)status.textContent=`导入失败：${error.message}`;}
      finally{if(report?.id===id)button.disabled=false;}
    }
    async function load(options={}){
      const version=++requestVersion;
      if(!options.report_id&&!options.city_id){report=null;issueVersion++;empty('导入或更新城市后生成报告，点击异常原因可查看具体记录。');return;}
      try{
        const result=await get(`/api/quality/report?${new URLSearchParams(options)}`);
        if(version!==requestVersion)return;
        if(!result.report){report=null;issueVersion++;empty(result.message);return;}
        if(report?.id===result.report.id&&report.external_validation?.attached_at===result.report.external_validation?.attached_at)return;
        if(report?.id!==result.report.id){route=table=severity=code='';offset=0;}
        report=result.report;render();
      }catch(error){if(version===requestVersion){report=null;issueVersion++;empty(`报告读取失败：${error.message}`);}}
    }
    return {load};
  }
  return {create};
})();
