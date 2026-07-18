import re


def validate_phone(phone: str) -> bool:
    """Проверяет, что номер телефона корректен.
    
    Правила:
    - Удаляем все не-цифровые символы
    - Проверяем, что осталось от 9 до 13 цифр
    - Это покрывает номера вида: +7 999 123-45-67, 8 999 123-45-67,
      375 29 123-45-67 (Беларусь) и т.д.
    """
    if not phone or not phone.strip():
        return False
    
    digits = re.sub(r'\D', '', phone)
    
    return 9 <= len(digits) <= 13


def normalize_phone(phone: str) -> str:

    digits = re.sub(r'\D', '', phone)
    
    if len(digits) == 11 and digits.startswith('8'):
        # 8XXXXXXXXXX -> +7XXXXXXXXXX
        return f"+7{digits[1:]}"
    elif len(digits) == 12 and digits.startswith('375'):
        # 375XXXXXXXXX -> +375XXXXXXXXX
        return f"+{digits}"
    elif len(digits) == 11 and digits.startswith('7'):
        # 7XXXXXXXXXX -> +7XXXXXXXXXX
        return f"+{digits}"
    else:
        return f"+{digits}" if digits.startswith('7') or digits.startswith('375') else digits