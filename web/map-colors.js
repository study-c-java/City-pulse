/* Shared display colors for canvas, SVG routes, station outlines and legends. */
window.TransitMapColors = (() => {
  const cache = new Map();
  const assigned = new WeakMap();
  const prepared = new WeakSet();
  const routeCollator = new Intl.Collator('en', {numeric:true});
  const palette = ['#1769aa', '#b73448', '#21805c', '#8654a5', '#a36716', '#167d89', '#ae477a', '#5b7430'];
  const luminance = rgb => rgb.reduce((sum, value, i) => {
    const c = value / 255;
    return sum + (c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4) * [.2126, .7152, .0722][i];
  }, 0);
  const routeIdentity = line => String(line.color_group_id || line.physical_line_id || line.route_id || line.short_name || line.name || line.id || 'route');
  const hashText = value => {
    let hash=2166136261;
    for(const c of value)hash=Math.imul(hash ^ c.codePointAt(0),16777619)>>>0;
    return hash;
  };
  function visibleColor(rgb) {
    const background=luminance([250,250,250]);
    while((background+.05)/(luminance(rgb.map(c=>.9*c+.1*250))+.05)<3.2)rgb=rgb.map(c=>Math.floor(c*.94));
    return '#'+rgb.map(c=>c.toString(16).padStart(2,'0')).join('');
  }
  function sourceColor(line = {}) {
    const raw = String(line.color || '').trim().replace(/^#/, '').toLowerCase();
    // Use the physical route identity so directions and branches keep one color.
    const identity = routeIdentity(line);
    const key = `${raw}|${identity}`;
    if (cache.has(key)) return cache.get(key);
    const hex = /^[0-9a-f]{3}$/.test(raw) ? [...raw].map(c => c + c).join('') : raw;
    let rgb = /^[0-9a-f]{6}$/.test(hex) ? [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16)) : null;
    // White, almost-white and missing colors have no useful hue. Assign a stable
    // visible color instead of letting every such route disappear into the map.
    if (!rgb || (Math.min(...rgb) > 215 && Math.max(...rgb) - Math.min(...rgb) < 25)) {
      let hash = 0;
      for (const c of identity) hash = (Math.imul(hash, 31) + c.codePointAt(0)) >>> 0;
      rgb = [0, 2, 4].map(i => parseInt(palette[hash % palette.length].slice(1 + i, 3 + i), 16));
    }
    // Check the actual 90% route opacity on the light gray map background.
    // Darken pale hues only as much as needed; retain the original source data.
    const color = visibleColor(rgb);
    cache.set(key, color);
    return color;
  }
  function hueColor(hue,saturation,lightness) {
    const a=saturation*Math.min(lightness,1-lightness);
    return visibleColor([0,8,4].map(offset=>{
      const k=(offset+hue/30)%12;
      return Math.round(255*(lightness-a*Math.max(-1,Math.min(k-3,9-k,1))));
    }));
  }
  const alternatives=[...palette,...Array.from({length:720},(_,i)=>hueColor(
    i*137.507764%360,[.72,.86,.6][i%3],[.39,.33,.45][Math.floor(i/3)%3]))];
  const rgbOf=color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16));
  const distance=(a,b)=>a.reduce((sum,v,i)=>sum+(v-b[i])**2,0);
  function prepare(lines = []) {
    if(prepared.has(lines))return;
    const routes=new Map();
    for(const line of lines){
      const identity=routeIdentity(line);
      if(!routes.has(identity))routes.set(identity,{identity,color:sourceColor(line),lines:[]});
      routes.get(identity).lines.push(line);
    }
    const ordered=[...routes.values()].sort((a,b)=>routeCollator.compare(a.identity,b.identity));
    const counts=new Map(),used=new Set(),recent=[];
    for(const route of ordered)counts.set(route.color,(counts.get(route.color)||0)+1);
    // Reserve already distinct source colors before resolving duplicate colors.
    for(const route of ordered)if(counts.get(route.color)===1)used.add(route.color);
    for(const route of ordered){
      let color=route.color;
      if(counts.get(color)>1&&used.has(color)){
        const start=hashText(route.identity)%alternatives.length;
        let fallback=null;
        for(let i=0;i<alternatives.length;i++){
          const candidate=alternatives[(start+i)%alternatives.length];
          if(used.has(candidate))continue;
          fallback??=candidate;
          const rgb=rgbOf(candidate);
          if(distance(rgb,rgbOf(route.color))>4500&&recent.every(previous=>distance(rgb,previous)>3500)){
            color=candidate;break;
          }
        }
        if(color===route.color)color=fallback;
        // Large bus feeds can exceed the initial palette. Continue allocating
        // visible colors without repeating a color from this network.
        for(let i=0;!color||used.has(color);i++){
          const value=(hashText(route.identity)+Math.imul(i+1,2654435761))>>>0;
          color=visibleColor([(value>>>16)&255,(value>>>8)&255,value&255]);
        }
      }
      used.add(color);recent.push(rgbOf(color));if(recent.length>5)recent.shift();
      for(const line of route.lines)assigned.set(line,color);
    }
    prepared.add(lines);
  }
  function lineColor(line = {}) {
    return assigned.get(line)||sourceColor(line);
  }
  return { lineColor, prepare };
})();
