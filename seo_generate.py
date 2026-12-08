#!/usr/bin/env python3
"""Generate search metadata and a sitemap for the published HTML pages."""

import argparse
import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
BASE = "https://andyhung11.github.io/Copilot-in-1mins/"
BEGIN = b"<!-- SEO-GENERATED-START -->"
END = b"<!-- SEO-GENERATED-END -->"
EXCLUDED = ("_sample_render/", "_tools/")
CUSTOM_TITLES = {
    "portal.html": "Power of Copilot｜Microsoft 365 Copilot 學習資源",
    "CoworkPlaybook/index.html": "Copilot Cowork 練習手冊｜產業情境與工作流程",
    "CoworkPlaybook/playbook-all.html": "Copilot Cowork 練習手冊｜所有產業情境",
    "CoworkPlaybook/playbook-generic.html": "Copilot Cowork 練習手冊｜通用工作情境",
    "CoworkPlaybook/playbook-aviation-eng.html": "Copilot Cowork 練習手冊｜航空業",
    "CoworkPlaybook/playbook-finance-fhc.html": "Copilot Cowork 練習手冊｜金融業",
    "CoworkPlaybook/playbook-government-services.html": "Copilot Cowork 練習手冊｜政府服務",
    "CoworkPlaybook/playbook-manufacturing-adv.html": "Copilot Cowork 練習手冊｜製造業",
    "CoworkPlaybook/playbook-retail-channels.html": "Copilot Cowork 練習手冊｜零售通路",
    "CoworkPlaybook/playbook-telecom-netops.html": "Copilot Cowork 練習手冊｜電信網路營運",
}
DESCRIPTIONS = {
    "portal.html": "探索 Microsoft 365 Copilot 練習手冊、Agent、提示詞、Cowork、Agent Builder 與 Copilot Connector 學習資源。",
    "index.html": "瀏覽 Microsoft 365 Copilot 的 Agent 與提示詞範例，透過三語實作內容探索工作情境。",
    "index_v2.html": "探索 Microsoft 365 Copilot 的 Agent 與提示詞範例，依情境和工具查找三語實作內容。",
    "AgentBuilder/knowledge.html": "認識 Microsoft 365 Copilot Agent Builder 的知識來源、知識設定與授權需求。",
    "CopilotConnectors/intro.html": "透過企業情境認識 Copilot Connector 如何連接組織資料，延伸 Microsoft 365 Copilot 的能力。",
    "CopilotConnectors/index.html": "認識 Copilot Connector 的索引與即時查詢類型，探索 Microsoft 與夥伴提供的連接器。",
    "CopilotConnectors/admin-guide.html": "Copilot Connector 管理員指南：從規劃、導入、設置到管理與治理。",
    "CoworkPlaybook/index.html": "探索 Copilot Cowork 實戰練習手冊，透過產業與通用情境練習跨角色協作工作流程。",
    "CoworkPlaybook/Skills/Cowork_Skills.html": "探索 Copilot Cowork 自訂技能範例、用途、工作流程與下載資源。",
    "CoworkPlaybook/PlugIns/cowork-plugins.html": "探索 Copilot Cowork 外掛程式與技能範例，了解組合方式及下載資源。",
    "CopilotinWord/index.html": "透過練習情境與提示詞範例，學習 Microsoft 365 Copilot in Word。",
    "Agent_Christmas_Advent_Calendar.html": "透過聖誕倒數挑戰探索 Microsoft 365 Copilot Agents 的實用情境。",
}
ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
ET.register_namespace("xhtml", "http://www.w3.org/1999/xhtml")


def url(path):
    filename, separator, query = path.partition("?")
    return BASE + quote(filename, safe="/") + (separator + query if separator else "")


def tracked_pages():
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.html"], cwd=ROOT
    )
    pages = sorted(
        p.decode("utf-8") for p in raw.split(b"\0")
        if p and not p.decode("utf-8").startswith(EXCLUDED)
        and not re.fullmatch(r"google[0-9a-f]{16}\.html", p.decode("utf-8"), re.I)
    )
    missing = [p for p in pages if not (ROOT / p).is_file()]
    if missing:
        raise RuntimeError(f"Missing tracked pages: {missing[:10]}")
    return pages


