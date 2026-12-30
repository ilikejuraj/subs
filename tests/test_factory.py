from conftest import Repository

from subs import create_app


def test_production_serves_login_page(app_config: dict[str, object], repository: Repository) -> None:
    app = create_app(app_config | {"APP_ENV": "production"})

    assert app.test_client().get("/login").status_code == 200


def test_production_enables_secure_cookie(app_config: dict[str, object]) -> None:
    app = create_app(app_config | {"APP_ENV": "production"})

    assert app.config["SESSION_COOKIE_SECURE"] is True
