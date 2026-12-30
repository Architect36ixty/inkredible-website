CREATE ROLE inkredible_web NOLOGIN;
GRANT CONNECT ON DATABASE postgres TO inkredible_web;
GRANT USAGE ON SCHEMA public TO inkredible_web;
GRANT SELECT (id), INSERT (name, email, company, phone, message),
      UPDATE (notification_sent)
ON TABLE public.inquiry TO inkredible_web;
GRANT USAGE, SELECT ON SEQUENCE public.inquiry_id_seq TO inkredible_web;

CREATE POLICY inquiry_backend_select_id
ON public.inquiry FOR SELECT TO inkredible_web USING (true);
CREATE POLICY inquiry_backend_insert
ON public.inquiry FOR INSERT TO inkredible_web WITH CHECK (true);
CREATE POLICY inquiry_backend_update_notification
ON public.inquiry FOR UPDATE TO inkredible_web USING (true) WITH CHECK (true);
