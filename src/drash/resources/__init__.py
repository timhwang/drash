"""Resources: reference material the model can load while it proposes theorems.

Each resource is one Markdown file in this folder.  Its file name is its name.
Its first line is its title, the paragraph after that says in a sentence what
it is, and the whole file is what the model is given if it loads it.

The model is told which resources there are, by name and that one sentence, and
decides for itself whether to load any.  A resource is taken as it stands: what
it says is not checked during a run and needs no citation.

To add a resource, add a file here.
"""
from __future__ import annotations

import pathlib

HERE = pathlib.Path(__file__).parent

#: Where a resource can be read on the web.
HOME = "https://github.com/timhwang/drash/blob/main/src/drash/resources/"

#: The tool the model loads a resource with.
TOOL = "load_resource"


def names() -> list[str]:
    """The names of the resources kept here."""
    return sorted(file.stem for file in HERE.glob("*.md"))


def load(name: str) -> str:
    """The text of a resource.  Raises ``ValueError`` if there is none by that name."""
    name = str(name).strip().lower()
    if name not in names():
        raise ValueError(f"there is no resource named '{name}': the resources are {', '.join(names())}")
    return (HERE / f"{name}.md").read_text(encoding="utf-8").strip()


def title(name: str) -> str:
    """A resource's title: its first line."""
    return load(name).splitlines()[0].lstrip("# ").strip()


def about(name: str) -> str:
    """What a resource is, in a sentence: the paragraph after its title."""
    paragraphs = [" ".join(paragraph.split()) for paragraph in load(name).split("\n\n")]
    return paragraphs[1] if len(paragraphs) > 1 else ""


def page(name: str) -> str:
    """The page where a resource can be read."""
    return f"{HOME}{name}.md"


def menu() -> str:
    """The resources as the model is told of them: one line each, name and what it is."""
    return "\n".join(f"- {name}: {about(name)}" for name in names())


def tool() -> dict:
    """The definition of the tool that loads a resource, for the model."""
    return {"name": TOOL,
            "description": "Load one of the resources kept with this study, by name. Returns its text. Loading "
                           "is free and does not count against anything.",
            "strict": True,
            "input_schema": {"type": "object", "additionalProperties": False, "required": ["name"],
                             "properties": {"name": {"type": "string", "enum": names()}}}}
