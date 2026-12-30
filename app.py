"""Inkredible Text production Flask application.

Configuration is supplied through environment variables. Enquiries are persisted
before email delivery is attempted so temporary mail failures do not lose leads.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

from dotenv import load_dotenv

# Keep local development compatible with a project .env file.
load_dotenv()

from flask import (
    Flask, Response, flash, jsonify, redirect, render_template, request, url_for
)
from flask_mail import Mail, Message
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect, FlaskForm
from flask_wtf.csrf import CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix
from wtforms import BooleanField, StringField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional, Regexp

db = SQLAlchemy(session_options={"expire_on_commit": False})
mail = Mail()
csrf = CSRFProtect()
limiter = Limiter(get_remote_address)

PAGE_META = {
    "index": (
        "Inkredible Text | Intelligent Software & Automation",
        "Inkredible Text develops custom software, intelligent automation and robotics-oriented solutions for business, research and public service."
    ),
    "contact": (
        "Contact Inkredible Text | Start a Project",
        "Contact Inkredible Text to discuss custom software, automation, AI integration, research tools and robotics projects."
    ),
    "team": (
        "How We Work | Inkredible Text",
        "Learn about Inkredible Text's delivery approach, technical ownership and project collaboration."
    ),
    "consulting": (
        "Technology Consulting | Inkredible Text",
        "Software architecture, data engineering, AI strategy, systems integration and security-focused technology consulting."
    ),
    "business": (
        "Business Software & Automation | Inkredible Text",
        "Custom enterprise applications, business process automation, portals, internal tools and financial system integrations."
    ),
    "science": (
        "Scientific Software & Research Tools | Inkredible Text",
        "Research software, data pipelines, computational modelling and laboratory collaboration tools."
    ),
    "robotics": (
        "Robotics Software & Automation | Inkredible Text",
        "Software for human-robot collaboration, assisted living research and automation in hazardous or labour-intensive environments."
    ),
    "government": (
        "Government & Municipal Software | Inkredible Text",
        "Digital public services, municipal platforms, data integration and software for transparent and efficient service delivery."
    ),
    "privacy": (
        "Privacy Notice | Inkredible Text",
        "Read how Inkredible Text handles personal information submitted through its website."
    ),
    "terms": (
        "Website Terms | Inkredible Text",
        "Website terms for accessing Inkredible Text's website and contacting the company about its services."
    ),
}


class ContactForm(FlaskForm):
    name = StringField(
        "Your name",
        validators=[DataRequired(), Length(max=100), Regexp(r"^[^\r\n\x00-\x1f\x7f]+$", message="Please enter a valid name.")],
    )
    email = StringField(
        "Email address",
        validators=[DataRequired(), Email(), Length(max=254)],
    )
    company = StringField("Company or organisation", validators=[Optional(), Length(max=120), Regexp(r"^[^\r\n\x00-\x1f\x7f]*$", message="Please remove control characters.")])
    phone = StringField("Phone number (optional)", validators=[Optional(), Length(max=30), Regexp(r"^[^\r\n\x00-\x1f\x7f]*$", message="Please enter a valid phone number.")])
    message = TextAreaField(
        "How can we help?",
        validators=[DataRequired(), Length(min=10, max=5000)],
    )
    consent = BooleanField(
        "I have read the privacy notice and consent to Inkredible Text using these details to respond to my enquiry.",
        validators=[DataRequired(message="Please confirm the privacy notice before submitting.")],
    )


class Inquiry(db.Model):
    """A website enquiry, saved independently of the mail notification."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False, index=True)
    company = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    notification_sent = db.Column(db.Boolean, nullable=False, default=False)


