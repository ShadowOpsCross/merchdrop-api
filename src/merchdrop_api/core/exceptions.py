class MerchDropError(Exception):
    """Базовий виняток бізнес-логіки проєкту."""


class NotFoundError(MerchDropError):
    """Сутність не знайдено в базі даних."""


class AlreadyExistsError(MerchDropError):
    """Конфлікт унікальності (slug, SKU або комбінація полів уже існує)."""