"""Redact opaque notification tokens from application and Uvicorn access logs."""

import logging
import re

_CALLBACK_TOKEN = re.compile(r"(/billing/callback/[0-9a-fA-F-]+/)[^\s?\"]+")


def redact_callback(value):
    return _CALLBACK_TOKEN.sub(r"\1[redacted]", value) if isinstance(value, str) else value


class BillingLogFilter(logging.Filter):
    def filter(self, record):
        record.msg = redact_callback(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(redact_callback(value) for value in record.args)
        elif isinstance(record.args, dict):
            record.args = {key: redact_callback(value) for key, value in record.args.items()}
        return True
