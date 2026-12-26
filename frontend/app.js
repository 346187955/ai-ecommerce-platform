/* AI 电商平台前端：无构建依赖，直接调用 FastAPI RESTful API */
const STATE = {
  token: localStorage.getItem('aiec_token') || '',
  user: null,
  page: 'dashboard',
  aiTab: 'copy',
  userTab: 'users',
  storefront: false,
  productFilter: { keyword: '', status: '', store_id: '', channel: '', low_stock: false },
  orderFilter: { status: '', channel: '' },
  sfFilter: { keyword: '', category_id: '' },
  cart: {},
  health: null,
};

const NAV = [
  { group: '总览' },
  { id: 'dashboard', label: '数据看板', icon: '▤', perm: 'dashboard:view', desc: '实时掌握经营全貌与 AI 运营指标' },
  { group: '商品与交易' },
  { id: 'products', label: '商品管理', icon: '◈', perm: 'product:read', desc: 'SKU、库存、渠道来源与 AI 素材管理' },
  { id: 'orders', label: '订单管理', icon: '▧', perm: 'order:read', desc: '订单履约状态流转与交易查询' },
  { id: 'stores', label: '店铺与分类', icon: '◉', perm: 'store:read', desc: '多店铺经营与商品类目维护' },
  { group: 'AI 能力' },
  { id: 'ai', label: 'AI 工作台', icon: '✦', perm: 'ai:use', desc: '大模型文案、AI 生图、多模态分析与一键上架' },
  { group: '渠道与系统' },
  { id: 'channels', label: '多渠道对接', icon: '⇄', perm: 'channel:read', desc: '淘宝/天猫/抖音/拼多多 API 同步与日志' },
  { id: 'jobs', label: '异步任务中心', icon: '◷', perm: 'task:read', desc: '后台任务队列与定时同步状态' },
  { id: 'users', label: '用户与权限', icon: '⚙', perm: 'user:read', desc: 'RBAC 角色权限矩阵与账号管理' },
];

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const money = (n) => '¥' + Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

async function api(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  // 同时发送标准 Authorization 与自定义 X-Auth-Token，兼容会覆盖 Authorization 的发布网关
  if (STATE.token) {
    headers.Authorization = 'Bearer ' + STATE.token;
    headers['X-Auth-Token'] = STATE.token;
  }
  const res = await fetch(path, { ...opts, headers });
  if (res.status === 401 && !path.includes('/auth/login')) {
    logout(true);
    throw new Error('登录已过期');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `请求失败 (${res.status})`);
  return data;
}

function toast(msg, type = '') {
  const el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = msg;
  $('#toast-root').appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

function can(perm) {
  const perms = STATE.user?.permissions || [];
  return perms.includes('admin:all') || perms.includes(perm);
}

function badgeStatus(status) {
  const map = {
    active: ['green', '在售'], draft: ['gray', '草稿'], off: ['gray', '下架'],
    pending: ['amber', '待付款'], paid: ['blue', '已付款'], shipped: ['purple', '已发货'],
    completed: ['green', '已完成'], cancelled: ['red', '已取消'],
    success: ['green', '成功'], failed: ['red', '失败'], running: ['blue', '进行中'],
    queued: ['amber', '排队中'], disabled: ['red', '已禁用'], frozen: ['amber', '已冻结'],
  };
  const [cls, label] = map[status] || ['gray', status];
  return `<span class="badge badge-${cls}">${esc(label)}</span>`;
}

function modal(title, bodyHtml, footHtml = '') {
  $('#modal-root').innerHTML = `<div class="modal-mask" onclick="if(event.target===this)closeModal()">
    <div class="modal"><div class="modal-head"><h3>${esc(title)}</h3><button class="btn btn-ghost btn-sm" onclick="closeModal()">✕</button></div>
    <div id="modal-body">${bodyHtml}</div><div class="modal-foot">${footHtml}</div></div></div>`;
}
function closeModal() { $('#modal-root').innerHTML = ''; }
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); toast('已复制到剪贴板'); }
  catch { toast('复制失败，请手动选择文本', 'error'); }
}

/* ---------- 登录 ---------- */
function logout(expired = false) {
  STATE.token = ''; STATE.user = null; STATE.storefront = false;
  localStorage.removeItem('aiec_token');
  $('#app-view').classList.add('hidden');
  $('#login-view').classList.remove('hidden');
  if (expired) toast('登录已过期，请重新登录', 'error');
}

async function doLogin(username, password) {
  try {
    const data = await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) });
    STATE.token = data.access_token;
    STATE.user = data.user;
    localStorage.setItem('aiec_token', STATE.token);
    $('#login-view').classList.add('hidden');
    $('#app-view').classList.remove('hidden');
    $('#user-avatar').textContent = (data.user.nickname || data.user.username).slice(0, 1);
    $('#user-name').textContent = data.user.nickname || data.user.username;
    $('#user-role').textContent = data.user.role_name || '';
    try {
      STATE.health = await api('/api/health');
      $('#status-chip').textContent = `AI ${STATE.health.ai_mode === 'live' ? '实时模型' : '演示模式'} · 缓存 ${STATE.health.cache_backend}`;
    } catch {}
    renderNav();
    navigate('dashboard');
  } catch (e) {
    $('#login-error').textContent = e.message;
  }
}

function renderNav() {
  const allowed = NAV.filter(n => !n.perm || can(n.perm));
  $('#nav').innerHTML = allowed.map(n => n.group
    ? `<div class="nav-group">${esc(n.group)}</div>`
    : `<button class="nav-item ${STATE.page === n.id && !STATE.storefront ? 'active' : ''}" onclick="navigate('${n.id}')"><span class="nav-icon">${n.icon}</span><span>${n.label}</span></button>`
  ).join('');
}

function navigate(page) {
  STATE.page = page;
  STATE.storefront = false;
  $('#btn-back-admin').classList.add('hidden');
  $('#btn-storefront').classList.remove('hidden');
  renderNav();
  const meta = NAV.find(n => n.id === page) || {};
  $('#page-title').textContent = meta.label || '';
  $('#page-subtitle').textContent = meta.desc || '';
  const renderers = { dashboard: renderDashboard, products: renderProducts, orders: renderOrders, stores: renderStores, ai: renderAI, channels: renderChannels, jobs: renderJobs, users: renderUsers };
  (renderers[page] || renderDashboard)();
}

function showStorefront() {
  STATE.storefront = true;
  $('#btn-back-admin').classList.remove('hidden');
  $('#btn-storefront').classList.add('hidden');
  $('#page-title').textContent = '智选 AI 商城';
  $('#page-subtitle').textContent = '消费者前台 · 支持加购下单并同步至订单中心';
  renderNav();
  renderStorefront();
}

