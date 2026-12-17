import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

from loguru import logger


@dataclass(frozen=True)
class PendingAsk:
    """Связь уведомления в личке админа с исходным вопросом в чате."""

    chat_id: int
    message_id: int
    thread_id: int | None = None
    chat_title: str = ""


class PendingAsksStore:
    """
    Хранилище вопросов, ожидающих ответа: {id уведомления в личке админа: PendingAsk}.

    Пишется в JSON-файл, поэтому переживает перезапуск бота. Старые записи
    вытесняются, когда их становится больше max_items.
    """

    def __init__(self, path: Path, max_items: int = 1000):
        self.path = path
        self.max_items = max_items
        self._lock = threading.Lock()
        self._items: dict[int, PendingAsk] = self._load()

    def _load(self) -> dict[int, PendingAsk]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return {int(k): PendingAsk(**v) for k, v in raw.items()}
        except (OSError, ValueError, TypeError) as e:
            logger.warning(f"Не удалось прочитать {self.path}, начинаю с пустого списка: {e}")
            return {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        data = {str(k): asdict(v) for k, v in self._items.items()}
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def add(self, notification_id: int, ask: PendingAsk) -> None:
        with self._lock:
            self._items[notification_id] = ask
            while len(self._items) > self.max_items:
                self._items.pop(next(iter(self._items)))
            self._save()

    def get(self, notification_id: int) -> PendingAsk | None:
        with self._lock:
            return self._items.get(notification_id)

    def __len__(self) -> int:
        return len(self._items)
