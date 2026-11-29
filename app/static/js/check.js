// Страница проверки ссылки / SMS: отправка на /api/check и показ результата

var EX = ["Ваша карта заблокирована! Срочно подтвердите данные: http://alif-bank-secure.top/login",
    "Поздравляем! Вы выиграли смартфон. Оплатите доставку 80 сомони: bit.ly/prize-tj",
    "Это я, мама, попала в беду, сменила номер. Срочно переведи 700 сомони на карту 4111 1111 1111 1111.",
    "Срочно обновите приложение банка: http://bank-update.click/app/bank_update.apk",
    "Здравствуйте! Собрание в школе завтра в 18:00. Ссылка на сайт школы: https://google.com"];
var COL = { safe: 'var(--ok)', warn: 'var(--warn)', danger: 'var(--bad)' };
var LBL = { safe: '✅ Скорее безопасно', warn: '⚠️ Подозрительно', danger: '🚨 Опасно — вероятно, мошенничество' };
var SH = { safe: 'безопасно', warn: 'подозрительно', danger: 'опасно' };
var last = null;
// Подставляет пример из массива EX и сразу проверяет
function ex(i) {
    document.getElementById('inp').value = EX[i];
    check();
}
// Очищает поле и прячет результат
function clearAll() {
    document.getElementById('inp').value = '';
    document.getElementById('out').classList.add('hide');
}
// Заполняет список <ul> строками из массива
function fill(id, arr) {
    var u = document.getElementById(id);
    u.innerHTML = '';
    arr.forEach(function (t) {
        var li = document.createElement('li');
        li.textContent = t;
        u.appendChild(li);
    });
}
// Маленькая метка (домен, телефон, карта)
function tag(t) {
    var s = document.createElement('span');
    s.className = 'tag';
    s.textContent = t;
    return s;
}
// ГЛАВНАЯ ФУНКЦИЯ: отправляет текст на сервер и рисует шкалу, причины и советы
function check() {
    var t = document.getElementById('inp').value;
    // живая проверка сайта занимает пару секунд: показываем, что идёт работа
    var btn = document.getElementById('chk-btn'), label = btn.textContent;
    btn.disabled = true;
    btn.textContent = '⏳ Проверяем сайт…';
    fetch('/api/check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: t }) })
        .then(function (r) {
        return r.json();
    }).then(function (d) {
        if (d.error) {
            alert(d.error);
            return;
        }
        last = d;
        var c = COL[d.level];
        document.getElementById('out').classList.remove('hide');
        document.getElementById('gauge').style.background = 'conic-gradient(' + c + ' ' + (d.score * 3.6) + 'deg,var(--track) 0)';
        document.getElementById('sc').textContent = d.score;
        document.getElementById('sc').style.color = c;
        var b = document.getElementById('badge');
        b.textContent = LBL[d.level];
        b.className = 'badge ' + d.level;
        var e = document.getElementById('ents');
        e.innerHTML = '';
        d.entities.domains.forEach(function (x) {
            e.appendChild(tag('🌐 ' + x));
        });
        d.entities.phones.forEach(function (x) {
            e.appendChild(tag('📞 ' + x));
        });
        d.entities.cards.forEach(function (x) {
            e.appendChild(tag('💳 ' + x));
        });
        fill('reasons', d.reasons.length ? d.reasons.map(function (r) {
            return r.title + ' (+' + r.weight + ')';
        }) : ['Подозрительных признаков не найдено']);
        fill('advice', d.advice);
        renderBreakdown(d);
        var rp = document.getElementById('rep');
        if (d.hint) {
            rp.href = '/report?kind=' + d.hint.kind + '&value=' + encodeURIComponent(d.hint.value);
            rp.classList.remove('hide');
        }
        else {
            rp.classList.add('hide');
        }
        saveHist(t, d);
        loadPub();
        document.getElementById('out').scrollIntoView({ behavior: 'smooth' });
    })
        .catch(function () {
        alert('Нет связи с сервером. Попробуйте ещё раз.');
    })
        .then(function () {
        btn.disabled = false;
        btn.textContent = label;
    });
}
// Копирует краткий отчёт в буфер обмена
function copyReport() {
    if (!last)
        return;
    var s = 'КиберЧаха Худжанд: оценка риска ' + last.score + '/100 (' + SH[last.level] + ').\nПричины: ' +
        (last.reasons.map(function (r) {
            return r.title;
        }).join('; ') || 'нет') + '\nСовет: ' + last.advice[0];
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(s);
        alert('Отчёт скопирован');
    }
    else {
        var ta = document.createElement('textarea');
        ta.value = s;
        document.body.appendChild(ta);
        ta.select();
        try {
            document.execCommand('copy');
            alert('Отчёт скопирован');
        }
        catch (x) { }
        document.body.removeChild(ta);
    }
}
// История проверок хранится только в браузере (localStorage)
function getHist() {
    try {
        return JSON.parse(localStorage.getItem('cs_hist') || '[]');
    }
    catch (x) {
        return [];
    }
}
// Добавляет проверку в историю (последние 6)
function saveHist(t, d) {
    try {
        var h = getHist();
        h.unshift({ x: t.slice(0, 45), s: d.score, l: d.level, t: Date.now() });
        localStorage.setItem('cs_hist', JSON.stringify(h.slice(0, 30)));
    }
    catch (x) { }
    showHist();
}
// Стирает историю
function clearHist() {
    try {
        localStorage.removeItem('cs_hist');
    }
    catch (x) { }
    showHist();
}
// Рисует таблицу истории
// Рисует историю с учётом фильтра (уровень) и поиска по тексту
function showHist() {
    var all = getHist(), box = document.getElementById('histbox'), t = document.getElementById('hist');
    if (!all.length) {
        box.classList.add('hide');
        return;
    }
    box.classList.remove('hide');
    var level = document.getElementById('hfilter').value;
    var q = document.getElementById('hq').value.trim().toLowerCase();
    var h = all.filter(function (r) {
        return (level === 'all' || r.l === level) && (!q || r.x.toLowerCase().indexOf(q) !== -1);
    });
    t.innerHTML = '';
    if (!h.length) {
        var tr0 = document.createElement('tr'), td0 = document.createElement('td');
        td0.textContent = 'Ничего не найдено. Измените фильтр.';
        tr0.appendChild(td0);
        t.appendChild(tr0);
        return;
    }
    h.forEach(function (r) {
        var tr = document.createElement('tr');
        [new Date(r.t).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }), r.x, r.s + ' — ' + SH[r.l]].forEach(function (v) {
            var td = document.createElement('td');
            td.textContent = v;
            tr.appendChild(td);
        });
        t.appendChild(tr);
    });
}

