# src/utils/money.py
"""
Денежные вычисления.

Все суммы в БД хранятся в КОПЕЙКАХ (INTEGER), чтобы исключить ошибки
двоичной арифметики с плавающей точкой (float): 0.1 + 0.2 != 0.3,
а 10 + 20 == 30 всегда.

Пользователь вводит и видит рубли; конвертация выполняется только
на границах (UI <-> БД). Внутри БД и бизнес-логики — целые копейки.
"""

# Сколько копеек в одном рубле
KOPECKS_PER_RUBLE = 100


def to_kopecks(rubles) -> int:
    """
    Рубли -> копейки.

    Принимает float, int или строку ("1500", "1 500,50", "500.99").
    Округляет до копейки по правилам математики (0.5 и выше — вверх).

    >>> to_kopecks(500)
    50000
    >>> to_kopecks("1 500,50")
    150050
    >>> to_kopecks(None)
    0
    """
    if rubles is None:
        return 0
    if isinstance(rubles, str):
        text = rubles.replace('\u00a0', '').replace(' ', '').replace('₽', '').strip()
        if not text:
            return 0
        text = text.replace(',', '.')
        rubles = float(text)
    return int(round(float(rubles) * KOPECKS_PER_RUBLE))


def to_rubles(kopecks) -> float:
    """
    Копейки -> рубли (для отображения и числовых виджетов).

    >>> to_rubles(150000)
    1500.0
    >>> to_rubles(None)
    0.0
    """
    if kopecks is None:
        return 0.0
    return kopecks / KOPECKS_PER_RUBLE


def format_rub(kopecks, with_kopecks: bool = False) -> str:
    """
    Копейки -> строка для интерфейса.

    format_rub(150000)        -> "1 500 ₽"
    format_rub(150050, True)  -> "1 500,50 ₽"
    format_rub(123456789)     -> "1 234 568 ₽"
    """
    if kopecks is None:
        kopecks = 0
    rubles = to_rubles(kopecks)
    if with_kopecks:
        text = f"{rubles:,.2f}".replace(",", " ").replace(".", ",")
        return f"{text} ₽"
    text = f"{rubles:,.0f}".replace(",", " ")
    return f"{text} ₽"


def parse_price(text: str) -> int:
    """
    Разбор цены, введённой вручную, сразу в копейки.

    Кидаёт ValueError, если из строки не удалось извлечь число.
    """
    if text is None:
        raise ValueError("Пустая цена")
    cleaned = text.replace('\u00a0', '').replace(' ', '').replace('₽', '').strip()
    if not cleaned:
        raise ValueError("Пустая цена")
    return int(round(float(cleaned.replace(',', '.')) * KOPECKS_PER_RUBLE))
