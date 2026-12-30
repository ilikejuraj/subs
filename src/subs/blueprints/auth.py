from typing import cast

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
from subs.forms.auth import LoginForm

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login() -> Response | str:
    if session.get("authenticated"):
        return redirect(url_for("subscriptions.index"))

    form = LoginForm()

    if form.validate_on_submit():
        if check_password_hash(current_app.config["PASSPHRASE_HASH"], form.passphrase.data):
            session.clear()
            session["authenticated"] = True
            return redirect(url_for("subscriptions.index"))

        cast(list[str], form.passphrase.errors).append("Wrong passphrase. Try again.")

    return render_dashboard(login_form=form)


@bp.post("/logout")
def logout() -> Response:
    session.clear()
    flash("Logged out")
    return redirect(url_for("subscriptions.index"))
