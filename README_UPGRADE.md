# Inkredible Text website — production readiness update

This branch addresses the issues listed in the website review dated 29 December 2026.

## Included

- Responsive navigation with a mobile toggle, keyboard support, focus styling and skip link.
- Contact form with CSRF protection, server-side validation, a honeypot and IP rate limits.
- Persistent enquiry records written before optional email delivery.
- Production security headers, secure session-cookie settings and environment-managed secrets.
- Compiled Tailwind CSS served locally rather than the browser Play CDN.
- Page-specific metadata, canonical URLs, robots.txt, sitemap.xml and an SVG favicon.
- Branded 404/429/500/CSRF error pages.
- Privacy and terms drafts with explicit review notes and no invented registration/contact information.
- Automated route, contact persistence, validation, security-header and SEO endpoint tests.

## Important deployment actions

Set a strong `SECRET_KEY`, configure a persistent PostgreSQL `DATABASE_URL`, configure mail credentials and verified company contact/registration details in Render. See `DEPLOYMENT.md` and `.env.example`.

The privacy notice and terms remain drafts until approved by the company. No fake employee profiles or unverified social links are displayed.
