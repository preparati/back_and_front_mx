import re

import pytest

from app.bot import (
    TOPIC_RULES,
    detect_topic,
    get_bot_reply,
)


@pytest.mark.parametrize(
    ("text", "expected_topic"),
    [
        ("Привет!", "greeting"),
        ("Здравствуйте, добрый день", "greeting"),
        ("Не могу войти в личный кабинет, нет доступа к урокам", "access"),
        ("Когда дедлайн по второму модулю?", "deadlines"),
        ("Как оплатить курс картой?", "payment"),
        ("Хочу вернуть деньги за курс", "refund"),
        ("Когда будет сертификат?", "certificate"),
        ("Видео не грузится, чёрный экран", "tech"),
        ("Во сколько завтра вебинар?", "webinars"),
        ("Как связаться с куратором?", "curator"),
        ("Не понимаю домашнее задание", "homework"),
        ("Что ты умеешь? Нужна помощь", "help"),
        ("Спасибо, пока!", "farewell"),
        ("Расскажите про Марс и Юпитер", "default"),
    ],
)
def test_detect_topic(text: str, expected_topic: str) -> None:
    assert detect_topic(text) == expected_topic


def test_every_topic_has_non_empty_reply() -> None:
    assert len(TOPIC_RULES) == 10
    for topic, keywords, reply in TOPIC_RULES:
        assert topic and keywords and reply
        sample = f"Подскажите, пожалуйста, {keywords[0]}"
        assert detect_topic(sample) == topic, (topic, sample)
        assert get_bot_reply(sample) == reply


@pytest.mark.parametrize(
    "text",
    [
        "привет",
        "как оплатить",
        "верните деньги",
        "не работает видео",
        "где мой сертификат",
        "когда дедлайн",
        "куратор не отвечает",
        "как сдать домашку",
        "во сколько вебинар",
        "нет доступа",
        "помощь",
        "пока",
        "абракадабра",
    ],
)
def test_replies_are_short_friendly_and_safe(text: str) -> None:
    reply = get_bot_reply(text)
    assert reply == reply.strip()
    assert 20 <= len(reply) <= 400
    sentences = [s for s in re.split(r"[.!?]+", reply) if s.strip()]
    assert 1 <= len(sentences) <= 3, reply
    assert reply[-1] in ".!?"


def test_question_case_and_yo_are_normalized() -> None:
    assert detect_topic("ГДЕ МОЙ СЕРТИФИКАТ???") == "certificate"
    assert detect_topic("Платёж не проходит") == "payment"
    assert detect_topic("Черный экран в видео") == "tech"
