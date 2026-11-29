// Страница SOS: таймер, чек-лист шагов, заявление в банк
// Общие функции copyText и setTel лежат в common.js

// Тексты шагов берутся из переводов (I18N), язык выбирается на сервере
var ST = [1, 2, 3, 4, 5, 6, 7].map(function (n) {
    return [I18N['s' + n + 't'], I18N['s' + n + 'd']];
});
var t0 = null, tk = null, dn = {};
// Чтение из localStorage (префикс ks_)
function sg(k, d) {
    try {
        var v = localStorage.getItem('ks_' + k);
        return v === null ? d : JSON.parse(v);
    }
    catch (e) {
        return d;
    }
}
// Запись в localStorage
function ss(k, v) {
    try {
        localStorage.setItem('ks_' + k, JSON.stringify(v));
    }
    catch (e) { }
}
// Секунды -> mm:ss
function fm(s) {
    return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
}
// Обновляет таймер
function tick() {
    document.getElementById('tm').textContent = fm(Math.floor((Date.now() - t0) / 1000));
}
// Запускает таймер
function run() {
    clearInterval(tk);
    document.getElementById('tm').style.color = 'var(--bad)';
    tick();
    tk = setInterval(tick, 500);
}
// Кнопка «Меня обманули»
function startSos() {
    t0 = Date.now();
    ss('t0', t0);
    dn = {};
    ss('dn', dn);
    run();
    steps();
}
// Сброс таймера и шагов
function resetSos() {
    clearInterval(tk);
    t0 = null;
    dn = {};
    ss('t0', null);
    ss('dn', {});
    var tm = document.getElementById('tm');
    tm.textContent = '00:00';
    tm.style.color = '';
    steps();
}
// Рисует чек-лист шагов
function steps() {
    var b = document.getElementById('steps');
    b.innerHTML = '';
    ST.forEach(function (s, i) {
        var l = document.createElement('label');
        l.style.cssText = 'display:flex;gap:10px;align-items:flex-start;padding:10px;margin:8px 0;border:1px solid ' + (dn[i] != null ? 'var(--ok)' : 'var(--line)') + ';border-radius:12px;cursor:pointer';
        var c = document.createElement('input');
        c.type = 'checkbox';
        c.style.cssText = 'width:22px;height:22px;flex:none;margin-top:2px';
        c.checked = dn[i] != null;
        var d = document.createElement('div');
        var bb = document.createElement('b');
        bb.textContent = (i + 1) + '. ' + s[0];
        var sm = document.createElement('div');
        sm.className = 'muted';
        sm.style.fontSize = '14px';
        sm.textContent = s[1];
        d.appendChild(bb);
        d.appendChild(sm);
        if (dn[i] != null) {
            var tt = document.createElement('div');
            tt.className = 'okline';
            tt.style.fontSize = '13px';
            tt.textContent = dn[i] >= 0 ? I18N.doneAt + fm(dn[i]) : I18N.done;
            d.appendChild(tt);
        }
        c.onchange = function () {
            if (c.checked) {
                dn[i] = t0 ? Math.floor((Date.now() - t0) / 1000) : -1;
            }
            else {
                delete dn[i];
            }
            ss('dn', dn);
            steps();
        };
        l.appendChild(c);
        l.appendChild(d);
        b.appendChild(l);
    });
}
// Сохраняет телефон банка и обновляет ссылку tel:
function saveBank() {
    var v = document.getElementById('bt').value;
    ss('bank', v);
    setTel(document.getElementById('bc'), v);
}
// Собирает текст заявления в банк
function buildClaim() {
    var a = document.getElementById('am').value.trim() || '____';
    var loc = (window.SITE_LANG === 'tg') ? 'tg-TJ' : 'ru-RU';
    document.getElementById('sm').textContent = I18N.claimTitle + '\n'
        + I18N.claimDate + new Date().toLocaleString(loc) + '\n\n'
        + I18N.claimBody1 + a + I18N.claimBody2 + '\n'
        + I18N.claimBody3 + '\n'
        + I18N.claimBody4 + '\n\n' + I18N.claimName + '\n' + I18N.claimPhone;
}
document.getElementById('bt').value = sg('bank', '');
setTel(document.getElementById('bc'), document.getElementById('bt').value);
t0 = sg('t0', null);
dn = sg('dn', {});
if (t0)
    run();
steps();
buildClaim();
