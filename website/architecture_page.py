"""Render the repository's small, deliberately restricted architecture document.

Only plain paragraphs, headings, simple lists, inline code and HTTPS links
are supported. All user-visible text and link attributes are escaped.
"""
import html
import re
from urllib.parse import urlsplit

INLINE = re.compile(r"\[([^\]\n]+)\]\((https://[^\s()<>\"']+)\)|\x60([^\x60\n]+)\x60")
TITLE = "FrameBridge architecture"
DESCRIPTION = "MCP-native distributed execution runtime for AI agents on Linux: tool routing, durable jobs, persistent terminals and execution evidence."
E = lambda x: html.escape(str(x), quote=True)

def inline(value):
    parts = []
    previous = 0
    for match in INLINE.finditer(value):
        parts.append(E(value[previous:match.start()]))
        label, url, code = match.groups()
        if code is not None:
            parts.append("<code>" + E(code) + "</code>")
        else:
            u = urlsplit(url)
            if (u.scheme != "https" or not u.hostname or u.username is not None
                    or u.password is not None or u.port not in (None, 443)
                    or "\\" in url):
                raise ValueError("Invalid architecture link")
            parts.append('<a href="' + E(url) + '">' + E(label) + "</a>")
        previous = match.end()
    parts.append(E(value[previous:]))
    return "".join(parts)

def render(text):
    if len(text.encode("utf-8")) > 32768:
        raise ValueError("Architecture document too large")
    blocks = re.split(r"\n\s*\n", text.strip())
    if not blocks or blocks.pop(0) != "# " + TITLE:
        raise ValueError("Unexpected architecture title")
    body = ["<h1>" + E(TITLE) + "</h1>"]
    headings = set()
    for block in blocks:
        if block.startswith("## ") and "\n" not in block:
            heading = block[3:]
            if heading in headings:
                raise ValueError("Duplicate architecture heading")
            headings.add(heading)
            body.append("<h2>" + inline(heading) + "</h2>")
        elif all(line.startswith("- ") for line in block.splitlines()):
            body.append("<ul>" + "".join("<li>" + inline(line[2:]) + "</li>"
                                           for line in block.splitlines()) + "</ul>")
        elif "\n" not in block and not block.startswith(("#", "- ")):
            body.append("<p>" + inline(block) + "</p>")
        else:
            raise ValueError("Unsupported architecture document block")
    return "".join(body)
