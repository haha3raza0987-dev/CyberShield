// Страница жалоб: отправка жалобы и список недавних жалоб

// CATS (список категорий жалоб) приходит из шаблона report.html
var sel = document.getElementById('cat');
CATS.forEach(function (c) {
    var o = document.createElement('option');
    o.textContent = c;
    sel.appendChild(o);
});
var q = new URLSearchParams(location.search);
if (q.get('kind')) {
    document.getElementById('kind').value = q.get('kind');
}
if (q.get('value')) {
    document.getElementById('val').value = q.get('value');
}
var KN = { domain: '🌐 Сайт', phone: '📞 Номер', card: '💳 Карта' };
// Отправляет жалобу на /api/report
function send() {
    var m = document.getElementById('msg');
    fetch('/api/report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
            kind: document.getElementById('kind').value, value: document.getElementById('val').value,
            category: sel.value, comment: document.getElementById('com').value
        }) })
        .then(function (r) {
        return r.json();
    }).then(function (d) {
        if (d.error) {
            m.textContent = '⚠️ ' + d.error;
            return;
        }
        m.textContent = '✅ Спасибо! Жалоб на «' + d.display + '»: ' + d.count;
        document.getElementById('val').value = '';
        load();
    });
}
// Загружает публичный список жалоб
function load() {
    fetch('/api/reports/public').then(function (r) {
        return r.json();
    }).then(function (d) {
        var t = document.getElementById('pub');
        t.innerHTML = '';
        if (!d.length) {
            t.innerHTML = '<tr><td class="muted">Жалоб пока нет.</td></tr>';
            return;
        }
        d.forEach(function (x) {
            var tr = document.createElement('tr');
            [KN[x.kind], x.display, x.category, x.n + ' ×' + (x.conf ? ' ✅ подтверждено' : '')].forEach(function (v) {
                var td = document.createElement('td');
                td.textContent = v;
                tr.appendChild(td);
            });
            t.appendChild(tr);
        });
    });
}
load();
