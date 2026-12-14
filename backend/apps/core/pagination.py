from math import ceil

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def paginate(
    request,
    queryset,
    serializer_class,
    *,
    default_size: int = 20,
    max_size: int = 100,
    serializer_kwargs: dict | None = None,
) -> Response:
    """Return a page envelope: count, page, page_size, pages, next, previous, results."""
    try:
        page = max(int(request.query_params.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        size = int(request.query_params.get("page_size", default_size))
    except (TypeError, ValueError):
        size = default_size
    size = min(max(size, 1), max_size)

    total = queryset.count()
    start = (page - 1) * size
    items = queryset[start : start + size]
    data = serializer_class(
        items, many=True, context={"request": request}, **(serializer_kwargs or {})
    ).data
    pages = max(ceil(total / size), 1)
    return Response(
        {
            "count": total,
            "page": page,
            "page_size": size,
            "pages": pages,
            "next": page + 1 if page < pages else None,
            "previous": page - 1 if page > 1 else None,
            "results": data,
        }
    )
