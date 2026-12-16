from __future__ import annotations
"""Excel 存量导入（M6）：openpyxl 解析功能用例，列映射容错，批量生成草案逐条采纳。

列映射：标题/用例标题/用例名称、 前置条件/前置、 步骤/操作步骤/测试步骤、
预期/预期结果/期望结果/验证点、 标签。表头在前 5 行内找；找不到表头按
标题/前置/步骤/预期顺序兜底并在 warnings 里明示（列数不对时可能错位，
不静默）。单元格内多条用换行或 1. 2、 编号拆分。
"""
import io
import re

COLUMN_ALIASES = {
    "title": ("标题", "用例标题", "用例名称", "名称", "title", "name", "case title", "功能用例"),
    "preconditions": ("前置条件", "前置", "前提条件", "precondition", "preconditions"),
    "steps": ("步骤", "操作步骤", "测试步骤", "执行步骤", "steps", "step"),
    "expected": ("预期", "预期结果", "期望结果", "验证点", "预期/验证点", "expected", "expect"),
    "tags": ("标签", "tags", "tag", "模块", "分类"),
}


def _split_items(value) -> list[str]:
    text = str(value or "").strip()
    if not text:
        return []
    parts = re.split(r"\n|(?<=[。；;])\s*(?=\d+[.、)）])", text)
    items = []
    for p in parts:
        p = re.sub(r"^\s*\d+\s*[.、)）]\s*", "", p.strip()).strip("；; ")
        if p:
            items.append(p)
    if len(items) == 1 and re.search(r"\d+[.、)）]", text):
        items = [re.sub(r"^\s*\d+\s*[.、)）]\s*", "", p).strip("；; ")
                 for p in re.split(r"(?=\d+[.、)）])", text) if p.strip(" ；;")]
    return items or [text]


def parse_excel(raw: bytes) -> tuple[list[dict], dict, list[dict], list[str]]:
    """返回 (payloads, column_mapping, skipped, warnings)。payloads 为功能用例草案 payload。"""
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    payloads, skipped, mapping, warnings = [], [], {}, []
    for ws in wb.worksheets:
        rows = [[("" if c is None else str(c).strip()) for c in row]
                for row in ws.iter_rows(values_only=True)]
        header_idx, col_map = None, {}
        for i, row in enumerate(rows[:5]):
            found = {}
            for j, cell in enumerate(row):
                low = cell.lower()
                for field, aliases in COLUMN_ALIASES.items():
                    # 表头单元格通常很短；长句里含「标题/步骤」多半是数据行，
                    # 误判成表头会静默丢掉这一行并错位后续列
                    if field not in found and any(
                            a == low or (a in low and len(low) <= 10) for a in aliases):
                        found[field] = j
            if "title" in found and len(found) >= 2:
                header_idx, col_map = i, found
                break
        if header_idx is None:  # 无表头兜底：标题/前置/步骤/预期 顺序
            header_idx, col_map = -1, {"title": 0, "preconditions": 1, "steps": 2, "expected": 3}
            data_rows = [r for r in rows if any(r)]
            width = max((len([c for c in r if c]) for r in data_rows), default=0)
            if data_rows:
                warnings.append(
                    f"工作表「{ws.title}」未识别到表头，已按第1列=标题、第2列=前置条件、"
                    "第3列=步骤、第4列=预期结果的顺序导入，请核对草案是否错位"
                    + (f"；该表有 {width} 列数据，多于 4 列，若首列是编号/模块等，"
                       "标题等字段会整体错位，建议补表头行后重新导入" if width > 4 else ""))
        mapping[ws.title] = {f: rows[header_idx][j] if header_idx >= 0 and j < len(rows[header_idx])
                             else f"第{j + 1}列" for f, j in col_map.items()}

        def cell(row, field):
            j = col_map.get(field)
            return row[j] if j is not None and j < len(row) else ""

        for n, row in enumerate(rows[header_idx + 1:], start=header_idx + 2):
            if not any(row):
                continue
            title = cell(row, "title")
            if not title:
                skipped.append({"sheet": ws.title, "row": n, "reason": "标题为空"})
                continue
            expected = _split_items(cell(row, "expected"))
            steps = _split_items(cell(row, "steps")) or [f"执行「{title}」操作"]
            if not expected:
                expected = [f"「{title}」操作成功，结果符合预期"]
            tags = [t.strip() for t in re.split(r"[,，、;；/]", cell(row, "tags")) if t.strip()]
            payloads.append({
                "title": title, "requirement": "", "references": [], "status": "active",
                "tags": tags or ["存量导入"],
                "preconditions": _split_items(cell(row, "preconditions")),
                "steps": steps,
                "verification_points": [{"expect": e} for e in expected],
                "_source": f"excel:{ws.title}!{n}"})
    if not payloads:
        warnings.append("没有解析到任何用例：检查文件是否有数据行、标题列是否为空，"
                        "或表头是否在前 5 行内（标题/前置条件/步骤/预期结果）")
    return payloads, mapping, skipped, warnings
