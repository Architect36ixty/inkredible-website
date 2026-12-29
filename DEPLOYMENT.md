# Production deployment

## Render setup

1. Review the environment values in `.env.example`.
2. Set `SECRET_KEY` in the Render service (Render Blueprint can generate this automatically).
3. Attach a Render PostgreSQL database and set `DATABASE_URL` to its **internal** connection URL. The application converts Render's `postgres://` URL form to the psycopg SQLAlchemy dialect automatically.
4. Configure `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` and `MAIL_TO`. For Gmail, use an app password where required; never use the account's normal password.
5. Set verified `COMPANY_REGISTRATION`, `CONTACT_EMAIL`, `CONTACT_PHONE` and `CONTACT_ADDRESS` values. Leave a value empty until it has been checked.
6. Confirm `SITE_URL` is the canonical public URL.
7. Deploy and verify `/healthz`, `/robots.txt`, `/sitemap.xml`, `/privacy`, `/terms` and the contact form.

The contact form writes to the database before attempting email delivery. A missing or temporarily unavailable mail configuration therefore does not discard a valid enquiry. Check application logs for a notification failure and configure email before announcing the site.

## Render persistence

The default SQLite database is useful for local development only. Render web-service filesystems are not durable across deploys/restarts unless a persistent disk is configured. Use PostgreSQL for production enquiries. Do not use the SQLite fallback for business-critical lead storage on an ephemeral service.

## Rate limiting

The included `memory://` limiter is suitable for a small single-instance deployment. For multiple instances/workers, configure a shared Redis-compatible storage URI so the rate limit is consistent across workers and deploys.

## CSS build

Compiled Tailwind CSS is committed as `static/css/app.css`; the production site does not load the Tailwind Play CDN. To regenerate after changing template classes:

```bash
npm install
npm run build:css
```

Node.js and npm are required only when regenerating frontend assets; the deployed Flask app serves the compiled CSS file directly.

## Security checklist

- Keep `.env` and all secret values out of Git.
- Rotate any secret previously committed or used as a default.
- Confirm production is HTTPS and the response includes HSTS.
- Check the enforced Content Security Policy after adding any third-party integration; add only the exact required source.
- Review the draft privacy notice and terms with the responsible person/legal adviser before treating them as approved legal documents.
- Agree an enquiry retention period and implement deletion/retention controls appropriate to the company's records policy.
- Test email delivery from the production environment; never assume a successful form response proves a notification was delivered.
