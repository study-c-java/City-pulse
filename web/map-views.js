'use strict';
  function isCalgaryTransit(network){
    const region=network?.region,source=network?.source;
    return region?.country_code==='CA'&&/^calgary(?:\s*·|$)/i.test(String(region.directory_city||region.city).trim())
      &&['catalog-mdb-712','atlas-f-c3nf-calgarytransit'].includes(source?.id);
  }
  function isQuebecRtc(network){
    const region=network?.region,source=network?.source;
    const city=String(region?.directory_city||region?.city||'').split('·',1)[0].trim().toLowerCase();
    return region?.country_code==='CA'&&['quebec city','québec city','quebec','québec','魁北克市','魁北克'].includes(city)
      &&['catalog-mdb-757','atlas-f-f2m6-rseaudetransportdelacapitalertc'].includes(source?.id);
  }
  function isStJohnsMetrobus(network){
    const region=network?.region,source=network?.source;
    const city=String(region?.directory_city||region?.city||'').split('·',1)[0].trim().toLowerCase();
    return region?.country_code==='CA'&&["st. john's","st john's","st. johns","st johns","saint john's","saint johns","圣约翰斯"].includes(city)
      &&['catalog-mdb-758','atlas-f-fb6-metrobus'].includes(source?.id);
  }
  function calgaryRepresentatives(lines,choice){
    const rail=line=>String(line.route_type)==='0';
    const maxBus=line=>String(line.route_type)==='3'&&(
      /^(MG|MO|MP|MT|MY)$/i.test(String(line.short_name||'').trim())
      ||/^MAX\s+(Green|Orange|Purple|Teal|Yellow)\b/i.test(line.name||'')
    );
    const filters={'calgary-core':line=>rail(line)||maxBus(line),'calgary-rail':rail,'calgary-max':maxBus};
    const filter=filters[choice];
    return representativeRoutes(filter?lines.filter(filter):lines,rail);
  }
  function representativeRoutes(lines, prioritizeStops=()=>false){
    const groups=new Map();
    for(const line of lines){
      const key=String(line.route_id||line.id);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(line);
    }
    const stops=line=>(line.stations||[]).filter(stop=>!stop.is_shape_point).length;
    return [...groups.values()].map(rows=>rows.sort((a,b)=>{
      const shape=Number(!!b.geometry_paths?.length)-Number(!!a.geometry_paths?.length);
      const trips=Number(b.trip_count||0)-Number(a.trip_count||0);
      const span=stops(b)-stops(a);
      return shape||(prioritizeStops(a)?span||trips:trips||span)||String(a.id).localeCompare(String(b.id));
    })[0]).sort((a,b)=>Number(prioritizeStops(b))-Number(prioritizeStops(a))||String(a.short_name||a.name).localeCompare(String(b.short_name||b.name),undefined,{numeric:true}));
  }
  function selectedMapLines(network,choice){
    const lines=network?.lines||[];
    if(choice==='all')return lines;
    if(choice==='quebec-rtc-core')return representativeRoutes(lines.filter(line=>/^80[0-7]$/.test(String(line.short_name||'').trim())));
    if(choice==='quebec-rtc-routes')return representativeRoutes(lines);
    if(choice==='st-johns-metrobus-routes')return representativeRoutes(lines);
    if(choice==='st-johns-metrobus-frequent')return representativeRoutes(lines.filter(line=>['1','2','3','10'].includes(String(line.short_name||'').trim())));
    if(['calgary-core','calgary-rail','calgary-max','calgary-routes'].includes(choice))return calgaryRepresentatives(lines,choice);
    if(['vancouver-core','vancouver-rail','vancouver-bus','vancouver-routes'].includes(choice)||String(choice).startsWith('vancouver-line:')){
      const groups=new Map();
      for(const line of lines){
        const type=String(line.route_type),rawName=String(line.short_name||'').trim().toUpperCase();
        const name=/^\d+$/.test(rawName)?String(Number(rawName)):rawName;
        const rail=['1','2','4'].includes(type),rapid=type==='3'&&(/^R\d+$/.test(name)||name==='99');
        if(choice==='vancouver-core'&&!rail&&!rapid||choice==='vancouver-rail'&&!rail||choice==='vancouver-bus'&&type!=='3')continue;
        const key=String(line.route_id||line.id);
        if(choice.startsWith('vancouver-line:')&&key!==choice.slice(15))continue;
        if(!line.geometry_paths?.length)continue;
        if(!groups.has(key))groups.set(key,[]);
        groups.get(key).push(line);
      }
      const result=[];
      for(const rows of groups.values()){
        const rail=['1','2'].includes(String(rows[0].route_type));
        const stops=line=>(line.stations||[]).filter(s=>!s.is_shape_point);
        rows.sort((a,b)=>(rail?stops(b).length-stops(a).length:Number(b.trip_count||0)-Number(a.trip_count||0))||stops(b).length-stops(a).length||String(a.id).localeCompare(String(b.id)));
        const seen=[];
        for(const line of rows){
          if(!rail&&seen.length)break;
          const names=new Set(stops(line).map(s=>String(s.name).toLowerCase().replace(/\s*@.*$/,'').trim()));
          // Keep distinct rail branches (e.g. airport and Richmond), while
          // dropping reverse directions and short turns already covered.
          if(seen.some(previous=>[...names].every(name=>previous.has(name))))continue;
          seen.push(names);result.push(line);
        }
      }
      return result;
    }
    if(['ottawa-core','ottawa-rail','ottawa-bus','ottawa-routes'].includes(choice)||String(choice).startsWith('ottawa-line:')){
      const groups=new Map();
      for(const line of lines){
        const key=String(line.route_id||line.short_name||line.id);
        if(!groups.has(key))groups.set(key,[]);
        groups.get(key).push(line);
      }
      const rail=rows=>['0','1','2'].includes(String(rows[0].route_type));
      const trips=rows=>rows.reduce((sum,line)=>sum+Number(line.trip_count||0),0);
      const busKeys=[...groups].filter(([,rows])=>String(rows[0].route_type)==='3')
        .sort((a,b)=>trips(b[1])-trips(a[1])||a[0].localeCompare(b[0])).slice(0,8).map(([key])=>key);
      const result=[];
      for(const [key,rows] of groups){
        if(choice.startsWith('ottawa-line:')&&key!==choice.slice(12))continue;
        if(choice==='ottawa-rail'&&!rail(rows)||choice==='ottawa-bus'&&!busKeys.includes(key))continue;
        if(choice==='ottawa-core'&&!rail(rows)&&!busKeys.includes(key))continue;
        const usable=rows.filter(line=>line.geometry_paths?.length);
        // Rail short turns must not replace a complete end-to-end direction.
        const stops=line=>(line.stations||[]).filter(stop=>!stop.is_shape_point).length;
        usable.sort((a,b)=>(rail(rows)?stops(b)-stops(a):Number(b.trip_count||0)-Number(a.trip_count||0))
          ||stops(b)-stops(a)||String(a.id).localeCompare(String(b.id)));
        if(usable.length)result.push(usable[0]);
      }
      return result.sort((a,b)=>String(a.short_name).localeCompare(String(b.short_name),undefined,{numeric:true}));
    }
    if(['bogota-core','bogota-trunk','bogota-local'].includes(choice)){
      const groups=new Map();
      for(const line of lines){
        const agency=String(line.agency_id||''),name=String(line.short_name||'').trim();
        if(choice==='bogota-core'&&!(agency==='1'&&/^[1-8]$/.test(name)||agency==='7'))continue;
        if(choice==='bogota-trunk'&&!['1','6','7'].includes(agency))continue;
        if(choice==='bogota-local'&&!['2','3','4','5'].includes(agency))continue;
        if(!line.geometry_paths?.length)continue;
        const key=agency+':'+name,previous=groups.get(key);
        const score=item=>Number(item.trip_count||0)*10000+(item.stations||[]).length;
        if(!previous||score(line)>score(previous))groups.set(key,line);
      }
      return [...groups.values()].sort((a,b)=>String(a.short_name).localeCompare(String(b.short_name),undefined,{numeric:true}));
    }
    if(['turku-core','turku-core-full'].includes(choice)){
      const names=['1','2','3','4','5','6','6A','8','9','10','20','22','33','39','53'];
      const matching=lines.filter(line=>names.includes(String(line.short_name||'').trim().toUpperCase()));
      if(choice==='turku-core-full')return matching;
      const bounds=network.source?.map_city_display_bounds||[21.75,60.35,22.50,60.55];
      const representatives=new Map();
      for(const line of matching){
        const name=String(line.short_name||'').trim().toUpperCase();
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        const score=cityStops*100000+Number(line.trip_count||0)*1000+(line.geometry_paths?.length?1:0);
        const previous=representatives.get(name);
        if(!previous||score>previous.score)representatives.set(name,{line,score});
      }
      return names.map(name=>representatives.get(name)?.line).filter(Boolean);
    }
    if(['vaasa-core','vaasa-core-full'].includes(choice)){
      const names=['1','2','3','4','5','6','7','8'];
      const matching=lines.filter(line=>names.includes(String(line.short_name||'').trim().toUpperCase()));
      if(choice==='vaasa-core-full')return matching;
      const bounds=network.source?.map_city_display_bounds||[21.50,63.02,21.84,63.17];
      const representatives=new Map();
      for(const line of matching){
        const name=String(line.short_name||'').trim().toUpperCase();
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        const score=cityStops*100000+Number(line.trip_count||0)*1000+(line.geometry_paths?.length?1:0);
        const previous=representatives.get(name);
        if(!previous||score>previous.score)representatives.set(name,{line,score});
      }
      return names.map(name=>representatives.get(name)?.line).filter(Boolean);
    }
    if(['oulu-urban','oulu-urban-full','oulu-trunk'].includes(choice)){
      const names=choice==='oulu-trunk'?['1','2','3','5']:['1','2','3','4','4A','5','7','8','9','10'];
      const matching=lines.filter(line=>names.includes(String(line.short_name||'').trim().toUpperCase()));
      if(choice==='oulu-urban-full')return matching;
      const bounds=network.source?.map_city_display_bounds||[25.34,64.91,25.65,65.13];
      const representatives=new Map();
      for(const line of matching){
        const name=String(line.short_name||'').trim().toUpperCase();
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        const score=cityStops*100000+Number(line.trip_count||0)*1000+(line.geometry_paths?.length?1:0);
        const previous=representatives.get(name);
        if(!previous||score>previous.score)representatives.set(name,{line,score});
      }
      return names.map(name=>representatives.get(name)?.line).filter(Boolean);
    }
    if(['mikkeli-core','mikkeli-local','mikkeli-local-full','mikkeli-moppe'].includes(choice)){
      const core=['1R','1T','2S','2T','2X','3','4L','4T','5','6','7'];
      const names=choice==='mikkeli-core'?core:choice==='mikkeli-moppe'?['M1','M2']:[...core,'10'];
      const matching=lines.filter(line=>names.includes(String(line.short_name||'').trim().toUpperCase()));
      if(choice==='mikkeli-local-full'||choice==='mikkeli-moppe')return matching;
      const bounds=[27.12,61.63,27.46,61.78];
      const representatives=new Map();
      for(const line of matching){
        const name=String(line.short_name||'').trim().toUpperCase();
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        const score=cityStops*100000+Number(line.trip_count||0)*1000+(line.geometry_paths?.length?1:0);
        const previous=representatives.get(name);
        if(!previous||score>previous.score)representatives.set(name,{line,score});
      }
      return names.map(name=>representatives.get(name)?.line).filter(Boolean);
    }
    if(choice==='manila-core'||choice==='manila-rail'){
      const names=choice==='manila-core'?['LRT 1','LRT 2','MRT-3']:['LRT 1','LRT 2','MRT-3','PNR MC'];
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(String(line.route_type)!=='2'||!names.includes(name)||!line.geometry_paths?.length)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return names.map(name=>representatives.get(name)).filter(Boolean);
    }
    if(['helsinki-core','helsinki-rapid','helsinki-metro','helsinki-light-rail','helsinki-tram','helsinki-commuter'].includes(choice)||String(choice).startsWith('helsinki-line:')){
      const metro=['M1','M2'],lightRail=['15'],tram=['1','2','3','4','5','6','7','8','9','10','11','12','13'];
      const single=String(choice).startsWith('helsinki-line:')?choice.slice(14).split(':'):null;
      const names=single?[single[1]]:choice==='helsinki-metro'?metro:choice==='helsinki-light-rail'?lightRail:choice==='helsinki-tram'?tram:choice==='helsinki-commuter'?['A','D','E','H','I','K','L','P','R','T','U','Y','Z']:choice==='helsinki-rapid'?[...metro,...lightRail]:[...metro,...lightRail,...tram.slice(0,10)];
      const types=single?[single[0]]:choice==='helsinki-tram'?['0']:choice==='helsinki-commuter'?['109']:choice==='helsinki-core'?['1','900','0']:['1','900'];
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase(),type=String(line.route_type);
        if(!names.includes(name)||!types.includes(type)||!line.geometry_paths?.length)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return names.map(name=>representatives.get(name)).filter(Boolean);
    }
    if(choice==='lille-rail'||choice==='lille-metro'||choice==='lille-tram'){
      const groups=new Map();
      for(const line of lines){
        const type=String(line.route_type),name=String(line.short_name||'').trim().toUpperCase();
        const headsign=String(line.headsign||'').toLowerCase();
        const key=type==='1'&&['M1','M2'].includes(name)?name:type==='0'&&headsign.includes('roubaix')?'Roubaix':type==='0'&&headsign.includes('tourcoing')?'Tourcoing':'';
        if(!key||choice==='lille-metro'&&type!=='1'||choice==='lille-tram'&&type!=='0')continue;
        const previous=groups.get(key);
        const score=item=>Number(item.trip_count||0)*1000+(item.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!previous||score(line)>score(previous))groups.set(key,line);
      }
      return ['M1','M2','Roubaix','Tourcoing'].map(key=>groups.get(key)).filter(Boolean);
    }
    if(['lyon-metro','lyon-tram','lyon-rail'].includes(choice)){
      const metro=new Set(['A','B','C','D']),tram=new Set(['T1','T2','T3','T4','T5','T6','T7']);
      const representatives=new Map();
      for(const line of lines){
        const type=String(line.route_type),name=String(line.short_name||'').trim().toUpperCase();
        const isMetro=type==='1'&&metro.has(name),isTram=type==='0'&&tram.has(name);
        if(!isMetro&&!isTram||choice==='lyon-metro'&&!isMetro||choice==='lyon-tram'&&!isTram)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return [...metro,...tram].map(name=>representatives.get(name)).filter(Boolean);
    }
    if(['marseille-metro','marseille-tram','marseille-rail'].includes(choice)){
      const metro=new Set(['M1','M2']),tram=new Set(['T1','T2','T3']);
      const representatives=new Map();
      for(const line of lines){
        const type=String(line.route_type),name=String(line.short_name||'').trim().toUpperCase();
        const isMetro=type==='1'&&metro.has(name),isTram=type==='0'&&tram.has(name);
        if(!isMetro&&!isTram||choice==='marseille-metro'&&!isMetro||choice==='marseille-tram'&&!isTram)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return [...metro,...tram].map(name=>representatives.get(name)).filter(Boolean);
    }
    if(['metz-mettis','metz-lianes','metz-citeis'].includes(choice)){
      const mettis=['MA','MB'],lianes=['L1','L2','L3','L4','L5','L6'],citeis=['C12','C13','C14','C15','C16','C17'];
      const names=choice==='metz-mettis'?mettis:choice==='metz-lianes'?[...mettis,...lianes]:citeis;
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(!names.includes(name)||String(line.route_type)!=='3'||!line.geometry_paths?.length)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return names.map(name=>representatives.get(name)).filter(Boolean);
    }
    if(['nantes-core','nantes-tram','nantes-busway','nantes-chronobus'].includes(choice)){
      const tram=['1','2','3'],busway=['4','5'],chronobus=['C1','C2','C3','C4','C6','C7','C8','C9'];
      const names=choice==='nantes-tram'?tram:choice==='nantes-busway'?busway:choice==='nantes-chronobus'?chronobus:[...tram,...busway];
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase(),type=String(line.route_type);
        if(!names.includes(name)||!line.geometry_paths?.length||tram.includes(name)&&type!=='0'||!tram.includes(name)&&type!=='3')continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return names.map(name=>representatives.get(name)).filter(Boolean);
    }
    if(['strasbourg-tram','strasbourg-bhns'].includes(choice)){
      const names=choice==='strasbourg-tram'?['A','B','C','D','E','F']:['G','H'];
      const type=choice==='strasbourg-tram'?'0':'3',representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(!names.includes(name)||String(line.route_type)!==type)continue;
        const previous=representatives.get(name);
        const score=item=>(item.stations||[]).filter(stop=>!stop.is_shape_point).length*10000+Number(item.trip_count||0);
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return names.map(name=>representatives.get(name)).filter(Boolean);
    }
    if(choice==='urban-core')return lines.filter(line=>line.city_urban);
    if(choice==='capital-bus')return lines.filter(line=>line.capital_bus);
    if(choice==='rail')return lines.filter(line=>line.transport_mode==='train'||String(line.route_type)==='2');
    if(choice==='paris-rer'||choice==='paris-transilien'){
      const names=choice==='paris-rer'?new Set(['A','B','C','D','E']):null;
      return lines.filter(line=>line.geometry_paths?.length&&String(line.route_type)==='2'&&(!names||names.has(String(line.short_name||'').trim().toUpperCase())));
    }
    if(choice==='amiens-nemo'){
      const names=new Set(['N1','N2','N3','N4']),representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(!names.has(name)||!line.geometry_paths?.length)continue;
        const score=Number(line.trip_count||0)*1000+(line.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!representatives.has(name)||score>representatives.get(name).score)representatives.set(name,{line,score});
      }
      return [...representatives.values()].map(item=>item.line);
    }
    if(choice==='urban-rail')return lines.filter(line=>['1','2'].includes(String(line.route_type)));
    if(choice==='cologne-stadtbahn'){
      const names=new Set(['1','3','4','5','7','9','12','13','15','16','17','18']);
      const bounds=network.region?.selected_city_bounds||[6.75,50.82,7.19,51.09];
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim();
        if(String(line.route_type)!=='0'||!names.has(name))continue;
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        if(cityStops<2)continue;
        const score=cityStops*10000+Number(line.trip_count||0);
        if(!representatives.has(name)||score>representatives.get(name).score)representatives.set(name,{line,score});
      }
      return [...representatives.values()].map(item=>item.line);
    }
    if(choice==='mannheim-tram'){
      const names=new Set(['1','2','3','4','4A','5','6','6A','7','9X','10','15']);
      const bounds=network.region?.selected_city_bounds||[8.40,49.39,8.63,49.62];
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        if(String(line.route_type)!=='0'||!names.has(name))continue;
        const cityStops=(line.stations||[]).filter(stop=>!stop.is_shape_point&&Number(stop.lon)>=bounds[0]&&Number(stop.lon)<=bounds[2]&&Number(stop.lat)>=bounds[1]&&Number(stop.lat)<=bounds[3]).length;
        if(cityStops<2)continue;
        const score=cityStops*10000+Number(line.trip_count||0);
        if(!representatives.has(name)||score>representatives.get(name).score)representatives.set(name,{line,score});
      }
      return [...representatives.values()].map(item=>item.line);
    }
    if(['hamburg-ubahn','hamburg-sbahn','hamburg-rail'].includes(choice)){
      const representatives=new Map();
      for(const line of lines){
        const name=String(line.short_name||'').trim().toUpperCase();
        const u=/^U\d+[A-Z]?$/.test(name),s=/^S\d+[A-Z]?$/.test(name);
        if(choice==='hamburg-ubahn'&&!u||choice==='hamburg-sbahn'&&!s||choice==='hamburg-rail'&&!u&&!s)continue;
        const previous=representatives.get(name);
        const score=item=>Number(item.trip_count||0)*1000+(item.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!previous||score(line)>score(previous))representatives.set(name,line);
      }
      return [...representatives.values()];
    }
    if(choice==='copenhagen-rail'||choice==='copenhagen-metro'||choice==='copenhagen-s-train'){
      const types=choice==='copenhagen-metro'?['1']:choice==='copenhagen-s-train'?['109']:['1','109'];
      const representatives=new Map();
      for(const line of lines){
        if(!types.includes(String(line.route_type)))continue;
        const key=line.route_id;
        const previous=representatives.get(key);
        const score=item=>Number(item.trip_count||0)*1000+(item.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!previous||score(line)>score(previous))representatives.set(key,line);
      }
      return [...representatives.values()];
    }
    if(choice==='berlin-u-bahn'||choice==='berlin-s-bahn'||choice==='berlin-rail'||choice==='berlin-tram'){
      const representatives=new Map();
      for(const line of lines){
        const type=String(line.route_type),name=String(line.short_name||'').trim();
        const u=type==='400'&&/^U\d+$/i.test(name),s=type==='109'&&/^S\d+[A-Z]?$/i.test(name),tram=type==='900';
        if(choice==='berlin-u-bahn'&&!u||choice==='berlin-s-bahn'&&!s||choice==='berlin-rail'&&!u&&!s||choice==='berlin-tram'&&!tram)continue;
        const key=name.toUpperCase(),previous=representatives.get(key);
        const score=item=>Number(item.trip_count||0)*1000+(item.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!previous||score(line)>score(previous))representatives.set(key,line);
      }
      return [...representatives.values()];
    }
    if(choice==='overview:tram'){
      const representatives=new Map();
      for(const line of lines){
        if(String(line.route_type)!=='0')continue;
        const key=line.color_group_id||line.route_id;
        const previous=representatives.get(key);
        const score=item=>Number(item.trip_count||0)*1000+(item.stations||[]).filter(stop=>!stop.is_shape_point).length;
        if(!previous||score(line)>score(previous))representatives.set(key,line);
      }
      return [...representatives.values()];
    }
    if(String(choice).startsWith('mode:'))return lines.filter(line=>String(line.route_type)===choice.slice(5));
    if(String(choice).startsWith('cologne-service:'))return lines.filter(line=>String(line.route_type)==='0'&&String(line.short_name||'').trim()===choice.slice(16));
    if(String(choice).startsWith('mannheim-tram:'))return lines.filter(line=>String(line.route_type)==='0'&&String(line.short_name||'').trim().toUpperCase()===choice.slice(14));
    if(String(choice).startsWith('mannheim-bus:'))return lines.filter(line=>String(line.route_type)==='3'&&String(line.short_name||'').trim().toUpperCase()===choice.slice(13));
    if(String(choice).startsWith('hamburg-service:'))return lines.filter(line=>String(line.short_name||'').trim().toUpperCase()===choice.slice(16));
    if(String(choice).startsWith('mikkeli-line:'))return lines.filter(line=>String(line.short_name||'').trim().toUpperCase()===choice.slice(13).toUpperCase());
    if(String(choice).startsWith('oulu-line:'))return lines.filter(line=>String(line.short_name||'').trim().toUpperCase()===choice.slice(10).toUpperCase());
    if(String(choice).startsWith('turku-line:'))return lines.filter(line=>String(line.short_name||'').trim().toUpperCase()===choice.slice(11).toUpperCase());
    if(String(choice).startsWith('vaasa-line:'))return lines.filter(line=>String(line.short_name||'').trim().toUpperCase()===choice.slice(11).toUpperCase());
    if(String(choice).startsWith('service:'))return lines.filter(line=>line.color_group_id===choice.slice(8));
    if(String(choice).startsWith('route:'))return lines.filter(line=>line.route_id===choice.slice(6));
    return [lines[Number(choice)]].filter(Boolean);
  }

