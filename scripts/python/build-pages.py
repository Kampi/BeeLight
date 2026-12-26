#!/usr/bin/env python3
"""Build the website of the project for GitHub Pages.

The website contains the hardware outputs of a release (KiBot) and the software documentation:

    index.html    Start page with the links to all parts
    hardware/     Hardware outputs of a release
    software/     Software documentation (AsciiDoc as HTML and PDF, Markdown as HTML)

The project is described in 'docs/pages.json':

    {
        "name": "Name of the project",
        "description": "Short description for the start page",
        "documents": ["docs/firmware/index.adoc", "docs/firmware/*.adoc", "firmware/README.md"]
    }

The documents are listed on the start page in the order of 'documents' (paths or glob patterns, every file is used
once). The title is the first heading of a document. The description is the attribute ':description:' (AsciiDoc) or
the first paragraph (Markdown).

AsciiDoc needs 'asciidoctor' and 'asciidoctor-pdf', Markdown needs the Python packages 'markdown-it-py' and
'mdit-py-plugins'. Both are only necessary if the project has such documents.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote

STYLE = """
    :root { --bg: #f5f5f5; --card: #ffffff; --text: #333333; --muted: #666666; --accent: #1f6feb; --line: #dddddd; }
    @media (prefers-color-scheme: dark) {
      :root { --bg: #15181c; --card: #1f2429; --text: #e4e6e8; --muted: #a3a9b0; --accent: #6cb0ff; --line: #3a4047; }
    }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
           max-width: 1000px; margin: 0 auto; padding: 2rem 1rem; line-height: 1.6;
           background: var(--bg); color: var(--text); }
    a { color: var(--accent); }
    h1 { border-bottom: 3px solid var(--accent); padding-bottom: 0.5rem; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 8px;
            padding: 1rem 1.5rem; margin: 1rem 0; }
    .card h3 { margin: 0; }
    .card p { margin: 0.3rem 0 0.6rem; color: var(--muted); }
    .card a { margin-right: 1.2rem; }
    .footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line);
              color: var(--muted); font-size: 0.9rem; }
    img { max-width: 100%; }
    pre { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 1rem; overflow-x: auto; }
    code { font-family: Consolas, Menlo, monospace; font-size: 0.92em; }
    table { border-collapse: collapse; display: block; overflow-x: auto; }
    th, td { border: 1px solid var(--line); padding: 0.4rem 0.8rem; text-align: left; }
    blockquote { margin: 1rem 0; padding: 0.1rem 1rem; border-left: 4px solid var(--accent); color: var(--muted); }
"""


def page(title, body):
    """Return a complete HTML page."""
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <style>{STYLE}  </style>
</head>
<body>
{body}
</body>
</html>
"""


def find_documents(root, patterns):
    """Resolve the paths and patterns to a list of unique files."""
    documents = []
    for pattern in patterns:
        files = sorted(path for path in root.glob(pattern) if path.is_file())
        if not files:
            sys.exit(f"Error: No document found for '{pattern}'")
        for path in files:
            if path.suffix.lower() not in (".adoc", ".md"):
                sys.exit(f"Error: '{path}' is neither AsciiDoc nor Markdown")
            if path not in documents:
                documents.append(path)
    return documents


def page_names(root, documents):
    """Assign a unique file name to every document. A README is named after its directory."""
    names = {}
    for path in documents:
        parts = list(path.relative_to(root).with_suffix("").parts)
        if parts[-1].lower() == "readme" and len(parts) > 1:
            parts.pop()
        depth = 1
        name = parts[-1]
        while name.lower() in (used.lower() for used in names.values()):
            depth += 1
            if depth > len(parts):
                sys.exit(f"Error: No unique name for '{path}'")
            name = "-".join(parts[-depth:])
        names[path] = name
    return names


def read_adoc_header(path):
    """Return the title and the description of an AsciiDoc document."""
    text = path.read_text(encoding="utf-8")
    title = re.search(r"^= (.+)$", text, re.M)
    description = re.search(r"^:description:[ \t]*(.+)$", text, re.M)
    return (title.group(1).strip() if title else path.stem,
            description.group(1).strip() if description else "")


def build_adoc(path, name, output_dir):
    """Convert an AsciiDoc document to HTML and PDF. The images are part of both files."""
    pdf_dir = output_dir / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    subprocess.run(["asciidoctor", "--failure-level", "ERROR", "-a", "data-uri", "-o",
                    str(output_dir / f"{name}.html"), str(path)], check=True)
    subprocess.run(["asciidoctor-pdf", "--failure-level", "ERROR", "-o",
                    str(pdf_dir / f"{name}.pdf"), str(path)], check=True)


def resolve_link(link, path, root, names, repo_url, ref, image=False):
    """Convert a relative link of a Markdown document to a page of the website or to a file on GitHub."""
    if not link or link.startswith("#") or re.match(r"^([a-z][a-z0-9+.-]*:|//)", link, re.I):
        return link
    target, _, anchor = link.partition("#")
    anchor = f"#{anchor}" if anchor else ""
    target = unquote(target)
    base = root if target.startswith("/") else path.parent
    absolute = Path(os.path.normpath(base / target.lstrip("/")))

    for candidate in (absolute, absolute / "README.md"):
        if candidate in names and not image:
            return quote(f"{names[candidate]}.html") + anchor

    try:
        relative = PurePosixPath(absolute.relative_to(root)).as_posix()
    except ValueError:
        return link
    kind = "raw" if image else ("tree" if absolute.is_dir() else "blob")
    return f"{repo_url}/{kind}/{ref}/{quote(relative)}{anchor}"


