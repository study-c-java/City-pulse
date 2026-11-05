const $ = (id) => document.getElementById(id);
const QUALITY_NAMES = { stale: '过期', duplicate: '重复', out_of_order: '乱序', missing_fields: '缺字段', unmatched: '无法匹配', source_error: '采集失败' };
const STATION_HIT_DIAMETER_PX = 9;
const TRANSFER_WALK_SECONDS = 240;
let cityAction = null;
let homeCityMessageTimer = null;
let journeyRequestVersion = 0;
let healthRequestVersion = 0;
const importQualityViewer=ImportQuality.create($('import-quality-report'));
const pinnedImportReport=new URLSearchParams(location.search).get('report_id');
const boundedMarkerRadius = (baseRadius, zoomRatio, minRadius = 2.5, maxRadius = 7) => Math.max(minRadius, Math.min(maxRadius, baseRadius * zoomRatio));
function mergeAndFitMarkers(markers, mapScale) {
  return TransitMapMarkers.fit(markers, mapScale);
}
function mergeSameNamedMarkers(markers, maxDistanceMeters = 350) {
  const groups = new Map();
  for (const marker of markers) {
    const name = String(marker.name ?? '').normalize('NFKC').trim().replace(/\s+/g, '');
    const key = name || `__unnamed_${groups.size}`;
    if (!groups.has(key)) groups.set(key, []);
    const candidates = groups.get(key);
    const lat = Number(marker.lat), lon = Number(marker.lon);
    let group = candidates.find(item => {
      const meanLat = (item.lat + lat) / 2;
      const dx = (item.lon - lon) * 111320 * Math.cos(meanLat * Math.PI / 180);
      const dy = (item.lat - lat) * 111320;
      return Math.hypot(dx, dy) <= maxDistanceMeters;
    });
    if (!group) {
      group = { ...marker, _count: 1 };
      candidates.push(group);
      continue;
    }
    const count = group._count;
    group.px = (group.px * count + marker.px) / (count + 1);
    group.py = (group.py * count + marker.py) / (count + 1);
    group.lat = (group.lat * count + lat) / (count + 1);
    group.lon = (group.lon * count + lon) / (count + 1);
    group._count++;
    group.radius = Math.max(group.radius, marker.radius);
    if (marker.active && !group.active) Object.assign(group, { active: true, color: marker.color });
  }
  return [...groups.values()].flat().map(({ _count, ...marker }) => marker);
}
const TOKYO_HUBS = [
  { name:'羽田机场', lon:139.7798, lat:35.5494, dx:9, dy:-9 },
  { name:'东京站', lon:139.7671, lat:35.6812, dx:9, dy:-8 },
  { name:'新宿站', lon:139.7006, lat:35.6896, dx:-8, dy:-9, left:true },
  { name:'涩谷站', lon:139.7016, lat:35.6580, dx:9, dy:15 },
  { name:'上野站', lon:139.7774, lat:35.7138, dx:9, dy:-8 },
  { name:'品川站', lon:139.7388, lat:35.6285, dx:-8, dy:16, left:true },
  { name:'池袋站', lon:139.7100, lat:35.7295, dx:-8, dy:-8, left:true }
];
const state = { data: null, districts: null, tokyoWards: null, homeBackground: null, districtLabelAnchors: null, lineId: null, stationId: null, eta: [], routeQuery: { active: false, origin: null, destination: null, result: null }, mapView: { x: 0, y: 0, w: 1000, h: 1000, didDrag: false } };
let homeBackgroundKey='',homeBackgroundCity='',homeBackgroundSequence=0,homeBackgroundTimer=null,homeBackgroundController=null;
let homeBackgroundAnchors=null;
const homeBackgroundCache=new Map();

function loadHomeBackground(){
  if(isHealthPage)return;
  if(state.data.home_region!=='active'){
    homeBackgroundSequence++;clearTimeout(homeBackgroundTimer);homeBackgroundController?.abort();
    homeBackgroundKey='';homeBackgroundCity='';state.homeBackground=null;$('home-background-note').hidden=true;return;
  }
  const region=state.data.region,country=region?.country_code||region?.country,city=region?.directory_city||region?.city;
  if(!country||!city)return;
  const target=state.data;
  const bounds=TransitRegionMap.networkBounds(target)?.join(',')||'';
  const choice=region?.city_choice||'';
  const cityKey=JSON.stringify([country,city,choice]),key=JSON.stringify([country,city,choice,bounds]);
  if(key===homeBackgroundKey)return;
  homeBackgroundKey=key;
  if(cityKey!==homeBackgroundCity)state.homeBackground=null;
  homeBackgroundCity=cityKey;
  const previous=homeBackgroundCache.get(cityKey);
  if(previous)state.homeBackground=TransitRegionMap.backgroundForNetwork(previous,target);
  const sequence=++homeBackgroundSequence,started=Date.now();let signature='';
  clearTimeout(homeBackgroundTimer);homeBackgroundController?.abort();
  const poll=async()=>{
    const controller=new AbortController();homeBackgroundController=controller;
    const timeout=setTimeout(()=>controller.abort(),16000);
    try{
      const result=await request(`/api/regions/boundaries?${new URLSearchParams({country,city,...(target.home_city_id?{city_id:target.home_city_id}:{}),...(choice?{city_choice:choice}:{}),...(bounds?{bounds}:{})})}`,{signal:controller.signal});
      if(sequence!==homeBackgroundSequence)return;
      const note=$('home-background-note');note.hidden=false;note.replaceChildren(document.createTextNode(result.message||''));
      if(result.attribution){note.append(document.createTextNode(' · '));const credit=document.createElement(result.source_url?'a':'span');credit.textContent=result.attribution;if(result.source_url){credit.href=result.source_url;credit.target='_blank';credit.rel='noopener';}note.append(credit);}
      if(result.geojson?.features?.length){
        const next=`${result.fetched_at||'local'}:${result.geojson.features.map(f=>f.id||f.properties?.name||f.properties?.N03_004).join('|')}`;
        if(next!==signature){signature=next;state.homeBackground=TransitRegionMap.backgroundForNetwork(result.geojson,target);homeBackgroundCache.set(cityKey,result.geojson);renderMap();}
      }
      if(result.status==='loading'&&Date.now()-started<120000)homeBackgroundTimer=setTimeout(poll,2500);
    }catch(error){if(sequence===homeBackgroundSequence&&!state.homeBackground)$('map-foot-detail').textContent='行政区背景暂不可用，可刷新页面重试。';}
    finally{clearTimeout(timeout);if(homeBackgroundController===controller)homeBackgroundController=null;}
  };
  poll();
}
window.addEventListener('pagehide',()=>{homeBackgroundSequence++;clearTimeout(homeBackgroundTimer);homeBackgroundController?.abort();});

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

function localTime(value) {
  if (!value) return '--';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '--' : new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hour12: false }).format(date);
}

function tickClock() {
  const current = new Date();
  $('clock').textContent = new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }).format(current);
  $('date-label').textContent = new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', month: '2-digit', day: '2-digit' }).format(current);
}

async function request(path, options = {}) {
  const response = await fetch(path, { cache: 'no-store', ...options });
  const data = await response.json();
  if (!response.ok) {const error=new Error(data.error||`请求失败 ${response.status}`);error.quality_report=data.quality_report;throw error;}
  return data;
}

async function post(path, data) {
  return request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
}

function selectedLine() {
  return state.data?.lines.find((line) => line.id === state.lineId);
}

function selectedStation() {
  return selectedLine()?.stations.find((station) => station.id === state.stationId);
}
function displayStationName(name) { return state.data?.translations?.[name] || name; }

function stationKey(lineId, stationId) { return `${lineId}:${stationId}`; }

function findStationRef(lineId, stationId) {
  const line = state.data?.lines.find((item) => item.id === lineId);
  const station = line?.stations.find((item) => item.id === stationId);
  return line && station ? { key: stationKey(lineId, stationId), lineId, lineName: displayStationName(line.name.replace('北京地铁 ', '')), stationId, name: displayStationName(station.name) } : null;
}

async function calculateHomeJourney() {
  const query=state.routeQuery;
  if(!query.active||!query.origin||!query.destination)return;
  const version=++journeyRequestVersion,origin=query.origin,destination=query.destination,cityId=state.data.home_city_id||'beijing';
  query.result={status:'loading'};renderJourney();renderMap();
  try{
    const result=await post('/api/journey',{city_id:cityId,origin:{line_id:origin.lineId,station_id:origin.stationId},destination:{line_id:destination.lineId,station_id:destination.stationId},depart_at:TransitJourney.departure($('journey-date'),$('journey-time'))});
    if(version!==journeyRequestVersion||query!==state.routeQuery||!query.active||query.origin!==origin||query.destination!==destination||(state.data.home_city_id||'beijing')!==cityId)return;
    query.result=result;
  }catch(error){if(version===journeyRequestVersion&&query===state.routeQuery&&query.active&&query.origin===origin&&query.destination===destination&&(state.data.home_city_id||'beijing')===cityId)query.result={status:'unavailable',message:`查询失败：${error.message}`};}
  renderJourney();renderMap();
}

