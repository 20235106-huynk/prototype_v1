"""Che mã bí mật nằm trong địa chỉ trước khi uvicorn ghi log truy cập."""

import logging
import re

# Ai có mã trong /share/<mã> hay /files/<mã> đều mở được, còn ?token= của luồng tiến độ (SSE) là
# token đăng nhập, nên không được để lại trong log.
_SECRETS = re.compile(r"(/(?:share|files)/|[?&]token=)[^/?&]+")


class HideSecretPaths(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _SECRETS.sub(r"\1***", arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True


def hide_secret_paths() -> None:
    logging.getLogger("uvicorn.access").addFilter(HideSecretPaths())
