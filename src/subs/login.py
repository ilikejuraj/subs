"""Knows who is logged in. The login has its own cookie, and only a login and a logout write it.

It must not move into the session. An answer that changes the session sends back all that its request knew, so the answer
to a slow save would undo a logout.
"""

from flask import current_app, request
from itsdangerous import BadSignature, TimestampSigner
from werkzeug import Response

_COOKIE = "login"


def is_owner() -> bool:
    lifetime = int(current_app.permanent_session_lifetime.total_seconds())
    try:
        _signer().unsign(request.cookies.get(_COOKIE, ""), max_age=lifetime)
    except BadSignature:
        return False
    return True


def remember_login(response: Response) -> None:
    response.set_cookie(
        _COOKIE,
        _signer().sign("owner").decode(),
        secure=current_app.config["SESSION_COOKIE_SECURE"],
        httponly=current_app.config["SESSION_COOKIE_HTTPONLY"],
        samesite=current_app.config["SESSION_COOKIE_SAMESITE"],
    )


def forget_login(response: Response) -> None:
    response.delete_cookie(
        _COOKIE,
        secure=current_app.config["SESSION_COOKIE_SECURE"],
        httponly=current_app.config["SESSION_COOKIE_HTTPONLY"],
        samesite=current_app.config["SESSION_COOKIE_SAMESITE"],
    )


def _signer() -> TimestampSigner:
    # The app also signs sessions and CSRF tokens, and guests get those. The salt tells them apart from a login.
    return TimestampSigner(current_app.config["SECRET_KEY"], salt="login")
