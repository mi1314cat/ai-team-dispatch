#!/usr/bin/env python3
"""Pilot 一键复验：清洗规则的参考实现 + 机检器（零依赖，Python 3.9+）。

用法：
  python3 src/examples/check_pilot.py --self-test          # 用参考实现清洗原始数据并机检（开箱自检）
  python3 src/examples/check_pilot.py output.json          # 机检你/外部模型产出的清洗结果
  python3 src/examples/check_pilot.py --write-cleaned out.json   # 参考实现产出清洗结果到文件
退出码 0=全过，1=有机检失败，2=用法/文件错误。
机检项：条数=30、id 唯一且格式合法、字段集合与 schema 一致、类型/范围合法、
flags 与字段状态自洽、与封存期望 pilot-expected.json 逐条一致（含 SHA256 封存校验）。
"""
import json, re, sys, hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ID_RE = re.compile(r"^SYN-[0-9]{3}$")
FIELDS = {"source_index", "id", "name", "email", "score", "tags", "flags"}

def clean(rec):
    flags = []
    name = (rec.get("name") or "").strip() or None
    if name is None: flags.append("missing_name")
    email = (rec.get("email") or "").strip().lower()
    if not EMAIL_RE.match(email):
        email = None; flags.append("invalid_email")
    try:
        score = float(rec.get("score"))
        score = max(0.0, min(100.0, score))
        if score == int(score): score = int(score)
    except (TypeError, ValueError):
        score = None; flags.append("invalid_score")
    tags = sorted({t.strip() for t in rec.get("tags") or [] if t and t.strip()})
    return {"source_index": rec["source_index"], "id": rec["id"], "name": name,
            "email": email, "score": score, "tags": tags, "flags": sorted(flags)}

def load_records(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["records"] if isinstance(data, dict) else data

def check(records):
    errors = []
    if len(records) != 30: errors.append(f"条数应为 30，实际 {len(records)}")
    ids = [r.get("id") for r in records]
    if len(set(ids)) != len(ids): errors.append("id 不唯一")
    for r in records:
        tag = r.get("id", "?")
        if set(r.keys()) != FIELDS: errors.append(f"{tag}: 字段集合 {sorted(r.keys())} 与 schema 不符")
        if not ID_RE.match(str(r.get("id", ""))): errors.append(f"{tag}: id 格式非法")
        if r.get("name") is not None and (not isinstance(r["name"], str) or r["name"] != r["name"].strip() or not r["name"]):
            errors.append(f"{tag}: name 未去空格或为空串（应为 null+missing_name）")
        if r.get("email") is not None and not EMAIL_RE.match(r["email"]):
            errors.append(f"{tag}: email 非法却未转 null")
        if r.get("email") and r["email"] != r["email"].lower():
            errors.append(f"{tag}: email 未小写化")
        s = r.get("score")
        if s is not None and (not isinstance(s, (int, float)) or not 0 <= s <= 100):
            errors.append(f"{tag}: score 非数字或越界 0-100")
        if r.get("tags") != sorted(set(r.get("tags") or [])):
            errors.append(f"{tag}: tags 未去重/去空/排序")
        expect_flags = sorted(
            (["missing_name"] if r.get("name") is None else []) +
            (["invalid_email"] if r.get("email") is None else []) +
            (["invalid_score"] if r.get("score") is None else []))
        if sorted(r.get("flags") or []) != expect_flags:
            errors.append(f"{tag}: flags {r.get('flags')} 与字段状态不自洽，应为 {expect_flags}")
    # 封存期望比对
    expected_path = HERE / "pilot-expected.json"
    digest = hashlib.sha256(expected_path.read_bytes()).hexdigest()
    manifest = json.loads((HERE / "pilot-expected.sha256.json").read_text(encoding="utf-8"))
    if digest != manifest["sha256"]:
        errors.append("封存期望文件哈希与清单不符（期望被改动，复验无效）")
    expected = load_records(expected_path)
    by_id = {r["id"]: r for r in records}
    for exp in expected:
        got = by_id.get(exp["id"])
        if got is None: errors.append(f"{exp['id']}: 输出缺失")
        elif got != exp: errors.append(f"{exp['id']}: 与封存期望不一致 got={got} expected={exp}")
    return errors

def main(argv):
    if "--self-test" in argv:
        records = [clean(r) for r in load_records(HERE / "pilot-data.json")]
        label = "参考实现自检"
    elif "--write-cleaned" in argv:
        out = argv[argv.index("--write-cleaned") + 1]
        records = [clean(r) for r in load_records(HERE / "pilot-data.json")]
        Path(out).write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写出 {out}（{len(records)} 条）"); return 0
    elif len(argv) == 2:
        try: records = load_records(argv[1])
        except Exception as e: print(f"读不了 {argv[1]}: {e}"); return 2
        label = argv[1]
    else:
        print(__doc__); return 2
    errors = check(records)
    from collections import Counter
    flags = Counter(f for r in records for f in r.get("flags", []))
    print(f"[{label}] 条数={len(records)} flags={dict(flags)}")
    if errors:
        print(f"机检失败 {len(errors)} 项："); [print(" -", e) for e in errors]; return 1
    print("机检全过：条数/id/schema/flags 自洽/封存期望一致 ✓"); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
