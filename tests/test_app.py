import os

import pytest

os.environ.setdefault("SECRET_KEY", "test-secret-for-automated-tests")
os.environ.setdefault("APP_ENV", "development")


@pytest.fixture()
def app(tmp_path):
    from app import create_app, db

    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.sqlite'}",
        "WTF_CSRF_ENABLED": False,
        "RATELIMIT_ENABLED": False,
        "MAIL_SUPPRESS_SEND": True,
        "MAIL_USERNAME": None,
        "MAIL_PASSWORD": None,
        "MAIL_DEFAULT_SENDER": None,
        "MAIL_TO": None,
    })
    with application.app_context():
        db.drop_all()
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_all_marketing_routes_load(client):
    paths = [
        "/", "/contact", "/team", "/consulting", "/software/business",
        "/software/science", "/software/robotics", "/software/government",
        "/privacy", "/terms",
    ]
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path
        assert b"<title>" in response.data


def test_contact_form_saves_even_when_email_is_unconfigured(client, app):
    from app import Inquiry, db

    response = client.post("/contact", data={
        "name": "Test User",
        "email": "test@example.com",
        "company": "Example Ltd",
        "phone": "",
        "message": "Please contact me about a software project.",
        "consent": "y",
    }, follow_redirects=True)

    assert response.status_code == 200
    with app.app_context():
        assert db.session.query(Inquiry).count() == 1
        enquiry = db.session.query(Inquiry).first()
        assert enquiry.email == "test@example.com"
        assert enquiry.notification_sent is False


def test_contact_rejects_invalid_email(client, app):
    from app import Inquiry, db

    response = client.post("/contact", data={
        "name": "Test User",
        "email": "not-an-email",
        "message": "This message should not be stored.",
        "consent": "y",
    })
    assert response.status_code == 200
    with app.app_context():
        assert db.session.query(Inquiry).count() == 0


def test_security_headers_are_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_mobile_navigation_and_accessibility_markup(client):
    response = client.get("/")
    assert b"mobile-menu-button" in response.data
    assert b'aria-expanded="false"' in response.data
    assert b"Skip to content" in response.data


def test_robots_and_sitemap(client):
    assert client.get("/robots.txt").status_code == 200
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert b"<urlset" in sitemap.data


def test_unknown_route_uses_branded_404(client):
    response = client.get("/this-route-does-not-exist")
    assert response.status_code == 404
    assert b"Page not found" in response.data



def test_csrf_protection_rejects_post_without_token(tmp_path):
    from app import create_app

    protected_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "csrf-test-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'csrf.sqlite'}",
        "WTF_CSRF_ENABLED": True,
        "RATELIMIT_ENABLED": False,
    })
    response = protected_app.test_client().post("/contact", data={
        "name": "Test User",
        "email": "test@example.com",
        "message": "A request without a CSRF token.",
        "consent": "y",
    })
    assert response.status_code == 400



def test_production_requires_database_url(monkeypatch):
    from app import create_app

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "production-secret-for-test")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="DATABASE_URL is required in production"):
        create_app()
