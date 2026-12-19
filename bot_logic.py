import random
import time

from lessons import LESSONS


# Ответ на всё, что не относится к сценарию бота
PROTECTION_MESSAGE = (
    "Кажется, я немного запутался...\n"
    "Я не могу понять свободный текст или файлы вне сценария. "
    "Чтобы я смог вам помочь, пожалуйста, введите команду."
)

# Команды, которые можно вводить в любой момент
BASE_COMMANDS = {"start", "help", "quiz", "lesson", "score", "stop"}

# Ожидаемые ответы в разных состояниях бота
MODE_ALIASES = {
    "1", "обычная", "обычная тренировка", "normal",
    "2", "на время", "время", "timed",
}
TOPIC_ALIASES = {
    "1", "2", "3",
    "площади", "площадь", "площади фигур",
    "дроби", "обыкновенные дроби",
    "проценты", "процент",
}
TOPIC_ALIASES.update(lesson["title"].lower() for lesson in LESSONS)
YES_NO_ALIASES = {"да", "yes", "1", "нет", "no", "0"}


def _is_integer_answer(text):
    """Проверить, что введено целое число (можно с минусом)."""
    value = text.strip()
    if value.startswith("-"):
        value = value[1:]
    return value.isdigit()


def is_supported_input(bot, text, extra_commands=()):
    """Проверить, относится ли сообщение к сценарию бота."""
    text = (text or "").strip()
    if not text:
        return False

    command = text.lower().lstrip("/")

    if command in BASE_COMMANDS or command in extra_commands:
        return True

    if bot.awaiting_mode:
        return command in MODE_ALIASES

    if bot.lesson_state == "topics":
        return command in TOPIC_ALIASES

    if bot.lesson_state == "ask_tasks":
        return command in YES_NO_ALIASES

    if bot.lesson_state == "tasks":
        # Любой текст здесь считается ответом на задание урока
        return True

    if bot.is_active and bot.current_answer is not None:
        return _is_integer_answer(text)

    return False