function renderJourney() {
  const query = state.routeQuery;
  $('route-query-toggle').textContent = query.active ? '退出查询' : '开始选站';
  $('route-query-reset').hidden = !query.active;
  if (!query.active) {
    $('journey-prompt').textContent = '开启后，在地图上依次点击起点和终点。';
    $('journey-result').textContent = '选择两站后显示预计乘车时间。';
    return;
  }
  $('journey-prompt').textContent = query.destination ? '可调整出发时间重新查询，或点击“重新选站”更换起终点。' : query.origin ? `起点已选：${query.origin.name}（${query.origin.lineName}），请点击终点。` : '请先点击地图上的起点站。';
  if (!query.origin) { $('journey-result').textContent = '等待选择起点'; return; }
  if (!query.destination) { $('journey-result').textContent = `起点：${query.origin.name} · ${query.origin.lineName}`; return; }
  $('journey-result').innerHTML=TransitJourney.resultHTML(query.result,query.origin.name,query.destination.name,displayStationName);
}

function chooseJourneyStation(lineId, stationId) {
  const station = findStationRef(lineId, stationId);
  if (!station) return;
  state.lineId = lineId;
  state.stationId = stationId;
  $('line-select').value = lineId;
  const query = state.routeQuery;
  if (!query.origin || query.destination) {
    query.origin = station;
    query.destination = null;
    query.result = null;
  } else {
    query.destination = station;
    calculateHomeJourney();
  }
  renderStations();
  renderMap();
  renderJourney();
  loadEta();
}

async function refresh() {
  try {
    const previousData=state.data;
    state.data = await request('/api/state');
    if(previousData&&((previousData.home_city_id||'beijing')!==(state.data.home_city_id||'beijing')||(state.data.home_region==='active'&&previousData.source_status!==state.data.source_status)))state.routeQuery={active:false,origin:null,destination:null,result:null};
    if (state.data.home_region !== 'active' && !state.districts) state.districts = await request('/beijing_districts.geojson');
    if (state.data.home_region === 'active' && state.data.region?.country_code === 'JP' && !state.tokyoWards) state.tokyoWards = await request('/tokyo23-wards.geojson');
    loadHomeBackground();
    if (!state.data.lines.some((line) => line.id === state.lineId)) state.lineId = (state.data.home_region==='active'?TransitMapViews.homeLines(state.data)[0]:state.data.lines[0])?.id;
    if (!selectedLine()?.stations.some((station) => station.id === state.stationId && !station.is_shape_point)) state.stationId = selectedLine()?.stations.find((station) => !station.is_shape_point)?.id || null;
    render();
    await Promise.all([loadEta(), loadHistory(), loadHealth()]);
  } catch (error) {
    $('source-status').textContent = `连接服务失败：${error.message}`;
  }
}

function render() {
  const data = state.data;
  TransitMapColors.prepare(data.lines||[]);
  TransitJourney.initialize($('journey-date'),$('journey-time'),$('journey-time-hint'),data.routing_info,data.home_city_id||'beijing',data.source?.kind);
  document.body.classList.toggle('regional-home-mode', data.home_region === 'active');
  document.body.classList.add('home-map-mode');
  $('mode-badge').textContent = data.mode === 'regional' ? '地区 GTFS / OSM' : data.mode === 'demo' ? '演示数据 / DEMO' : '外部数据 / EXTERNAL';
  $('source-status').textContent = data.source_status;
  if (document.activeElement !== $('source-url')) $('source-url').value = data.source_url || '';
  const line = selectedLine();
  $('line-select').innerHTML = data.lines.map((item) => `<option value="${esc(item.id)}">${esc(item.transport_mode_label?item.transport_mode_label+' · ':'')}${esc(displayStationName(item.name.replace('北京地铁 ', '')))}</option>`).join('');
  $('line-select').value = state.lineId;
  $('station-count').textContent = `${line?.stations.filter((station) => !station.is_shape_point).length || 0} 站`;
  const cities=data.available_home_cities||[{id:'beijing',name:'北京'}];
  $('home-city-select').innerHTML=cities.map(city=>`<option value="${esc(city.id)}">${esc(city.name)}</option>`).join('');
  $('home-city-select').value=data.home_city_id||'beijing';
  $('home-city-select').disabled=!!cityAction;
  $('change-home-source').disabled=!!cityAction;
  $('delete-home-city').disabled=data.home_region!=='active'||!!cityAction;
  $('delete-home-city').textContent=cityAction?.kind==='delete'?'删除中…':data.home_region==='active'?'删除所选城市':'北京为内置城市';
  $('update-home-city').disabled=data.home_region!=='active'||!!cityAction;
  $('update-home-city').textContent=cityAction?.kind==='update'?'更新中…':'更新所选城市';
  $('home-page-link').textContent=`${data.home_city||'北京'}${data.home_region==='active'?'交通':'地铁'}`;
  const homeCity=data.home_city||'北京';
  $('intro-eyebrow').textContent=`TRANSIT INTELLIGENCE / ${homeCity.toLocaleUpperCase()}`;
  $('intro-title').innerHTML='看见下一站，<br><em>也看见数据的可靠程度。</em>';
  $('intro-copy').textContent=data.home_region==='active'
    ?`覆盖${homeCity}公共交通网络，查看线路站点与数据可靠程度。${data.source?.kind==='osm'?'当前 OSM 数据不含时刻表。':data.source?.kind==='openmetro'?'站间时间采用数据源记录，首末班车信息不代表完整时刻表。':'静态时刻表可用于站间时间估算。'}`
    :'覆盖北京地铁全网，也可以从地区数据源页导入其他城市并设为常住城市。';
  $('map-title').textContent=data.home_region==='active'?`${data.home_city}公共交通线路图`:'北京地铁全线网';
  $('map-foot-detail').textContent=data.home_region==='active'?(data.source?.kind==='osm'?'点击站点查看名称 · OSM 不含时刻表':data.source?.kind==='openmetro'?'点击站点可查看站名 · 站间时间来自数据源记录，不含候车时间':'点击站点可查看站名 · GTFS 静态站间时间不含候车时间'):'黑线为区界 · 东城、西城、朝阳、海淀重点显示';
  if(data.transport_note)$('map-foot-detail').textContent+=` · ${data.transport_note}`;
  const isTokyoHome=data.home_region==='active'&&data.region?.country_code==='JP'&&['东京','東京','Tokyo','tokyo'].includes(data.region?.city);
  const hubLegend=$('map-legend').querySelector('.hub-legend')?.parentElement;if(hubLegend)hubLegend.style.display=data.home_region==='active'&&!isTokyoHome?'none':'';
  $('intro-facts').style.display='';
  for(const fact of $('intro-facts').children)fact.style.display='';
  if($('health-intro-title')){$('health-intro-title').innerHTML=data.home_region==='active'?`${esc(data.home_city)} · 数据源健康度，<br><em>按线路与数据质量校验。</em>`:'数据源健康度，<br><em>按线路与时间持续追踪。</em>'; $('health-intro-copy').textContent=data.home_region==='active'?`当前统计范围：${data.home_city}。显示所选来源的线路解析和坐标覆盖情况。`:'查看每条线路的接收成功率、匹配率、异常比例和更新时间；质量趋势从新采集的数据逐步累积。';}
  renderStations();
  renderMap();
  renderQuality();
  renderJourney();
}

function renderStations() {
  const line = selectedLine();
  const query = $('station-search').value.trim();
  const stations = (line?.stations || []).filter((station) => !station.is_shape_point && station.name.includes(query));
  $('station-list').innerHTML = stations.map((station) => `<button type="button" class="station-button ${station.id === state.stationId ? 'selected' : ''}" data-station="${esc(station.id)}"><span class="station-index">${String(station.position + 1).padStart(2, '0')}</span><span>${esc(displayStationName(station.name))}</span></button>`).join('') || '<p class="empty-state">没有找到站点</p>';
  $('station-list').querySelectorAll('[data-station]').forEach((button) => button.addEventListener('click', () => {
    if (state.routeQuery.active) chooseJourneyStation(state.lineId, button.dataset.station);
    else selectStation(button.dataset.station, true);
  }));
}

function wgs84ToGcj02(lon, lat) {
  if (lon < 72.004 || lon > 137.8347 || lat < 0.8293 || lat > 55.8271) return [lon, lat];
  const a = 6378245, ee = 0.00669342162296594323;
  const transformLat = (x, y) => -100 + 2*x + 3*y + 0.2*y*y + 0.1*x*y + 0.2*Math.sqrt(Math.abs(x)) + (20*Math.sin(6*x*Math.PI)+20*Math.sin(2*x*Math.PI))*2/3 + (20*Math.sin(y*Math.PI)+40*Math.sin(y/3*Math.PI))*2/3 + (160*Math.sin(y/12*Math.PI)+320*Math.sin(y*Math.PI/30))*2/3;
  const transformLon = (x, y) => 300 + x + 2*y + 0.1*x*x + 0.1*x*y + 0.1*Math.sqrt(Math.abs(x)) + (20*Math.sin(6*x*Math.PI)+20*Math.sin(2*x*Math.PI))*2/3 + (20*Math.sin(x*Math.PI)+40*Math.sin(x/3*Math.PI))*2/3 + (150*Math.sin(x/12*Math.PI)+300*Math.sin(x/30*Math.PI))*2/3;
  let dLat = transformLat(lon-105, lat-35), dLon = transformLon(lon-105, lat-35);
  const rad = lat/180*Math.PI, magic = 1-ee*Math.sin(rad)**2, sqrtMagic = Math.sqrt(magic);
  dLat = dLat*180/((a*(1-ee))/(magic*sqrtMagic)*Math.PI); dLon = dLon*180/(a/sqrtMagic*Math.cos(rad)*Math.PI);
  return [lon+dLon, lat+dLat];
}
function distanceMeters(aLon, aLat, bLon, bLat) {
  const rad = Math.PI/180, dLat = (bLat-aLat)*rad, dLon=(bLon-aLon)*rad;
  const h = Math.sin(dLat/2)**2 + Math.cos(aLat*rad)*Math.cos(bLat*rad)*Math.sin(dLon/2)**2;
  return 6371000*2*Math.atan2(Math.sqrt(h),Math.sqrt(1-h));
}
function svgEl(name, attrs = {}) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  return element;
}