// Подробный отчёт: показывает, из чего сложилась оценка
function renderBreakdown(d) {
    var b = d.breakdown, el = document.getElementById('bd');
    if (!b) {
        el.textContent = '';
        return;
    }
    var sum = b.url + b.text + b.entities + b.combo;
    el.textContent = 'Как посчитано: ссылки +' + b.url + ' · текст +' + b.text + ' · телефоны и карты +' + b.entities +
        ' · бонус за схему +' + b.combo + ' = ' + sum + (sum > 100 ? ' (итог ограничен 100)' : '') + '. Уровни: до 24 безопасно, 25–54 подозрительно, 55+ опасно.';
}

// Текст подробного отчёта (сам текст сообщения в отчёт не попадает)
function reportText() {
    var L = ['ОТЧЁТ КиберЧаха Худжанд', 'Дата: ' + new Date().toLocaleString('ru-RU'), '',
        'Оценка риска: ' + last.score + ' из 100 (' + SH[last.level] + ')', ''];
    if (last.breakdown) {
        L.push('Как посчитано: ссылки +' + last.breakdown.url + ', текст +' + last.breakdown.text +
            ', телефоны и карты +' + last.breakdown.entities + ', бонус за схему +' + last.breakdown.combo, '');
    }
    L.push('Найденные признаки:');
    if (!last.reasons.length)
        L.push('  • признаков обмана не найдено');
    last.reasons.forEach(function (r) {
        L.push('  • ' + r.title + ' (+' + r.weight + ')');
    });
    var e = last.entities || {};
    if ((e.domains || []).length)
        L.push('', 'Сайты: ' + e.domains.join(', '));
    if ((e.phones || []).length)
        L.push('Телефоны: ' + e.phones.join(', '));
    if ((e.cards || []).length)
        L.push('Карты (маска): ' + e.cards.join(', '));
    L.push('', 'Что делать:');
    last.advice.forEach(function (a) {
        L.push('  • ' + a);
    });
    L.push('', 'Оценка носит рекомендательный характер и не является гарантией безопасности.');
    return L.join('\r\n');
}

// Кнопка «Скачать отчёт (.txt)»
function downloadReport() {
    if (!last)
        return;
    var blob = new Blob(['\ufeff' + reportText()], { type: 'text/plain;charset=utf-8' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'otchet_kiberchaha_' + new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '') + '.txt';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

function loadPub() {
    fetch('/api/public').then(function (r) {
        return r.json();
    }).then(function (d) {
        document.getElementById('pub').innerHTML = '<div class="stat"><b>' + d.total + '</b><span>проверок выполнено</span></div>' +
            '<div class="stat"><b>' + d.danger + '</b><span>угроз обнаружено</span></div>' +
            '<div class="stat"><b>' + d.reports + '</b><span>жалоб от жителей</span></div>';
    });
}
loadPub();
showHist();
var _q = new URLSearchParams(location.search).get('t');
if (_q) {
    document.getElementById('inp').value = _q.slice(0, 3000);
    check();
}
