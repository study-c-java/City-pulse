(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' })[c]);
  const defaultMapRangeHint=$('region-map-range-hint').textContent;
  let active = null;
  let sources = [];
  let sourceRegion = null;
  let searchSequence = 0;
  let searchController = null;
  let searchProgress = null;
  let cityOptions=[], cityCountry='', cityLoadingCountry='', citySequence=0, cityController=null;
  let countryChoices=[], cityCountryCode='', countrySequence=0, countryController=null;
  let outlineSequence=0,outlineController=null,outlineBusy=false,outlineAction='',outlineMapCache=null;
  const cityOutlines=new Map();
  let outlinePreview=null;
  const outlineFailures=new Set();
  let pageVersion = 0, importSequence = 0, translationController = null;
  const pendingPosts = new Set();
  let rtTimer = null;
  let importingSource = false;
  let selectedStation = null;
  let sourcesExpanded = false;
  let routeOptions = new Map();
  let journeyOptions = [];
  let journeyIndexVersion = 0;
  const stationCollator = new Intl.Collator('zh-CN', {numeric:true,sensitivity:'base'});
  let journeyPath = null;
  let journeyRequestVersion = 0;
  let mapJourneyMode = false;
  const qualityViewer=ImportQuality.create($('region-import-report'));
  let translating = false;
  let cityBoundary = null, backgroundKey = '', backgroundCityKey = '', backgroundAppliedSignature = '', backgroundSequence = 0, backgroundTimer = null, backgroundController = null;
  const cityBackgroundCache = new Map();
  const regionMapView = { x:0, y:0, w:1000, h:650 };
  const resetRegionMapView=()=>{regionMapView.scope='city';TransitRegionMap.fitView($('region-map'),regionMapView,true);};
  let regionPan = null;
  let regionMapDidDrag = false;
  let regionMapRenderFrame = null;
  const post = async (url, body) => {
    const controller=new AbortController(),version=pageVersion;
    pendingPosts.add(controller);
    try{
      const response = await fetch(url, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body),signal:controller.signal });
      const data = await response.json();
      if(version!==pageVersion)throw new DOMException('页面已重置','AbortError');
      if (!response.ok) {const error=new Error(data.error||`请求失败 (${response.status})`);error.quality_report=data.quality_report;throw error;}
      return data;
    }finally{pendingPosts.delete(controller);}
  };
  function syncSearchProgress(){
    const node=$('region-search-progress');
    node.hidden=!searchProgress;
    const waitingForMap=searchProgress?.mapState==='loading';
    const sourceMessage=searchProgress?.sourceState==='ready'&&sources.length
      ?`已找到 ${sources.length} 个${waitingForMap?'，待地图加载结束后显示':'，可导入'}`
      :searchProgress?.sourceMessage;
    node.textContent=searchProgress?`数据源：${sourceMessage}；地图：${searchProgress.mapMessage}`:'';
    $('region-results').setAttribute('aria-busy',String(searchProgress?.sourceState==='loading'||waitingForMap));
  }
  function setOutlineSearchProgress(choice,message,mapState='loading'){
    if(searchProgress?.choiceId!==choice.id)return;
    const changed=searchProgress.mapState!==mapState;
    searchProgress.mapMessage=message;searchProgress.mapState=mapState;syncSearchProgress();
    if(changed)renderSources();
  }
  function clearSourceSearch(){
    searchProgress=null;syncSearchProgress();
    cancelOutlineOperation();
    const network=active||outlinePreview,selected=$('region-city').value;
    if(!selected||cityCountry!==$('region-country').value.trim()||(network&&network.region?.city_choice!==selected))clearRegionMap();
    importSequence++;if(rtTimer)clearInterval(rtTimer);rtTimer=null;
    searchSequence++;searchController?.abort();searchController=null;
    sources=[];sourceRegion=null;sourcesExpanded=false;renderSources();
    $('region-catalog-note').textContent='选择城市后显示对应数据源。';
  }
  function invalidateCityChoices(){
    citySequence++;cityController?.abort();cityController=null;
    cityOptions=[];cityCountry=cityLoadingCountry=cityCountryCode='';
    $('region-city').replaceChildren(new Option('先选择国家 / 地区',''));$('region-city').disabled=true;
    $('region-city-filter').value='';$('region-city-filter').disabled=true;
    $('region-search-submit').disabled=true;$('region-city-retry').hidden=true;
    $('region-city-status').textContent='选择国家后显示可选择的城市。';
    clearSourceSearch();
  }
  const cityTerm=value=>String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase().trim();
  async function loadCountryChoices(){
    countryController?.abort();
    const sequence=++countrySequence,controller=new AbortController();countryController=controller;
    const select=$('region-country'),status=$('region-country-status');
    $('region-country-retry').hidden=true;
    if(!countryChoices.length){select.disabled=true;select.replaceChildren(new Option('正在加载国家 / 地区…',''));}
    status.textContent='正在读取可查询的国家和地区…';
    const timer=setTimeout(()=>controller.abort(),30000);
    try{
      const response=await fetch('/api/regions/cities',{cache:'no-store',signal:controller.signal});
      const result=await response.json();if(sequence!==countrySequence)return;
      if(!response.ok)throw new Error(result.error||`请求失败 (${response.status})`);
      let chinese,english;try{chinese=new Intl.DisplayNames(['zh-CN'],{type:'region'});english=new Intl.DisplayNames(['en'],{type:'region'});}catch(error){}
      const choices=(result.countries||[]).filter(country=>/^[A-Z]{2}$/.test(country.code)&&country.city_count>0)
        .map(country=>({...country,name:country.name===country.code?(chinese?.of(country.code)||country.name):country.name,
          english:english?.of(country.code)||country.aliases?.[1]||country.code}));
      if(!choices.length)throw new Error('暂未取得可选择的国家，请重新加载目录。');
      choices.sort((a,b)=>stationCollator.compare(a.name,b.name));
      // Read the current selection after the request, so a reset cannot restore
      // the country that was selected before the directory refresh started.
      const previous=select.value,fragment=document.createDocumentFragment();
      fragment.append(new Option('请选择国家 / 地区',''));
      for(const country of choices){
        const distinctName=country.display_name&&country.display_name!==country.code?country.display_name:country.name;
        const codeHint=['MA','MC'].includes(country.code)?` · ${country.code}`:'';
        fragment.append(new Option(`${distinctName} / ${country.english}${codeHint} · ${country.city_count} 个城市或地区`,country.code));
      }
      countryChoices=choices;select.replaceChildren(fragment);select.disabled=false;
      if(choices.some(country=>country.code===previous))select.value=previous;
      else if(previous)invalidateCityChoices();
      status.textContent=`可选择 ${choices.length} 个国家 / 地区；选项来自交通目录及已配置的地区查询。`;
    }catch(error){
      if(sequence!==countrySequence)return;
      if(!countryChoices.length){select.replaceChildren(new Option('国家列表加载失败',''));select.disabled=true;}
      status.textContent=error.name==='AbortError'?'国家目录读取超时，请重新加载。':`国家目录更新失败：${error.message}`;
      $('region-country-retry').hidden=false;
    }finally{clearTimeout(timer);if(countryController===controller)countryController=null;}
  }
  function syncOutlineControls(){
    const selected=!!$('region-city').value&&cityCountry===$('region-country').value.trim();
    $('region-set-home').disabled=!selected&&!active;
    for(const id of ['region-outline-import','region-outline-upload','region-outline-file'])$(id).disabled=!selected||outlineBusy;
    $('region-outline-import').textContent=outlineBusy&&outlineAction==='import'?'正在导入轮廓…':'导入到路线图';
    $('region-outline-upload').textContent=outlineBusy&&outlineAction==='upload'?'正在读取轮廓…':'上传 GeoJSON 轮廓';
  }
  function cancelOutlineOperation(){
    if(outlineBusy&&searchProgress)setOutlineSearchProgress({id:searchProgress.choiceId},'已停止查找轮廓','cancelled');
    outlineSequence++;outlineController?.abort();outlineController=null;outlineBusy=false;outlineAction='';
    $('region-outline-file').value='';
    $('region-outline-status').textContent='首都、主要和常用城市加载详细区划，其他城市加载外轮廓；导入线路后按相同经纬度叠加。';
    syncOutlineControls();
  }
  function appendOutlineCredit(node,result){
    for(const source of result.sources?.length?result.sources:[result]){
      if(!source.attribution)continue;
      node.append(document.createTextNode(' · '));
      let url;try{url=new URL(source.source_url);}catch{}
      if(url&&['http:','https:'].includes(url.protocol)){
        const credit=document.createElement('a');credit.textContent=source.attribution;credit.href=url.href;credit.target='_blank';credit.rel='noopener';node.append(credit);
      }else node.append(document.createTextNode(source.attribution));
    }
  }
  function syncMapOutlineNote(){
    const network=active||outlinePreview,outline=cityOutlines.get(network?.region?.city_choice),note=$('region-map-outline-note');
    note.hidden=!outline;
    $('region-outline-remove').hidden=!outline;
    const status=$('region-map-outline-status');status.replaceChildren();
    if(!outline)return;
    const visible=TransitRegionMap.displayBackground(outline.geojson)?.features?.length;
    const coverage=active?TransitRegionMap.stationCoverage(outline.geojson,active):null;
    const districts=outline.district_count??outline.geojson.features.filter(feature=>!feature.properties?.outline).length;
    const scope=districts?`城市及 ${districts} 个${outline.region_kind||'区县等行政区'}边界`:'城市外轮廓';
    status.textContent=!active?`${outline.name} · ${scope} · 选择数据源后叠加线路`:!visible?`正在获取 ${outline.name} 城市地图。`:coverage&&coverage.ratio<.9?`已保留 ${outline.name} 的完整区域地图；轮廓内有 ${coverage.covered}/${coverage.total} 个${coverage.unit}，线路延伸至周边地区。`:`已叠加 ${outline.name} · ${scope} · 与线路共用经纬度坐标`;
    if(outline.status==='loading')status.append(document.createTextNode(outline.map_detail==='city'?' · 正在获取城市外轮廓…':' · 正在补充区县边界与名称…'));
    else if(outline.partial)status.append(document.createTextNode(` · ${outline.message||'内部行政区边界未完整取得，可重试补齐。'}`));
    if(outline.scope_note)status.append(document.createTextNode(` · ${outline.scope_note}`));
    appendOutlineCredit(status,outline);
  }
  async function applyCityOutline(choice,result){
    const bounds=result.geojson?.city_display_bounds||TransitRegionMap.outlineBounds(TransitRegionMap.displayBackground(result.geojson));
    if(!bounds)throw new Error('城市轮廓中没有有效的面边界。');
    if(active&&active.region?.city_choice!==choice.id)clearRegionMap();
    cityOutlines.set(choice.id,result);outlineMapCache=null;
    if(!active){
      if(outlinePreview?.region.city_choice!==choice.id||outlinePreview.outline!==result){
        outlinePreview={outline_preview:true,outline_bounds:bounds,outline:result,lines:[],region:{city_choice:choice.id,city:choice.name,country_code:choice.country_code,selection_country_code:cityCountryCode,region_group:choice.region_group||''}};
      }
      const mapKind=result.source==='rovaniemi_statfi_postal_2026'?'邮政区域地图':result.district_count>0?'城市分区地图':'城市轮廓地图';
      $('region-map-title').textContent=`${result.name} · ${mapKind}`;
      $('region-map').setAttribute('aria-label',`${result.name}${mapKind}`);
    }
    syncMapOutlineNote();await renderMap();
  }
  function prepareOutlinePreview(choice){
    const network=active||outlinePreview;
    if(network&&network.region?.city_choice!==choice.id)clearRegionMap();
    if(!active){
      $('region-map-title').textContent=`${choice.name} · 城市轮廓地图`;
      $('region-map').setAttribute('aria-label',`${choice.name}城市轮廓地图`);
    }
    if(!cityOutlines.has(choice.id)){
      $('region-map-outline-note').hidden=false;$('region-outline-remove').hidden=true;
      $('region-map-outline-status').textContent=`正在加载 ${choice.name} 的城市轮廓…`;
    }
  }
  function outlineMapBackground(){
    const outline=cityOutlines.get(active?.region?.city_choice);
    if(!outline)return cityBoundary;
    if(outlineMapCache?.base===cityBoundary&&outlineMapCache.outline===outline&&outlineMapCache.network===active)return outlineMapCache.value;
    const featureKey=f=>JSON.stringify(f.geometry);
    const features=[...(cityBoundary?.features||[])],keys=new Set(features.map(featureKey));
    // Preserve the complete selected-city map while importing and while the
    // surrounding background loads. Only the additional surroundings are scoped.
    for(const feature of outline.geojson.features||[])if(!keys.has(featureKey(feature))){features.push(feature);keys.add(featureKey(feature));}
    const value={...cityBoundary,type:'FeatureCollection',features,preserve_city_map:true,
      allow_full_background:outline.geojson.allow_full_background||cityBoundary?.allow_full_background,
      keep_city_outline:outline.geojson.keep_city_outline||cityBoundary?.keep_city_outline,
      label_points:outline.geojson.label_points||cityBoundary?.label_points||[],
      city_display_bounds:outline.geojson.city_display_bounds||TransitRegionMap.outlineBounds(TransitRegionMap.displayBackground(outline.geojson))};
    if(active?.region?.country_code==='BM'&&outline.geojson.features.some(f=>f.properties?.background_land))value.features=outline.geojson.features;
    outlineMapCache={base:cityBoundary,outline,network:active,value};return value;
  }
  async function loadCityOutline({auto=false}={}){
    const choice=cityOptions.find(item=>item.id===$('region-city').value);
    if(!choice||outlineBusy||cityCountry!==$('region-country').value.trim())return;
    prepareOutlinePreview(choice);
    const sequence=++outlineSequence,controller=new AbortController();
    outlineController=controller;outlineBusy=true;outlineAction='import';syncOutlineControls();
    const status=$('region-outline-status'),params=new URLSearchParams({country:cityCountryCode,city_choice:choice.id});
    if(outlineFailures.has(choice.id))params.set('retry','1');
    const stillCurrent=()=>sequence===outlineSequence&&$('region-city').value===choice.id;
    const timer=setTimeout(()=>controller.abort(),150000);
    status.textContent=`正在获取 ${choice.name} 的真实行政区轮廓…`;
    setOutlineSearchProgress(choice,choice.map_detail==='city'?'正在寻找城市外轮廓…':'正在寻找城市及区县边界与名称…');
    try{
      let result=auto?cityOutlines.get(choice.id):null;
      if(result?.status==='loading'||result?.partial)result=null;
      let previewSignature='';
      while(!result&&stillCurrent()){
        const response=await fetch(`/api/regions/outline?${params}`,{cache:'no-store',signal:controller.signal});
        params.delete('retry');
        result=await response.json();if(!stillCurrent())return;
        if(!response.ok)throw new Error(result.error||`请求失败 (${response.status})`);
        if(result.status==='ready'&&result.geojson?.features?.length)break;
        if(result.status!=='loading')throw new Error(result.message||'暂无可导入的城市轮廓');
        if(result.geojson?.features?.length){
          const signature=JSON.stringify([result.stage,result.fetched_at,result.geojson.features.length]);
          if(signature!==previewSignature){await applyCityOutline(choice,result);previewSignature=signature;if(!stillCurrent())return;}
        }
        status.textContent=result.message||'正在获取城市轮廓…';
        setOutlineSearchProgress(choice,result.geojson?.features?.length&&choice.map_detail!=='city'?'轮廓已显示，正在补充区县边界与名称…':status.textContent);
        if(!cityOutlines.has(choice.id))$('region-map-outline-status').textContent=status.textContent;
        result=null;
        await new Promise(resolve=>setTimeout(resolve,2000));
      }
      if(!stillCurrent())return;
      if(result.partial)outlineFailures.add(choice.id);else outlineFailures.delete(choice.id);
      await applyCityOutline(choice,result);
      if(!stillCurrent())return;
      const applied=active?.region?.city_choice===choice.id;
      status.textContent=applied?`${result.name}轮廓已导入路线图。`:`${result.name}轮廓已在右侧显示；选择数据源后叠加线路。`;
      if(result.partial)status.append(document.createTextNode(` ${result.message||'区县边界未完整取得，可重试。'}`));
      if(result.scope_note)status.append(document.createTextNode(` ${result.scope_note}`));
      const districts=result.district_count??result.geojson.features.filter(feature=>!feature.properties?.outline).length;
      setOutlineSearchProgress(choice,result.partial?'已显示轮廓，部分区划暂不可用，可重试':districts?`已加载轮廓及 ${districts} 个区域边界`:'城市外轮廓已加载','ready');
      appendOutlineCredit(status,result);
    }catch(error){if(stillCurrent()){
      outlineFailures.add(choice.id);status.textContent=error.name==='AbortError'?'轮廓获取超时，点击“导入到路线图”可重试。':`轮廓获取失败：${error.message}`;
      setOutlineSearchProgress(choice,status.textContent,'error');
      const previous=cityOutlines.get(choice.id);
      if(previous?.status==='loading'){
        await applyCityOutline(choice,{...previous,status:'ready',partial:true,message:'区县边界未完成加载，保留已显示轮廓；可点击“导入到路线图”重试。'});
      }else if(!previous){$('region-map-outline-note').hidden=false;$('region-outline-remove').hidden=true;$('region-map-outline-status').textContent=status.textContent;}
    }}
    finally{clearTimeout(timer);if(sequence===outlineSequence){outlineController=null;outlineBusy=false;outlineAction='';syncOutlineControls();}}
  }
  function parseOutlineFile(data,choice,fileName){
    const crs=data?.crs?.properties?.name||data?.coordinate_system;
    if(crs&&!/^(?:WGS84|EPSG:4326|urn:ogc:def:crs:EPSG::4326|urn:ogc:def:crs:OGC:1\.3:CRS84|CRS84)$/i.test(crs))throw new Error('坐标系必须为 WGS84（EPSG:4326），请先转换文件。');
    const input=data?.type==='FeatureCollection'?data.features:data?.type==='Feature'?[data]:['Polygon','MultiPolygon'].includes(data?.type)?[{type:'Feature',geometry:data}]:null;
    if(!Array.isArray(input)||!input.length||input.length>500)throw new Error('请选择包含 1–500 个面边界的 GeoJSON 文件。');
    let points=0,west=Infinity,south=Infinity,east=-Infinity,north=-Infinity;
    const features=input.map((feature,index)=>{
      const geometry=feature?.geometry;
      if(!['Polygon','MultiPolygon'].includes(geometry?.type))throw new Error(`第 ${index+1} 个边界不是 Polygon / MultiPolygon。`);
      const polygons=geometry.type==='Polygon'?[geometry.coordinates]:geometry.coordinates;
      if(!Array.isArray(polygons)||!polygons.length)throw new Error('文件包含空多边形。');
      for(const polygon of polygons){
        if(!Array.isArray(polygon)||!polygon.length)throw new Error('文件包含空多边形环。');
        for(const ring of polygon){
          if(!Array.isArray(ring)||ring.length<4)throw new Error('边界环至少需要 4 个坐标且首尾闭合。');
          for(const point of ring){
            if(++points>100000)throw new Error('边界超过 10 万个坐标点，请简化文件后导入。');
            if(!Array.isArray(point)||point.length<2||!Number.isFinite(point[0])||!Number.isFinite(point[1])||Math.abs(point[0])>180||Math.abs(point[1])>90)throw new Error('存在无效经纬度；坐标顺序应为 [经度, 纬度]。');
            west=Math.min(west,point[0]);south=Math.min(south,point[1]);east=Math.max(east,point[0]);north=Math.max(north,point[1]);
          }
          const first=ring[0],last=ring[ring.length-1];
          if(first[0]!==last[0]||first[1]!==last[1])throw new Error('边界环未闭合，请修复 GeoJSON 后导入。');
        }
      }
      const properties=feature.properties||{},name=properties['name:zh']||properties.name||properties.N03_004||choice.name;
      return {type:'Feature',id:`uploaded-${index}`,properties:{name:String(name).slice(0,200),outline:input.length===1},geometry};
    });
    if(west>=east||south>=north)throw new Error('文件没有有效的面边界范围。');
    const bounds=choice.bounds;
    if(bounds?.length===4&&(west>bounds[2]||east<bounds[0]||south>bounds[3]||north<bounds[1]))throw new Error('文件范围与所选城市不相交，请选择对应城市或检查坐标系。');
    const metadata=data.metadata||{},code=metadata.country_code;
    if(code&&![choice.country_code,cityCountryCode].includes(String(code).toUpperCase()))throw new Error('文件地区代码与所选城市不一致，请选择对应城市。');
    return {name:choice.name,geojson:{type:'FeatureCollection',features},attribution:String(metadata.attribution||`本地文件：${fileName}`).slice(0,300),source_url:metadata.source_url||''};
  }
  async function uploadCityOutline(){
    const file=$('region-outline-file').files?.[0],choice=cityOptions.find(item=>item.id===$('region-city').value);
    if(!file||!choice||outlineBusy||cityCountry!==$('region-country').value.trim())return;
    const sequence=++outlineSequence,stillCurrent=()=>sequence===outlineSequence&&$('region-city').value===choice.id;
    outlineBusy=true;outlineAction='upload';syncOutlineControls();
    const status=$('region-outline-status');status.textContent='正在读取并检查 GeoJSON 轮廓…';
    setOutlineSearchProgress(choice,status.textContent);
    try{
      if(file.size>8*1024*1024)throw new Error('文件大于 8 MB，请先简化边界。');
      const content=await file.text();if(!stillCurrent())return;
      let data;try{data=JSON.parse(content.replace(/^\uFEFF/,''));}catch{throw new Error('文件不是有效的 GeoJSON，请上传 .geojson 或 .json 文件。');}
      const result=parseOutlineFile(data,choice,file.name);
      await applyCityOutline(choice,result);if(!stillCurrent())return;
      status.textContent=active?.region?.city_choice===choice.id?`${choice.name}轮廓已导入路线图。`:`${choice.name}轮廓已在右侧显示；选择数据源后叠加线路。`;
      setOutlineSearchProgress(choice,'上传轮廓已加载','ready');
    }catch(error){if(stillCurrent()){
      status.textContent=`轮廓导入失败：${error.message}`;
      setOutlineSearchProgress(choice,status.textContent,'error');
    }}
    finally{if(sequence===outlineSequence){outlineBusy=false;outlineAction='';$('region-outline-file').value='';syncOutlineControls();}}
  }
  function renderCityChoices(){
    const select=$('region-city'),previous=select.value,term=cityTerm($('region-city-filter').value);
    const matches=cityOptions.filter(item=>cityTerm([item.name,item.subdivision,item.region_group,...(item.aliases||[])].join(' ')).includes(term));
    const fragment=document.createDocumentFragment();fragment.append(new Option(matches.length?'请选择城市 / 地区':'没有匹配的城市',''));
    for(const [detail,title,regionGroup] of [['districts','首都、主要和常用城市',''],['city','其他城市与地区',''],[null,'香港特别行政区','香港特别行政区'],[null,'澳门特别行政区','澳门特别行政区'],[null,'台湾地区','台湾地区']]){
      const group=document.createElement('optgroup');group.label=title;
      for(const item of matches.filter(item=>regionGroup?item.region_group===regionGroup:!item.region_group&&(item.map_detail||(item.profile?'districts':'city'))===detail)){
        // Gazetteer suffixes such as La Paz3 disambiguate internal records;
        // they are not names to show in the city picker.
        const english=(item.aliases||[]).find(name=>/^[a-zA-Z]/.test(name)&&name!==item.name&&!/\d$/.test(name));
        const name=item.name+(english?` / ${english}`:'')+(item.region_group?` · ${item.region_group}`:'')+(item.subdivision?` · ${item.subdivision}`:'');
        const type=item.catalog_records?`${item.catalog_records} 条目录记录`:'可查询地区数据源';
        group.append(new Option(`${name} · ${item.map_priority_label||''} · ${item.map_detail_label||'城市地图'} · ${type}`,item.id));
      }
      if(group.childElementCount)fragment.append(group);
    }
    select.replaceChildren(fragment);select.disabled=!matches.length;
    if(matches.some(item=>item.id===previous))select.value=previous;
    else if(previous)clearSourceSearch();
    $('region-search-submit').disabled=!select.value;
    syncOutlineControls();
    const detailed=cityOptions.filter(item=>item.map_detail==='districts').length;
    $('region-city-status').textContent=term?`筛选结果 ${matches.length} / ${cityOptions.length} 个城市或地区。`:`可选择 ${cityOptions.length} 个城市 / 地区；${detailed} 个首都、主要或常用城市优先加载区县等详细地图，其他城市显示外轮廓。`;
  }
  async function loadCityChoices(force=false){
    const country=$('region-country').value.trim();
    if(!country)return;
    if(!force&&cityController&&cityLoadingCountry===country)return;
    if(!force&&country===cityCountry&&cityOptions.length)return;
    cityController?.abort();const sequence=++citySequence,controller=new AbortController();cityController=controller;cityLoadingCountry=country;
    const selected=force?$('region-city').value:'';
    clearSourceSearch();
    $('region-city').disabled=true;$('region-city-filter').disabled=true;$('region-search-submit').disabled=true;
    $('region-city').replaceChildren(new Option('正在加载城市列表…',''));
    syncOutlineControls();
    $('region-city-status').textContent='正在读取该国家的城市和地区目录…';$('region-city-retry').hidden=true;
    const timer=setTimeout(()=>controller.abort(),30000);
    try{
      const response=await fetch(`/api/regions/cities?${new URLSearchParams({country})}`,{cache:'no-store',signal:controller.signal});
      const result=await response.json();if(sequence!==citySequence)return;
      if(!response.ok)throw new Error(result.error||`请求失败 (${response.status})`);
      cityCountry=country;cityCountryCode=result.country_code;cityOptions=result.cities||[];
      $('region-city-filter').disabled=!cityOptions.length;
      renderCityChoices();
      if(!cityOptions.length){$('region-city').replaceChildren(new Option('暂无已收录城市',''));$('region-city-status').textContent='该国家暂无已收录的城市或地区。可以重新加载目录，或选择其他国家。';$('region-city-retry').hidden=false;}
      else if(selected&&Array.from($('region-city').options).some(option=>option.value===selected)){$('region-city').value=selected;$('region-search-submit').disabled=false;syncOutlineControls();}
    }catch(error){
      if(sequence!==citySequence)return;
      cityOptions=[];cityCountry='';$('region-city').replaceChildren(new Option('城市列表加载失败',''));
      $('region-city-status').textContent=error.name==='AbortError'?'城市目录读取超时，请重新加载。':error.message;
      $('region-city-retry').hidden=false;
    }finally{clearTimeout(timer);if(cityController===controller){cityController=null;cityLoadingCountry='';}}
  }
  async function search() {
    const sequence=++searchSequence;
    if(searchController)searchController.abort();
    const controller=new AbortController();searchController=controller;
    const country=$('region-country').value.trim(),choice=cityOptions.find(item=>item.id===$('region-city').value),city=choice?.name;
    if(!country||!city||country!==cityCountry){
      searchController=null;searchProgress=null;syncSearchProgress();
      sources=[];sourceRegion=null;sourcesExpanded=false;renderSources();
      $('region-catalog-note').textContent='先选择国家，再从列表中选择城市。';
      return;
    }
    searchProgress={choiceId:choice.id,city,sourceState:'loading',sourceMessage:'正在寻找可用数据源…',mapState:'loading',mapMessage:outlineBusy?$('region-outline-status').textContent:'正在寻找城市轮廓…'};
    sources=[];sourceRegion=null;sourcesExpanded=false;
    $('region-catalog-note').textContent='数据源与地图正在同时查找，地图加载结束后显示数据源列表。';
    syncSearchProgress();renderSources();
    $('region-status').textContent = '正在检索该地区可用数据源…';
    // The outline request is independent of directory search and transit import.
    // A slow or failed catalog must not prevent the city preview from appearing.
    const params = new URLSearchParams({ country:cityCountryCode, city, city_choice:choice.id });
    try {
      const sourceRequest=fetch(`/api/regions/search?${params}`, {cache:'no-store',signal:controller.signal});
      loadCityOutline({auto:true});
      const response=await sourceRequest;
      const result=await response.json();
      if(sequence!==searchSequence)return;
      if(!response.ok)throw new Error(result.error||`请求失败 (${response.status})`);
      sourceRegion = result.region;
      sources = (result.sources || []).map(source=>({...source}));
      // A small overlapping suburban feed must not outrank a city network.
      const bounds=sourceRegion?.bbox;
      const center=bounds?.length===4?[(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2]:null;
      const coversCenter=source=>center&&source.bbox?.length===4&&source.bbox[0]<=center[0]&&source.bbox[2]>=center[0]&&source.bbox[1]<=center[1]&&source.bbox[3]>=center[1];
      const rank=source=>source.featured?0:/城市名称|运营机构名称|城市专用|^名称$/.test(source.match_basis||'')?0:source.kind==='osm'?1:coversCenter(source)?2:3;
      for(const source of sources)if(source.kind!=='osm'&&source.bbox?.length===4&&center&&!coversCenter(source)&&rank(source)===3)source.coverage_warning='周边数据源：覆盖范围仅与城市搜索范围相交，不代表该城市全网。';
      sources.sort((a,b)=>(a.kind==='gtfs_rt')-(b.kind==='gtfs_rt')||rank(a)-rank(b));
      sourcesExpanded = false;
      $('region-catalog-note').textContent = result.catalog;
      searchProgress.sourceState='ready';searchProgress.sourceMessage=sources.length?`已找到 ${sources.length} 个`:'查找完成，暂未找到可用数据源';
      syncSearchProgress();
      $('region-status').textContent = `${result.region?.country || ''} ${result.region?.city || ''} · ${result.region?.country_code || ''} · ${result.region?.boundary || '目录范围'}`;
      renderSources();
    } catch (error) { if(sequence===searchSequence){
      sources=[];sourceRegion=null;
      searchProgress.sourceState='error';searchProgress.sourceMessage=`查找失败：${error.message}，可重新搜索`;
      $('region-catalog-note').textContent='数据源查找失败，可重新搜索；地图加载独立进行。';
      syncSearchProgress();renderSources();$('region-status').textContent = `搜索失败：${error.message}`;
    } }
    finally{if(searchController===controller)searchController=null;}
  }
  function syncClearSourceButton(){
    const button=$('region-clear-source');
    button.hidden=!active&&$('region-realtime').hidden;
    button.disabled=importingSource;
  }
  function clearCurrentSource(){
    if(importingSource||(!active&&$('region-realtime').hidden))return;
    const choice=cityOptions.find(item=>item.id===$('region-city').value);
    const outline=cityOutlines.get(choice?.id);
    clearRegionMap();
    syncOutlineControls();
    $('region-status').textContent='已清除当前数据源，可从左侧重新导入。';
    const nextControl=$('region-results').querySelector('.region-select:not(:disabled)')||$('region-search-submit');
    nextControl.focus({preventScroll:true});
    if(outline)applyCityOutline(choice,outline);
    else if(choice)loadCityOutline({auto:true});
  }
  function clearRegionMap(){
    $('region-map-scope').hidden=true;
    importSequence++;
    for(const controller of pendingPosts)controller.abort();
    pendingPosts.clear();translationController?.abort();translationController=null;translating=false;
    if(rtTimer)clearInterval(rtTimer);rtTimer=null;
    backgroundSequence++;clearTimeout(backgroundTimer);backgroundTimer=null;
    backgroundController?.abort();backgroundController=null;
    backgroundKey=backgroundCityKey=backgroundAppliedSignature='';cityBoundary=null;
    outlinePreview=null;outlineMapCache=null;
    journeyRequestVersion++;journeyIndexVersion++;
    active=null;selectedStation=null;journeyPath=null;mapJourneyMode=false;
    routeOptions=new Map();journeyOptions=[];
    if(regionMapRenderFrame!==null)cancelAnimationFrame(regionMapRenderFrame);
    regionMapRenderFrame=null;
    const svg=$('region-map'),wrapper=svg.parentElement;
    if(regionPan&&wrapper.hasPointerCapture(regionPan.pointerId))wrapper.releasePointerCapture(regionPan.pointerId);
    regionPan=null;regionMapDidDrag=false;
    resetRegionMapView();
    regionMapRenderer.clear();svg.setAttribute('viewBox','0 0 1000 650');svg.setAttribute('aria-label','等待导入地区的公共交通线路图');svg.style.cursor='default';
    $('region-map-title').textContent='地区线路图';
    $('region-map-range-hint').textContent=defaultMapRangeHint;
    $('region-line-select').replaceChildren(new Option('等待导入数据',''));
    $('region-line-select').disabled=true;
    $('region-translate').disabled=true;$('region-translate').textContent='翻译当前线路';
    $('region-set-home').disabled=true;$('region-set-home').textContent='将此数据源设为常驻城市';
    for(const id of ['region-map-source','region-background-status','region-map-outline-status','region-translation-status','region-capabilities','region-realtime'])$(id).replaceChildren();
    for(const id of ['region-map-source','region-background-note','region-map-outline-note','region-background-retry','region-realtime'])$(id).hidden=true;
    for(const which of ['origin','destination']){
      $(`region-${which}`).replaceChildren(new Option('先导入交通数据',''));$(`region-${which}`).disabled=true;
      $(`region-${which}-search`).value='';$(`region-${which}-search`).disabled=true;
      $(`region-${which}-count`).textContent='';
    }
    for(const id of ['region-journey-date','region-journey-time']){$(id).value='';$(id).disabled=true;$(id).dataset.city='';}
    $('region-journey-time-hint').textContent='';$('region-route-button').disabled=true;
    syncMapJourneyMode();
    $('region-query-prompt').textContent='默认点击站点只显示站名；开启两站查询后，点选两站计算路线。';
    $('region-route-result').textContent='选定数据源后选择起点和终点。';
    $('region-disclaimer').textContent='选择数据源后显示数据覆盖与能力说明。';
    qualityViewer.load();$('region-import-report').hidden=true;
    syncClearSourceButton();
  }
  function resetRegionSearch(){
    pageVersion++;searchSequence++;
    searchController?.abort();searchController=null;
    $('region-country').value='';$('region-city').value='';
    invalidateCityChoices();
    sources=[];sourceRegion=null;sourcesExpanded=false;
    clearRegionMap();cityOutlines.clear();
    $('page-refresh').disabled=false;$('page-refresh').textContent='↻ 刷新';
    renderSources();
    $('region-catalog-note').textContent='搜索已重置，选择国家后选择城市。';
    $('region-status').textContent='选择国家后选择城市，再导入数据源。';
    $('region-country').focus();
  }
  async function loadActive(){
    // Reload only the network explicitly imported during this page visit.
    if(!active)return;
    const current=active;
    const response=await fetch(`/api/regions/active?${new URLSearchParams({city_id:current.city_id})}`,{cache:'no-store'});
    if(!response.ok)throw new Error(`请求失败 (${response.status})`);
    const data=await response.json();
    // A saved city can be reimported with a corrected source while this tab is
    // open. Refresh the map even when that source changed.
    if(active===current&&data.city_id===current.city_id&&data.lines?.length)await draw(data);
  }
  async function refreshPage(){
    const version=pageVersion;
    const button=$('page-refresh');
    if(button.disabled)return;
    button.disabled=true;button.textContent='↻ 刷新中…';
    try{
      const [stateResult]=await Promise.all([fetch('/api/state',{cache:'no-store'}),(async()=>{await loadCountryChoices();if(version!==pageVersion)return;if($('region-country').value.trim())await loadCityChoices(true);if(version===pageVersion&&$('region-city').value)await search();})(),loadActive()]);
      if(version!==pageVersion)return;
      if(!stateResult.ok)throw new Error(`请求失败 (${stateResult.status})`);
      const state=await stateResult.json();
      $('region-home-link').textContent=`${state.home_city||'北京'}${state.home_region==='active'?'交通':'地铁'}`;
    }catch(error){if(version===pageVersion)$('region-status').textContent=`刷新失败：${error.message}`;}
    finally{if(version===pageVersion){button.disabled=false;button.textContent='↻ 刷新';}}
  }
  function renderSources(){
    if(searchProgress?.mapState==='loading'){
      $('region-results').replaceChildren();$('region-results').classList.remove('has-sources');
      $('region-more-sources').hidden=true;$('region-more-sources').setAttribute('aria-expanded','false');
      return;
    }
    const visible=sourcesExpanded?sources:sources.slice(0,2);
    $('region-results').classList.toggle('has-sources',visible.length>0);
    $('region-results').scrollTop=0;
    if(!visible.length){
      $('region-results').replaceChildren();
      if(searchProgress?.sourceState==='loading'){
        const loading=document.createElement('div');loading.className='region-empty';
        loading.textContent=`正在寻找 ${searchProgress.city} 的可用数据源…`;
        $('region-results').append(loading);
      }else if(searchProgress?.sourceState==='ready'){
        const empty=document.createElement('div');empty.className='region-empty';
        empty.textContent='暂未找到可用的线路数据源。可继续查看城市地图，或仅将城市地图设为常驻；详细原因见上方数据源说明。';
        $('region-results').append(empty);
      }
      $('region-more-sources').hidden=true;
      $('region-more-sources').setAttribute('aria-expanded','false');
      return;
    }
    $('region-results').innerHTML = visible.length ? visible.map((source) => `<article class="region-source"><div class="region-source-top"><div><span class="region-type">${esc(source.kind === 'osm' ? 'OSM 备选' : source.kind==='gtfs_rt'?'GTFS REALTIME':source.kind==='openmetro'?'JSON 地铁网络':source.kind==='mobilibus'?'JSON 线路与站点':'GTFS 静态')}</span><h3>${esc(source.name)}</h3><p class="region-provider">${esc(source.provider)}</p></div><button class="button ${source.kind==='osm'?'outline':'dark'} region-select" data-source="${esc(source.id)}">${source.kind==='gtfs_rt'?(source.auth_required?'配置密钥':'读取实时更新'):source.auth_required?'需要密钥':'导入并绘图'}</button></div><dl><div><dt>来源目录</dt><dd>${esc((source.registries||[]).join(" / ")||source.provider)}</dd></div><div><dt>匹配依据</dt><dd>${esc(source.match_basis||"城市专用数据源")}</dd></div><div><dt>覆盖范围</dt><dd>${esc(source.coverage)}</dd></div><div><dt>数据类型</dt><dd>${source.types.map(esc).join(' · ')}</dd></div><div><dt>更新时间</dt><dd>${esc(source.updated)}</dd></div><div><dt>许可</dt><dd>${esc(source.license)}</dd></div></dl>${source.coverage_warning?`<p class="region-source-warning">${esc(source.coverage_warning)}</p>`:''}${source.rt?`<p class="region-rt-note">实时数据：${esc(source.rt)}</p>`:''}</article>`).join('') : '<div class="region-empty">暂未匹配到该地区的活动 GTFS 数据源；将同时提供 OSM 线路关系备选。</div>';
    const more=$('region-more-sources'); more.hidden=sources.length<=2; more.textContent=sourcesExpanded?'收起数据源':`点击查看更多（还有 ${sources.length-2} 个）`;
    more.setAttribute('aria-expanded',String(sourcesExpanded));
    $('region-results').querySelectorAll('.region-select').forEach((button) => {
      button.disabled=importingSource;
      button.addEventListener('click', () => select(button.dataset.source));
    });
  }
  async function select(sourceId) {
    const source = sources.find((item) => item.id === sourceId);
    if(!source||importingSource)return;
    const version=pageVersion,sequence=++importSequence;
    let api_key = '';
    if (source?.auth_required) {
      api_key = window.prompt(source.auth_prompt||'该数据源需要访问密钥。密钥仅用于当前会话请求，不会写入目录数据。') || '';
      if (!api_key) return;
    }
    if(rtTimer)clearInterval(rtTimer);rtTimer=null;
    importingSource=true;
    syncClearSourceButton();
    $('region-status').textContent = `正在下载并解析 ${source?.name || '数据源'}…`;
    $('region-results').querySelectorAll('button').forEach((button) => { button.disabled = true; });
    try {
      if(source?.kind==='gtfs_rt') {
        const rt=await post('/api/regions/realtime',{source_id:sourceId,api_key});
        if(version!==pageVersion||sequence!==importSequence)return;
        showRealtime(rt);rtTimer=setInterval(async()=>{
          if(version!==pageVersion||sequence!==importSequence)return;
          try{const rt=await post('/api/regions/realtime',{source_id:sourceId,api_key});if(version===pageVersion&&sequence===importSequence)showRealtime(rt);}
          catch(error){if(version===pageVersion&&sequence===importSequence)$('region-status').textContent=`实时刷新失败：${error.message}`;}
        },60000);
      } else {
        const network=await post('/api/regions/select', { source_id:sourceId, api_key, country:sourceRegion?.country_code, city:sourceRegion?.city,city_choice:sourceRegion?.city_choice });
        if(version!==pageVersion||sequence!==importSequence)return;
        network.source={...network.source,coverage_warning:network.source?.coverage_warning||source?.coverage_warning};
        await draw(network);
      }
    }
    catch (error) { if(version!==pageVersion||sequence!==importSequence)return;$('region-status').textContent = active?`所选数据源导入失败：${error.message}。当前地图仍显示 ${active.source?.name||'此前导入的数据源'}。`:`导入失败：${error.message}`;if(error.quality_report){$('region-import-report').hidden=false;qualityViewer.load({report_id:error.quality_report.id});} }
    finally {
      importingSource=false;
      syncClearSourceButton();
      $('region-results').querySelectorAll('.region-select').forEach(button=>{button.disabled=false;});
    }
  }
  function showRealtime(data) {
    const vehicles=data.vehicles||[], arrivals=data.arrivals||[];
    $('region-realtime').hidden=false;
    syncClearSourceButton();
    $('region-realtime').innerHTML=`<div class="region-rt-heading"><strong>GTFS Realtime · ${esc(data.source_name)}</strong><span>更新 ${esc(data.fetched_at||'')}</span></div><p>车辆位置 ${vehicles.length} 条 · 到站更新 ${arrivals.length} 条</p>${vehicles.length?`<ul>${vehicles.slice(0,20).map(entity=>{const v=entity.vehicle||{};return `<li>${esc(v.label||v.vehicle_id||entity.id||'车辆')} · ${esc(v.stop_id||'位置更新')} ${v.position?.lat?`· ${Number(v.position.lat).toFixed(4)}, ${Number(v.position.lon).toFixed(4)}`:''}</li>`;}).join('')}</ul>`:''}${arrivals.length?`<ul>${arrivals.slice(0,20).map(entity=>{const t=entity.trip_update||{};return (t.stops||[]).map(s=>`<li>行程 ${esc(t.trip_id||'--')} · 站点 ${esc(s.stop_id||'--')} · ${s.arrival_timestamp?new Date(s.arrival_timestamp*1000).toLocaleTimeString():''}</li>`).join('');}).join('')}</ul>`:''}${!vehicles.length&&!arrivals.length?'<p>当前数据包没有车辆或到站实体。</p>':''}`;
    $('region-status').textContent=`实时数据读取成功 · feed 时间戳 ${data.feed_timestamp?new Date(data.feed_timestamp*1000).toLocaleString():'未提供'}`;
  }
  const selectedMapLines=TransitMapViews.select;
  async function draw(data) {
    TransitMapColors.prepare(data.lines||[]);
    const cityChoice=cityOptions.find(item=>item.id===data.region?.city_choice);
    if(cityChoice?.profile&&cityChoice.bounds)data.region.selected_city_bounds=cityChoice.bounds;
    if(active!==data){resetRegionMapView();selectedStation=null;journeyPath=null;mapJourneyMode=false;journeyRequestVersion++;}
    active = data;
    syncClearSourceButton();
    outlinePreview=null;
    syncMapOutlineNote();
    loadRegionBackground(data.region);
    $('region-import-report').hidden=false;
    qualityViewer.load(data.quality_report_id?{report_id:data.quality_report_id}:{city_id:data.city_id});
    TransitJourney.initialize($('region-journey-date'),$('region-journey-time'),$('region-journey-time-hint'),data.routing_info,data.city_id,data.source?.kind);
    const lines = data.lines || [];
    const lineCount=new Set(lines.map(line=>line.physical_line_id||line.route_id||line.id)).size;
    const lineSummary=lineCount===lines.length?`${lineCount} 条线路`:`${lineCount} 条线路 · ${lines.length} 个方向 / 支线`;
    const railOnly=data.transport_summary?.length===1&&data.transport_summary[0].mode==='train';
    const luas=data.source?.transit_system==='luas';
    const canberra=data.source?.transit_system==='canberra_light_rail';
    const defaultRail=data.source?.default_transport_mode==='train';
    $('region-map-title').textContent = `${data.region?.city || '地区'} · ${canberra?'轻轨1号线':luas?'LUAS 轻轨':railOnly?'铁路':'所选数据源'}线路图`;
    $('region-map-range-hint').textContent=luas
      ?'默认显示LUAS完整红线、绿线及支线，市界外终点也包含在内。站点圆圈保持适中大小，放大可查看完整站点。'
      :canberra?'默认保留完整堪培拉区域地图并叠加轻轨1号线（14站）；X1、X2为同一主线的区间服务。可放大查看站名，或点击“查看完整线路”聚焦线路。':data.source?.fit_complete_urban_network?'默认显示完整市内交通线路，包含邻近地区终点与支线。站点圆圈保持适中大小，放大可查看完整站点。':defaultMapRangeHint;
    const sourceNote=$('region-map-source');
    sourceNote.hidden=false;
    sourceNote.textContent=`当前绘制：${data.source?.name||'所选数据源'}。覆盖范围：${data.source?.coverage||'以实际线路与站点为准'}。${data.source?.coverage_warning||'仅显示该数据源提供的线路，不代表城市全部公共交通。'}`;
    if(data.transport_note)sourceNote.textContent+=` ${defaultRail?'完整数据包交通类型（默认视图仅铁路）':'交通类型'}：${data.transport_note}`;
    $('region-map').setAttribute('aria-label',`${data.region?.city||'地区'}公共交通线路图`);
    const calgary=TransitMapViews.isCalgaryTransit(data);
    const quebecRtc=TransitMapViews.isQuebecRtc(data);
    const stJohns=TransitMapViews.isStJohnsMetrobus(data);
    const groupedView=calgary||quebecRtc||stJohns||data.source?.bogota_core_overview||defaultRail||data.source?.default_route_groups||data.source?.copenhagen_overview||data.source?.berlin_overview||data.source?.cologne_overview||data.source?.mannheim_overview||data.source?.hamburg_overview||data.source?.paris_rail_overview||data.source?.amiens_overview||data.source?.lille_rail_overview||data.source?.lyon_rail_overview||data.source?.marseille_rail_overview||data.source?.metz_mettis_overview||data.source?.nantes_core_overview||data.source?.strasbourg_tram_overview||data.source?.manila_rail_overview||data.source?.helsinki_rail_overview||data.source?.mikkeli_local_overview||data.source?.oulu_urban_overview||data.source?.turku_urban_overview||data.source?.vaasa_urban_overview||['urban_rail','subway','tram'].includes(data.source?.default_transport_mode);
    if(!groupedView)$('region-line-select').innerHTML = `<option value="all">显示全部 ${lineSummary}</option>${lines.map((line,i)=>`<option value="${i}">${esc(line.transport_mode_label?line.transport_mode_label+' · ':'')}${esc(displayName(line.name))}${line.name_en&&line.name_en!==line.name?' / '+esc(line.name_en):''}</option>`).join('')}`;
    if(defaultRail){
      const groups=new Map();
      for(const line of selectedMapLines(data,'rail'))if(!groups.has(line.color_group_id||line.route_id))groups.set(line.color_group_id||line.route_id,line);
      $('region-line-select').innerHTML=`<option value="rail">仅显示铁路 · ${groups.size}组起讫服务</option><option value="all">显示全部交通（含公交、校车、轮渡、电车）</option>`+[...groups].map(([key,line])=>`<option value="service:${esc(key)}">铁路 · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value='rail';
      $('region-map-range-hint').textContent='默认保留城市区域并仅叠加铁路；反向和区间服务归组显示。可切换全部交通，或选择一组铁路服务。';
      $('region-map-title').textContent=`${data.region?.city||'地区'} · 铁路线路图`;
    }
    if(data.source?.default_route_groups){
      const groups=new Map();
      for(const line of lines)if(!groups.has(line.route_id))groups.set(line.route_id,line);
      const ordered=[...groups].sort((a,b)=>String(a[1].short_name||a[1].route_name||a[1].name).localeCompare(String(b[1].short_name||b[1].route_name||b[1].name),undefined,{numeric:true}));
      const urbanGroup=data.source?.show_urban_group&&lines.some(line=>line.city_urban);
      const capitalCount=new Set(lines.filter(line=>line.capital_bus).map(line=>line.route_id)).size;
      $('region-line-select').innerHTML=`${capitalCount?`<option value="capital-bus">首都地区公交 · ${capitalCount} 条线路</option>`:''}<option value="all">${urbanGroup?'市域线路概览':'显示全部'} · ${groups.size} 条公交线路</option>${urbanGroup?'<option value="urban-core">市中心公交 · A、B、C、D、E</option>':''}`+ordered.map(([key,line])=>`<option value="route:${esc(key)}">${esc(line.short_name||key)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      const first=ordered.find(([key])=>lines.some(line=>line.route_id===key&&line.geometry_paths?.length))||ordered[0];
      $('region-line-select').value=data.source?.default_map_view==='capital-bus'&&capitalCount?'capital-bus':data.source?.default_map_view==='all'?'all':first?`route:${first[0]}`:'all';
    }
    if(['urban_rail','subway','tram'].includes(data.source?.default_transport_mode)){
      const metroOnly=data.source.default_transport_mode==='subway';
      const tramOnly=data.source.default_transport_mode==='tram';
      const preferredTypes=tramOnly?['0']:metroOnly?['1']:['1','2'];
      const groups=new Map();
      const directionGroups=!!data.source?.group_directional_routes;
      for(const line of lines){const key=directionGroups?(line.color_group_id||line.route_id):line.route_id;if(!groups.has(key))groups.set(key,line);}
      const ordered=[...groups].sort((a,b)=>{
        const rail=line=>preferredTypes.includes(String(line.route_type))?0:1;
        return rail(a[1])-rail(b[1])||String(a[1].short_name||a[0]).localeCompare(String(b[1].short_name||b[0]),undefined,{numeric:true});
      });
      const count=ordered.filter(([,line])=>preferredTypes.includes(String(line.route_type))).length;
      const representativeTrams=tramOnly&&data.source?.tram_representative_overview;
      const view=representativeTrams?'overview:tram':tramOnly?'mode:0':metroOnly?'mode:1':'urban-rail';
      const extra=metroOnly||tramOnly?[['0','有轨电车'],['1','地铁'],['11','无轨电车'],['3','公交']].filter(([type])=>!preferredTypes.includes(type)&&lines.some(line=>String(line.route_type)===type)).map(([type,label])=>`<option value="mode:${type}">仅显示${label}</option>`).join(''):'';
      $('region-line-select').innerHTML=`<option value="${view}">${representativeTrams?'电车线路概览（每线一个代表方向）':`仅显示${tramOnly?'有轨电车':metroOnly?'地铁':'地铁与铁路'}`} · ${count}组线路</option>${representativeTrams?'<option value="mode:0">完整电车（含所有方向与支线）</option>':''}${extra}<option value="all">${tramOnly&&!lines.some(line=>String(line.route_type)!=='0')?'显示全部已加载电车':'显示全部交通（含公交，较密集）'}</option>`+ordered.map(([key,line])=>`<option value="${directionGroups?'service':'route'}:${esc(key)}">${esc(line.transport_mode_label||'交通')} · ${esc(line.short_name||key)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=view;
    }
    if(data.source?.copenhagen_overview){
      const localBounds=[12.45,55.61,12.67,55.74];
      const groups=new Map();
      for(const line of lines){
        if(!line.stations?.some(stop=>!stop.is_shape_point&&Number(stop.lon)>=localBounds[0]&&Number(stop.lon)<=localBounds[2]&&Number(stop.lat)>=localBounds[1]&&Number(stop.lat)<=localBounds[3]))continue;
        if(!groups.has(line.route_id))groups.set(line.route_id,line);
      }
      const ordered=[...groups].sort((a,b)=>{
        const rank=line=>String(line.route_type)==='1'?0:String(line.route_type)==='109'?1:2;
        return rank(a[1])-rank(b[1])||String(a[1].short_name||a[0]).localeCompare(String(b[1].short_name||b[0]),undefined,{numeric:true});
      });
      $('region-line-select').innerHTML=`<option value="copenhagen-rail">城市轨道概览 · 地铁与 S-tog</option><option value="copenhagen-metro">仅地铁概览 · M1–M4</option><option value="copenhagen-s-train">仅 S-tog 概览</option><option value="mode:1">完整地铁（含方向与支线）</option><option value="mode:109">完整 S-tog（含方向与支线）</option><option value="all">全部交通 · ${lineSummary}（较密集）</option>`+ordered.map(([key,line])=>`<option value="route:${esc(key)}">${esc(line.transport_mode_label||'线路')} · ${esc(line.short_name||key)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value='copenhagen-rail';
    }
    if(data.source?.berlin_overview){
      const localBounds=[13.08,52.34,13.76,52.70];
      const groups=new Map();
      for(const line of lines){
        if(!line.stations?.some(stop=>!stop.is_shape_point&&Number(stop.lon)>=localBounds[0]&&Number(stop.lon)<=localBounds[2]&&Number(stop.lat)>=localBounds[1]&&Number(stop.lat)<=localBounds[3]))continue;
        if(!groups.has(line.route_id))groups.set(line.route_id,line);
      }
      const ordered=[...groups].sort((a,b)=>{
        const rank=line=>String(line.route_type)==='400'?0:String(line.route_type)==='109'?1:String(line.route_type)==='900'?2:3;
        return rank(a[1])-rank(b[1])||String(a[1].short_name||a[0]).localeCompare(String(b[1].short_name||b[0]),undefined,{numeric:true});
      });
      const uCount=selectedMapLines(data,'berlin-u-bahn').length,sCount=selectedMapLines(data,'berlin-s-bahn').length;
      $('region-line-select').innerHTML=`<option value="berlin-u-bahn">U-Bahn 概览 · ${uCount} 条线</option><option value="berlin-s-bahn">S-Bahn 概览 · ${sCount} 条线</option><option value="berlin-rail">U-Bahn 与 S-Bahn 概览</option><option value="berlin-tram">有轨电车概览</option><option value="mode:900">完整有轨电车</option><option value="mode:400">完整 U-Bahn（含全部方向）</option><option value="mode:109">完整 S-Bahn（含全部方向）</option><option value="all">全部交通 · ${lineSummary}（非常密集）</option>`+ordered.map(([key,line])=>`<option value="route:${esc(key)}">${esc(line.transport_mode_label||'线路')} · ${esc(line.short_name||key)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value='berlin-u-bahn';
    }
    if(data.source?.cologne_overview){
      const count=selectedMapLines(data,'cologne-stadtbahn').length;
      const groups=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim();
        if(String(line.route_type)!=='0'||groups.has(name))continue;
        groups.set(name,line);
      }
      $('region-line-select').innerHTML=`<option value="cologne-stadtbahn">科隆 Stadtbahn 概览 · ${count} 条线</option><option value="mode:0">完整有轨电车（含周边城市）</option><option value="mode:2">铁路线路</option><option value="all">VRS 全部交通 · ${lineSummary}（非常密集）</option>`+[...groups].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})).map(([name,line])=>`<option value="cologne-service:${esc(name)}">${esc(name)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=count?'cologne-stadtbahn':'mode:0';
    }
    if(data.source?.mannheim_overview){
      const count=selectedMapLines(data,'mannheim-tram').length;
      const trams=new Map(),buses=new Map();
      const bounds=data.region?.selected_city_bounds||[8.40,49.39,8.63,49.62];
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(!name)continue;
        const type=String(line.route_type),group=type==='0'?trams:type==='3'?buses:null;
        if(!group||group.has(name))continue;
        if(type==='3'&&!(line.stations||[]).some(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]))continue;
        group.set(name,line);
      }
      const options=(group,prefix)=>[...group].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})).map(([name,line])=>`<option value="${prefix}:${esc(name)}">${esc(name)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').innerHTML=`<option value="mannheim-tram">Mannheim 有轨电车概览 · ${count} 条线</option><option value="mode:0">完整有轨电车（含周边地区）</option><option value="mode:3">完整公交线路</option><option value="all">RNV 全部交通 · ${lineSummary}（较密集）</option><optgroup label="有轨电车单线">${options(trams,'mannheim-tram')}</optgroup><optgroup label="公交单线">${options(buses,'mannheim-bus')}</optgroup>`;
      $('region-line-select').value=count?'mannheim-tram':'mode:0';
    }
    if(data.source?.hamburg_overview){
      const groups=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(!/^[US]\d+[A-Z]?$/.test(name)||groups.has(name))continue;
        groups.set(name,line);
      }
      const ordered=[...groups].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true}));
      const uCount=selectedMapLines(data,'hamburg-ubahn').length,sCount=selectedMapLines(data,'hamburg-sbahn').length;
      $('region-line-select').innerHTML=`<option value="hamburg-ubahn">U-Bahn 概览 · ${uCount} 条线</option><option value="hamburg-sbahn">S-Bahn 概览 · ${sCount} 条线</option><option value="hamburg-rail">U-Bahn 与 S-Bahn 概览</option><option value="all">全部交通 · ${lineSummary}（较密集）</option>`+ordered.map(([name,line])=>`<option value="hamburg-service:${esc(name)}">${esc(name)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=uCount?'hamburg-ubahn':sCount?'hamburg-sbahn':'all';
    }
    if(data.source?.paris_rail_overview){
      const rer=selectedMapLines(data,'paris-rer'),rail=selectedMapLines(data,'paris-transilien');
      $('region-line-select').innerHTML=`<option value="paris-rer">RER A–E 概览 · ${rer.length} 条线</option><option value="paris-transilien">RER 与 Transilien · ${rail.length} 条线</option><option value="all">全部班次与支线 · ${lineSummary}（较密集）</option>`+rail.map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=rer.length?'paris-rer':rail.length?'paris-transilien':'all';
      $('region-map-title').textContent=`${data.region?.city||'巴黎'} · RER 与郊区铁路线路图`;
      $('region-map-range-hint').textContent='默认显示有官方轨迹的 RER 线路；可切换 Transilien、单线或全部班次。缺少轨迹的班次只显示站点。';
      if(data.source.geometry_source_url)sourceNote.innerHTML+=` · 轨迹：<a href="${esc(data.source.geometry_source_url)}" target="_blank" rel="noopener">${esc(data.source.geometry_attribution)}</a>`;
    }
    if(data.source?.amiens_overview){
      const groups=new Map();
      for(const line of lines)if(!groups.has(line.route_id))groups.set(line.route_id,line);
      const ordered=[...groups].sort((a,b)=>String(a[1].short_name||a[0]).localeCompare(String(b[1].short_name||b[0]),undefined,{numeric:true}));
      const nemoCount=selectedMapLines(data,'amiens-nemo').length;
      $('region-line-select').innerHTML=`<option value="amiens-nemo">Nemo 主干线概览 · ${nemoCount} 条线</option><option value="all">Ametis 全部线路 · ${lineSummary}（较密集）</option>`+ordered.map(([key,line])=>`<option value="route:${esc(key)}">${esc(line.short_name||key)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=nemoCount?'amiens-nemo':'all';
    }
    if(data.source?.lille_rail_overview){
      const count=selectedMapLines(data,'lille-rail').length;
      $('region-line-select').innerHTML=`<option value="lille-rail">城市轨道概览 · ${count} 条走廊</option><option value="lille-metro">地铁 M1、M2 概览</option><option value="lille-tram">有轨电车双支线概览</option><option value="mode:1">完整地铁（含所有方向）</option><option value="mode:0">完整有轨电车（含所有方向）</option><option value="mode:3">公交线路（缺少官方轨迹）</option><option value="all">ilévia 全部交通 · ${lineSummary}（较密集）</option><option value="route:ME1">地铁 M1</option><option value="route:ME2">地铁 M2</option>`;
      $('region-line-select').value=count?'lille-rail':'all';
    }
    if(data.source?.lyon_rail_overview){
      const metro=selectedMapLines(data,'lyon-metro'),tram=selectedMapLines(data,'lyon-tram');
      $('region-line-select').innerHTML=`<option value="lyon-metro">地铁 A–D 概览 · ${metro.length} 条线</option><option value="lyon-tram">有轨电车概览 · ${tram.length} 条线</option><option value="lyon-rail">地铁与电车概览</option><option value="mode:1">完整地铁（含所有方向）</option><option value="mode:0">完整电车（含所有方向）</option><option value="all">TCL 全部交通 · ${lineSummary}（非常密集）</option>`+[...metro,...tram].map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=metro.length?'lyon-metro':tram.length?'lyon-tram':'all';
    }
    if(data.source?.marseille_rail_overview){
      const metro=selectedMapLines(data,'marseille-metro'),tram=selectedMapLines(data,'marseille-tram');
      $('region-line-select').innerHTML=`<option value="marseille-rail">地铁与电车概览 · ${metro.length+tram.length} 条线</option><option value="marseille-metro">地铁 M1、M2</option><option value="marseille-tram">有轨电车 T1–T3</option><option value="mode:1">完整地铁（含两个方向）</option><option value="mode:0">完整电车（含方向与支线）</option><option value="mode:4">轮渡</option><option value="mode:3">公交全部方向（较密集）</option><option value="all">RTM 全部交通 · ${lineSummary}（非常密集）</option>`+[...metro,...tram].map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=metro.length+tram.length?'marseille-rail':'all';
    }
    if(data.source?.bogota_core_overview){
      const core=selectedMapLines(data,'bogota-core'),trunk=selectedMapLines(data,'bogota-trunk'),local=selectedMapLines(data,'bogota-local');
      const routes=new Map();for(const line of lines)if(!routes.has(line.route_id))routes.set(line.route_id,line);
      const ordered=[...routes.values()].sort((a,b)=>String(a.short_name).localeCompare(String(b.short_name),undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="bogota-core">常规干线 1–8 与缆车 · ${core.length} 条</option><option value="bogota-trunk">干线与双模式公交 · ${trunk.length} 组（较密集）</option><option value="bogota-local">接驳与城区公交 · ${local.length} 组（非常密集）</option><option value="all">完整数据 · ${lineSummary}（非常密集）</option><optgroup label="选择单条服务">${ordered.map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'bogota-core':'all';
    }
    if(data.source?.metz_mettis_overview){
      const mettis=selectedMapLines(data,'metz-mettis'),lianes=selectedMapLines(data,'metz-lianes'),citeis=selectedMapLines(data,'metz-citeis');
      $('region-line-select').innerHTML=`<option value="metz-lianes">METTIS 与 LIANES 核心线 · ${lianes.length} 条</option><option value="metz-mettis">仅 METTIS A/B · ${mettis.length} 条</option><option value="metz-citeis">CITEIS 市区线路 · ${citeis.length} 条</option><option value="mode:4">河上交通</option><option value="all">Le Met’ 全部交通 · ${lineSummary}（较密集）</option>`+[...lianes,...citeis].map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=lianes.length?'metz-lianes':mettis.length?'metz-mettis':'all';
    }
    if(data.source?.nantes_core_overview){
      const core=selectedMapLines(data,'nantes-core'),tram=selectedMapLines(data,'nantes-tram'),busway=selectedMapLines(data,'nantes-busway'),chrono=selectedMapLines(data,'nantes-chronobus');
      const routes=new Map();for(const line of lines)if(!routes.has(line.route_id))routes.set(line.route_id,line);
      const ordered=[...routes.values()].sort((a,b)=>String(a.short_name||a.route_id).localeCompare(String(b.short_name||b.route_id),undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="nantes-core">电车与 Busway 概览 · ${core.length} 条线</option><option value="nantes-tram">电车 1–3 · ${tram.length} 条</option><option value="nantes-busway">Busway 4/5 · ${busway.length} 条</option><option value="nantes-chronobus">Chronobus 主干线 · ${chrono.length} 条</option><option value="mode:4">轮渡</option><option value="all">Naolib 全部交通 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${ordered.map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'nantes-core':'all';
    }
    if(data.source?.strasbourg_tram_overview){
      const tram=selectedMapLines(data,'strasbourg-tram'),bhns=selectedMapLines(data,'strasbourg-bhns');
      const routes=new Map();for(const line of lines)if(!routes.has(line.route_id))routes.set(line.route_id,line);
      const ordered=[...routes.values()].sort((a,b)=>String(a.short_name||a.route_id).localeCompare(String(b.short_name||b.route_id),undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="strasbourg-tram">电车 A–F 概览 · ${tram.length} 条</option><option value="strasbourg-bhns">快速公交 G/H · ${bhns.length} 条</option><option value="mode:0">完整电车（含所有方向）</option><option value="mode:3">完整公交（较密集）</option><option value="all">CTS 全部交通 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${ordered.map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=tram.length?'strasbourg-tram':'all';
    }
    if(data.source?.manila_rail_overview){
      const core=selectedMapLines(data,'manila-core'),rail=selectedMapLines(data,'manila-rail');
      $('region-line-select').innerHTML=`<option value="manila-core">城市轨道概览 · ${core.length} 条线</option><option value="manila-rail">含 PNR MC · ${rail.length} 条线</option><option value="mode:2">完整轨道方向</option><option value="mode:3">公交全部方向（非常密集）</option><option value="all">全部交通 · ${lineSummary}（非常密集）</option>`+rail.map(line=>`<option value="route:${esc(line.route_id)}">${esc(line.short_name||line.route_id)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').value=core.length?'manila-core':rail.length?'manila-rail':'all';
    }
    if(data.source?.helsinki_rail_overview){
      const core=selectedMapLines(data,'helsinki-core'),rapid=selectedMapLines(data,'helsinki-rapid'),metro=selectedMapLines(data,'helsinki-metro'),lightRail=selectedMapLines(data,'helsinki-light-rail'),tram=selectedMapLines(data,'helsinki-tram'),commuter=selectedMapLines(data,'helsinki-commuter');
      const single=[...rapid,...tram,...commuter].map(line=>`<option value="helsinki-line:${esc(line.route_type)}:${esc(line.short_name)}">${esc(line.short_name)} · ${esc(displayName(line.route_name||line.name))}</option>`).join('');
      $('region-line-select').innerHTML=`<option value="helsinki-core">市区轨道概览 · ${core.length} 条线</option><option value="helsinki-rapid">仅地铁与轻轨 · ${rapid.length} 条线</option><option value="helsinki-metro">仅地铁 M1、M2</option><option value="helsinki-light-rail">仅轻轨 15</option><option value="helsinki-tram">市区电车概览 · ${tram.length} 条线</option><option value="helsinki-commuter">市郊铁路概览 · ${commuter.length} 条线</option><option value="mode:701">完整普通公交（非常密集）</option><option value="all">HSL 全部交通 · ${lineSummary}（非常密集）</option><optgroup label="选择单条轨道线路">${single}</optgroup>`;
      $('region-line-select').value=core.length?'helsinki-core':rapid.length?'helsinki-rapid':'all';
    }
    if(data.source?.mikkeli_local_overview){
      const core=selectedMapLines(data,'mikkeli-core'),local=selectedMapLines(data,'mikkeli-local');
      const names=[...new Set(lines.map(line=>String(line.short_name||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="mikkeli-core">市区公交概览 · ${core.length} 条线</option><option value="mikkeli-local">市内公交（含 10 Otava）· ${local.length} 条线</option><option value="mikkeli-local-full">市内公交完整方向</option><option value="mikkeli-moppe">Moppe 接驳服务</option><option value="all">全部区域公交 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${names.map(name=>`<option value="mikkeli-line:${esc(name)}">${esc(name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'mikkeli-core':'all';
    }
    if(data.source?.oulu_urban_overview){
      const urban=selectedMapLines(data,'oulu-urban'),trunk=selectedMapLines(data,'oulu-trunk');
      const names=[...new Set(lines.map(line=>String(line.short_name||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="oulu-urban">主要市区线路概览 · ${urban.length} 条线</option><option value="oulu-trunk">骨干主线 1、2、3、5 · ${trunk.length} 条</option><option value="oulu-urban-full">主要市区线路完整方向</option><option value="all">全部区域公交 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${names.map(name=>`<option value="oulu-line:${esc(name)}">${esc(name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=urban.length?'oulu-urban':'all';
    }
    if(data.source?.turku_urban_overview){
      const core=selectedMapLines(data,'turku-core');
      const names=[...new Set(lines.map(line=>String(line.short_name||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="turku-core">Turku 市区骨干线路概览 · ${core.length} 条</option><option value="turku-core-full">市区骨干线完整方向</option><option value="all">Föli 全部区域线路 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${names.map(name=>`<option value="turku-line:${esc(name)}">${esc(name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'turku-core':'all';
    }
    if(data.source?.vaasa_urban_overview){
      const core=selectedMapLines(data,'vaasa-core');
      const names=[...new Set(lines.map(line=>String(line.short_name||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="vaasa-core">Vaasa 市区主要线路 · ${core.length} 条</option><option value="vaasa-core-full">1–8 路全部方向</option><option value="all">Waltti–Vaasa 全部线路 · ${lineSummary}（较密集）</option><optgroup label="选择单条线路">${names.map(name=>`<option value="vaasa-line:${esc(name)}">${esc(name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'vaasa-core':'all';
    }
    if(stJohns){
      const routes=selectedMapLines(data,'st-johns-metrobus-routes');
      const frequent=selectedMapLines(data,'st-johns-metrobus-frequent');
      const frequentOption=frequent.length?`<option value="st-johns-metrobus-frequent">核心高频线路 · ${frequent.length} 条（1、2、3、10）</option>`:'';
      const single=routes.map(line=>{
        const value=line.route_id?'route:'+line.route_id:String(lines.indexOf(line));
        const name=line.short_name?`${line.short_name} · ${displayName(line.route_name||line.name)}`:displayName(line.route_name||line.name);
        return `<option value="${esc(value)}">${esc(name)}</option>`;
      }).join('');
      $('region-line-select').innerHTML=`${frequentOption}<option value="st-johns-metrobus-routes">Metrobus 全部线路概览 · ${routes.length} 条</option><option value="all">全部方向与支线 · ${lines.length} 个（较密集）</option><optgroup label="选择单条线路">${single}</optgroup>`;
      $('region-line-select').value=TransitMapViews.defaultChoice(data);
    }
    if(quebecRtc){
      const core=selectedMapLines(data,'quebec-rtc-core'),routes=selectedMapLines(data,'quebec-rtc-routes');
      const coreOption=core.length?'<option value="quebec-rtc-core">Métrobus 主干线概览 · '+core.length+' 条</option>':'';
      const single=routes.map(line=>{
        const value=line.route_id?'route:'+line.route_id:String(lines.indexOf(line));
        const name=line.short_name||line.route_id;
        return '<option value="'+esc(value)+'">'+esc(name+' · '+displayName(line.route_name||line.name))+'</option>';
      }).join('');
      $('region-line-select').innerHTML=coreOption+'<option value="quebec-rtc-routes">全部线路概览 · '+routes.length+' 条</option>'
        +'<option value="all">全部方向与支线 · '+lines.length+' 个（较密集）</option><optgroup label="选择单条线路">'+single+'</optgroup>';
      $('region-line-select').value=TransitMapViews.defaultChoice(data);
    }
    if(calgary){
      const routes=selectedMapLines(data,'calgary-routes');
      const views=[
        ['calgary-core','CTrain 与 MAX 概览'],
        ['calgary-rail','CTrain 轻轨'],
        ['calgary-max','MAX 公交'],
        ['calgary-routes','全部线路概览'],
      ];
      const options=views.map(([key,label])=>{
        const count=selectedMapLines(data,key).length;
        return count?`<option value="${key}">${label} · ${count} 条</option>`:'';
      }).join('');
      const single=routes.map(line=>{
        const value=line.route_id?`route:${line.route_id}`:String(lines.indexOf(line));
        const name=displayName(line.name);
        return `<option value="${esc(value)}">${esc(line.short_name?`${line.short_name} · ${name}`:name)}</option>`;
      }).join('');
      $('region-line-select').innerHTML=`${options}<option value="all">全部方向与支线 · ${lines.length} 个（较密集）</option><optgroup label="选择单条线路">${single}</optgroup>`;
      $('region-line-select').value=TransitMapViews.defaultChoice(data);
    }
    if(data.source?.ottawa_overview){
      const core=selectedMapLines(data,'ottawa-core'),rail=selectedMapLines(data,'ottawa-rail'),bus=selectedMapLines(data,'ottawa-bus'),routes=selectedMapLines(data,'ottawa-routes');
      $('region-line-select').innerHTML=`<option value="ottawa-core">轨道与公交概览 · ${core.length} 条</option><option value="ottawa-rail">O-Train 轨道线路 · ${rail.length} 条</option><option value="ottawa-bus">班次较多的公交 · ${bus.length} 条</option><option value="ottawa-routes">全部线路概览 · ${routes.length} 条（较密集）</option><option value="all">全部方向与分支 · ${lines.length} 个（较密集）</option><optgroup label="选择单条线路（代表方向）">${routes.map(line=>`<option value="ottawa-line:${esc(line.route_id)}">${esc(line.transport_mode_label||'公交')} · ${esc(line.short_name||line.name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value=core.length?'ottawa-core':'all';
    }
    if(data.source?.vancouver_overview){
      const routes=new Map();for(const line of lines)if(!routes.has(line.route_id))routes.set(line.route_id,line);
      const items=[...routes].sort((a,b)=>String(a[1].short_name||a[1].name).localeCompare(String(b[1].short_name||b[1].name),undefined,{numeric:true}));
      $('region-line-select').innerHTML=`<option value="vancouver-core">SkyTrain / SeaBus / WCE / RapidBus 概览</option><option value="vancouver-rail">SkyTrain、SeaBus 与西海岸快车</option><option value="vancouver-bus">全部普通公交与 RapidBus 概览</option><option value="vancouver-routes">全部交通服务概览 · ${routes.size} 条</option><option value="all">全部方向与分支 · ${lines.length} 个（较密集）</option><optgroup label="选择单条服务">${items.map(([id,line])=>`<option value="vancouver-line:${esc(id)}">${esc(line.short_name||line.name)}</option>`).join('')}</optgroup>`;
      $('region-line-select').value='vancouver-core';
    }
    $('region-line-select').disabled = !lines.length;
    $('region-translate').disabled=translating||!lines.length;
    updateTranslateButton();
    $('region-translation-status').textContent='';
    $('region-set-home').disabled=!lines.length;
    $('region-set-home').textContent='将此数据源设为常驻城市';
    const actualStops=lines.reduce((sum,line)=>sum+line.stations.filter(station=>!station.is_shape_point).length,0);
    const geometryPoints=lines.reduce((sum,line)=>sum+line.stations.filter(station=>station.is_shape_point).length,0);
    $('region-status').textContent = `${data.region?.country} · ${data.region?.city} | ${lineSummary}，${actualStops} 个线路站点记录${geometryPoints?`，${geometryPoints} 个线路几何点`:''} | Feed 更新：${data.source?.last_modified||data.source?.updated||'未知'} | 导入于 ${data.imported_at}`;
    $('region-capabilities').innerHTML = (data.data_capabilities || []).map((item)=>`<span class="region-capability">${esc(item)}</span>`).join('');
    $('region-disclaimer').textContent = data.realtime?.message || '数据源能力说明';
    if(isTokyo(data.region))$('region-disclaimer').innerHTML=`${esc(data.realtime?.message||'数据源能力说明')} · 23 区行政界线：<a href="https://geoshape.ex.nii.ac.jp/city/" target="_blank" rel="noopener">NII Geoshape / 国土数值信息（2023）</a>`;
    // Yield before indexing/rendering so import feedback can paint immediately.
    await new Promise(resolve=>setTimeout(resolve,0));
    if(active!==data)return;
    await populateJourney(lines, (data.data_capabilities||[]).some(item=>['静态时刻表','站间时间'].includes(item)));
    if(active!==data)return;
    await renderMap();
  }
  function displayName(name){return active?.translations?.[name]||name;}
  function loadRegionBackground(region,retry=false){
    const country=region?.country_code||region?.country,city=region?.directory_city||region?.city;
    const target=active;
    const cityOnly=!!target?.source?.background_city_only;
    const bounds=(target?.source?.background_city_only?target.region?.selected_city_bounds:TransitRegionMap.networkBounds(target))?.join(',')||'';
    const choice=region?.city_choice||'';
    const cityKey=JSON.stringify([country,city,choice]);
    const key=JSON.stringify([country,city,choice,bounds]);
    if(!country||!city||(!retry&&key===backgroundKey))return;
    const sameCity=cityKey===backgroundCityKey;
    backgroundKey=key;
    backgroundCityKey=cityKey;backgroundAppliedSignature='';
    const previous=cityBackgroundCache.get(cityKey);
    const contextual=geojson=>cityOnly?geojson:TransitRegionMap.backgroundForNetwork(geojson,target);
    if(previous)cityBoundary=contextual(previous.geojson);
    else if(!sameCity)cityBoundary=null;
    const sequence=++backgroundSequence,started=Date.now();
    clearTimeout(backgroundTimer);backgroundController?.abort();
    $('region-background-note').hidden=false;
    $('region-background-retry').hidden=true;
    $('region-background-status').textContent=cityBoundary?'已保留同城背景，正在补充当前线路所在地区…':'正在加载线路所在地区的行政区背景…';
    const poll=async(force=false)=>{
      const controller=new AbortController();backgroundController=controller;
      const timeout=setTimeout(()=>controller.abort(),16000);
      try{
        const endpoint=cityOnly&&choice?'/api/regions/outline':'/api/regions/boundaries';
        const response=await fetch(`${endpoint}?${new URLSearchParams({country,city,...(target?.city_id?{city_id:target.city_id}:{}),...(choice?{city_choice:choice}:{}),...(bounds?{bounds}:{}),...(force?{retry:'1'}:{})})}`,{cache:'no-store',signal:controller.signal});
        const result=await response.json();
        if(sequence!==backgroundSequence)return;
        if(!response.ok)throw new Error(result.error||'背景请求失败');
        const status=$('region-background-status');status.replaceChildren(document.createTextNode(result.message||''));
        if(result.geojson?.features?.length){
          const signature=`${key}:${result.fetched_at||'local'}:${result.geojson.features.map(f=>f.id||f.properties?.name||f.properties?.N03_004).join('|')}`;
          const changed=signature!==backgroundAppliedSignature;
          backgroundAppliedSignature=signature;
          if(changed)cityBoundary=contextual(result.geojson);
          cityBackgroundCache.set(cityKey,{geojson:result.geojson,local:result.source==='local'});
          if(result.attribution){
            status.append(document.createTextNode(' · '));
            const attribution=document.createElement(result.source_url?'a':'span');attribution.textContent=result.attribution;
            if(result.source_url){attribution.href=result.source_url;attribution.target='_blank';attribution.rel='noopener';}
            status.append(attribution);
          }
          if(changed){syncMapOutlineNote();await renderMap();}
        }
        if(result.status==='loading'&&Date.now()-started<120000){
          backgroundTimer=setTimeout(()=>poll(),2500);
        }else if(result.status!=='ready'){
          if(result.status==='loading')status.textContent='背景仍在获取中，可以稍后重试；线路可正常查看。';
          $('region-background-retry').hidden=false;
        }else if(result.partial){
          $('region-background-retry').hidden=false;
        }
      }catch(error){
        if(sequence!==backgroundSequence)return;
        $('region-background-status').textContent=cityBoundary?'背景更新暂不可用，继续显示同城已有地图。':'行政区背景暂不可用；线路仍可查看。';
        $('region-background-retry').hidden=false;
      }finally{clearTimeout(timeout);if(backgroundController===controller)backgroundController=null;}
    };
    poll(retry);
  }
  function isTokyo(region){return region?.country_code==='JP'&&['东京','東京','Tokyo','tokyo'].includes(region?.city);}
  function wardCenter(geometry){
    const polygons=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
    let areaTotal=0,xTotal=0,yTotal=0;
    for(const polygon of polygons){const ring=polygon[0]||[];let twiceArea=0,cx=0,cy=0;for(let i=0;i<ring.length-1;i++){const [x1,y1]=ring[i],[x2,y2]=ring[i+1],cross=x1*y2-x2*y1;twiceArea+=cross;cx+=(x1+x2)*cross;cy+=(y1+y2)*cross;}if(Math.abs(twiceArea)>1e-12){const area=Math.abs(twiceArea/2);xTotal+=(cx/(3*twiceArea))*area;yTotal+=(cy/(3*twiceArea))*area;areaTotal+=area;}}
    if(areaTotal)return [xTotal/areaTotal,yTotal/areaTotal];
    const fallback=polygons[0]?.[0]?.[0];return fallback||[139.75,35.68];
  }
  function mergeVisualStations(candidates,maxDistanceMeters){
    const byName=new Map();
    for(const item of candidates){
      const name=String(item.station.name||'').normalize('NFKC').trim().replace(/\s+/g,'');
      const key=name||`__station_${byName.size}`;
      if(!byName.has(key))byName.set(key,[]);
      const bucket=byName.get(key),lat=Number(item.station.lat),lon=Number(item.station.lon);
      let group=bucket.find(candidate=>{
        const mean=(candidate.lat+lat)/2,dx=(candidate.lon-lon)*111320*Math.cos(mean*Math.PI/180),dy=(candidate.lat-lat)*111320;
        return Math.hypot(dx,dy)<=maxDistanceMeters;
      });
      if(!group){group={...item,lat,lon,count:1};bucket.push(group);continue;}
      const n=group.count;group.x=(group.x*n+item.x)/(n+1);group.y=(group.y*n+item.y)/(n+1);group.lat=(group.lat*n+lat)/(n+1);group.lon=(group.lon*n+lon)/(n+1);group.count++;
      group.members.push(...item.members);
      group.radius=Math.max(group.radius,item.radius);
      if(item.selected&&!group.selected)Object.assign(group,{selected:true,color:item.color});
    }
    return [...byName.values()].flat();
  }
  const journeySearchKey=value=>String(value||'').normalize('NFKC').toLocaleLowerCase().replace(/\s+/g,'');
  function renderJourneyChoices(which){
    const select=$(which==='origin'?'region-origin':'region-destination');
    const search=$(which==='origin'?'region-origin-search':'region-destination-search');
    const hint=$(which==='origin'?'region-origin-count':'region-destination-count');
    const previous=select.value,term=journeySearchKey(search.value),matches=[];
    let count=0;
    for(const item of journeyOptions){if(term&&!item.search.includes(term))continue;count++;if(matches.length<80)matches.push(item);}
    const current=routeOptions.get(previous);
    if(current&&!matches.some(item=>item.key===previous))matches.unshift({key:previous,...current});
    const fragment=document.createDocumentFragment();
    fragment.append(new Option(which==='origin'?'\u9009\u62e9\u8d77\u70b9\u7ad9':'\u9009\u62e9\u7ec8\u70b9\u7ad9',''));
    for(const item of matches){
      const names=item.lineNames?[...item.lineNames].slice(0,3).map(displayName).join(' / '):displayName(item.line.route_name||item.line.name);
      fragment.append(new Option(`${displayName(item.station.name)} · ${names}`,item.key));
    }
    select.replaceChildren(fragment);select.value=current?previous:'';
    hint.textContent=`${count} \u4e2a\u5339\u914d\u7ad9\u70b9${count>80?'\uff0c\u663e\u793a\u524d 80 \u4e2a\uff1b\u8bf7\u8f93\u5165\u7ad9\u540d\u7b5b\u9009':''}`;
  }
  function selectJourneyValue(which,value){
    const select=$(which==='origin'?'region-origin':'region-destination'),item=routeOptions.get(value);
    if(!item){select.value='';return;}
    if(!Array.from(select.options).some(option=>option.value===value))select.add(new Option(`${displayName(item.station.name)} · ${displayName(item.line.name)}`,value));
    select.value=value;
  }
  async function populateJourney(lines,hasTimetable,preserve=false){
    const origin=$('region-origin'),destination=$('region-destination'),button=$('region-route-button');
    const version=++journeyIndexVersion,target=active;
    const previousOrigin=preserve?origin.value:'',previousDestination=preserve?destination.value:'';
    routeOptions=new Map();journeyOptions=[];if(!preserve)journeyPath=null;
    origin.disabled=destination.disabled=button.disabled=true;
    syncMapJourneyMode();
    $('region-origin-search').disabled=$('region-destination-search').disabled=true;
    if(!preserve){$('region-origin-search').value=$('region-destination-search').value='';}
    if(!hasTimetable){
      origin.replaceChildren(new Option('\u8be5\u6570\u636e\u6e90\u6ca1\u6709\u53ef\u7528\u65f6\u523b\u8868',''));
      destination.replaceChildren(new Option('\u8be5\u6570\u636e\u6e90\u6ca1\u6709\u53ef\u7528\u65f6\u523b\u8868',''));
      $('region-origin-count').textContent=$('region-destination-count').textContent='';
      $('region-route-result').textContent='\u6240\u9009\u6570\u636e\u53ea\u6709\u7ebf\u8def\u5173\u7cfb\uff0c\u4e0d\u542b\u65f6\u523b\u8868\uff0c\u65e0\u6cd5\u8ba1\u7b97\u53ef\u9760\u7684\u4e58\u8f66\u65f6\u95f4\u3002';return;
    }
    origin.replaceChildren(new Option('\u6b63\u5728\u6574\u7406\u7ad9\u70b9…',''));
    destination.replaceChildren(new Option('\u6b63\u5728\u6574\u7406\u7ad9\u70b9…',''));
    const unique=new Map(),options=new Map(),gtfs=target.source?.kind==='gtfs';
    let deadline=performance.now()+8;
    for(const line of lines)for(const station of line.stations){
      if(station.is_shape_point)continue;
      const key=JSON.stringify([line.id,station.id]);options.set(key,{line,station});
      const id=gtfs?String(station.id):JSON.stringify([line.physical_line_id||line.id,station.id]);
      const name=line.short_name||line.route_name||line.name;
      let item=unique.get(id);
      if(!item){item={key,line,station,lineNames:new Set(),search:''};unique.set(id,item);}
      item.lineNames.add(name);
      if(performance.now()>deadline){
        await new Promise(resolve=>setTimeout(resolve,0));
        if(version!==journeyIndexVersion||active!==target)return;
        deadline=performance.now()+8;
      }
    }
    if(version!==journeyIndexVersion||active!==target)return;
    journeyOptions=[...unique.values()];routeOptions=options;
    for(const item of journeyOptions)item.search=journeySearchKey([item.station.name,displayName(item.station.name),...item.lineNames].join(' '));
    // Reuse one collator; localeCompare(locale) created it repeatedly for each pair.
    journeyOptions.sort((a,b)=>stationCollator.compare(displayName(a.station.name),displayName(b.station.name)));
    renderJourneyChoices('origin');renderJourneyChoices('destination');
    selectJourneyValue('origin',options.has(previousOrigin)?previousOrigin:'');
    selectJourneyValue('destination',options.has(previousDestination)?previousDestination:'');
    origin.disabled=destination.disabled=button.disabled=false;
    syncMapJourneyMode();
    $('region-origin-search').disabled=$('region-destination-search').disabled=false;
    if(origin.value&&destination.value)calculateRegionJourney();
    else if(!preserve)$('region-route-result').textContent=gtfs?'\u8f93\u5165\u7ad9\u540d\u7b5b\u9009\uff0c\u9009\u62e9\u51fa\u53d1\u65e5\u671f\u3001\u65f6\u95f4\u540e\u67e5\u8be2\u73ed\u6b21\u3002':'\u4ec5\u4f30\u7b97\u5df2\u8bb0\u5f55\u7684\u7ad9\u95f4\u8017\u65f6\uff0c\u5019\u8f66\u65f6\u95f4\u672a\u77e5\u3002';
  }
  const regionMapRenderer=TransitRegionMap.create($('region-map'),mergeVisualStations);
  const regionHubs=[
    {name:'羽田机场',lon:139.7798,lat:35.5494,dx:9,dy:-9},
    {name:'东京站',lon:139.7671,lat:35.6812,dx:9,dy:-8},
    {name:'新宿站',lon:139.7006,lat:35.6896,dx:-9,dy:-9,left:true},
    {name:'涩谷站',lon:139.7016,lat:35.6580,dx:9,dy:15},
    {name:'上野站',lon:139.7774,lat:35.7138,dx:9,dy:-8},
    {name:'品川站',lon:139.7388,lat:35.6285,dx:-9,dy:16,left:true},
    {name:'池袋站',lon:139.7100,lat:35.7295,dx:-9,dy:-8,left:true}
  ];
  async function renderMap() {
    const network=active||outlinePreview;if(!network)return;
    $('region-map-scope').hidden=!active;
    $('region-map-scope').textContent=regionMapView.scope==='network'?'返回城市范围':'查看完整线路';
    if(regionMapRenderFrame!==null){cancelAnimationFrame(regionMapRenderFrame);regionMapRenderFrame=null;}
    const choice=active?$('region-line-select').value:'all',all=network.lines||[];
    const lines=selectedMapLines(network,choice),tokyo=!!active&&isTokyo(active.region);
    if(active?.source?.default_transport_mode==='train'){
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${choice==='all'?'综合交通':'铁路'}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示完整综合交通包，包含公交、校车、铁路、轮渡和电车；可切回“仅显示铁路”简化地图。':'当前仅显示铁路；反向和区间服务归组，保留完整城市区域。选择一组服务可查看其轨道和站点。';
    }
    if(active?.source?.default_route_groups){
      $('region-map-title').textContent=`${active.region?.city||'地区'} · 公交线路图`;
      const missing=lines.filter(line=>!line.geometry_paths?.length).length;
      $('region-map-range-hint').textContent=(choice==='all'?(active.source?.show_urban_group?'当前显示市域公交线路概览；可切换市中心线路组或单条线路。':'当前显示全部公交；可在下拉菜单选择单条线路。'):choice==='urban-core'?'当前显示市中心 A、B、C、D、E 线；可切回市域概览查看周边村镇线路。':'当前按公交线路归组显示方向及支线，保留城市区域；可在下拉菜单切换线路。')+(missing?` ${missing} 个方向／支线缺少可确认轨迹，仅显示站点。`:'');
    }
    if(active?.source?.default_transport_mode==='urban_rail'){
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${choice==='urban-rail'?'地铁与铁路':choice==='all'?'综合交通':'所选线路'}图`;
      $('region-map-range-hint').textContent=choice==='urban-rail'?'默认仅显示数据包中的地铁与市郊铁路，双向和支线共用颜色；城市区域背景保留。可选择单条公交，或切换全部交通。':choice==='all'?'当前显示全部交通，公交较密集；可切回地铁与铁路，或选择单条线路。':'当前按线路编号归组显示方向与支线，保留城市区域背景。';
    }
    if(['subway','tram'].includes(active?.source?.default_transport_mode)){
      const label={'overview:tram':'电车线路概览','mode:1':'地铁','mode:0':'有轨电车','mode:11':'无轨电车','mode:3':'公交',all:'综合交通'}[choice]||'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='overview:tram'?'每条电车线路显示班次最多的一个代表方向，减少重叠；可切换完整电车、公交或单条线路。':'当前显示'+label+'；同线方向和支线归组，保留城市区域背景。可切换交通类型、单条线路或全部交通；放大可查看站点。';
    }
    if(active?.source?.copenhagen_overview){
      const label=choice==='copenhagen-rail'?'地铁与 S-tog 概览':choice==='copenhagen-metro'?'地铁概览':choice==='copenhagen-s-train'?'S-tog 概览':choice==='all'?'全部交通':choice==='mode:1'?'完整地铁':choice==='mode:109'?'完整 S-tog':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示全国汇总数据包中的全部线路，图面较密集；可切回城市轨道概览或选择单条城市线路。':'每条轨道线路默认显示班次最多的一个代表方向，以减少重叠；可切换完整方向与支线，或选择单条城市线路。';
    }
    if(active?.source?.berlin_overview){
      const label=choice==='berlin-u-bahn'?'U-Bahn 概览':choice==='berlin-s-bahn'?'S-Bahn 概览':choice==='berlin-rail'?'U-Bahn 与 S-Bahn 概览':choice==='berlin-tram'?'有轨电车概览':choice==='mode:900'?'完整有轨电车':choice==='mode:400'?'完整 U-Bahn':choice==='mode:109'?'完整 S-Bahn':choice==='all'?'全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 VBB 数据包全部线路，图面非常密集；可切回 U-Bahn 或 S-Bahn 概览。':'概览中每条线路只绘制班次最多的一个代表方向；可切换另一种轨道交通、完整方向或单条城市线路。';
    }
    if(active?.source?.cologne_overview){
      const label=choice==='cologne-stadtbahn'?'Stadtbahn 概览':choice==='all'?'VRS 全部交通':choice==='mode:0'?'完整有轨电车':choice==='mode:2'?'铁路':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'科隆'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='cologne-stadtbahn'?'默认聚焦科隆市内，每条 Stadtbahn 线路显示一个代表方向；可切换单线、完整方向或 VRS 全部交通。':choice==='all'?'当前显示覆盖周边地区的完整 VRS 数据包，线路较密集；可切回科隆 Stadtbahn 概览。':'当前显示所选交通类型或线路；可切回科隆 Stadtbahn 概览。';
    }
    if(active?.source?.mannheim_overview){
      const label=choice==='mannheim-tram'?'有轨电车概览':choice==='all'?'RNV 全部交通':choice==='mode:0'?'完整有轨电车':choice==='mode:3'?'完整公交':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Mannheim'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='mannheim-tram'?'默认聚焦 Mannheim 市内主要有轨电车，每条线只显示一个代表方向；可选单线、公交或完整 RNV 数据。':choice==='all'?'当前显示 RNV 全部区域线路，线路较密集；可切回 Mannheim 有轨电车概览。':'当前显示所选线路或交通类型；可切回 Mannheim 有轨电车概览。';
    }
    if(active?.source?.lille_rail_overview){
      const label=choice==='lille-rail'?'城市轨道概览':choice==='lille-metro'?'地铁概览':choice==='lille-tram'?'有轨电车概览':choice==='all'?'全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Lille'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 ilévia 全部公交、地铁和电车方向，图面较密集；可切回城市轨道概览。':'默认只显示 M1、M2 和通往 Roubaix、Tourcoing 的有轨电车代表方向。此 GTFS 没有 shapes 轨迹，线段仅按相邻站点连接，不代表精确道路或轨道走向。';
    }
    if(active?.source?.lyon_rail_overview){
      const label=choice==='lyon-metro'?'地铁 A–D 概览':choice==='lyon-tram'?'有轨电车概览':choice==='lyon-rail'?'地铁与电车概览':choice==='all'?'TCL 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Lyon'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 TCL 都会区全部线路，图面非常密集；可切回地铁或电车概览。':'每条地铁或电车线路显示一个覆盖站点最多的代表方向。多数班次没有 GTFS shapes，线段只连接相邻站点，不代表精确轨道走向。';
    }
    if(active?.source?.marseille_rail_overview){
      const label=choice==='marseille-rail'?'地铁与电车概览':choice==='marseille-metro'?'地铁概览':choice==='marseille-tram'?'电车概览':choice==='all'?'RTM 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Marseille'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 RTM 全部公交、地铁、电车和轮渡，图面较密集；可切回城市轨道概览。':'默认显示 M1、M2、T1–T3 各一个完整代表方向，并使用 RTM GTFS 提供的轨迹；可切换单线、公交或轮渡。';
    }
    if(active?.source?.bogota_core_overview){
      const label=choice==='bogota-core'?'常规干线与缆车':choice==='bogota-trunk'?'干线公交':choice==='bogota-local'?'接驳与城区公交':choice==='all'?'全部交通':'所选服务';
      $('region-map-title').textContent=`Bogotá · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'完整数据包含反向、区间及不同停站版本，图面非常密集；可切回常规干线或选择单条服务。':'概览按运营类别和线路编号归组，每组选择有真实轨迹且班次最多的一个代表方向；其他方向、区间服务和时刻表仍可查询。';
    }
    if(active?.source?.metz_mettis_overview){
      const label=choice==='metz-mettis'?'METTIS A/B 概览':choice==='metz-lianes'?'METTIS 与 LIANES':choice==='metz-citeis'?'CITEIS 市区线路':choice==='all'?'Le Met’ 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Metz'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 Le Met’ 全部线路和方向，图面较密集；可切回 METTIS 与 LIANES 核心线。':'每条核心公交线只显示一个覆盖站点最多的代表方向，使用 Le Met’ GTFS 的线路轨迹；可切换 METTIS A/B、CITEIS 或单线。';
    }
    if(active?.source?.nantes_core_overview){
      const label=choice==='nantes-core'?'电车与 Busway 概览':choice==='nantes-tram'?'电车概览':choice==='nantes-busway'?'Busway 概览':choice==='nantes-chronobus'?'Chronobus 主干线':choice==='all'?'Naolib 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Nantes'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 Naolib 都会区全部线路和方向，图面较密集；可切回电车与 Busway 概览。':'每条主干线只显示一个覆盖站点最多的代表方向，使用 Naolib GTFS 的轨迹；可切换 Chronobus、轮渡或单线。';
    }
    if(active?.source?.strasbourg_tram_overview){
      const label=choice==='strasbourg-tram'?'电车 A–F 概览':choice==='strasbourg-bhns'?'快速公交 G/H 概览':choice==='all'?'CTS 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Strasbourg'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 CTS 全部公交和电车方向，图面较密集；可切回电车概览。':'每条线路只显示覆盖站点最多的一个代表方向。此 GTFS 缺少 shapes 轨迹，线段按相邻站点连接，不代表精确道路或轨道走向。';
    }
    if(active?.source?.manila_rail_overview){
      const label=choice==='manila-core'?'LRT 与 MRT 概览':choice==='manila-rail'?'城市轨道与 PNR MC':choice==='all'?'全部交通':choice==='mode:3'?'完整公交':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Manila'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'||choice==='mode:3'?'当前显示大量公交方向，图面非常密集；可切回 LRT 与 MRT 概览。':'默认只显示 LRT 1、LRT 2、MRT-3 各一个有轨迹的代表方向；可切换 PNR MC、单线或完整交通数据。';
    }
    if(active?.source?.helsinki_rail_overview){
      const label=choice==='helsinki-core'?'市区轨道概览':choice==='helsinki-rapid'?'地铁与轻轨概览':choice==='helsinki-metro'?'地铁概览':choice==='helsinki-light-rail'?'轻轨 15':choice==='helsinki-tram'?'市区电车概览':choice==='helsinki-commuter'?'市郊铁路概览':choice==='all'?'HSL 全部交通':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'赫尔辛基'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'||choice==='mode:701'?'当前显示 HSL 都会区大量公交及轨道方向，图面非常密集；可切回市区轨道概览。':choice==='helsinki-rapid'?'当前只显示 M1、M2 和轻轨 15；可切回市区轨道概览增加电车。':'默认显示 M1、M2、轻轨 15 和电车 1–10，各线只选一个带轨迹的代表方向；可切换单线、市郊铁路或完整网络。';
    }
    if(active?.source?.mikkeli_local_overview){
      const label=choice==='mikkeli-core'?'市区公交概览':choice==='mikkeli-local'?'市内公交概览':choice==='mikkeli-local-full'?'市内公交完整方向':choice==='mikkeli-moppe'?'Moppe 接驳':choice==='all'?'完整区域公交':'所选公交';
      $('region-map-title').textContent=`${active.region?.city||'Mikkeli'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 GTFS 中全部市内与区域线路，图面较密集；可切回市区公交概览。':choice==='mikkeli-core'?'默认显示穿过市区的 11 条常规公交，每条仅选一个覆盖城区站点较多的方向；10 路、Moppe 和区域线路可在菜单中切换。':'当前显示所选公交服务；市界外路段可通过“查看完整线路”查看。';
    }
    if(TransitMapViews.isStJohnsMetrobus(active)){
      const label={'st-johns-metrobus-routes':'Metrobus 全部线路概览','st-johns-metrobus-frequent':'Metrobus 核心线路',all:'Metrobus 全部方向与支线'}[choice]||'Metrobus 所选线路';
      $('region-map-title').textContent=`${active.region.city} · ${label}`;
      $('region-map-range-hint').textContent=choice==='st-johns-metrobus-routes'
        ?'每条线路显示一个代表方向。可在下拉菜单切换核心高频线路、单条线路或全部方向。'
        :choice==='all'?'当前显示全部方向与支线。可切回线路概览，或选择单条线路。':defaultMapRangeHint;
    }
    if(TransitMapViews.isQuebecRtc(active)){
      const label={'quebec-rtc-core':'Métrobus 主干线概览','quebec-rtc-routes':'RTC 全部线路概览',all:'RTC 全部方向与支线'}[choice]||'RTC 单条线路';
      $('region-map-title').textContent=active.region.city+' · '+label;
      $('region-map-range-hint').textContent=choice.startsWith('quebec-rtc-')
        ?'每条线路显示一个代表方向。可选择单条线路查看各方向和支线。'
        :choice==='all'?'当前显示全部方向和支线，可切回概览或选择单条线路。':defaultMapRangeHint;
    }
    if(TransitMapViews.isCalgaryTransit(active)){
      const label={'calgary-core':'CTrain 与 MAX 概览','calgary-rail':'CTrain 轻轨','calgary-max':'MAX 公交','calgary-routes':'全部线路概览',all:'全部方向与支线'}[choice]||'所选线路';
      $('region-map-title').textContent=`${active.region.city} · ${label}`;
      $('region-map-range-hint').textContent=choice==='calgary-core'
        ?'默认显示 CTrain 轻轨与 MAX 公交，每条线路绘制一个代表方向。可在下拉菜单切换交通类型、单条线路或全部方向。'
        :choice==='all'?'当前显示全部方向与支线。可切回 CTrain 与 MAX 概览，或选择单条线路。'
        :choice.startsWith('calgary-')?'每条线路显示一个代表方向。可选择单条线路查看各方向与支线。':defaultMapRangeHint;
    }
    if(active?.source?.ottawa_overview){
      const label={'ottawa-core':'轨道与公交概览','ottawa-rail':'O-Train 轨道','ottawa-bus':'公交概览','ottawa-routes':'全部线路概览',all:'全部方向与分支'}[choice]||'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'渥太华'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示全部方向和停站分支，图面较密集；可切回概览或选择单线。':choice==='ottawa-core'?'默认显示 O-Train 轨道与数据包中班次较多的 8 条公交，每条仅显示一个有真实 GTFS 轨迹的代表方向；完整线路及时刻表均保留。':'每条线路显示一个代表方向；可切换全部方向与分支，或选择单线。';
    }
    if(active?.source?.oulu_urban_overview){
      const label=choice==='oulu-urban'?'主要市区公交概览':choice==='oulu-trunk'?'骨干公交概览':choice==='oulu-urban-full'?'市区公交完整方向':choice==='all'?'全部区域公交':'所选公交';
      $('region-map-title').textContent=`${active.region?.city||'Oulu'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 Waltti–Oulu 全部区域线路，图面较密集；可切回市区公交概览，或点击“查看完整线路”查看市外路段。':choice==='oulu-urban'?'默认聚焦 Oulu 市区，显示 10 条主要公交线路各一个代表方向；可切换骨干线、单线或完整区域网络。':'当前显示所选公交服务；市界外路段可通过“查看完整线路”查看。';
    }
    if(active?.source?.turku_urban_overview){
      const label=choice==='turku-core'?'市区骨干线路概览':choice==='turku-core-full'?'市区骨干线完整方向':choice==='all'?'全部区域线路':'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'Turku'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 Föli 数据包全部区域线路，图面较密集；可切回 Turku 市区骨干线路概览。':choice==='turku-core'?'默认聚焦 Turku 市区，显示 15 条高频骨干线路各一个代表方向；可切换完整方向、单条线路或全部区域网络。':'当前显示所选公交服务；点击“查看完整线路”可查看市外路段。';
    }
    if(active?.source?.vaasa_urban_overview){
      const label=choice==='vaasa-core'?'市区主要公交概览':choice==='vaasa-core-full'?'1–8 路完整方向':choice==='all'?'全部区域公交':'所选公交';
      $('region-map-title').textContent=`${active.region?.city||'Vaasa'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 Waltti–Vaasa 全部方向与周边线路，图面较密集；可切回市区主要线路。':choice==='vaasa-core'?'默认聚焦 Vaasa 市区，显示 1–8 路各一个有 GTFS 轨迹的代表方向；可切换完整方向、单线或全部区域线路。':'当前显示所选公交线路；点击“查看完整线路”可查看市外路段。';
    }
    if(active?.source?.hamburg_overview){
      const label={'hamburg-ubahn':'U-Bahn 概览','hamburg-sbahn':'S-Bahn 概览','hamburg-rail':'U-Bahn 与 S-Bahn 概览',all:'全部交通'}[choice]||'所选线路';
      $('region-map-title').textContent=`${active.region?.city||'地区'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示 HVV 数据包全部线路，图面较密集；可切回轨道概览。':'每条 U-Bahn 或 S-Bahn 线路只显示一个代表方向；可选择单线或查看全部交通。';
    }
    if(active?.source?.paris_rail_overview){
      const label=choice==='paris-rer'?'RER A–E 概览':choice==='paris-transilien'?'RER 与 Transilien':choice==='all'?'全部班次与支线':'所选铁路';
      $('region-map-title').textContent=`${active.region?.city||'巴黎'} · ${label}线路图`;
      $('region-map-range-hint').textContent=choice==='all'?'当前显示全部铁路班次和接驳公交站点；无官方轨迹的班次仅显示站点。':'线路使用 IDFM 官方地理轨迹；可切换单线或其他铁路。此数据源不含巴黎地铁全网。';
    }
    if(active?.source?.amiens_overview){
      $('region-map-title').textContent=`${active.region?.city||'Amiens'} · ${choice==='amiens-nemo'?'Nemo 主干线':choice==='all'?'Ametis 全部线路':'所选公交'}线路图`;
      $('region-map-range-hint').textContent=choice==='amiens-nemo'?'默认显示 N1–N4 的一个代表方向，保留城市街区背景；可选单线或查看完整 Ametis 网络。':choice==='all'?'当前显示 Ametis 城市公交全部方向及支线，线路较密集；可切回 Nemo 主干线。':'当前显示所选公交线路的方向及支线；可切回 Nemo 主干线概览。';
    }
    if(active?.map_view?.kind==='representative_city_services'){
      $('region-map-range-hint').textContent+=' '+active.map_view.message+' 缺少轨迹的服务仅显示站点。';
    }
    if(choice==='capital-bus'){
      $('region-map-title').textContent=`${active.region?.city||'地区'} · 首都地区公交线路图`;
      $('region-map-range-hint').textContent='当前显示首都地区及相邻自治市公交；浅蓝为海水，米色为官方陆地。可选择单条线路或切换全国线路。';
    }
    if(active?.region?.country_code==='BM'){
      $('region-map-title').textContent='百慕大 · 公交与渡轮线路图（Hamilton）';
      $('region-map-range-hint').textContent='默认显示百慕大完整交通范围；浅蓝为海面、米色为陆地，黑线为 Hamilton 市界。实线为公交、虚线为渡轮；可放大查看站点。';
    }
    try{
      if(active?.source?.vancouver_overview){
        const label={'vancouver-core':'轨道与骨干公交','vancouver-rail':'轨道与 SeaBus','vancouver-bus':'公交概览','vancouver-routes':'综合交通概览',all:'全部方向与分支'}[choice]||'所选服务';
        $('region-map-title').textContent=`${active.region?.city||'温哥华'} · ${label}线路图`;
        $('region-map-range-hint').textContent=regionMapView.scope==='network'?'当前显示所选线路的完整大温哥华范围，包含机场、列治文、素里和 WCE 远端。点击“返回城市范围”聚焦温哥华。':'默认聚焦温哥华市区，市外线路在视野边缘截断，避免远端把市区挤小；全部公交及时刻表保留。点击“查看完整线路”查看大温哥华全程。';
      }
      if(active?.source?.geography_notice){
        $('region-map-title').textContent='STO · 加蒂诺与渥太华跨河公交线路图';
        $('region-map-range-hint').textContent=active.source.geography_notice;
      }
      await regionMapRenderer.render({network,choice,lines,tokyo,wards:active?outlineMapBackground():outlinePreview.outline.geojson,view:regionMapView,selected:active?selectedStation:null,journey:active?journeyPath:null,displayName,wardCenter,hubs:regionHubs,label:drawStationLabel});
    }catch(error){$('region-status').textContent=`地图绘制失败：${error.message}`;}
  }
  function chooseRegionStation(marker){
    if(!marker)return;
    const {line,station}=marker;
    selectedStation={lineId:line.id,stationId:station.id,name:station.name,color:TransitMapColors.lineColor(line)};
    if(mapJourneyMode&&!$('region-route-button').disabled)selectJourneyByMap(line,station);
    else renderMap();
  }
  function syncMapJourneyMode(){
    const button=$('region-query-toggle');
    button.disabled=$('region-route-button').disabled;
    button.textContent=mapJourneyMode?'退出查询':'开启两站查询';
    button.setAttribute('aria-pressed',String(mapJourneyMode));
    $('region-query-reset').hidden=!mapJourneyMode;
    $('region-query-reset').disabled=button.disabled;
    $('region-query-prompt').textContent=mapJourneyMode?'两站查询已开启：依次点击地图上的起点和终点。':'默认点击站点只显示站名；开启两站查询后，点选两站计算路线。';
  }
  function resetMapJourneySelection(){
    journeyRequestVersion++;
    journeyPath=null;
    $('region-origin').value='';$('region-destination').value='';
    $('region-route-result').textContent=mapJourneyMode?'请点击地图上的起点站。':'选择起点和终点，或开启地图两站查询。';
    renderMap();
  }
  function applyRegionMapView(){ scheduleRegionMapRender(); }
  function scheduleRegionMapRender(){
    if((!active&&!outlinePreview)||regionMapRenderFrame!==null)return;
    regionMapRenderFrame=requestAnimationFrame(()=>{
      regionMapRenderFrame=null;
      renderMap();
    });
  }
  function zoomRegionMap(factor,anchorX=.5,anchorY=.5){
    const oldW=regionMapView.w,nextW=Math.min(5000,Math.max(90,oldW*factor)),nextH=nextW*regionMapView.h/oldW;
    const ax=regionMapView.x+oldW*anchorX,ay=regionMapView.y+regionMapView.h*anchorY;
    regionMapView.x=ax-nextW*anchorX;regionMapView.y=ay-nextH*anchorY;regionMapView.w=nextW;regionMapView.h=nextH;applyRegionMapView();scheduleRegionMapRender();
  }
  function drawStationLabel(svg,x,y,name,color,ns,unit,view){
    const width=Math.max(68,Array.from(String(name)).reduce((n,ch)=>n+(ch.charCodeAt(0)>255?14:8),0)+24)*unit,height=32*unit,pad=12*unit;
    let left=x+pad,top=y-height-pad;
    if(left+width>view.x+view.w-pad)left=x-width-pad;
    if(left<view.x+pad)left=view.x+pad;
    if(top<view.y+pad)top=y+pad;
    if(top+height>view.y+view.h-pad)top=view.y+view.h-height-pad;
    const group=document.createElementNS(ns,'g');group.setAttribute('class','region-station-label');group.setAttribute('pointer-events','none');
    const rect=document.createElementNS(ns,'rect');rect.setAttribute('x',left);rect.setAttribute('y',top);rect.setAttribute('width',width);rect.setAttribute('height',height);rect.setAttribute('rx',3*unit);rect.setAttribute('vector-effect','non-scaling-stroke');group.append(rect);
    const accent=document.createElementNS(ns,'rect');accent.setAttribute('x',left);accent.setAttribute('y',top);accent.setAttribute('width',4*unit);accent.setAttribute('height',height);accent.setAttribute('fill',color);accent.setAttribute('vector-effect','non-scaling-stroke');group.append(accent);
    const text=document.createElementNS(ns,'text');text.setAttribute('x',left+14*unit);text.setAttribute('y',top+22*unit);text.setAttribute('style',`font-size:${14*unit}px`);text.textContent=name;group.append(text);svg.append(group);
  }
  function selectJourneyByMap(line,station){
    if(!mapJourneyMode||$('region-route-button').disabled)return;
    const value=JSON.stringify([line.id,station.id]);
    journeyRequestVersion++;
    journeyPath=null;
    if(!$('region-origin').value||$('region-destination').value){selectJourneyValue('origin',value);$('region-destination').value='';$('region-route-result').textContent=`起点：${displayName(station.name)}。请点击终点站。`;}
    else {selectJourneyValue('destination',value);calculateRegionJourney();return;}
    renderMap();
  }
  async function calculateRegionJourney(){
    const start=routeOptions.get($('region-origin').value),finish=routeOptions.get($('region-destination').value);
    const version=++journeyRequestVersion,target=active;
    journeyPath=null;
    if(!start||!finish){$('region-route-result').textContent='请选择起点和终点站。';renderMap();return;}
    const originValue=$('region-origin').value,destinationValue=$('region-destination').value;
    $('region-route-result').textContent='正在查询可用班次…';renderMap();
    try{
      const result=await post('/api/journey',{city_id:target.city_id,origin:{line_id:start.line.id,station_id:start.station.id},destination:{line_id:finish.line.id,station_id:finish.station.id},depart_at:TransitJourney.departure($('region-journey-date'),$('region-journey-time'))});
      if(version!==journeyRequestVersion||active!==target||$('region-origin').value!==originValue||$('region-destination').value!==destinationValue)return;
      $('region-route-result').innerHTML=TransitJourney.resultHTML(result,displayName(start.station.name),displayName(finish.station.name),displayName);
      const lines=new Map(active.lines.map(line=>[line.id,line]));
      journeyPath=(result.path||[]).map(point=>({line:lines.get(point.lineId),station:lines.get(point.lineId)?.stations.find(station=>station.id===point.stationId),transferFromPrev:point.transferFromPrev})).filter(point=>point.station);
      if(journeyPath.length)$('region-line-select').value=active.source?.default_transport_mode==='subway'&&journeyPath.every(p=>String(p.line?.route_type)==='1')?'mode:1':active.source?.default_transport_mode==='urban_rail'&&journeyPath.every(p=>['1','2'].includes(String(p.line?.route_type)))?'urban-rail':active.source?.default_transport_mode==='train'&&journeyPath.every(p=>String(p.line?.route_type)==='2')?'rail':'all';
    }catch(error){if(version===journeyRequestVersion&&active===target&&$('region-origin').value===originValue&&$('region-destination').value===destinationValue)$('region-route-result').textContent=`查询失败：${error.message}`;}
    renderMap();
  }
  function updateTranslateButton(){
    if(!translating)$('region-translate').textContent=$('region-line-select').value==='all'?'翻译全部线路':$('region-line-select').value==='overview:tram'?'翻译电车概览':$('region-line-select').value.startsWith('copenhagen-')||$('region-line-select').value.startsWith('berlin-')||$('region-line-select').value.startsWith('hamburg-')?'翻译当前轨道概览':$('region-line-select').value.startsWith('mode:')?'翻译当前交通类型':$('region-line-select').value==='urban-rail'?'翻译地铁与铁路':$('region-line-select').value==='rail'?'翻译铁路线路':'翻译当前线路';
  }
  async function refreshTranslatedNames(){
    if(!active)return;
    Array.from($('region-line-select').options).forEach((option)=>{
      if(/^\d+$/.test(option.value))option.textContent=displayName(active.lines[Number(option.value)].name);
      else if(option.value.startsWith('route:')){
        const line=selectedMapLines(active,option.value)[0];
        if(line)option.textContent=`${line.route_id} · ${displayName(line.route_name||line.name)}`;
      }
    });
    for(const item of journeyOptions)item.search=journeySearchKey([item.station.name,displayName(item.station.name),...item.lineNames].join(' '));
    renderJourneyChoices('origin');renderJourneyChoices('destination');
    renderMap();
  }
  async function translateCurrentLine(){
    if(!active||translating)return;
    const target=active,version=pageVersion,selected=$('region-line-select').value;
    const lines=selectedMapLines(active,selected);
    const texts=[...new Set(lines.flatMap(line=>[line.name,line.short_name,line.route_name,line.headsign,...line.stations.filter(s=>!s.is_shape_point).map(s=>s.name)]).filter(name=>typeof name==='string'&&name.trim()).map(name=>name.trim()))];
    if(!texts.length)return;
    const status=$('region-translation-status');
    translating=true;$('region-translate').disabled=true;$('region-translate').textContent='翻译中…';
    let processed=0,resolved=0,translated=0,failed=0;
    try{
      for(let offset=0;offset<texts.length;offset+=20){
        if(active!==target)break;
        status.textContent=`正在翻译 ${processed}/${texts.length} 个名称，已处理的译名会即时显示…`;
        const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),65000);
        translationController=controller;
        let data;
        try{
          const response=await fetch('/api/regions/translate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({texts:texts.slice(offset,offset+20),city_id:target.city_id,source_id:target.source?.id,imported_at:target.imported_at}),signal:controller.signal});
          data=await response.json();if(!response.ok)throw new Error(data.error||`请求失败 (${response.status})`);
        }finally{clearTimeout(timer);if(translationController===controller)translationController=null;}
        if(active!==target)break;
        target.translations={...(target.translations||{}),...data.translations};
        processed+=data.requested;resolved+=data.resolved;translated+=data.translated;failed+=(data.failed||[]).length;
        await refreshTranslatedNames();
        if(data.unavailable){failed+=texts.length-processed;status.textContent=`已处理 ${resolved}/${texts.length} 个名称（${translated} 个译名发生变化）。${failed} 个保留原文：在线翻译暂不可用或额度已用完，点击翻译可重试。`;return;}
      }
      if(active===target)status.textContent=`已处理 ${resolved}/${texts.length} 个名称（${translated} 个译名发生变化）。${failed?`${failed} 个暂未翻译，保留原文，点击翻译可重试。`:'译名已保存；地图与起终点选项已同步。'}`;
    }catch(error){if(active===target)status.textContent=`已处理 ${resolved}/${texts.length} 个名称；${error.name==='AbortError'?'翻译请求超时':`翻译失败：${error.message}`}。其余名称保留原文，点击翻译可重试。`;}
    finally{if(version===pageVersion){translating=false;$('region-translate').disabled=!active?.lines?.length;updateTranslateButton();}}
  }
  async function setAsHomeCity(){
    const target=active,version=pageVersion,choice=cityOptions.find(item=>item.id===$('region-city').value);
    if(!target&&!choice)return;
    if(!target){
      const dialog=$('region-home-confirm');
      const proceed=await new Promise(resolve=>{
        dialog.addEventListener('close',()=>resolve(dialog.returnValue==='continue'),{once:true});
        dialog.returnValue='';dialog.showModal();
      });
      if(!proceed){$('region-results').scrollIntoView({behavior:'smooth',block:'center'});$('region-results').querySelector('.region-select')?.focus();return;}
      if(version!==pageVersion||$('region-city').value!==choice.id)return;
    }
    const button=$('region-set-home');button.disabled=true;
    try{
      if(target)localStorage.setItem('transit-map-view:'+target.city_id,$('region-line-select').value);
      await post('/api/home-region',target?{region_id:target.city_id}:{country:cityCountryCode,city_choice:choice.id});
      if(version===pageVersion){button.textContent='已设为常驻城市';$('region-status').textContent=target?`已使用 ${target.source?.name||'当前数据源'} 设置常驻城市。`:`已将 ${choice.name} 设为常驻城市，可稍后选择数据源。`;}
    }catch(error){if(version===pageVersion)$('region-status').textContent=`设置常驻城市失败：${error.message}`;}
    finally{if(version===pageVersion)syncOutlineControls();}
  }
  $('region-search-form').addEventListener('submit',(event)=>{event.preventDefault();search();});
  $('region-search-form').addEventListener('reset',resetRegionSearch);
  $('region-country').addEventListener('change',()=>{
    invalidateCityChoices();
    if($('region-country').value)loadCityChoices();
  });
  $('region-country-retry').addEventListener('click',loadCountryChoices);
  $('region-city-filter').addEventListener('input',renderCityChoices);
  $('region-city').addEventListener('change',()=>{clearSourceSearch();$('region-search-submit').disabled=!$('region-city').value;syncOutlineControls();if($('region-city').value)search();});
  $('region-outline-import').addEventListener('click',()=>loadCityOutline());
  $('region-outline-upload').addEventListener('click',()=>{$('region-outline-file').value='';$('region-outline-file').click();});
  $('region-outline-file').addEventListener('change',uploadCityOutline);
  $('region-outline-remove').addEventListener('click',()=>{
    const network=active||outlinePreview;if(!network)return;
    // Cancel an in-flight outline action before removing the current overlay.
    cancelOutlineOperation();cityOutlines.delete(network.region?.city_choice);outlineMapCache=null;
    setOutlineSearchProgress({id:network.region?.city_choice},'轮廓已移除，可再次搜索加载','cancelled');
    if(!active){outlinePreview=null;regionMapRenderer.clear();}
    syncMapOutlineNote();renderMap();
    $('region-outline-status').textContent=active?'已移除导入轮廓，保留原有行政区背景和线路。':'已移除城市轮廓，再次搜索数据源可重新加载。';
  });
  $('region-city-retry').addEventListener('click',()=>loadCityChoices(true));
  $('region-line-select').addEventListener('change',()=>{
    if(active?.source?.vancouver_overview){
      TransitRegionMap.fitView($('region-map'),regionMapView,true);
      delete regionMapView.projectionKey;
    }
    updateTranslateButton();renderMap();
  });
  $('region-map-scope').addEventListener('click',()=>{
    regionMapView.scope=regionMapView.scope==='network'?'city':'network';
    renderMap();
  });
  $('region-more-sources').addEventListener('click',()=>{sourcesExpanded=!sourcesExpanded;renderSources();});
  $('region-translate').addEventListener('click',translateCurrentLine);
  $('region-set-home').addEventListener('click',setAsHomeCity);
  $('region-clear-source').addEventListener('click',clearCurrentSource);
  $('region-journey-date').addEventListener('change',calculateRegionJourney);
  $('region-journey-time').addEventListener('change',calculateRegionJourney);
  $('region-route-button').addEventListener('click',calculateRegionJourney);
  $('region-query-toggle').addEventListener('click',()=>{
    mapJourneyMode=!mapJourneyMode;
    syncMapJourneyMode();resetMapJourneySelection();
  });
  $('region-query-reset').addEventListener('click',resetMapJourneySelection);
  for(const which of ['origin','destination']){
    let timer;
    $(`region-${which}-search`).addEventListener('input',()=>{
      const version=pageVersion;clearTimeout(timer);timer=setTimeout(()=>{if(version===pageVersion&&active)renderJourneyChoices(which);},100);
    });
  }
  $('region-origin').addEventListener('change',()=>{journeyPath=null;if($('region-origin').value&&$('region-destination').value)calculateRegionJourney();else renderMap();});
  $('region-destination').addEventListener('change',()=>{journeyPath=null;if($('region-origin').value&&$('region-destination').value)calculateRegionJourney();else renderMap();});
  $('region-zoom-in').addEventListener('click',()=>zoomRegionMap(.72));
  $('region-zoom-out').addEventListener('click',()=>zoomRegionMap(1/.72));
  $('region-zoom-reset').addEventListener('click',()=>{resetRegionMapView();applyRegionMapView();scheduleRegionMapRender();});
  const regionMapWrap=$('region-map').parentElement;
  regionMapWrap.addEventListener('click',event=>{
    if(event.target.closest('.region-map-controls')||regionMapDidDrag)return;
    chooseRegionStation(regionMapRenderer.hit(event));
  });
  regionMapWrap.addEventListener('pointerleave',()=>{if(!regionPan)$('region-map').style.cursor='default';});
  regionMapWrap.addEventListener('lostpointercapture',()=>{regionPan=null;$('region-map').style.cursor='default';});
  $('region-map').addEventListener('keydown',event=>{
    if(!active||!['ArrowRight','ArrowLeft','Enter',' '].includes(event.key))return;
    event.preventDefault();
    const choice=$('region-line-select').value,lines=selectedMapLines(active,choice);
    const stations=lines.flatMap(line=>line.stations.filter(s=>!s.is_shape_point).map(station=>({line,station})));
    if(!stations.length)return;
    const index=stations.findIndex(m=>m.line.id===selectedStation?.lineId&&m.station.id===selectedStation?.stationId);
    const next=event.key==='ArrowLeft'?(index<=0?stations.length-1:index-1):event.key==='ArrowRight'?(index+1)%stations.length:Math.max(0,index);
    if(event.key==='Enter'||event.key===' ')chooseRegionStation(stations[next]);
    else{const {line,station}=stations[next];selectedStation={lineId:line.id,stationId:station.id,name:station.name};renderMap();}
  });
  // Recompute CSS-pixel sizes after layout changes. Canvas paths and projected
  // station groups are cached across panning, zooming and station selection.
  let regionMapSize='';
  const regionMapResizeObserver=new ResizeObserver(entries=>{
    const rect=entries[0]?.contentRect;
    if(!rect)return;
    const next=`${Math.round(rect.width)}x${Math.round(rect.height)}`;
    if(next===regionMapSize)return;
    regionMapSize=next;scheduleRegionMapRender();
  });
  regionMapResizeObserver.observe($('region-map'));
  $('region-map-controls').addEventListener('pointerdown',event=>event.stopPropagation());
  regionMapWrap.addEventListener('wheel',event=>{if(event.target.closest('.region-map-controls'))return;event.preventDefault();const point=TransitRegionMap.pointer($('region-map'),event);if(point)zoomRegionMap(event.deltaY<0?.85:1/.85,(point.x-regionMapView.x)/regionMapView.w,(point.y-regionMapView.y)/regionMapView.h);},{passive:false});
  regionMapWrap.addEventListener('pointerdown',event=>{if(event.button!==0||event.target.closest('.region-map-controls')||regionMapRenderer.hit(event))return;const point=TransitRegionMap.pointer($('region-map'),event);if(!point)return;regionMapDidDrag=false;regionPan={pointerId:event.pointerId,x:event.clientX,y:event.clientY,point};regionMapWrap.setPointerCapture(event.pointerId);});
  regionMapWrap.addEventListener('pointermove',event=>{if(!regionPan||regionPan.pointerId!==event.pointerId){$('region-map').style.cursor=regionMapRenderer.hit(event)?'pointer':'default';return;}const point=TransitRegionMap.pointer($('region-map'),event);if(!point)return;if(Math.abs(event.clientX-regionPan.x)+Math.abs(event.clientY-regionPan.y)>3){regionMapDidDrag=true;$('region-map').style.cursor='grabbing';}if(!regionMapDidDrag)return;regionMapView.x+=regionPan.point.x-point.x;regionMapView.y+=regionPan.point.y-point.y;$('region-map').setAttribute('viewBox',`${regionMapView.x} ${regionMapView.y} ${regionMapView.w} ${regionMapView.h}`);applyRegionMapView();});
  const endRegionPan=()=>{regionPan=null;$('region-map').style.cursor='default';if(regionMapDidDrag)setTimeout(()=>{regionMapDidDrag=false;},100);};
  regionMapWrap.addEventListener('pointerup',endRegionPan);regionMapWrap.addEventListener('pointercancel',endRegionPan);
  $('page-refresh').addEventListener('click',refreshPage);
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden&&active)loadActive().catch(()=>{});
  });
  async function initializeRegionSelection(){
    const version=pageVersion,params=new URLSearchParams(location.search);
    $('region-country').value='';$('region-city').value='';
    try{
      let region={country_code:params.get('country'),city:params.get('city'),city_choice:params.get('city_choice')};
      if(params.get('city_id')){
        const response=await fetch('/api/regions/active?'+new URLSearchParams({city_id:params.get('city_id')}),{cache:'no-store'});
        if(!response.ok)throw new Error('无法读取当前城市，请重新选择国家和城市。');
        const network=await response.json();region=network.region;
        if(!region)throw new Error('该城市已删除，请重新选择。');
      }
      await loadCountryChoices();
      if(version!==pageVersion||!region?.country_code)return;
      const country=region.selection_country_code||region.country_code;
      if(!countryChoices.some(item=>item.code===country))throw new Error('当前国家暂未收录在地区目录中。');
      $('region-country').value=country;
      await loadCityChoices();
      if(version!==pageVersion||$('region-country').value!==country)return;
      const name=cityTerm(region.directory_city||region.city);
      const exact=cityOptions.find(item=>item.id===region.city_choice);
      const matches=cityOptions.filter(item=>item.country_code===region.country_code&&[item.name,...(item.aliases||[])].some(value=>cityTerm(value)===name));
      const choice=exact||matches.find(item=>item.profile)||matches[0];
      if(!choice)throw new Error('当前城市暂未匹配到目录，请从城市列表中选择。');
      $('region-city').value=choice.id;$('region-search-submit').disabled=false;syncOutlineControls();
      await search();
    }catch(error){if(version===pageVersion)$('region-status').textContent=error.message;}
  }
  initializeRegionSelection();
  fetch('/api/state',{cache:'no-store'}).then(r=>r.json()).then(data=>{$('region-home-link').textContent=`${data.home_city||'北京'}${data.home_region==='active'?'交通':'地铁'}`;}).catch(()=>{});
  $('region-background-retry').addEventListener('click',()=>{if(active)loadRegionBackground(active.region,true);});
  window.addEventListener('pagehide',()=>{countrySequence++;countryController?.abort();citySequence++;cityController?.abort();backgroundSequence++;clearTimeout(backgroundTimer);backgroundController?.abort();outlineSequence++;outlineController?.abort();});
})();