def translations(pages):
    text = (ROOT / "index_v2.html").read_text(encoding="utf-8-sig")
    match = re.search(
        r'<script id="CATALOG" type="application/json">(.*?)</script>',
        text, re.S,
    )
    if not match:
        raise RuntimeError("Newsletter catalog not found")
    catalog = json.loads(match.group(1))
    result = {}
    for kind in ("Agent", "Prompt"):
        for version in ("v1", "v2"):
            for entry in catalog[f"{kind}_{version}"]:
                group = {
                    "zh-Hant": entry["file"],
                    "zh-Hans": entry["zh_cn_file"],
                    "en": entry["en_file"],
                }
                if any(path not in pages for path in group.values()):
                    raise RuntimeError(f"Missing language version for {entry['seq']}")
                for path in group.values():
                    if path in result:
                        raise RuntimeError(f"Duplicate catalog path: {path}")
                    result[path] = group
    for name in ("Basic", "Pro"):
        group = {
            "zh-Hant": f"{name}/index.html?lang=zh-Hant",
            "zh-Hans": f"{name}/zh-cn/index.html?lang=zh-Hans",
            "en": f"{name}/en/index.html?lang=en",
        }
        for alternate in group.values():
            path = alternate.split("?", 1)[0]
            if path not in pages:
                raise RuntimeError(f"Missing handbook: {path}")
            result[path] = group
    return result


def canonical(path, groups):
    if path.startswith(("Basic/", "Pro/")):
        for alternate in groups[path].values():
            if alternate.split("?", 1)[0] == path:
                return alternate
        raise RuntimeError(f"Missing canonical language URL: {path}")
    return path


def description(path, title):
    if path in DESCRIPTIONS:
        return DESCRIPTIONS[path]
    if path.startswith("CoworkPlaybook/playbook-"):
        return f"{title}：以實際工作情境探索 Copilot Cowork 的協作流程。"
    if path.startswith("zh-cn/") or "/zh-cn/" in path:
        return f"{title}：探索 Microsoft 365 Copilot 的实用案例与学习资源。"
    if path.startswith("en/") or "/en/" in path:
        return f"{title}: Explore practical Microsoft 365 Copilot examples and learning resources."
    return f"{title}：探索 Microsoft 365 Copilot 的實用範例與學習資源。"


def update_page(path, groups):
    file = ROOT / path
    content = file.read_bytes()
    pattern = re.compile(re.escape(BEGIN) + b".*?" + re.escape(END) + b"\\r?\\n?", re.S)
    content = pattern.sub(b"", content)
    title_match = re.search(b"<title\\b[^>]*>(.*?)</title\\s*>", content, re.I | re.S)
    if not title_match:
        raise RuntimeError(f"Title missing: {path}")
    title = CUSTOM_TITLES.get(
        path, html.unescape(title_match.group(1).decode("utf-8")).strip()
    )
    if path in CUSTOM_TITLES:
        replacement = b"<title>" + html.escape(title).encode("utf-8") + b"</title>"
        content = content[:title_match.start()] + replacement + content[title_match.end():]
        title_match = re.search(b"<title\\b[^>]*>(.*?)</title\\s*>", content, re.I | re.S)
    head = content[:content.lower().find(b"</head>")]
    lines = [BEGIN.decode()]
    if not re.search(rb'<meta\s+[^>]*name=["\']description["\']', head, re.I):
        lines.append(
            f'<meta name="description" content="{html.escape(description(path, title), quote=True)}">'
        )
    if not re.search(rb'<link\s+[^>]*rel=["\']canonical["\']', head, re.I):
        lines.append(
            f'<link rel="canonical" href="{html.escape(url(canonical(path, groups)), quote=True)}">'
        )
    if path in groups and re.search(rb'\bhreflang\s*=', head, re.I):
        raise RuntimeError(f"Existing hreflang requires review: {path}")
    for lang, alternate in groups.get(path, {}).items():
        lines.append(
            f'<link rel="alternate" hreflang="{lang}" href="{url(alternate)}">'
        )
    lines.append(END.decode())
    insertion = ("\n" + "\n".join(lines)).encode("utf-8")
    new = content[:title_match.end()] + insertion + content[title_match.end():]
    if new != file.read_bytes():
        file.write_bytes(new)


def write_sitemap(pages, groups):
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    xhtml = "{http://www.w3.org/1999/xhtml}"
    tree = ET.Element(ns + "urlset")
    for path in pages:
        node = ET.SubElement(tree, ns + "url")
        ET.SubElement(node, ns + "loc").text = url(canonical(path, groups))
        for lang, alternate in groups.get(path, {}).items():
            ET.SubElement(node, xhtml + "link", {
                "rel": "alternate", "hreflang": lang, "href": url(alternate)
            })
    ET.indent(tree, space="  ")
    ET.ElementTree(tree).write(
        ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append", help="Update a selected tracked page")
    args = parser.parse_args()
    pages = tracked_pages()
    groups = translations(set(pages))
    selected = args.only or pages
    unknown = set(selected) - set(pages)
    if unknown:
        raise RuntimeError(f"Unknown pages: {sorted(unknown)}")
    for path in selected:
        update_page(path, groups)
    write_sitemap(pages, groups)
    print(f"Updated {len(selected)} pages; sitemap contains {len(pages)} pages.")


if __name__ == "__main__":
    main()
