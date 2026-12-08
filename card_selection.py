"""Private card selection and truth/bluff declaration flow."""

from dataclasses import dataclass, replace
from enum import StrEnum

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

DECK = tuple(f"{rank} {suit}" for suit in ("♠", "♥", "♦", "♣")
             for rank in ("6", "7", "8", "9", "10", "J", "Q", "K", "A"))


class Phase(StrEnum):
    HAND = "hand"
    INTENT = "intent"
    DECLARE = "declare"
    REVIEW = "review"
    CONFIRMED = "confirmed"


@dataclass(frozen=True)
class ConfirmedMove:
    real_card: str
    declared_card: str
    is_truth: bool


@dataclass(frozen=True)
class Selection:
    phase: Phase = Phase.HAND
    real_index: int | None = None
    declared_index: int | None = None
    intent: str | None = None
    confirmed: ConfirmedMove | None = None


class SelectionError(ValueError):
    """A safe explanation of an invalid action, without private card data."""


def advance_selection(state: Selection, cards: tuple[str, ...], action: str,
                      value: int | None = None) -> Selection:
    """Pure transition: no Telegram calls or mutation. Caller commits after editing."""
    if action == "select" and state.phase == Phase.HAND:
        if value is None or not 0 <= value < len(cards):
            raise SelectionError("Выберите настоящую карту из своей руки.")
        return Selection(phase=Phase.INTENT, real_index=value)

    if action == "truth" and state.phase == Phase.INTENT:
        if state.real_index is None:
            raise SelectionError("Сначала выберите настоящую карту.")
        return replace(state, phase=Phase.REVIEW, intent="truth",
                       declared_index=DECK.index(cards[state.real_index]))

    if action == "bluff" and state.phase == Phase.INTENT:
        if state.real_index is None:
            raise SelectionError("Сначала выберите настоящую карту.")
        return replace(state, phase=Phase.DECLARE, intent="bluff", declared_index=None)

    if action == "claim" and state.phase == Phase.DECLARE:
        if value is None or not 0 <= value < len(DECK):
            raise SelectionError("Выберите карту для заявления.")
        if state.real_index is None or DECK[value] == cards[state.real_index]:
            raise SelectionError("Для обмана выберите карту, отличающуюся от настоящей.")
        return replace(state, phase=Phase.REVIEW, declared_index=value)

    if action == "change_real" and state.phase in {
        Phase.INTENT, Phase.DECLARE, Phase.REVIEW
    }:
        return Selection()

    if action == "change_claim" and state.phase in {Phase.DECLARE, Phase.REVIEW}:
        return replace(state, phase=Phase.INTENT, declared_index=None, intent=None)

    if action == "cancel" and state.phase in {
        Phase.INTENT, Phase.DECLARE, Phase.REVIEW
    }:
        return Selection()

    if action == "confirm" and state.phase == Phase.REVIEW:
        if state.real_index is None or state.declared_index is None:
            raise SelectionError("Сначала выберите настоящую и заявляемую карты.")
        real = cards[state.real_index]
        declared = DECK[state.declared_index]
        is_truth = real == declared
        if state.intent == "truth" and not is_truth:
            raise SelectionError("Для правды заявление должно совпадать с настоящей картой.")
        if state.intent == "bluff" and is_truth:
            raise SelectionError("Для обмана заявление должно отличаться от настоящей карты.")
        return replace(state, phase=Phase.CONFIRMED,
                       confirmed=ConfirmedMove(real, declared, is_truth))

    if action == "new" and state.phase == Phase.CONFIRMED:
        return Selection()

    raise SelectionError("Эта кнопка недоступна на текущем шаге. Используйте текущее окно.")


