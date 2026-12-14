"""HTML and text email rendering.

The design uses tables and inline styles, because many mail clients drop a style block. It is
built from the same approved plain-text body that is stored in the outbox, so the HTML adds no
new content and no clinical detail.
"""
import html
import re

from django.conf import settings

from .templates import OFFICE_PHONE

FOREST = "#14372a"
SAGE = "#eef3ee"
BONE = "#faf8f3"
MUTED = "#5d6b62"
GOLD = "#b98a3f"

_DETAIL = re.compile(r"^[A-Z][A-Za-z ]{2,20}: \S")


def _paragraphs(body: str) -> list[str]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", body or "") if block.strip()]
    # The footer already carries the signature, the office number and the no-reply note.
    if blocks and blocks[-1].lower().startswith("nurture homecare"):
        blocks.pop()
    return blocks


def _detail_rows(lines: list[str]) -> str:
    rows = []
    for line in lines:
        label, _sep, value = line.partition(": ")
        rows.append(
            f'<tr><td style="padding:6px 0;color:{MUTED};font-size:14px;'
            f'width:38%;vertical-align:top;">{html.escape(label)}</td>'
            f'<td style="padding:6px 0;color:{FOREST};font-size:14px;'
            f'font-weight:600;">{html.escape(value)}</td></tr>'
        )
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="background:{SAGE};border-radius:12px;padding:0;margin:0 0 18px;">'
        f'<tr><td style="padding:14px 18px;"><table role="presentation" width="100%" '
        f'cellpadding="0" cellspacing="0">{"".join(rows)}</table></td></tr></table>'
    )


def _render_block(block: str) -> str:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if len(lines) >= 2 and all(_DETAIL.match(line) for line in lines):
        return _detail_rows(lines)
    text = "<br>".join(html.escape(line) for line in lines)
    if block.lower().startswith("hello "):
        return (
            f'<p style="margin:0 0 14px;color:{FOREST};font-size:16px;'
            f'font-weight:600;">{text}</p>'
        )
    return f'<p style="margin:0 0 14px;color:#33443a;font-size:15px;line-height:1.65;">{text}</p>'


def render_email_html(
    *,
    subject: str,
    body: str,
    action_url: str = "",
    action_label: str = "",
    footer_note: str = "",
) -> str:
    """Return one complete, responsive HTML email."""
    site = getattr(settings, "FRONTEND_URL", "").rstrip("/")
    blocks = "".join(_render_block(block) for block in _paragraphs(body))
    button = ""
    if action_url and action_label:
        button = (
            f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:4px 0 18px;">'
            f'<tr><td style="background:{FOREST};border-radius:999px;">'
            f'<a href="{html.escape(action_url, quote=True)}" style="display:inline-block;'
            f'padding:12px 26px;color:#faf8f3;font-size:15px;font-weight:600;'
            f'text-decoration:none;">{html.escape(action_label)}</a></td></tr></table>'
        )
    note = html.escape(footer_note or "Please do not reply to this email.")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:0;background:{BONE};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{html.escape(subject)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BONE};padding:28px 12px;">
<tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #e6e2d8;">
<tr><td style="background:{FOREST};padding:24px 30px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="color:#faf8f3;font-size:19px;font-weight:700;letter-spacing:0.2px;">
Nurture Homecare</td>
<td align="right" style="color:#c9d8cb;font-size:11px;letter-spacing:2px;text-transform:uppercase;">
Nairobi</td>
</tr></table>
<div style="height:3px;width:46px;background:{GOLD};border-radius:2px;margin-top:14px;"></div>
</td></tr>
<tr><td style="padding:30px;">
<h1 style="margin:0 0 18px;color:{FOREST};font-size:22px;line-height:1.3;font-weight:700;">
{html.escape(subject)}</h1>
{blocks}
{button}
</td></tr>
<tr><td style="padding:20px 30px 26px;background:#f4f1e9;border-top:1px solid #e6e2d8;">
<p style="margin:0 0 6px;color:{FOREST};font-size:13px;font-weight:600;">
Nurture Homecare Services · Nairobi, Kenya</p>
<p style="margin:0 0 6px;color:{MUTED};font-size:12px;line-height:1.6;">
Office {html.escape(OFFICE_PHONE)} · For an emergency call 999 or 112.</p>
<p style="margin:0;color:{MUTED};font-size:12px;line-height:1.6;">{note}</p>
</td></tr>
</table>
<p style="margin:14px 0 0;color:#8a958d;font-size:11px;">
{f'<a href="{html.escape(site, quote=True)}" style="color:#8a958d;">nurturehomecare.co.ke</a>' if site else 'Nurture Homecare Services'}
</p>
</td></tr></table>
</body></html>"""
