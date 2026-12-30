from typing import Any, cast

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    session,
    url_for,
)
from werkzeug import Response
from werkzeug.security import check_password_hash

from subs.dashboard_page import render_dashboard
from subs.extensions import csrf
from subs.forms.auth import LoginForm
from subs.login import forget_login, is_owner, remember_login

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login() -> Response | str:
    if is_owner():
        return redirect(url_for("subscriptions.index"))

    form = LoginForm()

    if form.validate_on_submit():
        if check_password_hash(current_app.config["PASSPHRASE_HASH"], form.passphrase.data):
            session.clear()
            response = redirect(url_for("subscriptions.index"))
            remember_login(response)
            return response

        # Safari sends the form again when its answer is reloaded, so the answer must not be a page.
        session["wrong_passphrase"] = True
        return redirect(url_for("auth.login"))

    if session.pop("wrong_passphrase", False):
        cast(Any, form.passphrase).errors = ["Wrong passphrase. Try again."]

    return render_dashboard(login_form=form)


@bp.post("/logout")
@csrf.exempt  # The token of an old page has expired, and logging out must still work.
def logout() -> Response:
    session.clear()
    flash("Logged out")
    response = redirect(url_for("subscriptions.index"))
    forget_login(response)
    return response
