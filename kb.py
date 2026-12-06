"""Local, evidence-backed design history knowledge base (Python 3.10+)."""

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT / "data" / "library.json"
INBOX = ROOT / "inbox"
OUTPUT = ROOT / "outputs"
TEMPLATE = ROOT / "templates" / "graph.html"
EDGE_FIELDS = ("id", "year", "source", "relation", "target", "source_id", "locator", "quote", "evidence")
CSV_FIELDS = ("行号", "时间", "主语", "关系", "宾语", "来源编号", "来源位置", "原文短引文", "证据转述")


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 字段重复：{key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_json)


def write_text(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        file.write(value)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def required_text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def check_source(source_id, source):
    if not re.fullmatch(r"S[1-9]\d*", source_id):
        raise ValueError(f"来源编号应为 S 加正整数：{source_id}")
    if not isinstance(source, dict) or not required_text(source.get("reference")):
        raise ValueError(f"{source_id} 缺少完整书目或馆藏出处")
    if not required_text(source.get("type")):
        raise ValueError(f"{source_id} 缺少来源类型")
    url = source.get("url")
    local = source.get("local_file")
    if not (url or local):
        raise ValueError(f"{source_id} 至少应有网址或本地资料")
    if url and (not isinstance(url, str) or urlsplit(url).scheme != "https" or not urlsplit(url).hostname):
        raise ValueError(f"{source_id} 的网址应为有效的 HTTPS 资料链接")
    if local:
        if not isinstance(local, str) or not local.startswith(("02-sources/", "sources/")) or "\\" in local:
            raise ValueError(f"{source_id} 的本地资料应位于 02-sources/ 或旧版 sources/")
        relative = PurePosixPath(local)
        path = ROOT.joinpath(*relative.parts).resolve()
        if ".." in relative.parts or not path.is_relative_to((ROOT / relative.parts[0]).resolve()) or not path.is_file():
            raise ValueError(f"{source_id} 找不到本地资料：{local}")


def index_unique(items, field, label):
    result = {}
    for item in items:
        if not isinstance(item, dict) or not required_text(item.get(field)):
            raise ValueError(f"{label}须包含非空字段 {field}")
        key = item[field]
        if key in result:
            raise ValueError(f"{label}重复：{key}")
        result[key] = item
    return result


def validate(library):
    if library.get("schema") != 1 or not required_text(library.get("topic")):
        raise ValueError("知识库版本或主题无效")
    if not isinstance(library.get("scope_note"), str):
        raise ValueError("缺少研究范围说明")
    kinds = set(library["node_kinds"])
    if kinds != {"产品与空间", "概念与风格", "机构", "人物与群体", "受众与结果", "展览与文本"}:
        raise ValueError("节点类别须与当前图谱的六类配色一致")
    sources = library["sources"]
    for source_id, source in sources.items():
        check_source(source_id, source)
    nodes = index_unique(library["nodes"], "id", "实体名称")
    edges = index_unique(library["edges"], "id", "关系编号")
    allowed = set(library["relation_types"])
    exclusive = set(library["conflict_review_relations"])
    if not exclusive <= allowed:
        raise ValueError("冲突筛查规则引用了未知关系类型")
    seen_facts = {}
    same_subject = {}
    for node in nodes.values():
        if node.get("kind") not in kinds:
            raise ValueError(f"实体类别无效：{node['id']}")
    for edge_id, edge in edges.items():
        if not re.fullmatch(r"E\d{2,}", edge_id):
            raise ValueError(f"关系编号格式无效：{edge_id}")
        missing = [field for field in EDGE_FIELDS if not required_text(edge.get(field))]
        if missing:
            raise ValueError(f"{edge_id} 缺少字段：{', '.join(missing)}")
        if edge["source"] not in nodes or edge["target"] not in nodes:
            raise ValueError(f"{edge_id} 引用了未登记的实体")
        if edge["source_id"] not in sources:
            raise ValueError(f"{edge_id} 引用了未登记的来源")
        if edge["relation"] not in allowed:
            raise ValueError(f"{edge_id} 使用未登记的关系类型：{edge['relation']}")
        fact = tuple(edge[field] for field in ("year", "source", "relation", "target"))
        if fact in seen_facts:
            raise ValueError(f"{edge_id} 与 {seen_facts[fact]} 重复。请在原条目中处理补证。")
        seen_facts[fact] = edge_id
        if edge["relation"] in exclusive and fact[:3] in same_subject:
            previous = same_subject[fact[:3]]
            raise ValueError(f"{edge_id} 与 {previous} 存在疑似冲突。请核对适用范围、时间和来源后再录入。")
        same_subject[fact[:3]] = edge_id
    index_unique(library["review_log"], "candidate_id", "已处理候选编号")


def graph_data(library):
    sources = {key: value["reference"] for key, value in library["sources"].items()}
    return {
        "topic": library["topic"],
        "sources": sources,
        "source_details": library["sources"],
        "nodes": library["nodes"],
        "edges": library["edges"],
        "statistics": {
            "sources": len(sources),
            "legacy_relation_units": len(library["edges"]),
            "edges": len(library["edges"]),
            "nodes": len(library["nodes"]),
            "relation_types": len({edge["relation"] for edge in library["edges"]}),
            "node_kinds": len({node["kind"] for node in library["nodes"]}),
            "relations_with_source_fields": len(library["edges"]),
            "candidate_reviews_logged": len(library["review_log"]),
        },
    }


def render_outputs(library):
    validate(library)
    graph = graph_data(library)
    stats = graph["statistics"]
    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer)
    writer.writerow(CSV_FIELDS)
    writer.writerows([edge[field] for field in EDGE_FIELDS] for edge in graph["edges"])
    template = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c")
    badge = f"{stats['edges']} 条关系 · {stats['nodes']} 个节点 · {stats['sources']} 项资料"
    year_values = sorted({edge["year"] for edge in graph["edges"] if re.fullmatch(r"\d{4}", edge["year"])})
    options = "".join(f'<option value="{year}">{year}</option>' for year in year_values)
    viewer = template.replace("__GRAPH_BADGE__", badge).replace("__YEAR_OPTIONS__", options)
    viewer = viewer.replace("__EXACT_YEARS__", json.dumps(year_values)).replace("__GRAPH_DATA__", payload)
    counts = Counter(edge["source_id"] for edge in graph["edges"])
    summary = [
        f"# {library['topic']}建库统计", "", library["scope_note"], "",
        f"- 资料 {stats['sources']} 项，带证据的原命题关系 {stats['edges']} 条。按独立知识卡统计时见分层知识库。",
        f"- 实体 {stats['nodes']} 个，已用实体类别 {stats['node_kinds']} 类，已用关系类型 {stats['relation_types']} 种。",
        f"- 来源定位、短引文、转述齐全 {stats['relations_with_source_fields']} 条。该项为字段检查。",
        f"- 系统上线后的候选处理记录 {stats['candidate_reviews_logged']} 条。原有课程记录单独保存。",
        "", "## 来源分布", "",
        *[f"- {source_id}：{counts[source_id]} 条。{entry['reference']}" for source_id, entry in library["sources"].items()],
    ]
    write_text(OUTPUT / "知识关系.csv", "\ufeff" + csv_buffer.getvalue())
    write_json(OUTPUT / "知识图谱.json", graph)
    write_text(OUTPUT / "动态知识图谱.html", viewer)
    write_text(OUTPUT / "建库统计.md", "\n".join(summary) + "\n")


