"""Build and check the whole-book catalogue. Python 3.9+, standard library."""
import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREFIX = "world-design-history-distillation/"

def index(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("重复编号 " + key)
    return result

def load():
    with zipfile.ZipFile(ROOT / "book.zip") as archive:
        def read(name):
            return json.loads(archive.read(PREFIX + name))
        sources = index(read("sources/registry.json"), "id")
        cards = index(read("units/cards.json"), "id")
        evidence = index(read("evidence/ledger.json"), "evidence_id")
        relations = index(read("relations.json"), "ku_id")
    for path in sorted((ROOT / "additions").glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        for bag, field, key in [(cards,"card","id"), (evidence,"evidence","evidence_id"), (relations,"relation","ku_id")]:
            row = item[field]
            if row[key] in bag:
                raise ValueError(f"{path}: 编号重复 {row[key]}")
            bag[row[key]] = row
    if {s["chapter"] for s in sources.values()} != set(range(1,38)):
        raise ValueError("章节登记不完整")
    result = []
    for cid, card in cards.items():
        ev = evidence[card["evidence"]]
        relation = relations[cid]
        source = sources[ev["source_id"]]
        page = re.search(r"第\s*(\d+)\s*页", ev["source_span"])
        if not page or not 1 <= int(page[1]) <= source["pages"]:
            raise ValueError(f"{cid}: 页码超出章节")
        if ev["ku_id"] != cid or relation["evidence_id"] != ev["evidence_id"] or not ev["original_quote"].strip():
            raise ValueError(f"{cid}: 证据关联错误")
        if any(card[k] != relation[k] for k in ("subject","predicate","object")):
            raise ValueError(f"{cid}: 关系与卡片不一致")
        result.append(dict(volume=source["volume"],chapter=source["chapter"],file=source["file"],card=card,evidence=ev))
    if len(result) != len(evidence) or len(result) != len(relations):
        raise ValueError("存在未配对记录")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check","find","trace","build"])
    parser.add_argument("term", nargs="?")
    parser.add_argument("--chapter", type=int, choices=range(1,38))
    args = parser.parse_args()
    if args.action in ("find","trace") and not args.term:
        parser.error("请输入关键词或知识卡编号")
    rows = load()
    if args.action == "check":
        print(f"{len(set(r['chapter'] for r in rows))} 章，{len(rows)} 组知识卡、关系和证据通过结构检查")
        return
    if args.action == "build":
        (ROOT/"catalog.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已生成 catalog.json")
        return
    matches = [r for r in rows if (args.chapter is None or r["chapter"] == args.chapter) and
               (r["card"]["id"] == args.term if args.action == "trace" else args.term in json.dumps(r,ensure_ascii=False))]
    for r in matches:
        print(json.dumps(r, ensure_ascii=False))
    if not matches:
        raise SystemExit("无匹配记录")

if __name__ == "__main__":
    main()