/* ---------- 图表 ---------- */
function lineChart(points, metric = 'revenue') {
  const w = 760, h = 240, pad = { l: 48, r: 16, t: 16, b: 30 };
  const vals = points.map(p => p[metric]);
  const max = Math.max(1, ...vals) * 1.15;
  const stepX = (w - pad.l - pad.r) / Math.max(1, points.length - 1);
  const coords = points.map((p, i) => [pad.l + i * stepX, h - pad.b - (p[metric] / max) * (h - pad.t - pad.b)]);
  const line = coords.map((c, i) => `${i ? 'L' : 'M'}${c[0].toFixed(1)},${c[1].toFixed(1)}`).join(' ');
  const area = `${line} L${coords.at(-1)[0].toFixed(1)},${h - pad.b} L${coords[0][0].toFixed(1)},${h - pad.b} Z`;
  const grid = [0, .25, .5, .75, 1].map(r => {
    const y = pad.t + r * (h - pad.t - pad.b);
    return `<line x1="${pad.l}" y1="${y}" x2="${w - pad.r}" y2="${y}" stroke="#e5e9f2" stroke-dasharray="4 4"/>
      <text x="${pad.l - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#94a3b8">${Math.round(max * (1 - r))}</text>`;
  }).join('');
  const labels = points.map((p, i) => (i % Math.max(1, Math.floor(points.length / 7)) === 0 || i === points.length - 1)
    ? `<text x="${coords[i][0].toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#94a3b8">${p.date}</text>` : '').join('');
  const dots = coords.filter((_, i) => i % Math.max(1, Math.floor(points.length / 12)) === 0)
    .map(c => `<circle cx="${c[0].toFixed(1)}" cy="${c[1].toFixed(1)}" r="3" fill="#4f46e5"/>`).join('');
  return `<svg class="chart-svg" viewBox="0 0 ${w} ${h}"><defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4f46e5" stop-opacity=".22"/><stop offset="100%" stop-color="#4f46e5" stop-opacity="0"/></linearGradient>
    </defs>${grid}<path d="${area}" fill="url(#areaGrad)"/><path d="${line}" fill="none" stroke="#4f46e5" stroke-width="2.5" stroke-linejoin="round"/>${dots}${labels}</svg>`;
}

