/* 可视化大屏：世界 + 二级/三级/四级完整地图，下钻自动生成区域数据 */
(function () {
  let stats = window.DASH_STATS || {};
  const c = HV.chartColors();
  let mapChart = null;
  let mapTheme = window.MAP_THEME || 'housing';
  let stack = [{ level: 'world', code: null, name: '世界' }];
  const geoCache = {};
  let sideCharts = {};

  const GEO_BASE = ['https://geo.datav.aliyun.com/areas_v3/bound/'];

  const themeStyles = {
    housing: {
      areaColor: '#12253f', borderColor: '#c9a227', emphasis: '#2a4a78',
      itemStyle: { areaColor: '#1a3358', borderColor: '#c9a227', borderWidth: 0.9 },
    },
    congestion: {
      areaColor: '#1a1020', borderColor: '#e85d5d', emphasis: '#4a2030',
      itemStyle: { areaColor: '#2a1525', borderColor: '#f0a0a0', borderWidth: 0.9 },
    },
    price: {
      areaColor: '#0f1a2e', borderColor: '#3d8bfd', emphasis: '#1a3a6e',
      itemStyle: { areaColor: '#152a4a', borderColor: '#5ba3ff', borderWidth: 0.9 },
    },
    night: {
      areaColor: '#050a12', borderColor: '#3ecf8e', emphasis: '#0a2018',
      itemStyle: { areaColor: '#0a1420', borderColor: '#3ecf8e', borderWidth: 0.7 },
    },
  };

  function countryNameMap() {
    return {
      China: '中国', 'United States': '美国', 'United Kingdom': '英国', Japan: '日本',
      France: '法国', Germany: '德国', Australia: '澳大利亚', Canada: '加拿大',
      'South Korea': '韩国', Singapore: '新加坡',
    };
  }

  function nameToCode(name) {
    const m = {
      中国: 'CN', 美国: 'US', 英国: 'GB', 日本: 'JP', 法国: 'FR',
      德国: 'DE', 澳大利亚: 'AU', 加拿大: 'CA', 韩国: 'KR', 新加坡: 'SG',
      China: 'CN', 'United States': 'US', 'United Kingdom': 'GB', Japan: 'JP',
      France: 'FR', Germany: 'DE', Australia: 'AU', Canada: 'CA',
      'South Korea': 'KR', Singapore: 'SG',
    };
    return m[name] || null;
  }

  function valueByTheme(r) {
    if (mapTheme === 'congestion') return r.congestion || 0;
    if (mapTheme === 'price') return (r.avg_price || 0) / 1000;
    return r.house_count || (r.avg_price || 0) / 10000 || 10;
  }

  function visualMapOpt() {
    if (mapTheme === 'congestion') {
      return { min: 0, max: 100, inRange: { color: ['#3ecf8e', '#f0c040', '#e85d5d'] } };
    }
    if (mapTheme === 'price') {
      return { min: 0, max: 100, inRange: { color: ['#12253f', '#3d8bfd', '#c9a227'] } };
    }
    return { min: 0, max: 100, inRange: { color: ['#1a3358', '#3d8bfd', '#c9a227'] } };
  }

  async function fetchGeoJSON(urls) {
    for (const u of urls) {
      try {
        const res = await fetch(u);
        if (res.ok) return await res.json();
      } catch (e) { /* next */ }
    }
    return null;
  }

  async function loadWorld() {
    if (geoCache.world) return true;
    const geo = await fetchGeoJSON([
      'https://cdn.jsdelivr.net/npm/echarts@4.9.0/map/json/world.json',
      'https://fastly.jsdelivr.net/npm/echarts@4.9.0/map/json/world.json',
    ]);
    if (!geo) return false;
    echarts.registerMap('world', geo);
    geoCache.world = geo;
    return true;
  }

  async function registerAdcodeMap(mapName, adcode) {
    if (!adcode) return false;
    if (geoCache[mapName]) return true;
    const geo = await fetchGeoJSON([
      `${GEO_BASE[0]}${adcode}_full.json`,
      `${GEO_BASE[0]}${adcode}.json`,
    ]);
    if (!geo || !geo.features || !geo.features.length) return false;
    echarts.registerMap(mapName, geo);
    geoCache[mapName] = geo;
    return true;
  }

  function featureCentroid(feature) {
    try {
      const geom = feature.geometry;
      let coords = [];
      if (geom.type === 'Polygon') coords = geom.coordinates[0];
      else if (geom.type === 'MultiPolygon') coords = geom.coordinates[0][0];
      if (!coords.length) return null;
      let sx = 0, sy = 0, n = Math.min(coords.length, 80);
      for (let i = 0; i < n; i++) { sx += coords[i][0]; sy += coords[i][1]; }
      return { lng: sx / n, lat: sy / n };
    } catch (e) { return null; }
  }

  function extractFeatures(mapName) {
    const geo = geoCache[mapName];
    if (!geo || !geo.features) return [];
    return geo.features.map(f => {
      const p = f.properties || {};
      const cxy = featureCentroid(f) || {};
      return {
        name: p.name || p.NAME || '',
        adcode: p.adcode || p.ADCODE || p.id || '',
        lng: cxy.lng,
        lat: cxy.lat,
      };
    }).filter(x => x.name);
  }

  function buildSyntheticMap(mapName, regions) {
    if (geoCache[mapName]) return true;
    if (!regions || !regions.length) return false;
    const features = regions.map((r, i) => {
      const lng = Number(r.lng) || 0;
      const lat = Number(r.lat) || 0;
      const s = 0.25 + (i % 5) * 0.04;
      return {
        type: 'Feature',
        properties: { name: r.region_name, adcode: (r.extra && r.extra.adcode) || '' },
        geometry: {
          type: 'Polygon',
          coordinates: [[
            [lng - s, lat - s * 0.7], [lng + s, lat - s * 0.7],
            [lng + s * 1.1, lat + s * 0.7], [lng - s * 0.9, lat + s * 0.8],
            [lng - s, lat - s * 0.7],
          ]],
        },
      };
    });
    const geo = { type: 'FeatureCollection', features };
    echarts.registerMap(mapName, geo);
    geoCache[mapName] = geo;
    return true;
  }

  async function syncFromMap(parentCode, mapName, childLevel) {
    const features = extractFeatures(mapName);
    if (!features.length) return null;
    const res = await fetch('/api/map/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ parent_code: parentCode, features, child_level: childLevel || undefined }),
    }).then(r => r.json());
    return res;
  }

  function matchRegionByGeoName(geoName, regions) {
    if (!geoName || !regions) return null;
    const n = String(geoName).replace(/(省|市|自治区|特别行政区|壮族|回族|维吾尔|区|县)$/g, '');
    return regions.find(r => {
      if (r.region_name === geoName || r.region_name === n) return true;
      const aliases = (r.extra && r.extra.aliases) || [];
      return aliases.includes(geoName) || aliases.some(a => a.indexOf(n) >= 0);
    }) || regions.find(r => geoName.indexOf(r.region_name) >= 0 || r.region_name.indexOf(n) >= 0);
  }

  function seriesDataFromGeo(mapName, regions) {
    const geo = geoCache[mapName];
    const names = (geo && geo.features || []).map(f => f.properties.name);
    return names.map(name => {
      const r = matchRegionByGeoName(name, regions);
      return {
        name,
        value: r ? valueByTheme(r) : 8,
        code: r ? r.region_code : null,
        level: r ? r.level : null,
        cn: r ? r.region_name : name,
        congestion: r ? r.congestion : null,
        avg_price: r ? r.avg_price : null,
        house_count: r ? r.house_count : null,
        adcode: r && r.extra ? r.extra.adcode : null,
      };
    });
  }

  function showDetail(d) {
    const el = document.getElementById('regionDetail');
    if (!el || !d) return;
    el.innerHTML =
      `<b style="color:var(--accent)">${d.cn || d.region_name || d.name || ''}</b>` +
      ` · ${d.code || d.region_code || '-'}<br/>` +
      `均价：${d.avg_price ?? '-'} 元/㎡ · 拥堵：${d.congestion ?? '-'} · 房源：${d.house_count ?? '-'}`;
  }

  function updateBreadcrumb() {
    const el = document.getElementById('mapBreadcrumb');
    el.innerHTML = stack.map((s, i) =>
      `<span data-idx="${i}">${s.name}</span>${i < stack.length - 1 ? ' / ' : ''}`
    ).join('');
    el.querySelectorAll('span').forEach(span => {
      span.onclick = () => {
        stack = stack.slice(0, +span.dataset.idx + 1);
        renderMap();
      };
    });
  }

  function updateLevelHint(text) {
    const el = document.getElementById('mapLevelHint');
    if (el) el.textContent = text;
  }

  function updateKpis(s) {
    if (!s) return;
    const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    set('kpiTotal', s.total ?? 0);
    set('kpiPrice', Math.round(s.avg_price || 0).toLocaleString());
    set('kpiPps', s.avg_pps ?? 0);
    set('kpiStreet', s.street_count || s.child_count || (s.by_city || []).length || 0);
  }

  function updateChartTitles(s) {
    const name = (s && (s.region_name || (s.region && s.region.region_name))) || '全球';
    const setT = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    setT('titleLeft1', `${name} · 子区域均价`);
    setT('titleRight1', `${name} · 物业类型`);
    setT('titleLeft2', `${name} · 拥堵与单价`);
    setT('titleRight2', `${name} · 年份趋势`);
  }

  /** 下钻后统一刷新 KPI + 四周 ECharts */
  async function applyRegionData(code) {
    const key = code || 'world';
    try {
      const s = await HV.fetchJSON('/api/map/stats/' + encodeURIComponent(key));
      if (s && !s.error) {
        stats = s;
        updateKpis(stats);
        updateChartTitles(stats);
        refreshSideCharts();
      }
    } catch (e) {
      console.warn('applyRegionData', e);
    }
  }

  function bindDrillClick(onHit) {
    mapChart.off('click');
    mapChart.on('click', params => {
      const d = params.data || {};
      if (d.cn || d.name) showDetail(d);
      onHit(params, d);
    });
  }

  function drawGeoMap(mapName, regions, opts) {
    const style = themeStyles[mapTheme] || themeStyles.housing;
    const data = seriesDataFromGeo(mapName, regions);
    mapChart.setOption({
      backgroundColor: 'transparent',
      title: opts.title ? {
        text: opts.title, left: 'center', top: 48,
        textStyle: { color: c.accent, fontSize: 14, fontWeight: 600 },
      } : undefined,
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(10,22,40,0.92)',
        borderColor: c.accent,
        formatter: p => {
          const d = p.data || {};
          return `${d.cn || p.name}<br/>均价: ${d.avg_price ?? '-'} 元/㎡<br/>拥堵: ${d.congestion ?? '-'}<br/>房源: ${d.house_count ?? '-'}<br/><span style="color:${c.accent2}">${opts.clickHint || '点击进入下级地图'}</span>`;
        },
      },
      visualMap: { left: 20, bottom: 70, textStyle: { color: c.muted }, calculable: true, ...visualMapOpt() },
      series: [{
        type: 'map',
        map: mapName,
        roam: true,
        zoom: opts.zoom || 1.1,
        label: { show: true, color: c.text, fontSize: 10 },
        itemStyle: style.itemStyle,
        emphasis: {
          label: { show: true, color: '#fff' },
          itemStyle: { areaColor: style.emphasis },
        },
        data,
      }],
    }, true);

    bindDrillClick((params, d) => {
      let code = d.code;
      let name = d.cn || params.name;
      let level = d.level;
      if (!code) {
        const hit = matchRegionByGeoName(params.name, regions);
        if (hit) {
          code = hit.region_code;
          name = hit.region_name;
          level = hit.level;
          showDetail({ ...hit, cn: hit.region_name, code: hit.region_code });
        }
      }
      if (!code) return;
      stack.push({ level: level || opts.defaultChildLevel || 'province', code, name });
      renderMap();
    });
  }

  function drawWorldMap(regions) {
    const style = themeStyles[mapTheme] || themeStyles.housing;
    const nameMap = countryNameMap();
    const rev = {};
    Object.keys(nameMap).forEach(k => { rev[nameMap[k]] = k; });
    const data = regions.map(r => ({
      name: rev[r.region_name] || r.region_name,
      value: valueByTheme(r),
      code: r.region_code,
      cn: r.region_name,
      level: 'country',
      congestion: r.congestion,
      avg_price: r.avg_price,
      house_count: r.house_count,
    }));

    mapChart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(10,22,40,0.92)',
        borderColor: c.accent,
        formatter: p => {
          const d = p.data || {};
          return `${d.cn || p.name}<br/>均价: ${d.avg_price || '-'}<br/>拥堵: ${d.congestion || '-'}<br/>点击进入二级地图`;
        },
      },
      visualMap: { left: 20, bottom: 70, textStyle: { color: c.muted }, ...visualMapOpt() },
      geo: {
        map: 'world', roam: true, zoom: 1.15,
        itemStyle: style.itemStyle,
        emphasis: { itemStyle: { areaColor: style.emphasis }, label: { show: true, color: '#fff' } },
        nameMap,
      },
      series: [{
        type: 'map', geoIndex: 0, data, nameMap,
      }, {
        type: 'effectScatter',
        coordinateSystem: 'geo',
        data: regions.map(r => ({
          name: r.region_name,
          value: [r.lng, r.lat, valueByTheme(r)],
          code: r.region_code, cn: r.region_name, level: 'country',
          congestion: r.congestion, avg_price: r.avg_price, house_count: r.house_count,
        })),
        symbolSize: v => Math.max(8, Math.min(20, (v[2] || 10) / 4)),
        itemStyle: { color: c.accent },
        rippleEffect: { scale: 2.8, brushType: 'stroke' },
      }],
    }, true);

    bindDrillClick((params, d) => {
      const code = d.code || nameToCode(params.name);
      if (!code) return;
      stack.push({ level: 'country', code, name: d.cn || params.name });
      renderMap();
    });
  }

  async function drawStreetOnMap(parentRegion, streets, baseMapName) {
    const style = themeStyles[mapTheme] || themeStyles.housing;
    const lines = streets.map(r => {
      const dx = 0.02 + (r.congestion || 0) * 0.00025;
      return {
        coords: [[r.lng - dx, r.lat - dx * 0.2], [r.lng, r.lat], [r.lng + dx * 0.8, r.lat + dx * 0.15]],
        lineStyle: { color: HV.congColor(r.congestion || 0), width: 3 + (r.congestion || 0) / 28, opacity: 0.9 },
      };
    });
    const option = {
      backgroundColor: 'transparent',
      title: {
        text: (parentRegion && parentRegion.region_name ? parentRegion.region_name + ' · ' : '') + '四级街道拥堵地图',
        left: 'center', top: 48,
        textStyle: { color: c.accent, fontSize: 14, fontWeight: 600 },
      },
      tooltip: {
        formatter: p => {
          const d = p.data || {};
          if (d.name) return `${d.name}<br/>拥堵: ${d.congestion}<br/>均价: ${d.avg_price}`;
          return '';
        },
      },
      series: [],
    };
    if (baseMapName && geoCache[baseMapName]) {
      option.geo = {
        map: baseMapName, roam: true, zoom: 1.2,
        itemStyle: style.itemStyle,
        label: { show: true, color: c.muted, fontSize: 10 },
      };
    } else {
      option.geo = {
        map: 'world', roam: true, zoom: 10,
        center: streets[0] ? [streets[0].lng, streets[0].lat] : [116.4, 39.9],
        itemStyle: { areaColor: style.areaColor, borderColor: style.borderColor },
        silent: true,
      };
    }
    option.series.push({
      type: 'lines', coordinateSystem: 'geo', polyline: true, data: lines,
      effect: { show: true, period: 4, trailLength: 0.35, symbol: 'arrow', symbolSize: 5 },
    });
    option.series.push({
      type: 'effectScatter', coordinateSystem: 'geo',
      data: streets.map(r => ({
        name: r.region_name, value: [r.lng, r.lat, r.congestion || 0],
        congestion: r.congestion, avg_price: r.avg_price, code: r.region_code,
      })),
      symbolSize: d => 10 + (d.value[2] || 0) / 8,
      itemStyle: { color: p => HV.congColor(p.data.congestion || 0) },
      label: { show: true, formatter: '{b}', position: 'right', color: c.text, fontSize: 11 },
    });
    mapChart.setOption(option, true);
    bindDrillClick((params, d) => { if (d && d.name) showDetail({ ...d, cn: d.name }); });
  }

  async function loadAdminMap(cur, mapTitle, clickHint, defaultChildLevel) {
    const regionPack = await HV.fetchJSON('/api/map/region/' + encodeURIComponent(cur.code));
    let children = regionPack.children || [];
    const adcode = regionPack.region && regionPack.region.extra && regionPack.region.extra.adcode;
    const mapName = 'map_' + cur.code;
    let ok = false;
    if (adcode) ok = await registerAdcodeMap(mapName, adcode);

    // 用地图要素同步/生成子区域与房源数据
    if (ok) {
      const synced = await syncFromMap(cur.code, mapName, defaultChildLevel);
      if (synced && synced.ok) {
        children = synced.children || children;
      }
    } else {
      ok = buildSyntheticMap(mapName, children);
      if (ok) {
        const synced = await syncFromMap(cur.code, mapName, defaultChildLevel);
        if (synced && synced.ok) {
          children = synced.children || children;
        }
      }
    }

    if (ok) {
      drawGeoMap(mapName, children, {
        title: mapTitle,
        zoom: 1.08,
        clickHint,
        defaultChildLevel,
      });
    } else if (geoCache.world && regionPack.region) {
      const style = themeStyles[mapTheme] || themeStyles.housing;
      mapChart.setOption({
        backgroundColor: 'transparent',
        title: { text: `${cur.name} · 区域定位`, left: 'center', top: 48, textStyle: { color: c.accent, fontSize: 13 } },
        geo: {
          map: 'world', roam: true, zoom: 5,
          center: [regionPack.region.lng, regionPack.region.lat],
          itemStyle: style.itemStyle,
        },
        series: [{
          type: 'effectScatter', coordinateSystem: 'geo',
          data: (children.length ? children : [regionPack.region]).map(r => ({
            name: r.region_name, value: [r.lng, r.lat, valueByTheme(r)],
            code: r.region_code, level: r.level, cn: r.region_name,
            congestion: r.congestion, avg_price: r.avg_price, house_count: r.house_count,
          })),
          symbolSize: 22, itemStyle: { color: c.accent },
          label: { show: true, formatter: '{b}', color: c.text, position: 'right' },
        }],
      }, true);
      bindDrillClick((params, d) => {
        if (!d.code) return;
        stack.push({ level: d.level || defaultChildLevel, code: d.code, name: d.cn || d.name });
        renderMap();
      });
    }

    showDetail(regionPack.region);
    // 同步后重新拉取该地区统计，刷新四周图表
    await applyRegionData(cur.code);
    return { regionPack, children, mapName, ok };
  }

  async function renderMap() {
    updateBreadcrumb();
    const cur = stack[stack.length - 1];

    // 一级：世界
    if (cur.level === 'world') {
      updateLevelHint('一级 · 世界地图 → 点击国家进入二级省级完整地图');
      const regions = await HV.fetchJSON('/api/map/regions?level=country');
      drawWorldMap(regions);
      await applyRegionData(null);
      const detailBox = document.getElementById('regionDetail');
      if (detailBox) detailBox.innerHTML = '下钻路径：世界(一级) → 国家省级图(二级) → 地市图(三级) → 区县图(四级) → 街道拥堵；图表随地区刷新';
      return;
    }

    // 二级：国家 → 完整省级地图
    if (cur.level === 'country') {
      updateLevelHint(`二级 · ${cur.name} 完整省级行政区地图（点击进入三级）`);
      await loadAdminMap(cur, `${cur.name} · 二级省级地图`, '点击进入三级地市/区县地图', null);
      return;
    }

    // 三级：省 → 完整地市地图（直辖市自动识别为区县）
    if (cur.level === 'province') {
      updateLevelHint(`三级 · ${cur.name} 完整地市/区县地图（点击进入四级）`);
      await loadAdminMap(cur, `${cur.name} · 三级行政区地图`, '点击进入四级区县/街道地图', null);
      return;
    }

    // 四级：市 → 完整区县地图
    if (cur.level === 'city') {
      updateLevelHint(`四级 · ${cur.name} 完整区县地图（点击进入街道拥堵）`);
      await loadAdminMap(cur, `${cur.name} · 四级区县地图`, '点击进入街道拥堵图层', 'district');
      return;
    }

    // 四级区县 / 街道层
    if (cur.level === 'district' || cur.level === 'street') {
      updateLevelHint(`四级明细 · ${cur.name} 街道拥堵态势`);
      const regionPack = await HV.fetchJSON('/api/map/region/' + encodeURIComponent(cur.code));
      let streets = await HV.fetchJSON('/api/map/streets?parent=' + encodeURIComponent(cur.code));
      if (!streets.length) {
        // 触发生成街道数据
        const adcode = regionPack.region && regionPack.region.extra && regionPack.region.extra.adcode;
        const mapName = 'map_' + cur.code;
        if (adcode) await registerAdcodeMap(mapName, adcode);
        await syncFromMap(cur.code, mapName, 'street');
        streets = await HV.fetchJSON('/api/map/streets?parent=' + encodeURIComponent(cur.code));
      }
      if (!streets.length && regionPack.children) {
        streets = (regionPack.all_children || regionPack.children).filter(r => r.level === 'street');
      }
      // 若仍有行政下级，先展示四级子地图
      const adminKids = (regionPack.children || []).filter(r => r.level === 'district' || r.level === 'city');
      if (adminKids.length && cur.level === 'city') {
        await loadAdminMap(cur, `${cur.name} · 四级区县地图`, '点击进入街道', 'district');
        return;
      }

      const adcode = regionPack.region && regionPack.region.extra && regionPack.region.extra.adcode;
      const mapName = 'map_' + cur.code;
      if (adcode) await registerAdcodeMap(mapName, adcode);
      let base = geoCache[mapName] ? mapName : null;
      if (!base && stack.length >= 2) {
        const p = 'map_' + stack[stack.length - 2].code;
        if (geoCache[p]) base = p;
      }
      if (!streets.length) {
        // 生成简易街道点
        const r = regionPack.region || {};
        streets = [1, 2, 3, 4].map((i) => ({
          region_name: `${cur.name}街道${i}`,
          lng: (r.lng || 116) + (i - 2.5) * 0.02,
          lat: (r.lat || 39) + ((i % 2) - 0.5) * 0.02,
          congestion: 20 + i * 15,
          avg_price: (r.avg_price || 40000) * (0.9 + i * 0.05),
        }));
      }
      await drawStreetOnMap(regionPack.region, streets, base);
      showDetail(regionPack.region);
      await applyRegionData(cur.code);
      return;
    }

    updateLevelHint('');
    drawWorldMap(await HV.fetchJSON('/api/map/regions?level=country'));
  }

  function refreshSideCharts() {
    const cities = (stats.by_city || []).slice(0, 8);
    const types = stats.by_type || [];
    const cong = (stats.congestion || []).slice(0, 8);
    const years = stats.by_year || [];

    if (sideCharts.left1) {
      sideCharts.left1.setOption({
        yAxis: { data: cities.map(x => x.city).reverse() },
        series: [{
          data: cities.map(x => Math.round(x.avg_price || x.avg_pps * 90 || 0)).reverse(),
        }],
      }, { replaceMerge: ['series'] });
    }
    if (sideCharts.right1) {
      sideCharts.right1.setOption({
        series: [{
          type: 'pie',
          radius: ['40%', '68%'],
          data: types.map((x, i) => ({
            name: x.property_type, value: x.cnt,
            itemStyle: { color: c.palette[i % c.palette.length] },
          })),
          label: { color: c.text, fontSize: 10 },
        }],
      }, { replaceMerge: ['series'] });
    }
    if (sideCharts.left2) {
      sideCharts.left2.setOption({
        xAxis: { data: cong.map(x => x.street) },
        series: [
          {
            name: '拥堵', type: 'bar',
            data: cong.map(x => Math.round(x.cong || 0)),
            itemStyle: { color: (p) => HV.congColor(p.value) },
          },
          {
            name: '单价', type: 'line', yAxisIndex: 1,
            data: cong.map(x => Math.round(x.pps || 0)),
            itemStyle: { color: c.accent }, smooth: true,
          },
        ],
      }, { replaceMerge: ['series'] });
    }
    if (sideCharts.right2) {
      sideCharts.right2.setOption({
        xAxis: { data: years.map(x => x.y) },
        series: [{
          type: 'line',
          data: years.map(x => Math.round(x.avg_pps || 0)),
          smooth: true,
          itemStyle: { color: c.accent },
          areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(201,162,39,0.45)' }, { offset: 1, color: 'rgba(201,162,39,0.02)' },
          ]) },
        }],
      }, { replaceMerge: ['series'] });
    }
  }

  function renderSideCharts() {
    sideCharts.left1 = echarts.init(document.getElementById('chartLeft1'));
    sideCharts.right1 = echarts.init(document.getElementById('chartRight1'));
    sideCharts.left2 = echarts.init(document.getElementById('chartLeft2'));
    sideCharts.right2 = echarts.init(document.getElementById('chartRight2'));

    sideCharts.left1.setOption({
      ...HV.baseChartOption(),
      grid: { left: 55, right: 10, top: 10, bottom: 20 },
      xAxis: { type: 'value', axisLabel: { color: c.muted, fontSize: 10 }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
      yAxis: { type: 'category', data: [], axisLabel: { color: c.muted, fontSize: 10 } },
      series: [{
        type: 'bar', data: [],
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: c.accent2 }, { offset: 1, color: c.accent },
          ]),
        },
      }],
    });
    sideCharts.right1.setOption({
      ...HV.baseChartOption(),
      tooltip: { trigger: 'item' },
      series: [{ type: 'pie', radius: ['40%', '68%'], data: [], label: { color: c.text, fontSize: 10 } }],
    });
    sideCharts.left2.setOption({
      ...HV.baseChartOption(),
      grid: { left: 50, right: 10, top: 30, bottom: 40 },
      legend: { data: ['拥堵', '单价'], textStyle: { color: c.muted, fontSize: 10 } },
      xAxis: { type: 'category', data: [], axisLabel: { color: c.muted, fontSize: 9, rotate: 30 } },
      yAxis: [
        { type: 'value', axisLabel: { color: c.muted, fontSize: 9 }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
        { type: 'value', axisLabel: { color: c.muted, fontSize: 9 }, splitLine: { show: false } },
      ],
      series: [
        { name: '拥堵', type: 'bar', data: [], itemStyle: { color: (p) => HV.congColor(p.value) } },
        { name: '单价', type: 'line', yAxisIndex: 1, data: [], itemStyle: { color: c.accent }, smooth: true },
      ],
    });
    sideCharts.right2.setOption({
      ...HV.baseChartOption(),
      grid: { left: 45, right: 10, top: 20, bottom: 30 },
      xAxis: { type: 'category', data: [], axisLabel: { color: c.muted, fontSize: 9, interval: 4 } },
      yAxis: { type: 'value', axisLabel: { color: c.muted, fontSize: 9 }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
      series: [{
        type: 'line', data: [], smooth: true, itemStyle: { color: c.accent },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(201,162,39,0.45)' }, { offset: 1, color: 'rgba(201,162,39,0.02)' },
        ]) },
      }],
    });

    refreshSideCharts();
    window.addEventListener('resize', () => {
      Object.values(sideCharts).forEach(ch => ch && ch.resize());
      mapChart && mapChart.resize();
    });
  }

  async function init() {
    mapChart = echarts.init(document.getElementById('mainMap'));
    await loadWorld();
    renderSideCharts();
    await renderMap();
  }

  init();
})();
