"""{% load readable %}: {{ metadata.updated|readable }} shows 23 Oct 2026, 17:36; {{ cell|links }} makes web addresses
and ORCID iDs clickable (opening in a new tab); {{ text|marked:spans }} marks the words at [start, end] spans (the
plagiarism check's matched words); {{ value|json }} hands data to a page's script."""

import json as json_module
import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from review import project

register = template.Library()
register.filter("readable", project.readable)
LINK = re.compile(r"https?://[^\s<>\"']+[^\s<>\"'.,;:)]|\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b")


@register.filter
def links(value) -> str:
    """Web addresses and ORCID iDs in a text as links that open in a new tab; everything else escaped."""
    text, out, last = str(value), [], 0
    for match in LINK.finditer(text):
        found = match.group(0)
        url = found if found.startswith("http") else f"https://orcid.org/{found}"
        out += [escape(text[last:match.start()]),
                f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(found)}</a>']
        last = match.end()
    out.append(escape(text[last:]))
    return mark_safe("".join(out))


@register.filter
def marked(value, spans) -> str:
    """A text with the parts at the given [start, end] spans in <mark>; everything escaped."""
    text, out, last = str(value), [], 0
    for start, end in sorted(spans or []):
        if start < last or end > len(text):
            continue
        out += [escape(text[last:start]), f"<mark>{escape(text[start:end])}</mark>"]
        last = end
    out.append(escape(text[last:]))
    return mark_safe("".join(out))


@register.filter
def json(value) -> str:
    return mark_safe(escape(json_module.dumps(value)))
