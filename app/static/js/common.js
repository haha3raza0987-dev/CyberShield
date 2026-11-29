// Общие функции для нескольких страниц (SOS и Семья)

// Копирует текст элемента id в буфер обмена и на секунду меняет подпись кнопки
function copyText(id, btn) {
    var t = document.getElementById(id).textContent, o = btn.textContent;
    function ok() {
        btn.textContent = (window.I18N && I18N.copied) || ((window.SITE_LANG === 'tg') ? 'Нусха бардошта шуд' : 'Скопировано');
        setTimeout(function () {
            btn.textContent = o;
        }, 1200);
    }
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(t).then(ok);
    }
    else {
        var r = document.createRange();
        r.selectNode(document.getElementById(id));
        var s = window.getSelection();
        s.removeAllRanges();
        s.addRange(r);
        try {
            document.execCommand('copy');
            ok();
        }
        catch (e) { }
    }
}

// Делает из номера ссылку tel: (оставляет только цифры и +)
function setTel(a, v) {
    a.href = v ? 'tel:' + v.replace(/[^\d+]/g, '') : '#';
}
