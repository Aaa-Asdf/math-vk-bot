import time

from vk_api import VkApi
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from vk_api.utils import get_random_id

from bot_logic import MathQuizBot, PROTECTION_MESSAGE, is_supported_input
from config import VK_GROUP_TOKEN


# Минимальная пауза между сообщениями от одного пользователя
SPAM_COOLDOWN = 1.0


def _get(obj, key, default=None):
    """Получить значение из dict или объекта."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def make_keyboard(bot):
    """Создать клавиатуру с кнопками."""
    keyboard = VkKeyboard(one_time=False)

    if bot.awaiting_mode:
        # Кнопки выбора режима после команды quiz
        keyboard.add_button("Обычная", color=VkKeyboardColor.POSITIVE)
        keyboard.add_button("На время", color=VkKeyboardColor.PRIMARY)
    elif bot.lesson_state == "topics":
        # Кнопки выбора темы занятия
        keyboard.add_button("Площади", color=VkKeyboardColor.PRIMARY)
        keyboard.add_button("Дроби", color=VkKeyboardColor.PRIMARY)
        keyboard.add_button("Проценты", color=VkKeyboardColor.PRIMARY)
    elif bot.lesson_state == "ask_tasks":
        keyboard.add_button("Да", color=VkKeyboardColor.POSITIVE)
        keyboard.add_button("Нет", color=VkKeyboardColor.SECONDARY)
    elif bot.lesson_state == "tasks":
        keyboard.add_button("score", color=VkKeyboardColor.SECONDARY)
        keyboard.add_button("stop", color=VkKeyboardColor.NEGATIVE)
        keyboard.add_button("lesson", color=VkKeyboardColor.PRIMARY)
    elif bot.is_active and bot.current_options:
        # Кнопки с вариантами ответов (правильный и неправильные)
        for i, option in enumerate(bot.current_options):
            keyboard.add_button(str(option), color=VkKeyboardColor.PRIMARY)
            if i == 1:
                keyboard.add_line()
        keyboard.add_line()
        keyboard.add_button("score", color=VkKeyboardColor.SECONDARY)
        keyboard.add_button("stop", color=VkKeyboardColor.NEGATIVE)
    else:
        keyboard.add_button("start", color=VkKeyboardColor.SECONDARY)
        keyboard.add_button("quiz", color=VkKeyboardColor.POSITIVE)
        keyboard.add_line()
        keyboard.add_button("lesson", color=VkKeyboardColor.PRIMARY)
        keyboard.add_button("help", color=VkKeyboardColor.SECONDARY)

    return keyboard.get_keyboard()


def send_message(vk, user_id, text, keyboard=None):
    """Отправить сообщение пользователю ВК."""
    vk.messages.send(
        user_id=user_id,
        message=text,
        random_id=get_random_id(),
        keyboard=keyboard,
    )


def get_response(bot, text, has_attachment=False):
    """Получить ответ бота на сообщение пользователя."""
    # Файлы, стикеры и любой текст вне сценария не обрабатываем
    if has_attachment or not is_supported_input(bot, text):
        return PROTECTION_MESSAGE

    command = (text or "").strip().lower().lstrip("/")

    if command == "start":
        return bot.start()
    if command == "help":
        return bot.help()
    if command == "quiz":
        return bot.start_quiz()
    if command == "lesson":
        return bot.start_lesson()
    if command == "score":
        return bot.get_score()
    if command == "stop":
        return bot.stop_quiz()

    # После команды quiz выбираем режим тренировки
    if bot.awaiting_mode:
        return bot.choose_mode(command)

    # Выбор темы урока
    if bot.lesson_state == "topics":
        return bot.choose_lesson_topic(command)

    # После объяснения темы выбираем: решать задания или нет
    if bot.lesson_state == "ask_tasks":
        if command in ("да", "yes", "1"):
            return bot.start_lesson_tasks()
        return bot.skip_lesson_tasks()

    # Проверка ответов на задания урока
    if bot.lesson_state == "tasks":
        return bot.check_lesson_answer(text)

    # Если идет тренировка и введено число, проверяем ответ
    return bot.check_answer(text.strip())


def main():
    """Запуск бота для ВК-сообщества."""
    if not VK_GROUP_TOKEN or VK_GROUP_TOKEN == "ВСТАВЬТЕ_СЮДА_API_КЛЮЧ":
        print("Ошибка: добавьте API-ключ ВК-сообщества в файл config.py")
        return

    try:
        # Подключение к ВК
        vk_session = VkApi(token=VK_GROUP_TOKEN)
        vk = vk_session.get_api()

        # Получаем ID группы по токену
        group_id = vk.groups.getById()[0]["id"]
    except Exception as e:
        print("Ошибка подключения к ВК:", e)
        print("Проверьте токен в config.py и настройки Long Poll API в сообществе.")
        return

    # Отдельное состояние викторины для каждого пользователя
    bots = {}

    # Время последнего обработанного сообщения для анти-спама
    last_message_time = {}

    # Если Long Poll оборвется, бот переподключится сам
    while True:
        try:
            # wait=1, чтобы вовремя проверять 30-секундный таймер
            longpoll = VkBotLongPoll(vk_session, group_id, wait=1)
            print(f"VK-бот запущен (группа id: {group_id}). Ожидаю сообщения...")

            while True:
                for event in longpoll.check():
                    if event.type != VkBotEventType.MESSAGE_NEW:
                        continue

                    try:
                        message = _get(event.obj, "message", {})
                        user_id = _get(message, "from_id")
                        text = (_get(message, "text") or "").strip()

                        # Вложения: файл, фото, стикер и т.п.
                        attachments = _get(message, "attachments") or []
                        has_attachment = bool(attachments)

                        if not user_id:
                            continue

                        # Анти-спам: слишком частые сообщения просто игнорируем
                        now = time.monotonic()
                        if (
                            user_id in last_message_time
                            and now - last_message_time[user_id] < SPAM_COOLDOWN
                        ):
                            continue
                        last_message_time[user_id] = now

                        if text:
                            shown_text = text
                        elif has_attachment:
                            shown_text = "[вложение]"
                        else:
                            shown_text = "[пустое сообщение]"

                        print(f"Получено сообщение от {user_id}: {shown_text}")

                        # Создаем бота для нового пользователя
                        if user_id not in bots:
                            bots[user_id] = MathQuizBot()

                        bot = bots[user_id]
                        response = get_response(bot, text, has_attachment=has_attachment)
                        keyboard = make_keyboard(bot)

                        try:
                            send_message(vk, user_id, response, keyboard)
                            print(f"Ответ отправлен пользователю {user_id}")
                        except Exception as e:
                            print("Ошибка отправки сообщения:", e)
                            if "912" in str(e):
                                print("ВК: включите «Возможности ботов» в настройках сообщества.")
                    except Exception as e:
                        print("Ошибка при обработке сообщения:", e)

                # Проверяем, не вышло ли время в режиме тренировки на время
                for user_id, bot in list(bots.items()):
                    timeout_message = bot.check_timeout()
                    if timeout_message is None:
                        continue

                    try:
                        send_message(vk, user_id, timeout_message, make_keyboard(bot))
                        print(f"Отправлено сообщение по таймеру пользователю {user_id}")
                    except Exception as e:
                        print("Ошибка отправки сообщения по таймеру:", e)
        except Exception as e:
            print("Ошибка Long Poll:", e)
            print("Переподключение через 3 секунды...")
            time.sleep(3)


if __name__ == "__main__":
    main()