function drawTransitCanvas(canvas, orderedLines, project, view) {
  const bounds = canvas.getBoundingClientRect();
  if (!bounds.width || !bounds.height) return;
  const dpr = window.devicePixelRatio || 1;
  const pixelWidth = Math.round(bounds.width * dpr);
  const pixelHeight = Math.round(bounds.height * dpr);
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth;
    canvas.height = pixelHeight;
  }
  const ctx = canvas.getContext('2d');
  // Clear the full device canvas before applying the centered fit transform;
  // clearing only the logical viewBox leaves stale routes in the side gutters.
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  // Match the SVG viewBox's `xMidYMid meet` behavior. This keeps Beijing's
  // north-south map geographically proportioned inside the shared wide map
  // frame instead of stretching the canvas when the viewport is rectangular.
  const fitScale = Math.min(bounds.width / view.w, bounds.height / view.h);
  const sx = fitScale, sy = fitScale;
  const baseScale = Math.min(bounds.width / 1000, bounds.height / 1000);
  const zoomRatio = sx / Math.max(baseScale, .001);
  const offsetX = (bounds.width - view.w * fitScale) / 2;
  const offsetY = (bounds.height - view.h * fitScale) / 2;
  ctx.setTransform(dpr * sx, 0, 0, dpr * sy, dpr * (offsetX - view.x * sx), dpr * (offsetY - view.y * sy));
  for (const line of orderedLines) {
    const points = line.stations.filter((station) => Number.isFinite(Number(station.lon)) && Number.isFinite(Number(station.lat))).map(project);
    if (!points.length) continue;
    ctx.beginPath();
    ctx.moveTo(points[0].px, points[0].py);
    for (let i = 1; i < points.length; i++) ctx.lineTo(points[i].px, points[i].py);
    if (line.is_loop && points.length > 2) ctx.closePath();
    ctx.strokeStyle = TransitMapColors.lineColor(line);
    ctx.lineWidth = line.id === state.lineId ? 3.2 : 2.2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.globalAlpha = 0.9;
    ctx.stroke();
  }

  const journey=state.routeQuery.active?state.routeQuery.result:null;
  const journeyPoints=(journey?.path||[]).filter(point=>Number.isFinite(point.lon)&&Number.isFinite(point.lat)).map(project);
  if(journeyPoints.length>1){
    ctx.save();ctx.globalAlpha=1;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(journeyPoints[0].px,journeyPoints[0].py);
    for(let i=1;i<journeyPoints.length;i++)ctx.lineTo(journeyPoints[i].px,journeyPoints[i].py);
    ctx.strokeStyle='#fff';ctx.lineWidth=10/sx;ctx.stroke();ctx.strokeStyle='#111';ctx.lineWidth=5.5/sx;ctx.stroke();
    for(const [index,point] of [[0,journeyPoints[0]],[1,journeyPoints.at(-1)]]){ctx.beginPath();ctx.arc(point.px,point.py,(index?7:6)/sx,0,Math.PI*2);ctx.fillStyle=index?'#fff':'#111';ctx.fill();ctx.strokeStyle='#111';ctx.lineWidth=2/sx;ctx.stroke();}
    ctx.restore();
  }

  const markerCandidates = [];
  for (const line of orderedLines) for (const station of line.stations) {
    if (!Number.isFinite(Number(station.lon)) || !Number.isFinite(Number(station.lat))) continue;
    const point = project(station);
    const active = line.id === state.lineId && station.id === state.stationId;
    const radiusPx = TransitMapMarkers.radius(zoomRatio, active);
    markerCandidates.push({ ...point, radius: radiusPx, active, color: TransitMapColors.lineColor(active ? selectedLine() || line : line) });
  }
  for (const marker of mergeAndFitMarkers(markerCandidates, sx)) {
    ctx.beginPath();
    ctx.arc(marker.px, marker.py, marker.radius / sx, 0, Math.PI * 2);
    ctx.fillStyle = '#fff';
    ctx.fill();
    ctx.strokeStyle = marker.color;
    ctx.lineWidth = TransitMapMarkers.strokeWidth(marker.radius) / sx;
    ctx.stroke();
  }

  // Mark major city gateways independently from metro stations. Rail hubs that
  // already exist in the network reuse their metro coordinates; Beijing East
  // and North use geographic coordinates converted to the map's GCJ-02 system.
  const hubs = getTransportHubs(orderedLines);
  for (const hub of hubs) {
    const point = project(hub);
    const size = boundedMarkerRadius(9, zoomRatio, 5, 14) / sx;
    ctx.save();
    ctx.translate(point.px, point.py);
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = '#111';
    ctx.fillRect(-size / 2, -size / 2, size, size);
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 1.2 / sx;
    ctx.strokeRect(-size / 2, -size / 2, size, size);
    ctx.restore();
  }
  state.transportHubPoints = hubs.map((hub) => ({ ...hub, ...project(hub) }));

  for (const train of state.data.trains.filter((item) => item.line_id === state.lineId && item.fresh)) {
    const station = selectedLine()?.stations.find((item) => item.id === train.next_station);
    if (!station) continue;
    const point = project(station);
    const size = 8 * visualScale;
    ctx.save();
    ctx.translate(point.px, point.py);
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = '#111';
    ctx.fillRect(-size / 2, -size / 2, size, size);
    ctx.restore();
  }
  ctx.globalAlpha = 1;
}

function getTransportHubs(lines) {
  const findStation = (name) => {
    for (const line of lines) {
      const station = line.stations.find((item) => item.name === name);
      if (station && Number.isFinite(Number(station.lon)) && Number.isFinite(Number(station.lat))) {
        return { name, lon: Number(station.lon), lat: Number(station.lat) };
      }
    }
    return null;
  };
  const hubs = [
    findStation('大兴机场'),
    // The airport's geographic reference point keeps this gateway marker
    // between the airport terminals rather than on either terminal station.
    (() => { const [lon, lat] = wgs84ToGcj02(116.6031, 40.0799); return { name: '首都机场', lon, lat }; })(),
    findStation('北京南站'),
    findStation('北京西站'),
    (() => { const [lon, lat] = wgs84ToGcj02(116.47866, 39.9011); return { name: '北京东站', lon, lat }; })(),
    (() => { const [lon, lat] = wgs84ToGcj02(116.34722, 39.94528); return { name: '北京北站', lon, lat }; })()
  ];
  return hubs.filter(Boolean);
}

