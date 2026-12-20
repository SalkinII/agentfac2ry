#!/usr/bin/env python3
"""Check factory-register.yaml and generate the draw.io diagram and a Confluence HTML body.

Standard library only.

    python3 factory_schema.py factory-register.yaml            # check + generate
    python3 factory_schema.py factory-register.yaml --check    # check only

The register uses a restricted YAML layout (see the file itself):
top-level scalars, a `groups` list of one-line flow mappings, and an `items`
list of block mappings whose `links` are one-line flow mappings.
"""
import html
import pathlib
import re
import sys

LINK_TYPES = {"next", "feeds_back", "linked_to", "guards", "supports"}
ORIGINS = {"sketch", "chris", "claude"}
ORIGIN_TEXT = {"sketch": "Sketch", "chris": "Chris (conversation)", "claude": "Claude (proposal)"}


# ---------- reading the register ----------

def _scalar(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _flow(text):
    """Parse a one-line flow mapping: {a: b, c: "d, e"}."""
    text = text.strip()
    if not (text.startswith("{") and text.endswith("}")):
        raise ValueError(f"expected a flow mapping: {text}")
    out = {}
    for part in re.findall(r'(\w+):\s*("(?:[^"\\]|\\.)*"|[^,]*)', text[1:-1]):
        out[part[0]] = _scalar(part[1])
    return out


def load(path):
    reg = {"groups": [], "items": []}
    section = None
    item = None
    for number, raw in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        try:
            if indent == 0:
                key, _, value = line.partition(":")
                section = key
                if value.strip():
                    reg[key] = _scalar(value)
            elif section == "groups":
                reg["groups"].append(_flow(line[2:]))
            elif section == "items" and indent == 2:
                item = {"links": []}
                reg["items"].append(item)
                key, _, value = line[2:].partition(":")
                item[key.strip()] = _scalar(value)
            elif section == "items" and indent == 4:
                key, _, value = line.partition(":")
                if key != "links":
                    item[key.strip()] = _scalar(value)
            elif section == "items" and indent == 6:
                item["links"].append(_flow(line[2:]))
            else:
                raise ValueError("unexpected layout")
        except ValueError as error:
            raise SystemExit(f"{path}:{number}: {error}")
    return reg


# ---------- check ----------

def check(reg):
    errors = []
    group_ids = [g.get("id") for g in reg["groups"]]
    item_ids = [i.get("id") for i in reg["items"]]
    for ident in set(group_ids + item_ids):
        if (group_ids + item_ids).count(ident) > 1:
            errors.append(f"duplicate id {ident}")
    known = set(group_ids) | set(item_ids)
    for group in reg["groups"]:
        if group.get("origin") not in ORIGINS:
            errors.append(f"group {group.get('id')}: origin missing or unknown")
    for item in reg["items"]:
        ident = item.get("id")
        if not re.fullmatch(r"[A-Z]\d+", ident or ""):
            errors.append(f"item {ident}: id must be a letter plus a number")
        if item.get("group") not in group_ids:
            errors.append(f"item {ident}: unknown group {item.get('group')}")
        elif ident and not ident.startswith(item["group"]):
            errors.append(f"item {ident}: id does not match group {item['group']}")
        if item.get("origin") not in ORIGINS:
            errors.append(f"item {ident}: origin missing or unknown")
        if not item.get("label"):
            errors.append(f"item {ident}: label missing")
        if item.get("review", "human") != "human":
            errors.append(f"item {ident}: review must be 'human' when present")
        for link in item["links"]:
            if link.get("to") not in known:
                errors.append(f"item {ident}: link to unknown id {link.get('to')}")
            if link.get("type") not in LINK_TYPES:
                errors.append(f"item {ident}: unknown link type {link.get('type')}")
            if "origin" in link and link["origin"] not in ORIGINS:
                errors.append(f"item {ident}: unknown link origin {link['origin']}")
    return errors


# ---------- diagram ----------

BOX_W, BOX_H, GAP, PAD, HEAD = 300, 60, 16, 20, 34
ORIGIN_STYLE = {
    "sketch": "strokeColor=#333333;dashed=0;",
    "chris": "strokeColor=#1F5FA8;dashed=1;dashPattern=8 4;",
    "claude": "strokeColor=#A85F1F;dashed=1;dashPattern=2 3;",
}
# column, order within column
COLUMNS = [["A", "C", "B"], ["D"], ["E", "F"], ["G"]]
FLOW = {"next", "feeds_back"}


def _esc(text):
    return html.escape(text, quote=True)


def diagram(reg):
    cells = []
    by_group = {g["id"]: [i for i in reg["items"] if i["group"] == g["id"]] for g in reg["groups"]}
    groups = {g["id"]: g for g in reg["groups"]}
    item_group = {i["id"]: i["group"] for i in reg["items"]}

    def box(ident, value, style, x, y, w, h, parent="1"):
        cells.append(
            f'<mxCell id="{ident}" value="{_esc(value)}" style="{style}" vertex="1" parent="{parent}">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )

    lane_w = BOX_W + 2 * PAD
    x = 40
    for column in COLUMNS:
        y = 80
        for gid in column:
            items = by_group[gid]
            lane_h = HEAD + PAD + len(items) * (BOX_H + GAP) - GAP + PAD
            box(
                f"grp-{gid}", f"{gid} · {groups[gid]['label']}",
                "swimlane;startSize=%d;rounded=1;fontStyle=1;fontSize=13;fillColor=#F2F2F2;html=1;%s"
                % (HEAD, ORIGIN_STYLE[groups[gid]["origin"]]),
                x, y, lane_w, lane_h,
            )
            for index, item in enumerate(items):
                refs = [
                    f"{l['type'].replace('_', ' ')} {l['to']}" for l in item["links"]
                    if not (l["type"] in FLOW and item_group.get(l["to"]) in ("A", "B")
                            and item["group"] in ("A", "B"))
                ]
                value = f"<b>{_esc(item['id'])}</b> {_esc(item['label'])}"
                if item.get("review") == "human":
                    value += " <i>[human review]</i>"
                if refs:
                    value += f"<br><font style=\"font-size:10px\">→ {_esc(', '.join(refs))}</font>"
                box(
                    item["id"], value,
                    "rounded=1;whiteSpace=wrap;html=1;fontSize=12;fillColor=#FFFFFF;strokeWidth=2;"
                    + ORIGIN_STYLE[item["origin"]],
                    PAD, HEAD + PAD + index * (BOX_H + GAP), BOX_W, BOX_H, parent=f"grp-{gid}",
                )
            y += lane_h + 40
        x += lane_w + 120

    edge_no = 0
    for item in reg["items"]:
        if item["group"] not in ("A", "B"):
            continue
        for link in item["links"]:
            if link["type"] not in FLOW or item_group.get(link["to"]) not in ("A", "B"):
                continue
            edge_no += 1
            style = "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;strokeWidth=1.5;"
            same = item_group[link["to"]] == item["group"]
            if link["type"] == "feeds_back":
                style += "dashed=1;exitX=0;exitY=0.5;entryX=0;entryY=0.5;strokeColor=#666666;"
            elif not same:
                style += "exitX=1;exitY=0.5;entryX=1;entryY=0.5;strokeColor=#666666;"
            cells.append(
                f'<mxCell id="e{edge_no}" value="{"" if link["type"] == "next" else "feeds back"}" '
                f'style="{style}" edge="1" parent="1" source="{item["id"]}" target="{link["to"]}">'
                f'<mxGeometry relative="1" as="geometry"/></mxCell>'
            )

    # title and legend
    box("title", f"{reg.get('title', '')} – schema v{reg.get('version', '')}",
        "text;html=1;fontSize=18;fontStyle=1;align=left;", 40, 20, 700, 40)
    lx, ly = 40 + 2 * (lane_w + 120), 80 + sum(
        HEAD + PAD + len(by_group[g]) * (BOX_H + GAP) - GAP + PAD + 40 for g in COLUMNS[2])
    box("legend", "Legend", "swimlane;startSize=%d;rounded=1;fontStyle=1;fillColor=#F2F2F2;html=1;" % HEAD,
        lx, ly, lane_w, HEAD + PAD + 4 * (40 + 10) + PAD)
    rows = [("sketch", "Border: from the sketch"), ("chris", "Border: said by Chris"),
            ("claude", "Border: proposed by Claude")]
    for index, (origin, text) in enumerate(rows):
        box(f"legend-{origin}", text,
            "rounded=1;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FFFFFF;strokeWidth=2;" + ORIGIN_STYLE[origin],
            PAD, HEAD + PAD + index * 50, BOX_W, 40, parent="legend")
    box("legend-ref", "Solid arrow: next step · dashed arrow: feeds back · small text: links to other ids",
        "text;whiteSpace=wrap;html=1;fontSize=11;align=left;", PAD, HEAD + PAD + 150, BOX_W, 40, parent="legend")

    return (
        '<mxfile host="app.diagrams.net"><diagram id="schema" name="Schema">'
        '<mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" page="0"><root>'
        '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) +
        "</root></mxGraphModel></diagram></mxfile>\n"
    )


# ---------- Confluence HTML ----------

def confluence(reg, raw):
    out = [
        f"<p>Concept: Chris (hand-drawn sketch, 2026-12-18). Register version {_esc(reg.get('version', ''))}. "
        "Every item has a stable id, an origin and checked links. The register at the end of this page is the "
        "source of truth; the tables are generated from it.</p>",
        "<p><strong>Origin:</strong> Sketch = on the sketch · Chris = said in conversation · "
        "Claude = proposal by Claude, accepted by Chris unless the note says otherwise.</p>",
    ]
    for group in reg["groups"]:
        out.append(f"<h2>{_esc(group['id'])} · {_esc(group['label'])}</h2>")
        if group.get("note"):
            out.append(f"<p>{_esc(group['note'])} (Origin: {ORIGIN_TEXT[group['origin']]})</p>")
        out.append("<table><tbody><tr><th>Id</th><th>Item</th><th>Origin</th><th>Links</th><th>Note</th></tr>")
        for item in (i for i in reg["items"] if i["group"] == group["id"]):
            links = "<br/>".join(
                _esc(f"{l['type'].replace('_', ' ')} {l['to']}"
                     + (f" ({ORIGIN_TEXT[l['origin']]})" if "origin" in l else ""))
                for l in item["links"]
            )
            label = _esc(item["label"]) + (" <em>(human review)</em>" if item.get("review") else "")
            out.append(
                f"<tr><td><strong>{_esc(item['id'])}</strong></td><td>{label}</td>"
                f"<td>{ORIGIN_TEXT[item['origin']]}</td><td>{links}</td><td>{_esc(item.get('note', ''))}</td></tr>"
            )
        out.append("</tbody></table>")
    out.append("<h2>Register (source of truth)</h2>")
    out.append(f"<pre><code class=\"language-yaml\">{_esc(raw)}</code></pre>")
    return "\n".join(out) + "\n"


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    path = pathlib.Path(argv[1])
    reg = load(path)
    errors = check(reg)
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    links = sum(len(i["links"]) for i in reg["items"])
    print(f"check ok: {len(reg['groups'])} groups, {len(reg['items'])} items, {links} links")
    if "--check" in argv:
        return
    path.with_name("factory-schema.drawio").write_text(diagram(reg), encoding="utf-8")
    path.with_name("factory-schema-confluence.html").write_text(
        confluence(reg, path.read_text(encoding="utf-8")), encoding="utf-8")
    print("wrote factory-schema.drawio, factory-schema-confluence.html")


if __name__ == "__main__":
    main(sys.argv)
