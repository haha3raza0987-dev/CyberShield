// QR-Shield: чтение QR (камера / фото / вставка) и проверка содержимого через /api/qr/check
// Основной декодер — BarcodeDetector браузера; если его нет, картинку читает сервер (/api/qr/decode, OpenCV).

var COL = { safe: 'var(--ok)', warn: 'var(--warn)', danger: 'var(--bad)' };
var hasBD = ('BarcodeDetector' in window);
var detector = null, stream = null, loop = null, busy = false;

function $(id) { return document.getElementById(id); }
function getDetector() {
    if (!detector && hasBD) {
        try { detector = new BarcodeDetector({ formats: ['qr_code'] }); } catch (e) { hasBD = false; }
    }
    return detector;
}
function setBusy(on) {
    busy = on;
    var b = $('chk-btn');
    b.disabled = on;
}
function fail(msg) { setBusy(false); alert(msg); }

// ---------- Камера ----------
function toggleCam() {
    if (stream) { return stopCam(); }
    if (!hasBD || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        // нет живого сканера: открываем системную камеру телефона (снимок), дальше читает сервер
        return $('snap').click();
    }
    navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } } }).then(function (s) {
        stream = s;
        var v = $('cam');
        v.srcObject = s;
        v.play();
        $('camwrap').classList.remove('hide');
        $('camhint').textContent = I18N.scanning;
        $('cam-btn').textContent = '⏹';
        loop = setInterval(scanFrame, 250);
    }).catch(function () { alert(I18N.cameraErr); });
}
function stopCam() {
    clearInterval(loop);
    if (stream) { stream.getTracks().forEach(function (t) { t.stop(); }); }
    stream = null;
    $('camwrap').classList.add('hide');
    $('cam-btn').textContent = $('cam-btn').getAttribute('data-label');
}
function scanFrame() {
    var v = $('cam');
    if (busy || !v.videoWidth) return;
    getDetector().detect(v).then(function (codes) {
        if (codes.length && !busy) {
            stopCam();
            analyze(codes[0].rawValue);
        }
    }).catch(function () { });
}

// ---------- Картинка ----------
function pickFile(inp) {
    var f = inp.files && inp.files[0];
    inp.value = '';
    if (f) scanImage(f);
}
function scanImage(file) {
    setBusy(true);
    createImageBitmap(file).then(function (bmp) {
        // уменьшаем большие фото: быстрее читаются и помещаются в лимит запроса
        var k = Math.min(1, 1200 / Math.max(bmp.width, bmp.height));
        var c = document.createElement('canvas');
        c.width = Math.round(bmp.width * k);
        c.height = Math.round(bmp.height * k);
        c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
        var viaServer = function () {
            c.toBlob(function (blob) {
                fetch('/api/qr/decode', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: blob })
                    .then(function (r) { return r.json(); })
                    .then(function (d) {
                        if (d.text) return analyze(d.text);
                        fail(d.code === 'not_found' ? I18N.notfound : (d.error || I18N.notfound));
                    }).catch(function () { fail(I18N.noconn); });
            }, 'image/jpeg', 0.85);
        };
        var d = hasBD ? getDetector() : null;
        if (!d) return viaServer();
        d.detect(bmp).then(function (codes) {
            if (codes.length) analyze(codes[0].rawValue); else viaServer();
        }).catch(viaServer);
    }).catch(function () { fail(I18N.notfound); });
}

// перетаскивание и вставка из буфера
var dz = $('dz');
['dragover', 'dragenter'].forEach(function (ev) { dz.addEventListener(ev, function (e) { e.preventDefault(); }); });
dz.addEventListener('drop', function (e) {
    e.preventDefault();
    var f = e.dataTransfer && e.dataTransfer.files[0];
    if (f && /^image\//.test(f.type)) scanImage(f);
});
document.addEventListener('paste', function (e) {
    var items = (e.clipboardData && e.clipboardData.items) || [];
    for (var i = 0; i < items.length; i++) {
        if (items[i].type.indexOf('image') === 0) { scanImage(items[i].getAsFile()); e.preventDefault(); return; }
    }
});

// ---------- Проверка ----------
function checkManual() {
    var t = $('manual').value.trim();
    if (t) analyze(t);
}
function analyze(text) {
    setBusy(true);
    fetch('/api/qr/check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: text }) })
        .then(function (r) { return r.json(); })
        .then(function (d) {
            setBusy(false);
            if (d.error) return alert(d.error);
            render(d);
        }).catch(function () { fail(I18N.noconn); });
}
function li(ul, txt) {
    var e = document.createElement('li');
    e.textContent = txt;
    ul.appendChild(e);
}
function render(d) {
    var c = COL[d.level];
    $('out').classList.remove('hide');
    $('gauge').style.background = 'conic-gradient(' + c + ' ' + (d.score * 3.6) + 'deg,var(--track) 0)';
    $('sc').textContent = d.score;
    $('sc').style.color = c;
    var b = $('badge');
    b.textContent = I18N['lbl.' + d.level];
    b.className = 'badge ' + d.level;

    var ents = $('ents');
    ents.innerHTML = '';
    var tg = document.createElement('span');
    tg.className = 'tag';
    tg.textContent = I18N['type.' + d.qr.type] || d.qr.type;
    ents.appendChild(tg);
    d.entities.domains.forEach(function (x) {
        var s = document.createElement('span');
        s.className = 'tag';
        s.textContent = '🌐 ' + x;
        ents.appendChild(s);
    });

    var r = $('reasons'), a = $('advice');
    r.innerHTML = '';
    a.innerHTML = '';
    if (d.reasons.length) d.reasons.forEach(function (x) { li(r, x.title + ' (+' + x.weight + ')'); });
    else li(r, I18N.noreasons);
    d.advice.forEach(function (x) { li(a, x); });

    // содержимое показываем только текстом — ничего не открывается автоматически
    $('content').textContent = d.qr.content;

    var act = $('actions');
    act.innerHTML = '';
    var cp = document.createElement('button');
    cp.className = 'ghost sm';
    cp.textContent = I18N.copy;
    cp.onclick = function () {
        var done = function () { cp.textContent = I18N.copied; setTimeout(function () { cp.textContent = I18N.copy; }, 1200); };
        if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(d.qr.content).then(done);
        else { var rg = document.createRange(); rg.selectNode($('content')); var s = getSelection(); s.removeAllRanges(); s.addRange(rg); try { document.execCommand('copy'); done(); } catch (e) { } }
    };
    act.appendChild(cp);

    // «Открыть» есть только для обычных http(s)-ссылок и не для опасных
    var m = /^https?:\/\/\S+$/i.exec(d.qr.content);
    if (m && d.level !== 'danger') {
        var op = document.createElement('button');
        op.className = 'ghost sm';
        op.textContent = I18N.open;
        op.onclick = function () {
            if (d.level === 'safe' || confirm(I18N.confirmOpen)) window.open(d.qr.content, '_blank', 'noopener,noreferrer');
        };
        act.appendChild(op);
    }
    if (d.hint) {
        var ra = document.createElement('a');
        ra.href = '/report?kind=' + d.hint.kind + '&value=' + encodeURIComponent(d.hint.value);
        var rb = document.createElement('button');
        rb.className = 'sm bad';
        rb.textContent = I18N.report;
        ra.appendChild(rb);
        act.appendChild(ra);
    }
    $('out').scrollIntoView({ behavior: 'smooth' });
}
$('cam-btn').setAttribute('data-label', $('cam-btn').textContent);
window.addEventListener('pagehide', stopCam);
