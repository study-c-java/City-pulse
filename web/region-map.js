/* Cached geography and canvas rendering for large regional feeds. */
window.TransitRegionMap = (() => {
  const ns = 'http://www.w3.org/2000/svg';
  const valid = p => p.lon != null && p.lat != null && Number.isFinite(Number(p.lon)) && Number.isFinite(Number(p.lat)) && Math.abs(Number(p.lon)) <= 180 && Math.abs(Number(p.lat)) <= 90;
  const extents = new WeakMap();
  const coverageCache = new WeakMap();
  const displayCache = new WeakMap();
  const pathCache = new WeakMap();
  function routePaths(line){
    if(pathCache.has(line))return pathCache.get(line);
    // Transilien's published timetable has no shapes. Joining consecutive
    // stops would draw long chords across Paris that are not railway tracks.
    if(line.suppress_stop_chords){
      pathCache.set(line,[]);return [];
    }
    const inputs=Array.isArray(line.geometry_paths)
      ?line.geometry_paths.map(path=>path.map(([lon,lat])=>({lon,lat})))
      :[line.stations||[]];
    const paths=[];
    for(const input of inputs){
      let current=[];
      for(const point of input){
        if(valid(point))current.push(point);
        else{if(current.length>1)paths.push(current);current=[];}
      }
      if(current.length>1)paths.push(current);
    }
    pathCache.set(line,paths);return paths;
  }
  function displayBackground(background){
    if(!background)return background;
    if(displayCache.has(background))return displayCache.get(background);
    const features=background.features||[];
    const regions=features.filter(feature=>!feature.properties?.outline&&!feature.properties?.background_land
      && ['Polygon','MultiPolygon'].includes(feature.geometry?.type)
      && feature.geometry.coordinates?.length);
    // Detailed region edges already define the exterior. Drawing the separate
    // coarse city polygon over them creates a second, conflicting perimeter.
    const visible=!background.keep_city_outline&&regions.length&&features.some(feature=>feature.properties?.outline)
      ?{...background,features:[...features.filter(feature=>feature.properties?.background_land),...regions]}:background;
    displayCache.set(background,visible);return visible;
  }
  function stationCoverage(background,network){
    if(!background||!network||network.outline_preview)return null;
    let cache=coverageCache.get(network);if(!cache){cache=new WeakMap();coverageCache.set(network,cache);}
    if(cache.has(background))return cache.get(background);
    const regions=(background.features||[]).map(feature=>{
      const geometry=feature.geometry,polygons=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
      return {polygons,bounds:outlineBounds({features:[feature]})};
    });
    const points=new Map();
    for(const line of network.lines||[])for(const p of line.stations||[])if(valid(p)&&!p.is_shape_point)points.set(`${Number(p.lon)},${Number(p.lat)}`,[Number(p.lon),Number(p.lat)]);
    const hasStops=!!points.size;
    if(!hasStops)for(const line of network.lines||[])for(const p of line.stations||[])if(valid(p))points.set(`${Number(p.lon)},${Number(p.lat)}`,[Number(p.lon),Number(p.lat)]);
    let covered=0;
    for(const point of points.values())if(regions.some(({polygons,bounds})=>bounds&&point[0]>=bounds[0]&&point[0]<=bounds[2]&&point[1]>=bounds[1]&&point[1]<=bounds[3]&&polygons.some(poly=>poly.length&&inRing(point,poly[0])&&!poly.slice(1).some(hole=>inRing(point,hole)))))covered++;
    const result={covered,total:points.size,ratio:points.size?covered/points.size:0,unit:hasStops?'站点':'线路坐标点'};cache.set(background,result);return result;
  }
  function outlineBounds(geojson){
    let west=Infinity,south=Infinity,east=-Infinity,north=-Infinity;
    for(const feature of geojson?.features||[]){
      const geometry=feature.geometry,polygons=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
      for(const polygon of polygons)for(const ring of polygon)for(const point of ring){
        const [lon,lat]=point;if(!valid({lon,lat}))continue;
        west=Math.min(west,Number(lon));south=Math.min(south,Number(lat));east=Math.max(east,Number(lon));north=Math.max(north,Number(lat));
      }
    }
    return Number.isFinite(west)&&west<east&&south<north?[west,south,east,north]:null;
  }
  function networkBounds(network){
    if(!network)return null;
    if(extents.has(network))return extents.get(network);
    // Outline previews fit genuine polygon coordinates without manufacturing
    // station records. Imported transit networks still use their station extent.
    if(network.outline_preview&&network.outline_bounds){extents.set(network,network.outline_bounds);return network.outline_bounds;}
    let west=Infinity,south=Infinity,east=-Infinity,north=-Infinity;
    const include=p=>{if(valid(p)){
      west=Math.min(west,Number(p.lon));south=Math.min(south,Number(p.lat));east=Math.max(east,Number(p.lon));north=Math.max(north,Number(p.lat));
    }};
    for(const line of network.lines||[]){
      for(const point of line.stations||[])include(point);
      for(const path of routePaths(line))for(const point of path)include(point);
    }
    if(!Number.isFinite(west))return null;
    const w=Math.floor(west*50)/50,s=Math.floor(south*50)/50;
    const bounds=[w,s,Math.max(w+.02,Math.ceil(east*50)/50),Math.max(s+.02,Math.ceil(north*50)/50)];
    extents.set(network,bounds);return bounds;
  }
  function contextBounds(network){
    const bounds=networkBounds(network);if(!bounds)return null;
    const [w,s,e,n]=bounds,padding=network.outline_preview ? .001 : .02,dx=Math.max(padding,(e-w)*.15),dy=Math.max(padding,(n-s)*.15);
    return [Math.max(-180,w-dx),Math.max(-90,s-dy),Math.min(180,e+dx),Math.min(90,n+dy)];
  }
  function backgroundForNetwork(background,network){
    if(background?.preserve_city_map)return background;
    const bounds=contextBounds(network);if(!background||!bounds)return background;
    // A city bbox touching a route bbox does not mean its polygon contains
    // any stops. Keep genuine nearby districts only after the backdrop matches.
    const coverage=stationCoverage(background,network);
    if(coverage?.total&&!coverage.covered)return {...background,features:[],display_bounds:bounds};
    const [w,s,e,n]=bounds;
    const features=(background.features||[]).filter(feature=>{
      const geometry=feature.geometry,polys=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[];
      let left=Infinity,right=-Infinity,top=-Infinity,bottom=Infinity;
      for(const poly of polys)for(const ring of poly)for(const [lon,lat] of ring){left=Math.min(left,lon);right=Math.max(right,lon);bottom=Math.min(bottom,lat);top=Math.max(top,lat);}
      return left<=e&&right>=w&&bottom<=n&&top>=s;
    });
    return {...background,features,display_bounds:bounds};
  }
  function projection(network,background=null,scope='city'){
    // Fit the complete city and its routes together, with one geographic
    // transform. Never resize the boundary independently from the railway.
    let bounds=contextBounds(network);if(!bounds)return null;
    const cityBounds=network.source?.map_city_display_bounds||background?.city_display_bounds||outlineBounds(displayBackground(background))||network.region?.selected_city_bounds;
    if(cityBounds&&scope!=='network'){
      const routeBounds=network.source?.fit_complete_urban_network&&!network.outline_preview?networkBounds(network):null;
      const frame=routeBounds?[Math.min(cityBounds[0],routeBounds[0]),Math.min(cityBounds[1],routeBounds[1]),
        Math.max(cityBounds[2],routeBounds[2]),Math.max(cityBounds[3],routeBounds[3])]:cityBounds;
      const padding=Number(network.source?.map_fit_padding)||.1;
      const [w,s,e,n]=frame,dx=Math.max(.01,(e-w)*padding),dy=Math.max(.01,(n-s)*padding);
      // Default to the selected city. Intercity endpoints must not shrink its
      // map to a corner; zooming out can still reveal their true coordinates.
      bounds=[w-dx,s-dy,e+dx,n+dy];
    }
    const [west,south,east,north]=bounds,cos=Math.cos((south+north)/2*Math.PI/180);
    const fitScale=Math.max(.5,Math.min(1,Number(network.source?.map_fit_scale)||1));
    const fit=Math.min(920/Math.max((east-west)*cos,1e-6),570/Math.max(north-south,1e-6))*fitScale;
    const project=p=>[500+(Number(p.lon)-(west+east)/2)*cos*fit,325-(Number(p.lat)-(south+north)/2)*fit];
    const clip=[project({lon:west,lat:north}),project({lon:east,lat:south})];
    return {project,bounds,clip,routeClip:cityBounds&&scope!=='network'?clip:null,
      key:JSON.stringify([network.region?.city_choice||network.region?.city,scope,!!cityBounds,bounds,fitScale])};
  }
  function syncProjectionView(svg,view,geography){
    // The viewBox belongs to a specific geographic transform. Reusing a view
    // after the city arrives (or after switching scope) retains the old zoom.
    fitView(svg,view,view.projectionKey!==geography.key);
    view.projectionKey=geography.key;
    svg.dataset.mapScope=view.scope||'city';
    svg.dataset.mapBounds=geography.bounds.join(',');
  }
  function fitView(svg,view,reset=false){
    const rect=svg.getBoundingClientRect(),aspect=rect.width&&rect.height?rect.width/rect.height:1000/650;
    const baseWidth=Math.max(1000,650*aspect),baseHeight=baseWidth/aspect;
    const zoom=reset?1:(view.baseWidth||1000)/view.w;
    const cx=reset?500:view.x+view.w/2,cy=reset?325:view.y+view.h/2;
    const w=baseWidth/zoom,h=baseHeight/zoom;
    Object.assign(view,{x:cx-w/2,y:cy-h/2,w,h,baseWidth,baseHeight});
    return view;
  }
  function pointer(svg,event){
    const matrix=svg.getScreenCTM();
    if(!matrix)return null;
    const point=svg.createSVGPoint();point.x=event.clientX;point.y=event.clientY;
    return point.matrixTransform(matrix.inverse());
  }
  function inRing([x,y],ring){
    let inside=false;
    for(let i=0,j=ring.length-1;i<ring.length;j=i++){
      const a=ring[i],b=ring[j];
      if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])inside=!inside;
    }
    return inside;
  }
  function area(ring){let value=0;for(let i=1;i<ring.length;i++)value+=ring[i-1][0]*ring[i][1]-ring[i][0]*ring[i-1][1];return Math.abs(value);}
  const boundaryVisible=(feature,zoom=1)=>zoom>=Number(feature.properties?.min_zoom||0)&&zoom<Number(feature.properties?.max_zoom??Infinity);
  const boundaryFeatures=background=>[...(displayBackground(background)?.features||[]),...(background?.overview_features||[])];
  const districtName=feature=>String(feature.properties?.name||feature.properties?.N03_004||'').replace(/^(?:London Borough of|Royal Borough of|City of)\s+/i,'');
  function labelAnchor(polygons,project,cells,clip){
    const polygon=polygons.slice().sort((a,b)=>area(b[0])-area(a[0])).find(poly=>{
      if(!clip)return true;
      const ring=poly[0].map(([lon,lat])=>project({lon,lat}));
      return ring.some(([x,y])=>x>=clip[0][0]&&x<=clip[1][0]&&y>=clip[0][1]&&y<=clip[1][1])||inRing([(clip[0][0]+clip[1][0])/2,(clip[0][1]+clip[1][1])/2],ring);
    });
    if(!polygon?.[0]?.length)return null;
    const rings=polygon.map(ring=>ring.map(([lon,lat])=>project({lon,lat}))),outer=rings[0];
    let left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity;
    for(const [x,y] of outer){left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y);}
    if(clip){left=Math.max(left,clip[0][0]);right=Math.min(right,clip[1][0]);top=Math.max(top,clip[0][1]);bottom=Math.min(bottom,clip[1][1]);}
    let best=null,bestScore=-Infinity;
    // Cached once per geography, keeping labels inside their actual district and
    // favouring quiet areas away from station clusters.
    for(let i=1;i<=7;i++)for(let j=1;j<=7;j++){
      const point=[left+(right-left)*i/8,top+(bottom-top)*j/8];
      if(!inRing(point,outer)||rings.slice(1).some(ring=>inRing(point,ring)))continue;
      let nearest=64;
      const cx=Math.floor(point[0]/32),cy=Math.floor(point[1]/32);
      for(let dx=-2;dx<=2;dx++)for(let dy=-2;dy<=2;dy++)for(const p of cells.get(`${cx+dx},${cy+dy}`)||[])nearest=Math.min(nearest,Math.hypot(p.x-point[0],p.y-point[1]));
      const score=nearest-Math.hypot(i-4,j-4)*2;
      if(score>bestScore){bestScore=score;best=point;}
    }
    return best;
  }
  const element = (name, attrs = {}) => {
    const node = document.createElementNS(ns, name);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    return node;
  };
  function create(svg, mergeStations) {
    const canvas = document.createElement('canvas');
    canvas.id = 'region-route-canvas'; canvas.setAttribute('aria-hidden', 'true');
    svg.before(canvas);
    svg.setAttribute('tabindex', '0');
    let cached = null, hitCells = new Map(), geometryJob = null, geometryVersion = 0, renderVersion = 0;
    let scale = 1, offsetX = 0, offsetY = 0, width = 0, height = 0;
    async function buildGeometry(config,version) {
      const { network, choice, wards, lines, tokyo } = config;
      TransitMapColors.prepare(network.lines||lines);
      const scope=config.view.scope||'city';
      if (cached?.network === network && cached.choice === choice && cached.wards === wards && cached.scope===scope) return cached;
      const polygons = boundaryFeatures(wards).map(feature => ({feature, polygons:feature.geometry?.type === 'Polygon' ? [feature.geometry.coordinates] : feature.geometry?.type === 'MultiPolygon' ? feature.geometry.coordinates : []}));
      const focused=network.source?.vancouver_overview||String(choice).startsWith('calgary-')||['rail','urban-rail'].includes(choice)||String(choice).startsWith('mode:')||String(choice).startsWith('service:')||String(choice).startsWith('route:');
      const geography=projection(focused?{...network,lines}:network,wards,scope);if(!geography)return null;
      const {project}=geography,clip=wards?.allow_full_background?null:geography.clip;
      const stationGroups=new Map(), routes=[], backgroundGroups=new Map();
      let deadline=performance.now()+8;
      for(const line of lines){
        const paths=routePaths(line).map(points=>points.map(project)),coords=paths.flat(),path=new Path2D();
        for(const points of paths)points.forEach(([x,y],i)=>i?path.lineTo(x,y):path.moveTo(x,y));
        const routeKey=(line.color_group_id||line.physical_line_id||line.route_id||line.id)+'|'+TransitMapColors.lineColor(line);
        if(!backgroundGroups.has(routeKey))backgroundGroups.set(routeKey,{line,path:new Path2D(),edges:new Set()});
        const background=backgroundGroups.get(routeKey);
        for(const points of paths)for(let i=1;i<points.length;i++){
          const a=points[i-1].join(','),b=points[i].join(','),edge=a<b?`${a}|${b}`:`${b}|${a}`;
          if(background.edges.has(edge))continue;
          background.edges.add(edge);background.path.moveTo(...points[i-1]);background.path.lineTo(...points[i]);
        }
        for(const station of line.stations) if(!station.is_shape_point && valid(station)) {
          const [x,y]=project(station);
          const key=JSON.stringify([station.id,Number(station.lon),Number(station.lat)]);
          const member={line,station};
          if(stationGroups.has(key))stationGroups.get(key).members.push(member);
          else stationGroups.set(key,{x,y,px:x,py:y,station,line,selected:false,color:TransitMapColors.lineColor(line),radius:4.5,members:[member]});
        }
        routes.push({line,coords,path});
        if(performance.now()>deadline){await new Promise(resolve=>setTimeout(resolve,0));if(version!==geometryVersion)return null;deadline=performance.now()+8;}
      }
      const cells=new Map();
      for(const marker of stationGroups.values()){
        const key=`${Math.floor(marker.x/32)},${Math.floor(marker.y/32)}`;
        if(!cells.has(key))cells.set(key,[]);cells.get(key).push(marker);
      }
      const boundaries=[];
      for(const item of polygons){
        const path=new Path2D();
        for(const polygon of item.polygons) for(const ring of polygon) {
          ring.forEach(([lon,lat],i)=>{const [x,y]=project({lon,lat});i?path.lineTo(x,y):path.moveTo(x,y);});path.closePath();
        }
        boundaries.push({...item,path,anchor:item.feature.properties?.background_land||item.feature.properties?.hide_label?null:labelAnchor(item.polygons,project,cells,clip)});
        if(performance.now()>deadline){await new Promise(resolve=>setTimeout(resolve,0));if(version!==geometryVersion)return null;deadline=performance.now()+8;}
      }
      const markers=mergeStations([...stationGroups.values()],tokyo?350:120).map(marker=>({...marker,px:marker.x,py:marker.y}));
      if(version!==geometryVersion)return null;
      const backgrounds=[...backgroundGroups.values()].map(({edges,...route})=>route);
      const labelPoints=(wards?.label_points||[]).filter(point=>valid(point)&&point.name)
        .map(point=>({...point,anchor:project(point)}));
      cached={network,choice,wards,scope,geography,project,routes,backgrounds,boundaries,labelPoints,markers,clip};
      return cached;
    }
    async function geometry(config){
      const scope=config.view.scope||'city';
      if(cached?.network===config.network&&cached.choice===config.choice&&cached.wards===config.wards&&cached.scope===scope){
        if(geometryJob){geometryVersion++;geometryJob=null;}
        return cached;
      }
      if(geometryJob?.network===config.network&&geometryJob.choice===config.choice&&geometryJob.wards===config.wards&&geometryJob.scope===scope)return geometryJob.promise;
      const version=++geometryVersion,promise=buildGeometry(config,version);
      geometryJob={network:config.network,choice:config.choice,wards:config.wards,scope,promise};
      try{return await promise;}finally{if(geometryJob?.promise===promise)geometryJob=null;}
    }
    async function render(config) {
      svg.setAttribute('preserveAspectRatio','xMidYMid meet');
      const version=++renderVersion;
      const data=await geometry(config);
      if(!data||version!==renderVersion)return;
      syncProjectionView(svg,config.view,data.geography);
      const view=config.view;
      svg.setAttribute('viewBox',`${view.x} ${view.y} ${view.w} ${view.h}`);
      const bounds=svg.getBoundingClientRect(); width=bounds.width;height=bounds.height;
      if(!width || !height)return;
      const ctx=canvas.getContext('2d'),dpr=window.devicePixelRatio||1;
      if(canvas.width!==Math.round(width*dpr)||canvas.height!==Math.round(height*dpr)){canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);}
      ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);
      if(data.boundaries.some(boundary=>boundary.feature.properties?.background_land)){
        ctx.fillStyle='#e8f3f8';ctx.fillRect(0,0,canvas.width,canvas.height);
      }
      svg.replaceChildren();hitCells=new Map();
      scale=Math.min(width/view.w,height/view.h);
      offsetX=(width-view.w*scale)/2;offsetY=(height-view.h*scale)/2;
      const unit=1/scale,zoom=scale/Math.min(width/1000,height/650);
      ctx.setTransform(dpr*scale,0,0,dpr*scale,dpr*(offsetX-view.x*scale),dpr*(offsetY-view.y*scale));
      ctx.lineCap='round';ctx.lineJoin='round';ctx.globalAlpha=1;
      ctx.save();
      if(data.clip){ctx.beginPath();ctx.rect(data.clip[0][0],data.clip[0][1],data.clip[1][0]-data.clip[0][0],data.clip[1][1]-data.clip[0][1]);ctx.clip();}
      for(const boundary of data.boundaries){
        if(!boundaryVisible(boundary.feature,zoom))continue;
        if(boundary.feature.properties?.background_land){ctx.globalAlpha=1;ctx.fillStyle='#faf8ed';ctx.fill(boundary.path,'evenodd');ctx.strokeStyle='#78979d';ctx.lineWidth=.7*unit;ctx.stroke(boundary.path);continue;}
        ctx.strokeStyle='#111';ctx.globalAlpha=config.network.outline_preview ? .85 : boundary.feature.properties?.outline ? .65 : .5;ctx.lineWidth=(config.network.outline_preview?(boundary.feature.properties?.outline?1.2:.95):(boundary.feature.properties?.outline?1:.75))*unit;ctx.stroke(boundary.path);
      }
      ctx.restore();
      ctx.save();
      const routeClip=data.geography.routeClip;
      const inRouteFrame=([x,y])=>!routeClip||(x>=routeClip[0][0]&&x<=routeClip[1][0]&&y>=routeClip[0][1]&&y<=routeClip[1][1]);
      if(routeClip){ctx.beginPath();ctx.rect(routeClip[0][0],routeClip[0][1],routeClip[1][0]-routeClip[0][0],routeClip[1][1]-routeClip[0][1]);ctx.clip();}
      const selectedLine=['all','rail','urban-rail','urban-core','capital-bus'].includes(config.choice)||String(config.choice).startsWith('mode:')?config.selected?.lineId:config.lines[0]?.id;
      const routes=[...data.routes.filter(r=>r.line.id!==selectedLine),...data.routes.filter(r=>r.line.id===selectedLine)];
      for(const route of data.backgrounds){
        ctx.setLineDash(route.line.transport_mode==='ferry'||String(route.line.route_type)==='4'?[5*unit,3*unit]:[]);
        ctx.globalAlpha=.9;ctx.strokeStyle=TransitMapColors.lineColor(route.line);ctx.lineWidth=2.2*unit;ctx.stroke(route.path);
      }
      ctx.setLineDash([]);
      for(const route of data.routes)if(route.line.id===selectedLine){
        ctx.globalAlpha=1;ctx.strokeStyle='#fff';ctx.lineWidth=8*unit;ctx.stroke(route.path);
        ctx.globalAlpha=.9;ctx.strokeStyle=TransitMapColors.lineColor(route.line);ctx.lineWidth=4.8*unit;ctx.stroke(route.path);
      }
      ctx.globalAlpha=1;
      const journey=(config.journey||[]).map(p=>({...p,point:data.project(p.station)}));
      if(journey.length>1){
        const path=new Path2D();journey.forEach((p,i)=>i?path.lineTo(...p.point):path.moveTo(...p.point));
        ctx.strokeStyle='#fff';ctx.lineWidth=11*unit;ctx.stroke(path);
        for(let i=1;i<journey.length;i++){
          const path=new Path2D();path.moveTo(...journey[i-1].point);path.lineTo(...journey[i].point);
          ctx.strokeStyle=journey[i].transferFromPrev?'#555':'#111';ctx.lineWidth=5.5*unit;ctx.setLineDash(journey[i].transferFromPrev?[5*unit,4*unit]:[]);ctx.stroke(path);
        }
        ctx.setLineDash([]);
        for(const [i,p] of [[0,journey[0]],[1,journey.at(-1)]]){ctx.beginPath();ctx.arc(...p.point,(i?7:6)*unit,0,Math.PI*2);ctx.fillStyle=i?'#fff':'#111';ctx.fill();ctx.strokeStyle='#111';ctx.lineWidth=2*unit;ctx.stroke();}
      }
      let popup=null;
      const markers=data.markers.map(marker=>{
        const member=marker.members.find(m=>m.line.id===config.selected?.lineId && m.station.id===config.selected?.stationId);
        const active=!!member;
        if(member)popup={...member,x:marker.x,y:marker.y};
        return {...marker,...(member||{}),active,radius:TransitMapMarkers.radius(zoom,active),color:TransitMapColors.lineColor(member?.line||marker.line)};
      });
      const visible=TransitMapMarkers.fit(markers,scale);
      for(const marker of visible){
        if(!inRouteFrame([marker.x,marker.y]))continue;
        const x=offsetX+(marker.x-view.x)*scale,y=offsetY+(marker.y-view.y)*scale;
        if(x < -12 || y < -12 || x > width+12 || y > height+12)continue;
        ctx.beginPath();ctx.arc(marker.x,marker.y,marker.radius*unit,0,Math.PI*2);ctx.fillStyle='#fff';ctx.fill();ctx.strokeStyle=marker.color;ctx.lineWidth=TransitMapMarkers.strokeWidth(marker.radius)*unit;ctx.stroke();
        const key=`${Math.floor(x/24)},${Math.floor(y/24)}`;
        if(!hitCells.has(key))hitCells.set(key,[]);
        hitCells.get(key).push({...marker,screenX:x,screenY:y});
      }
      ctx.restore();
      const inView=([x,y])=>x>=view.x&&x<=view.x+view.w&&y>=view.y&&y<=view.y+view.h;
      const labelBoxes=[];
      const screenBox=(x,y,text,font=11)=>{const width=Array.from(text).reduce((w,c)=>w+(c.charCodeAt(0)>255?font:font*.56),0)*unit;return {left:x-width/2-4*unit,right:x+width/2+4*unit,top:y-9*unit,bottom:y+9*unit};};
      const collision=box=>labelBoxes.some(b=>box.left<b.right&&box.right>b.left&&box.top<b.bottom&&box.bottom>b.top);
      const coversStation=box=>{
        const left=offsetX+(box.left-view.x)*scale,right=offsetX+(box.right-view.x)*scale,top=offsetY+(box.top-view.y)*scale,bottom=offsetY+(box.bottom-view.y)*scale;
        for(let x=Math.floor((left-8)/24);x<=Math.floor((right+8)/24);x++)for(let y=Math.floor((top-8)/24);y<=Math.floor((bottom+8)/24);y++){
          for(const marker of hitCells.get(`${x},${y}`)||[])if(marker.screenX+marker.radius>left&&marker.screenX-marker.radius<right&&marker.screenY+marker.radius>top&&marker.screenY-marker.radius<bottom)return true;
        }
        return false;
      };
      const districtItems=data.boundaries.slice().sort((a,b)=>area(b.polygons[0]?.[0]||[])-area(a.polygons[0]?.[0]||[]));
      let districtLabelCount=0;
      const districtLabelBudget=data.wards?.overview_features?Math.min(100,Math.round(30*zoom)):Infinity;
      for(const item of districtItems){
        if(!boundaryVisible(item.feature,zoom)||districtLabelCount>=districtLabelBudget)continue;
        if(!item.anchor||item.feature.properties?.background_land||(item.feature.properties?.outline&&data.boundaries.some(b=>!b.feature.properties?.outline&&!b.feature.properties?.background_land)))continue;
        let [x,y]=item.anchor;
        if(!inView([x,y]))continue;
        if(data.clip&&(x<data.clip[0][0]||x>data.clip[1][0]||y<data.clip[0][1]||y>data.clip[1][1]))continue;
        const name=item.feature.properties?.label_name||districtName(item.feature);
        if(!name)continue;
        const text=Array.from(name).slice(0,40).join(''),box=screenBox(x,y,text);
        const subtitle=item.feature.properties?.label_subtitle;
        if(subtitle){
          const subBox=screenBox(x,y+8*unit,subtitle,9);
          box.left=Math.min(box.left,subBox.left);box.right=Math.max(box.right,subBox.right);
          box.top=y-15*unit;box.bottom=y+16*unit;
        }
        if(subtitle&&collision(box)){
          const polygons=item.polygons.map(poly=>poly.map(ring=>ring.map(([lon,lat])=>data.project({lon,lat}))));
          for(const [dx,dy] of [[0,-18],[0,18],[-24,0],[24,0],[0,-30],[0,30],[-20,-20],[20,20]]){
            const tx=x+dx*unit,ty=y+dy*unit;
            if(!polygons.some(poly=>inRing([tx,ty],poly[0])&&!poly.slice(1).some(hole=>inRing([tx,ty],hole))))continue;
            const moved={left:box.left+dx*unit,right:box.right+dx*unit,top:box.top+dy*unit,bottom:box.bottom+dy*unit};
            if(!collision(moved)){x=tx;y=ty;Object.assign(box,moved);break;}
          }
        }
        if(collision(box))continue;
        labelBoxes.push(box);districtLabelCount++;
        const label=element('text',{x,y,class:'region-district-label','text-anchor':'middle','dominant-baseline':'middle',style:`font-size:${11*unit}px;stroke-width:${3*unit}px`});
        if(subtitle){
          const first=element('tspan',{x,y:y-6*unit});first.textContent=text;
          const second=element('tspan',{x,y:y+8*unit,style:`font-size:${9*unit}px`});second.textContent=subtitle;
          label.append(first,second);
        }else label.textContent=text;
        const title=element('title');title.textContent=item.feature.properties?.local_name||item.feature.properties?.name||name;label.append(title);svg.append(label);
      }
      for(const point of data.labelPoints){
        const [x,y]=point.anchor;
        if(!inView([x,y]))continue;
        if(data.clip&&(x<data.clip[0][0]||x>data.clip[1][0]||y<data.clip[0][1]||y>data.clip[1][1]))continue;
        const text=String(point.name).slice(0,40),box=screenBox(x,y,text);
        if(collision(box)||coversStation(box))continue;
        labelBoxes.push(box);
        const label=element('text',{x,y,class:'region-district-label','text-anchor':'middle','dominant-baseline':'middle',style:`font-size:${11*unit}px;stroke-width:${3*unit}px`});
        label.textContent=text;
        const title=element('title');title.textContent=`${text} · 城市地名（非地籍区名称）`;label.append(title);svg.append(label);
      }
      // Overview maps favour district names. Route numbers gain detail as the
      // user zooms, sharing one collision budget with the district labels.
      const labelled=new Set(),budget=Math.min(40,Math.max(10,Math.round(12*zoom)));
      const labelRoutes=[...routes.filter(r=>r.line.id===selectedLine),...routes.filter(r=>r.line.id!==selectedLine)];
      for(const route of labelRoutes){
        const key=route.line.color_group_id||route.line.physical_line_id||route.line.route_id||route.line.id;
        if(labelled.has(key)||labelled.size>=budget)continue;
        const text=String(config.displayName(route.line.display_short_name||route.line.short_name||route.line.route_name||route.line.name)||'').slice(0,40);
        if(!text)continue;
        if(text.length>14&&route.line.id!==selectedLine)continue;
        const fractions=[.5,.3,.7,.15,.85];
        for(const fraction of fractions){
          const point=route.coords[Math.floor((route.coords.length-1)*fraction)];
          if(!point||!inView(point)||!inRouteFrame(point))continue;
          const x=point[0]+7*unit,y=point[1]-16*unit,box=screenBox(x,y,text,10);
          if(collision(box)||coversStation(box))continue;
          labelBoxes.push(box);labelled.add(key);
          const label=element('text',{x,y,class:'region-line-label','text-anchor':'middle',style:`font-size:${10*unit}px;stroke-width:${3*unit}px`});label.textContent=text;svg.append(label);break;
        }
      }
      if(config.tokyo)for(const hub of config.hubs){
        const [x,y]=data.project(hub),size=5*unit;
        if(!inView([x,y]))continue;
        svg.append(element('path',{d:`M${x},${y-size} L${x+size},${y} L${x},${y+size} L${x-size},${y} Z`,class:'transport-hub-marker','pointer-events':'none'}));
        const w=(Array.from(hub.name).length*14+14)*unit,h=22*unit,pad=7*unit,left=hub.left?x+hub.dx*unit-w:x+hub.dx*unit,top=y+hub.dy*unit-h;
        const group=element('g',{class:'transport-hub-label','pointer-events':'none'});group.append(element('rect',{x:left,y:top,width:w,height:h,rx:2*unit,'vector-effect':'non-scaling-stroke'}));
        const text=element('text',{x:hub.left?left+w-pad:left+pad,y:top+h/2,'text-anchor':hub.left?'end':'start','dominant-baseline':'middle',style:`font-size:${12*unit}px`});text.textContent=hub.name;group.append(text);svg.append(group);
      }
      if(popup&&inView([popup.x,popup.y])&&inRouteFrame([popup.x,popup.y]))config.label(svg,popup.x,popup.y,config.displayName(popup.station.name),TransitMapColors.lineColor(popup.line),ns,unit,view);
    }
    function hit(event){
      const rect=svg.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top;
      let nearest=null,best=Infinity;
      const cellX=Math.floor(x/24),cellY=Math.floor(y/24);
      for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++)for(const marker of hitCells.get(`${cellX+dx},${cellY+dy}`)||[]){
        const distance=Math.hypot(x-marker.screenX,y-marker.screenY);
        if(distance<=Math.max(7,marker.radius+3)&&distance<best){nearest=marker;best=distance;}
      }
      return nearest;
    }
    function clear(){geometryVersion++;renderVersion++;geometryJob=null;cached=null;hitCells.clear();svg.replaceChildren();const ctx=canvas.getContext('2d');ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);}
    return {render,hit,clear};
  }
  return {create,boundaryVisible,boundaryFeatures,backgroundAnchor:labelAnchor,districtName,outlineBounds,networkBounds,backgroundForNetwork,stationCoverage,displayBackground,routePaths,projection,syncProjectionView,fitView,pointer};
})();
