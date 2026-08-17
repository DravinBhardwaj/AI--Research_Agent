import re

with open('new_ui.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Replace metrics
html = html.replace('1,248', '$total')
html = html.replace('42', '$mcp_yes')
html = html.replace('+12%', '$build_yes')
html = html.replace('156', '$self_serve_yes')
html = html.replace('94%', '${avg_conf}%')

# Replace table body
tbody_regex = r'<tbody[^>]*>(.*?)</tbody>'
tbody_match = re.search(tbody_regex, html, re.DOTALL)
if tbody_match:
    old_tbody = tbody_match.group(0)
    new_tbody = '<tbody class="divide-y divide-outline-variant" id="results-tbody"></tbody>'
    html = html.replace(old_tbody, new_tbody)

# Also there's a Sidebar list 'ul'
sidebar_regex = r'<ul class="space-y-1 mt-6">(.*?)</ul>'
sidebar_match = re.search(sidebar_regex, html, re.DOTALL)
if sidebar_match:
    old_sidebar = sidebar_match.group(0)
    new_sidebar = '<ul class="space-y-1 mt-6" id="sidebar-queue"></ul>'
    html = html.replace(old_sidebar, new_sidebar)

# Add a terminal for logs at the bottom
terminal_html = """
<div id="workflow-drawer" class="fixed bottom-0 left-64 right-0 bg-surface-container-low border-t border-outline-variant p-4 transition-all transform translate-y-8 opacity-0 pointer-events-none z-50">
    <div class="flex justify-between items-center mb-2">
        <h3 class="font-label-md text-on-surface" id="running-company-title">Running...</h3>
        <button onclick="closeDrawer()" class="text-on-surface-variant hover:text-on-surface"><span class="material-symbols-outlined">close</span></button>
    </div>
    <div id="terminal-log" class="h-48 overflow-y-auto font-code-sm text-xs text-on-surface-variant bg-surface-container-lowest p-4 rounded-lg border border-outline-variant">
    </div>
</div>
"""

js_code = """
<script>
    const offlineResults = $results_json;
    const offlineAnalysis = $analysis_json;
    let results = offlineResults || [];
    let csvCompanies = [];

    const isLive = window.location.protocol.startsWith('http');
    let currentEventSource = null;

    async function init() {
        if (isLive) {
            await loadData();
            await loadCompaniesList();
        }
        renderDashboard();
    }

    async function loadData() {
        try {
            const res = await fetch('/api/results');
            if (res.ok) {
                const data = await res.json();
                results = data.results || [];
            }
        } catch (e) { console.error('Failed to load data', e); }
    }

    async function loadCompaniesList() {
        try {
            const res = await fetch('/api/companies');
            if (res.ok) {
                csvCompanies = await res.json();
            }
        } catch (e) {}
    }

    function renderDashboard() {
        renderTable(results);
        renderSidebar(csvCompanies);
    }

    function renderTable(data) {
        const tbody = document.getElementById('results-tbody');
        if (!tbody) return;
        
        tbody.innerHTML = data.map(c => {
            const name = c.app_name || c.name || 'Unknown';
            const init = name.substring(0, 2).toUpperCase();
            const conf = c.confidence_score ? (c.confidence_score * 100).toFixed(0) : 0;
            return `
            <tr class="hover:bg-surface transition-colors cursor-pointer group">
                <td class="px-8 py-6">
                    <div class="flex items-center gap-3">
                        <div class="w-10 h-10 rounded-lg bg-surface-container flex items-center justify-center font-bold text-primary border border-outline-variant">${init}</div>
                        <div>
                            <p class="font-label-md text-on-surface font-semibold">${name}</p>
                            <p class="text-xs text-on-surface-variant">${c.website || '--'}</p>
                        </div>
                    </div>
                </td>
                <td class="px-8 py-6"><span class="text-label-sm ${c.mcp_available ? 'text-primary bg-primary/10' : 'text-on-surface-variant bg-surface-container'} px-3 py-1.5 rounded-full font-medium border border-outline-variant">${c.mcp_available ? 'Yes' : 'No'}</span></td>
                <td class="px-8 py-6"><span class="text-label-sm ${c.buildability === 'Yes' ? 'text-green-600 bg-green-50' : 'text-error bg-error-container/20'} px-3 py-1.5 rounded-full font-medium border border-outline-variant">${c.buildability || 'Unknown'}</span></td>
                <td class="px-8 py-6 text-body-sm text-on-surface-variant max-w-[200px] truncate">${c.auth_method || '--'}</td>
                <td class="px-8 py-6 font-code-sm text-on-surface-variant">${conf}%</td>
            </tr>`;
        }).join('');
    }

    function renderSidebar(companies) {
        const ul = document.getElementById('sidebar-queue');
        if (!ul) return;
        ul.innerHTML = companies.map(c => {
            const name = c.app || c.App || c.name || 'Unknown';
            return `
            <li>
                <a href="#" onclick="runResearch('${name}')" class="flex items-center gap-3 px-4 py-2.5 rounded-lg text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors group cursor-pointer">
                    <span class="material-symbols-outlined text-[20px] text-on-surface-variant/50 group-hover:text-primary transition-colors">play_circle</span>
                    <span class="font-label-md">${name}</span>
                </a>
            </li>`;
        }).join('');
    }
    
    function closeDrawer() {
        const drawer = document.getElementById('workflow-drawer');
        if(drawer) {
            drawer.classList.remove('opacity-100', 'translate-y-0');
            drawer.classList.add('opacity-0', 'pointer-events-none', 'translate-y-8');
        }
    }

    function runResearch(companyName) {
        if (currentEventSource) { alert("Already running!"); return; }
        
        const drawer = document.getElementById('workflow-drawer');
        if(drawer) {
            drawer.classList.remove('opacity-0', 'pointer-events-none', 'translate-y-8');
            drawer.classList.add('opacity-100', 'translate-y-0');
        }
        
        const title = document.getElementById('running-company-title');
        if(title) title.innerText = 'Researching: ' + companyName;
        
        const logContainer = document.getElementById('terminal-log');
        if(logContainer) logContainer.innerHTML = `<div class="text-primary">[System] Connecting to server to run research on ${companyName}...</div>`;
        
        currentEventSource = new EventSource('/api/research/' + encodeURIComponent(companyName));
        currentEventSource.addEventListener('status', e => {
            const data = JSON.parse(e.data);
            if (data.status === 'completed' || data.status === 'failed' || data.status === 'skipped') {
                if(logContainer) logContainer.innerHTML += `<div class="text-on-surface mt-2 font-bold">[System] Finished: ${data.status.toUpperCase()}</div>`;
                if(logContainer) logContainer.scrollTop = logContainer.scrollHeight;
                currentEventSource.close();
                currentEventSource = null;
                setTimeout(async () => { await loadData(); await loadCompaniesList(); renderDashboard(); }, 1000);
            }
        });
        currentEventSource.addEventListener('node_start', e => {
            const data = JSON.parse(e.data);
            if(logContainer) logContainer.innerHTML += `<div class="text-primary mt-1">-> Starting ${data.node}...</div>`;
            if(logContainer) logContainer.scrollTop = logContainer.scrollHeight;
        });
        currentEventSource.addEventListener('log', e => {
            const data = JSON.parse(e.data);
            if(logContainer) logContainer.innerHTML += `<div class="flex gap-2"><span>${data.message.replace(/\\n/g, '<br>')}</span></div>`;
            if(logContainer) logContainer.scrollTop = logContainer.scrollHeight;
        });
        currentEventSource.onerror = err => {
            if(logContainer) logContainer.innerHTML += `<div class="text-error mt-2">[Error] Connection lost.</div>`;
            if(logContainer) logContainer.scrollTop = logContainer.scrollHeight;
            if (currentEventSource) { currentEventSource.close(); currentEventSource = null; }
        };
    }

    window.addEventListener('DOMContentLoaded', init);
</script>
"""

html = html.replace('</body>', terminal_html + '\n' + js_code + '\n</body>')

with open('frontend/template.html', 'w', encoding='utf-8') as f:
    f.write(html)
print('Successfully generated frontend/template.html')
