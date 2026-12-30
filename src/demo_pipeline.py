"""Fictional, runnable demonstration of the four public research methods.

All records in ``data/`` are independently fabricated. Nothing here reproduces
real company names, patent numbers, research counts or verified accuracy.
See METHOD.md for the correspondence between the real study and this demo.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "outputs"

# Demo-only thresholds. They are illustrative constants, NOT validated study thresholds.
DEMO_SIMILARITY_CUE = 0.70
DEMO_OBJECT_ACTION_DISTANCE = 10
DEMO_DOMAIN_DISTANCE = 24
DEMO_PREFIX_OVERLAP = 4

CONFUSABLE_TERMS = (
    "无人机床",
    "无人机器（人）",
    "无人机模型",
    "无人机玩具",
    "无人机零部件",
    "无人机部件",
)
NEGATIVE_MARKERS = ("不含", "不包括", "不涉及", "限分支机构", "拟开展")


def norm(text: str) -> str:
    """NFKC normalization plus removal of whitespace and formatting punctuation."""
    s = unicodedata.normalize("NFKC", text or "")
    s = re.sub(r"[\s\"'“”‘’()（）\[\]【】]", "", s)
    return s


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def split_clauses(scope: str) -> list[str]:
    """Split outside parentheses on semicolons, full stops and newlines."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in scope or "":
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        if depth == 0 and ch in ";；。.\n":
            text = "".join(buf).strip()
            if text:
                parts.append(text)
            buf = []
        else:
            buf.append(ch)
    text = "".join(buf).strip()
    if text:
        parts.append(text)
    return parts


