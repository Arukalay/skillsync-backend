"""Короткие шаблоны на ru/kk/en. Используются ТОЛЬКО в mock-режиме и в
детерминированных фолбэках (когда LLM не вернул пригодный шаг роадмапа)."""
from __future__ import annotations

STR: dict[str, dict[str, object]] = {
    "ru": {
        "summary": "Силлабус покрывает {n} навыков из топа рынка, не хватает {m}. Целевая роль: {role}.",
        "step_title": "Освоить: {skills}",
        "step_desc": "Пройди базовый туториал и сделай мини-задачу по теме: {skills}.",
        "region_local": "Ориентируйся на стажировки и junior-позиции в городе {city}: выкладывай проекты на GitHub, ходи на локальные IT-митапы. Используй только бесплатные ресурсы.",
        "region_remote": "Для удалённой работы прокачивай английский и портфолио на GitHub: работодатели смотрят на реальные проекты. Используй только бесплатные ресурсы.",
        "region_full": "Силлабус уже закрывает топ навыков рынка — усиль портфолио и практику собеседований.",
        "project_title": "Сервис на {skills}",
        "project_desc": "Небольшой рабочий сервис, который объединяет то, что ты уже изучил на курсе, с недостающими навыками: {skills}.",
        "project_arch": "Клиент обращается к API, API работает с хранилищем данных; недостающие технологии ({skills}) подключаются как отдельные модули. Код лежит в Git-репозитории.",
        "project_tasks": [
            "Создай репозиторий и опиши структуру проекта в README.",
            "Реализуй основной функционал с использованием {s1}.",
            "Добавь работу с данными или интеграцию через {s2}.",
            "Настрой запуск и развёртывание с помощью {s3}.",
            "Напиши минимум 5 автотестов и проверь проект на чистой машине.",
        ],
        "resume_bullet": "Выполнил(а) работу «{topic}»: применил(а) {tools}; результат — рабочее решение с описанием в отчёте.",
        "metric_hint": "Добавь реальную цифру: объём данных, число запросов или модулей.",
    },
    "kk": {
        "summary": "Силлабус нарықтағы {n} дағдыны қамтиды, {m} дағды жетіспейді. Мақсатты рөл: {role}.",
        "step_title": "Меңгеру: {skills}",
        "step_desc": "Негізгі оқулықты өтіп, {skills} бойынша шағын практикалық тапсырма орында.",
        "region_local": "{city} қаласында тәжірибеден өту мен junior позицияларға бағдарлан: жобаларыңды GitHub-қа жарияла, жергілікті IT-кездесулерге қатыс. Тек тегін ресурстарды қолдан.",
        "region_remote": "Қашықтан жұмыс үшін ағылшын тілін және GitHub-тағы портфолионы дамыт: жұмыс берушілер нақты жобаларды қарайды. Тек тегін ресурстарды қолдан.",
        "region_full": "Силлабус нарықтың басты дағдыларын қамтиды — портфолионы және сұхбатқа дайындықты күшейт.",
        "project_title": "{skills} негізіндегі қызмет",
        "project_desc": "Курста үйренгенді жетіспейтін дағдылармен біріктіретін шағын жұмыс істейтін қызмет: {skills}.",
        "project_arch": "Клиент API-ге жүгінеді, API деректер қоймасымен жұмыс істейді; жетіспейтін технологиялар ({skills}) жеке модуль ретінде қосылады. Код Git-репозиторийде сақталады.",
        "project_tasks": [
            "Репозиторий құр және README-де жоба құрылымын сипатта.",
            "{s1} қолданып негізгі функционалды іске асыр.",
            "{s2} арқылы деректермен жұмыс немесе интеграция қос.",
            "{s3} көмегімен іске қосу мен орналастыруды бапта.",
            "Кемінде 5 автотест жаз және жобаны таза машинада тексер.",
        ],
        "resume_bullet": "«{topic}» жұмысын орындады: {tools} қолданды; нәтижесі — есепте сипатталған жұмыс істейтін шешім.",
        "metric_hint": "Нақты сан қос: деректер көлемі, сұраныстар немесе модульдер саны.",
    },
    "en": {
        "summary": "The syllabus covers {n} of the market's top skills and misses {m}. Target role: {role}.",
        "step_title": "Learn: {skills}",
        "step_desc": "Work through a beginner tutorial and build a small task on: {skills}.",
        "region_local": "Aim for internships and junior roles in {city}: publish projects on GitHub and attend local IT meetups. Use free resources only.",
        "region_remote": "For remote work, build your English and a GitHub portfolio: employers look at real projects. Use free resources only.",
        "region_full": "The syllabus already covers the market's top skills — strengthen your portfolio and interview practice.",
        "project_title": "A service built on {skills}",
        "project_desc": "A small working service that combines what you already learned in class with the missing skills: {skills}.",
        "project_arch": "A client calls an API, the API works with a data store; the missing technologies ({skills}) are added as separate modules. The code lives in a Git repository.",
        "project_tasks": [
            "Create a repository and describe the project structure in the README.",
            "Implement the core feature using {s1}.",
            "Add data handling or an integration with {s2}.",
            "Set up running and deployment with {s3}.",
            "Write at least 5 automated tests and verify the project on a clean machine.",
        ],
        "resume_bullet": "Completed the \"{topic}\" assignment: applied {tools}; delivered a working solution documented in a report.",
        "metric_hint": "Add a real number: data volume, number of queries or modules.",
    },
}


def t(lang: str, key: str, **kw):
    val = STR.get(lang, STR["en"])[key]
    if isinstance(val, list):
        return [v.format(**kw) for v in val]
    return val.format(**kw)
