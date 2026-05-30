from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    level_test = State()


class LevelTest(StatesGroup):
    in_progress = State()


class Chat(StatesGroup):
    active = State()
    waiting_clarification = State()
