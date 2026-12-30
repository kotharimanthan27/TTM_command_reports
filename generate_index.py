import os
import re
from collections import defaultdict
from urllib.parse import quote


def get_sort_key(base_name):
    match = re.search(r'(\d{2})-(\d{2})-(\d{4})[ _](\d{2})-(\d{2})-(\d{2})', base_name)
    if match:
        day, month, year, h, m, s = match.groups()
        return f"{year}-{month}-{day}_{h}:{m}:{s}"
    return base_name


def parse_metadata(base_name, folder=""):
    combined = f"{folder} {base_name}".lower()
    if 'rhymes' in combined:
        category = 'Rhymes'
        badge_class = 'badge-rhymes'
    elif 'mini' in combined:
        category = 'Mini'
        badge_class = 'badge-mini'
    elif 'miko3' in combined or 'miko 3' in combined:
        category = 'Miko3'
        badge_class = 'badge-miko3'
    elif 'sparky' in combined:
        category = 'Sparky'
        badge_class = 'badge-sparky'
    else:
        category = 'General'
        badge_class = 'badge-general'

    match = re.search(r'(\d{2}-\d{2}-\d{4})[ _](\d{2})-(\d{2})-(\d{2})', base_name)
    if match:
        date_str = match.group(1)
        time_str = f"{match.group(2)}:{match.group(3)}:{match.group(4)}"
        formatted_date = f"{date_str} &middot; {time_str}"
    else:
        formatted_date = "Report"

    return category, badge_class, formatted_date


def extract_report_stats(html_path):
    """Parse pass/fail/total counts from an HTML report's summary section."""
    try:
        with open(html_path, "r", encoding="utf-8", errors="ignore") as f:
            head = f.read(32768)
    except OSError:
        return None

    # Modern report template (cards with card-label / card-value)
    modern_match = re.search(
        r'Total executed</span>\s*<div[^>]*>(\d+)</div>.*?'
        r'Passed</span>\s*<div[^>]*>(\d+)</div>.*?'
        r'Failed</span>\s*<div[^>]*>(\d+)</div>',
        head,
        re.S,
    )
    if modern_match:
        total, passed, failed = (int(x) for x in modern_match.groups())
        na_match = re.search(r'N/A[^<]*</span>\s*<div[^>]*>(\d+)</div>', head, re.S)
        na = int(na_match.group(1)) if na_match else max(0, total - passed - failed)
    else:
        # Legacy report template (summary badges)
        legacy_match = re.search(r'Passed:\s*(\d+).*?Failed:\s*(\d+)', head, re.S)
        if not legacy_match:
            return None
        passed, failed = (int(x) for x in legacy_match.groups())
        na_match = re.search(r'N/A:\s*(\d+)', head)
        na = int(na_match.group(1)) if na_match else 0
        total_match = re.search(r'Total:\s*(\d+)', head)
        total = int(total_match.group(1)) if total_match else (passed + failed + na)

    if total <= 0:
        return None

    pass_rate = round((passed / total) * 100)
    return {
        "passed": passed,
        "failed": failed,
        "na": na,
        "total": total,
        "pass_rate": pass_rate,
    }


