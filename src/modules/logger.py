from __future__ import annotations

import logging
import re
import sys
from typing import Optional

# فلتر لإخفاء التوكنات
def filter_tokens(record: logging.LogRecord) -> bool:
    """إخفاء أي توكنات حساسة من السجلات."""
    if record.msg:
        record.msg = re.sub(r'(EAA[A-Za-z0-9]+|IG[A-Za-z0-9]+|act\.[a-zA-Z0-9_-]+|EA[A-Za-z0-9]+)', '***REDACTED***', str(record.msg))
    return True

def get_logger(name: Optional[str] = None, level: int = logging.INFO) -> logging.Logger:
    """إرجاع logger مهيأ مع فلتر التوكنات."""
    logger = logging.getLogger(name or __name__)
    logger.setLevel(level)

    # إضافة معالج إلى console إذا لم يكن موجوداً
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    # إضافة فلتر التوكنات
    logger.addFilter(filter_tokens)

    return logger


def setup_logging(level=logging.INFO):
    """إعداد نظام التسجيل للمشروع"""
    logger = get_logger("main", level)
    logger.info(f"Logging setup complete at level: {level}")
    return logger
