"""Все тексты, которые бот отправляет в чаты. Разметка — HTML."""

from html import escape

ADMIN_START = (
    "👋 <b>Привет!</b>\n\n"
    "Я пересылаю тебе вопросы из чатов и публикую твои ответы.\n\n"
    "<b>Как это работает</b>\n"
    "1. Участник чата пишет <code>/ask вопрос</code>\n"
    "2. Вопрос приходит сюда, в личку\n"
    "3. Ты отвечаешь <i>reply</i> на уведомление — и ответ появляется в чате\n\n"
    "Отвечать можно чем угодно: текстом, фото, голосовым, стикером, файлом."
)

GROUP_HELP = (
    "👋 <b>Привет!</b> Здесь можно задать вопрос.\n\n"
    "Напиши: <code>/ask твой вопрос</code>\n"
    "Или ответь командой /ask на любое сообщение — вопрос будет про него.\n\n"
    "Ответ придёт сюда же, реплаем на твой вопрос."
)

ASK_EMPTY = (
    "✏️ Напиши вопрос сразу после команды, например:\n"
    "<code>/ask когда следующая встреча?</code>\n\n"
    "Или ответь командой /ask на сообщение, о котором хочешь спросить."
)

ASK_FAILED = "😔 Не получилось передать вопрос. Попробуй ещё раз чуть позже."

DEBATE_DISABLED = "🛠 Режим дебатов пока недоступен — подключаем новую нейросеть. Загляни позже!"

ADMIN_REPLY_HINT = "💡 Чтобы ответить на вопрос, сделай <i>reply</i> на уведомление с ним."

ADMIN_REPLY_UNKNOWN = (
    "🤷 Не нашёл вопрос, к которому относится этот ответ.\n"
    "Сделай <i>reply</i> именно на уведомление с вопросом."
)

ADMIN_REPLY_FORBIDDEN = "❌ Не удалось отправить ответ: похоже, меня удалили из этого чата или запретили писать."

GROUP_JOINED = (
    "👋 <b>Всем привет!</b>\n\n"
    "Задавайте вопросы командой <code>/ask ваш вопрос</code> — "
    "я передам их, а ответ пришлю сюда же."
)


def ask_notification(
    chat_title: str,
    user_name: str,
    user_id: int,
    username: str | None,
    question: str,
    message_link: str | None,
) -> str:
    author = f'<a href="tg://user?id={user_id}">{escape(user_name)}</a>'
    if username:
        author += f" (@{escape(username)})"

    lines = [
        "📩 <b>Новый вопрос</b>",
        "",
        f"💬 <b>Чат:</b> {escape(chat_title)}",
        f"👤 <b>От:</b> {author}",
    ]
    if message_link:
        lines.append(f'🔗 <a href="{escape(message_link)}">Открыть в чате</a>')
    lines += [
        "",
        f"<blockquote expandable>{escape(question)}</blockquote>",
        "",
        "<i>Ответь reply на это сообщение — ответ уйдёт в чат.</i>",
    ]
    return "\n".join(lines)


def admin_reply_sent(chat_title: str) -> str:
    if chat_title:
        return f"✅ Ответ отправлен в «{escape(chat_title)}»"
    return "✅ Ответ отправлен"


def admin_reply_failed(error: str) -> str:
    return f"❌ Не удалось отправить ответ: <code>{escape(error)}</code>"


def admin_bot_added(chat_title: str) -> str:
    return f"➕ Меня добавили в чат «{escape(chat_title)}»"


def admin_bot_removed(chat_title: str) -> str:
    return f"➖ Меня убрали из чата «{escape(chat_title)}»"
