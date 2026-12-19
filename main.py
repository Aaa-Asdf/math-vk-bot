import threading
import time

from bot_logic import MathQuizBot, PROTECTION_MESSAGE, is_supported_input


def show_options(bot):
    """Показать варианты ответов в консоли."""
    if bot.is_active and bot.current_options:
        options_text = ", ".join(str(x) for x in bot.current_options)
        print(f"Варианты ответа: {options_text}")


def timer_loop(bot, stop_event, lock):
    """Следить за 30-секундным таймером в режиме тренировки на время."""
    while not stop_event.is_set():
        time.sleep(1)
        with lock:
            message = bot.check_timeout()

        if message is not None:
            print("\nБот:", message)
            with lock:
                show_options(bot)


def main():
    """Запуск чат-бота в терминале."""
    bot = MathQuizBot()
    lock = threading.Lock()
    stop_event = threading.Event()

    timer = threading.Thread(
        target=timer_loop,
        args=(bot, stop_event, lock),
        daemon=True,
    )
    timer.start()

    print("Чат-бот для тренировки математики (версия для терминала)")
    print("Введите команду. Для списка команд напишите help.\n")
    print("Бот:", bot.start())

    try:
        while True:
            user_input = input("\nВы: ").strip()

            # Пустой ввод и всё, что не относится к сценарию
            if not user_input:
                print("Бот:", PROTECTION_MESSAGE)
                continue

            command = user_input.lower().lstrip("/")

            with lock:
                if not is_supported_input(bot, user_input, extra_commands={"exit"}):
                    print("Бот:", PROTECTION_MESSAGE)
                    continue

                if command == "start":
                    print("Бот:", bot.start())
                elif command == "help":
                    print("Бот:", bot.help())
                elif command == "quiz":
                    print("Бот:", bot.start_quiz())
                elif command == "lesson":
                    print("Бот:", bot.start_lesson())
                elif command == "score":
                    print("Бот:", bot.get_score())
                elif command == "stop":
                    print("Бот:", bot.stop_quiz())
                    print("Бот: Если хотите выйти из программы, напишите exit.")
                elif command == "exit":
                    print("Бот: До встречи!")
                    break
                elif bot.awaiting_mode:
                    print("Бот:", bot.choose_mode(command))
                    show_options(bot)
                elif bot.lesson_state == "topics":
                    print("Бот:", bot.choose_lesson_topic(command))
                elif bot.lesson_state == "ask_tasks":
                    if command in ("да", "yes", "1"):
                        print("Бот:", bot.start_lesson_tasks())
                    else:
                        print("Бот:", bot.skip_lesson_tasks())
                elif bot.lesson_state == "tasks":
                    print("Бот:", bot.check_lesson_answer(user_input))
                elif bot.is_active and bot.current_answer is not None:
                    print("Бот:", bot.check_answer(user_input))
                    show_options(bot)
                else:
                    print("Бот:", PROTECTION_MESSAGE)
    finally:
        stop_event.set()


if __name__ == "__main__":
    main()
