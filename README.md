# КиберЧаха Худжанд — карта проекта

Запуск:

    pip install -r requirements.txt
    python run.py            # сайт откроется на http://127.0.0.1:5000

Пароль админа и ключи задаются переменными окружения: ADMIN_PASSWORD, SECRET_KEY, GROQ_API_KEY и т.д.

## Где что лежит

    run.py                      запуск сайта
    app/
      __init__.py               create_app(): собирает сайт из частей
      config.py                 название, пароль, меню (NAV), путь к базе
      database.py               SQLite: таблицы и журнал проверок
      security.py               лимит запросов, защита от перебора, заголовки

      analyzer/                 «мозг» проверки угроз
        rules.py                списки: официальные домены, плохие зоны, правила текста
        utils.py                проверка Луна, маска карты, формат телефона
        reputation.py           поиск в базе жалоб
        url_checker.py          разбор одной ссылки
        message_checker.py      analyze(): ссылки + текст + телефоны + карты

      data/
        quiz.py                 вопросы тренажёра
        complaints.py           категории жалоб

      chatbot/                  AI-помощник «CyberShield»
        config.py               настройки ИИ, подсказки, кнопки
        intents.py              готовые ответы на типичные вопросы
        replies.py              выбор ответа и текст вердикта
        ai_client.py            запрос к внешнему ИИ

      routes/                   адреса сайта
        pages.py                HTML-страницы
        check_api.py            /api/check, /api/public
        report_api.py           жалобы
        quiz_api.py             тренажёр и рейтинг
        admin_api.py            админка, статистика, CSV
        chat_api.py             /api/chat

      templates/                HTML (Jinja)
        base.html               шапка, меню, подвал: общий каркас
        partials/chat_widget.html
        pages/*.html            по одному файлу на страницу

      static/
        css/                    base.css (общий), landing.css, chat.css, certificate.css
        js/                     по одному файлу на страницу + common.js

## Как добавить своё

- Новый вопрос тренажёра: app/data/quiz.py
- Новое правило для текста SMS: app/analyzer/rules.py -> TEXT_RULES
- Новый официальный домен: app/analyzer/rules.py -> OFFICIAL
- Новый ответ чат-бота: app/chatbot/intents.py -> INTENTS
- Цвета сайта: app/static/css/base.css -> блок :root
- Новая страница: файл в templates/pages/, маршрут в routes/pages.py, пункт в NAV (config.py)
