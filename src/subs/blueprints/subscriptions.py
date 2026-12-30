from dataclasses import asdict
from typing import Any, cast

from flask import Blueprint, current_app, flash, redirect, request, url_for
from werkzeug import Response

from subs.dashboard_page import add_editor, edit_editor, notify, render_dashboard
from subs.forms.editor import preview_editor, with_locked_values
from subs.forms.subscription import SubscriptionForm, UpdateSubscriptionForm
from subs.repositories import subscription as subscription_repository
from subs.services.subscription import (
    DuplicateSubscriptionError,
    SubscriptionNotFoundError,
    SubscriptionValidationError,
    create_subscription,
    delete_subscription,
    local_today,
    require_subscription,
    update_subscription,
)

bp = Blueprint("subscriptions", __name__)


@bp.errorhandler(SubscriptionNotFoundError)
def handle_missing_subscription(_error: SubscriptionNotFoundError) -> Response:
    flash("That subscription could not be found.", "error")
    return redirect(url_for("subscriptions.index"))


@bp.get("/")
def index() -> str:
    return render_dashboard(sort=request.args.get("sort"))


@bp.get("/subscriptions/add")
def new_subscription() -> str:
    return render_dashboard(editor=add_editor(SubscriptionForm()))


@bp.post("/subscriptions/add")
def add_subscription() -> Response | tuple[str, int]:
    form = SubscriptionForm()
    if form.validate_on_submit():
        try:
            created = create_subscription(**form.service_values())
        except (DuplicateSubscriptionError, SubscriptionValidationError) as error:
            _add_service_errors(form, error)
        else:
            notify(f"{created.service} added", created)
            return redirect(url_for("subscriptions.index"))

    return render_dashboard(editor=add_editor(form)), 422


@bp.get("/subscriptions/preview")
def preview_subscription() -> dict[str, Any]:
    """Answers at once, except with the header `Look-Up-Icon`, which can take as long as a lookup.

    It is a header because another website can open this address with any parameters, but cannot send a header.
    """
    form = SubscriptionForm(formdata=request.args, meta={"csrf": False})
    form.validate()
    subscription_id = request.args.get("id", type=int)
    subscription = subscription_repository.get_subscription_by_id(subscription_id) if subscription_id else None
    today = local_today(current_app.config["TIMEZONE"])
    return asdict(preview_editor(form, subscription, today, look_up_icon="Look-Up-Icon" in request.headers))


@bp.get("/subscriptions/<int:subscription_id>")
def get_subscription(subscription_id: int) -> str:
    subscription = require_subscription(subscription_id)
    form = UpdateSubscriptionForm(formdata=None, obj=subscription)
    return render_dashboard(editor=edit_editor(form, subscription, asks_to_delete="delete" in request.args))


@bp.post("/subscriptions/<int:subscription_id>")
def update_subscription_route(subscription_id: int) -> Response | tuple[str, int]:
    subscription = require_subscription(subscription_id)
    form = UpdateSubscriptionForm(formdata=with_locked_values(request.form, subscription))
    if form.validate_on_submit():
        try:
            updated = update_subscription(
                subscription_id=subscription_id,
                active=cast(bool, form.active.data),
                as_of=local_today(current_app.config["TIMEZONE"]),
                **form.service_values(),
            )
        except (DuplicateSubscriptionError, SubscriptionValidationError) as error:
            _add_service_errors(form, error)
        else:
            notify(f"{updated.service} saved", updated)
            return redirect(url_for("subscriptions.index"))

    return render_dashboard(editor=edit_editor(form, subscription)), 422


@bp.post("/subscriptions/<int:subscription_id>/remove")
def remove_subscription(subscription_id: int) -> Response:
    deleted = delete_subscription(subscription_id)
    notify(f"{deleted.service} deleted", deleted)
    return redirect(url_for("subscriptions.index"))


def _add_service_errors(
    form: SubscriptionForm, error: DuplicateSubscriptionError | SubscriptionValidationError
) -> None:
    if isinstance(error, DuplicateSubscriptionError):
        errors = {"service": f"{form.service.data} is already on your list."}
    else:
        errors = error.errors
    for field_name, message in errors.items():
        target = form[field_name].errors if field_name in form else form.form_errors
        cast(list[str], target).append(message)
