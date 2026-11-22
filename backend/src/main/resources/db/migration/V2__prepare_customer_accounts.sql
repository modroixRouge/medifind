-- The registration page creates customer accounts only.
-- Staff and admin roles must be assigned through a trusted approval process.
INSERT INTO roles (role_name, role_description)
VALUES ('customer', 'A customer who can search and place orders.')
ON CONFLICT (role_name) DO NOTHING;

-- Store email addresses in lowercase and prevent case-only duplicates.
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lowercase_index
    ON users (LOWER(email));
