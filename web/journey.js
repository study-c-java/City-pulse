/* Shared departure controls and timetable results for both maps. */
window.TransitJourney = (() => {
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const duration=value=>value==null?'未知':value<60?`${Math.round(value)} 秒`:`${(value/60).toFixed(1).replace(/\.0$/,'')} 分钟`;
  function initialize(dateInput,timeInput,hint,info,cityId,kind){
    const isGTFS=kind==='gtfs';
    const available=!!(isGTFS&&info?.available);
    dateInput.disabled=timeInput.disabled=!available;
    if(!available){
      dateInput.value=timeInput.value='';dateInput.dataset.city='';
      hint.textContent=isGTFS?(info?.message||'请更新此城市或重新导入 GTFS，获取完整运行日历与班次。'):kind==='osm'?'该数据只有线路与站点，不含时刻表，无法计算可靠的乘车和候车时间。':'该数据没有完整发车时刻表，候车时间未知；查询仅估算已记录的站间耗时。';
      return;
    }
    if(dateInput.dataset.city!==cityId){
      const parts=new Intl.DateTimeFormat('en-CA',{timeZone:info.timezone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date());
      const values=Object.fromEntries(parts.map(p=>[p.type,p.value]));
      dateInput.value=`${values.year}-${values.month}-${values.day}`;timeInput.value=`${values.hour}:${values.minute}`;
      dateInput.dataset.city=cityId;
    }
    hint.textContent=`出发时间按 ${info.timezone} 当地时间；${info.service_start&&info.service_end?`时刻表日期范围 ${info.service_start} 至 ${info.service_end}；`:''}查询其后 24 小时内的行程，不含实时延误。`;
  }
  function departure(dateInput,timeInput){return dateInput.value&&timeInput.value?`${dateInput.value}T${timeInput.value}:00`:'';}
  function resultHTML(result,start,finish,displayName=value=>value){
    if(!result)return '等待选择起点与终点。';
    if(result.status==='loading')return '正在查询可用班次…';
    if(result.status!=='ok')return esc(result.message||'当前数据中无法直接到达。');
    const clock=value=>value?new Intl.DateTimeFormat('zh-CN',{timeZone:result.timezone||'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(value)):'';
    const legs=(result.legs||[]).map(leg=>`<li>
      <strong>${esc(displayName(leg.line_name))} · 开往 ${esc(displayName(leg.headsign))}</strong>
      <span>${esc(displayName(leg.from_name))} → ${esc(displayName(leg.to_name))}</span>
      <small>${esc(clock(leg.departure_at))} 发车 → ${esc(clock(leg.arrival_at))} 到站${leg.time_estimated?'（近似时刻）':''} · 候车 ${esc(duration(leg.wait_seconds))}${leg.wait_estimated?'（估算）':''} · 换乘准备 ${esc(duration(leg.transfer_seconds))}${leg.transfer_estimated?'（估算）':''}</small>
    </li>`).join('');
    return `<strong>${esc(start)} → ${esc(finish)}</strong>
      <span class="journey-duration">${result.estimated?'估算':'约'} ${esc(duration(result.seconds))}${result.wait_seconds==null?'（不含候车）':''}</span>
      <small>乘车 ${esc(duration(result.ride_seconds))} · 候车 ${esc(duration(result.wait_seconds))} · 换乘准备 ${esc(duration(result.transfer_seconds))} · ${result.transfers?`${result.transfers} 次换乘`:'无需换乘'}</small>
      ${result.arrival_at?`<small>出发 ${esc(clock(result.departure_at))} → 到达 ${esc(clock(result.arrival_at))} · ${esc(result.timezone)}</small>`:''}
      <small>${esc((result.lines||[]).map(displayName).join(' → '))} · ${esc(result.basis||'')}</small>
      ${legs?`<ol class="journey-legs">${legs}</ol>`:''}
      ${(result.notes||[]).map(note=>`<small class="journey-note">${esc(note)}</small>`).join('')}`;
  }
  return {initialize,departure,resultHTML};
})();
