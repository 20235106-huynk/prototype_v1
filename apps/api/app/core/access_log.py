"""Che mã bí mật nằm trong đường dẫn trước khi uvicorn ghi log truy cập."""

import logging
import re

# Ai có mã trong /share/<mã> hay /files/<mã> đều mở được, nên không được để lại trong log.
_SECRET_PATHS = re.compile(r"(/(?:share|files)/)[^/?]+")


class HideSecretPaths(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _SECRET_PATHS.sub(r"\1***", arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True


def hide_secret_paths() -> None:
    logging.getLogger("uvicorn.access").addFilter(HideSecretPaths())
