class MerchDropError(Exception):
    """Базовий виняток бізнес-логіки проєкту."""


class NotFoundError(MerchDropError):
    """Сутність не знайдено в базі даних."""


class AlreadyExistsError(MerchDropError):
    """Конфлікт унікальності (slug, SKU або комбінація полів уже існує)."""


class InsufficientStockError(MerchDropError):
    """Недостатньо товару на складі для виконання замовлення."""


class InvalidOrderStateError(MerchDropError):
    """Неприпустима операція для поточного статусу замовлення або дропу."""


class InvalidSignatureError(MerchDropError):
    """Невалідний криптографічний підпис платіжного вебхука."""
