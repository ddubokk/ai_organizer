document.addEventListener('DOMContentLoaded', () => {
    let currentPlan = {};

    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn, .tab-content').forEach(el => el.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(btn.dataset.tab).classList.add('active');
            if (btn.dataset.tab === 'history' || btn.dataset.tab === 'logs') loadHistory();
        });
    });

    const notify = (msg, isErr = false) => {
        const n = document.getElementById('notification');
        n.textContent = msg;
        n.className = `notification ${isErr ? 'error' : 'success'}`;
        setTimeout(() => n.classList.add('hidden'), 3000);
    };

    document.getElementById('scanBtn').addEventListener('click', async () => {
        const target_dir = document.getElementById('targetDir').value;
        const res = await fetch('/api/scan', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({target_dir})
        });
        const data = await res.json();
        if (!res.ok) return notify(data.error || 'Ошибка сканирования', true);
        
        currentPlan = data.plan;
        document.getElementById('kpiTotalFiles').textContent = data.total_files;
        document.getElementById('kpiTotalSize').textContent = data.total_size_mb;
        document.getElementById('kpiTokens').textContent = data.tokens_used;
        
        const chart = document.getElementById('chartContainer');
        chart.innerHTML = '';
        const total = data.total_files || 0;
        const colors = [
            '#2989d8', '#20b2aa', '#10b981', '#f59e0b',
            '#ef4444', '#8b5cf6', '#ec4899', '#6366f1', '#14b8a6'
        ];

        const bar = document.createElement('div');
        bar.className = 'dist-bar';

        const legend = document.createElement('div');
        legend.className = 'dist-legend';

        const entries = Object.entries(data.statistics || {});
        entries.forEach(([folder, stat], idx) => {
            const color = colors[idx % colors.length];
            const pct = total > 0 ? ((stat.count / total) * 100).toFixed(1) : 0;

            const seg = document.createElement('div');
            seg.className = 'dist-segment';
            seg.style.width = `${pct}%`;
            seg.style.backgroundColor = color;
            seg.title = `${folder}: ${stat.count} файл(ов) (${pct}%)`;
            bar.appendChild(seg);

            const pill = document.createElement('div');
            pill.className = 'dist-pill';

            const dot = document.createElement('span');
            dot.className = 'dist-dot';
            dot.style.backgroundColor = color;

            const text = document.createElement('span');
            text.textContent = `${folder}: ${stat.count} файл(ов), ${stat.size_mb} МБ (${pct}%)`;

            pill.appendChild(dot);
            pill.appendChild(text);
            legend.appendChild(pill);
        });

        chart.appendChild(bar);
        chart.appendChild(legend);
        
        renderTable();
        document.getElementById('executeBtn').disabled = false;
        notify('Сканирование завершено успешно');
    });

    function renderTable(filter = '') {
        const tbody = document.querySelector('#planTable tbody');
        tbody.innerHTML = '';
        const baseFolders = [
            '01_Proekty_Osnastka',
            '02_CAD_i_Chertezhi',
            '03_Stali_i_Spravochniki',
            '04_Python_i_Ucheba',
            '05_Lichnoe_i_Dokymenty',
            '07_Prochee',
            'del/duplicates'
        ];
        const folders = Object.keys(currentPlan).reduce((acc, f) => {
            const tf = currentPlan[f].target_folder;
            if (tf && !acc.includes(tf)) acc.push(tf);
            return acc;
        }, [...baseFolders]);

        for (const [filename, info] of Object.entries(currentPlan)) {
            if (filter && !filename.toLowerCase().includes(filter.toLowerCase())) continue;
            const tr = document.createElement('tr');

            const tdFile = document.createElement('td');
            tdFile.textContent = filename;

            const tdFolder = document.createElement('td');
            const select = document.createElement('select');
            select.className = 'folder-sel';
            select.dataset.file = filename;
            folders.forEach(f => {
                const opt = document.createElement('option');
                opt.value = f;
                opt.textContent = f;
                if (f === info.target_folder) opt.selected = true;
                select.appendChild(opt);
            });
            tdFolder.appendChild(select);

            const tdRename = document.createElement('td');
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'name-inp';
            input.dataset.file = filename;
            input.value = info.suggested_rename || filename;
            tdRename.appendChild(input);

            const tdReason = document.createElement('td');
            tdReason.textContent = info.reason || '';

            tr.appendChild(tdFile);
            tr.appendChild(tdFolder);
            tr.appendChild(tdRename);
            tr.appendChild(tdReason);
            tbody.appendChild(tr);
        }

        tbody.querySelectorAll('.folder-sel').forEach(sel => {
            sel.addEventListener('change', e => currentPlan[e.target.dataset.file].target_folder = e.target.value);
        });
        tbody.querySelectorAll('.name-inp').forEach(inp => {
            inp.addEventListener('input', e => currentPlan[e.target.dataset.file].suggested_rename = e.target.value);
        });
    }

    document.getElementById('tableFilter').addEventListener('input', e => renderTable(e.target.value));

    document.getElementById('executeBtn').addEventListener('click', async () => {
        const target_dir = document.getElementById('targetDir').value;
        const apply_renames = document.getElementById('applyRenames').checked;
        const res = await fetch('/api/execute', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({target_dir, plan: currentPlan, apply_renames})
        });
        const data = await res.json();
        if (!res.ok) return notify(data.error || 'Ошибка выполнения', true);
        notify('Сортировка успешно применена!');
    });

    async function loadHistory() {
        const res = await fetch('/api/history');
        const data = await res.json();
        const tbody = document.querySelector('#historyTable tbody');
        tbody.innerHTML = '';
        
        const items = [...(data.undos || []).map(p => ({name: p, type: 'Откат'}))];
        if (items.length === 0) {
            tbody.innerHTML = '<tr><td colspan="3" class="text-center">Нет истории</td></tr>';
        } else {
            items.forEach(item => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${item.name}</td>
                    <td>${item.type}</td>
                    <td><button class="btn btn-sm btn-warning undo-btn" data-file="${item.name}">Откатить</button></td>
                `;
                tbody.appendChild(tr);
            });
            tbody.querySelectorAll('.undo-btn').forEach(btn => {
                btn.addEventListener('click', async e => {
                    const undo_file = e.target.dataset.file;
                    const r = await fetch('/api/undo', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({undo_file})
                    });
                    const d = await r.json();
                    if (!r.ok) return notify(d.error || 'Ошибка отката', true);
                    notify(`Успешно откачено файлов: ${d.restored_count}`);
                    loadHistory();
                });
            });
        }

        document.getElementById('logsContainer').textContent = (data.logs || []).join('\n');
    }
});
