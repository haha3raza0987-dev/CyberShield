// Тренажёр «Распознай мошенника»: вопросы, ответы, рейтинг

var Q = [], i = 0, score = 0, name = '';
// Начало игры: получаем 10 случайных вопросов
function begin() {
    name = document.getElementById('nick').value || I18N.anon;
    fetch('/api/quiz').then(function (r) {
        return r.json();
    }).then(function (d) {
        Q = d;
        i = 0;
        score = 0;
        document.getElementById('start').classList.add('hide');
        document.getElementById('end').classList.add('hide');
        document.getElementById('play').classList.remove('hide');
        show();
    });
}
// Показывает текущий вопрос
function show() {
    document.getElementById('prog').textContent = I18N.q + (i + 1) + I18N.of + Q.length + I18N.points + score;
    document.getElementById('qtext').textContent = Q[i].q;
    document.getElementById('fb').classList.add('hide');
    document.getElementById('next').classList.add('hide');
    document.getElementById('opts').classList.remove('hide');
}
// Отправляет ответ на проверку и показывает разбор
function ans(s) {
    fetch('/api/quiz/answer', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: Q[i].id, scam: s }) })
        .then(function (r) {
        return r.json();
    }).then(function (d) {
        if (d.correct)
            score++;
        var f = document.getElementById('fb');
        f.classList.remove('hide');
        f.innerHTML = '';
        var b = document.createElement('span');
        b.className = 'badge ' + (d.correct ? 'safe' : 'danger');
        b.textContent = d.correct ? I18N.right : I18N.wrong;
        f.appendChild(b);
        var p = document.createElement('p');
        p.textContent = (d.scam ? I18N.isScam : I18N.isSafe) + d.why;
        f.appendChild(p);
        document.getElementById('opts').classList.add('hide');
        var n = document.getElementById('next');
        n.classList.remove('hide');
        n.textContent = (i == Q.length - 1) ? I18N.result : I18N.next;
    });
}
// Следующий вопрос или финал
function nextQ() {
    i++;
    if (i >= Q.length) {
        finish();
    }
    else {
        show();
    }
}
// Итог игры, отправка результата, кнопка сертификата
function finish() {
    document.getElementById('play').classList.add('hide');
    var e = document.getElementById('end');
    e.classList.remove('hide');
    var t = score >= 9 ? I18N.t9 : score >= 7 ? I18N.t7 : score >= 5 ? I18N.t5 : I18N.t0;
    e.innerHTML = '<h2 style="margin-top:0">' + I18N.yourResult + score + ' / ' + Q.length + '</h2><p></p><div class="row" id="eb"></div>';
    e.querySelector('p').textContent = t;
    fetch('/api/quiz/score', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: name, score: score }) })
        .then(function (r) {
        return r.json();
    }).then(function (d) {
        var eb = document.getElementById('eb');
        if (d.cert) {
            var a = document.createElement('a');
            a.href = '/certificate/' + d.id;
            a.target = '_blank';
            a.innerHTML = '<button></button>';
            a.firstChild.textContent = I18N.cert;
            eb.appendChild(a);
        }
        var b = document.createElement('button');
        b.className = 'ghost';
        b.textContent = I18N.again;
        b.onclick = function () {
            location.reload();
        };
        eb.appendChild(b);
        loadLb();
    });
}
// Таблица лучших результатов
function loadLb() {
    fetch('/api/leaderboard').then(function (r) {
        return r.json();
    }).then(function (d) {
        var t = document.getElementById('lb');
        t.innerHTML = '';
        if (!d.length) {
            t.innerHTML = '<tr><td class="muted"></td></tr>';
            t.querySelector('td').textContent = I18N.nobody;
            return;
        }
        d.forEach(function (x, k) {
            var tr = document.createElement('tr');
            [(k + 1) + '.', x.name, x.score + ' / 10'].forEach(function (v) {
                var td = document.createElement('td');
                td.textContent = v;
                tr.appendChild(td);
            });
            t.appendChild(tr);
        });
    });
}
loadLb();