def generate_index():
    groups = defaultdict(dict)
    all_files = []
    skip_dirs = {'.git', '.github', '.kilo', '__pycache__', '.pytest_cache'}

    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in skip_dirs]

        rel_dir = os.path.relpath(root, '.')
        folder_clean = '' if rel_dir == '.' else rel_dir.replace('\\', '/')

        for entry in files:
            if entry.startswith('.') or entry.lower() == 'index.html' or entry == 'test_generate_index.py':
                continue

            lower = entry.lower()
            rel_path = os.path.normpath(os.path.join(rel_dir, entry)) if rel_dir != '.' else entry
            web_path = rel_path.replace('\\', '/')

            if lower.endswith('.html'):
                base = entry[:-5]
                ext = 'html'
            elif lower.endswith('.xlsx'):
                base = entry[:-5]
                ext = 'xlsx'
            elif lower.endswith('.log'):
                base = entry[:-4]
                ext = 'log'
            else:
                continue

            group_key = f"{folder_clean}/{base}" if folder_clean else base
            if 'base' not in groups[group_key]:
                groups[group_key]['base'] = base
                groups[group_key]['folder'] = folder_clean

            groups[group_key][ext] = web_path
            all_files.append(web_path)

    sorted_groups = sorted(
        groups.values(),
        key=lambda item: get_sort_key(item.get('base', '')),
        reverse=True
    )

    categories = set()
    cards_html = ""
    total_with_stats = 0
    total_with_failures = 0
    total_all_passing = 0

    for idx, item in enumerate(sorted_groups):
        base = item['base']
        folder = item.get('folder', '')
        category, badge_class, formatted_date = parse_metadata(base, folder)
        categories.add(category)
        search_query = f"{base} {folder} {category}".lower()
        sort_date = get_sort_key(base)

        stats = extract_report_stats(item['html']) if 'html' in item else None
        if stats:
            total_with_stats += 1
            if stats['failed'] > 0:
                total_with_failures += 1
                status_attr = 'fail'
            else:
                total_all_passing += 1
                status_attr = 'pass'

            rate = stats['pass_rate']
            rate_class = 'rate-good' if rate == 100 else ('rate-warn' if rate >= 80 else 'rate-bad')
            stats_html = f"""          <div class="card-stats">
            <div class="stats-row">
              <span class="stat-pill stat-pass">{stats['passed']} Pass</span>
              <span class="stat-pill {'stat-fail' if stats['failed'] > 0 else 'stat-zero'}">{stats['failed']} Fail</span>
              <span class="stat-pill stat-total">{stats['total']} Total</span>
              <span class="stat-rate {rate_class}">{rate}%</span>
            </div>
            <div class="stats-bar"><span class="stats-bar-fill {rate_class}" style="width:{rate}%"></span></div>
          </div>"""
            failed_attr = stats['failed']
            rate_attr = rate
        else:
            status_attr = 'unknown'
            stats_html = ""
            failed_attr = -1
            rate_attr = -1

        # HTML action
        if 'html' in item:
            html_href = quote(item['html'])
            html_btn = f'<a href="{html_href}" class="btn btn-html" target="_blank">HTML Report</a>'
        else:
            html_btn = '<span class="btn btn-disabled">No HTML</span>'

        # Excel action
        if 'xlsx' in item:
            xlsx_href = quote(item['xlsx'])
            excel_btn = f'<a href="{xlsx_href}" class="btn btn-excel" download>Excel Workbook</a>'
        else:
            excel_btn = '<span class="btn btn-disabled">No Excel</span>'

        # Log action
        if 'log' in item:
            log_href = quote(item['log'])
            log_btn = f'<a href="{log_href}" class="btn btn-log" target="_blank">View Log</a>'
        else:
            log_btn = '<span class="btn btn-disabled">No Log</span>'

        folder_badge = ""
        if folder:
            display_folder = folder.replace('/', ' &bull; ')
            folder_badge = f'<span class="badge badge-folder">{display_folder}</span>'

        cards_html += f"""        <div class="report-card" data-category="{category}" data-search="{search_query}" data-status="{status_attr}" data-failed="{failed_attr}" data-rate="{rate_attr}" data-date="{sort_date}" data-order="{idx}">
          <div class="card-header">
            <div class="badges-wrapper">
              <span class="badge {badge_class}">{category}</span>
              {folder_badge}
            </div>
            <span class="report-date">{formatted_date}</span>
          </div>
          <h3 class="report-name">{base}</h3>
{stats_html}
          <div class="card-actions">
            {html_btn}
            {excel_btn}
            {log_btn}
          </div>
        </div>\n"""

    filter_buttons_html = '<button class="filter-btn active" data-filter="all">All Reports</button>\n'
    for cat in sorted(categories):
        filter_buttons_html += f'          <button class="filter-btn" data-filter="{cat}">{cat}</button>\n'

    html_content = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>TTM Command Reports | Automation Dashboard</title>
    <meta name="description" content="Dashboard for accessing automation command reports and execution workbooks.">
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
      :root {{
        --bg-main: #f8fafc;
        --bg-card: #ffffff;
        --text-primary: #0f172a;
        --text-secondary: #475569;
        --border-color: #e2e8f0;
        --primary: #4f46e5;
        --primary-hover: #4338ca;
        --success: #10b981;
        --success-hover: #059669;
        --disabled: #94a3b8;
        --disabled-bg: #f1f5f9;
        --font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }}

      * {{
        box-sizing: border-box;
        margin: 0;
        padding: 0;
      }}

      body {{
        font-family: var(--font-family);
        background-color: var(--bg-main);
        color: var(--text-primary);
        line-height: 1.5;
        padding: 40px 24px;
        min-height: 100vh;
      }}

      main {{
        max-width: 1080px;
        margin: 0 auto;
      }}

      header {{
        margin-bottom: 36px;
        text-align: center;
      }}

      .header-title {{
        font-size: 36px;
        font-weight: 800;
        letter-spacing: -0.025em;
        color: #4f46e5;
        background: linear-gradient(135deg, #4f46e5 0%, #06b6d4 100%);
        -webkit-background-clip: text;
        background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 8px;
      }}

      .header-subtitle {{
        color: var(--text-secondary);
        font-size: 16px;
        font-weight: 500;
      }}

      /* Search and Filter Section */
      .controls {{
        display: flex;
        flex-direction: column;
        gap: 16px;
        background: var(--bg-card);
        padding: 24px;
        border-radius: 16px;
        border: 1px solid var(--border-color);
        box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.05), 0 2px 4px -2px rgb(0 0 0 / 0.05);
        margin-bottom: 32px;
      }}

      .search-input {{
        width: 100%;
        padding: 14px 16px;
        font-family: var(--font-family);
        font-size: 15px;
        border: 1px solid var(--border-color);
        border-radius: 10px;
        background-color: #f8fafc;
        outline: none;
        transition: all 0.2s ease;
        color: var(--text-primary);
      }}

      .search-input:focus {{
        border-color: var(--primary);
        background-color: #fff;
        box-shadow: 0 0 0 4px rgba(79, 70, 229, 0.1);
      }}

      .filters-wrapper {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }}

      .filter-btn {{
        padding: 8px 16px;
        font-family: var(--font-family);
        font-size: 14px;
        font-weight: 600;
        border-radius: 8px;
        border: 1px solid var(--border-color);
        background: #fff;
        color: var(--text-secondary);
        cursor: pointer;
        transition: all 0.2s ease;
      }}

      .filter-btn:hover {{
        border-color: #cbd5e1;
        color: var(--text-primary);
      }}

      .filter-btn.active {{
        background: var(--primary);
        border-color: var(--primary);
        color: #fff;
      }}

      .header-summary {{
        display: flex;
        justify-content: center;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 16px;
      }}

      .summary-chip {{
        font-size: 13px;
        font-weight: 600;
        padding: 6px 14px;
        border-radius: 999px;
        background: var(--bg-card);
        border: 1px solid var(--border-color);
        color: var(--text-secondary);
      }}

      .summary-chip strong {{
        color: var(--text-primary);
      }}

      .summary-chip.chip-fail strong {{
        color: #dc2626;
      }}

      .summary-chip.chip-pass strong {{
        color: #059669;
      }}

      .toolbar-row {{
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        padding-top: 12px;
        border-top: 1px solid var(--border-color);
      }}

      .status-filters {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }}

      .status-btn {{
        padding: 6px 12px;
        font-family: var(--font-family);
        font-size: 13px;
        font-weight: 600;
        border-radius: 8px;
        border: 1px solid var(--border-color);
        background: #f8fafc;
        color: var(--text-secondary);
        cursor: pointer;
        transition: all 0.2s ease;
      }}

      .status-btn:hover {{
        border-color: #cbd5e1;
        color: var(--text-primary);
      }}

      .status-btn.active {{
        background: #0f172a;
        border-color: #0f172a;
        color: #fff;
      }}

      .status-btn.status-fail.active {{
        background: #dc2626;
        border-color: #dc2626;
      }}

      .status-btn.status-pass.active {{
        background: #059669;
        border-color: #059669;
      }}

      .toolbar-right {{
        display: flex;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
      }}

      .results-count {{
        font-size: 13px;
        font-weight: 600;
        color: var(--text-secondary);
      }}

      .sort-select {{
        padding: 6px 12px;
        font-family: var(--font-family);
        font-size: 13px;
        font-weight: 600;
        border-radius: 8px;
        border: 1px solid var(--border-color);
        background: #fff;
        color: var(--text-primary);
        cursor: pointer;
        outline: none;
      }}

      .card-stats {{
        margin-bottom: 16px;
        padding: 10px 12px;
        background: #f8fafc;
        border: 1px solid var(--border-color);
        border-radius: 10px;
      }}

      .stats-row {{
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
        margin-bottom: 8px;
      }}

      .stat-pill {{
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
      }}

      .stat-pass {{
        background: #dcfce7;
        color: #166534;
      }}

      .stat-fail {{
        background: #fee2e2;
        color: #991b1b;
      }}

      .stat-zero {{
        background: #f1f5f9;
        color: #64748b;
      }}

      .stat-total {{
        background: #e2e8f0;
        color: #334155;
      }}

      .stat-rate {{
        margin-left: auto;
        font-size: 12px;
        font-weight: 800;
      }}

      .stat-rate.rate-good {{ color: #059669; }}
      .stat-rate.rate-warn {{ color: #d97706; }}
      .stat-rate.rate-bad {{ color: #dc2626; }}

      .stats-bar {{
        width: 100%;
        height: 6px;
        background: #e2e8f0;
        border-radius: 999px;
        overflow: hidden;
      }}

      .stats-bar-fill {{
        display: block;
        height: 100%;
        border-radius: 999px;
      }}

      .stats-bar-fill.rate-good {{ background: #10b981; }}
      .stats-bar-fill.rate-warn {{ background: #f59e0b; }}
      .stats-bar-fill.rate-bad {{ background: #ef4444; }}

      /* Reports Grid */
      .reports-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
        gap: 20px;
      }}

      .report-card {{
        background: var(--bg-card);
        border: 1px solid var(--border-color);
        border-radius: 16px;
        padding: 24px;
        box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.05);
        display: flex;
        flex-direction: column;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
      }}

      .report-card:hover {{
        transform: translateY(-4px);
        box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);
      }}

      .card-header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 16px;
      }}

      .badges-wrapper {{
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
      }}

      .badge {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        padding: 4px 10px;
        border-radius: 6px;
        letter-spacing: 0.05em;
      }}

      .badge-rhymes {{
        background-color: #fef3c7;
        color: #92400e;
      }}

      .badge-mini {{
        background-color: #d1fae5;
        color: #065f46;
      }}

      .badge-miko3 {{
        background-color: #e0e7ff;
        color: #3730a3;
      }}

      .badge-sparky {{
        background-color: #ffedd5;
        color: #9a3412;
      }}

      .badge-general {{
        background-color: #f1f5f9;
        color: #334155;
      }}

      .badge-folder {{
        background-color: #f3e8ff;
        color: #6b21a8;
      }}

      .report-date {{
        font-size: 13px;
        font-weight: 500;
        color: var(--text-secondary);
      }}

      .report-name {{
        font-size: 15px;
        font-weight: 700;
        color: var(--text-primary);
        margin-bottom: 24px;
        flex-grow: 1;
        word-break: break-word;
        line-height: 1.4;
      }}

      .card-actions {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
        margin-top: auto;
      }}

      .btn {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        padding: 10px 8px;
        font-size: 12px;
        font-weight: 700;
        border-radius: 8px;
        text-decoration: none;
        transition: all 0.2s ease;
        text-align: center;
        border: none;
        cursor: pointer;
      }}

      .btn-html {{
        background-color: var(--primary);
        color: #fff;
      }}

      .btn-html:hover {{
        background-color: var(--primary-hover);
      }}

      .btn-excel {{
        background-color: var(--success);
        color: #fff;
      }}

      .btn-excel:hover {{
        background-color: var(--success-hover);
      }}

      .btn-log {{
        background-color: #f1f5f9;
        color: var(--text-secondary);
        border: 1px solid var(--border-color);
      }}

      .btn-log:hover {{
        background-color: #e2e8f0;
        color: var(--text-primary);
      }}

      .btn-disabled {{
        background-color: var(--disabled-bg);
        color: var(--disabled);
        cursor: not-allowed;
      }}

      /* Empty State */
      .empty-state {{
        grid-column: 1 / -1;
        text-align: center;
        padding: 48px 24px;
        background: var(--bg-card);
        border: 1px solid var(--border-color);
        border-radius: 16px;
        display: none;
      }}

      .empty-state h4 {{
        font-size: 18px;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 8px;
      }}

      .empty-state p {{
        font-size: 14px;
        color: var(--text-secondary);
      }}
    </style>
  </head>
  <body>
    <main>
      <header>
        <h1 class="header-title">TTM Command Reports</h1>
        <p class="header-subtitle">Access your latest automation test runs, Excel workbooks, and execution logs</p>
        <div class="header-summary">
          <span class="summary-chip"><strong>{len(sorted_groups)}</strong> Total Reports</span>
          <span class="summary-chip chip-pass"><strong>{total_all_passing}</strong> All Passing</span>
          <span class="summary-chip chip-fail"><strong>{total_with_failures}</strong> With Failures</span>
        </div>
      </header>

      <section class="controls">
        <div class="search-wrapper">
          <input type="text" id="search-input" class="search-input" placeholder="Search reports by device, date, or test name...">
        </div>
        <div class="filters-wrapper">
          {filter_buttons_html}        </div>
        <div class="toolbar-row">
          <div class="status-filters">
            <button class="status-btn active" data-status="all">All Results</button>
            <button class="status-btn status-fail" data-status="fail">Has Failures ({total_with_failures})</button>
            <button class="status-btn status-pass" data-status="pass">100% Passed ({total_all_passing})</button>
          </div>
          <div class="toolbar-right">
            <span class="results-count" id="results-count">Showing {len(sorted_groups)} of {len(sorted_groups)}</span>
            <select id="sort-select" class="sort-select" aria-label="Sort reports">
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="most-failed">Most Failures</option>
              <option value="lowest-rate">Lowest Pass Rate</option>
            </select>
          </div>
        </div>
      </section>

      <section class="reports-grid" id="reports-grid">
{cards_html}        <div class="empty-state" id="empty-state">
          <h4>No Reports Found</h4>
          <p>Try adjusting your search query or category filter</p>
        </div>
      </section>
    </main>

    <script>
      const searchInput = document.getElementById('search-input');
      const filterButtons = document.querySelectorAll('.filter-btn');
      const statusButtons = document.querySelectorAll('.status-btn');
      const sortSelect = document.getElementById('sort-select');
      const reportsGrid = document.getElementById('reports-grid');
      const reportCards = Array.from(document.querySelectorAll('.report-card'));
      const emptyState = document.getElementById('empty-state');
      const resultsCount = document.getElementById('results-count');
      const totalCards = reportCards.length;

      let activeFilter = 'all';
      let activeStatus = 'all';
      let searchQuery = '';
      let activeSort = 'newest';

      function syncUrlParams() {{
        const params = new URLSearchParams();
        if (searchQuery) params.set('q', searchQuery);
        if (activeFilter !== 'all') params.set('category', activeFilter);
        if (activeStatus !== 'all') params.set('status', activeStatus);
        if (activeSort !== 'newest') params.set('sort', activeSort);
        const query = params.toString();
        const nextUrl = query ? `${{window.location.pathname}}?${{query}}` : window.location.pathname;
        window.history.replaceState(null, '', nextUrl);
      }}

      function sortCards() {{
        const sorted = [...reportCards].sort((a, b) => {{
          if (activeSort === 'oldest') {{
            return Number(b.getAttribute('data-order')) - Number(a.getAttribute('data-order'));
          }}
          if (activeSort === 'most-failed') {{
            const diff = Number(b.getAttribute('data-failed')) - Number(a.getAttribute('data-failed'));
            return diff !== 0 ? diff : Number(a.getAttribute('data-order')) - Number(b.getAttribute('data-order'));
          }}
          if (activeSort === 'lowest-rate') {{
            const rateA = Number(a.getAttribute('data-rate'));
            const rateB = Number(b.getAttribute('data-rate'));
            const normA = rateA < 0 ? 999 : rateA;
            const normB = rateB < 0 ? 999 : rateB;
            const diff = normA - normB;
            return diff !== 0 ? diff : Number(a.getAttribute('data-order')) - Number(b.getAttribute('data-order'));
          }}
          return Number(a.getAttribute('data-order')) - Number(b.getAttribute('data-order'));
        }});
        sorted.forEach(card => reportsGrid.insertBefore(card, emptyState));
      }}

      function filterReports() {{
        let visibleCount = 0;

        reportCards.forEach(card => {{
          const cardCategory = card.getAttribute('data-category');
          const cardStatus = card.getAttribute('data-status');
          const cardSearch = card.getAttribute('data-search') || '';

          const matchesFilter = (activeFilter === 'all' || cardCategory === activeFilter);
          const matchesStatus = (activeStatus === 'all' || cardStatus === activeStatus);
          const matchesSearch = cardSearch.includes(searchQuery);

          if (matchesFilter && matchesStatus && matchesSearch) {{
            card.style.display = 'flex';
            visibleCount++;
          }} else {{
            card.style.display = 'none';
          }}
        }});

        resultsCount.textContent = `Showing ${{visibleCount}} of ${{totalCards}}`;
        emptyState.style.display = visibleCount === 0 ? 'block' : 'none';
        syncUrlParams();
      }}

      // Restore filters from URL if present
      (function initFromUrl() {{
        const params = new URLSearchParams(window.location.search);
        const q = params.get('q');
        const cat = params.get('category');
        const st = params.get('status');
        const sort = params.get('sort');

        if (q) {{
          searchQuery = q.toLowerCase().trim();
          searchInput.value = q;
        }}
        if (cat) {{
          const matchBtn = Array.from(filterButtons).find(b => b.getAttribute('data-filter') === cat);
          if (matchBtn) {{
            filterButtons.forEach(b => b.classList.remove('active'));
            matchBtn.classList.add('active');
            activeFilter = cat;
          }}
        }}
        if (st) {{
          const matchSt = Array.from(statusButtons).find(b => b.getAttribute('data-status') === st);
          if (matchSt) {{
            statusButtons.forEach(b => b.classList.remove('active'));
            matchSt.classList.add('active');
            activeStatus = st;
          }}
        }}
        if (sort && ['newest', 'oldest', 'most-failed', 'lowest-rate'].includes(sort)) {{
          activeSort = sort;
          sortSelect.value = sort;
          sortCards();
        }}
        filterReports();
      }})();

      searchInput.addEventListener('input', (e) => {{
        searchQuery = e.target.value.toLowerCase().trim();
        filterReports();
      }});

      filterButtons.forEach(btn => {{
        btn.addEventListener('click', () => {{
          filterButtons.forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          activeFilter = btn.getAttribute('data-filter');
          filterReports();
        }});
      }});

      statusButtons.forEach(btn => {{
        btn.addEventListener('click', () => {{
          statusButtons.forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          activeStatus = btn.getAttribute('data-status');
          filterReports();
        }});
      }});

      sortSelect.addEventListener('change', (e) => {{
        activeSort = e.target.value;
        sortCards();
        filterReports();
      }});
    </script>
  </body>
</html>"""

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"index.html regenerated with {len(sorted_groups)} report cards ({len(all_files)} total files).")


if __name__ == "__main__":
    generate_index()
