from openai import OpenAI


class AssistantService:
    def __init__(self, api_key: str):
        self.client = OpenAI(
            api_key=api_key, 
            base_url="https://routerai.ru/api/v1")
        self.model = "openrouter/free"

        # Хранилище стейтов в памяти (заменяет БД)
        # {chat_id: [{"role": "user", "content": "..."}, ...]}
        self.active_debates = {}

    def ask(self, prompt: str, system_prompt: str = "Ты полезный ассистент.") -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=800,
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Ошибка нейросети: {e}"

    # --- Логика дебатов ---

    def is_debating(self, chat_id: int) -> bool:
        return chat_id in self.active_debates

    def start_debate(self, chat_id: int):
        self.active_debates[chat_id] = []

    def stop_debate(self, chat_id: int):
        self.active_debates.pop(chat_id, None)

    def generate_debate_reply(self, chat_id: int, user_text: str) -> str:
        history = self.active_debates[chat_id]

        # Добавляем реплику юзера
        history.append({"role": "user", "content": user_text})

        # Ограничиваем историю (чтобы не превысить лимит токенов)
        if len(history) > 10:
            history = history[-10:]
            self.active_debates[chat_id] = history

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Ты агрессивный спорщик. Не соглашайся с собеседником, приводи контраргументы.",
                    }
                ]
                + history,
                max_tokens=500,
            )
            answer = response.choices[0].message.content

            # Добавляем ответ бота, чтобы он помнил, что сам сказал
            history.append({"role": "assistant", "content": answer})

            return answer
        except Exception as e:
            return f"Ошибка при споре: {e}"