function renderMap() {
  if($('home-map-scope'))$('home-map-scope').hidden=state.data?.home_region!=='active';
  if (state.data?.home_region === 'active' && state.data.region) { renderRegionalHomeMap(); return; }
  const svg = $('route-map');
  const canvas = $('route-canvas');
  canvas.style.display = 'block';
  svg.replaceChildren();
  if (!svg.clientWidth || !svg.clientHeight) { state.redrawTransitCanvas = null; return; }
  const view = state.mapView;
  const visualScale = view.w / 1000;
  svg.setAttribute('viewBox', `${view.x} ${view.y} ${view.w} ${view.h}`);
  const lines = state.data?.lines || [];
  const all = lines.flatMap((line) => line.stations.filter((s) => Number.isFinite(Number(s.lon)) && Number.isFinite(Number(s.lat))).map((station) => ({ ...station, lineId: line.id, lineColor: TransitMapColors.lineColor(line) })));
  if (!all.length) return;
  const project = (station) => {
    const lon = Number(station.lon), lat = Number(station.lat);
    return { px: (lon - 115.4) * (1000 / 2.12), py: (41.08 - lat) * (1000 / 1.64) };
  };
  const districts = TransitRegionMap.displayBackground(state.districts)?.features || [];
  const routeSegments = [];
  for (const line of lines) {
    const points = line.stations.filter((s) => Number.isFinite(Number(s.lon)) && Number.isFinite(Number(s.lat))).map(project);
    for (let i = 1; i < points.length; i++) routeSegments.push([points[i - 1], points[i]]);
    if (line.is_loop && points.length > 2) routeSegments.push([points.at(-1), points[0]]);
  }
  const inRing = (x, y, ring) => {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / ((yj - yi) || 1e-12) + xi) inside = !inside;
    }
    return inside;
  };
  const projectedPolygons = (feature) => {
    const polygons = feature.geometry.type === 'Polygon' ? [feature.geometry.coordinates] : feature.geometry.coordinates;
    return polygons.map((polygon) => polygon.map((ring) => ring.map(([lon, lat]) => {
      const [gcjLon, gcjLat] = wgs84ToGcj02(lon, lat);
      const p = project({ lon: gcjLon, lat: gcjLat });
      return [p.px, p.py];
    })));
  };
  const distanceToSegment = (x, y, [a, b]) => {
    const dx = b.px - a.px, dy = b.py - a.py;
    const lengthSq = dx * dx + dy * dy;
    const t = lengthSq ? Math.max(0, Math.min(1, ((x - a.px) * dx + (y - a.py) * dy) / lengthSq)) : 0;
    return Math.hypot(x - (a.px + t * dx), y - (a.py + t * dy));
  };
  const labelAnchors = state.districtLabelAnchors || new Map();
  const placedLabels = [];
  if (!state.districtLabelAnchors) for (const feature of districts) {
    const name = feature.properties.name;
    const polygons = projectedPolygons(feature);
    const boundarySegments = polygons.flatMap((polygon) => polygon.flatMap((ring) => ring.slice(1).map((p, i) => [{ px: ring[i][0], py: ring[i][1] }, { px: p[0], py: p[1] }])));
    const outer = polygons.flatMap((polygon) => polygon[0]);
    const minX = Math.min(...outer.map((p) => p[0])), maxX = Math.max(...outer.map((p) => p[0]));
    const minY = Math.min(...outer.map((p) => p[1])), maxY = Math.max(...outer.map((p) => p[1]));
    let best = null;
    const step = 8;
    for (let y = minY + step / 2; y < maxY; y += step) for (let x = minX + step / 2; x < maxX; x += step) {
      const inside = polygons.some((polygon) => inRing(x, y, polygon[0]) && !polygon.slice(1).some((hole) => inRing(x, y, hole)));
      if (!inside) continue;
      let clearance = Infinity;
      for (const segment of routeSegments) clearance = Math.min(clearance, distanceToSegment(x, y, segment));
      let boundaryClearance = Infinity;
      for (const segment of boundarySegments) boundaryClearance = Math.min(boundaryClearance, distanceToSegment(x, y, segment));
      clearance = Math.min(clearance, boundaryClearance);
      // Keep every label inside its own district. The text width is part of
      // the score, so a narrow but route-free point beats a misleading label
      // displaced into a neighboring district.
      const name = feature.properties.name;
      const textHalfWidth = name.length * 2.7;
      const score = clearance - textHalfWidth;
      if (!best || score > best.score) best = { x, y, clearance, score };
    }
    const [lon, lat] = feature.properties.center, [gcjLon, gcjLat] = wgs84ToGcj02(lon, lat);
    const center = project({ lon: gcjLon, lat: gcjLat });
    const anchor = best || center;
    labelAnchors.set(name, anchor);
    placedLabels.push({ ...anchor, name });
  }
  state.districtLabelAnchors = labelAnchors;
  for (const feature of districts) {
    const { type, coordinates } = feature.geometry;
    const polygons = type === 'Polygon' ? [coordinates] : coordinates;
    for (const polygon of polygons) for (const ring of polygon) {
      const points = ring.map(([lon, lat]) => {
        const [gcjLon, gcjLat] = wgs84ToGcj02(lon, lat);
        return project({ lon: gcjLon, lat: gcjLat });
      });
      svg.appendChild(svgEl('polyline', { points: points.map((p) => `${p.px},${p.py}`).join(' '), class: 'district-boundary' }));
    }
  }
  const current = selectedLine();
  const orderedLines = [...lines.filter((line) => line.id !== state.lineId), ...(current ? [current] : [])];
  state.redrawTransitCanvas = () => drawTransitCanvas(canvas, orderedLines, project, view);
  state.redrawTransitCanvas();
  const activateStation = (target) => {
    if (state.mapView.didDrag) return;
    if (state.routeQuery.active) {
      chooseJourneyStation(target.dataset.lineId, target.dataset.stationId);
      return;
    }
    state.lineId = target.dataset.lineId;
    $('line-select').value = state.lineId;
    selectStation(target.dataset.stationId, true);
  };
  // Keep the clickable target at a consistent CSS-pixel size across zooms.
  const mapScale = Math.min(svg.clientWidth / view.w, svg.clientHeight / view.h);
  const baseMapScale = Math.min(svg.clientWidth / 1000, svg.clientHeight / 1000);
  const zoomRatio = mapScale / Math.max(baseMapScale, .001);
  const hitDiameter = Math.max(STATION_HIT_DIAMETER_PX, Math.min(20, STATION_HIT_DIAMETER_PX * zoomRatio));
  const hitRadius = (hitDiameter / 2) / Math.max(mapScale, .001);
  for (const line of orderedLines) for (const point of line.stations.map((station) => ({ ...station, ...project(station) }))) {
    const hitTarget = svgEl('rect', { x: point.px - hitRadius, y: point.py - hitRadius, width: hitRadius * 2, height: hitRadius * 2, class: 'station-hit-target', tabindex: '0', role: 'button', 'aria-label': `${line.name} ${point.name}`, 'data-line-id': line.id, 'data-station-id': point.id });
    hitTarget.addEventListener('pointerdown', (event) => event.stopPropagation());
    hitTarget.addEventListener('click', () => activateStation(hitTarget));
    hitTarget.addEventListener('keydown', (event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); if (state.routeQuery.active) chooseJourneyStation(line.id, point.id); else { state.lineId = line.id; $('line-select').value = line.id; selectStation(point.id, true); } } });
    svg.appendChild(hitTarget);
  }
  for (const feature of districts) {
    const point = labelAnchors.get(feature.properties.name);
    const label = svgEl('text', { x: point.x, y: point.y, class: 'district-label', style: `font-size:${16 * visualScale}px;stroke-width:${4 * visualScale}px`, 'text-anchor': 'middle' });
    label.textContent = feature.properties.name; svg.appendChild(label);
  }
  const activeStation = selectedStation();
  if (activeStation) {
    const point = project(activeStation);
    const nearRightEdge = point.px > 900;
    const nearTopEdge = point.py < 30;
    const label = svgEl('text', {
      x: point.px + (nearRightEdge ? -16 : 16) * visualScale,
      y: point.py + (nearTopEdge ? 20 : -14) * visualScale,
      class: 'station-name-label',
      style: `font-size:${22 * visualScale}px;stroke-width:${5 * visualScale}px`,
      'text-anchor': nearRightEdge ? 'end' : 'start'
    });
    label.textContent = activeStation.name;
    svg.appendChild(label);
  }
  for (const hub of state.transportHubPoints || []) {
    const visualScale = view.w / 1000;
    const leftSide = hub.name === '北京西站';
    const below = hub.name === '北京南站' || hub.name === '北京东站';
    const dx = (leftSide ? -9 : 9) * visualScale;
    const dy = (below ? 15 : -8) * visualScale;
    const labelWidth = (hub.name.length * 14 + 12) * visualScale;
    const labelHeight = 22 * visualScale;
    const x = hub.px + dx;
    const y = hub.py + dy;
    const rectX = leftSide ? x - labelWidth : x;
    const group = svgEl('g', { class: 'transport-hub-label', 'pointer-events': 'none' });
    group.appendChild(svgEl('rect', { x: rectX, y: y - labelHeight, width: labelWidth, height: labelHeight, rx: 1.5 * visualScale }));
    const text = svgEl('text', { x: leftSide ? x - 5 * visualScale : x + 5 * visualScale, y: y - labelHeight / 2, 'text-anchor': leftSide ? 'end' : 'start', style: `font-size:${14 * visualScale}px` });
    text.textContent = hub.name;
    group.appendChild(text);
    svg.appendChild(group);
  }
  $('map-caption').textContent = `北京全市 16 区 · ${lines.length} 条运营线路 · ${all.length} 个线路站点 · 当前选中 ${current?.name || '--'}`;
}