def candidate_path(candidate_id):
    if not isinstance(candidate_id, str) or not re.fullmatch(r"C\d{2,}", candidate_id):
        raise ValueError("候选编号应为 C 加至少两位数字，例如 C01")
    return INBOX / f"{candidate_id}.json"


def propose(library, candidate, previous):
    operation = candidate.get("operation")
    if operation not in ("add", "revise") or not required_text(candidate.get("reason")):
        raise ValueError("候选须注明操作 add/revise 和处理理由 reason")
    reviewed = index_unique(library["review_log"], "candidate_id", "已处理候选编号")
    if candidate["candidate_id"] in reviewed:
        raise ValueError(f"候选已处理：{candidate['candidate_id']}")
    edge = candidate["edge"]
    if not isinstance(edge, dict) or set(edge) != set(EDGE_FIELDS):
        raise ValueError("候选关系字段应与样例中 edge 的九项字段一致")
    existing = index_unique(library["edges"], "id", "关系编号")
    former = existing.get(edge["id"])
    if operation == "add" and former is not None:
        raise ValueError(f"新增关系编号已用：{edge['id']}")
    if operation == "revise" and (former is None or former != previous):
        raise ValueError(f"{edge['id']} 的正式记录与候选的修订基线不一致，请重新检查并另建候选")
    if operation == "revise" and former == edge:
        raise ValueError("修订候选与正式记录内容完全一致")
    new_sources = candidate.get("new_sources", {})
    overlap = set(new_sources) & set(library["sources"])
    if overlap:
        raise ValueError(f"新增来源编号已用：{', '.join(sorted(overlap))}")
    merged = dict(library)
    merged["sources"] = {**library["sources"], **new_sources}
    merged["nodes"] = library["nodes"] + candidate.get("new_nodes", [])
    merged["edges"] = list(existing.values()) + [edge]
    if operation == "revise":
        existing[edge["id"]] = edge
        merged["edges"] = list(existing.values())
    validate(merged)
    return merged


