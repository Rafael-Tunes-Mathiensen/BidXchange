"""Paginação das listas do espaço de trabalho."""

from django.core.paginator import Paginator

PAGE_SIZE = 25


def paginate(request, queryset):
    """Paginar um queryset antes de materializar seus registros."""

    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    prefix = query.urlencode()
    return page, f"{prefix}&" if prefix else ""