function renderRegionalHomeMap() {
  const svg=$('route-map'),canvas=$('route-canvas');canvas.style.display='none';state.redrawTransitCanvas=null;svg.replaceChildren();
  const overview=TransitMapViews.homeLines(state.data);
  const chosen=selectedLine();
  const lines=chosen&&!overview.some(line=>line.id===chosen.id)?[...overview,chosen]:overview, validLines=lines.filter(line=>line.stations.filter(station=>Number.isFinite(Number(station.lon))&&Number.isFinite(Number(station.lat))).length>1);
  const geometryPoints=validLines.flatMap(line=>line.stations.filter(station=>Number.isFinite(Number(station.lon))&&Number.isFinite(Number(station.lat))));
  const stations=validLines.flatMap(line=>line.stations.filter(station=>!station.is_shape_point&&Number.isFinite(Number(station.lon))&&Number.isFinite(Number(station.lat))).map(station=>({...station,lineId:line.id,lineColor:TransitMapColors.lineColor(line)})));
  if(!geometryPoints.length){$('map-caption').textContent='该数据源没有可绘制的坐标站点';return;}
  const city=state.data.region?.city||state.data.home_city,view=state.mapView;
  if(view.homeRegion!==city){view.scope='city';delete view.projectionKey;}view.homeRegion=city;
  const tokyo=['东京','東京','Tokyo','tokyo'].includes(city)&&state.data.region?.country_code==='JP';
  const visibleBackground=TransitRegionMap.displayBackground(state.homeBackground||(tokyo?state.tokyoWards:null));
  let wards=visibleBackground?.features||[];
  const geography=TransitRegionMap.projection({...state.data,lines},visibleBackground,view.scope||'city');
  if(!geography)return;
  TransitRegionMap.syncProjectionView(svg,view,geography);
  const boundaryScale=Math.min(svg.clientWidth/view.w,svg.clientHeight/view.h)/Math.max(.001,Math.min(svg.clientWidth/1000,svg.clientHeight/650));
  wards=TransitRegionMap.boundaryFeatures(visibleBackground).filter(feature=>TransitRegionMap.boundaryVisible(feature,boundaryScale));
  $('home-map-scope').textContent=view.scope==='network'?'返回城市范围':'查看完整线路';
  const inRouteFrame=p=>!geography.routeClip||(p.px>=geography.routeClip[0][0]&&p.px<=geography.routeClip[1][0]&&p.py>=geography.routeClip[0][1]&&p.py<=geography.routeClip[1][1]);
  const displayBounds=geography.bounds;
  const project=s=>{const [px,py]=geography.project(s);return {px,py};};
  svg.setAttribute('viewBox',`${view.x} ${view.y} ${view.w} ${view.h}`);svg.setAttribute('aria-label',`${state.data.home_city}公共交通线路图`);
  const backgroundLayer=svgEl('g',{'pointer-events':'none'});
  if(displayBounds?.length===4){
    const nw=project({lon:displayBounds[0],lat:displayBounds[3]}),se=project({lon:displayBounds[2],lat:displayBounds[1]}),defs=svgEl('defs'),clip=svgEl('clipPath',{id:'home-background-clip'});
    clip.appendChild(svgEl('rect',{x:nw.px,y:nw.py,width:se.px-nw.px,height:se.py-nw.py}));defs.appendChild(clip);svg.appendChild(defs);if(!visibleBackground?.allow_full_background)backgroundLayer.setAttribute('clip-path','url(#home-background-clip)');
  }
  svg.appendChild(backgroundLayer);
  for(const feature of wards){
    const geometry=feature.geometry,polygons=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
    for(const polygon of polygons)for(const ring of polygon){const points=ring.map(([lon,lat])=>project({lon,lat}));backgroundLayer.appendChild(svgEl('polyline',{points:points.map(p=>`${p.px},${p.py}`).join(' '),class:'region-district-boundary',style:'fill:none;stroke-width:.75px;opacity:.5'}));}
  }
  const ordered=[...validLines.filter(line=>line.id!==state.lineId),...validLines.filter(line=>line.id===state.lineId)];
  const routeLayer=svgEl('g');
  if(geography.routeClip)routeLayer.setAttribute('clip-path','url(#home-background-clip)');
  svg.appendChild(routeLayer);
  for(const line of ordered){
    const selected=line.id===state.lineId;
    for(const geometry of TransitRegionMap.routePaths(line)){
      const points=geometry.map(project),routePoints=points.map(p=>`${p.px},${p.py}`).join(' ');
      if(selected)routeLayer.appendChild(svgEl('polyline',{points:routePoints,class:'selected-line-casing',style:'stroke:#fff;stroke-width:8px;vector-effect:non-scaling-stroke;fill:none;stroke-linecap:round;stroke-linejoin:round;pointer-events:none'}));
      const path=svgEl('polyline',{points:routePoints,class:`route-line${selected?' selected-line':''}`,style:`stroke:${TransitMapColors.lineColor(line)};stroke-width:${selected?4.8:2.2};vector-effect:non-scaling-stroke`});routeLayer.appendChild(path);
    }
  }
  const journey=state.routeQuery.active?state.routeQuery.result:null;
  const journeyPoints=(journey?.path||[]).filter(point=>Number.isFinite(point.lon)&&Number.isFinite(point.lat)).map(project);
  if(journeyPoints.length>1){
    const routePoints=journeyPoints.map(point=>`${point.px},${point.py}`).join(' ');
    routeLayer.appendChild(svgEl('polyline',{points:routePoints,style:'fill:none;stroke:#fff;stroke-width:10px;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke;pointer-events:none'}));
    routeLayer.appendChild(svgEl('polyline',{points:routePoints,style:'fill:none;stroke:#111;stroke-width:5.5px;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke;pointer-events:none'}));
    for(const [index,point] of [[0,journeyPoints[0]],[1,journeyPoints.at(-1)]])routeLayer.appendChild(svgEl('circle',{cx:point.px,cy:point.py,r:index?7:6,style:`fill:${index?'#fff':'#111'};stroke:#111;stroke-width:2px;vector-effect:non-scaling-stroke;pointer-events:none`}));
  }
  const mapScale=Math.min(svg.clientWidth/view.w,svg.clientHeight/view.h);
  const baseMapScale=Math.min(svg.clientWidth/1000,svg.clientHeight/650);
  const zoomRatio=mapScale/Math.max(baseMapScale,.001);
  const screenUnit=1/Math.max(mapScale,.001);
  const markerCandidates=[];
  for(const line of ordered)for(const station of line.stations){
    if(station.is_shape_point)continue;
    if(!Number.isFinite(Number(station.lon))||!Number.isFinite(Number(station.lat)))continue;
    const point=project(station),active=line.id===state.lineId&&station.id===state.stationId;
    if(!inRouteFrame(point))continue;
    const radius=TransitMapMarkers.radius(zoomRatio,active);
    markerCandidates.push({...point,name:station.name,lat:Number(station.lat),lon:Number(station.lon),radius,active,color:TransitMapColors.lineColor(line)});
  }
  for(const marker of mergeAndFitMarkers(mergeSameNamedMarkers(markerCandidates),mapScale)){
    svg.appendChild(svgEl('circle',{cx:marker.px,cy:marker.py,r:marker.radius*screenUnit,class:'station-node',style:`stroke:${marker.color};stroke-width:${TransitMapMarkers.strokeWidth(marker.radius)}px;fill:#fff;vector-effect:non-scaling-stroke;pointer-events:none`}));
  }
  for(const line of ordered)for(const station of line.stations){
    if(station.is_shape_point)continue;
    if(!Number.isFinite(Number(station.lon))||!Number.isFinite(Number(station.lat)))continue;
    const point=project(station);
    if(!inRouteFrame(point))continue;
    const hitDiameter=Math.max(STATION_HIT_DIAMETER_PX,Math.min(20,STATION_HIT_DIAMETER_PX*zoomRatio));
    const hitRadius=(hitDiameter/2)*screenUnit;
    const hit=svgEl('rect',{x:point.px-hitRadius,y:point.py-hitRadius,width:hitRadius*2,height:hitRadius*2,class:'station-hit-target',tabindex:'0',role:'button','aria-label':`${displayStationName(station.name)} · ${displayStationName(line.name)}`,'data-line-id':line.id,'data-station-id':station.id});
    hit.addEventListener('pointerdown',event=>event.stopPropagation());hit.addEventListener('click',()=>{if(state.routeQuery.active){chooseJourneyStation(line.id,station.id);return;}state.lineId=line.id;$('line-select').value=line.id;selectStation(station.id,true);});
    hit.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();if(state.routeQuery.active){chooseJourneyStation(line.id,station.id);return;}state.lineId=line.id;$('line-select').value=line.id;selectStation(station.id,true);}});svg.appendChild(hit);
  }
  if(tokyo){
    const hubScale=view.w/1000;
    for(const hub of TOKYO_HUBS){
      const point=project(hub),markerSize=boundedMarkerRadius(4.5,zoomRatio)*screenUnit,marker=svgEl('path',{d:`M ${point.px} ${point.py-markerSize} L ${point.px+markerSize} ${point.py} L ${point.px} ${point.py+markerSize} L ${point.px-markerSize} ${point.py} Z`,class:'transport-hub-marker'});svg.appendChild(marker);
      const fontSize=16*hubScale,pad=8*hubScale,width=Array.from(hub.name).length*fontSize*.95+pad*2,height=26*hubScale,labelX=hub.left?point.px+hub.dx*hubScale-width:point.px+hub.dx*hubScale,labelY=point.py+hub.dy*hubScale;
      const group=svgEl('g',{class:'transport-hub-label','pointer-events':'none'});
      group.appendChild(svgEl('rect',{x:labelX,y:labelY-height,width,height,rx:2*hubScale}));
      const text=svgEl('text',{x:hub.left?labelX+width-pad:labelX+pad,y:labelY-height/2,'text-anchor':hub.left?'end':'start',style:`font-size:${fontSize}px`});text.textContent=hub.name;group.appendChild(text);svg.appendChild(group);
    }
    const outer=svgEl('g',{class:'tokyo-offmap-hub','pointer-events':'none'});
    outer.appendChild(svgEl('rect',{x:710,y:600,width:270,height:34,rx:2}));
    const text=svgEl('text',{x:845,y:617,'text-anchor':'middle',style:`font-size:${15*hubScale}px`});text.textContent='↗ 成田机场（东京 23 区外）';outer.appendChild(text);svg.appendChild(outer);
  }
  const labelBoxes=[];
  const labelClip=!visibleBackground?.allow_full_background&&displayBounds?.length===4?[project({lon:displayBounds[0],lat:displayBounds[3]}),project({lon:displayBounds[2],lat:displayBounds[1]})].map(p=>[p.px,p.py]):null;
  const labelBackground=visibleBackground,projectionKey=JSON.stringify([displayBounds,boundaryScale<2.5]);
  if(homeBackgroundAnchors?.background!==labelBackground||homeBackgroundAnchors?.projection!==projectionKey){
    const labelCells=new Map(),unique=new Set(),anchors=[];
    for(const p of markerCandidates){const identity=`${p.px},${p.py}`;if(unique.has(identity))continue;unique.add(identity);const key=`${Math.floor(p.px/32)},${Math.floor(p.py/32)}`;if(!labelCells.has(key))labelCells.set(key,[]);labelCells.get(key).push({x:p.px,y:p.py});}
    for(const feature of wards){
      const geometry=feature.geometry,polygons=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
      const point=TransitRegionMap.backgroundAnchor(polygons,p=>{const v=project(p);return [v.px,v.py];},labelCells,labelClip);
      anchors.push({feature,point});
    }
    homeBackgroundAnchors={background:labelBackground,projection:projectionKey,anchors};
  }
  for(const {feature,point} of homeBackgroundAnchors.anchors){
    if(feature.properties?.outline&&wards.length>1)continue;
    if(!point||point[0]<view.x||point[0]>view.x+view.w||point[1]<view.y||point[1]>view.y+view.h)continue;
    const name=feature.properties?.label_name||TransitRegionMap.districtName(feature),subtitle=feature.properties?.label_subtitle;
    const measure=(text,size)=>Array.from(text).reduce((w,c)=>w+(c.charCodeAt(0)>255?size:size*.56),0)*screenUnit;
    const width=Math.max(measure(name,11),subtitle?measure(subtitle,9):0);
    const box={left:point[0]-width/2,right:point[0]+width/2,top:point[1]-(subtitle?15:8)*screenUnit,bottom:point[1]+(subtitle?16:8)*screenUnit};
    if(labelBoxes.some(b=>box.left<b.right&&box.right>b.left&&box.top<b.bottom&&box.bottom>b.top))continue;
    labelBoxes.push(box);
    const label=svgEl('text',{x:point[0],y:point[1],class:'region-district-label','text-anchor':'middle','dominant-baseline':'middle',style:`font-size:${11*screenUnit}px;stroke-width:${3*screenUnit}px`});
    if(subtitle){
      const first=svgEl('tspan',{x:point[0],y:point[1]-6*screenUnit});first.textContent=name;
      const second=svgEl('tspan',{x:point[0],y:point[1]+8*screenUnit,style:`font-size:${9*screenUnit}px`});second.textContent=subtitle;
      label.append(first,second);
    }else label.textContent=name;
    svg.appendChild(label);
  }
  const selected=selectedStation();if(selected&&inRouteFrame(project(selected))){const p=project(selected),right=p.px>820,top=p.py<50,label=svgEl('text',{x:p.px+(right?-12:12),y:p.py+(top?28:-12),class:'station-name-label','text-anchor':right?'end':'start',style:`font-size:${22*view.w/1000}px;stroke-width:${5*view.w/1000}px`});label.textContent=displayStationName(selected.name);svg.appendChild(label);}
  const count=new Set(lines.map(line=>line.route_id||line.physical_line_id||line.id)).size;
  const summary=count===lines.length?`${count} 条线路`:`${count} 条线路 / ${lines.length} 个方向与支线`;
  const current=selectedLine();$('map-caption').textContent=`${state.data.home_city} · ${summary} · ${stations.length} 个线路站点（概览；可选择其他单线） · 当前选中 ${displayStationName(current?.name||'--')}`;
}

