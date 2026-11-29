// Семейная защита: кодовое слово, контакт для проверки, памятка
// Общие функции copyText и setTel лежат в common.js

var W1 = ['Синий', 'Тихий', 'Горный', 'Золотой', 'Зимний', 'Быстрый', 'Мудрый', 'Старый', 'Яркий', 'Ночной', 'Тёплый', 'Весёлый'];
var W2 = ['арбуз', 'чайник', 'барс', 'мост', 'тандыр', 'орех', 'ветер', 'самовар', 'журавль', 'абрикос', 'анор', 'дутар'];
var lang = (window.SITE_LANG === 'tg') ? 'tj' : 'ru';
// Чтение из localStorage (префикс kf_)
function sg(k, d) {
    try {
        var v = localStorage.getItem('kf_' + k);
        return v === null ? d : JSON.parse(v);
    }
    catch (e) {
        return d;
    }
}
// Запись в localStorage
function ss(k, v) {
    try {
        localStorage.setItem('kf_' + k, JSON.stringify(v));
    }
    catch (e) { }
}
// Безопасное случайное число 0..n-1
function rnd(n) {
    var a = new Uint32Array(1);
    crypto.getRandomValues(a);
    return a[0] % n;
}
// Генерирует кодовое слово семьи
function genWord() {
    var w = W1[rnd(W1.length)] + ' ' + W2[rnd(W2.length)];
    document.getElementById('cw').textContent = w;
    ss('cw', w);
    memo();
}
// Собирает текст памятки на выбранном языке
function memo() {
    var w = document.getElementById('cw').textContent;
    var t = lang === 'ru'
        ? 'Мама/папа, 4 правила:\n\n1) Код из SMS никому не называем, даже «сотруднику банка».\n2) Файлы .apk и ссылки от знакомых не открываем.\n3) Звонят «из банка»: кладём трубку и сами звоним по номеру с карты.\n4) Если «я» прошу денег, спроси кодовое слово: «' + w + '».\n\nСомневаешься — сначала позвони мне.'
        : 'Модар/падар, 4 қоида:\n\n1) Рамзи SMS-ро ба ҳеҷ кас намегӯем, ҳатто ба «корманди бонк».\n2) Файлҳои .apk ва истинодҳои шиносонро намекушоем.\n3) Агар «аз бонк» занг зананд, гӯшакро мегузорем ва худамон ба рақами рӯи корт занг мезанем.\n4) Агар «ман» пул талаб кунам, калимаи рамзиро пурс: «' + w + '».\n\nШубҳа дошта бошӣ, аввал ба ман занг зан.';
    document.getElementById('ft').textContent = t;
}
// Переключение русский / тоҷикӣ
function setLang(l) {
    lang = l;
    document.getElementById('lru').className = l === 'ru' ? 'sm' : 'ghost sm';
    document.getElementById('ltj').className = l === 'tj' ? 'sm' : 'ghost sm';
    memo();
}
// Поделиться памяткой (или скопировать)
function shareMemo(btn) {
    var t = document.getElementById('ft').textContent;
    if (navigator.share) {
        navigator.share({ text: t }).catch(function () { });
    }
    else {
        copyText('ft', btn);
    }
}
// Сохраняет имя и телефон близкого
function saveRel(btn) {
    var n = document.getElementById('rel').value, p = document.getElementById('rt').value;
    ss('rel', n);
    ss('rt', p);
    setTel(document.getElementById('rc'), p);
    var o = btn.textContent;
    btn.textContent = (window.SITE_LANG === 'tg') ? 'Нигоҳ дошта шуд' : 'Сохранено';
    setTimeout(function () {
        btn.textContent = o;
    }, 1200);
}
document.getElementById('rel').value = sg('rel', '');
document.getElementById('rt').value = sg('rt', '');
setTel(document.getElementById('rc'), document.getElementById('rt').value);
document.getElementById('cw').textContent = sg('cw', '—');
// синхронизируем кнопки памятки с языком сайта
document.getElementById('lru').className = lang === 'ru' ? 'sm' : 'ghost sm';
document.getElementById('ltj').className = lang === 'tj' ? 'sm' : 'ghost sm';
if (document.getElementById('cw').textContent === '—') {
    genWord();
}
else {
    memo();
}
