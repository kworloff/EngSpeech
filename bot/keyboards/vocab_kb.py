from math import ceil

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from services.vocab_service import WORDS_PER_PAGE


def vocab_menu(word_count: int, due_count: int) -> InlineKeyboardMarkup:
    buttons = []
    if due_count > 0:
        buttons.append([InlineKeyboardButton(
            text=f"🃏 Повторять сейчас ({due_count})",
            callback_data="vocab:review:start",
            style="primary",
        )])
    if word_count > 0:
        buttons.append([InlineKeyboardButton(
            text=f"📋 Все слова ({word_count})",
            callback_data="vocab:list:0",
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None


def word_card_front(word_id: int, num: int, total: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="👁 Показать перевод",
            callback_data=f"vocab:reveal:{word_id}:{num}:{total}",
        )
    ]])


def word_card_back(word_id: int, num: int, total: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Знаю", callback_data=f"vocab:know:{word_id}:{num}:{total}", style="success"),
        InlineKeyboardButton(text="❌ Не знаю", callback_data=f"vocab:dontknow:{word_id}:{num}:{total}", style="danger"),
    ]])


def words_list(words, page: int, total: int) -> InlineKeyboardMarkup:
    total_pages = max(1, ceil(total / WORDS_PER_PAGE))
    buttons = []

    # 2 слова в ряд — кнопка удаления
    row = []
    for w in words:
        label = w.word[:18] + "…" if len(w.word) > 18 else w.word
        row.append(InlineKeyboardButton(
            text=f"🗑 {label}",
            callback_data=f"vocab:delete:{w.id}:{page}",
        ))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    # Пагинация
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀", callback_data=f"vocab:list:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="vocab:noop"))
    if (page + 1) * WORDS_PER_PAGE < total:
        nav.append(InlineKeyboardButton(text="▶", callback_data=f"vocab:list:{page + 1}"))
    buttons.append(nav)
    buttons.append([InlineKeyboardButton(text="← Назад", callback_data="vocab:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