window.TransitMapViews={select:selectedMapLines,isCalgaryTransit,isQuebecRtc,isStJohnsMetrobus};

TransitMapViews.defaultChoice=function(network){
  const source=network?.source||{};
  if(isCalgaryTransit(network)&&selectedMapLines(network,'calgary-core').length)return 'calgary-core';
  if(isQuebecRtc(network)&&network.lines?.length){
    return selectedMapLines(network,'quebec-rtc-core').length?'quebec-rtc-core':'quebec-rtc-routes';
  }
  if(isStJohnsMetrobus(network)&&network.lines?.length)return 'st-johns-metrobus-routes';
  if(source.vancouver_overview&&selectedMapLines(network,'vancouver-core').length)return 'vancouver-core';
  if(source.ottawa_overview&&selectedMapLines(network,'ottawa-core').length)return 'ottawa-core';
  const groups={bogota_core_overview:'bogota-core',metz_mettis_overview:'metz-lianes',nantes_core_overview:'nantes-core',strasbourg_tram_overview:'strasbourg-tram',manila_rail_overview:'manila-core',helsinki_rail_overview:'helsinki-core',mikkeli_local_overview:'mikkeli-core',oulu_urban_overview:'oulu-urban',turku_urban_overview:'turku-core',vaasa_urban_overview:'vaasa-core',amiens_overview:'amiens-nemo',lille_rail_overview:'lille-rail',lyon_rail_overview:'lyon-metro',marseille_rail_overview:'marseille-rail',copenhagen_overview:'copenhagen-rail',berlin_overview:'berlin-u-bahn',cologne_overview:'cologne-stadtbahn',mannheim_overview:'mannheim-tram',hamburg_overview:'hamburg-ubahn',paris_rail_overview:'paris-rer'};
  for(const [flag,choice] of Object.entries(groups))if(source[flag]&&selectedMapLines(network,choice).length)return choice;
  const mode={train:'rail',subway:'mode:1',tram:'overview:tram',urban_rail:'urban-rail'}[source.default_transport_mode];
  return mode||'all';
};
TransitMapViews.homeLines=function(network){
  let choice=localStorage.getItem('transit-map-view:'+network.home_city_id)||TransitMapViews.defaultChoice(network);
  const lines=selectedMapLines(network,choice);
  return lines.length?lines:(network.lines||[]);
};