async function selectStation(stationId, record) {
  state.stationId = stationId;
  renderStations();
  renderMap();
  await loadEta();
  if (record && state.data?.home_region !== 'active') {
    try { await post('/api/history', { line_id: state.lineId, station_id: stationId }); await loadHistory(); }
    catch (error) { showMessage(error.message, true); }
  }
}

async function loadEta() {
  if (!state.lineId || !state.stationId) return;
  const station = selectedStation();
  $('arrival-title').textContent = `${displayStationName(station?.name || '车站')} · 预计到站`;
  if(state.data?.home_region==='active'){$('eta-refresh').textContent=`${state.data.source?.last_modified||state.data.source?.updated||'静态时刻表'}`;$('arrival-list').innerHTML=state.data.source?.kind==='osm'?'<div class="empty-state">OSM 线路关系不含时刻表，无法计算可靠的到站时间。</div>':state.data.source?.kind==='openmetro'?'<div class="empty-state">当前城市采用 OpenMetro 线路与站间时间记录，未提供实时到站信息；可使用“站间查询”。</div>':'<div class="empty-state">当前城市提供静态 GTFS 时刻表，没有实时列车报文；请使用“站间查询”估算乘车时间。</div>';return;}
  try {
    const data = await request(`/api/eta?line_id=${encodeURIComponent(state.lineId)}&station_id=${encodeURIComponent(state.stationId)}`);
    state.eta = data.predictions;
    $('eta-refresh').textContent = `计算于 ${localTime(data.calculated_at)}`;
    $('arrival-list').innerHTML = data.predictions.length ? data.predictions.slice(0, 3).map((item, index) => `<div class="arrival-card"><div class="arrival-card-top"><span>${index === 0 ? '最近一班' : `第 ${index + 1} 班`}</span><span>${item.direction === 1 ? '顺时针' : '逆时针'}</span></div><div class="arrival-time">${item.eta_minutes}<small>分钟</small></div><p>${esc(item.train_id)} · 预计 ${localTime(item.arrival_at)} · ${item.hops} 站</p></div>`).join('') : '<div class="empty-state">暂无有效的近期列车观测。请检查数据源或切回演示模式。</div>';
  } catch (error) { $('arrival-list').innerHTML = `<div class="empty-state">${esc(error.message)}</div>`; }
}

async function loadHistory() {
  if(state.data?.home_region==='active'){$('history-list').innerHTML='<div class="empty-state">地区网络模式暂不显示北京车站历史。</div>';return;}
  try {
    const rows = await request('/api/history');
    $('history-list').innerHTML = rows.length ? rows.map((item) => `<button type="button" class="history-item" data-line="${esc(item.line_id)}" data-station="${esc(item.station_id)}"><span><span class="history-name">${esc(item.station_name || item.station_id)}</span><span class="history-meta">${esc(item.line_name || item.line_id)} · ${localTime(item.viewed_at)}</span></span><span class="history-arrow">↗</span></button>`).join('') : '<div class="empty-state">还没有查看记录</div>';
    $('history-list').querySelectorAll('[data-station]').forEach((button) => button.addEventListener('click', async () => {
      state.lineId = button.dataset.line;
      state.stationId = button.dataset.station;
      $('line-select').value = state.lineId;
      renderStations(); renderMap(); await loadEta();
      $('route-map').scrollIntoView({ behavior: 'smooth', block: 'center' });
    }));
  } catch (error) { $('history-list').innerHTML = `<div class="empty-state">${esc(error.message)}</div>`; }
}

function renderQuality() {
  const counts = state.data.issue_counts;
  const keys = ['stale', 'duplicate', 'out_of_order', 'missing_fields', 'unmatched'];
  $('quality-counts').innerHTML = keys.map((key) => `<div class="quality-count"><strong>${counts[key] || 0}</strong><span>${QUALITY_NAMES[key]}</span></div>`).join('');
  $('issue-list').innerHTML = state.data.issues.length ? state.data.issues.map((item) => `<div class="issue-row"><span><b>${esc(QUALITY_NAMES[item.code] || item.code)}</b> · ${esc(item.detail)}</span><span>${localTime(item.received_at)}</span></div>`).join('') : '<div class="empty-state">尚无异常记录</div>';
}

const HEALTH_METRIC_NAMES = {
  success_rate: '接收成功率', matched_rate: '匹配率', stale_rate: '过期比例',
  duplicate_rate: '重复比例', out_of_order_rate: '乱序比例', missing_fields_rate: '缺字段比例',discard_rate:'导入丢弃比例'
};
function percentage(value) { return value == null ? '—' : `${(value * 100).toFixed(1)}%`; }
function elapsedLabel(value) {
  if (!value) return '暂无更新';
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return '刚刚';
  if (minutes < 60) return `${minutes} 分钟前`;
  const hours = Math.floor(minutes / 60);
  return hours < 24 ? `${hours} 小时前` : `${Math.floor(hours / 24)} 天前`;
}

