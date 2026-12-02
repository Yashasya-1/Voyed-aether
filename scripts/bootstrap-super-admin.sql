-- Run ONCE in the Supabase SQL editor after creating your own user in
-- Authentication → Users. Replace the email. This is the only way to create the
-- first super administrator (the API and RLS forbid self-promotion).
update public.profiles set is_super_admin = true where email = 'you@your-domain.example';
select id, email, is_super_admin from public.profiles where is_super_admin;
