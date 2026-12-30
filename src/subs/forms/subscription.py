import re
from datetime import date
from decimal import Decimal
from typing import cast

from flask import current_app
from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    DecimalField,
    IntegerField,
    RadioField,
    SelectChoice,
    SelectField,
    StringField,
)
from wtforms.validators import (
    URL,
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)
from wtforms.widgets import TextInput

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.enums.payment_method import PaymentMethod
from subs.services.icons import is_website
from subs.services.subscription import SubscriptionInput, local_today

_CENT = Decimal("0.01")
_MAX_COST = Decimal("99999999.99")
_SMALLINT_MIN = -32768
_SMALLINT_MAX = 32767
_COST_MESSAGE = "Enter an amount, like 9.99."
_INTERVAL_MESSAGE = "Enter 1 or more, up to 32,767."
_OFFSET_MESSAGE = "Enter whole days, from -32,768 to 32,767."
_ICON_MESSAGE = "Enter an image link or a website."
_IMAGE_LINK_VALIDATORS = (
    URL(require_tld=False, message=_ICON_MESSAGE),
    Regexp(r"^https?://\S+$", flags=re.IGNORECASE, message=_ICON_MESSAGE),
)


def _strip(value: str | None) -> str:
    return value.strip() if value is not None else ""


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def _coerce_active(value: str | bool) -> bool:
    if isinstance(value, bool):
        return value
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError


def _default_start_date() -> date:
    return local_today(current_app.config["TIMEZONE"])


def _validate_icon(form: FlaskForm, field: StringField) -> None:
    if not is_website(cast(str, field.data)):
        for validate in _IMAGE_LINK_VALIDATORS:
            validate(form, field)


def _validate_cost(_form: FlaskForm, field: DecimalField) -> None:
    amount = field.data
    if amount is None or not amount.is_finite() or amount < 0:
        raise ValidationError(_COST_MESSAGE)
    if amount > _MAX_COST:
        raise ValidationError("Enter an amount up to 99,999,999.99.")
    if amount != amount.quantize(_CENT):
        raise ValidationError("Enter an amount with at most two decimals, like 9.99.")


class CostField(DecimalField):
    """Accepts a decimal comma, which the Slovak iPhone keypad types."""

    def process_formdata(self, valuelist: list[str]) -> None:
        super().process_formdata([value.replace(",", ".") for value in valuelist])


class SubscriptionForm(FlaskForm):
    service = StringField(
        "Service",
        filters=[_strip],
        validators=[
            DataRequired(message="Enter a name."),
            Length(max=32, message="Enter at most 32 characters."),
        ],
    )
    image_url = StringField(
        "Icon",
        filters=[_strip_optional],
        validators=[Optional(), _validate_icon],
    )
    category = RadioField(
        "Category",
        choices=[category.value for category in Category],
        coerce=Category,
        default=Category.ENTERTAINMENT,
        validators=[InputRequired(message="Choose a category.")],
    )
    cost = CostField(
        "Cost in €",
        widget=TextInput(),
        places=2,
        validators=[
            InputRequired(message=_COST_MESSAGE),
            _validate_cost,
        ],
    )
    start_date = DateField(
        "First charge",
        format="%Y-%m-%d",
        default=_default_start_date,
        validators=[InputRequired(message="Choose a date.")],
    )
    billing_interval = IntegerField(
        "Repeats every",
        widget=TextInput(),
        default=1,
        validators=[
            InputRequired(message=_INTERVAL_MESSAGE),
            NumberRange(min=1, max=_SMALLINT_MAX, message=_INTERVAL_MESSAGE),
        ],
    )
    billing_period = SelectField(
        "Billing period",
        choices=[SelectChoice(period.value, f"{period.value}s") for period in BillingPeriod],
        coerce=BillingPeriod,
        default=BillingPeriod.MONTH,
        validators=[InputRequired(message="Choose a billing period.")],
    )
    billing_date_offset = IntegerField(
        "Access offset",
        widget=TextInput(),
        default=0,
        validators=[
            InputRequired(message=_OFFSET_MESSAGE),
            NumberRange(min=_SMALLINT_MIN, max=_SMALLINT_MAX, message=_OFFSET_MESSAGE),
        ],
    )
    payment_method = SelectField(
        "Paid with",
        choices=[method.value for method in PaymentMethod],
        coerce=PaymentMethod,
        default=PaymentMethod.MBANK_MASTERCARD,
        validators=[InputRequired(message="Choose a payment method.")],
    )

    def service_values(self) -> SubscriptionInput:
        """Return service inputs after successful form validation."""
        return {
            "service": cast(str, self.service.data),
            "start_date": cast(date, self.start_date.data),
            "category": cast(Category, self.category.data),
            "billing_period": cast(BillingPeriod, self.billing_period.data),
            "billing_interval": cast(int, self.billing_interval.data),
            "billing_date_offset": cast(int, self.billing_date_offset.data),
            "payment_method": cast(PaymentMethod, self.payment_method.data),
            "cost": cast(Decimal, self.cost.data),
            "image_url": self.image_url.data,
        }


class UpdateSubscriptionForm(SubscriptionForm):
    active = RadioField(
        "Status",
        choices=[SelectChoice("true", "Active"), SelectChoice("false", "Cancelled")],
        coerce=_coerce_active,
        default=True,
        validators=[InputRequired(message="Choose a status.")],
    )