def split_units(clause: str) -> list[str]:
    """Split a clause outside parentheses on commas and enumeration commas."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in clause:
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        if depth == 0 and ch in ",，、":
            text = "".join(buf).strip()
            if text:
                parts.append(text)
            buf = []
        else:
            buf.append(ch)
    text = "".join(buf).strip()
    if text:
        parts.append(text)
    return parts


def strip_confusable(text: str) -> str:
    """Remove confusing terms before looking for short object words such as 无人机."""
    out = text
    for term in CONFUSABLE_TERMS:
        out = out.replace(term, " " * len(term))
    return out


def load_taxonomy() -> list[dict]:
    rows = read_csv(DATA_DIR / "taxonomy.csv")
    for row in rows:
        for key in ("domain_terms", "object_terms", "action_terms", "boundary_terms"):
            row[key + "_list"] = [t for t in row[key].split("|") if t]
    return rows


def resolve_entities(updates: list[dict]) -> tuple[list[dict], list[dict], dict[str, str], set[str]]:
    """Step 1: latest-update selection, rename mapping and identity conflict detection."""
    anomalies: list[dict] = []
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in updates:
        groups[norm(row["credit_code"])].append(row)

    entities: list[dict] = []
    name_to_code: dict[str, str] = {}
    for code, rows in groups.items():
        ordered = sorted(rows, key=lambda r: r["update_date"], reverse=True)
        current = ordered[0]
        history_names: list[str] = []
        status = "已对齐"
        for older in ordered[1:]:
            same_scope = norm(older["business_scope"]) == norm(current["business_scope"])
            same_addr = norm(older["address"]) == norm(current["address"])
            if same_scope and same_addr and older["entity_label"] != current["entity_label"]:
                history_names.append(older["entity_label"])
                anomalies.append({
                    "type": "同码更名映射",
                    "key": code,
                    "detail": f"{older['entity_label']} -> {current['entity_label']}（仅名称变动）",
                })
            elif not same_addr:
                status = "同码多记录待核"
                anomalies.append({
                    "type": "同码多记录待核",
                    "key": code,
                    "detail": f"{older['record_id']} 与 {current['record_id']} 地址/经营范围存在实质差异，保留各自记录",
                })
                entities.append({
                    "entity_key": code,
                    "current_name": older["entity_label"],
                    "credit_code": older["credit_code"],
                    "reg_number": older["reg_number"],
                    "update_date": older["update_date"],
                    "business_scope": older["business_scope"],
                    "address": older["address"],
                    "source_record_id": older["record_id"],
                    "history_names": "",
                    "status": "同码多记录待核",
                })
            else:
                anomalies.append({
                    "type": "历史更新记录",
                    "key": code,
                    "detail": f"{older['record_id']} 早于 {current['record_id']}，按更新日期保留最新记录",
                })
        # Both the earlier and later same-code records can be historical names.
        for row in ordered[1:]:
            if row["entity_label"] != current["entity_label"] and row["entity_label"] not in history_names:
                history_names.append(row["entity_label"])
        entities.append({
            "entity_key": code,
            "current_name": current["entity_label"],
            "credit_code": current["credit_code"],
            "reg_number": current["reg_number"],
            "update_date": current["update_date"],
            "business_scope": current["business_scope"],
            "address": current["address"],
            "source_record_id": current["record_id"],
            "history_names": "|".join(history_names),
            "status": status,
        })
        name_to_code[norm(current["entity_label"])] = code
        for name in history_names:
            name_to_code.setdefault(norm(name), code)

    # Exact name mapped to different credit codes -> conflict, never auto-merge.
    name_codes: dict[str, set[str]] = defaultdict(set)
    for row in updates:
        name_codes[norm(row["entity_label"])].add(norm(row["credit_code"]))
    conflict_names = {name for name, codes in name_codes.items() if len(codes) > 1}
    for name in conflict_names:
        codes = sorted(name_codes[name])
        anomalies.append({
            "type": "同名不同码冲突",
            "key": "|".join(codes),
            "detail": f"名称对应多个信用代码：{name} -> {' / '.join(codes)}",
        })
        del name_to_code[name]
    for ent in entities:
        if norm(ent["current_name"]) in conflict_names and "待核" not in ent["status"]:
            ent["status"] = "同名不同码冲突待核"

    # Shared short prefix but distinct credit code -> review hint, not a merge.
    current_entities = [e for e in entities if "待核" not in e["status"]]
    seen_pairs: set[tuple[str, str]] = set()
    for i, a in enumerate(current_entities):
        for b in current_entities[i + 1:]:
            ka, kb = norm(a["current_name"]), norm(b["current_name"])
            if ka == kb or a["credit_code"] == b["credit_code"]:
                continue
            prefix_len = 0
            for ca, cb in zip(ka, kb):
                if ca != cb:
                    break
                prefix_len += 1
            if prefix_len >= DEMO_PREFIX_OVERLAP:
                pair = tuple(sorted((a["entity_key"], b["entity_key"])))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                anomalies.append({
                    "type": "相近名称不同主体提示",
                    "key": "|".join(pair),
                    "detail": f"{a['current_name']} 与 {b['current_name']} 共享前缀但信用代码不同，避免误合并",
                })
    return entities, anomalies, name_to_code, conflict_names


def clause_supports(clause: str, segment: dict) -> tuple[bool, str]:
    """Check object + action + domain co-occurrence inside a positive clause."""
    clean = strip_confusable(norm(clause))
    units = split_units(clause)
    has_domain = any(norm(term) in clean for term in segment["domain_terms_list"])
    has_boundary = any(norm(term) in clean for term in segment["boundary_terms_list"])
    for unit in units:
        unit_clean = strip_confusable(norm(unit))
        obj_positions = [(unit_clean.find(norm(t)), len(norm(t))) for t in segment["object_terms_list"] if norm(t) in unit_clean]
        act_positions = [(unit_clean.find(norm(t)), len(norm(t))) for t in segment["action_terms_list"] if norm(t) in unit_clean]
        if not obj_positions or not act_positions:
            continue
        obj_pos, obj_len = min(obj_positions, key=lambda x: x[0])
        act_pos, act_len = min(act_positions, key=lambda x: x[0])
        gap = max(0, act_pos - (obj_pos + obj_len), obj_pos - (act_pos + act_len))
        if gap <= DEMO_OBJECT_ACTION_DISTANCE and has_domain:
            if has_boundary and any(norm(t) in unit_clean for t in segment["boundary_terms_list"]):
                return False, "边界词提示，需核对对象层级或业务动作"
            return True, "对象、动作与领域限定在同一业务单元内共现"
        if gap <= DEMO_DOMAIN_DISTANCE and not has_domain:
            return False, "缺少领域限定，仅词面命中需复核"
    if has_boundary:
        return False, "仅边界词或部分词面命中，需复核"
    return False, "缺少对象与动作共现"


def match_scope(scope: str, taxonomy: list[dict]) -> list[dict]:
    """Step 2: rule-based segment candidate generation from business scope text."""
    clauses = split_clauses(scope)
    positive = [c for c in clauses if not any(norm(m) in norm(c) for m in NEGATIVE_MARKERS)]
    negative = [c for c in clauses if any(norm(m) in norm(c) for m in NEGATIVE_MARKERS)]
    results: list[dict] = []
    for segment in taxonomy:
        hit = False
        reason = "缺少对象与动作共现"
        for clause in positive:
            ok, why = clause_supports(clause, segment)
            if ok:
                hit = True
                reason = why
                break
            if "边界词" in why or "仅词面" in why:
                reason = why
        if hit:
            decision = "支持"
        elif negative and any(norm(t) in norm("".join(negative)) for t in segment["object_terms_list"] + segment["action_terms_list"]):
            decision = "不支持"
            reason = "命中限定或否定表达，不提供正向支持"
        else:
            decision = "待核"
        sales_only = ("销售" in norm(scope)) and not any(
            norm(v) in norm(scope) for v in ("制造", "生产", "组装", "研制", "研发", "运营", "建设")
        )
        results.append({
            "segment_id": segment["segment_id"],
            "segment_name": segment["segment_name"],
            "category": segment["category"],
            "decision": decision,
            "sales_only_flag": "仅销售措辞需复核" if sales_only else "",
            "reason": reason,
        })
    return results


def review_semantic_candidates(
    rows: list[dict], entities: list[dict], taxonomy: list[dict], name_to_code: dict[str, str]
) -> list[dict]:
    """Step 3: demonstrate that high semantic similarity is not automatic evidence."""
    by_code = {e["entity_key"]: e for e in entities}
    by_name = {norm(e["current_name"]): e for e in entities}
    segment_map = {s["segment_id"]: s for s in taxonomy}
    out: list[dict] = []
    for row in rows:
        key = name_to_code.get(norm(row["entity_label"]))
        ent = by_code.get(key) if key else by_name.get(norm(row["entity_label"]))
        snippet = row["evidence_snippet"]
        score = float(row["mock_similarity"])
        decision = "待定"
        reason = ""
        if ent is None:
            reason = "未找到对齐主体，待定"
        elif "待核" in ent["status"]:
            reason = "主体归属存在冲突或多记录待核，暂不给正向结论"
        elif any(norm(m) in norm(snippet) for m in NEGATIVE_MARKERS):
            decision = "不支持"
            reason = "片段含否定或限制性表述，不能作为正向证据"
        elif any(norm(w) in norm(snippet) for w in CONFUSABLE_TERMS):
            decision = "不支持"
            reason = "片段含易混词，疑似截断或对象层级不符"
        else:
            segment = segment_map.get(row["segment_id"])
            ok, why = clause_supports(snippet, segment) if segment else (False, "缺少环节规则")
            if not ok:
                decision = "不支持"
                reason = f"语义分数不足以成为证据，业务条件不足：{why}"
            else:
                # Fidelity to the study: text support decides, the score only labels the cue level.
                decision = "支持"
                level = "达到" if score >= DEMO_SIMILARITY_CUE else "低于"
                mapped = "" if norm(row["entity_label"]) in by_name else "；经历史名称映射定位主体"
                reason = f"业务条件成立，原文支持候选（模拟分数{level}演示示意线索分界，分数本身不作判定依据）" + mapped
        out.append({
            "entity_label": row["entity_label"],
            "entity_key": ent["entity_key"] if ent else "",
            "segment_id": row["segment_id"],
            "segment_name": row["segment_name"],
            "mock_similarity": f"{score:.2f}",
            "rank": row["rank"],
            "evidence_snippet": snippet,
            "decision": decision,
            "reason": reason,
        })
    return out


def verify_patent_links(links: list[dict], entities: list[dict], name_to_code: dict[str, str], conflict_names: set[str]) -> list[dict]:
    """Step 4: A-F identity evidence, role separation and conflict-first handling."""
    by_code = {norm(e["credit_code"]): e for e in entities}
    by_name = {norm(e["current_name"]): e for e in entities}
    reg_to_code = {norm(e["reg_number"]): e["entity_key"] for e in entities if e["reg_number"]}
    out: list[dict] = []
    for row in links:
        cname = norm(row["company_name"])
        ccode = norm(row["credit_code"])
        evidence: list[str] = []
        matched = None
        notes: list[str] = []
        conflict = cname in conflict_names

        if ccode in by_code:
            evidence.append("A")
            matched = by_code[ccode]
        if cname in name_to_code and name_to_code[cname] in by_code:
            evidence.append("B")
            matched = by_code[name_to_code[cname]]
            if cname not in by_name:
                notes.append("经历史名称映射定位主体")
        if row["role"] in ("当前权利人", "受让人") and cname in name_to_code:
            evidence.append("E")
            matched = matched or by_code.get(name_to_code[cname])
            notes.append(f"角色为{row['role']}，与申请角色分开记录")
        if conflict:
            evidence.append("C")
            notes.append("同名对应多个信用代码，冲突优先保留待核")
        # Registration number and alias are supplementary cues only when A/B/E do not hold.
        if not any(e in ("A", "B", "E") for e in evidence):
            if norm(row["reg_number"]) in reg_to_code:
                evidence.append("C")
                matched = matched or by_code.get(reg_to_code[norm(row["reg_number"])])
                notes.append("仅注册号等补充身份线索")
            if row["alias_name"]:
                evidence.append("C")
                notes.append("别名线索待确认")
        if row["group_name"] and norm(row["group_name"]) in name_to_code:
            evidence.append("D")
            notes.append("仅集团关系，不计目标企业有效支持")
        if not evidence:
            evidence.append("F")

        code_evidence = [e for e in evidence if e in ("A", "B", "E")]
        if "C" in evidence or not code_evidence:
            strength = "待核" if "C" in evidence else "不计有效支持"
        else:
            strength = "强关联"
        if row["transfer_out"] == "是" and strength == "强关联":
            notes.append("历史转出关系仍保留，不代表当前仍持有")
        out.append({
            "link_id": row["link_id"],
            "patent_id": row["patent_id"],
            "role": row["role"],
            "company_name": row["company_name"],
            "matched_entity": matched["current_name"] if matched else "",
            "matched_entity_key": matched["entity_key"] if matched else "",
            "evidence": "/".join(dict.fromkeys(evidence)),
            "strength": strength,
            "topic_id": row["topic_id"],
            "segment_id": row["segment_id"],
            "note": "；".join(notes),
        })
    return out


def build_summary(entity_rows, scope_rows, semantic_rows, patent_rows, anomaly_rows) -> str:
    lines = [
        "# 模拟案例运行结果",
        "",
        "> 以下数字仅来自 `data/` 中独立构造的虚构案例，不代表真实研究规模、准确率或人工复核结果。",
        "",
        "## 各表输出行数",
        "",
        "| 输出文件 | 行数 |",
        "| --- | ---: |",
    ]
    for name, rows in (
        ("entity_cleaning.csv", entity_rows),
        ("scope_candidates.csv", scope_rows),
        ("semantic_review.csv", semantic_rows),
        ("patent_review.csv", patent_rows),
        ("anomalies.csv", anomaly_rows),
    ):
        lines.append(f"| `{name}` | {len(rows)} |")
    lines += ["", "## 状态分布", "", "| 维度 | 状态 | 数量 |", "| --- | --- | ---: |"]
    for label, rows, key in (
        ("主体对齐", entity_rows, "status"),
        ("业务动作识别", scope_rows, "decision"),
        ("语义候选复核", semantic_rows, "decision"),
        ("专利角色核验", patent_rows, "strength"),
        ("异常清单", anomaly_rows, "type"),
    ):
        for value, count in sorted(Counter(r[key] for r in rows).items()):
            lines.append(f"| {label} | {value} | {count} |")
    lines += [
        "",
        "## 运行中满足的边界断言",
        "",
        "- 同一信用代码按更新日期保留最新记录，历史名称写入映射。",
        "- 名称相近或同名但信用代码不同的记录保留待核，不自动合并。",
        "- 「无人机销售」不生成「无人驾驶低空航空器整机制造」的支持结论。",
        "- 语义高分但业务活动为运营服务的候选判为「不支持」；低分但原文明确支持的候选判为「支持」。",
        "- 专利申请人、当前权利人、受让人角色分开记录，集团关系不计有效支持。",
        "",
    ]
    return "\n".join(lines)


def run() -> dict:
    """Run the full demo and write all outputs; light assertions guard key cases."""
    updates = read_csv(DATA_DIR / "company_updates.csv")
    links = read_csv(DATA_DIR / "patent_links.csv")
    semantic = read_csv(DATA_DIR / "semantic_candidates.csv")
    taxonomy = load_taxonomy()

    entities, anomalies, name_to_code, conflict_names = resolve_entities(updates)
    entity_rows = []
    for e in entities:
        e["scope_candidates"] = match_scope(e["business_scope"], taxonomy)
        entity_rows.append({k: v for k, v in e.items() if k != "scope_candidates"})
    scope_rows = []
    for e in entities:
        for cand in e["scope_candidates"]:
            scope_rows.append({"entity_key": e["entity_key"], "entity_label": e["current_name"], **cand})
    semantic_rows = review_semantic_candidates(semantic, entities, taxonomy, name_to_code)
    patent_rows = verify_patent_links(links, entities, name_to_code, conflict_names)

    # Core boundary assertions (demo data only).
    assert any(a["type"] == "同码更名映射" for a in anomalies)
    assert any(a["type"] == "同码多记录待核" for a in anomalies)
    assert any(a["type"] == "同名不同码冲突" for a in anomalies)
    assert not any(
        r["entity_key"] == "DEMO-CODE-0002" and r["segment_id"] == "01-10" and r["decision"] == "支持"
        for r in scope_rows
    ), "无人机销售不得支持整机制造"
    assert any(
        r["entity_label"] == "示例云翼公务航空服务有限公司"
        and r["segment_id"] == "01-09"
        and r["decision"] == "不支持"
        for r in semantic_rows
    ), "高分但活动不符的语义候选必须判不支持"
    assert any(r["evidence"] == "D" and r["strength"] == "不计有效支持" for r in patent_rows)
    assert any(r["evidence"] == "C" and r["strength"] == "待核" for r in patent_rows)
    assert any("历史名称映射" in r["note"] for r in patent_rows)
    assert any("角色为受让人" in r["note"] for r in patent_rows)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DIR / "entity_cleaning.csv", entity_rows, [
        "entity_key", "current_name", "credit_code", "reg_number", "update_date",
        "business_scope", "address", "source_record_id", "history_names", "status",
    ])
    write_csv(OUT_DIR / "scope_candidates.csv", scope_rows, [
        "entity_key", "entity_label", "segment_id", "segment_name", "category",
        "decision", "sales_only_flag", "reason",
    ])
    write_csv(OUT_DIR / "semantic_review.csv", semantic_rows, [
        "entity_label", "entity_key", "segment_id", "segment_name", "mock_similarity",
        "rank", "evidence_snippet", "decision", "reason",
    ])
    write_csv(OUT_DIR / "patent_review.csv", patent_rows, [
        "link_id", "patent_id", "role", "company_name", "matched_entity",
        "matched_entity_key", "evidence", "strength", "topic_id", "segment_id", "note",
    ])
    write_csv(OUT_DIR / "anomalies.csv", anomalies, ["type", "key", "detail"])
    (OUT_DIR / "summary.md").write_text(
        build_summary(entity_rows, scope_rows, semantic_rows, patent_rows, anomalies),
        encoding="utf-8",
    )
    return {
        "entities": entity_rows,
        "scope": scope_rows,
        "semantic": semantic_rows,
        "patent": patent_rows,
        "anomalies": anomalies,
    }


if __name__ == "__main__":
    result = run()
    print("模拟案例运行完成（全部为虚构数据，详见 outputs/summary.md）")
    print("主体记录:", len(result["entities"]), "异常提示:", len(result["anomalies"]))
