-- V3 adds the other account roles and links pharmacy staff to those roles.
-- Flyway runs this migration automatically when the backend starts.
-- Role rows define role names; they do not create accounts or assign platform roles.

INSERT INTO roles (role_name, role_description)
VALUES
    ('pharmacist', 'A pharmacist who reviews prescriptions and supports pharmacy operations.'),
    ('pharmacy_manager', 'A pharmacy manager who oversees staff and operations at a pharmacy.'),
    ('rider', 'A delivery rider who can receive and complete delivery assignments.'),
    ('admin', 'A platform administrator who helps manage MediFind operations.'),
    ('super_admin', 'A super administrator with platform-wide administrative responsibility.')
ON CONFLICT (role_name) DO NOTHING;

-- Preserve existing pharmacy staff roles in the shared roles list.
-- Lowercase names and change spaces to underscores so they match the seeded names.
-- The removed generic 'pharmacy' role is not copied into the roles list.
INSERT INTO roles (role_name)
SELECT DISTINCT lower(regexp_replace(btrim(staff_role), '[[:space:]]+', '_', 'g'))
FROM pharmacy_staff
WHERE btrim(staff_role) <> ''
  AND lower(regexp_replace(btrim(staff_role), '[[:space:]]+', '_', 'g')) <> 'pharmacy'
ON CONFLICT (role_name) DO NOTHING;

-- Store each pharmacy-specific staff role as a link to the shared roles list.
-- A staff member can have more than one role at the same pharmacy.
CREATE TABLE IF NOT EXISTS pharmacy_staff_role (
    id SERIAL PRIMARY KEY,
    pharmacy_staff_id INTEGER NOT NULL REFERENCES pharmacy_staff(id),
    role_id INTEGER NOT NULL REFERENCES roles(id),
    UNIQUE (pharmacy_staff_id, role_id)
);

-- Copy old text roles into the new links before removing the text column.
INSERT INTO pharmacy_staff_role (pharmacy_staff_id, role_id)
SELECT pharmacy_staff.id, roles.id
FROM pharmacy_staff
JOIN roles
    ON roles.role_name = lower(regexp_replace(btrim(pharmacy_staff.staff_role), '[[:space:]]+', '_', 'g'))
WHERE lower(regexp_replace(btrim(pharmacy_staff.staff_role), '[[:space:]]+', '_', 'g')) <> 'pharmacy'
ON CONFLICT (pharmacy_staff_id, role_id) DO NOTHING;

-- The link table now stores each staff member's pharmacy-specific roles.
ALTER TABLE pharmacy_staff DROP COLUMN staff_role;
