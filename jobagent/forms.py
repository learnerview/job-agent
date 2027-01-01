import re
from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Field:
    tag: str
    kind: str
    name: str
    identifier: str
    label: str
    placeholder: str = ""
    required: bool = False
    options: list[str] = field(default_factory=list)

    @property
    def hint(self):
        return " ".join(filter(None, [self.label, self.placeholder, self.name, self.identifier])).lower()


class FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = []
        self._label = ""
        self._label_for = ""
        self._labels_by_for = {}
        self._capture_label = False
        self._current = None
        self._option = ""
        self._capture_option = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "label":
            self._label = ""
            self._label_for = attrs.get("for", "")
            self._capture_label = True
        elif tag in ("input", "textarea", "select"):
            kind = (attrs.get("type") or ("select" if tag == "select" else "text")).lower()
            if kind in ("hidden", "submit", "button", "reset", "image"):
                return
            identifier = attrs.get("id", "")
            label = self._label or self._labels_by_for.get(identifier, "")
            item = Field(tag, kind, attrs.get("name", ""), identifier,
                         label, attrs.get("placeholder", ""), "required" in attrs)
            self.fields.append(item)
            self._current = item
        elif tag == "option" and self._current is not None:
            self._option = ""
            self._capture_option = True

    def handle_data(self, data):
        if self._capture_label:
            self._label += data
        if self._capture_option:
            self._option += data

    def handle_endtag(self, tag):
        if tag == "label":
            self._capture_label = False
            if self._label_for:
                self._labels_by_for[self._label_for] = " ".join(self._label.split())
            self._label = ""
        elif tag == "option" and self._capture_option:
            if self._current is not None and self._option.strip():
                self._current.options.append(" ".join(self._option.split()))
            self._capture_option = False
        elif tag in ("input", "textarea", "select"):
            self._current = None


def parse_form(html):
    parser = FormParser()
    parser.feed(html or "")
    return parser.fields


RULES = [
    (r"full.?name|your name|candidate name|applicant name|\bname\b", lambda c: c["profile"].field("name")),
    (r"e.?mail", lambda c: c["profile"].field("email")),
    (r"phone|mobile|contact number", lambda c: c["profile"].field("phone")),
    (r"linkedin", lambda c: c["profile"].link("linkedin")),
    (r"github|portfolio", lambda c: c["profile"].link("github")),
    (r"city|location|address", lambda c: c["profile"].field("location")),
    (r"years.*experience|experience.*years", lambda c: "0"),
    (r"position|role|job title", lambda c: c["job"].title),
    (r"company", lambda c: c["job"].company),
    (r"skills|technologies", lambda c: ", ".join(c["scored"]["covered"][:10])),
    (r"cover.?letter|why|motivation|about you|additional information", lambda c: c["cover"]),
]


def autofill(fields, profile, job, scored, cover):
    context = {"profile": profile, "job": job, "scored": scored, "cover": cover}
    result = []
    for item in fields:
        hint = item.hint
        value, source, status = None, "profile", "filled"
        if item.kind == "file":
            value, source, status = None, "manual", "manual"
        else:
            for pattern, resolver in RULES:
                if re.search(pattern, hint):
                    value = resolver(context)
                    source = "matched:" + pattern
                    break
            if value is None:
                source, status = "manual", "manual"
            elif item.options:
                match = next((option for option in item.options if str(value).lower() in option.lower()), None)
                if match is None:
                    status = "manual"
                    source = "no matching option"
                else:
                    value = match
        result.append({"name": item.name or item.identifier or item.label, "label": item.label or item.name,
                       "kind": item.kind, "value": value, "source": source, "status": status})
    return result
