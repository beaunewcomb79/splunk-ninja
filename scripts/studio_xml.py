#!/usr/bin/env python3
"""The XML envelope Splunk stores a Dashboard Studio definition in.

This is the only place that builds it. Usage from the shell:
    python3 scripts/studio_xml.py <dashboard.json> [dark|light]     # writes <dashboard>.xml
    python3 scripts/studio_xml.py --print <dashboard.json> [dark|light]
"""

import json
import pathlib
import sys
from xml.sax.saxutils import escape


def wrap(definition, theme="dark", title=None, description=None):
    """Return the envelope for a definition, given as a dict or as JSON text."""
    data = json.loads(definition) if isinstance(definition, str) else definition
    # "]]>" would end the CDATA block early. In JSON it can only occur inside a
    # string, where > may be written as an escape.
    body = json.dumps(data, indent=4, ensure_ascii=False).replace("]]>", "]]\\u003e")
    label = data.get("title", "") if title is None else title
    about = data.get("description", "") if description is None else description
    return (
        f'<dashboard version="2" theme="{theme}">\n'
        f"    <label>{escape(label or '')}</label>\n"
        f"    <description>{escape(about or '')}</description>\n"
        f"    <definition><![CDATA[\n{body}\n    ]]></definition>\n"
        f"</dashboard>"
    )


def write_xml(json_path, theme="dark"):
    """Write the .xml file that belongs to a dashboard .json file; return its path."""
    json_path = pathlib.Path(json_path)
    xml_path = json_path.with_suffix(".xml")
    xml_path.write_text(wrap(json_path.read_text(encoding="utf-8"), theme), encoding="utf-8")
    return str(xml_path)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--print"]
    if not args or len(args) > 2 or (len(args) == 2 and args[1] not in ("dark", "light")):
        sys.exit(__doc__)
    xml_theme = args[1] if len(args) == 2 else "dark"
    if "--print" in sys.argv:
        print(wrap(pathlib.Path(args[0]).read_text(encoding="utf-8"), xml_theme))
    else:
        print(write_xml(args[0], xml_theme))
