from __future__ import annotations
"""列表服务端分页 + 关键词搜索（与接口库 contracts 的 page/page_size 口径一致）。

返回 {items, total, all_total, page, page_size}：total 为筛选后计数，
all_total 为未筛选总数；page 超出末页时钳到末页（数据变少后不落空页）。
"""


def paginate(items: list, keyword: str, search_values, page: int = 1,
             page_size: int = 50) -> dict:
    kw = (keyword or "").strip().lower()
    if kw:
        filtered = [it for it in items
                    if kw in " ".join(str(v) for v in search_values(it)
                                      if v is not None).lower()]
    else:
        filtered = list(items)
    page_size = max(1, min(page_size, 200))
    total = len(filtered)
    page = max(1, min(page, max(1, -(-total // page_size))))
    return {"items": filtered[(page - 1) * page_size: page * page_size],
            "total": total, "all_total": len(items),
            "page": page, "page_size": page_size}
