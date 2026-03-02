def format_legal_response(text: str) -> str:
    """
    Форматирует юридический ответ: удаляет лишние пробелы, нормализует переносы строк и удаляет повторяющиеся символы, такие как ##, ###, ** и подобные.
    """
    if not text:
        return ""
    import re
    # Удаляем последовательности из двух и более * или #, включая комбинации
    text = re.sub(r'[\*#]{2,}', '', text)
    # Удаляем оставшиеся одиночные * и #
    text = re.sub(r'[\*#]', '', text)
    # Разбиваем на строки, удаляем лишние пробелы и пустые строки
    lines = text.splitlines()
    cleaned_lines = [line.strip() for line in lines if line.strip()]
    return '\n'.join(cleaned_lines)