def stage(library, path):
    candidate = read_json(path)
    target = candidate_path(candidate["candidate_id"])
    if target.exists():
        raise ValueError(f"候选文件已存在：{target.name}")
    previous = next((edge for edge in library["edges"] if edge["id"] == candidate["edge"]["id"]), None)
    propose(library, candidate, previous)
    write_json(target, {"candidate": candidate, "previous": previous})
    print(f"已暂存 {target.stem}。使用 review {target.stem} 查看证据与修订差异。")


def pending(library, candidate_id):
    item = read_json(candidate_path(candidate_id))
    if item["candidate"]["candidate_id"] != candidate_id:
        raise ValueError("候选文件名与内部编号不一致")
    return item, propose(library, item["candidate"], item["previous"])


def apply_review(library, options):
    item, merged = pending(library, options.candidate_id)
    for value in (options.reviewed_by, options.note):
        if not required_text(value):
            raise ValueError("请填写复核者姓名及有内容的原文核查记录")
    reviewed_on = date.fromisoformat(options.reviewed_on).isoformat()
    if options.reviewed_on != reviewed_on:
        raise ValueError("复核日期应使用 YYYY-MM-DD")
    candidate = item["candidate"]
    merged["review_log"] = library["review_log"] + [{
        "candidate_id": options.candidate_id,
        "operation": candidate["operation"],
        "reason": candidate["reason"],
        "reviewed_by": options.reviewed_by,
        "reviewed_on": reviewed_on,
        "review_note": options.note,
        "previous": item["previous"],
        "accepted_edge": candidate["edge"],
    }]
    validate(merged)
    write_json(LIBRARY, merged)
    print(f"{options.candidate_id} 已入库。使用 build 刷新导出文件。")


def parser():
    result = argparse.ArgumentParser(description="瑞典日用设计改革知识库")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="检查正式库字段、关系、重复、疑似冲突和资料文件")
    commands.add_parser("build", help="重新生成 CSV、JSON、离线图谱及统计表")
    trace = commands.add_parser("trace", help="根据 E 编号回查出处")
    trace.add_argument("edge_id")
    stage_command = commands.add_parser("stage", help="校验并暂存新增或修订候选 JSON")
    stage_command.add_argument("path", type=Path)
    review = commands.add_parser("review", help="查看待审候选、原文定位与修改前内容")
    review.add_argument("candidate_id")
    apply_command = commands.add_parser("apply", help="登记实际人工复核结果并正式入库")
    apply_command.add_argument("candidate_id")
    apply_command.add_argument("--reviewed-by", required=True)
    apply_command.add_argument("--reviewed-on", required=True)
    apply_command.add_argument("--note", required=True)
    return result


def main():
    options = parser().parse_args()
    library = read_json(LIBRARY)
    validate(library)
    if options.command == "check":
        stats = graph_data(library)["statistics"]
        print(f"结构检查通过：{stats['sources']} 项资料，{stats['edges']} 条关系，{stats['nodes']} 个节点。")
    elif options.command == "build":
        render_outputs(library)
        print(f"已更新 {OUTPUT}：CSV、JSON、离线图谱和建库统计。")
    elif options.command == "trace":
        edge = next((row for row in library["edges"] if row["id"] == options.edge_id), None)
        if edge is None:
            raise ValueError(f"找不到关系 {options.edge_id}")
        print(json.dumps({"关系": edge, "出处": library["sources"][edge["source_id"]]}, ensure_ascii=False, indent=2))
    elif options.command == "stage":
        stage(library, options.path)
    elif options.command == "review":
        item, merged = pending(library, options.candidate_id)
        source_id = item["candidate"]["edge"]["source_id"]
        print(json.dumps({"候选": item, "出处": merged["sources"][source_id]}, ensure_ascii=False, indent=2))
    elif options.command == "apply":
        apply_review(library, options)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"操作未完成：{error}", file=sys.stderr)
        raise SystemExit(1)
