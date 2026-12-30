from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

import auth
import i18n

CATEGORIES: list[str] = ["tools", "books", "other"]

templates = Jinja2Templates(directory="templates")


def render(
    request: Request,
    template: str,
    ctx: dict | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """
    Drop-in replacement for templates.TemplateResponse that automatically
    injects the active language and a bound t() translator into every context.
    """
    lang = i18n.get_lang(request)
    context: dict = {
        "request": request,
        "t": lambda key, **kwargs: i18n.t(key, lang, **kwargs),
        # field(item, "name") → item.name_en or item.name depending on active lang
        "field": lambda obj, attr: i18n.field(obj, attr, lang),
        "lang": lang,
        # CSRF token, available in every template as {{ csrf_token }}
        "csrf_token": auth.get_csrf_token(request),
    }
    if ctx:
        context.update(ctx)
    return templates.TemplateResponse(request, template, context=context, status_code=status_code)
