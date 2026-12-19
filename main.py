import threading
import time

from bot_logic import MathQuizBot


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

            # Пустой ввод
            if not user_input:
                print("Бот: Пожалуйста, введите команду или ответ.")
                continue

            command = user_input.lower().lstrip("/")

            with lock:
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
                    mode_response = bot.choose_mode(command)
                    if mode_response is not None:
                        print("Бот:", mode_response)
                        show_options(bot)
                    else:
                        print("Бот: Выберите режим: 1 - обычная, 2 - на время.")
                elif bot.lesson_state == "topics":
                    lesson_response = bot.choose_lesson_topic(command)
                    if lesson_response is not None:
                        print("Бот:", lesson_response)
                    else:
                        print("Бот: Выберите тему: 1 - Площади, 2 - Дроби, 3 - Проценты.")
                elif bot.lesson_state == "ask_tasks":
                    if command in ("да", "yes", "1"):
                        print("Бот:", bot.start_lesson_tasks())
                    elif command in ("нет", "no", "0"):
                        print("Бот:", bot.skip_lesson_tasks())
                    else:
                        print("Бот: Ответьте «Да» или «Нет».")
                elif bot.lesson_state == "tasks":
                    print("Бот:", bot.check_lesson_answer(user_input))
                elif bot.is_active and bot.current_answer is not None:
                    if user_input.lstrip("-").isdigit():
                        print("Бот:", bot.check_answer(user_input))
                        show_options(bot)
                    else:
                        print("Бот: Я не понимаю. Введите ответ числом или команду quiz/help.")
                else:
                    print("Бот: Я не понимаю. Используйте команды quiz, lesson или help.")
    finally:
        stop_event.set()


if __name__ == "__main__":
    main()
