from loguru import logger
from telebot import TeleBot, types, util
from telebot.apihelper import ApiTelegramException

from src import texts
from src.service import AssistantService
from src.storage import PendingAsk, PendingAsksStore

# Telegram ограничивает сообщение 4096 символами, оставляем запас под оформление
MAX_QUESTION_LENGTH = 3000
PRIVATE_CHAT_TITLE = "Личные сообщения"
SEEN_REACTION = "👀"


class BotApp:
    def __init__(
        self,
        service: AssistantService | None,
        bot: TeleBot,
        admin_id: int,
        pending_asks: PendingAsksStore,
    ):
        self.service = service
        self.bot = bot
        self.admin_id = admin_id
        self.pending_asks = pending_asks
        self.register_callbacks()

    def run_bot(self) -> None:
        self.setup_commands()
        me = self.bot.get_me()
        logger.info(f"Бот @{me.username} запущен, вопросов в ожидании: {len(self.pending_asks)}")
        self.bot.infinity_polling(skip_pending=True)

    def setup_commands(self) -> None:
        """Меню команд, которое Telegram показывает по кнопке «/»."""
        try:
            self.bot.set_my_commands(
                [
                    types.BotCommand("ask", "Задать вопрос"),
                    types.BotCommand("help", "Как пользоваться ботом"),
                ],
                scope=types.BotCommandScopeAllGroupChats(),
            )
            self.bot.set_my_commands(
                [types.BotCommand("start", "Как это работает")],
                scope=types.BotCommandScopeChat(self.admin_id),
            )
        except ApiTelegramException as e:
            logger.warning(f"Не удалось настроить меню команд: {e}")

    # --- Регистрация обработчиков (порядок важен: срабатывает первый подходящий) ---

    def register_callbacks(self) -> None:
        @self.bot.message_handler(commands=["start", "help"])
        def start(message: types.Message):
            self.process_start(message)

        @self.bot.message_handler(commands=["ask"])
        def ask(message: types.Message):
            self.process_ask(message)

        @self.bot.message_handler(commands=["debate"])
        def debate(message: types.Message):
            self.process_debate(message)

        @self.bot.message_handler(
            func=lambda m: self.is_admin_private(m) and m.reply_to_message is not None,
            content_types=util.content_type_media,
        )
        def admin_reply(message: types.Message):
            self.process_admin_reply(message)

        @self.bot.message_handler(func=self.is_admin_private, content_types=util.content_type_media)
        def admin_hint(message: types.Message):
            self.reply(message, texts.ADMIN_REPLY_HINT)

        @self.bot.message_handler(func=lambda m: self.service is not None and self.service.is_debating(m.chat.id))
        def debate_turn(message: types.Message):
            self.process_debate_turn(message)

        @self.bot.my_chat_member_handler()
        def membership_changed(update: types.ChatMemberUpdated):
            self.process_membership(update)

    # --- Обработчики ---

    def process_start(self, message: types.Message) -> None:
        if message.chat.type == "private":
            if message.from_user.id != self.admin_id:
                return  # Личка бота только для админа
            self.reply(message, texts.ADMIN_START)
        else:
            self.reply(message, texts.GROUP_HELP)

    def process_ask(self, message: types.Message) -> None:
        question = (util.extract_arguments(message.text) or "").strip()
        target = message

        # /ask реплаем на сообщение без текста — спрашиваем про то сообщение
        if not question and message.reply_to_message:
            replied = message.reply_to_message
            question = (replied.text or replied.caption or "").strip()
            target = replied

        if not question:
            self.reply(message, texts.ASK_EMPTY)
            return

        if len(question) > MAX_QUESTION_LENGTH:
            question = question[:MAX_QUESTION_LENGTH] + "…"

        user = message.from_user
        user_name = " ".join(filter(None, [user.first_name, user.last_name])) or user.username or "Аноним"
        chat_title = message.chat.title or PRIVATE_CHAT_TITLE

        notification = texts.ask_notification(
            chat_title=chat_title,
            user_name=user_name,
            user_id=user.id,
            username=user.username,
            question=question,
            message_link=self.message_link(message.chat, target.message_id),
        )

        try:
            sent = self.bot.send_message(
                self.admin_id, notification, parse_mode="HTML", disable_web_page_preview=True
            )
        except ApiTelegramException as e:
            logger.error(f"Не удалось отправить вопрос админу (админ запускал бота через /start?): {e}")
            self.reply(message, texts.ASK_FAILED)
            return

        self.pending_asks.add(
            sent.message_id,
            PendingAsk(
                chat_id=message.chat.id,
                message_id=target.message_id,
                thread_id=message.message_thread_id if message.is_topic_message else None,
                chat_title=chat_title,
            ),
        )
        logger.info(f"Вопрос от {user.id} из «{chat_title}» передан админу")
        self.mark_seen(message)

    def process_admin_reply(self, message: types.Message) -> None:
        ask = self.pending_asks.get(message.reply_to_message.message_id)
        if ask is None:
            self.reply(message, texts.ADMIN_REPLY_UNKNOWN)
            return

        try:
            # copy_message переносит любой тип сообщения: текст, фото, голосовое, стикер...
            self.bot.copy_message(
                chat_id=ask.chat_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
                message_thread_id=ask.thread_id,
                reply_parameters=types.ReplyParameters(
                    message_id=ask.message_id,
                    allow_sending_without_reply=True,
                ),
            )
        except ApiTelegramException as e:
            logger.error(f"Не удалось отправить ответ в чат {ask.chat_id}: {e}")
            text = texts.ADMIN_REPLY_FORBIDDEN if e.error_code == 403 else texts.admin_reply_failed(e.description)
            self.reply(message, text)
            return

        logger.info(f"Ответ отправлен в «{ask.chat_title}»")
        self.reply(message, texts.admin_reply_sent(ask.chat_title))

    def process_debate(self, message: types.Message) -> None:
        if self.service is None:
            self.reply(message, texts.DEBATE_DISABLED)
            return

        chat_id = message.chat.id
        if self.service.is_debating(chat_id):
            self.service.stop_debate(chat_id)
            self.reply(message, "🏳️ Режим спора выключен.")
        else:
            self.service.start_debate(chat_id)
            self.reply(message, "⚔️ Режим спора включён! Приводите аргументы.")

    def process_debate_turn(self, message: types.Message) -> None:
        self.bot.send_chat_action(message.chat.id, "typing")
        answer = self.service.generate_debate_reply(message.chat.id, message.text)
        self.bot.reply_to(message, answer)

    def process_membership(self, update: types.ChatMemberUpdated) -> None:
        if update.chat.type == "private":
            return

        was_in = update.old_chat_member.status in ("member", "administrator")
        is_in = update.new_chat_member.status in ("member", "administrator")
        title = update.chat.title or str(update.chat.id)

        if is_in and not was_in:
            logger.info(f"Бота добавили в «{title}»")
            self.safe_send(update.chat.id, texts.GROUP_JOINED)
            self.safe_send(self.admin_id, texts.admin_bot_added(title))
        elif was_in and not is_in:
            logger.info(f"Бота убрали из «{title}»")
            self.safe_send(self.admin_id, texts.admin_bot_removed(title))

    # --- Вспомогательное ---

    def is_admin_private(self, message: types.Message) -> bool:
        return message.chat.type == "private" and message.from_user.id == self.admin_id

    def reply(self, message: types.Message, text: str) -> None:
        try:
            self.bot.reply_to(message, text, parse_mode="HTML", disable_web_page_preview=True)
        except ApiTelegramException as e:
            logger.error(f"Не удалось ответить в чат {message.chat.id}: {e}")

    def safe_send(self, chat_id: int, text: str) -> None:
        try:
            self.bot.send_message(chat_id, text, parse_mode="HTML", disable_web_page_preview=True)
        except ApiTelegramException as e:
            logger.warning(f"Не удалось отправить сообщение в чат {chat_id}: {e}")

    def mark_seen(self, message: types.Message) -> None:
        """Ставит 👀 на вопрос, чтобы автор видел, что его вопрос принят."""
        try:
            self.bot.set_message_reaction(
                message.chat.id, message.message_id, [types.ReactionTypeEmoji(SEEN_REACTION)]
            )
        except ApiTelegramException as e:
            logger.debug(f"Не удалось поставить реакцию: {e}")

    @staticmethod
    def message_link(chat: types.Chat, message_id: int) -> str | None:
        if chat.username:
            return f"https://t.me/{chat.username}/{message_id}"
        if chat.type == "supergroup":
            # id супергрупп выглядит как -100XXXXXXXXXX, в ссылке нужен XXXXXXXXXX
            return f"https://t.me/c/{str(chat.id).removeprefix('-100')}/{message_id}"
        return None  # В обычных группах и личке ссылок на сообщения нет