function renderHealth(data) {
  const lineSelect = $('health-line');
  const audited=data.quality_basis==='raw_import_records';
  const chosenLine = data.line_id || lineSelect.value || 'all';
  lineSelect.innerHTML = `<option value="all">全网汇总</option>${data.lines.map((line) => `<option value="${esc(line.id)}">${esc(displayStationName(line.name))}</option>`).join('')}`;
  lineSelect.value = chosenLine === 'all' || data.lines.some((line) => line.id === chosenLine) ? chosenLine : 'all';
  const selected = lineSelect.value === 'all' ? data.selected : data.lines.find((line) => line.id === lineSelect.value) || data.selected;
  const lastObserved = lineSelect.value === 'all'
    ? data.lines.map((line) => line.last_observed_at).filter(Boolean).sort().at(-1)
    : selected.last_observed_at;
  const staticFeed=data.health_mode==='static_gtfs';
  const cards = [
    ['最近观测', `${lastObserved ? localTime(lastObserved) : '暂无'} · ${elapsedLabel(lastObserved)}`],
    ['接收成功率', percentage(selected.success_rate)], ['匹配率', percentage(selected.matched_rate)],
    ['过期比例', percentage(selected.stale_rate)], ['重复比例', percentage(selected.duplicate_rate)],
    ['乱序比例', percentage(selected.out_of_order_rate)], ['缺字段比例', percentage(selected.missing_fields_rate)]
  ];
  if(staticFeed){cards[0]=['最近导入',`${lastObserved?localTime(lastObserved):'暂无'} · ${elapsedLabel(lastObserved)}`];cards[1][0]='站点解析率';cards[2][0]='坐标匹配率';}
  if(data.health_mode==='osm'){cards[0]=['最近导入',`${lastObserved?localTime(lastObserved):'暂无'} · ${elapsedLabel(lastObserved)}`];cards[1][0]='坐标覆盖率';cards[2][0]='GTFS时刻表';cards[2][1]='不适用';cards[3][1]='不适用';cards[4][1]='不适用';cards[5][1]='不适用';cards[6][1]='不适用';}
  if(audited){cards[1]=['导入记录保留率',percentage(selected.success_rate)];cards[2]=['其他丢弃记录',String(selected.unmatched||0)];cards[3]=['丢弃比例',percentage(selected.discard_rate)];cards[4]=['重复丢弃比例',percentage(selected.duplicate_rate)];cards[5]=['时序错误丢弃比例',percentage(selected.out_of_order_rate)];cards[6]=['缺字段丢弃比例',percentage(selected.missing_fields_rate)];}
  const labels=audited?['线路','最近导入','记录保留率','其他丢弃','过期','重复丢弃','时序丢弃','缺字段丢弃']:['线路','最近观测','接收成功率','匹配率','过期','重复','乱序','缺字段'];
  $('health-lines').closest('table').querySelectorAll('thead th').forEach((cell,index)=>cell.textContent=labels[index]);
  for(const option of $('health-metric').options){option.disabled=option.value==='discard_rate'?!audited:audited&&['matched_rate','stale_rate'].includes(option.value);option.textContent=option.value==='success_rate'&&audited?'导入记录保留率':HEALTH_METRIC_NAMES[option.value]||option.textContent;}
  if($('health-metric').selectedOptions[0]?.disabled)$('health-metric').value='success_rate';
  $('health-summary').innerHTML = cards.map(([label, value]) => `<div class="health-stat"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`).join('');
  $('health-lines').innerHTML = data.lines.map((line) => `<tr data-line="${esc(line.id)}" class="${line.id === lineSelect.value ? 'health-line-selected' : ''}">
    <td><i class="health-line-swatch" style="background:${esc(TransitMapColors.lineColor(line))}"></i>${esc(displayStationName(line.name))}</td>
    <td title="最后接收：${esc(line.last_received_at || '暂无')}">${line.last_observed_at ? `${localTime(line.last_observed_at)} · ${esc(elapsedLabel(line.last_observed_at))}` : '暂无更新'}</td>
    <td>${percentage(line.success_rate)}</td><td>${audited?Number(line.unmatched||0).toLocaleString('zh-CN'):percentage(line.matched_rate)}</td>
    <td>${percentage(line.stale_rate)}</td><td>${percentage(line.duplicate_rate)}</td><td>${percentage(line.out_of_order_rate)}</td><td>${percentage(line.missing_fields_rate)}</td>
  </tr>`).join('');
  $('health-lines').querySelectorAll('tr[data-line]').forEach((row) => row.addEventListener('click', () => {
    lineSelect.value = row.dataset.line;
    loadHealth();
  }));
  renderHealthChart(data.series, lineSelect.value, $('health-metric').value);
  const period = data.window === '1h' ? '5 分钟' : '1 小时';
  const demoNote = state.data?.mode === 'demo' ? '当前为演示数据。' : '';
  $('health-note').textContent = data.note || `${demoNote}趋势按 ${period} 时间桶统计；本功能启用后开始累计，旧异常记录无法还原为逐线路历史批次。成功率按接收记录和采集失败统计，匹配率剔除缺字段记录。`;
  if(currentPath==='/health')importQualityViewer.load(pinnedImportReport?{report_id:pinnedImportReport}:{city_id:state.data?.home_city_id||'beijing'});
}

function renderHealthChart(series, lineId, metric) {
  const svg = $('health-chart');
  svg.replaceChildren();
  const left = 56, right = 944, top = 18, bottom = 174;
  for (let tick = 0; tick <= 5; tick++) {
    const y = bottom - (bottom - top) * tick / 5;
    svg.appendChild(svgEl('line', { x1: left, y1: y, x2: right, y2: y, class: 'health-gridline' }));
    const label = svgEl('text', { x: left - 10, y: y + 4, 'text-anchor': 'end', class: 'health-axis-label' });
    label.textContent = `${tick * 20}%`;
    svg.appendChild(label);
  }
  const valid = series.filter((point) => point[metric] != null);
  if (!valid.length) {
    const empty = svgEl('text', { x: 500, y: 103, 'text-anchor': 'middle', class: 'health-empty-chart' });
    empty.textContent = '所选时间范围暂无质量批次，请等待下一次采集或导入数据';
    svg.appendChild(empty);
    return;
  }
  const xFor = (index) => left + (valid.length < 2 ? (right - left) / 2 : (right - left) * index / (valid.length - 1));
  const yFor = (value) => bottom - (bottom - top) * Math.max(0, Math.min(1, value));
  const points = valid.map((point, index) => `${xFor(index)},${yFor(point[metric])}`).join(' ');
  const lineColor = lineId === 'all' ? '#111' : TransitMapColors.lineColor(state.data?.lines.find((line) => line.id === lineId||line.route_id===lineId||line.physical_line_id===lineId));
  svg.appendChild(svgEl('polyline', { points, class: 'health-trend-line', style: `stroke:${lineColor}` }));
  valid.forEach((point, index) => svg.appendChild(svgEl('circle', { cx: xFor(index), cy: yFor(point[metric]), r: 2.8, class: 'health-trend-point', style: `fill:${lineColor}` })));
  const start = svgEl('text', { x: left, y: 202, class: 'health-axis-label' });
  start.textContent = localTime(valid[0].time);
  svg.appendChild(start);
  const end = svgEl('text', { x: right, y: 202, 'text-anchor': 'end', class: 'health-axis-label' });
  end.textContent = localTime(valid.at(-1).time);
  svg.appendChild(end);
  const title = svgEl('text', { x: left, y: 12, class: 'health-chart-title' });
  title.textContent = $('health-metric').selectedOptions[0]?.textContent || HEALTH_METRIC_NAMES[metric] || metric;
  svg.appendChild(title);
}

async function loadHealth() {
  const version=++healthRequestVersion,cityId=state.data?.home_city_id||'beijing';
  try {
    const window = $('health-window').value;
    const lineId = $('health-line').value || 'all';
    const data = await request(`/api/health?window=${encodeURIComponent(window)}&line_id=${encodeURIComponent(lineId)}`);
    if(version!==healthRequestVersion||(state.data?.home_city_id||'beijing')!==cityId)return;
    renderHealth(data);
  } catch (error) {
    if(version===healthRequestVersion)$('health-note').textContent = `无法加载健康度趋势：${error.message}`;
  }
}

function setMapView() {
  const v = state.mapView;
  $('route-map').setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
  state.redrawTransitCanvas?.();
}
function zoomMap(factor, ratioX = 0.5, ratioY = 0.5) {
  const v = state.mapView, nextW = Math.min(8000, Math.max(50, v.w * factor)), nextH = nextW * v.h / v.w;
  const anchorX = v.x + v.w * ratioX, anchorY = v.y + v.h * ratioY;
  v.x = anchorX - nextW * ratioX; v.y = anchorY - nextH * ratioY; v.w = nextW; v.h = nextH;
  renderMap();
}

