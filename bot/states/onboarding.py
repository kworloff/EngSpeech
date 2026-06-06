from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    level_test = State()


class LevelTest(StatesGroup):
    in_progress = State()


class Chat(StatesGroup):
    active = State()
    waiting_clarification = State()
    waiting_translation = State()


class Vocab(StatesGroup):
    reviewing = State()
    waiting_manual_word = State()
    waiting_custom_vocab_topic = State()


class Lesson(StatesGroup):
    in_progress = State()


class DailyQuiz(StatesGroup):
    answering = State()


class Scenario(StatesGroup):
    waiting_custom_topic = State()


class ContentLesson(StatesGroup):
    waiting_url = State()


class Tools(StatesGroup):
    waiting_image = State()


class DailyCheckin(StatesGroup):
    setting_topic = State()
    answering = State()


class Shadowing(StatesGroup):
    waiting_attempt = State()


class Interview(StatesGroup):
    in_progress = State()


class Duel(StatesGroup):
    in_progress = State()
