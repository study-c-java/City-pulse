/* Screen-pixel station sizes shared by every map renderer. */
window.TransitMapMarkers = (() => {
  const MIN_RADIUS = 3.5, MAX_RADIUS = 5.5, GAP = 1.25;
  const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  function radius(zoom = 1, active = false) {
    const normal = clamp(4.5 + .75 * Math.log2(Math.max(.001, zoom)), MIN_RADIUS, MAX_RADIUS);
    return active ? Math.min(6.5, normal + 1) : normal;
  }
  function fit(markers, mapScale) {
    const scale = Math.max(.001, mapScale), unique = new Map();
    // Coincident symbols share a visual marker; the selected station takes priority.
    for (const marker of markers) {
      const key = `${Math.round(marker.px * scale * 2)},${Math.round(marker.py * scale * 2)}`;
      if (!unique.has(key) || marker.active) unique.set(key, { ...marker });
    }
    const points = [...unique.values()];
    if (!points.length) return [];
    const cellSize = 15, cells = new Map();
    const cell = p => [Math.floor(p.px * scale / cellSize), Math.floor(p.py * scale / cellSize)];
    function add(index, p, grid) {
      const [x, y] = cell(p), key = `${x},${y}`;
      if (!grid.has(key)) grid.set(key, []);
      grid.get(key).push(index);
    }
    points.forEach((p, i) => add(i, p, cells));
    const distance = (a, b) => Math.hypot((a.px - b.px) * scale, (a.py - b.py) * scale);
    const nearest = points.map((p, i) => {
      const [x, y] = cell(p);
      let best = Infinity;
      search: for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
        for (const j of cells.get(`${x + dx},${y + dy}`) || []) {
          if (i === j) continue;
          best = Math.min(best, distance(p, points[j]));
          // Smaller distances cannot reduce the comfortable minimum any further.
          if (best <= MIN_RADIUS * 2 + GAP) break search;
        }
      }
      return best;
    }).sort((a, b) => a - b);
    const target = points.find(p => !p.active)?.radius || radius(1);
    // One common size avoids alternating large and tiny circles along a route.
    const spacing = nearest[Math.floor((nearest.length - 1) * .2)];
    const common = clamp(Math.min(target, (spacing - GAP) / 2), MIN_RADIUS, MAX_RADIUS);
    const selected = Math.min(6.5, common + 1);
    const visible = [], occupied = new Map();
    const ordered = [...points.filter(p => p.active), ...points.filter(p => !p.active)];
    for (const p of ordered) {
      const candidate = { ...p, radius: p.active ? selected : common };
      const [x, y] = cell(candidate);
      let overlaps = false;
      search: for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
        for (const index of occupied.get(`${x + dx},${y + dy}`) || []) {
          const other = visible[index];
          if (distance(candidate, other) < candidate.radius + other.radius + GAP) {
            overlaps = true; break search;
          }
        }
      }
      // At overview scales show spaced symbols, never microscopic circles.
      // Renderers keep all original stations and their independent click targets.
      if (overlaps && !candidate.active) continue;
      add(visible.length, candidate, occupied);
      visible.push(candidate);
    }
    return [...visible.filter(p => !p.active), ...visible.filter(p => p.active)];
  }
  const strokeWidth = size => Math.min(1.2, size * .3);
  return { radius, fit, strokeWidth };
})();