const mapWrap = $('route-map').parentElement;
mapWrap.addEventListener('wheel', (event) => {
  event.preventDefault();
  if(event.target.closest('.map-controls'))return;
  const point=TransitRegionMap.pointer($('route-map'),event),v=state.mapView;
  if(point)zoomMap(event.deltaY < 0 ? 0.82 : 1.22,(point.x-v.x)/v.w,(point.y-v.y)/v.h);
}, { passive: false });
mapWrap.addEventListener('pointerdown', (event) => {
  if (event.target.closest('.map-controls')) return;
  if (event.target.closest('.station-hit-target')) return;
  state.mapView.didDrag = false;
  mapWrap.classList.remove('is-dragging');
  mapWrap.dataset.dragX = event.clientX; mapWrap.dataset.dragY = event.clientY;
  const point=TransitRegionMap.pointer($('route-map'),event);
  if(point){mapWrap.dataset.mapX=point.x;mapWrap.dataset.mapY=point.y;}
});
mapWrap.addEventListener('pointermove', (event) => {
  if (mapWrap.dataset.dragX === undefined || !(event.buttons & 1)) return;
  const dx = event.clientX - Number(mapWrap.dataset.dragX), dy = event.clientY - Number(mapWrap.dataset.dragY);
  if (Math.abs(dx) + Math.abs(dy) > 2) { state.mapView.didDrag = true; mapWrap.classList.add('is-dragging'); }
  if (!state.mapView.didDrag) return;
  const point=TransitRegionMap.pointer($('route-map'),event),v=state.mapView;
  if(!point)return;
  v.x += Number(mapWrap.dataset.mapX)-point.x; v.y += Number(mapWrap.dataset.mapY)-point.y;
  mapWrap.dataset.dragX = event.clientX; mapWrap.dataset.dragY = event.clientY;
  setMapView();
});
function finishMapPointer() {
  delete mapWrap.dataset.dragX; delete mapWrap.dataset.dragY;
  delete mapWrap.dataset.mapX; delete mapWrap.dataset.mapY;
  mapWrap.classList.remove('is-dragging');
  if (state.mapView.didDrag) setTimeout(() => { state.mapView.didDrag = false; }, 0);
}
window.addEventListener('pointerup', finishMapPointer, true);
window.addEventListener('pointercancel', () => { delete mapWrap.dataset.dragX; delete mapWrap.dataset.dragY; mapWrap.classList.remove('is-dragging'); state.mapView.didDrag = false; }, true);
window.addEventListener('blur', () => { delete mapWrap.dataset.dragX; delete mapWrap.dataset.dragY; mapWrap.classList.remove('is-dragging'); state.mapView.didDrag = false; });
$('zoom-in').addEventListener('click', () => zoomMap(0.75));
$('zoom-out').addEventListener('click', () => zoomMap(1.33));
$('zoom-reset').addEventListener('click', () => { const isRegional=state.data?.home_region==='active';if(isRegional){state.mapView.scope='city';TransitRegionMap.fitView($('route-map'),state.mapView,true);}else Object.assign(state.mapView,{x:0,y:0,w:1000,h:1000,homeRegion:undefined});renderMap(); });
$('home-map-scope')?.addEventListener('click',()=>{state.mapView.scope=state.mapView.scope==='network'?'city':'network';renderMap();});
window.addEventListener('resize', () => renderMap());

$('route-query-toggle').addEventListener('click', () => {
  state.routeQuery.active = !state.routeQuery.active;
  if (state.routeQuery.active) {
    state.routeQuery.origin = null;
    state.routeQuery.destination = null;
    state.routeQuery.result = null;
  }
  renderJourney();
  renderMap();
});
$('journey-date').addEventListener('change',calculateHomeJourney);
$('journey-time').addEventListener('change',calculateHomeJourney);
$('route-query-reset').addEventListener('click', () => {
  state.routeQuery.origin = null;
  state.routeQuery.destination = null;
  state.routeQuery.result = null;
  renderJourney();
  renderMap();
});

function showMessage(message, error = false) {
  $('action-message').textContent = message;
  $('action-message').style.color = error ? '#9a2222' : '#333';
}

function showHomeCityMessage(message, duration = 0) {
  clearTimeout(homeCityMessageTimer);
  homeCityMessageTimer = null;
  $('home-city-message').textContent = message;
  if (duration > 0) {
    homeCityMessageTimer = setTimeout(() => {
      $('home-city-message').textContent = '';
      homeCityMessageTimer = null;
    }, duration);
  }
}

$('line-select').addEventListener('change', async (event) => {
  state.lineId = event.target.value;
  state.stationId = selectedLine()?.stations.find((station) => !station.is_shape_point)?.id || null;
  renderStations(); renderMap(); await loadEta();
});
$('change-home-source').addEventListener('click',()=>{
  const data=state.data;
  if(!data||cityAction)return;
  const params=data.home_region==='active'
    ?new URLSearchParams({city_id:data.home_city_id})
    :new URLSearchParams({country:'CN',city:'北京'});
  location.assign('/explore?'+params);
});
$('home-city-select').addEventListener('change', async(event)=>{
  showHomeCityMessage('');
  try{await post('/api/home-region',{region_id:event.target.value});state.lineId=null;state.stationId=null;state.routeQuery={active:false,origin:null,destination:null,result:null};Object.assign(state.mapView,{x:0,y:0,w:1000,h:1000});await refresh();}
  catch(error){showMessage(error.message,true);await refresh();}
});
$('delete-home-city').addEventListener('click',async()=>{
  const select=$('home-city-select');
  if(select.value==='beijing'||cityAction)return;
  const cityId=select.value;
  const city=select.selectedOptions[0]?.textContent||'该城市';
  if(!window.confirm(`删除“${city}”的本地导入线路数据并切回北京？之后需要重新导入才能再次使用。`))return;
  showHomeCityMessage('');
  cityAction={kind:'delete',id:cityId};render();
  try{
    await post('/api/home-region/delete',{region_id:cityId});
    state.lineId=null;state.stationId=null;state.routeQuery={active:false,origin:null,destination:null,result:null};
    Object.assign(state.mapView,{x:0,y:0,w:1000,h:1000});
    showHomeCityMessage(`已删除${city}，已切回北京。`, 5000);
    await refresh();
  }catch(error){showHomeCityMessage(`删除失败：${error.message}`);}
  finally{cityAction=null;render();}
});
$('update-home-city').addEventListener('click',async()=>{
  const cityId=$('home-city-select').value;
  if(cityId==='beijing'||cityAction)return;
  const city=state.data.available_home_cities.find(item=>item.id===cityId);
  let api_key='';
  if(city?.auth_required){api_key=window.prompt('更新此城市需要运营机构的访问密钥，仅用于本次请求。')||'';if(!api_key)return;}
  cityAction={kind:'update',id:cityId};render();
  showHomeCityMessage(`正在更新${city?.name||'所选城市'}，成功后替换该城市的数据…`);
  try{
    await post('/api/home-region/update',{region_id:cityId,api_key});
    state.routeQuery={active:false,origin:null,destination:null,result:null};
    await refresh();
    showHomeCityMessage(`已更新${city?.name||'所选城市'}。`);
  }catch(error){showHomeCityMessage(`更新失败：${error.message}。原有线路仍可使用。`);if(error.quality_report){const link=document.createElement('a');link.href=`/health?report_id=${encodeURIComponent(error.quality_report.id)}`;link.textContent=' 查看本次失败报告';$('home-city-message').append(link);}}
  finally{cityAction=null;render();}
});
$('station-search').addEventListener('input', renderStations);
$('health-window').addEventListener('change', loadHealth);
$('health-line').addEventListener('change', loadHealth);
$('health-metric').addEventListener('change', loadHealth);
$('page-refresh').addEventListener('click', async () => {
  const button = $('page-refresh');
  if (button.disabled) return;
  button.disabled = true; button.textContent = '↻ 刷新中…';
  try { await refresh(); }
  finally { button.disabled = false; button.textContent = '↻ 刷新'; }
});
$('import-button').addEventListener('click', async () => {
  const file = $('data-file').files[0];
  if (!file) { showMessage('请先选择 JSON 或 CSV 文件。', true); return; }
  try {
    const result = await post('/api/import', { kind: $('import-kind').value, format: file.name.toLowerCase().endsWith('.csv') ? 'csv' : 'json', content: await file.text() });
    showMessage(result.kind === 'stations' ? `已导入 ${result.imported} 个站点。` : `接收 ${result.counts.accepted} 条；过期 ${result.counts.stale}、重复 ${result.counts.duplicate}、乱序 ${result.counts.out_of_order}、缺字段 ${result.counts.missing_fields}、无法匹配 ${result.counts.unmatched} 条。`);
    await refresh();
  } catch (error) { showMessage(error.message, true); }
});
$('save-source').addEventListener('click', async () => {
  try {
    await post('/api/source', { url: $('source-url').value.trim(), format: $('source-format').value });
    showMessage('数据源已保存，服务端每 60 秒采集一次。'); await refresh();
  } catch (error) { showMessage(error.message, true); }
});
$('demo-reset').addEventListener('click', async () => {
  try { await post('/api/demo/reset', {}); showMessage('已恢复演示数据。'); await refresh(); }
  catch (error) { showMessage(error.message, true); }
});

const currentPath = location.pathname.replace(/\/$/, '');
const isHealthPage = currentPath === '/health';
$('map-page').hidden = isHealthPage;
$('health-page').hidden = !isHealthPage;
document.querySelectorAll('[data-page-link]').forEach((link) => {
  const current = link.dataset.pageLink === (isHealthPage ? 'health' : 'map');
  if (current) link.setAttribute('aria-current', 'page');
  else link.removeAttribute('aria-current');
});
document.title = isHealthPage ? '数据健康度 · Transit Data Lab' : 'Transit Data Lab · 地铁观测台';

tickClock();
setInterval(tickClock, 1000);
refresh();
setInterval(refresh, 60_000);
