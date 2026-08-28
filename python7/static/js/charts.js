/* 多类型 ECharts 图表分页渲染 */
(function () {
  const page = window.CHART_PAGE || 1;
  const c = HV.chartColors();
  const pages = {
    1: [
      { id: 'stacked_area', title: '堆叠面积图', h: 'xl' },
      { id: 'bump', title: '凹凸图（城市排名）', h: '' },
      { id: 'dynamic_line', title: '动态排序折线图', h: '' },
      { id: 'broken_axis', title: '断轴柱状图', h: '' },
      { id: 'stacked_bar', title: '堆叠柱状图', h: '' },
      { id: 'waterfall', title: '阶梯瀑布图', h: '' },
      { id: 'dynamic_bar', title: '动态排序柱状图', h: '' },
      { id: 'dashed_bar', title: '虚线柱状图', h: '' },
    ],
    2: [
      { id: 'matrix_bar', title: '矩阵坐标系微型条形图', h: '' },
      { id: 'scroll_legend', title: '可滚动图例柱状图', h: 'xl' },
      { id: 'anscombe', title: '安斯库姆四重奏散点图', h: 'xl' },
      { id: 'theme_river', title: '主题河流图', h: 'xl' },
      { id: 'pictorial', title: '象形柱图', h: '' },
      { id: 'calendar', title: '农历/日历热力', h: 'xl' },
      { id: 'heatmap', title: '相关矩阵（热力图）', h: '' },
      { id: 'single_axis', title: '单轴散点图', h: '' },
    ],
    3: [
      { id: 'nebula', title: '大规模星云散点图', h: 'xl' },
      { id: 'corr_scatter', title: '相关矩阵（散点图）', h: '' },
      { id: 'radial_tree', title: '径向树状图', h: 'xl' },
      { id: 'graph', title: '关系图（隐藏重叠标签）', h: 'xl' },
      { id: 'webkit', title: 'WebKit 模块关系依赖图', h: 'xl' },
      { id: 'parallel_aqi', title: 'AQI 分布（平行坐标）', h: 'xl' },
      { id: 'nested_pie', title: '嵌套环形图', h: '' },
      { id: 'npm_graph', title: 'NPM 依赖关系图', h: 'xl' },
    ],
    4: [
      { id: 'bar3d', title: 'Bar3D 打卡统计柱状图', h: 'xl' },
      { id: 'scatter3d', title: '三维散点图', h: 'xl' },
      { id: 'gauge', title: '阶段速度仪表盘', h: '' },
      { id: 'stacked_bar', title: '三维堆叠示意（柱）', h: '' },
      { id: 'nebula', title: '三维散点与散点矩阵结合', h: 'xl' },
      { id: 'heatmap', title: '散点矩阵辅助热力', h: '' },
    ],
  };

  const grid = document.getElementById('chartGrid');
  const list = pages[page] || pages[1];
  list.forEach((item, idx) => {
    const card = document.createElement('div');
    card.className = 'chart-card';
    card.innerHTML = `<h4>${item.title}</h4><div class="echart ${item.h || ''}" id="c${idx}"></div>`;
    grid.appendChild(card);
  });

  async function build(name, el) {
    const data = await HV.fetchJSON('/api/chart/' + name);
    const chart = echarts.init(el);
    const base = HV.baseChartOption();
    let option = {};

    switch (name) {
      case 'stacked_area':
        option = {
          ...base,
          legend: { data: data.series.map(s => s.name), textStyle: { color: c.muted } },
          xAxis: { type: 'category', data: data.years, axisLabel: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: data.series.map((s, i) => ({
            name: s.name, type: 'line', stack: 'total', areaStyle: {}, smooth: true,
            data: s.data, itemStyle: { color: c.palette[i] },
          })),
        };
        break;
      case 'bump':
        option = {
          ...base,
          xAxis: { type: 'category', data: data.cities, axisLabel: { color: c.muted, rotate: 20 } },
          yAxis: { type: 'value', inverse: true, min: 1, axisLabel: { color: c.muted }, name: '排名', nameTextStyle: { color: c.muted } },
          series: [{ type: 'line', data: data.ranks, symbolSize: 14, lineStyle: { width: 3, color: c.accent }, itemStyle: { color: c.accent2 },
            label: { show: true, formatter: p => data.prices[p.dataIndex] ? (data.prices[p.dataIndex]/1e4).toFixed(0)+'万' : '', color: c.text } }],
        };
        break;
      case 'dynamic_line': {
        option = {
          ...base,
          xAxis: { type: 'category', data: data.months, axisLabel: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: [{ type: 'line', data: data.values, smooth: true, itemStyle: { color: c.accent2 },
            areaStyle: { color: new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'rgba(61,139,253,0.4)'},{offset:1,color:'rgba(61,139,253,0)'}]) } }],
        };
        let i = 0;
        setInterval(() => {
          const v = data.values.slice();
          v.push(v.shift());
          const m = data.months.slice();
          m.push(m.shift());
          chart.setOption({ xAxis: { data: m }, series: [{ data: v }] });
          i++;
        }, 1500);
        break;
      }
      case 'broken_axis':
        option = {
          ...base,
          xAxis: { type: 'category', data: data.cities, axisLabel: { color: c.muted, rotate: 25, fontSize: 10 } },
          yAxis: [
            { type: 'value', max: Math.max(...data.values) * 0.35, axisLabel: { color: c.muted }, splitLine: { show: false } },
            { type: 'value', min: Math.max(...data.values) * 0.55, axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          ],
          series: [
            { type: 'bar', data: data.values.map(v => Math.min(v, Math.max(...data.values) * 0.35)), itemStyle: { color: c.accent2 } },
            { type: 'bar', yAxisIndex: 1, data: data.values, itemStyle: { color: c.accent } },
          ],
        };
        break;
      case 'stacked_bar':
        option = {
          ...base,
          legend: { data: ['数量', '均价'], textStyle: { color: c.muted } },
          xAxis: { type: 'category', data: data.types, axisLabel: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: [
            { name: '数量', type: 'bar', stack: 't', data: data.counts, itemStyle: { color: c.accent2 } },
            { name: '均价', type: 'bar', stack: 't', data: data.prices.map(v => Math.round(v / 1e5)), itemStyle: { color: c.accent } },
          ],
        };
        break;
      case 'waterfall': {
        const helpers = [];
        let acc = 0;
        data.values.forEach((v, i) => {
          if (i === 0 || i === data.values.length - 1) { helpers.push(0); acc = v; }
          else { helpers.push(acc); acc += v; }
        });
        option = {
          ...base,
          xAxis: { type: 'category', data: data.labels, axisLabel: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: [
            { type: 'bar', stack: 'b', data: helpers, itemStyle: { color: 'transparent' }, tooltip: { show: false } },
            { type: 'bar', stack: 'b', data: data.values.map(Math.abs),
              itemStyle: { color: (p) => data.values[p.dataIndex] >= 0 ? c.accent : c.palette[3] } },
          ],
        };
        break;
      }
      case 'dynamic_bar': {
        option = {
          ...base,
          grid: { left: 80, right: 40, top: 20, bottom: 30 },
          xAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          yAxis: { type: 'category', data: data.names, axisLabel: { color: c.muted } },
          series: [{ type: 'bar', data: data.values, itemStyle: { color: c.accent } }],
        };
        setInterval(() => {
          const pairs = data.names.map((n, i) => ({ n, v: data.values[i] * (0.9 + Math.random() * 0.2) }));
          pairs.sort((a, b) => a.v - b.v);
          chart.setOption({ yAxis: { data: pairs.map(p => p.n) }, series: [{ data: pairs.map(p => Math.round(p.v)) }] });
        }, 2000);
        break;
      }
      case 'matrix_bar':
        option = {
          ...base,
          grid: { left: 60, right: 20, top: 20, bottom: 40 },
          xAxis: { type: 'category', data: data.items.map(i => i.name), axisLabel: { color: c.muted, rotate: 30, fontSize: 10 } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: [{
            type: 'bar', data: data.items.map(i => i.value),
            itemStyle: { color: p => HV.congColor(data.items[p.dataIndex].cong) },
            barWidth: 8,
          }],
        };
        break;
      case 'scroll_legend':
        option = {
          ...base,
          legend: { type: 'scroll', orient: 'vertical', right: 0, top: 20, bottom: 20, data: data.streets, textStyle: { color: c.muted } },
          grid: { left: 50, right: 120, top: 30, bottom: 30 },
          xAxis: { type: 'category', data: ['拥堵', '单价/1000'], axisLabel: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: data.streets.map((s, i) => ({
            name: s, type: 'bar',
            data: [data.cong[i], Math.round((data.pps[i] || 0) / 1000)],
            itemStyle: { color: c.palette[i % c.palette.length] },
          })),
        };
        break;
      case 'anscombe':
        option = {
          ...base,
          title: data.sets.map((_, i) => ({ text: 'Set ' + (i + 1), left: (i % 2) * 50 + 10 + '%', top: Math.floor(i / 2) * 50 + 2 + '%', textStyle: { color: c.muted, fontSize: 12 } })),
          grid: data.sets.map((_, i) => ({ left: (i % 2) * 50 + 8 + '%', top: Math.floor(i / 2) * 50 + 12 + '%', width: '38%', height: '32%' })),
          xAxis: data.sets.map((_, i) => ({ gridIndex: i, axisLabel: { color: c.muted, fontSize: 9 }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } })),
          yAxis: data.sets.map((_, i) => ({ gridIndex: i, axisLabel: { color: c.muted, fontSize: 9 }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } })),
          series: data.sets.map((set, i) => ({ type: 'scatter', xAxisIndex: i, yAxisIndex: i, data: set, itemStyle: { color: c.palette[i] } })),
        };
        break;
      case 'theme_river':
        option = {
          ...base,
          tooltip: { trigger: 'axis' },
          singleAxis: { type: 'category', data: [...new Set(data.data.map(d => d[0]))], axisLabel: { color: c.muted }, top: 40, bottom: 40 },
          series: [{ type: 'themeRiver', data: data.data, label: { show: false },
            itemStyle: { borderWidth: 0 } }],
          legend: { data: data.types, textStyle: { color: c.muted } },
          color: c.palette,
        };
        break;
      case 'pictorial':
        option = {
          ...base,
          xAxis: { type: 'category', data: data.cities, axisLabel: { color: c.muted, rotate: 20 } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } } },
          series: [{
            type: 'pictorialBar',
            data: data.values,
            symbol: 'path://M0,10 L10,10 C5.5,10 5.5,5 5,0 C4.5,5 4.5,10 0,10 z',
            itemStyle: { color: c.accent },
          }],
        };
        break;
      case 'calendar':
        option = {
          ...base,
          tooltip: { formatter: p => p.data[0] + ': ' + p.data[1] },
          visualMap: { min: 0, max: 100, orient: 'horizontal', left: 'center', bottom: 0, textStyle: { color: c.muted }, inRange: { color: ['#12253f', c.accent2, c.accent] } },
          calendar: { range: data.year, cellSize: ['auto', 14], top: 40, left: 40, right: 20,
            itemStyle: { borderWidth: 0.5, borderColor: 'rgba(255,255,255,0.08)' },
            yearLabel: { color: c.text }, monthLabel: { color: c.muted }, dayLabel: { color: c.muted } },
          series: [{ type: 'heatmap', coordinateSystem: 'calendar', data: data.data }],
        };
        break;
      case 'heatmap':
        option = {
          ...base,
          tooltip: { position: 'top' },
          grid: { left: 70, right: 30, top: 30, bottom: 50 },
          xAxis: { type: 'category', data: data.labels, splitArea: { show: true }, axisLabel: { color: c.muted } },
          yAxis: { type: 'category', data: data.labels, splitArea: { show: true }, axisLabel: { color: c.muted } },
          visualMap: { min: -1, max: 1, calculable: true, orient: 'horizontal', left: 'center', bottom: 0, textStyle: { color: c.muted },
            inRange: { color: ['#3d8bfd', '#12253f', '#c9a227'] } },
          series: [{ type: 'heatmap', data: data.data, label: { show: true, color: '#fff', fontSize: 10 } }],
        };
        break;
      case 'single_axis':
        option = {
          ...base,
          singleAxis: { type: 'value', top: 40, bottom: 40, axisLabel: { color: c.muted } },
          series: [{ type: 'scatter', coordinateSystem: 'singleAxis', data: data.data.map(d => d[1]), symbolSize: 8, itemStyle: { color: c.accent2 } }],
        };
        break;
      case 'nebula':
        option = {
          ...base,
          xAxis: { name: '面积', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } },
          yAxis: { name: '总价(万)', axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } },
          series: [{ type: 'scatter', data: data.data, symbolSize: d => 4 + (d[2] || 1) * 2,
            itemStyle: { color: 'rgba(61,139,253,0.55)' }, large: true }],
        };
        break;
      case 'corr_scatter':
        option = {
          ...base,
          legend: { data: ['面积-单价', '拥堵-单价'], textStyle: { color: c.muted } },
          xAxis: { axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } },
          yAxis: { axisLabel: { color: c.muted }, splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } } },
          series: [
            { name: '面积-单价', type: 'scatter', data: data.data, itemStyle: { color: c.accent } },
            { name: '拥堵-单价', type: 'scatter', data: data.data2, itemStyle: { color: c.accent2 } },
          ],
        };
        break;
      case 'radial_tree':
        option = {
          ...base,
          series: [{
            type: 'tree', layout: 'radial', data: [data],
            label: { color: c.text, fontSize: 11 },
            lineStyle: { color: c.accent2, curveness: 0.5 },
            expandAndCollapse: true, animationDuration: 500,
          }],
        };
        break;
      case 'graph':
        option = {
          ...base,
          series: [{
            type: 'graph', layout: 'force', roam: true,
            data: data.nodes.map(n => ({ ...n, label: { show: true, color: c.text } })),
            links: data.links, label: { position: 'right', hideOverlap: true },
            force: { repulsion: 120 },
            lineStyle: { color: 'rgba(201,162,39,0.45)', curveness: 0.2 },
            itemStyle: { color: c.accent2 },
          }],
        };
        break;
      case 'webkit':
        option = {
          ...base,
          legend: { data: data.categories.map(c => c.name), textStyle: { color: c.muted } },
          series: [{
            type: 'graph', layout: 'force', roam: true, categories: data.categories,
            data: data.nodes, links: data.links,
            label: { show: true, color: c.text, fontSize: 10 },
            force: { repulsion: 180, edgeLength: 80 },
            lineStyle: { color: 'source', curveness: 0.15 },
          }],
        };
        break;
      case 'parallel_aqi':
        option = {
          ...base,
          parallelAxis: data.dims.map((d, i) => ({ dim: i, name: d, nameTextStyle: { color: c.muted }, axisLabel: { color: c.muted } })),
          parallel: { left: 60, right: 40, top: 40, bottom: 30 },
          series: [{ type: 'parallel', data: data.data, lineStyle: { width: 1, color: 'rgba(61,139,253,0.45)' } }],
        };
        break;
      case 'nested_pie':
        option = {
          ...base,
          tooltip: { trigger: 'item' },
          series: [
            { type: 'pie', radius: [0, '35%'], data: data.inner, label: { color: c.text, fontSize: 10 }, itemStyle: { borderColor: '#0a1628', borderWidth: 2 } },
            { type: 'pie', radius: ['45%', '68%'], data: data.outer, label: { color: c.muted, fontSize: 10 }, itemStyle: { borderColor: '#0a1628', borderWidth: 2 } },
          ],
          color: c.palette,
        };
        break;
      case 'npm_graph':
        option = {
          ...base,
          series: [{
            type: 'graph', layout: 'force', roam: true, data: data.nodes, links: data.links,
            force: { repulsion: 30, edgeLength: 20 },
            itemStyle: { color: c.accent2 },
            lineStyle: { width: 0.5, color: 'rgba(201,162,39,0.25)' },
            label: { show: false },
          }],
        };
        break;
      case 'gauge':
        option = {
          ...base,
          series: [
            {
              type: 'gauge', min: 0, max: 100, radius: '75%',
              axisLine: { lineStyle: { width: 14, color: [[0.3, '#3ecf8e'], [0.7, '#f0c040'], [1, '#e85d5d']] } },
              pointer: { itemStyle: { color: c.accent } },
              detail: { formatter: '拥堵 {value}', color: c.text, fontSize: 14 },
              data: [{ value: data.value, name: '街道拥堵' }],
              title: { color: c.muted },
            },
            {
              type: 'gauge', min: 0, max: 100, radius: '45%', center: ['50%', '55%'],
              axisLine: { lineStyle: { width: 8, color: [[1, c.accent2]] } },
              detail: { formatter: '房价指数 {value}', color: c.accent, fontSize: 12, offsetCenter: [0, '70%'] },
              data: [{ value: data.price_index }],
              pointer: { show: true, length: '50%' },
            },
          ],
        };
        break;
      case 'dashed_bar':
        option = {
          ...base,
          xAxis: { type: 'category', data: data.labels.map(String), axisLabel: { color: c.muted }, name: '居室', nameTextStyle: { color: c.muted } },
          yAxis: { type: 'value', axisLabel: { color: c.muted }, splitLine: { lineStyle: { type: 'dashed', color: 'rgba(255,255,255,0.08)' } } },
          series: [{
            type: 'bar', data: data.values,
            itemStyle: {
              color: 'transparent',
              borderColor: c.accent,
              borderWidth: 2,
              borderType: 'dashed',
            },
          }],
        };
        break;
      case 'bar3d':
        option = {
          tooltip: {},
          visualMap: { max: 20, inRange: { color: [c.accent2, c.accent] }, textStyle: { color: c.muted } },
          xAxis3D: { type: 'category', data: data.cities, axisLabel: { color: c.muted } },
          yAxis3D: { type: 'category', data: data.hours, axisLabel: { color: c.muted } },
          zAxis3D: { type: 'value', axisLabel: { color: c.muted } },
          grid3D: { boxWidth: 160, boxDepth: 80, viewControl: { projection: 'perspective' }, light: { main: { intensity: 1.2 } } },
          series: [{ type: 'bar3D', data: data.data, shading: 'lambert', label: { show: false } }],
        };
        break;
      case 'scatter3d':
        option = {
          tooltip: {},
          xAxis3D: { name: '面积', axisLabel: { color: c.muted } },
          yAxis3D: { name: '房间', axisLabel: { color: c.muted } },
          zAxis3D: { name: '总价万', axisLabel: { color: c.muted } },
          grid3D: { viewControl: { autoRotate: true }, light: { main: { intensity: 1.2 } } },
          series: [{ type: 'scatter3D', data: data.data, symbolSize: 6, itemStyle: { color: c.accent } }],
        };
        break;
      default:
        option = { title: { text: '暂无', textStyle: { color: c.muted } } };
    }
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
  }

  list.forEach((item, idx) => build(item.id, document.getElementById('c' + idx)));
})();