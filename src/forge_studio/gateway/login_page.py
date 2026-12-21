"""The page on which the owner lets an AI client in. No scripts, nothing loaded from elsewhere."""

from __future__ import annotations

from html import escape

from starlette.responses import HTMLResponse

STYLE = """
:root{color-scheme:light dark}
body{font:1rem/1.5 system-ui,sans-serif;max-width:32rem;margin:3rem auto;padding:0 1rem}
code{font-size:1em}
label{display:block;font-weight:600;margin:1.5rem 0 .25rem}
input{font:1.25rem ui-monospace,monospace;width:100%;box-sizing:border-box;padding:.6rem}
button{font:inherit;padding:.6rem 1.2rem;margin:1rem .5rem 0 0;min-height:2.75rem}
.error{border-left:4px solid #c62828;padding-left:.75rem;font-weight:600}
""".strip()


def _page(title: str, body: str, status: int, form_targets: str) -> HTMLResponse:
    html = (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title>'
        '<meta name="viewport" content="width=device-width"><meta name="robots" content="noindex">'
        f"<style>{STYLE}</style></head><body><main><h1>{escape(title)}</h1>{body}</main></body></html>"
    )
    return HTMLResponse(
        html,
        status_code=status,
        headers={
            "Cache-Control": "no-store",
            # form-action must name the client's address: browsers apply it to the redirect that
            # answers the form, too.
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
            f"form-action {form_targets}; frame-ancestors 'none'; base-uri 'none'",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            # Not no-referrer: the browser would then send "Origin: null" with the form.
            "Referrer-Policy": "same-origin",
        },
    )


def login_page(
    *, request_id: str, client_name: str, goes_back_to: str, error: str = ""
) -> HTMLResponse:
    """``client_name`` is whatever the client calls itself; ``goes_back_to`` is a checked origin."""
    note = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    body = f"""
<p>A program that calls itself <strong>{escape(client_name)}</strong> wants to use Forge on this
computer. After you allow it, you go back to <strong>{escape(goes_back_to)}</strong>.</p>
<p>It could then run Forge's tools: change and delete your projects, and read and write files in the
folders Forge may use. <strong>Continue only if you started this yourself just now.</strong></p>
{note}<form method="post" action="/login">
<input type="hidden" name="request" value="{escape(request_id)}">
<label for="code">Login code</label>
<input id="code" name="code" autocomplete="off" autocapitalize="characters" spellcheck="false"
 aria-describedby="help" autofocus>
<p id="help">It is in the terminal where the gateway runs. For a new one, run
<code>forge gateway login-code</code>.</p>
<button name="answer" value="allow">Allow</button>
<button name="answer" value="cancel">Cancel</button>
</form>"""
    status = 403 if error else 200
    return _page("Let an AI client use Forge?", body, status, f"'self' {goes_back_to}")


def notice_page(title: str, text: str, status: int) -> HTMLResponse:
    return _page(title, f"<p>{escape(text)}</p>", status, "'none'")
