// AI-помощник «CyberShield»: окно чата (оболочка вокруг /api/chat)

(function () {
    var KEY = 'ai_chat_v1', busy = false, isOpen = false, msgs = [];
    var fab = document.getElementById('ai-fab'), panel = document.getElementById('ai-panel'), log = document.getElementById('ai-log'), chips = document.getElementById('ai-chips'), form = document.getElementById('ai-form'), inp = document.getElementById('ai-inp'), send = document.getElementById('ai-send'), hint = document.getElementById('ai-hint');
    var DEF = ['Мне позвонили из банка', 'Я назвал код мошенникам', 'Как распознать фишинг?', 'Что ты умеешь?'];
    function load() {
        try {
            msgs = JSON.parse(sessionStorage.getItem(KEY) || '[]');
            if (!Array.isArray(msgs))
                msgs = [];
        }
        catch (e) {
            msgs = [];
        }
    }
    function save() {
        try {
            sessionStorage.setItem(KEY, JSON.stringify(msgs.slice(-30)));
        }
        catch (e) { }
    }
    function rich(el, text) {
        String(text).split('\n').forEach(function (line) {
            var d = document.createElement('div');
            if (!line.trim()) {
                d.className = 'ai-gap';
            }
            line.split(/(\*\*[^*]+\*\*)/).forEach(function (p) {
                if (p.length > 4 && p.slice(0, 2) === '**' && p.slice(-2) === '**') {
                    var b = document.createElement('b');
                    b.textContent = p.slice(2, -2);
                    d.appendChild(b);
                }
                else if (p) {
                    d.appendChild(document.createTextNode(p));
                }
            });
            el.appendChild(d);
        });
    }
    function bubble(m) {
        var w = document.createElement('div');
        w.className = 'ai-m ' + (m.r === 'u' ? 'ai-u' : 'ai-b');
        var b = document.createElement('div');
        b.className = 'ai-bub';
        if (m.r === 'u') {
            b.textContent = m.t;
        }
        else {
            rich(b, m.t);
        }
        w.appendChild(b);
        if (m.a && m.a.length) {
            var r = document.createElement('div');
            r.className = 'ai-acts';
            m.a.forEach(function (x) {
                if (x && typeof x.href === 'string' && x.href.charAt(0) === '/' && x.href.charAt(1) !== '/') {
                    var a = document.createElement('a');
                    a.href = x.href;
                    a.textContent = String(x.label || 'Открыть');
                    r.appendChild(a);
                }
            });
            if (r.children.length)
                w.appendChild(r);
        }
        log.appendChild(w);
        log.scrollTop = log.scrollHeight;
    }
    function setChips(arr) {
        chips.innerHTML = '';
        (arr || []).slice(0, 4).forEach(function (t) {
            var b = document.createElement('button');
            b.type = 'button';
            b.className = 'ai-chip';
            b.textContent = t;
            b.onclick = function () {
                ask(t);
            };
            chips.appendChild(b);
        });
        log.scrollTop = log.scrollHeight;
    }
    function typing() {
        var w = document.createElement('div');
        w.className = 'ai-m ai-b';
        w.innerHTML = '<div class="ai-typing"><i></i><i></i><i></i></div>';
        log.appendChild(w);
        log.scrollTop = log.scrollHeight;
        return w;
    }
    function greet() {
        var m = { r: 'b', t: 'Привет! 👋 Я **CyberShield**, помощник по безопасности.\nПришлите подозрительную ссылку, SMS или номер телефона — оценю риск. Или спросите, что делать в сложной ситуации.' };
        msgs.push(m);
        bubble(m);
        setChips(DEF);
        save();
    }
    function render() {
        log.innerHTML = '';
        msgs.forEach(bubble);
        setChips(msgs.length > 1 ? [] : DEF);
    }
    function ask(t) {
        t = (t || '').trim();
        if (!t || busy)
            return;
        var um = { r: 'u', t: t };
        msgs.push(um);
        bubble(um);
        setChips([]);
        inp.value = '';
        inp.style.height = '';
        busy = true;
        send.disabled = true;
        var ty = typing();
        var hist = msgs.slice(0, -1).slice(-8).map(function (m) {
            return { role: m.r === 'u' ? 'user' : 'assistant', text: m.t };
        });
        function fin(m) {
            if (ty.parentNode)
                ty.parentNode.removeChild(ty);
            busy = false;
            send.disabled = false;
            msgs.push(m);
            bubble(m);
            save();
            inp.focus();
        }
        fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: t, history: hist }) })
            .then(function (r) {
            return r.json();
        })
            .then(function (d) {
            if (d.error) {
                d = { reply: 'Напишите вопрос или вставьте подозрительное сообщение.', suggestions: DEF };
            }
            fin({ r: 'b', t: d.reply || '…', a: d.actions || [] });
            setChips(d.suggestions || []);
        })
            .catch(function () {
            fin({ r: 'b', t: 'Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.' });
        });
    }
    function setOpen(v) {
        isOpen = v;
        panel.hidden = !v;
        fab.setAttribute('aria-expanded', v ? 'true' : 'false');
        fab.classList.toggle('on', v);
        fab.setAttribute('aria-label', v ? 'Закрыть AI-помощника' : 'Открыть AI-помощника');
        hint.hidden = true;
        if (v) {
            if (!msgs.length) {
                greet();
            }
            else if (!log.children.length) {
                render();
            }
            setTimeout(function () {
                inp.focus();
            }, 60);
        }
    }
    fab.onclick = function () {
        setOpen(!isOpen);
    };
    document.getElementById('ai-close').onclick = function () {
        setOpen(false);
        fab.focus();
    };
    document.getElementById('ai-new').onclick = function () {
        msgs = [];
        save();
        log.innerHTML = '';
        greet();
    };
    hint.onclick = function () {
        setOpen(true);
    };
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && isOpen) {
            setOpen(false);
            fab.focus();
        }
    });
    form.onsubmit = function (e) {
        e.preventDefault();
        ask(inp.value);
        return false;
    };
    inp.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            ask(inp.value);
        }
    });
    inp.addEventListener('input', function () {
        inp.style.height = '44px';
        inp.style.height = Math.min(inp.scrollHeight, 120) + 'px';
    });
    window.openChat = function (text) {
        setOpen(true);
        if (text) {
            ask(text);
        }
    };
    load();
    try {
        if (!sessionStorage.getItem('ai_hint')) {
            setTimeout(function () {
                if (!isOpen) {
                    hint.hidden = false;
                    try {
                        sessionStorage.setItem('ai_hint', '1');
                    }
                    catch (e) { }
                    setTimeout(function () {
                        hint.hidden = true;
                    }, 9000);
                }
            }, 4000);
        }
    }
    catch (e) { }
})();
