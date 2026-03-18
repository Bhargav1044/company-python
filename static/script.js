/* ═══════════════════════════════════════════════════════════════
   GST Manager — Frontend Logic (Sidebar Navigation)
   ═══════════════════════════════════════════════════════════════ */

// ─── Toast Notifications ──────────────────────────────────────

function showToast(type, title, message) {
  const container = document.getElementById('toast-container');
  const icons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${icons[type] || '📢'}</span>
    <div class="toast-body">
      <div class="toast-title">${title}</div>
      <div class="toast-message">${message}</div>
    </div>
    <button class="toast-close" onclick="removeToast(this.parentElement)">&times;</button>
  `;

  container.appendChild(toast);
  setTimeout(() => removeToast(toast), 5000);
}

function removeToast(toast) {
  if (!toast || toast.classList.contains('removing')) return;
  toast.classList.add('removing');
  setTimeout(() => toast.remove(), 300);
}


// ─── Sidebar Navigation ──────────────────────────────────────

function switchPage(pageId) {
  // Update sidebar active state
  document.querySelectorAll('.sidebar-link').forEach(link => link.classList.remove('active'));
  const activeLink = document.querySelector(`[data-page="${pageId}"]`);
  if (activeLink) activeLink.classList.add('active');

  // Show the target page
  document.querySelectorAll('.page-section').forEach(p => p.classList.remove('active'));
  const page = document.getElementById(pageId);
  if (page) page.classList.add('active');
}


// ─── API Helper ───────────────────────────────────────────────

async function apiCall(url, method = 'GET', body = null) {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json' },
  };
  if (body) opts.body = JSON.stringify(body);

  try {
    const res = await fetch(url, opts);
    const data = await res.json();
    return data;
  } catch (err) {
    return { success: false, message: 'Network error. Is the server running?' };
  }
}

function setLoading(btn, loading) {
  if (loading) {
    btn.classList.add('loading');
    btn.disabled = true;
  } else {
    btn.classList.remove('loading');
    btn.disabled = false;
  }
}

function clearForm(formId) {
  const form = document.getElementById(formId);
  if (form) {
    form.querySelectorAll('input, select').forEach(el => {
      if (el.type !== 'button' && el.type !== 'submit') {
        el.value = '';
      }
    });
  }
}


// ─── Dashboard Stats ─────────────────────────────────────────

async function loadDashboardStats() {
  try {
    const tables = [
      { id: 'stat-gstr1', endpoint: '/api/stats/gstr1_form3b' },
      { id: 'stat-gstr9', endpoint: '/api/stats/gstr9_9c' },
      { id: 'stat-cmp08', endpoint: '/api/stats/cmp08' },
      { id: 'stat-gstr4', endpoint: '/api/stats/gstr4' },
    ];

    for (const t of tables) {
      const res = await apiCall(t.endpoint);
      const el = document.getElementById(t.id);
      if (el && res.success) {
        el.textContent = res.count;
      } else if (el) {
        el.textContent = '—';
      }
    }
  } catch (e) {
    // Stats are non-critical, silently fail
  }
}


// ─── Embedded Data Tables ───────────────────────────────────────

const TABLE_HEADERS = {
  'gstr1_form3b': ['ID', 'Name', 'GST No', 'Month', 'Periodicity', 'GSTR1 ARN', 'GSTR1 Date', 'Form 3B ARN', 'Form 3B Date'],
  'gstr9_9c': ['ID', 'Name', 'GST No', 'GSTR9 ARN', 'GSTR9 Date', 'GSTR9C ARN', 'GSTR9C Date'],
  'cmp08': ['ID', 'Name', 'GST No', 'Quarter', 'Periodicity', 'CMP08 ARN', 'CMP08 Date'],
  'gstr4': ['ID', 'Name', 'GST No', 'GSTR4 ARN', 'GSTR4 Date']
};

const TABLE_KEYS = {
  'gstr1_form3b': ['id', 'name', 'gst_no', 'month', 'periodicity', 'gstr1_arn_no', 'gstr1_filing_date', 'form3b_arn_no', 'form3b_filing_date'],
  'gstr9_9c': ['id', 'name', 'gst_no', 'gstr9_arn_no', 'gstr9_filing_date', 'gstr9c_arn_no', 'gstr9c_filing_date'],
  'cmp08': ['id', 'name', 'gst_no', 'quarter', 'periodicity', 'cmp08_arn_no', 'cmp08_filing_date'],
  'gstr4': ['id', 'name', 'gst_no', 'gstr4_arn_no', 'gstr4_filing_date']
};

const PAGE_TABLE_MAP = {
  'page-master-add': { title: 'GSTR1 & Form 3B Records', table: 'gstr1_form3b' },
  'page-master-search': { title: 'GSTR1 & Form 3B Records', table: 'gstr1_form3b' },
  'page-arn-gstr1': { title: 'GSTR1 & Form 3B Records', table: 'gstr1_form3b' },
  'page-arn-form3b': { title: 'GSTR1 & Form 3B Records', table: 'gstr1_form3b' },
  'page-arn-gstr9': { title: 'GSTR9 & 9C Records', table: 'gstr9_9c' },
  'page-cmp-add': { title: 'CMP-08 Records', table: 'cmp08' },
  'page-cmp-search': { title: 'CMP-08 Records', table: 'cmp08' },
  'page-arn-cmp08': { title: 'CMP-08 Records', table: 'cmp08' },
  'page-arn-gstr4': { title: 'GSTR4 Records', table: 'gstr4' },
};

async function loadEmbeddedTable(pageId) {
  const mapData = PAGE_TABLE_MAP[pageId];
  if (!mapData) return; // Not a page with a table
  
  const pageContainer = document.getElementById(pageId);
  const containerId = `embedded-table-${pageId}`;
  let container = document.getElementById(containerId);

  // Inject structural HTML if not already there
  if (!container) {
    container = document.createElement('div');
    container.id = containerId;
    container.className = 'embedded-table-container';
    
    container.innerHTML = `
      <div class="table-header-row">
        <h2 class="page-title">${mapData.title}</h2>
        <div class="table-actions">
          <input type="text" class="table-search" placeholder="Search data..." onkeyup="filterTable(this, 'tbody-${pageId}')" />
          <button class="btn btn-icon btn-refresh" onclick="loadEmbeddedTable('${pageId}')">🔄</button>
        </div>
      </div>
      <div class="table-card">
        <div class="table-wrapper" id="wrap-${pageId}">
          <div class="table-loading"><span class="spinner" style="display:inline-block; border-color:var(--accent); border-right-color:transparent;"></span> Loading data...</div>
        </div>
      </div>
    `;
    pageContainer.appendChild(container);
  } else {
    // If refreshing, show loading state again
    document.getElementById(`wrap-${pageId}`).innerHTML = '<div class="table-loading"><span class="spinner" style="display:inline-block; border-color:var(--accent); border-right-color:transparent;"></span> Loading data...</div>';
  }

  // Fetch Data
  const wrapper = document.getElementById(`wrap-${pageId}`);
  const res = await apiCall(`/api/view/${mapData.table}`);
  
  if (!res.success) {
    wrapper.innerHTML = `<div class="table-empty">Failed to load data: ${res.message}</div>`;
    return;
  }

  const data = res.data;
  if (!data || data.length === 0) {
    wrapper.innerHTML = '<div class="table-empty">No records found.</div>';
    return;
  }

  // Render Table
  const headers = TABLE_HEADERS[mapData.table];
  const keys = TABLE_KEYS[mapData.table];

  let html = '<table class="data-table"><thead><tr>';
  headers.forEach(h => html += `<th>${h}</th>`);
  html += `</tr></thead><tbody id="tbody-${pageId}">`;

  data.forEach(row => {
    html += '<tr>';
    keys.forEach(k => {
      const val = row[k] ? row[k] : '<span style="color:var(--border-focus)">-</span>';
      html += `<td>${val}</td>`;
    });
    html += '</tr>';
  });

  html += '</tbody></table>';
  html += `<div style="padding: 12px 18px; font-size: 0.8rem; color: var(--text-muted); border-top: 1px solid var(--border-light);">Showing ${data.length} records</div>`;
  wrapper.innerHTML = html;
}

function filterTable(input, tbodyId) {
  const filter = input.value.toLowerCase();
  const tbody = document.getElementById(tbodyId);
  if (!tbody) return;
  
  const trs = tbody.getElementsByTagName('tr');
  for (let i = 0; i < trs.length; i++) {
    const textData = trs[i].textContent.toLowerCase();
    if (textData.indexOf(filter) > -1) {
      trs[i].style.display = "";
    } else {
      trs[i].style.display = "none";
    }
  }
}

// ─── Initializer & Page Switching ─────────────────────────────

function switchPage(pageId) {
  // Update sidebar active link
  document.querySelectorAll('.sidebar-link').forEach(link => {
    if (link.getAttribute('data-page') === pageId) {
      link.classList.add('active');
    } else {
      link.classList.remove('active');
    }
  });

  // Show selected page, hide others
  document.querySelectorAll('.page-section').forEach(section => {
    if (section.id === pageId) {
      section.classList.add('active');
    } else {
      section.classList.remove('active');
    }
  });

  // If dashboard, load stats
  if (pageId === 'page-dashboard') {
    loadDashboardStats();
  } else {
    // If it's a form page, load its embedded table
    loadEmbeddedTable(pageId);
  }
}


// ═══════════════════════════════════════════════════════════════
// 1. ADD NEW DATA TO MASTER FILE (GSTR1 & Form 3B + GSTR9)
// ═══════════════════════════════════════════════════════════════

async function addMasterData() {
  const btn = document.getElementById('btn-add-master');
  const fields = ['name', 'gst_no', 'id', 'password', 'concern_person',
                   'contact_no', 'email_id', 'periodicity', 'start_month', 'end_month'];

  const body = {};
  for (const f of fields) {
    const val = document.getElementById(`master-${f}`).value.trim();
    if (!val) {
      showToast('warning', 'Missing Field', `Please fill in "${f.replace(/_/g, ' ')}".`);
      return;
    }
    body[f] = val;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/master/add', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Success', res.message);
    clearForm('form-add-master');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 2. SEARCH MASTER DATA
// ═══════════════════════════════════════════════════════════════

async function searchMasterData() {
  const btn = document.getElementById('btn-search-master');
  const gstNo = document.getElementById('search-master-gst').value.trim();
  if (!gstNo) {
    showToast('warning', 'Missing', 'Please enter a GST number.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall(`/api/master/search?gst_no=${encodeURIComponent(gstNo)}`);
  setLoading(btn, false);

  if (res.success && res.data) {
    const d = res.data;
    const fields = ['name', 'gst_no', 'id', 'password', 'concern_person', 'contact_no', 'email_id', 'periodicity'];
    fields.forEach(f => {
      const el = document.getElementById(`update-master-${f}`);
      if (el) el.value = d[f] || '';
    });
    showToast('success', 'Found', res.message);
  } else {
    showToast('error', 'Not Found', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 3. UPDATE MASTER DATA
// ═══════════════════════════════════════════════════════════════

async function updateMasterData() {
  const btn = document.getElementById('btn-update-master');
  const fields = ['name', 'gst_no', 'id', 'password', 'concern_person', 'contact_no', 'email_id', 'periodicity'];

  const body = {};
  for (const f of fields) {
    body[f] = document.getElementById(`update-master-${f}`).value.trim();
  }

  if (!body.gst_no) {
    showToast('warning', 'Missing', 'GST No. is required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/master/update', 'PUT', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Updated', res.message);
    clearForm('form-update-master');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 4. ADD CMP-08 / GSTR4 DATA
// ═══════════════════════════════════════════════════════════════

async function addCmp08Data() {
  const btn = document.getElementById('btn-add-cmp');
  const fields = ['name', 'gst_no', 'id', 'password', 'concern_person',
                   'contact_no', 'email_id', 'periodicity', 'start_quarter', 'end_quarter'];

  const body = {};
  for (const f of fields) {
    const val = document.getElementById(`cmp-${f}`).value.trim();
    if (!val) {
      showToast('warning', 'Missing Field', `Please fill in "${f.replace(/_/g, ' ')}".`);
      return;
    }
    body[f] = val;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/cmp08/add', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Success', res.message);
    clearForm('form-add-cmp');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 5. SEARCH CMP-08 DATA
// ═══════════════════════════════════════════════════════════════

async function searchCmp08Data() {
  const btn = document.getElementById('btn-search-cmp');
  const gstNo = document.getElementById('search-cmp-gst').value.trim();
  if (!gstNo) {
    showToast('warning', 'Missing', 'Please enter a GST number.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall(`/api/cmp08/search?gst_no=${encodeURIComponent(gstNo)}`);
  setLoading(btn, false);

  if (res.success && res.data) {
    const d = res.data;
    const fields = ['name', 'gst_no', 'id', 'password', 'concern_person', 'contact_no', 'email_id', 'periodicity'];
    fields.forEach(f => {
      const el = document.getElementById(`update-cmp-${f}`);
      if (el) el.value = d[f] || '';
    });
    showToast('success', 'Found', res.message);
  } else {
    showToast('error', 'Not Found', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 6. UPDATE CMP-08 DATA
// ═══════════════════════════════════════════════════════════════

async function updateCmp08Data() {
  const btn = document.getElementById('btn-update-cmp');
  const fields = ['name', 'gst_no', 'id', 'password', 'concern_person', 'contact_no', 'email_id', 'periodicity'];

  const body = {};
  for (const f of fields) {
    body[f] = document.getElementById(`update-cmp-${f}`).value.trim();
  }

  if (!body.gst_no) {
    showToast('warning', 'Missing', 'GST No. is required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/cmp08/update', 'PUT', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Updated', res.message);
    clearForm('form-update-cmp');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 7. GSTR1 ARN No. & Date
// ═══════════════════════════════════════════════════════════════

async function submitGstr1Arn() {
  const btn = document.getElementById('btn-arn-gstr1');
  const body = {
    gst_no: document.getElementById('arn-gstr1-gst').value.trim(),
    month: document.getElementById('arn-gstr1-month').value.trim(),
    arn_no: document.getElementById('arn-gstr1-arn').value.trim(),
    filing_date: document.getElementById('arn-gstr1-date').value.trim()
  };

  if (!body.gst_no || !body.month || !body.arn_no || !body.filing_date) {
    showToast('warning', 'Missing', 'All fields are required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/arn/gstr1', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Saved', res.message);
    clearForm('form-arn-gstr1');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 8. FORM 3B ARN No. & Date
// ═══════════════════════════════════════════════════════════════

async function submitForm3bArn() {
  const btn = document.getElementById('btn-arn-form3b');
  const body = {
    gst_no: document.getElementById('arn-form3b-gst').value.trim(),
    month: document.getElementById('arn-form3b-month').value.trim(),
    arn_no: document.getElementById('arn-form3b-arn').value.trim(),
    filing_date: document.getElementById('arn-form3b-date').value.trim()
  };

  if (!body.gst_no || !body.month || !body.arn_no || !body.filing_date) {
    showToast('warning', 'Missing', 'All fields are required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/arn/form3b', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Saved', res.message);
    clearForm('form-arn-form3b');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 9. CMP-08 ARN No. & Date
// ═══════════════════════════════════════════════════════════════

async function submitCmp08Arn() {
  const btn = document.getElementById('btn-arn-cmp08');
  const body = {
    gst_no: document.getElementById('arn-cmp08-gst').value.trim(),
    quarter: document.getElementById('arn-cmp08-quarter').value.trim(),
    arn_no: document.getElementById('arn-cmp08-arn').value.trim(),
    filing_date: document.getElementById('arn-cmp08-date').value.trim()
  };

  if (!body.gst_no || !body.quarter || !body.arn_no || !body.filing_date) {
    showToast('warning', 'Missing', 'All fields are required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/arn/cmp08', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Saved', res.message);
    clearForm('form-arn-cmp08');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 10. GSTR9 & 9C ARN No. & Date
// ═══════════════════════════════════════════════════════════════

async function submitGstr9Arn() {
  const btn = document.getElementById('btn-arn-gstr9');
  const body = {
    gst_no: document.getElementById('arn-gstr9-gst').value.trim(),
    gstr9_arn_no: document.getElementById('arn-gstr9-arn').value.trim(),
    gstr9_filing_date: document.getElementById('arn-gstr9-date').value.trim(),
    gstr9c_arn_no: document.getElementById('arn-gstr9c-arn').value.trim(),
    gstr9c_filing_date: document.getElementById('arn-gstr9c-date').value.trim()
  };

  if (!body.gst_no) {
    showToast('warning', 'Missing', 'GST No. is required.');
    return;
  }

  if (!body.gstr9_arn_no && !body.gstr9_filing_date && !body.gstr9c_arn_no && !body.gstr9c_filing_date) {
    showToast('warning', 'Missing', 'Please enter data for either GSTR-9 or GSTR-9C.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/arn/gstr9', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Saved', res.message);
    clearForm('form-arn-gstr9');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ═══════════════════════════════════════════════════════════════
// 11. GSTR4 ARN No. & Date
// ═══════════════════════════════════════════════════════════════

async function submitGstr4Arn() {
  const btn = document.getElementById('btn-arn-gstr4');
  const body = {
    gst_no: document.getElementById('arn-gstr4-gst').value.trim(),
    arn_no: document.getElementById('arn-gstr4-arn').value.trim(),
    filing_date: document.getElementById('arn-gstr4-date').value.trim()
  };

  if (!body.gst_no) {
    showToast('warning', 'Missing', 'GST No. is required.');
    return;
  }

  setLoading(btn, true);
  const res = await apiCall('/api/arn/gstr4', 'POST', body);
  setLoading(btn, false);

  if (res.success) {
    showToast('success', 'Saved', res.message);
    clearForm('form-arn-gstr4');
  } else {
    showToast('error', 'Error', res.message);
  }
}


// ─── Initialize ──────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  // Sidebar navigation
  document.querySelectorAll('.sidebar-link').forEach(link => {
    link.addEventListener('click', () => {
      const pageId = link.dataset.page;
      if (pageId) switchPage(pageId);
    });
  });

  // Load dashboard stats
  loadDashboardStats();
});