def build_markdown(path, name, output_dir, context):
    """Convert a Markdown document to HTML and return its title and description."""
    from markdown_it import MarkdownIt
    from mdit_py_plugins.anchors import anchors_plugin

    def slug(text):
        return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")

    converter = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    converter.use(anchors_plugin, max_level=6, slug_func=slug)
    tokens = converter.parse(path.read_text(encoding="utf-8"))

    def fix_html(text):
        return re.sub(r'(<(?:img|a)\b[^>]*?\b(src|href)=")([^"]*)(")',
                      lambda m: m[1] + resolve_link(m[3], *context, image=m[2] == "src") + m[4], text)

    def plain(token):
        return "".join(child.content for child in token.children if child.type in ("text", "code_inline")
                       ) if token.children else token.content

    title = description = ""
    for index, token in enumerate(tokens):
        if token.type == "html_block":
            token.content = fix_html(token.content)
        for child in token.children or []:
            if child.type == "link_open":
                child.attrSet("href", resolve_link(child.attrGet("href"), *context))
            elif child.type == "image":
                child.attrSet("src", resolve_link(child.attrGet("src"), *context, image=True))
            elif child.type == "html_inline":
                child.content = fix_html(child.content)
        if token.type == "heading_open" and token.tag == "h1" and not title:
            title = plain(tokens[index + 1])
        elif token.type == "paragraph_open" and token.level == 0 and title and not description:
            text = " ".join("".join(" " if child.type == "softbreak" else child.content
                                    for child in tokens[index + 1].children
                                    if child.type in ("text", "code_inline", "softbreak")).split())
            # The first sentence is enough for the start page
            description = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0].rstrip(":")

    title = title or name
    body = converter.renderer.render(tokens, converter.options, {})
    navigation = '<p><a href="../index.html">&larr; Overview</a></p>'
    (output_dir / f"{name}.html").write_text(page(title, f"{navigation}\n{body}"), encoding="utf-8")
    return title, description


def card(title, description, links):
    """Return an entry of the start page."""
    items = "".join(f'<a href="{quote(target)}">{html.escape(text)}</a>' for text, target in links)
    text = f"<p>{html.escape(description)}</p>" if description else ""
    return f'<div class="card"><h3>{html.escape(title)}</h3>{text}{items}</div>'


def main():
    parser = argparse.ArgumentParser(description="Build the website of the project for GitHub Pages.")
    parser.add_argument("--output", required=True, type=Path, help="Output directory, must not exist")
    parser.add_argument("--hardware", type=Path, help="Directory with the hardware outputs of a release")
    parser.add_argument("--config", type=Path, default=Path("docs/pages.json"), help="Description of the project")
    parser.add_argument("--repo-url", help="URL of the repository (default: from the GitHub Actions environment)")
    parser.add_argument("--ref", default=os.environ.get("GITHUB_SHA", "HEAD"),
                        help="Commit or branch for the links to the repository")
    args = parser.parse_args()

    root = Path.cwd()
    repo_url = args.repo_url
    if not repo_url:
        if "GITHUB_REPOSITORY" not in os.environ:
            sys.exit("Error: --repo-url is missing")
        repo_url = "{}/{}".format(os.environ.get("GITHUB_SERVER_URL", "https://github.com"),
                                  os.environ["GITHUB_REPOSITORY"])

    config = json.loads(args.config.read_text(encoding="utf-8"))
    documents = find_documents(root, config.get("documents", []))
    if args.hardware and not (args.hardware / "index.html").is_file():
        sys.exit(f"Error: No index.html found in '{args.hardware}'")
    if not args.hardware and not documents:
        sys.exit("Error: Neither hardware outputs nor documents available")

    args.output.mkdir(parents=True)
    name = config["name"]
    body = [f"<h1>{html.escape(name)}</h1>", f"<p>{html.escape(config.get('description', ''))}</p>",
            f'<p><a href="{html.escape(repo_url)}">Repository on GitHub</a></p>']

    if args.hardware:
        shutil.copytree(args.hardware, args.output / "hardware")
        body += ["<h2>Hardware</h2>", card("Hardware documentation",
                                          "Schematic, layout, BoM, 3D views and production data of the latest release.",
                                          [("Open", "hardware/index.html")])]

    if documents:
        output_dir = args.output / "software"
        output_dir.mkdir()
        names = page_names(root, documents)
        body.append("<h2>Software</h2>")
        for path in documents:
            print(f"Building {path.relative_to(root).as_posix()}", flush=True)
            links = [("HTML", f"software/{names[path]}.html")]
            if path.suffix.lower() == ".adoc":
                title, description = read_adoc_header(path)
                build_adoc(path, names[path], output_dir)
                links.append(("PDF", f"software/pdf/{names[path]}.pdf"))
            else:
                title, description = build_markdown(path, names[path], output_dir,
                                                    (path, root, names, repo_url, args.ref))
            body.append(card(title, description, links))

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    body.append(f'<div class="footer">Generated: {generated}</div>')
    (args.output / "index.html").write_text(page(f"{name} Documentation", "\n".join(body)), encoding="utf-8")
    print(f"Website created in '{args.output}'")


if __name__ == "__main__":
    main()
