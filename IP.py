from flask import Flask, request, redirect, url_for, render_template_string, session, Response
import sqlite3
import ipaddress
import os
import csv
import io
import zipfile
from urllib.parse import quote

app = Flask(__name__)
app.secret_key = 'super_secret_campus_ip_key_2024'
LOGIN_PASSWORD = "admin123"
DATABASE = 'ip_manager.db'


def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS subnets
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  vlan_id TEXT,
                  cidr TEXT UNIQUE NOT NULL,
                  description TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS ip_records
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  ip TEXT UNIQUE NOT NULL,
                  sub_id INTEGER,
                  owner TEXT,
                  remark TEXT,
                  FOREIGN KEY(sub_id) REFERENCES subnets(id) ON DELETE SET NULL)''')
    conn.commit()
    conn.close()


LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>登录 - 企业IP管理系统</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
        .login-card { background: white; padding: 40px; border-radius: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); width: 300px; text-align: center; }
        h2 { color: #333; margin-bottom: 20px; }
        input[type="password"] { width: 100%; padding: 10px; margin-bottom: 20px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; }
        button { width: 100%; padding: 10px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
        button:hover { background: #0056b3; }
        .error { color: #dc3545; margin-bottom: 15px; font-size: 14px; }
    </style>
</head>
<body>
    <div class="login-card">
        <h2>🔒 系统登录</h2>
        {% if error %}<div class="error">{{ error }}</div>{% endif %}
        <form method="POST" action="/login">
            <input type="password" name="password" placeholder="请输入管理密码" required autofocus>
            <button type="submit">进入系统</button>
        </form>
    </div>
</body>
</html>
"""

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>企业简易IP管理系统</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; padding: 20px; }
        .container { max-width: 1100px; margin: auto; }
        .card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }
        h2, h3 { color: #333; margin-top: 0; }
        .flex-row { display: flex; gap: 20px; }
        .col { flex: 1; }
        .header-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;}
        .form-group { display: flex; gap: 10px; margin-bottom: 15px; }
        input[type="text"], select { padding: 8px; border: 1px solid #ccc; border-radius: 4px; flex: 1; }
        button { padding: 8px 15px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; text-decoration: none; display: inline-block; white-space: nowrap;}
        button:hover { background: #0056b3; }
        button:disabled { background: #ccc; cursor: not-allowed; }

        .btn-danger { background: #dc3545; }
        .btn-danger:hover { background: #c82333; }
        .btn-small { padding: 4px 8px; font-size: 12px; margin-right: 4px; }
        .btn-success { background: #28a745; }
        .btn-success:hover { background: #218838; }
        .btn-info { background: #17a2b8; }
        .btn-info:hover { background: #138496; }
        .btn-warning { background: #ffc107; color: #000; } 
        .btn-warning:hover { background: #e0a800; }
        .btn-logout { background: #6c757d; }

        table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px;}
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #f8f9fa; }
        .alert { padding: 10px; margin-bottom: 15px; border-radius: 4px; }
        .alert-danger { background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        .alert-success { background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .progress-bar { background: #e9ecef; border-radius: 4px; height: 20px; overflow: hidden; margin-top: 5px; display: flex;}
        .progress-fill { background: #28a745; height: 100%; transition: width 0.3s; }
        .text-muted { color: #6c757d; font-size: 12px; }
        .active-row { background-color: #e2f0d9 !important; }

        dialog { border: none; border-radius: 8px; box-shadow: 0 4px 20px rgba(0,0,0,0.2); padding: 20px; width: 350px; margin: auto; }
        dialog::backdrop { background: rgba(0,0,0,0.4); }
    </style>
</head>
<body>
<div class="container">
    <div class="header-bar">
        <h2>🌐 企业简易IP台账管理</h2>
        <a href="/logout"><button class="btn-logout">退出登录</button></a>
    </div>

    {% if message %}
        <div class="alert alert-{{ msg_type }}">{{ message }}</div>
    {% endif %}

    <div class="flex-row">
        <div class="col card">
            <h3>📌 网段 / VLAN 列表</h3>
            <form method="POST" action="/add_subnet" class="form-group" style="flex-wrap: wrap;">
                <input type="text" name="vlan_id" placeholder="VLAN ID" style="flex: 0.5;">
                <input type="text" name="cidr" placeholder="网段 (如 192.168.1.0/24)" required>
                <input type="text" name="description" placeholder="用途备注" style="flex: 1.5;">
                <button type="submit">添加网段</button>
            </form>

            <table>
                <tr>
                    <th>VLAN</th>
                    <th>网段地址</th>
                    <th>使用情况</th>
                    <th>操作</th>
                </tr>
                {% for sub in subnets %}
                <tr class="{{ 'active-row' if current_sub_id == sub[0] else '' }}">
                    <td>{{ sub[1] or '-' }}</td>
                    <td>
                        <strong>{{ sub[2] }}</strong><br>
                        <span class="text-muted">{{ sub[3] }}</span>
                    </td>
                    <td>
                        <div class="text-muted">{{ sub[4] }} / {{ sub[5] }} (剩 {{ sub[6] }})</div>
                        <div class="progress-bar">
                            <div class="progress-fill" style="width: {{ (sub[4] / sub[5] * 100) if sub[5] > 0 else 0 }}%; background: {{ '#dc3545' if sub[6] < 10 else '#28a745' }};"></div>
                        </div>
                    </td>
                    <td>
                        <button type="button" class="btn-small btn-warning edit-subnet-btn" data-id="{{ sub[0] }}" data-desc="{{ sub[3] or '' }}">改备注</button>
                        <a href="/?sub_id={{ sub[0] }}"><button type="button" class="btn-small btn-success">查看</button></a>
                        <a href="/export?sub_id={{ sub[0] }}"><button type="button" class="btn-small btn-info">导出</button></a>
                        <form method="POST" action="/delete_subnet/{{ sub[0] }}" style="margin:0; display:inline;">
                            <button type="submit" class="btn-danger btn-small" onclick="return confirm('删除网段会连带删除其下所有IP记录，确定？')">删</button>
                        </form>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="4" style="text-align:center;">请先添加网段</td></tr>
                {% endfor %}
            </table>
        </div>
    </div>

    <div class="card">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: -5px; margin-bottom: 20px;">
            <h3 id="list-title" style="margin: 0;">
                💻 {% if current_sub %} 当前显示：{{ current_sub[2] }} {% if current_sub[1] %}(VLAN {{ current_sub[1] }}){% endif %} 的 IP 列表 {% else %} 所有登记的 IP 列表 {% endif %}
            </h3>
            <div style="display: flex; gap: 8px; align-items: center;">
                <a href="/export{% if current_sub_id %}?sub_id={{ current_sub_id }}{% endif %}" id="btn-export" style="text-decoration: none;">
                    <button type="button" class="btn-success">⬇ 导出当前列表 (CSV)</button>
                </a>
                <a href="/export_zip" style="text-decoration: none;">
                    <button type="button" class="btn-info">📦 按网段批量导出 (ZIP)</button>
                </a>
                <a href="/" style="text-decoration: none; display: inline;" id="btn-back-all">
                    <button type="button" style="background: #6c757d;">返回全部列表</button>
                </a>
            </div>
        </div>

        <!-- 登记表单 + 批量导入入口 -->
        <form method="POST" action="/add_ip" class="form-group" style="flex-wrap: wrap;">
            <select name="sub_id" id="subnet-select" onchange="filterBySubnet(this.value, 1)" style="min-width: 200px;">
                <option value="">-- 查看所有网段的 IP --</option>
                {% for sub in subnets %}
                <option value="{{ sub[0] }}" {% if current_sub_id == sub[0] %}selected{% endif %}>
                    {{ sub[2] }} ({{ sub[3] }})
                </option>
                {% endfor %}
            </select>
            <input type="text" name="ip" placeholder="IP地址 (必填)" required style="min-width: 150px;">
            <input type="text" name="owner" placeholder="使用人/设备">
            <input type="text" name="remark" placeholder="备注">
            <button type="submit">登记</button>
            <!-- 批量导入按钮 -->
            <button type="button" onclick="document.getElementById('importDialog').showModal()" class="btn-info">📥 批量导入</button>
        </form>

        <table id="ip-table">
            <thead>
                <tr>
                    <th>IP 地址</th>
                    <th>所属网段</th>
                    <th>使用人/设备</th>
                    <th>备注</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody id="ip-table-body">
                {% for row in records %}
                <tr>
                    <td><strong>{{ row[1] }}</strong></td>
                    <td>{{ row[5] or '未分类' }}</td>
                    <td>{{ row[3] }}</td>
                    <td>{{ row[4] }}</td>
                    <td>
                        <button type="button" class="btn-small btn-warning edit-ip-btn" data-id="{{ row[0] }}" data-owner="{{ row[3] or '' }}" data-remark="{{ row[4] or '' }}">编辑</button>
                        <form method="POST" action="/delete_ip/{{ row[0] }}" style="margin:0; display:inline;">
                            <button type="submit" class="btn-danger btn-small" onclick="return confirm('确定释放该 IP 吗？')">释放</button>
                        </form>
                    </td>
                </tr>
                {% else %}
                <tr id="empty-row"><td colspan="5" style="text-align:center;">暂无记录</td></tr>
                {% endfor %}
            </tbody>
        </table>

        <!-- 分页容器 -->
        <div id="pagination-container" style="margin-top: 15px; text-align: center; display: flex; justify-content: center; align-items: center; gap: 10px;">
            <!-- 页面加载后由 JS 填充 -->
        </div>
    </div>
</div>

<!-- 修改网段备注弹窗 -->
<dialog id="subnetDialog">
    <form method="POST" id="subnetForm">
        <h3 style="margin-top:0;">修改网段备注</h3>
        <p><input type="text" name="description" id="subnetDescInput" style="width:100%; box-sizing:border-box; padding:8px;" required></p>
        <div style="text-align:right; margin-top: 15px;">
            <button type="button" onclick="document.getElementById('subnetDialog').close()" style="background:#6c757d;">取消</button>
            <button type="submit">保存</button>
        </div>
    </form>
</dialog>

<!-- 修改 IP 信息弹窗 -->
<dialog id="ipDialog">
    <form method="POST" id="ipForm">
        <h3 style="margin-top:0;">修改 IP 登记信息</h3>
        <p><input type="text" name="owner" id="ipOwnerInput" placeholder="使用人/设备" style="width:100%; box-sizing:border-box; padding:8px;"></p>
        <p><input type="text" name="remark" id="ipRemarkInput" placeholder="备注" style="width:100%; box-sizing:border-box; padding:8px;"></p>
        <div style="text-align:right; margin-top: 15px;">
            <button type="button" onclick="document.getElementById('ipDialog').close()" style="background:#6c757d;">取消</button>
            <button type="submit">保存</button>
        </div>
    </form>
</dialog>

<!-- ✅ 批量导入弹窗 -->
<dialog id="importDialog">
    <form method="POST" action="/import_ips" enctype="multipart/form-data">
        <h3 style="margin-top:0;">📥 批量导入 IP</h3>
        <p>
            <label>选择目标网段：</label>
            <select name="sub_id" required style="width:100%; padding:8px; margin-top:5px;">
                <option value="">-- 请选择网段 --</option>
                {% for sub in subnets %}
                <option value="{{ sub[0] }}">{{ sub[2] }} (VLAN {{ sub[1] }})</option>
                {% endfor %}
            </select>
        </p>
        <p>
            <label>上传 CSV 文件：</label>
            <input type="file" name="file" accept=".csv,.txt" required style="margin-top:5px;">
            <br>
            <small class="text-muted" style="display:block; margin-top:5px; line-height: 1.5;">
                格式要求：第一列为 IP，第二列为使用人，第三列为备注。<br>
                <a href="/download_template" style="color:#007bff; font-weight:bold;">⬇ 点击下载导入模板</a>
            </small>
        </p>
        <div style="text-align:right; margin-top: 15px;">
            <button type="button" onclick="document.getElementById('importDialog').close()" style="background:#6c757d;">取消</button>
            <button type="submit" class="btn-success">开始导入</button>
        </div>
    </form>
</dialog>

<script>
    // 全局变量，保存当前页码
    let currentPage = {{ current_page | default(1) }};

    document.addEventListener('DOMContentLoaded', function() {
        // 初始加载时渲染分页
        renderPagination({{ current_page | default(1) }}, {{ total_pages | default(1) }}, {{ total_records | default(0) }});
    });

    document.addEventListener('click', function(e) {
        if (e.target && e.target.classList.contains('edit-subnet-btn')) {
            const id = e.target.getAttribute('data-id');
            const desc = e.target.getAttribute('data-desc');
            document.getElementById('subnetForm').action = `/edit_subnet_desc/${id}`;
            document.getElementById('subnetDescInput').value = desc;
            document.getElementById('subnetDialog').showModal();
        }
    });

    document.getElementById('ip-table-body').addEventListener('click', function(e) {
        if (e.target && e.target.classList.contains('edit-ip-btn')) {
            const id = e.target.getAttribute('data-id');
            const owner = e.target.getAttribute('data-owner');
            const remark = e.target.getAttribute('data-remark');
            document.getElementById('ipForm').action = `/edit_ip_info/${id}`;
            document.getElementById('ipOwnerInput').value = owner;
            document.getElementById('ipRemarkInput').value = remark;
            document.getElementById('ipDialog').showModal();
        }
    });

    function changePage(page) {
        const selectEl = document.getElementById('subnet-select');
        filterBySubnet(selectEl.value, page);
    }

    function filterBySubnet(subId, page = 1) {
        currentPage = page;
        const newUrl = subId ? `/?sub_id=${subId}&page=${page}` : `/?page=${page}`;
        window.history.pushState({path: newUrl}, '', newUrl);

        const titleEl = document.getElementById('list-title');
        const btnExport = document.getElementById('btn-export');
        const selectEl = document.getElementById('subnet-select');

        if (subId) {
            const selectedText = selectEl.options[selectEl.selectedIndex].text;
            titleEl.innerHTML = `💻 当前显示：${selectedText} 的 IP 列表`;
        } else {
            titleEl.innerHTML = `💻 所有登记的 IP 列表`;
        }

        if (btnExport) {
            btnExport.href = subId ? `/export?sub_id=${subId}` : `/export`;
        }

        fetch(`/api/get_ips?sub_id=${subId || ''}&page=${page}`)
            .then(response => response.json())
            .then(res => {
                const tbody = document.getElementById('ip-table-body');
                tbody.innerHTML = '';

                if (res.data.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;">该网段暂无记录</td></tr>';
                } else {
                    res.data.forEach(row => {
                        const tr = document.createElement('tr');
                        const safeOwner = row.owner ? row.owner : '';
                        const safeRemark = row.remark ? row.remark : '';

                        tr.innerHTML = `
                            <td><strong>${row.ip}</strong></td>
                            <td>${row.cidr || '未分类'}</td>
                            <td>${row.owner || ''}</td>
                            <td>${row.remark || ''}</td>
                            <td>
                                <button type="button" class="btn-small btn-warning edit-ip-btn" data-id="${row.id}" data-owner="${safeOwner}" data-remark="${safeRemark}">编辑</button>
                                <form method="POST" action="/delete_ip/${row.id}" style="margin:0; display:inline;">
                                    <button type="submit" class="btn-danger btn-small" onclick="return confirm('确定释放该 IP 吗？')">释放</button>
                                </form>
                            </td>
                        `;
                        tbody.appendChild(tr);
                    });
                }

                // 更新分页
                renderPagination(res.current_page, res.total_pages, res.total_records);
            })
            .catch(error => console.error('获取数据失败:', error));
    }

    function renderPagination(currentPage, totalPages, totalRecords) {
        const container = document.getElementById('pagination-container');
        container.innerHTML = `<span class="text-muted">共 ${totalRecords} 条记录</span>`;

        if (totalPages <= 1) return;

        // 上一页
        const prevBtn = document.createElement('button');
        prevBtn.type = 'button';
        prevBtn.className = 'btn-small';
        prevBtn.style.background = '#6c757d';
        prevBtn.innerText = '上一页';
        prevBtn.disabled = currentPage === 1;
        prevBtn.onclick = () => changePage(currentPage - 1);
        container.appendChild(prevBtn);

        // 页码文本
        const pageInfo = document.createElement('span');
        pageInfo.style.margin = '0 10px';
        pageInfo.innerText = `第 ${currentPage} / ${totalPages} 页`;
        container.appendChild(pageInfo);

        // 下一页
        const nextBtn = document.createElement('button');
        nextBtn.type = 'button';
        nextBtn.className = 'btn-small';
        nextBtn.style.background = '#6c757d';
        nextBtn.innerText = '下一页';
        nextBtn.disabled = currentPage === totalPages;
        nextBtn.onclick = () => changePage(currentPage + 1);
        container.appendChild(nextBtn);
    }
</script>
</body>
</html>
"""


# ---------------- 以下为业务逻辑代码 ----------------

def get_subnets_with_stats():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT * FROM subnets")
    subnets = c.fetchall()
    result = []
    for sub in subnets:
        sub_id, vlan_id, cidr, desc = sub
        try:
            net = ipaddress.ip_network(cidr, strict=False)
            total_usable = net.num_addresses - 2 if net.num_addresses > 2 else net.num_addresses
            c.execute("SELECT COUNT(*) FROM ip_records WHERE sub_id = ?", (sub_id,))
            used = c.fetchone()[0]
            remain = total_usable - used
        except ValueError:
            total_usable, used, remain = 0, 0, 0
        result.append((sub_id, vlan_id, cidr, desc, used, total_usable, remain))
    conn.close()
    return result


def _ip_sort_key(ip_str):
    """将 IP 字符串转为整数，实现自然大小排序"""
    try:
        obj = ipaddress.ip_address(ip_str)
        return (obj.version, int(obj))
    except (ValueError, TypeError):
        return (9, 0)


def _vlan_sort_key(v):
    v = (v or '').strip()
    return (0, int(v)) if v.isdigit() else (1, v)


def get_records(sub_id=None):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    query = '''SELECT ip_records.id, ip, sub_id, owner, remark, subnets.cidr 
               FROM ip_records 
               LEFT JOIN subnets ON ip_records.sub_id = subnets.id'''
    params = ()
    if sub_id:
        query += " WHERE ip_records.sub_id = ?"
        params = (sub_id,)

    c.execute(query, params)
    records = c.fetchall()
    conn.close()

    # 在 Python 层面进行自然排序（先按网段，再按 IP 大小）
    records.sort(key=lambda r: (r[5] or '', _ip_sort_key(r[1])))
    return records


def get_page_for_ip(ip_str, sub_id=None, per_page=15):
    """根据 IP 在排序列表中的位置，反推出它所在的页码"""
    records = get_records(sub_id)
    for idx, row in enumerate(records):
        if row[1] == ip_str:
            return idx // per_page + 1
    return 1


def get_paginated_records(sub_id=None, page=1, per_page=15):
    """获取分页后的数据"""
    records = get_records(sub_id)
    total = len(records)
    start = (page - 1) * per_page
    end = start + per_page
    return records[start:end], total


def get_subnet_by_id(sub_id):
    if not sub_id:
        return None
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT * FROM subnets WHERE id = ?", (sub_id,))
    sub = c.fetchone()
    conn.close()
    return sub


def _safe_filename(name):
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, '_')
    return name.strip() or 'export'


def get_export_records(sub_id=None):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    sql = """SELECT subnets.vlan_id, subnets.cidr, ip_records.ip,
                    ip_records.owner, ip_records.remark
             FROM ip_records
             LEFT JOIN subnets ON ip_records.sub_id = subnets.id"""
    params = ()
    if sub_id:
        sql += " WHERE ip_records.sub_id = ?"
        params = (sub_id,)
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    # 同样使用自然排序
    rows.sort(key=lambda r: (_vlan_sort_key(r[0]), r[1] or '', _ip_sort_key(r[2])))
    return rows


def build_csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['VLAN', '网段', 'IP地址', '使用人/设备', '备注'])
    for r in rows:
        writer.writerow([r[0] or '', r[1] or '', r[2] or '', r[3] or '', r[4] or ''])
    return buf.getvalue().encode('utf-8-sig')


def csv_response(data, filename):
    resp = Response(data, mimetype='text/csv')
    resp.headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename)}"
    return resp


@app.before_request
def require_login():
    if request.endpoint in ['login', 'static']:
        return
    if not session.get('logged_in'):
        return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        pwd = request.form.get('password')
        if pwd == LOGIN_PASSWORD:
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            error = "密码错误，请重试！"
    return render_template_string(LOGIN_TEMPLATE, error=error)


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))


@app.route('/')
def index():
    current_sub_id = request.args.get('sub_id', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = 15

    current_sub = get_subnet_by_id(current_sub_id) if current_sub_id else None
    records, total_records = get_paginated_records(current_sub_id, page, per_page)
    total_pages = max(1, (total_records + per_page - 1) // per_page)

    return render_template_string(
        HTML_TEMPLATE,
        subnets=get_subnets_with_stats(),
        records=records,
        current_sub_id=current_sub_id,
        current_sub=current_sub,
        current_page=page,
        total_pages=total_pages,
        total_records=total_records
    )


@app.route('/api/get_ips')
def api_get_ips():
    sub_id = request.args.get('sub_id', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = 15

    records, total_records = get_paginated_records(sub_id, page, per_page)
    total_pages = max(1, (total_records + per_page - 1) // per_page)

    result = []
    for row in records:
        result.append({
            'id': row[0],
            'ip': row[1],
            'owner': row[3],
            'remark': row[4],
            'cidr': row[5]
        })

    return {
        'data': result,
        'current_page': page,
        'total_pages': total_pages,
        'total_records': total_records
    }


@app.route('/download_template')
def download_template():
    content = "IP地址,使用人/设备,备注\n192.168.1.10,张三,测试电脑\n192.168.1.11,李四,打印机\n"
    return csv_response(content.encode('utf-8-sig'), "IP导入模板.csv")


@app.route('/import_ips', methods=['POST'])
def import_ips():
    sub_id = request.form.get('sub_id')
    if not sub_id:
        return redirect(url_for('index'))

    sub = get_subnet_by_id(int(sub_id))
    if not sub:
        return redirect(url_for('index'))

    file = request.files.get('file')
    if not file or file.filename == '':
        return redirect(url_for('index'))

    try:
        stream = io.StringIO(file.stream.read().decode("utf-8-sig"), newline=None)
    except UnicodeDecodeError:
        try:
            file.stream.seek(0)
            stream = io.StringIO(file.stream.read().decode("gbk"), newline=None)
        except Exception:
            return render_template_string(HTML_TEMPLATE, subnets=get_subnets_with_stats(), records=get_records(),
                                          message="文件编码错误，请将文件另存为 UTF-8 或 GBK 格式！", msg_type="danger")

    reader = csv.reader(stream)
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    success_count = 0
    fail_count = 0
    fail_reasons = []
    success_ips = []
    net = ipaddress.ip_network(sub[2], strict=False)

    for row_idx, row in enumerate(reader):
        if not row or not "".join(row).strip():
            continue
        if row_idx == 0 and ("IP" in row[0].upper()):
            continue

        ip_str = row[0].strip() if len(row) > 0 else ""
        owner = row[1].strip() if len(row) > 1 else ""
        remark = row[2].strip() if len(row) > 2 else ""

        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            fail_count += 1
            fail_reasons.append(f"第{row_idx + 1}行 '{ip_str}' 格式错误")
            continue

        if ip_obj not in net:
            fail_count += 1
            fail_reasons.append(f"第{row_idx + 1}行 '{ip_str}' 不在网段 {sub[2]} 内")
            continue

        try:
            c.execute("INSERT INTO ip_records (ip, sub_id, owner, remark) VALUES (?, ?, ?, ?)",
                      (ip_str, sub_id, owner, remark))
            success_count += 1
            success_ips.append(ip_str)
        except sqlite3.IntegrityError:
            fail_count += 1
            fail_reasons.append(f"第{row_idx + 1}行 '{ip_str}' 已存在")

    conn.commit()
    conn.close()

    if success_count == 0 and fail_count == 0:
        msg = "导入结束：文件中没有有效数据。"
        msg_type = "danger"
    elif fail_count == 0:
        msg = f"✅ 导入成功！共导入 {success_count} 条 IP 记录。"
        msg_type = "success"
    else:
        reasons_str = "；".join(fail_reasons[:3])
        if len(fail_reasons) > 3:
            reasons_str += " 等..."
        msg = f"⚠️ 导入完成：成功 {success_count} 条，失败 {fail_count} 条。失败原因：{reasons_str}"
        msg_type = "success" if success_count > 0 else "danger"

    # 跳转到第一个成功导入的 IP 所在页码；若都失败则留在第一页
    if success_ips:
        page = get_page_for_ip(success_ips[0], sub_id, per_page=15)
    else:
        page = 1
    return redirect(url_for('index', sub_id=sub_id, page=page))


@app.route('/export')
def export_ips():
    sub_id = request.args.get('sub_id', type=int)
    rows = get_export_records(sub_id)
    if sub_id:
        sub = get_subnet_by_id(sub_id)
        if sub:
            prefix = f"VLAN{sub[1]}_" if sub[1] else ""
            filename = f"IP台账_{prefix}{_safe_filename(sub[2])}.csv"
        else:
            filename = "IP台账_网段.csv"
    else:
        filename = "IP台账_全部.csv"
    return csv_response(build_csv_bytes(rows), filename)


@app.route('/export_zip')
def export_zip():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT id, vlan_id, cidr FROM subnets")
    subnets = c.fetchall()
    conn.close()
    subnets.sort(key=lambda s: (_vlan_sort_key(s[1]), s[2] or ''))
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for sid, vlan, cidr in subnets:
            rows = get_export_records(sid)
            folder = f"VLAN_{vlan}" if vlan else "未分类VLAN"
            fname = f"{folder}/{_safe_filename(cidr)}.csv"
            zf.writestr(fname, build_csv_bytes(rows))
        zf.writestr("全部IP台账.csv", build_csv_bytes(get_export_records()))
    zip_buf.seek(0)
    resp = Response(zip_buf.read(), mimetype='application/zip')
    resp.headers['Content-Disposition'] = (
        f"attachment; filename*=UTF-8''{quote('IP台账_按网段导出.zip')}"
    )
    return resp


@app.route('/add_subnet', methods=['POST'])
def add_subnet():
    vlan_id = request.form.get('vlan_id', '').strip()
    cidr = request.form.get('cidr', '').strip()
    desc = request.form.get('description', '').strip()
    try:
        ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return render_template_string(HTML_TEMPLATE, subnets=get_subnets_with_stats(), records=get_records(),
                                      message="网段格式错误，请使用 CIDR 格式", msg_type="danger")
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO subnets (vlan_id, cidr, description) VALUES (?, ?, ?)", (vlan_id, cidr, desc))
        conn.commit()
        message, msg_type = f"成功添加网段：{cidr}", "success"
    except sqlite3.IntegrityError:
        message, msg_type = f"⚠️ 网段 {cidr} 已存在！", "danger"
    finally:
        conn.close()
    return redirect(url_for('index'))


@app.route('/edit_subnet_desc/<int:id>', methods=['POST'])
def edit_subnet_desc(id):
    new_desc = request.form.get('description', '').strip()
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("UPDATE subnets SET description = ? WHERE id = ?", (new_desc, id))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))


@app.route('/delete_subnet/<int:id>', methods=['POST'])
def delete_subnet(id):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("DELETE FROM ip_records WHERE sub_id = ?", (id,))
    c.execute("DELETE FROM subnets WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))


@app.route('/add_ip', methods=['POST'])
def add_ip():
    sub_id = request.form.get('sub_id')
    ip = request.form.get('ip', '').strip()
    owner = request.form.get('owner', '').strip()
    remark = request.form.get('remark', '').strip()
    try:
        ip_obj = ipaddress.ip_address(ip)
    except ValueError:
        return render_template_string(HTML_TEMPLATE, subnets=get_subnets_with_stats(), records=get_records(),
                                      message="IP 格式不正确！", msg_type="danger")
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT cidr FROM subnets WHERE id = ?", (sub_id,))
    subnet_data = c.fetchone()
    if subnet_data:
        net = ipaddress.ip_network(subnet_data[0], strict=False)
        if ip_obj not in net:
            conn.close()
            return render_template_string(HTML_TEMPLATE, subnets=get_subnets_with_stats(), records=get_records(),
                                          message=f"⚠️ 错误：IP {ip} 不在网段 {subnet_data[0]} 内！", msg_type="danger")
    else:
        conn.close()
        return render_template_string(HTML_TEMPLATE, subnets=get_subnets_with_stats(), records=get_records(),
                                      message="⚠️ 请选择有效的所属网段！", msg_type="danger")
    try:
        c.execute("INSERT INTO ip_records (ip, sub_id, owner, remark) VALUES (?, ?, ?, ?)", (ip, sub_id, owner, remark))
        conn.commit()
        message, msg_type = f"成功登记 IP：{ip}", "success"
    except sqlite3.IntegrityError:
        c.execute("SELECT owner, remark FROM ip_records WHERE ip = ?", (ip,))
        exist = c.fetchone()
        message = f"⚠️ 冲突提醒：IP {ip} 已被占用！使用者：{exist[0] or '未知'}，备注：{exist[1] or '无'}"
        msg_type = "danger"
    finally:
        conn.close()

    # 计算该 IP 在列表中的页码，跳转到那一页（自动显示刚登记/冲突的 IP）
    page = get_page_for_ip(ip, sub_id, per_page=15)
    return redirect(url_for('index', sub_id=sub_id, page=page))


@app.route('/edit_ip_info/<int:id>', methods=['POST'])
def edit_ip_info(id):
    owner = request.form.get('owner', '').strip()
    remark = request.form.get('remark', '').strip()
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("UPDATE ip_records SET owner = ?, remark = ? WHERE id = ?", (owner, remark, id))
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('index'))


@app.route('/delete_ip/<int:id>', methods=['POST'])
def delete_ip(id):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("DELETE FROM ip_records WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('index'))


if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        init_db()
    else:
        init_db()

    import threading
    import webbrowser


    def open_browser():
        webbrowser.open_new("http://127.0.0.1:5000")


    threading.Timer(1.0, open_browser).start()

    print("=======================================")
    print("  IP 台账管理系统已启动！")
    print("  请不要关闭此窗口，关闭即停止服务。")
    print("=======================================")
    # debug=True 自动重载
    app.run(host='0.0.0.0', debug=False, port=5000)