"""Check and rebuild the evidence, card, and structure layers for this coursework."""

import argparse
import hashlib
import html
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import kb


EVIDENCE_FIELDS = ("evidence_id", "ku_id", "field", "source_id", "source_span",
                   "original_quote", "claim_scope", "independence_group", "accessed_date")
TYPE_DIRECTORY = {"person": "persons", "institution": "institutions", "event": "events",
                  "building": "buildings", "work": "works", "publication": "publications"}
LEVEL_BELOW = {"domain": "dimension", "dimension": "theme", "theme": "topic"}
VERDICTS = {"supported", "partial", "unsupported", "unverifiable", "not_a_factual_claim"}
DIR = "03-knowledge"


def read(path):
    return kb.read_json(ROOT / path)


def json_lines(path):
    return [json.loads(line, object_pairs_hook=kb.unique_json)
            for line in (ROOT / path).read_text(encoding="utf8").splitlines() if line.strip()]


def fingerprint(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf8")).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index(items, key):
    return kb.index_unique(items, key, key)


def card_path(card):
    kind = TYPE_DIRECTORY.get(card["type"], card["type"])
    return f"units/{kind}/{card['id']}.md"


def evidence_path(card):
    return card_path(card).replace("units/", "evidence/", 1)


def md_table(headers, rows):
    def tidy(text):
        return str(text).replace("|", r"\|").replace("\n", " ")
    return "\n".join("| " + " | ".join(tidy(value) for value in row) + " |"
                     for row in [headers, ["---"] * len(headers), *rows])


class Coursework:
    def __init__(self):
        self.library = read("data/library.json")
        kb.validate(self.library)
        self.legacy = index(self.library["edges"], "id")
        self.taxonomy = read("01-rules/taxonomy.yml")
        self.labels = self.taxonomy["types"]
        self.predicates = read("01-rules/predicates.yml")
        self.sources = read("02-sources/registry.yml")
        self.cards = index(read(f"{DIR}/units/cards.json"), "id")
        self.claims = index(read(f"{DIR}/evidence/claims.json"), "claim_id")
        self.evidence = index(read(f"{DIR}/evidence/evidence.json"), "evidence_id")
        self.evidence_reviews = read(f"{DIR}/evidence/_review.yml")
        self.claim_reviews = index(json_lines(f"{DIR}/evidence/_claim_reviews.jsonl"), "claim_id")
        self.bundles = index(read(f"{DIR}/evidence/_support_bundles.yml"), "claim_id")
        self.relation_reviews = index(json_lines(f"{DIR}/evidence/_relation_reviews.jsonl"), "edge_id")
        self.structure = index(read(f"{DIR}/structure/structure.json"), "id")
        self.catalog = index(read("04-processing/catalog/admission.json"), "node")
        self.validate()

    def validate(self):
        for source_id, source in self.sources.items():
            kb.check_source(source_id, source)
            if "url" in source:
                require(date.fromisoformat(source["accessed_date"]).isoformat() == source["accessed_date"],
                        f"{source_id} 缺访问日期")
            if "sha256" in source:
                actual = hashlib.sha256((ROOT / source["local_file"]).read_bytes()).hexdigest()
                require(actual == source["sha256"], f"{source_id} 与已登记摘页字节不符")
        for name, rule in self.predicates.items():
            require(set(rule["domain"] + rule["range"]) <= set(self.labels), f"{name} 含未知端点类型")
        for cid, card in self.cards.items():
            require(bool(re.fullmatch(r"[a-z][a-z0-9-]*", cid)), f"卡号无效 {cid}")
            require(card["type"] in self.labels and card["role"] in self.taxonomy["card_roles"], f"卡片类型或角色无效 {cid}")
            require(card["sub_type"] in self.taxonomy["sub_types"].get(card["type"], []), f"未知子类 {cid}")
            require(all(kb.required_text(card[key]) for key in ("graph_label", "name_en", "description_zh", "description_en")),
                    f"缺中英描述或标题 {cid}")
            require(card["status"] in {"active", "superseded"}, f"卡片状态无效 {cid}")
            require(bool(card["updated"]) and bool(date.fromisoformat(card["created"])), f"缺更新时间 {cid}")
            row = self.catalog[card["graph_label"]]
            require(row["decision"] == "admit" and row["ku_id"] == cid, f"卡片与准入账不一致 {cid}")
        require(all(row["decision"] in {"admit", "pending", "reject"} for row in self.catalog.values()), "未知准入结果")
        for eid, item in self.evidence.items():
            require(set(item) == set(EVIDENCE_FIELDS), f"证据不是九列 {eid}")
            require(item["ku_id"] in self.cards and item["source_id"] in self.sources, f"证据缺卡或来源 {eid}")
            require(item["claim_scope"] in self.taxonomy["claim_scope"], f"证据范围无效 {eid}")
            require(all(kb.required_text(item[key]) for key in ("field", "source_span", "original_quote")), f"证据字段缺失 {eid}")
            source = self.sources[item["source_id"]]
            require(item["independence_group"] == source["independence_group"], f"独立性分组不一致 {eid}")
            require(item["accessed_date"] == source.get("accessed_date", "—"), f"访问日期不一致 {eid}")
        referenced = set()
        for cid, claim in self.claims.items():
            require(claim["ku_id"] in self.cards and bool(claim["evidence_ids"]), f"陈述缺卡或证据 {cid}")
            require(kb.required_text(claim["claim"]), f"陈述文本为空 {cid}")
            for eid in claim["evidence_ids"]:
                item = self.evidence[eid]
                require((item["ku_id"], item["field"]) == (claim["ku_id"], claim["field"]), f"证据对象或字段错连 {cid}/{eid}")
                referenced.add(eid)
            review = self.claim_reviews.get(cid)
            if review:
                require(review["outcome"] in VERDICTS and review["reason"] and review["review_method"]
                        and set(review["source_reviews"]) <= set(claim["evidence_ids"]), f"判读字段无效 {cid}")
            bundle = self.bundles.get(cid)
            if bundle:
                members = set(bundle["evidence_ids"])
                require(len(members) >= 2 and members == set(bundle["member_roles"])
                        and members <= set(claim["evidence_ids"]), f"组合证据成员有误 {cid}")
        require(referenced == set(self.evidence), "存在没有关联陈述的证据")
        require(set(self.bundles) | set(self.claim_reviews) <= set(self.claims), "判读或组合引用未知陈述")
        require(all(any(claim["ku_id"] == cid for claim in self.claims.values()) for cid in self.cards), "存在空卡")
        require(set(self.evidence_reviews) <= set(self.evidence), "证据判读引用未知证据")
        for eid, row in self.evidence_reviews.items():
            require(row["evidence_id"] == eid and row["review_method"] and row["note"]
                    and all(eid in self.claims[cid]["evidence_ids"] for cid in row["claim_ids"]), f"证据判读引用有误 {eid}")
        for sid, item in self.structure.items():
            level = item["level"]
            if level == "topic":
                require(len(set(item["members"])) >= 2 and set(item["members"]) <= set(self.cards), f"主题成员不足或缺卡 {sid}")
                require(item["edges"] and set(item["edges"]) <= set(self.legacy), f"主题缺证据链 {sid}")
            else:
                require(bool(item["members"]) and all(self.structure[member]["level"] == LEVEL_BELOW[level]
                        for member in item["members"]), f"研究结构层级错误 {sid}")
            require(kb.required_text(item["note"]), f"研究问题缺少边界说明 {sid}")

    def claim_result(self, claim):
        cid = claim["claim_id"]
        review = self.claim_reviews.get(cid)
        if not review or review["fingerprint"] != self.claim_fingerprint(claim):
            return "unreviewed"
        outcome = review["outcome"]
        if outcome != "supported":
            return outcome
        readings = {eid: self.evidence_reviews.get(eid, {}) for eid in review["source_reviews"]}
        accepted = {eid for eid, row in readings.items()
                    if row.get("reviewed") and cid in row["claim_ids"] and row["stance"] == "supports"}
        if any(readings[eid]["support_review"] == "confirmed" for eid in accepted):
            return "supported"
        bundle = self.bundles.get(cid)
        if bundle and bundle["joint_outcome"] == "supported" and set(bundle["evidence_ids"]) <= accepted:
            return "supported"
        return "partial"

    def claim_fingerprint(self, claim):
        rows = [self.evidence[eid] for eid in claim["evidence_ids"]]
        return fingerprint({"claim": claim, "evidence": rows})

    def statuses(self):
        results = {cid: self.claim_result(claim) for cid, claim in self.claims.items()}
        states = {}
        for cid in self.cards:
            claims = [row for row in self.claims.values() if row["ku_id"] == cid]
            supported = all(results[row["claim_id"]] == "supported" for row in claims)
            states[cid] = {"evidence_status": "source_backed" if supported else "unverified",
                           "confidence": "medium" if supported else "low"}
        return results, states

    def relations(self):
        formal, deferred = [], []
        for eid, edge in self.legacy.items():
            review = self.relation_reviews.get(eid)
            if not review or review["fingerprint"] != fingerprint(edge):
                deferred.append({"edge_id": eid, "reason": "原关系有变更或尚无判读，需重新审阅"})
                continue
            if review["verdict"] != "supported" or not review["reviewed"]:
                deferred.append({"edge_id": eid, "reason": review["basis"]})
                continue
            require(review["method"] and review["basis"], f"正式关系缺判读依据 {eid}")
            subject, target = self.cards[review["subject"]], self.cards[review["object"]]
            require((subject["graph_label"], target["graph_label"]) == (edge["source"], edge["target"]), f"判读端点不匹配 {eid}")
            semantics = self.predicates[review["predicate"]]
            require(subject["type"] in semantics["domain"] and target["type"] in semantics["range"], f"谓词不允许此方向或端点 {eid}")
            if "superseded" in (subject["status"], target["status"]):
                deferred.append({"edge_id": eid, "reason": "至少一端的知识卡已被替代"})
                continue
            formal.append({**edge, "relation": semantics["name"], "predicate": review["predicate"],
                           "subject_id": subject["id"], "object_id": target["id"], "review_basis": review["basis"]})
        keys = {(e["subject_id"], e["predicate"], e["object_id"], e["year"]) for e in formal}
        require(len(keys) == len(formal), "正式关系存在重复")
        return formal, deferred

    def artifacts(self):
        results, states = self.statuses()
        formal, deferred = self.relations()
        artifacts = {}
        cards_index = []
        for cid, card in self.cards.items():
            location = card_path(card)
            entries = [c for c in self.claims.values() if c["ku_id"] == cid]
            rows = [e for e in self.evidence.values() if e["ku_id"] == cid]
            refs = list(dict.fromkeys((e["source_id"], e["source_span"]) for e in rows))
            full_title = f"{card['graph_label']}（{card['name_en']}）"
            meta = {"title": full_title, "name_en": card["name_en"], "type": card["type"],
                    "sub_type": card["sub_type"], "status": card["status"],
                    "sources": [{"citation": self.sources[s]["reference"], "location": loc, "doc_id": s} for s, loc in refs],
                    "created": card["created"], "updated": card["updated"], **states[cid]}
            yaml_lines = [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in meta.items()]
            text = ["---", *yaml_lines, "---", "", f"# {full_title}", "", "## 描述", "",
                    card["description_zh"], "", card["description_en"], "", "## 知识主体", "",
                    md_table(("字段", "陈述及限定", "证据"), [(c["field"], c["claim"], "、".join(c["evidence_ids"])) for c in entries]),
                    "", "## 来源语境", "",
                    *[f"- {source}，{part}。{self.sources[source]['type']}。" for source, part in refs],
                    "", f"[查看九列证据表](../../{quote(evidence_path(card))})", "", "## 关系", ""]
            if card.get("analysis"):
                text[-2:] = ["## 知识元分析", ""]
                for question, discussion in card["analysis"]:
                    text.extend([f"### {question}", "", discussion, ""])
                text.extend(["## 关系", ""])
            by_type = {}
            for edge in formal:
                if cid not in (edge["subject_id"], edge["object_id"]):
                    continue
                outgoing = edge["subject_id"] == cid
                peer = self.cards[edge["object_id"] if outgoing else edge["subject_id"]]
                arrow = "→" if outgoing else "←"
                label = f"- {arrow} {edge['relation']} [{peer['graph_label']}](../../{card_path(peer)})。{edge['id']} · [{edge['source_id']}，{edge['locator']}]"
                by_type.setdefault(peer["type"], []).append(label)
            for type_, links in by_type.items():
                text += [f"### {self.labels[type_]}", "", *links, ""]
            if not by_type:
                text.append("当前没有已放行的卡间关系。")
            artifacts[f"{DIR}/{location}"] = "\n".join(text) + "\n"
            artifacts[f"{DIR}/{evidence_path(card)}"] = f"# {card['graph_label']}证据表\n\n" + md_table(EVIDENCE_FIELDS, [[row[field] for field in EVIDENCE_FIELDS] for row in rows]) + "\n"
            cards_index.append({"id": cid, "title": full_title, "type": card["type"], "path": location, **states[cid]})
        artifacts[f"{DIR}/units/_index.json"] = self.dump(cards_index)
        artifacts[f"{DIR}/units/_status.json"] = self.dump({"claims": results, "cards": states})
        artifacts[f"{DIR}/relations.json"] = self.dump({"relations": formal, "deferred": deferred})
        artifacts[f"{DIR}/structure/_index.json"] = self.dump(list(self.structure.values()))
        level_dirs = {"domain": "domains", "dimension": "dimensions", "theme": "themes", "topic": "topics"}
        for sid, item in self.structure.items():
            body = [f"# {item['title']}", "", item["note"], "", "## 成员", ""]
            for member in item["members"]:
                if item["level"] == "topic":
                    peer = self.cards[member]
                    body.append(f"- [{peer['graph_label']}](../../{card_path(peer)})")
                else:
                    child = self.structure[member]
                    body.append(f"- [{child['title']}](../{level_dirs[child['level']]}/{member}.md)")
            if "edges" in item:
                body += ["", "## 可回查材料", "", *[
                    f"- {eid} · {self.legacy[eid]['source_id']} · {self.legacy[eid]['locator']} · {self.legacy[eid]['evidence']}"
                    for eid in item["edges"]
                ]]
            artifacts[f"{DIR}/structure/{level_dirs[item['level']]}/{sid}.md"] = "\n".join(body) + "\n"
        artifacts.update(self.graph_artifacts(formal))
        artifacts["06-ui-preview/index.html"] = self.preview(cards_index, formal)
        artifacts["coursework/建库系统补充说明.md"] = self.supplement(formal, deferred, results)
        return artifacts

    @staticmethod
    def dump(data):
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"

    def graph_artifacts(self, formal):
        display_nodes = index(self.library["nodes"], "id")
        nodes = [{**display_nodes[card["graph_label"]], "ku_id": cid, "type": card["type"]}
                 for cid, card in self.cards.items() if card["status"] == "active"]
        graph = {"topic": "瑞典日用设计改革正式知识卡关系", "sources": {k: v["reference"] for k, v in self.sources.items()},
                 "source_details": self.sources, "nodes": nodes, "edges": formal}
        template = kb.TEMPLATE.read_text(encoding="utf8")
        years = sorted({e["year"] for e in formal if re.fullmatch(r"\d{4}", e["year"])})
        page = template.replace("<h1>瑞典日用设计改革</h1>", "<h1>瑞典日用设计改革 · 正式知识卡关系</h1>")
        page = page.replace("__GRAPH_BADGE__", f"{len(formal)} 条正式关系 · {len(nodes)} 张卡片")
        page = page.replace("__YEAR_OPTIONS__", "".join(f'<option value="{year}">{year}</option>' for year in years))
        page = page.replace("__EXACT_YEARS__", json.dumps(years))
        page = page.replace("__GRAPH_DATA__", json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c"))
        return {f"{DIR}/graph.json": self.dump(graph), f"{DIR}/graph.html": page}

    def preview(self, index_rows, formal):
        blocks = []
        for record in index_rows:
            cid = record["id"]
            claims = [c for c in self.claims.values() if c["ku_id"] == cid]
            entries = []
            for claim in claims:
                refs = []
                for eid in claim["evidence_ids"]:
                    row = self.evidence[eid]
                    source = self.sources[row["source_id"]]
                    url = source.get("url") or "../" + quote(source["local_file"])
                    refs.append(f'<li><a href="{html.escape(url)}">{html.escape(row["source_id"] + " · " + row["source_span"])}</a>'
                                f' · {html.escape(row["original_quote"])}</li>')
                entries.append(f'<li><strong>{html.escape(claim["field"])}</strong> · {html.escape(claim["claim"])}<ul>{"".join(refs)}</ul></li>')
            blocks.append(f'<details><summary>{html.escape(record["title"])} · {self.labels[record["type"]]}</summary>'
                          f'<p>{html.escape(self.cards[cid]["description_zh"])}</p><ul>{"".join(entries)}</ul>'
                          f'<p><a href="../{DIR}/{quote(record["path"])}">打开知识卡原文件</a></p></details>')
        topics = [item for item in self.structure.values() if item["level"] == "topic"]
        topic_links = "".join(f'<li>{html.escape(item["title"])} · {html.escape(item["note"])}</li>' for item in topics)
        return (
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>瑞典日用设计改革知识库</title><style>body{font:16px/1.7 system-ui,"Microsoft YaHei",sans-serif;background:#f5f3ea;color:#1c352f;max-width:960px;margin:3rem auto;padding:0 1.25rem}h1{line-height:1.2}a{color:#17614e}input{box-sizing:border-box;width:100%;padding:.8rem;border:1px solid #496960;border-radius:.45rem;font:inherit;margin:1rem 0}details{background:#fff;padding:1rem 1.25rem;border-radius:.5rem;margin:.65rem 0}summary{cursor:pointer;font-weight:700}li{margin:.4rem 0}</style>'
            '<h1>瑞典日用设计改革知识库</h1>'
            f'<p>{len(index_rows)} 张知识卡 · {len(self.evidence)} 条卡片证据 · {len(formal)} 条正式卡间关系</p>'
            f'<p><a href="../{DIR}/graph.html">打开正式关系图</a> · <a href="../outputs/动态知识图谱.html">打开原作业的专题图谱</a></p>'
            '<h2>研究问题</h2><ul>' + topic_links + '</ul><h2>知识卡</h2>'
            '<label for="search">按人名、作品、展览或证据检索</label><input id="search" type="search" placeholder="例如：Praktika、蓝色百合">'
            + "".join(blocks) + '<script>const box=document.querySelector("#search");box.addEventListener("input",()=>{const q=box.value.toLowerCase().trim();for(const card of document.querySelectorAll("details"))card.hidden=!card.textContent.toLowerCase().includes(q)});</script></html>'
        )

    def supplement(self, formal, deferred, results):
        decisions = Counter(row["decision"] for row in self.catalog.values())
        topics = sum(item["level"] == "topic" for item in self.structure.values())
        counts = Counter(results.values())
        stale = [row["edge_id"] for row in deferred if row["reason"].startswith("原关系有变更")]
        return (
            "# 瑞典日用设计改革建库系统补充说明\n\n"
            "本说明补充纸面《知识库建设报告》的原有统计。原报告以一条带证据的命题为一条知识单元，"
            "本项目依搭建手册将独立知识卡与命题关系分别统计。\n\n"
            f"- 原专题图谱：{len(self.legacy)} 条关系、{len(self.library['nodes'])} 个节点，{len(self.library['sources'])} 项来源。\n"
            f"- 分层知识库：{len(self.cards)} 张独立卡、{len(self.claims)} 条卡片陈述、{len(self.evidence)} 行卡片证据，"
            f"{len(self.sources)} 项登记来源（包括 2 项补充书目）。\n"
            f"- 核验状态：卡片陈述支持 {counts['supported']} 条，其余 {len(results) - counts['supported']} 条。"
            f"原关系中放行 {len(formal)} 条正式卡间关系，{len(deferred)} 条留在原图或待进一步建卡判读。\n"
            f"- 分类账纳入 {decisions['admit']}、待决 {decisions['pending']}、不单独立卡 {decisions['reject']}。"
            f"现有卡片用于整理 {topics} 个研究问题。\n"
            f"- 原图变更后未重新判读的关系：{', '.join(stale) or '当前无'}。\n\n"
            "示例：蓝色百合卡把设计面向工人阶级和主要购买者的记录分开，并保留教材的来源限定。"
            "Praktika卡把套叠与收纳、展览反响和比较性市场接受拆成各自的字段。\n\n"
            "纸面报告与专题论文为原提交稿。新编卡片的判读由 AI 辅助整理，方法在台账中明示。"
            "脚本检查涵盖编号、证据配对、判读指纹、关系方向和导出同步，不能推断学生本人复核或独立印证已经完成。\n\n"
            "浏览入口为 [知识卡与主题](../06-ui-preview/index.html)，原有专题图谱与正式知识卡关系图分开保存。\n"
        )


def main():
    parser = argparse.ArgumentParser(description="瑞典专题 KDS 分层建库")
    parser.add_argument("command", choices=("check", "build", "status", "show", "fingerprint"))
    parser.add_argument("card", nargs="?")
    options = parser.parse_args()
    coursework = Coursework()
    if options.command == "fingerprint":
        if options.card in coursework.claims:
            print(coursework.claim_fingerprint(coursework.claims[options.card]))
        else:
            require(options.card in coursework.legacy, "请指定已登记的 claim 编号或 E 编号")
            print(fingerprint(coursework.legacy[options.card]))
        return
    if options.command == "show":
        card = coursework.cards.get(options.card)
        require(card is not None, "请指定知识卡编号，例如 liljebla")
        print(coursework.artifacts()[f"{DIR}/{card_path(card)}"])
        return
    if options.command == "status":
        _, states = coursework.statuses()
        print(coursework.dump(dict(Counter(row["evidence_status"] for row in states.values()))))
        return
    artifacts = coursework.artifacts()
    for name, content in artifacts.items():
        path = ROOT / name
        if options.command == "build":
            kb.write_text(path, content)
        else:
            require(path.is_file() and path.read_text(encoding="utf8") == content,
                    f"{name} 缺失或过期，请运行 build")
    formal, deferred = coursework.relations()
    print(f"{len(coursework.cards)} 张卡、{len(coursework.evidence)} 行证据、{len(formal)} 条正式关系、{len(deferred)} 条留在原图或待审。")
    print(f"{options.command} 完成，{len(artifacts)} 项派生文件。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"操作未完成：{error}", file=sys.stderr)
        raise SystemExit(1)
