"""Page a list for the API: {items, total, page, page_size, pages}.

page=0 (the default) returns everything, so existing callers (MCP server, hooks) keep working.
"""

MAX_PAGE_SIZE = 100


def paginate(items: list, page: int = 0, page_size: int = 0) -> dict:
    total = len(items)
    if page <= 0 or page_size <= 0:
        return {"items": items, "total": total, "page": 1, "page_size": total, "pages": 1}
    size = min(page_size, MAX_PAGE_SIZE)
    pages = max(1, -(-total // size))
    page = min(page, pages)
    return {"items": items[(page - 1) * size: page * size], "total": total, "page": page, "page_size": size,
            "pages": pages}
