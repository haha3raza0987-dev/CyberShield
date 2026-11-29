// Админ-панель: вход, статистика, модерация жалоб

var timer = null;
// POST-запрос с JSON
function post(u, d) {
    return fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d || {}) });
}
// Вход по паролю
function login() {
    post('/api/login', { password: document.getElementById('pw').value })
        .then(function (r) {
        return r.json().then(function (j) {
            return { ok: r.ok, j: j };
        });
    })
        .then(function (x) {
        if (x.ok) {
            load();
        }
        else {
            document.getElementById('err').textContent = x.j.error || I18N.error;
        }
    });
}
// Выход
function logout() {
    post('/api/logout').then(function () {
        location.reload();
    });
}
// Демо-данные для показа жюри
function seed() {
    post('/api/admin/seed').then(load);
}
// Полная очистка статистики (с подтверждением)
// Резервная копия базы SQLite (хранятся последние 10)
function backup() {
    post('/api/admin/backup').then(function (r) {
        return r.json();
    }).then(function (d) {
        alert(d.error ? d.error : I18N.backupDone + d.file + '\n' + I18N.backupCount + d.count);
        load();
    });
}

// Проверка ключа и модели ИИ (может занять до минуты)
function aiTest() {
    alert(I18N.aiWait);
    post('/api/admin/ai-test').then(function (r) {
        return r.json();
    }).then(function (d) {
        alert((d.ok ? '✅ ' : '❌ ') + d.message);
        load();
    });
}

function resetAll() {
    if (confirm(I18N.resetQ)) {
        post('/api/admin/reset', { confirm: true }).then(load);
    }
}
// Рисует горизонтальные полосы-диаграмму
function bars(id, arr) {
    var el = document.getElementById(id);
    el.innerHTML = '';
    if (!arr.length) {
        el.innerHTML = '<span class="muted"></span>';
        el.firstChild.textContent = I18N.nodata;
        return;
    }
    var mx = Math.max.apply(null, arr.map(function (a) {
        return a[1];
    }));
    arr.forEach(function (a) {
        var d = document.createElement('div');
        d.className = 'bar';
        var s = document.createElement('span');
        s.textContent = a[0];
        s.style.flex = '1';
        var i = document.createElement('i');
        i.style.width = (a[1] / mx * 40) + '%';
        var e = document.createElement('em');
        e.textContent = a[1];
        d.appendChild(s);
        d.appendChild(i);
        d.appendChild(e);
        el.appendChild(d);
    });
}
var LV = { safe: I18N.safe, warn: I18N.warn, danger: I18N.danger };
var KN = { domain: I18N.kDomain, phone: I18N.kPhone, card: I18N.kCard };
var ST = { new: I18N.stNew, confirmed: I18N.stConfirmed, rejected: I18N.stRejected };
// Модерация жалобы: confirm / reject / delete
function mod(id, a) {
    post('/api/admin/report', { id: id, action: a }).then(load);
}
// Круговая диаграмма уровней опасности
function renderDonut(l, total) {
    var d = l.danger || 0, w = l.warn || 0, s = l.safe || 0, t = d + w + s || 1;
    var a = d / t * 360, b = a + w / t * 360;
    document.getElementById('donut').style.background = 'conic-gradient(var(--bad) 0 ' + a + 'deg,var(--warn) ' + a + 'deg ' + b + 'deg,var(--ok) ' + b + 'deg 360deg)';
    if (!total) {
        document.getElementById('donut').style.background = 'var(--track)';
    }
    document.getElementById('dtot').textContent = total;
    document.getElementById('legend').innerHTML = '<div class="bar"><span style="color:var(--bad)">● ' + LV.danger + '</span><em>' + d + '</em></div>' +
        '<div class="bar"><span style="color:var(--warn)">● ' + LV.warn + '</span><em>' + w + '</em></div>' +
        '<div class="bar"><span style="color:var(--ok)">● ' + LV.safe + '</span><em>' + s + '</em></div>';
}
// Загружает /api/stats и перерисовывает панель (раз в 5 сек)
function load() {
    fetch('/api/stats').then(function (r) {
        if (r.status == 401) {
            throw 0;
        }
        return r.json();
    }).then(function (d) {
        document.getElementById('login').classList.add('hide');
        document.getElementById('panel').classList.remove('hide');
        var l = d.levels;
        var sec = document.getElementById('sec');
        sec.innerHTML = '';
        d.security.forEach(function (x) {
            var p = document.createElement('div');
            p.className = x.ok ? 'okline' : 'alert';
            p.textContent = (x.ok ? '✅ ' : '⚠️ ') + x.text;
            sec.appendChild(p);
        });
        document.getElementById('kpi').innerHTML =
            '<div class="stat"><b>' + d.total + '</b><span>' + I18N.kpiTotal + '</span></div>' +
                '<div class="stat"><b style="color:var(--bad)">' + (l.danger || 0) + '</b><span>' + I18N.kpiDanger + '</span></div>' +
                '<div class="stat"><b>' + d.reports.length + '</b><span>' + I18N.kpiReports + '</span></div>' +
                '<div class="stat"><b style="color:var(--warn)">' + d.pending + '</b><span>' + I18N.kpiPending + '</span></div>' +
                '<div class="stat"><b>' + d.players + '</b><span>' + I18N.kpiPlayers + '</span></div>';
        renderDonut(l, d.total);
        bars('top', d.top_reasons);
        bars('dom', d.bad_domains.map(function (x) {
            return [x.domain, x.n];
        }));
        bars('days', d.days.map(function (x) {
            return [x.d, x.n];
        }));
        document.getElementById('pend').textContent = d.pending ? d.pending + I18N.newN : '';
        var rt = document.getElementById('reps');
        rt.innerHTML = '<tr><th>' + I18N.thWhat + '</th><th>' + I18N.thValue + '</th><th>' + I18N.thType + '</th><th>' + I18N.thStatus + '</th><th></th></tr>';
        d.reports.forEach(function (r) {
            var tr = document.createElement('tr');
            [KN[r.kind], r.display, r.category, ST[r.status]].forEach(function (v) {
                var td = document.createElement('td');
                td.textContent = v;
                tr.appendChild(td);
            });
            var td = document.createElement('td');
            td.style.whiteSpace = 'nowrap';
            [['✔', 'confirm'], ['✖', 'reject'], ['🗑', 'delete']].forEach(function (b) {
                var bt = document.createElement('button');
                bt.className = 'ghost sm';
                bt.textContent = b[0];
                bt.style.marginRight = '4px';
                bt.onclick = function () {
                    mod(r.id, b[1]);
                };
                td.appendChild(bt);
            });
            tr.appendChild(td);
            rt.appendChild(tr);
        });
        var t = document.getElementById('last');
        t.innerHTML = '<tr><th>' + I18N.thTime + '</th><th>' + I18N.thType + '</th><th>' + I18N.thScore + '</th><th>' + I18N.thLevel + '</th><th>' + I18N.thDomain + '</th></tr>';
        d.last.forEach(function (r) {
            var tr = document.createElement('tr');
            [new Date(r.ts * 1000).toLocaleString(I18N.locale), r.kind, r.score, LV[r.level], r.domain || '—'].forEach(function (v) {
                var td = document.createElement('td');
                td.textContent = v;
                tr.appendChild(td);
            });
            t.appendChild(tr);
        });
        if (!timer) {
            timer = setInterval(load, 5000);
        }
    }).catch(function () { });
}
load();
