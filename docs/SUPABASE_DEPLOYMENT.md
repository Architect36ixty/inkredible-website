# Supabase PostgreSQL deployment

This site uses Supabase PostgreSQL for durable contact enquiries. The Flask process connects directly to Postgres through the Supabase **Session Pooler**; it does not use the browser Data API, and no Supabase key belongs in the browser.

## Project

- Project: `Inkredible-Website`
- Project ref: `pydtkntyeejzrhcouqln`
- Region: `sa-east-1`
- Dashboard: https://supabase.com/dashboard/project/pydtkntyeejzrhcouqln

The `public.inquiry` table is created by the checked-in migrations in `supabase/migrations/`. Row Level Security is enabled. The public `anon` and `authenticated` roles have no table or sequence privileges. The backend role `inkredible_web` has the minimum column privileges needed to insert enquiries, receive generated IDs, and update the mail-notification flag.

The migration files mirror the migrations already applied to this project. Do not run them again manually in the SQL Editor. For a new environment, use the Supabase CLI migration workflow.

## 1. Set a password for the backend role

A login role has been created as `inkredible_web`. Set its password in the Supabase SQL Editor. Generate a long random alphanumeric password using a password manager or a local generator. Do not send it in chat, put it in Git, or use the database owner password for this role.

Run the following in the SQL Editor, replacing the placeholder with the generated password:

```sql
ALTER ROLE inkredible_web PASSWORD 'REPLACE_WITH_YOUR_RANDOM_ALPHANUMERIC_PASSWORD';
```

Use an alphanumeric password (no punctuation) so it does not require URL encoding in the Postgres connection URI.

## 2. Copy the IPv4 Session Pooler URI

In the Supabase project, open **Connect** and select **Session pooler**. Copy the URI shown there. Use the host, port and database exactly as shown. The session pooler is the IPv4-compatible choice for the current Render service.

The default pooler URI will normally use a username of `postgres.pydtkntyeejzrhcouqln`. Change only the username portion to:

```
inkredible_web.pydtkntyeejzrhcouqln
```

Keep the pooler host and port from the Dashboard; do not construct the pooler host yourself. Keep TLS enabled by retaining `sslmode=require` in the URI or by relying on the application's psycopg SSL setting.

Do not use the direct database host (`db.<project-ref>.supabase.co:5432`) for this Render service: direct connections are IPv6-only unless an IPv4 add-on is enabled.

## 3. Configure the existing Render web service

Open https://dashboard.render.com/web/srv-d60r1h7fte5s73bcoev0 and add or update these environment variables:

| Key | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | The full Session Pooler URI with the `inkredible_web.pydtkntyeejzrhcouqln` username and the password set in step 1 |
| `SECRET_KEY` | A new long random secret; do not reuse the database password |

Keep existing mail and company variables as they are. Save the changes and deploy only after the Supabase branch has been merged. Do not put any credential in `render.yaml`, GitHub, or a checked-in `.env` file.

## 4. Verify

After deployment:

1. Open `https://inkredible-website.onrender.com/healthz`; expect HTTP 200 and `{"status":"ok"}`.
2. Submit a test enquiry through `/contact`.
3. In the Supabase SQL Editor, check that a new record exists:

   ```sql
   SELECT id, name, email, created_at, notification_sent
   FROM public.inquiry
   ORDER BY id DESC
   LIMIT 5;
   ```

4. Confirm the same enquiry remains after a Render redeploy.

The application intentionally fails during production startup when `DATABASE_URL` is missing. This prevents a silent fallback to Render's ephemeral local SQLite filesystem.

## Notes

- The contact-form backend uses SQLAlchemy and psycopg over TLS; it does not need Supabase Auth, Storage, Realtime, or a browser API key.
- Enquiry content is personal information. Restrict access to Supabase dashboard users, agree a retention period, and review the site's privacy notice before publishing it as a final POPIA notice.
- The project currently belongs to the organisation's Free plan. Confirm the current Supabase plan limits and pause/restore behaviour in the Dashboard before treating this as a business-critical lead database.
