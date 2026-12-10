import json
import urllib.request

DEFAULT_LLM_URL = "http://localhost:1235/v1"
DEFAULT_LLM_MODEL = "gemma-4-e2b-it"
SYSTEM_PROMPT = (
    "Ты — ИИ-ассистент CRM-системы управления задачами. На основе списка задач пользователя, "
    "которые сейчас находятся в работе, составь короткую рекомендацию: с чего начать день и как "
    "расставить приоритеты. Отвечай кратко и по делу, 5-10 предложений, без приветствий."
)


def _build_advice_prompt(tasks, context: str = "") -> str:
    titles = [getattr(t, "title", "") or "без названия" for t in tasks] if tasks else []
    lines = [
        "Ниже — мои текущие задачи в работе (статус in_progress):",
    ]
    if titles:
        for i, t in enumerate(titles, 1):
            lines.append(f"{i}. {t}")
    else:
        lines.append("Список пуст: задач в работе сейчас нет.")
    if context:
        lines.append(f"Дополнительный контекст: {context}")
    lines.append("Составь рекомендацию приоритетов на день.")
    return "\n".join(lines)


def _fallback_advice(tasks, context: str = "") -> str:
    count = len(tasks) if tasks else 0
    base = (
        "Рекомендация по приоритетам:\n\n"
        "1. Начни с задач, у которых дедлайн ближе всего, и сначала доведи до конца уже начатые.\n"
        "2. Если в работе больше двух задач — не открывай новые, сосредоточься на завершении текущих.\n"
        "3. Задачи без описания разбей на маленькие шаги и закрой самую простую из них, чтобы набрать темп.\n"
        "4. Оставь на конец дня задачи с неясным приоритетом и уточни их у менеджера перед стартом.\n"
    )
    extra = ""
    if count > 3:
        extra = f"\nЗамечание: сейчас в работе {count} задач. Это много — закрой хотя бы две, прежде чем брать новые."
    elif count == 0:
        extra = "\nЗамечание: в работе сейчас нет задач. Хороший момент начать самую важную задачу дня."
    if context:
        extra += f"\nКонтекст от пользователя: {context}"
    return base + extra


def _openai_call(url: str, model: str, system: str, user: str, timeout: int = 20):
    base = url.rstrip("/")
    if base.endswith("/chat/completions"):
        endpoint = base
    elif base.endswith("/v1"):
        endpoint = base + "/chat/completions"
    else:
        endpoint = base.rstrip("/") + "/chat/completions"

    payload = {
        "model": model or DEFAULT_LLM_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
        "max_tokens": 800,
    }

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("choices", [{}])[0].get("message", {}).get("content")


def get_advice_for_tasks(tasks, context: str = "") -> str:
    url = None
    model = None
    try:
        from flask import current_app

        url = current_app.config.get("AI_LLM_URL") or DEFAULT_LLM_URL
        model = current_app.config.get("AI_LLM_MODEL") or DEFAULT_LLM_MODEL
    except Exception:
        url = DEFAULT_LLM_URL
        model = DEFAULT_LLM_MODEL

    if not url:
        return _fallback_advice(tasks, context)

    system = SYSTEM_PROMPT
    user = _build_advice_prompt(tasks, context)
    try:
        advice = _openai_call(url, model, system, user)
        if advice and isinstance(advice, str) and advice.strip():
            return advice.strip()
    except Exception:
        pass
    return _fallback_advice(tasks, context)