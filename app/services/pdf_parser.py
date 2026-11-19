"""In-memory PDF parsing and validation service using PyMuPDF (fitz)."""
from __future__ import annotations
import re
import fitz  # PyMuPDF

from app.config import settings
from app.exceptions import FileTooLargeError, InvalidFileTypeError, UnreadablePDFError


def _clean_extracted_text(raw_text: str) -> str:
    """Очищает текст силлабуса от мусорных пробелов, табуляций и лишних переносов строк."""
    # Заменяем неразрывные пробелы и табуляции на обычные пробелы
    text = raw_text.replace("\xa0", " ").replace("\t", " ")
    # Схлопываем множественные горизонтальные пробелы в один
    text = re.sub(r"[ ]{2,}", " ", text)
    # Убираем пробелы в начале и конце каждой строки
    text = re.sub(r" *\n *", "\n", text)
    # Схлопываем 3 и более подряд идущих переносов строк в двойной перенос (абзац)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def validate_and_extract_pdf_text(
    file_bytes: bytes,
    content_type: str | None,
) -> str:
    """Валидирует PDF-файл и извлекает очищенный текст в памяти без записи на диск.

    Args:
        file_bytes: Сырые байты загруженного файла.
        content_type: MIME-тип из заголовка multipart/form-data.

    Returns:
        str: Очищенный текст силлабуса (не более 15 000 символов).

    Raises:
        InvalidFileTypeError: Если MIME-тип не равен 'application/pdf'.
        FileTooLargeError: Если размер файла превышает 10 МБ.
        UnreadablePDFError: Если PDF повреждён, зашифрован или содержит < 100 символов текста.
    """
    if content_type != "application/pdf":
        raise InvalidFileTypeError(
            f"Получен некорректный тип файла '{content_type}'. Загрузите документ в формате PDF (application/pdf)."
        )

    if not file_bytes:
        raise UnreadablePDFError("Загруженный PDF-файл пуст (0 байт).")

    if len(file_bytes) > settings.max_pdf_size_bytes:
        size_mb = round(len(file_bytes) / (1024 * 1024), 2)
        raise FileTooLargeError(
            f"Размер файла составляет {size_mb} МБ, что превышает лимит в 10 МБ."
        )

    try:
        # Открываем документ строго из оперативной памяти (stream=file_bytes)
        with fitz.open(stream=file_bytes, filetype="pdf") as pdf_document:
            if pdf_document.is_encrypted:
                raise UnreadablePDFError(
                    "PDF-документ защищён паролем. Снимите защиту и загрузите файл повторно."
                )

            pages_text: list[str] = []
            for page in pdf_document:
                page_text = page.get_text("text")
                if page_text:
                    pages_text.append(page_text)

    except UnreadablePDFError:
        raise
    except Exception as exc:
        raise UnreadablePDFError(
            f"Ошибка при чтении структуры PDF-файла: {exc}"
        ) from exc

    cleaned_text = _clean_extracted_text("\n".join(pages_text))

    if len(cleaned_text) < settings.min_extracted_chars:
        raise UnreadablePDFError(
            f"Извлечено слишком мало текста ({len(cleaned_text)} симв., минимум — {settings.min_extracted_chars}). "
            "Возможно, силлабус сохранён как скан-картинка без OCR-слоя."
        )

    # Обрезаем текст до 15 000 символов для стабильной и быстрой обработки в LLM
    if len(cleaned_text) > settings.max_extracted_chars:
        cleaned_text = cleaned_text[: settings.max_extracted_chars]

    return cleaned_text
