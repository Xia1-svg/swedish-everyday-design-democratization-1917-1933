"""Exercise the workflow in a disposable copy of the submitted system."""

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent


def run(directory, *arguments, expect=0, script="kb.py"):
    call = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", script, *arguments],
        cwd=directory,
        capture_output=True,
        encoding="utf-8",
    )
    if call.returncode != expect:
        raise AssertionError(f"{arguments}: {call.stdout}\n{call.stderr}")
    return call.stdout + call.stderr


def snapshot(folder):
    return json.loads((folder / "data/library.json").read_text(encoding="utf8"))


def check_kds(folder):
    script = "05-scripts/kds.py"
    run(folder, "check", script=script)
    assert json.loads(run(folder, "status", script=script)) == {"source_backed": 20}
    assert "工人阶级" in run(folder, "show", "liljebla", script=script)
    legacy_path = folder / "data/library.json"
    library = snapshot(folder)
    edge = next(e for e in library["edges"] if e["id"] == "E02")
    edge["evidence"] += "（临时演练）"
    legacy_path.write_text(json.dumps(library, ensure_ascii=False), encoding="utf8")
    claims_path = folder / "03-knowledge/evidence/claims.json"
    claims = json.loads(claims_path.read_text(encoding="utf8"))
    claims[0]["claim"] += "（临时演练）"
    claims_path.write_text(json.dumps(claims, ensure_ascii=False), encoding="utf8")
    assert "过期" in run(folder, "check", script=script, expect=1)
    run(folder, "build", script=script)
    run(folder, "check", script=script)
    graph = json.loads((folder / "03-knowledge/graph.json").read_text(encoding="utf8"))
    assert len(graph["edges"]) == 13 and not any(edge["id"] == "E02" for edge in graph["edges"])
    assert json.loads(run(folder, "status", script=script)) == {"unverified": 1, "source_backed": 19}
    assert len(snapshot(folder)["edges"]) == 35


def main():
    original = snapshot(ROOT)
    with TemporaryDirectory(prefix="swedish-kb-") as temp:
        folder = Path(temp) / "system"
        shutil.copytree(ROOT, folder, ignore=shutil.ignore_patterns("__pycache__"))
        kds_copy = Path(temp) / "kds-system"
        shutil.copytree(ROOT, kds_copy, ignore=shutil.ignore_patterns("__pycache__"))
        check_kds(kds_copy)
        run(folder, "check")
        evidence = json.loads(run(folder, "trace", "E13"))
        assert evidence["关系"]["target"] == "工人阶级"
        assert "315" in evidence["关系"]["locator"]
        example = "examples/C01-修订示例.json"
        run(folder, "stage", example)
        assert snapshot(folder) == original
        candidate = json.loads(run(folder, "review", "C01"))["候选"]
        assert candidate["previous"]["id"] == "E05"
        assert "23例" in candidate["candidate"]["edge"]["evidence"]
        approval = ("apply", "C01", "--reviewed-by", "自检演练", "--reviewed-on", "2026-12-04", "--note", "临时目录机械测试")
        run(folder, *approval)
        assert "已处理" in run(folder, *approval, expect=1)
        revised = snapshot(folder)
        assert len(revised["edges"]) == len(original["edges"])
        assert len(revised["review_log"]) == len(original["review_log"]) + 1
        assert revised["review_log"][-1]["previous"] == candidate["previous"]
        run(folder, "build")
        graph = json.loads((folder / "outputs/知识图谱.json").read_text(encoding="utf8"))
        html = (folder / "outputs/动态知识图谱.html").read_text(encoding="utf8")
        data = html.split("const G=", 1)[1].split(";const colors=", 1)[0]
        with (folder / "outputs/知识关系.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert [row["行号"] for row in rows] == [edge["id"] for edge in revised["edges"]]
        assert rows[4]["证据转述"] == candidate["candidate"]["edge"]["evidence"]
        assert json.loads(data) == graph
        assert graph["edges"] == revised["edges"]
        existing = next(edge for edge in original["edges"] if edge["id"] == "E14")
        for patch, message in [
            ({}, "重复"),
            ({"target": "工人阶级"}, "疑似冲突"),
            ({"source_id": "S999"}, "未登记的来源"),
        ]:
            invalid = {"candidate_id": "C99", "operation": "add", "reason": "临时筛查测试", "edge": {**existing, "id": "E999", **patch}}
            (folder / "invalid.json").write_text(json.dumps(invalid, ensure_ascii=False), encoding="utf8")
            assert message in run(folder, "stage", "invalid.json", expect=1)
            assert not (folder / "inbox/C99.json").exists()
        staged = {"candidate_id": "C98", "operation": "add", "reason": "暂存新增来源和实体的机械测试", "new_nodes": [{"id": "自检演练对象", "kind": "产品与空间"}], "new_sources": {"S99": {"type": "演练", "reference": "本地教材作为资料路径测试", "local_file": "02-sources/教材核验摘页.pdf"}}, "edge": {**existing, "id": "E998", "source": "自检演练对象", "source_id": "S99"}}
        (folder / "new.json").write_text(json.dumps(staged, ensure_ascii=False), encoding="utf8")
        run(folder, "stage", "new.json")
        run(folder, "apply", "C98", "--reviewed-by", "自检演练", "--reviewed-on", "2026-12-04", "--note", "仅测试节点与来源登记")
        run(folder, "build")
        expanded = snapshot(folder)
        assert len(expanded["edges"]) == len(revised["edges"]) + 1
        assert len(expanded["sources"]) == len(revised["sources"]) + 1
        assert len(expanded["nodes"]) == len(revised["nodes"]) + 1
    assert snapshot(ROOT) == original
    print("通过：候选新增与修订、重复与冲突拦截、卡片与原文回查、过期判读降级、正式关系移出、派生输出一致性。正式库未改变。")


if __name__ == "__main__":
    main()