function donutChart(items) {
  const colors = ['#4f46e5', '#0ea5e9', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6'];
  const total = items.reduce((s, i) => s + i.revenue, 0) || 1;
  let angle = -Math.PI / 2;
  const r = 64, cx = 92, cy = 92, stroke = 26;
  const circles = items.map((it, idx) => {
    const frac = it.revenue / total;
    const dash = frac * 2 * Math.PI * r;
    const el = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${colors[idx % colors.length]}" stroke-width="${stroke}"
      stroke-dasharray="${dash.toFixed(2)} ${(2 * Math.PI * r - dash).toFixed(2)}" stroke-dashoffset="${(-angle + Math.PI / 2) * r}" transform="rotate(-90 ${cx} ${cy})"/>`;
    angle += frac * 2 * Math.PI;
    return el;
  }).join('');
  const legend = items.map((it, idx) => `<span><i class="legend-dot" style="background:${colors[idx % colors.length]}"></i>${esc(it.label)} ${Math.round(it.revenue / total * 100)}%</span>`).join('');
  return `<svg class="chart-svg" viewBox="0 0 184 184" style="max-width:190px;margin:0 auto">${circles}
    <text x="${cx}" y="${cy - 2}" text-anchor="middle" font-size="12" fill="#64748b">渠道营收</text>
    <text x="${cx}" y="${cy + 18}" text-anchor="middle" font-size="15" font-weight="700" fill="#1e293b">${money(total)}</text></svg><div class="legend">${legend}</div>`;
}

/* ---------- 数据看板 ---------- */
async function renderDashboard() {
  $('#content').innerHTML = `<div class="empty">正在加载经营数据…</div>`;
  try {
    const d = await api('/api/analytics/overview');
    const k = d.kpi;
    const kpis = [
      { label: '近 30 日成交额', value: money(k.revenue), icon: '¥', foot: `环比 ${k.growth_percent >= 0 ? '<span class="trend-up">+' : '<span class="trend-down">'}${k.growth_percent}% · GMV ${money(k.gmv)}` },
      { label: '有效订单数', value: k.orders, icon: '▧', foot: `客单价 ${money(k.aov)}` },
      { label: '在售商品 / 店铺', value: `${k.products} / ${k.stores}`, icon: '◈', foot: `注册用户 ${k.users} 人` },
      { label: 'AI 任务 / 同步成功', value: `${k.ai_tasks} / ${k.sync_success}`, icon: '✦', foot: 'AI 驱动运营与渠道自动化' },
    ];
    const maxStatus = Math.max(1, ...d.statuses.map(s => s.count));
    $('#content').innerHTML = `
      <div class="grid grid-4" style="margin-bottom:16px">${kpis.map(c => `<div class="kpi">
        <div class="kpi-label">${c.label}<span class="kpi-icon">${c.icon}</span></div>
        <div class="kpi-value">${c.value}</div><div class="kpi-foot">${c.foot}</div></div>`).join('')}</div>
      <div class="grid grid-2-1" style="margin-bottom:16px">
        <div class="card"><div class="card-head"><div><h3 class="card-title">营收趋势（近 30 日）</h3><span class="card-sub">按成交订单汇总，单位：元</span></div>
          <button class="btn btn-subtle btn-sm" onclick="renderDashboard()">刷新</button></div>${lineChart(d.trend)}</div>
        <div class="card"><div class="card-head"><h3 class="card-title">渠道营收分布</h3></div>${donutChart(d.channels)}</div>
      </div>
      <div class="grid grid-2" style="margin-bottom:16px">
        <div class="card"><div class="card-head"><h3 class="card-title">订单状态分布</h3></div>
          ${d.statuses.map(s => `<div class="bar-row"><span>${s.label}</span><div class="bar-track"><div class="bar-fill" style="width:${(s.count / maxStatus * 100).toFixed(1)}%"></div></div><span class="bar-val">${s.count}</span></div>`).join('')}</div>
        <div class="card"><div class="card-head"><h3 class="card-title">库存预警</h3><span class="card-sub">库存低于 200 的商品</span></div>
          ${d.low_stock.length ? `<div class="table-wrap"><table><thead><tr><th>商品</th><th>SKU</th><th>库存</th></tr></thead><tbody>${d.low_stock.map(p => `<tr><td>${esc(p.title)}</td><td>${esc(p.sku)}</td><td><span class="badge badge-red">${p.stock}</span></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">暂无低库存商品</div>'}</div>
      </div>
      <div class="grid grid-2">
        <div class="card"><div class="card-head"><h3 class="card-title">热销商品 TOP 6</h3></div>
          <div class="table-wrap"><table><thead><tr><th>商品</th><th>销量</th><th>销售额</th></tr></thead><tbody>${d.top_products.map(p => `<tr><td>${esc(p.title)}</td><td>${p.sales}</td><td>${money(p.revenue)}</td></tr>`).join('')}</tbody></table></div></div>
        <div class="card"><div class="card-head"><h3 class="card-title">店铺经营对比</h3></div>
          <div class="table-wrap"><table><thead><tr><th>店铺</th><th>商品数</th><th>订单数</th><th>营收</th></tr></thead><tbody>${d.stores.map(s => `<tr><td>${esc(s.name)}</td><td>${s.products}</td><td>${s.orders}</td><td>${money(s.revenue)}</td></tr>`).join('')}</tbody></table></div></div>
      </div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card error">${esc(e.message)}</div>`; }
}

/* ---------- 商品管理 ---------- */
async function renderProducts() {
  const f = STATE.productFilter;
  const qs = new URLSearchParams({ page_size: '100' });
  if (f.keyword) qs.set('keyword', f.keyword);
  if (f.status) qs.set('status', f.status);
  if (f.store_id) qs.set('store_id', f.store_id);
  if (f.channel) qs.set('channel', f.channel);
  if (f.low_stock) qs.set('low_stock', 'true');
  try {
    const [data, stores, cats] = await Promise.all([
      api('/api/products?' + qs), api('/api/stores'), api('/api/categories'),
    ]);
    const storeOpts = stores.items.map(s => `<option value="${s.id}" ${f.store_id == s.id ? 'selected' : ''}>${esc(s.name)}</option>`).join('');
    const channelOpts = ['self', 'taobao', 'tmall', 'douyin', 'pdd'].map(c => `<option value="${c}" ${f.channel === c ? 'selected' : ''}>${c}</option>`).join('');
    $('#content').innerHTML = `<div class="card">
      <div class="card-head"><div><h3 class="card-title">商品列表（共 ${data.total} 件）</h3><span class="card-sub">支持 SKU 唯一性校验、库存预警与 AI 素材标识</span></div>
        <div class="row-actions">
          ${can('ai:use') ? '<button class="btn btn-primary btn-sm" onclick="navigate(\'ai\');setAITab(\'workflow\')">✦ AI 一键上架</button>' : ''}
          ${can('product:write') ? '<button class="btn btn-subtle btn-sm" onclick="openProductModal()">＋ 新建商品</button>' : ''}
        </div></div>
      <div class="toolbar">
        <input class="input" id="pf-keyword" placeholder="搜索商品标题 / SKU" value="${esc(f.keyword)}" onkeydown="if(event.key==='Enter')applyProductFilter()" />
        <select class="select" id="pf-status" onchange="applyProductFilter()"><option value="">全部状态</option>${['active', 'draft', 'off'].map(s => `<option value="${s}" ${f.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select>
        <select class="select" id="pf-store" onchange="applyProductFilter()"><option value="">全部门店</option>${storeOpts}</select>
        <select class="select" id="pf-channel" onchange="applyProductFilter()"><option value="">全部渠道</option>${channelOpts}</select>
        <label style="display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted)"><input type="checkbox" ${f.low_stock ? 'checked' : ''} onchange="STATE.productFilter.low_stock=this.checked;renderProducts()" />仅低库存</label>
        <button class="btn btn-subtle btn-sm" onclick="applyProductFilter()">筛选</button>
      </div>
      <div class="table-wrap"><table><thead><tr><th>商品</th><th>分类</th><th>价格</th><th>库存 / 销量</th><th>渠道</th><th>状态</th><th>操作</th></tr></thead><tbody>
      ${data.items.map(p => `<tr>
        <td><div class="cell-product"><img class="thumb" src="${esc(p.cover_url)}" alt=""/><div><strong>${esc(p.title)}</strong><small>${esc(p.sku)} ${p.ai_generated ? '<span class="badge badge-purple">AI 生成</span>' : ''}</small></div></div></td>
        <td>${esc(cats.items.find(c => c.id === p.category_id)?.name || '—')}</td>
        <td><strong>${money(p.price)}</strong><br/><small style="color:var(--muted);text-decoration:line-through">${money(p.original_price)}</small></td>
        <td>${p.stock < 200 ? `<span class="badge badge-red">${p.stock}</span>` : p.stock} / ${p.sales}</td>
        <td><span class="badge badge-gray">${esc(p.channel)}</span></td>
        <td>${badgeStatus(p.status)}</td>
        <td><div class="row-actions">${can('product:write') ? `<button class="btn btn-subtle btn-sm" onclick="openProductModal(${p.id})">编辑</button><button class="btn btn-danger btn-sm" onclick="deleteProduct(${p.id})">删除</button>` : '—'}</div></td>
      </tr>`).join('')}</tbody></table></div>
      <div class="pager"><span>显示 ${data.items.length} / ${data.total} 条</span><span>缓存加速已启用</span></div>
    </div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
function applyProductFilter() {
  STATE.productFilter.keyword = $('#pf-keyword').value.trim();
  STATE.productFilter.status = $('#pf-status').value;
  STATE.productFilter.store_id = $('#pf-store').value;
  STATE.productFilter.channel = $('#pf-channel').value;
  renderProducts();
}
async function openProductModal(id) {
  const [stores, cats, prod] = await Promise.all([api('/api/stores'), api('/api/categories'), id ? api('/api/products/' + id) : null]);
  const p = prod || {};
  modal(id ? '编辑商品' : '新建商品', `<div class="form-grid">
    <div class="form-row"><div class="field"><label>商品标题 *</label><input class="input" id="pm-title" value="${esc(p.title)}" required /></div>
      <div class="field"><label>SKU 编码 *</label><input class="input" id="pm-sku" value="${esc(p.sku)}" ${id ? 'readonly' : ''} required /></div></div>
    <div class="field"><label>卖点副标题</label><input class="input" id="pm-subtitle" value="${esc(p.subtitle)}" /></div>
    <div class="form-row"><div class="field"><label>售价（元）*</label><input class="input" id="pm-price" type="number" step="0.01" value="${p.price ?? 99}" required /></div>
      <div class="field"><label>库存 *</label><input class="input" id="pm-stock" type="number" value="${p.stock ?? 100}" required /></div></div>
    <div class="form-row"><div class="field"><label>所属店铺 *</label><select class="select" id="pm-store">${stores.items.map(s => `<option value="${s.id}" ${p.store_id === s.id ? 'selected' : ''}>${esc(s.name)}</option>`).join('')}</select></div>
      <div class="field"><label>商品分类</label><select class="select" id="pm-cat"><option value="">未分类</option>${cats.items.map(c => `<option value="${c.id}" ${p.category_id === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></div></div>
    <div class="form-row"><div class="field"><label>状态</label><select class="select" id="pm-status">${['active', 'draft', 'off'].map(s => `<option value="${s}" ${p.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
      <div class="field"><label>主图地址</label><input class="input" id="pm-cover" value="${esc(p.cover_url)}" placeholder="留空自动生成 AI 封面" /></div></div>
    <div class="field"><label>商品详情</label><textarea class="textarea" id="pm-desc">${esc(p.description)}</textarea></div>
  </div>`, `<button class="btn btn-subtle" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="saveProduct(${id || 0})">保存</button>`);
}
async function saveProduct(id) {
  const body = {
    title: $('#pm-title').value.trim(), sku: $('#pm-sku').value.trim(),
    subtitle: $('#pm-subtitle').value.trim(), price: Number($('#pm-price').value),
    stock: Number($('#pm-stock').value), store_id: Number($('#pm-store').value),
    category_id: $('#pm-cat').value ? Number($('#pm-cat').value) : null,
    status: $('#pm-status').value, cover_url: $('#pm-cover').value.trim(),
    description: $('#pm-desc').value.trim(),
  };
  try {
    await api(id ? '/api/products/' + id : '/api/products', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) });
    closeModal(); toast('商品保存成功'); renderProducts();
  } catch (e) { toast(e.message, 'error'); }
}
async function deleteProduct(id) {
  if (!confirm('确认删除该商品？此操作不可撤销。')) return;
  try { await api('/api/products/' + id, { method: 'DELETE' }); toast('商品已删除'); renderProducts(); }
  catch (e) { toast(e.message, 'error'); }
}

/* ---------- 订单管理 ---------- */
async function renderOrders() {
  const f = STATE.orderFilter;
  const qs = new URLSearchParams({ page_size: '100' });
  if (f.status) qs.set('status', f.status);
  if (f.channel) qs.set('channel', f.channel);
  try {
    const d = await api('/api/orders?' + qs);
    const next = { pending: ['paid', '付款'], paid: ['shipped', '发货'], shipped: ['completed', '完成'] };
    $('#content').innerHTML = `<div class="card">
      <div class="card-head"><div><h3 class="card-title">订单列表（共 ${d.total} 笔）</h3><span class="card-sub">状态机：待付款 → 已付款 → 已发货 → 已完成</span></div>
        ${can('order:write') ? '<button class="btn btn-subtle btn-sm" onclick="openOrderModal()">＋ 模拟下单</button>' : ''}</div>
      <div class="toolbar">
        <select class="select" onchange="STATE.orderFilter.status=this.value;renderOrders()"><option value="">全部状态</option>${['pending','paid','shipped','completed','cancelled'].map(s => `<option value="${s}" ${f.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select>
        <select class="select" onchange="STATE.orderFilter.channel=this.value;renderOrders()"><option value="">全部渠道</option>${['self','taobao','tmall','douyin','pdd'].map(c => `<option value="${c}" ${f.channel === c ? 'selected' : ''}>${c}</option>`).join('')}</select>
      </div>
      <div class="table-wrap"><table><thead><tr><th>订单号</th><th>商品明细</th><th>金额</th><th>渠道</th><th>收货人</th><th>状态</th><th>下单时间</th><th>操作</th></tr></thead><tbody>
      ${d.items.map(o => `<tr><td><strong>${esc(o.order_no)}</strong></td>
        <td>${o.items.map(i => `${esc(i.product_title)} ×${i.quantity}`).join('<br/>') || '—'}</td>
        <td><strong>${money(o.total)}</strong></td><td><span class="badge badge-gray">${esc(o.channel)}</span></td>
        <td>${esc(o.receiver_name)}</td><td>${badgeStatus(o.status)}</td>
        <td style="color:var(--muted);font-size:12px">${esc((o.created_at || '').slice(0, 16).replace('T', ' '))}</td>
        <td><div class="row-actions">${can('order:write') && next[o.status] ? `<button class="btn btn-primary btn-sm" onclick="advanceOrder(${o.id},'${next[o.status][0]}')">${next[o.status][1]}</button>` : ''}
        ${can('order:write') && ['pending','paid'].includes(o.status) ? `<button class="btn btn-danger btn-sm" onclick="advanceOrder(${o.id},'cancelled')">取消</button>` : ''}</div></td></tr>`).join('')}
      </tbody></table></div></div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
async function advanceOrder(id, status) {
  try { await api(`/api/orders/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }); toast('订单状态已更新'); renderOrders(); }
  catch (e) { toast(e.message, 'error'); }
}
async function openOrderModal() {
  const d = await api('/api/products?page_size=100');
  modal('模拟下单', `<div class="form-grid">
    <div class="field"><label>选择商品</label><select class="select" id="om-product">${d.items.map(p => `<option value="${p.id}">${esc(p.title)} — ${money(p.price)}（库存 ${p.stock}）</option>`).join('')}</select></div>
    <div class="form-row"><div class="field"><label>数量</label><input class="input" id="om-qty" type="number" value="1" min="1" /></div>
      <div class="field"><label>渠道</label><select class="select" id="om-channel">${['self','taobao','douyin'].map(c => `<option value="${c}">${c}</option>`).join('')}</select></div></div>
    <div class="field"><label>收货人</label><input class="input" id="om-name" value="测试买家" /></div>
  </div>`, `<button class="btn btn-subtle" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="saveOrder()">提交订单</button>`);
}
async function saveOrder() {
  try {
    await api('/api/orders', { method: 'POST', body: JSON.stringify({
      items: [{ product_id: Number($('#om-product').value), quantity: Number($('#om-qty').value) }],
      channel: $('#om-channel').value, receiver_name: $('#om-name').value,
    }) });
    closeModal(); toast('下单成功，库存已扣减'); renderOrders();
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------- 店铺与分类 ---------- */
async function renderStores() {
  try {
    const [s, c] = await Promise.all([api('/api/stores'), api('/api/categories')]);
    $('#content').innerHTML = `
      <div class="card-head"><h3 class="card-title">店铺管理</h3>${can('store:write') ? '<button class="btn btn-primary btn-sm" onclick="openStoreModal()">＋ 新建店铺</button>' : ''}</div>
      <div class="grid grid-3">${s.items.map(st => `<div class="card">
        <div style="display:flex;gap:14px;align-items:center;margin-bottom:10px"><img class="thumb" style="width:56px;height:56px" src="${esc(st.logo_url)}" alt=""/>
          <div><strong style="font-size:16px">${esc(st.name)}</strong><div style="color:var(--muted);font-size:12px">${esc(st.code)} · ${badgeStatus(st.status)}</div></div></div>
        <p style="color:var(--muted);font-size:13px;min-height:40px">${esc(st.description)}</p>
        <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid var(--border);padding-top:10px">
          <span style="font-size:12px;color:var(--muted)">商品 ${st.product_count} 件</span>
          ${can('store:write') ? `<div class="row-actions"><button class="btn btn-subtle btn-sm" onclick="openStoreModal(${st.id})">编辑</button><button class="btn btn-danger btn-sm" onclick="deleteStore(${st.id})">删除</button></div>` : ''}</div>
      </div>`).join('')}</div>
      <div class="card" style="margin-top:18px"><div class="card-head"><h3 class="card-title">商品分类</h3></div>
        <div class="toolbar">${c.items.map(cat => `<span class="badge badge-blue" style="padding:6px 12px;font-size:12px">${esc(cat.name)}</span>`).join('')}</div></div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
async function openStoreModal(id) {
  const st = id ? (await api('/api/stores')).items.find(x => x.id === id) : {};
  modal(id ? '编辑店铺' : '新建店铺', `<div class="form-grid">
    <div class="form-row"><div class="field"><label>店铺编码 *</label><input class="input" id="sm-code" value="${esc(st.code)}" ${id ? 'readonly' : ''} /></div>
      <div class="field"><label>店铺名称 *</label><input class="input" id="sm-name" value="${esc(st.name)}" /></div></div>
    <div class="field"><label>店铺简介</label><textarea class="textarea" id="sm-desc">${esc(st.description)}</textarea></div>
    <div class="field"><label>状态</label><select class="select" id="sm-status">${['active','frozen'].map(s => `<option value="${s}" ${st.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
  </div>`, `<button class="btn btn-subtle" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="saveStore(${id || 0})">保存</button>`);
}
async function saveStore(id) {
  try {
    const body = { code: $('#sm-code').value.trim(), name: $('#sm-name').value.trim(), description: $('#sm-desc').value.trim(), status: $('#sm-status').value };
    await api(id ? '/api/stores/' + id : '/api/stores', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) });
    closeModal(); toast('店铺保存成功'); renderStores();
  } catch (e) { toast(e.message, 'error'); }
}
async function deleteStore(id) {
  if (!confirm('确认删除该店铺？')) return;
  try { await api('/api/stores/' + id, { method: 'DELETE' }); toast('店铺已删除'); renderStores(); }
  catch (e) { toast(e.message, 'error'); }
}

/* ---------- AI 工作台 ---------- */
function setAITab(tab) { STATE.aiTab = tab; renderAI(); }
async function renderAI() {
  try {
    const [status, hist] = await Promise.all([api('/api/ai/status'), api('/api/ai/history?page_size=10')]);
    const tabs = [['copy','✦ 商品文案'],['image','▣ AI 生图'],['analyze','◎ 多模态分析'],['workflow','⚡ 一键上架工作流'],['history','◷ 调用记录']];
    let body = '';
    if (STATE.aiTab === 'copy') body = `
      <div class="grid grid-2"><div class="card"><h3 class="card-title">生成电商爆款文案</h3><p class="card-sub">支持 OpenAI 兼容大模型；未配置密钥时自动使用内置演示引擎</p>
        <div class="form-grid" style="margin-top:14px">
          <div class="field"><label>商品关键词 *</label><input class="input" id="ai-kw" value="便携智能咖啡机" /></div>
          <div class="form-row"><div class="field"><label>文案风格</label><select class="select" id="ai-style">${['专业','活泼','高端','促销'].map(s => `<option>${s}</option>`).join('')}</select></div>
            <div class="field"><label>目标人群</label><input class="input" id="ai-aud" value="都市年轻消费者" /></div></div>
          <div class="field"><label>商品类目</label><input class="input" id="ai-cat" value="智能家居" /></div>
          <button class="btn btn-primary" onclick="runCopy()">生成文案</button>
        </div></div><div class="card"><div class="card-head"><h3 class="card-title">生成结果</h3><span id="ai-copy-provider" class="card-sub"></span></div><div id="ai-copy-out" class="output-box">点击左侧按钮生成标题、卖点、详情与 SEO 标签</div></div></div>`;
    else if (STATE.aiTab === 'image') body = `
      <div class="grid grid-2"><div class="card"><h3 class="card-title">AI 商品主图生成</h3><p class="card-sub">配置 IMAGE_API_KEY 后调用真实生图模型，否则输出可即刻使用的矢量主图</p>
        <div class="form-grid" style="margin-top:14px"><div class="field"><label>画面提示词 *</label><textarea class="textarea" id="ai-prompt">极简科技风智能咖啡机，柔和棚拍光线，商业电商主图</textarea></div>
          <div class="field"><label>视觉风格</label><select class="select" id="ai-istyle">${['商业摄影','极简棚拍','国潮风','生活场景','3D 渲染'].map(s => `<option>${s}</option>`).join('')}</select></div>
          <button class="btn btn-primary" onclick="runImage()">生成主图</button></div></div>
        <div class="card"><div class="card-head"><h3 class="card-title">预览</h3></div><div id="ai-image-out" class="output-box" style="text-align:center">等待生成…</div></div></div>`;
    else if (STATE.aiTab === 'analyze') body = `
      <div class="grid grid-2"><div class="card"><h3 class="card-title">多模态图像理解</h3><p class="card-sub">上传图片描述或主图地址，输出类目、属性标签与建议定价区间</p>
        <div class="form-grid" style="margin-top:14px"><div class="field"><label>商品图描述 *</label><textarea class="textarea" id="ai-desc">一款带主动降噪功能的头戴式蓝牙耳机，金属质感，适合通勤</textarea></div>
          <button class="btn btn-primary" onclick="runAnalyze()">分析并给出上架建议</button></div></div>
        <div class="card"><div class="card-head"><h3 class="card-title">分析结果</h3></div><div id="ai-analyze-out" class="output-box">等待分析…</div></div></div>`;
    else if (STATE.aiTab === 'workflow') body = `
      <div class="grid grid-2"><div class="card"><h3 class="card-title">AI 自动化上架流水线</h3><p class="card-sub">一次触发：文案生成 → 主图生成 → 图像分析定价 → 自动建品 → 渠道分发</p>
        <div class="form-grid" style="margin-top:14px"><div class="field"><label>新品关键词 *</label><input class="input" id="wf-kw" value="智能香薰加湿器" /></div>
          <div class="form-row"><div class="field"><label>定价（留空按 AI 建议）</label><input class="input" id="wf-price" type="number" placeholder="自动" /></div>
            <div class="field"><label>初始库存</label><input class="input" id="wf-stock" type="number" value="120" /></div></div>
          <label style="display:flex;align-items:center;gap:8px;font-size:13px"><input type="checkbox" id="wf-sync" />同步推送至淘宝沙箱渠道</label>
          <button class="btn btn-primary" onclick="runWorkflow()">⚡ 执行一键上架</button></div></div>
        <div class="card"><div class="card-head"><h3 class="card-title">执行结果</h3></div><div id="wf-out" class="output-box">点击左侧执行完整自动化流程</div></div></div>`;
    else body = `<div class="card"><div class="card-head"><h3 class="card-title">AI 调用审计（最近 10 条）</h3></div>
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>类型</th><th>提供方</th><th>耗时</th><th>输入</th><th>时间</th></tr></thead><tbody>
      ${hist.items.map(t => `<tr><td>#${t.id}</td><td><span class="badge badge-purple">${esc(t.task_type)}</span></td><td>${esc(t.provider)}</td><td>${t.duration_ms} ms</td>
        <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(JSON.stringify(t.input).slice(0, 90))}</td><td style="color:var(--muted)">${esc((t.created_at || '').slice(0, 16).replace('T',' '))}</td></tr>`).join('')}
      </tbody></table></div></div>`;

    $('#content').innerHTML = `<div class="card" style="margin-bottom:16px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
      <div><strong>AI 服务状态：</strong><span class="badge ${status.llm_enabled ? 'badge-green' : 'badge-blue'}">${status.llm_enabled ? '实时模型 ' + esc(status.llm_model) : '演示模式（内置引擎）'}</span>
      <span style="margin-left:10px;color:var(--muted);font-size:12px">${status.capabilities.join(' · ')}</span></div>
      <span class="card-sub">配置 .env 中的 LLM_API_KEY / IMAGE_API_KEY 即可无缝切换真实模型</span></div>
      <div class="tabs">${tabs.map(([id, label]) => `<button class="tab ${STATE.aiTab === id ? 'active' : ''}" onclick="setAITab('${id}')">${label}</button>`).join('')}</div>${body}`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
async function runCopy() {
  const out = $('#ai-copy-out'); out.innerHTML = '生成中…';
  try {
    const d = await api('/api/ai/copywriting', { method: 'POST', body: JSON.stringify({
      keywords: $('#ai-kw').value, style: $('#ai-style').value, audience: $('#ai-aud').value, category: $('#ai-cat').value,
    }) });
    $('#ai-copy-provider').textContent = `提供方：${d.provider}`;
    out.innerHTML = `<h4>${esc(d.title)} <button class="btn btn-subtle btn-sm" onclick="copyText('${esc(d.title)}')">复制</button></h4>
      <p style="color:var(--primary)">${esc(d.subtitle)}</p><p>${esc(d.description)}</p>
      <strong>核心卖点</strong><ul>${d.selling_points.map(p => `<li>${esc(p)}</li>`).join('')}</ul>
      <div style="margin-top:10px">${d.hashtags.map(t => `<span class="badge badge-purple" style="margin-right:6px">${esc(t)}</span>`).join('')}</div>`;
    toast('文案已生成');
  } catch (e) { out.textContent = e.message; toast(e.message, 'error'); }
}
async function runImage() {
  const out = $('#ai-image-out'); out.innerHTML = '生成中…';
  try {
    const d = await api('/api/ai/image', { method: 'POST', body: JSON.stringify({ prompt: $('#ai-prompt').value, style: $('#ai-istyle').value }) });
    out.innerHTML = `<img class="preview-img" src="${esc(d.image_url)}" alt="AI 主图"/><p class="card-sub" style="margin-top:10px">提供方：${d.provider} · 种子：${esc(d.seed)}</p>`;
    toast('AI 主图已生成');
  } catch (e) { out.textContent = e.message; }
}
async function runAnalyze() {
  const out = $('#ai-analyze-out'); out.innerHTML = '分析中…';
  try {
    const d = await api('/api/ai/analyze', { method: 'POST', body: JSON.stringify({ description: $('#ai-desc').value }) });
    out.innerHTML = `<h4>${esc(d.summary)}</h4><p>识别类目：<span class="badge badge-blue">${esc(d.category)}</span> · 置信度 ${d.confidence} · 建议价 ${esc(d.suggested_price_range)}</p>
      <p>${d.tags.map(t => `<span class="badge badge-purple" style="margin-right:6px">${esc(t)}</span>`).join('')}</p>
      <pre style="background:#fff;padding:10px;border-radius:8px;border:1px solid var(--border)">${esc(JSON.stringify(d.attributes, null, 2))}</pre>`;
    toast('图像分析完成');
  } catch (e) { out.textContent = e.message; }
}
async function runWorkflow() {
  const out = $('#wf-out'); out.innerHTML = '<div class="empty">工作流执行中，请稍候…</div>';
  try {
    const d = await api('/api/ai/workflow', { method: 'POST', body: JSON.stringify({
      keywords: $('#wf-kw').value, price: $('#wf-price').value ? Number($('#wf-price').value) : null,
      stock: Number($('#wf-stock').value), auto_sync: $('#wf-sync').checked, channel: 'taobao',
    }) });
    out.innerHTML = `<div class="step-list">${d.steps.map(s => `<div class="step-item"><span class="step-no">${s.step}</span><div><strong>${esc(s.name)}</strong>
      <div class="card-sub">${esc(s.provider)} · ${esc(s.result)}</div></div><span class="badge badge-green">${esc(s.status)}</span></div>`).join('')}</div>
      <div class="output-box" style="margin-top:12px"><strong>已创建商品：</strong>${esc(d.product.title)}（${esc(d.product.sku)}） · ${money(d.product.price)}<br/>
      <img class="preview-img" style="margin-top:10px;max-width:260px" src="${esc(d.product.cover_url)}" alt=""/></div>
      <p class="card-sub" style="margin-top:8px">总耗时 ${d.duration_ms} ms · 可前往「商品管理」查看</p>`;
    toast('AI 一键上架完成');
  } catch (e) { out.textContent = e.message; toast(e.message, 'error'); }
}

/* ---------- 多渠道对接 ---------- */
async function renderChannels() {
  try {
    const [acc, logs] = await Promise.all([api('/api/channels/accounts'), api('/api/channels/logs')]);
    $('#content').innerHTML = `
      <div class="grid grid-3" style="margin-bottom:16px">${acc.items.map(a => `<div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center"><strong>${esc(a.name)}</strong>${badgeStatus(a.status)}</div>
        <div class="card-sub" style="margin:6px 0">${esc(a.platform.toUpperCase())} · AppKey: ${esc(a.app_key || '未配置')}</div>
        <div class="card-sub">最近同步：${esc((a.last_sync_at || '尚未同步').slice(0, 16).replace('T', ' '))}</div>
      </div>`).join('')}</div>
      <div class="card" style="margin-bottom:16px"><div class="card-head"><h3 class="card-title">手动触发同步</h3><span class="card-sub">未配置开放平台凭据时自动进入沙箱模式，完整演示数据拉取/推送</span></div>
        <div class="toolbar">
          <select class="select" id="ch-platform">${['taobao','tmall','douyin','pdd'].map(p => `<option value="${p}">${p}</option>`).join('')}</select>
          <select class="select" id="ch-direction"><option value="pull">拉取商品与订单</option><option value="push">推送商品与价格</option></select>
          ${can('channel:write') ? `<button class="btn btn-primary btn-sm" onclick="runSync(false)">立即同步</button><button class="btn btn-subtle btn-sm" onclick="runSync(true)">提交异步任务</button>` : ''}
        </div><div id="ch-result"></div></div>
      <div class="card"><div class="card-head"><h3 class="card-title">同步日志</h3></div>
        <div class="table-wrap"><table><thead><tr><th>平台</th><th>方向</th><th>状态</th><th>条数</th><th>说明</th><th>开始时间</th></tr></thead><tbody>
        ${logs.items.map(l => `<tr><td><span class="badge badge-blue">${esc(l.platform)}</span></td><td>${l.direction === 'pull' ? '拉取' : '推送'}</td><td>${badgeStatus(l.status)}</td><td>${l.items_count}</td><td>${esc(l.message)}</td><td style="color:var(--muted)">${esc((l.started_at || '').slice(0, 16).replace('T',' '))}</td></tr>`).join('')}
        </tbody></table></div></div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
async function runSync(asyncMode) {
  const body = { platform: $('#ch-platform').value, direction: $('#ch-direction').value, async_mode: asyncMode };
  try {
    const d = await api(asyncMode ? '/api/jobs/channel-sync' : '/api/channels/sync', { method: 'POST', body: JSON.stringify(body) });
    $('#ch-result').innerHTML = `<div class="output-box" style="margin-top:8px">${asyncMode ? `已提交异步任务 #${d.id}，可在「异步任务中心」查看进度` : '✅ ' + esc(d.result.message)}</div>`;
    toast('同步已提交'); renderChannels();
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------- 异步任务 ---------- */
async function renderJobs() {
  try {
    const d = await api('/api/jobs?page_size=60');
    $('#content').innerHTML = `<div class="card"><div class="card-head"><div><h3 class="card-title">后台任务队列</h3><span class="card-sub">支持渠道同步、AI 工作流等异步作业，状态持久化至数据库</span></div>
      <button class="btn btn-subtle btn-sm" onclick="renderJobs()">刷新</button></div>
      <div class="table-wrap"><table><thead><tr><th>ID</th><th>任务类型</th><th>状态</th><th>进度</th><th>载荷</th><th>结果 / 错误</th><th>创建时间</th></tr></thead><tbody>
      ${d.items.map(j => `<tr><td>#${j.id}</td><td><span class="badge badge-blue">${esc(j.job_type)}</span></td><td>${badgeStatus(j.status)}</td>
        <td><div class="bar-track" style="min-width:80px"><div class="bar-fill" style="width:${j.progress}%"></div></div><small>${j.progress}%</small></td>
        <td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(JSON.stringify(j.payload))}</td>
        <td style="max-width:260px;color:var(--muted)">${esc(j.error || JSON.stringify(j.result).slice(0, 100))}</td>
        <td style="color:var(--muted)">${esc((j.created_at || '').slice(0, 16).replace('T',' '))}</td></tr>`).join('')}
      </tbody></table></div></div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}

/* ---------- 用户与权限 ---------- */
const PERM_LABELS = {
  'admin:all': '全部权限', 'dashboard:view': '查看数据看板', 'product:read': '查看商品', 'product:write': '编辑商品',
  'store:read': '查看店铺', 'store:write': '编辑店铺', 'order:read': '查看订单', 'order:write': '处理订单',
  'user:read': '查看用户', 'user:write': '编辑用户', 'role:read': '查看角色', 'role:write': '编辑角色',
  'ai:use': '使用 AI 能力', 'channel:read': '查看渠道', 'channel:write': '同步渠道', 'task:read': '查看任务', 'task:write': '提交任务',
};
function setUserTab(t) { STATE.userTab = t; renderUsers(); }
async function renderUsers() {
  try {
    const [u, r, perms] = await Promise.all([api('/api/users?page_size=100'), api('/api/roles'), api('/api/permissions')]);
    const body = STATE.userTab === 'users' ? `
      <div class="card"><div class="card-head"><h3 class="card-title">用户列表（${u.total}）</h3>${can('user:write') ? '<button class="btn btn-primary btn-sm" onclick="openUserModal()">＋ 新建用户</button>' : ''}</div>
        <div class="table-wrap"><table><thead><tr><th>账号</th><th>昵称</th><th>角色</th><th>邮箱</th><th>状态</th><th>最后登录</th><th>操作</th></tr></thead><tbody>
        ${u.items.map(x => `<tr><td><strong>${esc(x.username)}</strong></td><td>${esc(x.nickname)}</td><td><span class="badge badge-purple">${esc(x.role_name)}</span></td>
          <td>${esc(x.email || '—')}</td><td>${badgeStatus(x.status)}</td><td style="color:var(--muted)">${esc((x.last_login_at || '—').slice(0, 16).replace('T',' '))}</td>
          <td>${can('user:write') ? `<div class="row-actions"><button class="btn btn-subtle btn-sm" onclick="openUserModal(${x.id})">编辑</button><button class="btn btn-danger btn-sm" onclick="deleteUser(${x.id})">删除</button></div>` : '—'}</td></tr>`).join('')}
        </tbody></table></div></div>` : `
      <div class="card"><div class="card-head"><h3 class="card-title">RBAC 角色与权限</h3>${can('role:write') ? '<button class="btn btn-primary btn-sm" onclick="openRoleModal()">＋ 新建角色</button>' : ''}</div>
        <div class="table-wrap"><table><thead><tr><th>角色</th><th>编码</th><th>说明</th><th>权限点</th><th>操作</th></tr></thead><tbody>
        ${r.items.map(x => `<tr><td><strong>${esc(x.name)}</strong></td><td>${esc(x.code)}</td><td>${esc(x.description)}</td>
          <td>${x.permissions.slice(0, 6).map(p => `<span class="badge badge-gray" style="margin:2px">${esc(PERM_LABELS[p] || p)}</span>`).join('')}${x.permissions.length > 6 ? ` <span class="card-sub">+${x.permissions.length - 6}</span>` : ''}</td>
          <td>${can('role:write') && x.code !== 'admin' ? `<button class="btn btn-subtle btn-sm" onclick="openRoleModal(${x.id})">配置</button>` : '—'}</td></tr>`).join('')}
        </tbody></table></div></div>`;
    $('#content').innerHTML = `<div class="tabs"><button class="tab ${STATE.userTab === 'users' ? 'active' : ''}" onclick="setUserTab('users')">用户管理</button>
      <button class="tab ${STATE.userTab === 'roles' ? 'active' : ''}" onclick="setUserTab('roles')">角色权限矩阵</button></div>${body}`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
async function openUserModal(id) {
  const [u, r, s] = await Promise.all([api('/api/users?page_size=100'), api('/api/roles'), api('/api/stores')]);
  const x = u.items.find(i => i.id === id) || {};
  modal(id ? '编辑用户' : '新建用户', `<div class="form-grid">
    <div class="form-row"><div class="field"><label>账号 *</label><input class="input" id="um-username" value="${esc(x.username)}" ${id ? 'readonly' : ''} /></div>
      <div class="field"><label>密码 ${id ? '（留空不修改）' : '*'}</label><input class="input" id="um-password" type="password" /></div></div>
    <div class="form-row"><div class="field"><label>昵称</label><input class="input" id="um-nick" value="${esc(x.nickname)}" /></div>
      <div class="field"><label>邮箱</label><input class="input" id="um-email" value="${esc(x.email)}" /></div></div>
    <div class="form-row"><div class="field"><label>角色</label><select class="select" id="um-role">${r.items.map(rr => `<option value="${rr.id}" ${x.role_id === rr.id ? 'selected' : ''}>${esc(rr.name)}</option>`).join('')}</select></div>
      <div class="field"><label>状态</label><select class="select" id="um-status">${['active','disabled'].map(st => `<option value="${st}" ${x.status === st ? 'selected' : ''}>${st}</option>`).join('')}</select></div></div>
  </div>`, `<button class="btn btn-subtle" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="saveUser(${id || 0})">保存</button>`);
}
async function saveUser(id) {
  const body = { username: $('#um-username').value.trim(), nickname: $('#um-nick').value.trim(), email: $('#um-email').value.trim(),
    role_id: Number($('#um-role').value), status: $('#um-status').value };
  const pw = $('#um-password').value;
  if (pw) body.password = pw;
  try {
    await api(id ? '/api/users/' + id : '/api/users', { method: id ? 'PUT' : 'POST', body: JSON.stringify(body) });
    closeModal(); toast('用户保存成功'); renderUsers();
  } catch (e) { toast(e.message, 'error'); }
}
async function deleteUser(id) {
  if (!confirm('确认删除该用户？')) return;
  try { await api('/api/users/' + id, { method: 'DELETE' }); toast('用户已删除'); renderUsers(); }
  catch (e) { toast(e.message, 'error'); }
}
async function openRoleModal(id) {
  const [r, perms] = await Promise.all([api('/api/roles'), api('/api/permissions')]);
  const x = r.items.find(i => i.id === id) || {};
  modal('配置角色权限', `<div class="form-grid">
    <div class="field"><label>角色名称</label><input class="input" id="rm-name" value="${esc(x.name)}" /></div>
    <div class="field"><label>权限点</label><div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;max-height:260px;overflow-y:auto;padding:8px;border:1px solid var(--border);border-radius:9px">
      ${perms.items.map(p => `<label style="display:flex;gap:6px;align-items:center;font-size:12px"><input type="checkbox" class="rm-perm" value="${p}" ${(x.permissions || []).includes(p) ? 'checked' : ''}/>${esc(PERM_LABELS[p] || p)}</label>`).join('')}
    </div></div></div>`, `<button class="btn btn-subtle" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="saveRole(${id})">保存</button>`);
}
async function saveRole(id) {
  const body = { name: $('#rm-name').value.trim(), permissions: [...document.querySelectorAll('.rm-perm:checked')].map(e => e.value) };
  try { await api('/api/roles/' + id, { method: 'PUT', body: JSON.stringify(body) }); closeModal(); toast('权限已更新'); }
  catch (e) { toast(e.message, 'error'); }
}

/* ---------- 商城前台 ---------- */
async function renderStorefront() {
  const qs = new URLSearchParams({ page_size: '100', status: 'active' });
  if (STATE.sfFilter.keyword) qs.set('keyword', STATE.sfFilter.keyword);
  if (STATE.sfFilter.category_id) qs.set('category_id', STATE.sfFilter.category_id);
  try {
    const [d, cats] = await Promise.all([api('/api/products?' + qs), api('/api/categories')]);
    const cartCount = Object.values(STATE.cart).reduce((a, b) => a + b, 0);
    $('#content').innerHTML = `<div class="storefront">
      <div class="hero"><div><div style="font-size:12px;letter-spacing:2px;opacity:.8">AI POWERED MARKETPLACE</div>
        <h1>智选 AI 商城</h1><p>AI 选品 · 智能定价 · 全渠道现货速发</p></div>
        <div style="text-align:right"><div style="font-size:36px;font-weight:800">${d.total}</div><div style="opacity:.85">件精选好物</div></div></div>
      <div class="toolbar">
        <input class="input" id="sf-keyword" placeholder="搜索商品名称…" value="${esc(STATE.sfFilter.keyword)}" onkeydown="if(event.key==='Enter'){STATE.sfFilter.keyword=this.value.trim();renderStorefront()}" />
        <select class="select" onchange="STATE.sfFilter.category_id=this.value;renderStorefront()"><option value="">全部分类</option>${cats.items.map(c => `<option value="${c.id}" ${STATE.sfFilter.category_id == c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
        <button class="btn btn-subtle" onclick="STATE.sfFilter={keyword:'',category_id:''};renderStorefront()">重置</button>
      </div>
      <div class="product-grid">${d.items.map(p => `<div class="store-card"><img src="${esc(p.cover_url)}" alt=""/>
        <div class="store-card-body"><div>${p.ai_generated ? '<span class="badge badge-purple">AI 精选</span>' : ''}<span class="badge badge-gray">${esc(p.channel)}</span></div>
          <strong>${esc(p.title)}</strong><span class="card-sub">${esc(p.subtitle)}</span>
          <div class="store-price">${money(p.price)}<small>${money(p.original_price)}</small></div>
          <div class="card-sub">已售 ${p.sales} · 库存 ${p.stock}</div>
          <button class="btn btn-primary btn-sm" style="margin-top:auto" onclick="addToCart(${p.id})">加入购物车</button></div></div>`).join('')}</div>
      <div class="cart-bar"><div>🛒 购物车：<strong>${cartCount}</strong> 件商品</div><div class="row-actions">
        <button class="btn btn-ghost btn-sm" style="color:#cbd5e1" onclick="STATE.cart={};renderStorefront()">清空</button>
        <button class="btn btn-primary btn-sm" onclick="checkout()">去结算（创建订单）</button></div></div>
    </div>`;
  } catch (e) { $('#content').innerHTML = `<div class="card">${esc(e.message)}</div>`; }
}
function addToCart(id) { STATE.cart[id] = (STATE.cart[id] || 0) + 1; toast('已加入购物车'); renderStorefront(); }
async function checkout() {
  const items = Object.entries(STATE.cart).map(([product_id, quantity]) => ({ product_id: Number(product_id), quantity }));
  if (!items.length) return toast('购物车为空', 'error');
  try {
    const o = await api('/api/orders', { method: 'POST', body: JSON.stringify({ items, channel: 'self', receiver_name: STATE.user.nickname || '商城买家' }) });
    STATE.cart = {};
    toast(`下单成功：${o.order_no}，实付 ${money(o.total)}`);
    renderStorefront();
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------- 事件绑定与启动 ---------- */
$('#login-form').addEventListener('submit', (e) => { e.preventDefault(); doLogin($('#login-username').value.trim(), $('#login-password').value); });
document.querySelectorAll('.demo-chip').forEach(btn => btn.addEventListener('click', () => {
  $('#login-username').value = btn.dataset.u; $('#login-password').value = btn.dataset.p; $('#login-error').textContent = '';
}));
$('#btn-logout').addEventListener('click', () => logout());
$('#btn-storefront').addEventListener('click', showStorefront);
$('#btn-back-admin').addEventListener('click', () => navigate(STATE.page));

(async function init() {
  if (STATE.token) {
    try {
      STATE.user = await api('/api/auth/me');
      $('#login-view').classList.add('hidden');
      $('#app-view').classList.remove('hidden');
      $('#user-avatar').textContent = (STATE.user.nickname || STATE.user.username).slice(0, 1);
      $('#user-name').textContent = STATE.user.nickname || STATE.user.username;
      $('#user-role').textContent = STATE.user.role_name || '';
      STATE.health = await api('/api/health');
      $('#status-chip').textContent = `AI ${STATE.health.ai_mode === 'live' ? '实时模型' : '演示模式'} · 缓存 ${STATE.health.cache_backend}`;
      renderNav(); navigate('dashboard');
    } catch { logout(); }
  }
})();
