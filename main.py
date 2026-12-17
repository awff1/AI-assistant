from telebot import TeleBot

from src.application import BotApp
from src.config import load_settings
from src.storage import PendingAsksStore


def main() -> None:
    settings = load_settings()

    # Нейросеть пока отключена — ищем нормальный API.
    # Когда найдётся: service = AssistantService(api_key=settings.ai_gateway_api_key)
    service = None

    bot = TeleBot(settings.token)
    pending_asks = PendingAsksStore(settings.data_dir / "pending_asks.json")
    app = BotApp(service, bot, settings.admin_id, pending_asks)

    app.run_bot()


if __name__ == "__main__":
    main()
