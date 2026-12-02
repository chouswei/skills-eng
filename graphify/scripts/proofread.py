"""Graphify proof-read: broken doc links, stale code names in docs, guessed doc-to-code links.

Runs locally with no AI model. Usage (with Graphify's own Python):
  python proofread.py <repo_root> <out_dir>
Writes <out_dir>/proofread.md and <out_dir>/proofread.json; exit 1 if anything is flagged.
"""
import json, re, sys
from pathlib import Path
from graphify.extract import extract, collect_files

TICK = re.compile(r"`([A-Za-z_][A-Za-z0-9_.:]*)(?:\(\))?`")
CODE_SKIP = {".md", ".markdown", ".mdx"}

def main(root: Path, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    files = collect_files(root, root=root)
    res = extract(files, cache_root=out, root=root)
    nodes = {n["id"]: n for n in res["nodes"]}
    def is_doc(n):
        return Path(str(n.get("source_file") or "")).suffix.lower() in CODE_SKIP
    # 1. broken links / wikilinks: edges to node ids that do not exist, from docs
    broken = [
        {"from": nodes[e["source"]].get("source_file"), "line": e.get("source_location"),
         "target": e.get("target"), "relation": e.get("relation")}
        for e in res["edges"]
        if e.get("target") not in nodes and e.get("source") in nodes and is_doc(nodes[e["source"]])
    ]
    # 2. backtick names in docs with no matching code symbol
    code_names = set()
    for n in nodes.values():
        if not is_doc(n):
            lab = str(n.get("label") or "")
            for part in re.split(r"[.:/]+", lab.replace("()", "")):
                if part:
                    code_names.add(part)
    stale = []
    for p in files:
        if p.suffix.lower() not in CODE_SKIP:
            continue
        in_fence = False
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for m in TICK.finditer(line):
                name = m.group(1)
                last = re.split(r"[.:]+", name)[-1]
                looks_code = m.group(0).endswith("()`") or "_" in last or re.search(r"[a-z][A-Z]", last)
                if looks_code and last not in code_names:
                    stale.append({"file": str(p.relative_to(root)), "line": i, "name": name})
    # 3. guessed doc-to-code links for a person to confirm
    guessed = [
        {"from": nodes[e["source"]].get("label"), "to": nodes[e["target"]].get("label"),
         "file": nodes[e["source"]].get("source_file"), "confidence": e.get("confidence")}
        for e in res["edges"]
        if e.get("source") in nodes and e.get("target") in nodes
        and is_doc(nodes[e["source"]]) and not is_doc(nodes[e["target"]])
        and e.get("confidence") in {"INFERRED", "AMBIGUOUS"}
    ]
    report = {"broken_links": broken, "stale_code_names": stale, "guessed_links": guessed}
    (out / "proofread.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# Proof-read of {root}", ""]
    for key, title in (("broken_links", "Broken links (fix)"), ("stale_code_names", "Code names in docs with no match in code (check)"), ("guessed_links", "Guessed doc-to-code links (confirm)")):
        lines.append(f"## {title}: {len(report[key])}")
        lines += [f"- {json.dumps(x, ensure_ascii=False)}" for x in report[key]] + [""]
    (out / "proofread.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 1 if broken or stale else 0

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
