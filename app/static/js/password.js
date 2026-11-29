// Проверка надёжности и генератор паролей (всё считается в браузере)

var COMMON = ["123456", "password", "qwerty", "111111", "123123", "12345678", "admin", "iloveyou", "000000", "1q2w3e4r", "qwerty123", "password1", "123456789", "12345", "1234", "йцукен", "qazwsx", "dragon", "monkey", "letmein", "welcome", "tajikistan", "khujand", "hujand", "душанбе", "худжанд", "точикистон", "admin123", "1234567890", "parol", "salom"];

function I(path, fallback) {
    var o = window.I18N || {}, parts = path.split('.'), v = o;
    for (var i = 0; i < parts.length; i++) {
        if (!v || typeof v !== 'object') return fallback;
        v = v[parts[i]];
    }
    return (v == null || v === '') ? fallback : v;
}

// Показать / скрыть пароль
function toggle() {
    var p = document.getElementById('pw');
    p.type = p.type === 'password' ? 'text' : 'password';
}

// Переводит секунды в понятное «сколько подбирать»
function fmtTime(s) {
    if (s < 1) return I('time.instant', 'мгновенно');
    if (s < 60) return Math.round(s) + ' ' + I('time.sec', 'сек');
    if (s < 3600) return Math.round(s / 60) + ' ' + I('time.min', 'мин');
    if (s < 86400) return Math.round(s / 3600) + ' ' + I('time.hr', 'ч');
    if (s < 31536000) return Math.round(s / 86400) + ' ' + I('time.day', 'дн');
    var y = s / 31536000;
    if (y < 1000) return Math.round(y) + ' ' + I('time.year', 'лет');
    if (y < 1e6) return I('time.thou', 'тысячи лет');
    return I('time.mill', 'миллионы лет и более');
}

// Оценка надёжности в битах + список замечаний
function entropy(p) {
    var pool = 0;
    if (/[a-z]/.test(p)) pool += 26;
    if (/[A-Z]/.test(p)) pool += 26;
    if (/\d/.test(p)) pool += 10;
    if (/[^A-Za-z0-9]/.test(p)) pool += 33;
    var bits = p.length * Math.log2(pool || 1);
    var notes = [], low = p.toLowerCase();
    if (COMMON.indexOf(low) >= 0) {
        bits = Math.min(bits, 10);
        notes.push(I('n.common', 'Это один из самых популярных паролей — взломают за секунды'));
    } else {
        COMMON.forEach(function (w) {
            if (w.length >= 5 && low.indexOf(w) >= 0) {
                bits -= 12;
                notes.push(I('n.word', 'Содержит распространённое слово') + ' «' + w + '»');
            }
        });
    }
    if (/(.)\1{2,}/.test(p)) {
        bits -= 10;
        notes.push(I('n.repeat', 'Повторяющиеся символы'));
    }
    if (/(0123|1234|2345|3456|4567|5678|6789|abcd|qwer|asdf|zxcv)/i.test(p)) {
        bits -= 12;
        notes.push(I('n.seq', 'Простая последовательность символов'));
    }
    if (/(19|20)\d\d/.test(p)) {
        bits -= 6;
        notes.push(I('n.year', 'Содержит год — его легко угадать'));
    }
    if (p.length < 8) notes.push(I('n.short8', 'Короче 8 символов — слишком мало'));
    else if (p.length < 12) notes.push(I('n.short12', 'Лучше 12 символов и больше'));
    if (!/[A-Z]/.test(p) || !/[a-z]/.test(p)) notes.push(I('n.case', 'Добавьте заглавные и строчные буквы'));
    if (!/\d/.test(p)) notes.push(I('n.digit', 'Добавьте цифры'));
    if (!/[^A-Za-z0-9]/.test(p)) notes.push(I('n.symbol', 'Добавьте символы вроде !@#'));
    return { bits: Math.max(0, bits), notes: notes };
}

// Обновляет шкалу и советы при вводе
function analyzePw() {
    var p = document.getElementById('pw').value,
        m = document.getElementById('mt'),
        lv = document.getElementById('lv'),
        ct = document.getElementById('ct'),
        nl = document.getElementById('notes');
    nl.innerHTML = '';
    if (!p) {
        m.style.width = '0';
        lv.textContent = '—';
        ct.textContent = '';
        return;
    }
    var r = entropy(p), b = r.bits, c, t;
    if (b < 28) { c = 'var(--bad)'; t = I('lvl.very_weak', 'Очень слабый'); }
    else if (b < 40) { c = 'var(--ora)'; t = I('lvl.weak', 'Слабый'); }
    else if (b < 60) { c = 'var(--warn)'; t = I('lvl.medium', 'Средний'); }
    else if (b < 80) { c = 'var(--lime)'; t = I('lvl.good', 'Хороший'); }
    else { c = 'var(--ok)'; t = I('lvl.excellent', 'Отличный'); }
    m.style.width = Math.min(100, b / 80 * 100) + '%';
    m.style.background = c;
    lv.textContent = t;
    lv.style.color = c;
    ct.textContent = I('crack', 'Подбор:') + ' ' + fmtTime(Math.pow(2, b) / 2 / 1e10) + ' (10 млрд попыток/сек)';
    r.notes.forEach(function (n) {
        var li = document.createElement('li');
        li.textContent = n;
        nl.appendChild(li);
    });
}

function chk(id) {
    return document.getElementById(id).checked;
}

function gen() {
    var len = +document.getElementById('len').value, set = 'abcdefghijkmnopqrstuvwxyz';
    if (chk('up')) set += 'ABCDEFGHJKLMNPQRSTUVWXYZ';
    if (chk('dg')) set += '23456789';
    if (chk('sy')) set += '!@#$%^&*-_=+?';
    var lim = Math.floor(256 / set.length) * set.length, out = '';
    while (out.length < len) {
        var a = new Uint8Array(len * 2);
        crypto.getRandomValues(a);
        for (var i = 0; i < a.length && out.length < len; i++) {
            if (a[i] < lim) out += set[a[i] % set.length];
        }
    }
    document.getElementById('gout').value = out;
    document.getElementById('pw').value = out;
    analyzePw();
}

function cp() {
    var g = document.getElementById('gout');
    if (!g.value) return;
    g.select();
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(g.value);
    } else {
        try { document.execCommand('copy'); } catch (x) { }
    }
}
gen();