def _database_uri() -> str:
    uri = os.getenv("DATABASE_URL", "").strip()
    if not uri:
        instance_dir = Path(os.getenv("INSTANCE_PATH", Path(__file__).resolve().parent / "instance"))
        instance_dir.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{instance_dir / 'inkredible.sqlite3'}"
    if uri.startswith("postgres://"):
        return uri.replace("postgres://", "postgresql+psycopg://", 1)
    if uri.startswith("postgresql://") and "+psycopg" not in uri:
        return uri.replace("postgresql://", "postgresql+psycopg://", 1)
    return uri


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    secret_key = os.getenv("SECRET_KEY")
    if not secret_key and not test_config:
        raise RuntimeError(
            "SECRET_KEY is required. Generate a random value and set it in the hosting provider's environment."
        )

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    database_url = os.getenv("DATABASE_URL", "").strip()
    if app_env == "production" and not database_url:
        raise RuntimeError(
            "DATABASE_URL is required in production. Set the Supabase PostgreSQL "
            "session-pooler connection string in the hosting environment."
        )

    database_uri = _database_uri()
    engine_options = {"pool_pre_ping": True, "pool_recycle": 300}
    if database_uri.startswith("postgresql+psycopg://"):
        engine_options["connect_args"] = {"sslmode": "require", "connect_timeout": 10}

    app.config.update(
        SECRET_KEY=secret_key or "test-only-secret-do-not-use-in-production",
        SQLALCHEMY_DATABASE_URI=database_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS=engine_options,
        MAX_CONTENT_LENGTH=16 * 1024,
        WTF_CSRF_TIME_LIMIT=timedelta(hours=2),
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        MAIL_SERVER=os.getenv("MAIL_SERVER", "smtp.gmail.com"),
        MAIL_PORT=int(os.getenv("MAIL_PORT", "587")),
        MAIL_USE_TLS=os.getenv("MAIL_USE_TLS", "true").lower() in {"1", "true", "yes"},
        MAIL_USE_SSL=os.getenv("MAIL_USE_SSL", "false").lower() in {"1", "true", "yes"},
        MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
        MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
        MAIL_DEFAULT_SENDER=os.getenv("MAIL_FROM") or os.getenv("MAIL_USERNAME"),
        MAIL_TO=os.getenv("MAIL_TO") or os.getenv("MAIL_USERNAME"),
        SITE_URL=os.getenv("SITE_URL", "https://inkredible-website.onrender.com").rstrip("/"),
        COMPANY_NAME="Inkredible Text (Pty) Ltd",
        COMPANY_REGISTRATION=os.getenv("COMPANY_REGISTRATION", "").strip(),
        CONTACT_EMAIL=os.getenv("CONTACT_EMAIL", "").strip(),
        CONTACT_PHONE=os.getenv("CONTACT_PHONE", "").strip(),
        CONTACT_ADDRESS=os.getenv("CONTACT_ADDRESS", "").strip(),
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_DEFAULT=["200 per day", "50 per hour"],
        SEND_FILE_MAX_AGE_DEFAULT=timedelta(days=1),
    )
    if test_config:
        app.config.update(test_config)

    # Render terminates TLS at its proxy. Trust only the first proxy hop.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    app.logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())

    @app.context_processor
    def inject_site_context():
        endpoint = request.endpoint or "index"
        title, description = PAGE_META.get(
            endpoint,
            ("Inkredible Text | Custom Software & Automation", PAGE_META["index"][1]),
        )
        canonical = urljoin(
            app.config["SITE_URL"] + "/",
            request.path.lstrip("/"),
        )
        return {
            "current_year": datetime.now(timezone.utc).year,
            "page_title": title,
            "page_description": description,
            "canonical_url": canonical,
            "company_name": app.config["COMPANY_NAME"],
            "company_registration": app.config["COMPANY_REGISTRATION"],
            "contact_email": app.config["CONTACT_EMAIL"],
            "contact_phone": app.config["CONTACT_PHONE"],
            "contact_address": app.config["CONTACT_ADDRESS"],
            "current_endpoint": endpoint,
        }

    @app.after_request
    def add_security_headers(response: Response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=()",
        )
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "font-src 'self'; connect-src 'self'; upgrade-insecure-requests",
        )
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        if request.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "public, max-age=86400")
        return response

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/team")
    def team():
        return render_template("team.html")

    @app.get("/consulting")
    def consulting():
        return render_template("consulting.html")

    @app.get("/software/business")
    def business():
        return render_template("business.html")

    @app.get("/software/science")
    def science():
        return render_template("science.html")

    @app.get("/software/robotics")
    def robotics():
        return render_template("robotics.html")

    @app.get("/software/government")
    def government():
        return render_template("government.html")

    @app.route("/contact", methods=["GET", "POST"])
    @limiter.limit("5 per minute; 20 per hour", methods=["POST"])
    def contact():
        form = ContactForm()
        if request.method == "POST":
            # A filled honeypot is treated as a generic success and never stored.
            if request.form.get("website", "").strip():
                flash("Thank you. Your enquiry has been received.", "success")
                return redirect(url_for("contact"), code=303)

            if form.validate_on_submit():
                inquiry = Inquiry(
                    name=form.name.data.strip(),
                    email=form.email.data.strip().lower(),
                    company=(form.company.data or "").strip() or None,
                    phone=(form.phone.data or "").strip() or None,
                    message=form.message.data.strip(),
                )
                try:
                    db.session.add(inquiry)
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    app.logger.exception("Unable to persist a website enquiry")
                    flash("We could not save your enquiry. Please try again or contact us directly.", "error")
                    return render_template("contact.html", form=form), 503

                email_ready = bool(
                    app.config.get("MAIL_SERVER")
                    and app.config.get("MAIL_DEFAULT_SENDER")
                    and app.config.get("MAIL_TO")
                    and app.config.get("MAIL_USERNAME")
                    and app.config.get("MAIL_PASSWORD")
                )
                if email_ready:
                    try:
                        email_message = Message(
                            subject=f"New website enquiry from {inquiry.name}",
                            recipients=[app.config["MAIL_TO"]],
                            sender=app.config["MAIL_DEFAULT_SENDER"],
                            reply_to=inquiry.email,
                            body=(
                                f"Name: {inquiry.name}\n"
                                f"Email: {inquiry.email}\n"
                                f"Company: {inquiry.company or 'Not supplied'}\n"
                                f"Phone: {inquiry.phone or 'Not supplied'}\n\n"
                                f"Message:\n{inquiry.message}\n"
                            ),
                        )
                        mail.send(email_message)
                        inquiry.notification_sent = True
                        db.session.commit()
                        flash("Thank you. Your enquiry has been received and our team has been notified.", "success")
                    except Exception:
                        db.session.rollback()
                        app.logger.exception("Enquiry %s was saved but its email notification failed", inquiry.id)
                        flash(
                            "Your enquiry has been saved, but our email notification is temporarily unavailable. "
                            "We will follow up using the details you provided.",
                            "success",
                        )
                else:
                    flash(
                        "Your enquiry has been saved. Email notifications are not configured yet, but your submission has been recorded.",
                        "success",
                    )
                return redirect(url_for("contact"), code=303)

            flash("Please check the highlighted fields and try again.", "error")

        return render_template("contact.html", form=form)

    @app.get("/privacy")
    def privacy():
        return render_template("privacy.html")

    @app.get("/terms")
    def terms():
        return render_template("terms.html")

    @app.get("/favicon.ico")
    def favicon_ico():
        # Legacy browsers often probe this path even when an SVG icon is declared.
        return redirect(url_for("static", filename="favicon.svg"), code=301)

    @app.get("/robots.txt")
    def robots():
        body = (
            "User-agent: *\n"
            "Allow: /\n"
            f"Sitemap: {app.config['SITE_URL']}/sitemap.xml\n"
        )
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        endpoints = [
            "index", "contact", "team", "consulting", "business",
            "science", "robotics", "government", "privacy", "terms",
        ]
        urls = "".join(
            f"<url><loc>{app.config['SITE_URL']}{url_for(endpoint)}</loc></url>"
            for endpoint in endpoints
        )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"{urls}</urlset>"
        )
        return Response(xml, mimetype="application/xml")

    @app.get("/healthz")
    def healthz():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok"), 200
        except Exception:
            app.logger.exception("Health check database query failed")
            return jsonify(status="unavailable"), 503

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return render_template(
            "error.html",
            error_code=400,
            heading="Your session needs refreshing",
            message="Please reload the page and submit the form again.",
        ), 400

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html",
            error_code=404,
            heading="Page not found",
            message="The page may have moved, or the address may be incorrect.",
        ), 404

    @app.errorhandler(429)
    def rate_limited(_error):
        return render_template(
            "error.html",
            error_code=429,
            heading="A brief pause",
            message="Too many requests were received. Please wait a moment and try again.",
        ), 429

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        app.logger.exception("Unhandled application error")
        return render_template(
            "error.html",
            error_code=500,
            heading="Something went wrong",
            message="The site could not complete that request. Please try again shortly.",
        ), 500

    # Database schema is managed through Supabase migrations. The web role
    # has no schema DDL privileges, so do not run create_all/drop_all on startup.

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
