"""GET /connections/oauth/google/callback - Public (Google redirects the browser here): the single-use state is the proof."""

from html import escape

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from corewishlib.exceptions import CommonException

from secondme.api.dependencies.connectors import connector_service

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("/oauth/google/callback", include_in_schema=False)
async def google_callback(request: Request, state: str = "", code: str = "", error: str = ""):
    """Public (Google redirects the browser here): the single-use state is the proof."""
    if error == "access_denied":
        ok, text = False, ("Google didn't allow the sign-in. While the Google app is in Testing, add your Google account "
                           "under Google Auth Platform > Audience > Test users, then try again.")
    elif error:
        ok, text = False, f"Google sign-in was cancelled ({error})."
    else:
        try:
            connection = await connector_service(request).google_callback(state, code)
            ok = connection.status == "active"
            text = f"Connected {connection.account or 'Google'}." if ok else f"Connection failed: {connection.status_detail}"
        except CommonException as exc:
            ok, text = False, str(exc.detail)
    color = "#C6F432" if ok else "#ff8a80"
    return HTMLResponse(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        "<title>SecondMe</title><body style='font-family:system-ui;background:#0E0F13;color:#F4F4EF;display:grid;"
        "place-items:center;height:100vh;margin:0'><div style='text-align:center'>"
        f"<h2 style='color:{color}'>{escape(text)}</h2><p>You can close this tab and return to SecondMe.</p>"
        "<p><a style='color:#C6F432' href='/#/connections'>Open SecondMe</a></p></div>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
