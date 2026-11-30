"""Server-side input validation shared by all serializers.

The frontend validates too, but only for usability: the backend never trusts it.
"""
import re
import unicodedata

from rest_framework import serializers

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: str, *, multiline: bool = False) -> str:
    """Normalise Unicode, strip surrounding whitespace and reject control
    characters / NUL bytes (which break logs, DBs and some parsers).

    HTML is *not* stripped: it is stored as plain text and rendered escaped by
    React, so `<script>` shows up literally instead of executing.
    """
    if value is None:
        return value
    value = unicodedata.normalize("NFKC", str(value)).strip()
    if _CONTROL.search(value):
        raise serializers.ValidationError("Contains invalid control characters.")
    if not multiline and ("\n" in value or "\r" in value):
        raise serializers.ValidationError("Must be a single line.")
    return value


class CleanCharField(serializers.CharField):
    def __init__(self, *args, multiline: bool = False, **kwargs):
        self.multiline = multiline
        super().__init__(*args, **kwargs)

    def to_internal_value(self, data):
        if not isinstance(data, str):
            raise serializers.ValidationError("Must be text.")
        return super().to_internal_value(clean_text(data, multiline=self.multiline))