class MathQuizBot:
    """Логика бота: примеры разной сложности, обычный режим и режим на время."""

    def __init__(self):
        self.score = 0
        self.total = 0
        self.current_answer = None
        self.current_options = []
        self.is_active = False

        # Выбор режима после команды quiz
        self.awaiting_mode = False
        self.mode = None  # "normal" или "timed"

        # Настройки тренировки на время
        self.timed_total = 10
        self.timed_asked = 0
        self.deadline = None

        # Состояние урока
        self.lesson_state = None  # "topics", "ask_tasks" или "tasks"
        self.lesson_topic = None
        self.lesson_task_index = 0
        self.lesson_score = 0
        self.lesson_total = 0

    def start(self):
        """Приветствие."""
        return (
            "Привет! Я бот для тренировки математики.\n"
            "Примеры бывают простые и сложные: со скобками и отрицательными числами.\n"
            "Напиши quiz для тренировки или lesson, чтобы разобрать тему."
        )

    def help(self):
        """Список команд."""
        return (
            "Доступные команды:\n"
            "start - приветствие\n"
            "quiz - выбрать режим тренировки\n"
            "lesson - объяснение темы и задания\n"
            "score - показать количество правильных ответов\n"
            "stop - завершить занятие и показать результат\n"
            "help - показать эту подсказку"
        )

    def _make_simple_expression(self):
        """Создать простой пример."""
        op = random.choice(["+", "-", "*", "/"])

        if op == "+":
            a = random.randint(2, 30)
            b = random.randint(2, 30)
            answer = a + b
            text = f"{a} + {b}"
        elif op == "-":
            a = random.randint(2, 40)
            b = random.randint(2, a)
            answer = a - b
            text = f"{a} - {b}"
        elif op == "*":
            a = random.randint(2, 10)
            b = random.randint(2, 10)
            answer = a * b
            text = f"{a} * {b}"
        else:
            b = random.randint(2, 10)
            answer = random.randint(2, 10)
            a = b * answer
            text = f"{a} / {b}"

        return text, answer

    def _make_hard_expression(self):
        """Создать сложный пример со скобками и отрицательными числами."""
        a = random.randint(2, 9)
        b = random.randint(2, 9)
        c = random.randint(2, 9)
        d = random.randint(2, 6)
        e = random.randint(1, 9)

        # Убираем слишком простые варианты с нулем в скобках
        if c == d:
            c += 1
        if e == d:
            e = e + 1 if e < 9 else e - 1

        # Для деления заранее берем число, которое делится нацело
        q = random.randint(1, 8)
        a_for_div = d * q + c

        expressions = [
            f"{a} + (({b} - {c}) * (-{d}))",
            f"({a} + {b}) * ({c} - {d}) - {e}",
            f"({a} - ({b} + {c})) * (-{d}) + {e}",
            f"{a} - (({b} + {c}) * ({d} - {e}))",
            f"(({a_for_div} - {c}) / {d}) * (-{b}) + {e}",
        ]

        expression = random.choice(expressions)
        # Выражение создано самим ботом, поэтому eval безопасен
        answer = int(eval(expression, {"__builtins__": {}}, {}))
        return expression, answer

    def _make_expression(self):
        """Случайно выбрать простой или сложный пример."""
        if random.random() < 0.5:
            return self._make_simple_expression()
        return self._make_hard_expression()

    def _make_options(self, correct):
        """Создать варианты ответов: 1 правильный и 3 неправильных."""
        options = {correct}
        while len(options) < 4:
            delta = random.randint(-12, 12)
            if delta != 0:
                options.add(correct + delta)

        options = list(options)
        random.shuffle(options)
        return options

    def _reset_quiz(self):
        """Сбросить состояние викторины."""
        self.is_active = False
        self.awaiting_mode = False
        self.mode = None
        self.current_answer = None
        self.current_options = []
        self.deadline = None

    def _reset_lesson(self):
        """Сбросить состояние урока."""
        self.lesson_state = None
        self.lesson_topic = None
        self.lesson_task_index = 0
        self.lesson_score = 0
        self.lesson_total = 0

    def start_quiz(self):
        """Предложить выбрать режим тренировки."""
        # Сбрасываем прошлую тренировку и урок
        self._reset_quiz()
        self._reset_lesson()
        self.score = 0
        self.total = 0
        self.awaiting_mode = True
        self.timed_asked = 0

        return (
            "Выберите режим тренировки:\n"
            "1 - обычная тренировка\n"
            "2 - тренировка на время (10 примеров по 30 секунд)"
        )

    def choose_mode(self, choice):
        """Начать выбранный режим. Вернет None, если режим не распознан."""
        choice = choice.lower().strip()

        if choice in ("1", "обычная", "обычная тренировка", "normal"):
            self.mode = "normal"
            prefix = "Обычная тренировка началась!"
        elif choice in ("2", "на время", "время", "timed"):
            self.mode = "timed"
            prefix = "Тренировка на время началась! 10 примеров по 30 секунд."
        else:
            return None

        self.awaiting_mode = False
        self.is_active = True
        self.score = 0
        self.total = 0
        self.timed_asked = 0
        self.deadline = None

        return prefix + "\n" + self.new_question()

    def new_question(self):
        """Создать новый пример."""
        expression, answer = self._make_expression()

        self.current_answer = answer
        self.current_options = self._make_options(answer)
        self.is_active = True

        if self.mode == "timed":
            self.timed_asked += 1
            self.deadline = time.time() + 30
            return (
                f"Вопрос {self.timed_asked} из {self.timed_total}. "
                f"У вас 30 секунд.\nСколько будет {expression}?"
            )

        self.deadline = None
        return f"Сколько будет {expression}?"

    def start_lesson(self):
        """Показать список тем для изучения."""
        self._reset_quiz()
        self._reset_lesson()
        self.score = 0
        self.total = 0
        self.lesson_state = "topics"

        return (
            "Выберите тему занятия:\n"
            "1 - Площади фигур\n"
            "2 - Дроби\n"
            "3 - Проценты"
        )

    def choose_lesson_topic(self, choice):
        """Выбрать тему и показать объяснение."""
        if self.lesson_state != "topics":
            return None

        choice = choice.lower().strip()
        aliases = {
            "1": 0,
            "площади": 0,
            "площадь": 0,
            "площади фигур": 0,
            "2": 1,
            "дроби": 1,
            "обыкновенные дроби": 1,
            "3": 2,
            "проценты": 2,
            "процент": 2,
        }

        index = aliases.get(choice)
        if index is None:
            for i, lesson in enumerate(LESSONS):
                if choice == lesson["title"].lower():
                    index = i
                    break

        if index is None:
            return None

        self.lesson_topic = LESSONS[index]
        self.lesson_state = "ask_tasks"
        return (
            self.lesson_topic["explanation"]
            + "\n\nРешить задания для закрепления? Напишите «Да» или «Нет»."
        )

    def _current_lesson_task(self):
        """Получить текст текущего задания."""
        tasks = self.lesson_topic["tasks"]
        task = tasks[self.lesson_task_index]
        return f"Задание {self.lesson_task_index + 1} из {len(tasks)}.\n{task['question']}"

    def start_lesson_tasks(self):
        """Начать задания после объяснения темы."""
        if self.lesson_state != "ask_tasks" or not self.lesson_topic:
            return None

        self.lesson_state = "tasks"
        self.lesson_task_index = 0
        self.lesson_score = 0
        self.lesson_total = 0
        return "Отлично! Решаем задания.\n\n" + self._current_lesson_task()

    def skip_lesson_tasks(self):
        """Не решать задания после объяснения."""
        if self.lesson_state != "ask_tasks":
            return None

        title = self.lesson_topic["title"] if self.lesson_topic else "Тема"
        self._reset_lesson()
        return (
            f"Хорошо. Объяснение темы «{title}» завершено. "
            "Напиши lesson, чтобы выбрать другую тему."
        )

    def _normalize_lesson_answer(self, text):
        """Привести ответ к простому виду для сравнения."""
        text = text.lower().strip().replace(" ", "").replace(",", ".")
        for suffix in (
            "кв.см", "см2", "см²", "см^2", "квсм",
            "руб.", "рублей", "рубля", "руб", "%", "единиц",
        ):
            text = text.replace(suffix, "")
        return text.strip(".")

    def _to_number(self, text):
        """Преобразовать число или простую дробь в float."""
        try:
            if "/" in text:
                a, b = text.split("/", 1)
                return float(a) / float(b)
            return float(text)
        except (ValueError, ZeroDivisionError):
            return None

    def _lesson_answer_is_correct(self, user_text, task):
        """Проверить ответ на задание урока."""
        user_answer = self._normalize_lesson_answer(user_text)
        accepted = [self._normalize_lesson_answer(x) for x in task["accept"]]

        if user_answer in accepted:
            return True

        user_number = self._to_number(user_answer)
        if user_number is None:
            return False

        for value in accepted:
            number = self._to_number(value)
            if number is not None and abs(user_number - number) < 1e-9:
                return True

        return False

    def check_lesson_answer(self, user_text):
        """Проверить ответ на задание и выдать следующее."""
        if self.lesson_state != "tasks" or not self.lesson_topic:
            return None

        task = self.lesson_topic["tasks"][self.lesson_task_index]

        if self._lesson_answer_is_correct(user_text, task):
            self.lesson_score += 1
            result = "Правильно! Молодец!"
        else:
            result = f"Неправильно. Правильный ответ: {task['answer']}."

        self.lesson_total += 1
        self.lesson_task_index += 1

        if self.lesson_task_index >= len(self.lesson_topic["tasks"]):
            return result + "\n\n" + self._finish_lesson()

        return result + "\n" + self._current_lesson_task()

    def _finish_lesson(self):
        """Завершить урок и показать результат."""
        title = self.lesson_topic["title"] if self.lesson_topic else "Тема"
        score = self.lesson_score
        total = self.lesson_total
        self._reset_lesson()
        return (
            f"Занятие по теме «{title}» завершено.\n"
            f"Правильных ответов: {score} из {total}."
        )

    def _finish(self):
        """Завершить текущую тренировку."""
        was_timed = self.mode == "timed"
        self.is_active = False
        self.awaiting_mode = False
        self.mode = None
        self.current_answer = None
        self.current_options = []
        self.deadline = None

        title = "Тренировка на время завершена!" if was_timed else "Викторина завершена!"
        return (
            f"{title}\n"
            f"Итоговый результат: {self.score} правильных ответов из {self.total}."
        )

    def _timeout(self):
        """Зафиксировать просроченный ответ и выдать следующий вопрос."""
        correct = self.current_answer
        self.total += 1
        self.deadline = None
        result = f"Время вышло! Правильный ответ: {correct}."

        if self.mode == "timed" and self.total >= self.timed_total:
            return result + "\n" + self._finish()

        return result + "\nСледующий пример: " + self.new_question()

    def check_answer(self, user_text):
        """Проверить ответ пользователя."""
        if self.awaiting_mode:
            return "Сначала выберите режим: 1 - обычная тренировка, 2 - на время."

        if not self.is_active or self.current_answer is None:
            return "Сначала начни тренировку командой quiz."

        # В режиме на время проверяем, не истекли ли 30 секунд
        if self.mode == "timed" and self.deadline is not None:
            if time.time() > self.deadline:
                return self._timeout()

        try:
            user_answer = int(user_text.strip())
        except ValueError:
            return "Пожалуйста, выбери ответ на кнопке или введи число."

        self.total += 1
        self.deadline = None
        correct = self.current_answer

        if user_answer == correct:
            self.score += 1
            result = f"Правильно! Молодец! Очки: {self.score}."
        else:
            result = f"Неправильно. Правильный ответ: {correct}."

        if self.mode == "timed" and self.total >= self.timed_total:
            return result + "\n" + self._finish()

        return result + "\nСледующий пример: " + self.new_question()

    def check_timeout(self):
        """Проверить, не истекло ли время на текущий вопрос."""
        if self.mode != "timed" or not self.is_active or self.deadline is None:
            return None
        if time.time() < self.deadline:
            return None
        return self._timeout()

    def get_score(self):
        """Показать текущий счет."""
        if self.lesson_state == "tasks":
            return f"Задания: {self.lesson_score} из {self.lesson_total}."
        if self.lesson_state == "ask_tasks":
            return "Задания еще не начаты. Ответьте «Да» или «Нет»."
        if self.mode == "timed":
            return (
                f"Правильных ответов: {self.score} из {self.total}. "
                f"Вопрос {self.timed_asked} из {self.timed_total}."
            )
        return f"Правильных ответов: {self.score} из {self.total}."

    def stop_quiz(self):
        """Завершить тренировку или урок и показать итог."""
        if self.lesson_state == "tasks":
            return self._finish_lesson()

        if self.lesson_state is not None:
            self._reset_lesson()
            return "Занятие завершено. Напиши lesson, чтобы выбрать тему заново."

        if self.awaiting_mode:
            self.awaiting_mode = False
            return "Выбор режима отменен. Напиши quiz, чтобы начать заново."

        if not self.is_active and self.total == 0:
            return "Тренировка еще не начиналась. Напиши quiz или lesson."

        return self._finish()