def selection_text(state: Selection, cards: tuple[str, ...], experiment: int = 2) -> str:
    title = f"MONKEYS CARDS LAB · эксперимент {experiment}\n"
    if state.phase == Phase.HAND:
        return (title + "Шаг 1 из 4. Выберите настоящую карту из своей руки:\n\n"
                + "\n".join(f"{i + 1}. {card}" for i, card in enumerate(cards)))

    assert state.real_index is not None
    real = cards[state.real_index]

    if state.phase == Phase.INTENT:
        return (title + f"Настоящая карта: {real}\n\n"
                "Шаг 2 из 4. Как разыграете карту?\n"
                "«Сказать правду» — заявить эту же карту.\n"
                "«Обмануть» — выбрать другую карту и заявить её группе.")

    if state.phase == Phase.DECLARE:
        return (title + f"Настоящая карта: {real}\n\n"
                "Шаг 3 из 4. Выберите карту, которую заявите группе.\n"
                "Для обмана она должна отличаться от настоящей.")

    if state.phase == Phase.REVIEW:
        assert state.declared_index is not None
        declared = DECK[state.declared_index]
        intent = "ПРАВДА" if state.intent == "truth" else "ОБМАН"
        return (title + "Шаг 4 из 4. Проверьте ход перед публикацией:\n\n"
                f"Режим: {intent}\nНастоящая карта: {real}\n"
                f"Заявление для группы: {declared}\n\n"
                "Нажмите «Подтвердить ход» или измените выбор.")

    if state.phase == Phase.CONFIRMED:
        move = state.confirmed
        assert move is not None
        if experiment == 3:
            return (title + "Ход подтвержден и отправлен в группу.\n\n"
                    f"Настоящая карта: {move.real_card}\n"
                    f"Заявленная карта: {move.declared_card}\n")
        verdict = "Правда: карты совпали." if move.is_truth else "Блеф: карты не совпали."
        return (title + "Тестовый ход подтвержден.\n\n"
                f"Настоящая карта: {move.real_card}\n"
                f"Заявленная карта: {move.declared_card}\n\n"
                f"{verdict}\n\nРезультат показан только вам.\n"
                "Можно начать новый тестовый ход с теми же пятью картами.")

    raise SelectionError("Неизвестный этап выбора.")


def selection_keyboard(state: Selection, cards: tuple[str, ...], nonce: str,
                       version: int, experiment: int = 2) -> InlineKeyboardMarkup:
    def button(text: str, action: str, value: int | None = None) -> InlineKeyboardButton:
        data = f"lab{experiment}:{action}:{nonce}:{version}"
        if value is not None:
            data += f":{value}"
        return InlineKeyboardButton(text=text, callback_data=data)

    if state.phase == Phase.HAND:
        rows = [[button(card, "select", i)] for i, card in enumerate(cards)]
    elif state.phase == Phase.INTENT:
        assert state.real_index is not None
        real = cards[state.real_index]
        rows = [
            [button(f"Сказать правду · {real}", "truth")],
            [button("Обмануть · выбрать другую карту", "bluff")],
            [button("Изменить настоящую карту", "change_real")],
            [button("Отмена", "cancel")],
        ]
    elif state.phase == Phase.DECLARE:
        assert state.real_index is not None
        real = cards[state.real_index]
        alternatives = [card for card in DECK if card != real]
        rows = [[button(card, "claim", DECK.index(card))
                 for card in alternatives[start:start + 4]]
                for start in range(0, len(alternatives), 4)]
        rows += [[button("Изменить настоящую карту", "change_real")],
                 [button("Назад к правде / обману", "change_claim")],
                 [button("Отмена", "cancel")]]
    elif state.phase == Phase.REVIEW:
        rows = [[button("Подтвердить ход", "confirm")],
                [button("Изменить правду / обман", "change_claim")],
                [button("Изменить настоящую карту", "change_real")],
                [button("Отмена", "cancel")]]
    else:
        rows = [[button("Новый тестовый ход", "new")]]
        if experiment == 3:
            rows.insert(0, [button("Обновить / повторить отправку", "status")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
