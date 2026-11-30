-- Add a separate time list so one medicine reminder can have several daily dose times.
ALTER TABLE medication_reminder
    ADD COLUMN reminder_type VARCHAR(20);

-- Keep the reminder type that was previously stored inside dosage_schedule.
UPDATE medication_reminder
SET reminder_type = CASE
    WHEN dosage_schedule ILIKE 'Refill%' THEN 'Refill'
    ELSE 'Dose'
END;

ALTER TABLE medication_reminder
    ALTER COLUMN reminder_type SET NOT NULL;

ALTER TABLE medication_reminder
    ADD CONSTRAINT medication_reminder_type_check
    CHECK (reminder_type IN ('Dose', 'Refill'));

-- Each row below stores one time linked to its medicine reminder.
CREATE TABLE IF NOT EXISTS medication_reminder_time (
    id SERIAL PRIMARY KEY,
    medication_reminder_id INTEGER NOT NULL
        REFERENCES medication_reminder(id) ON DELETE CASCADE,
    reminder_time TIME NOT NULL,
    UNIQUE (medication_reminder_id, reminder_time)
);

-- Copy the old single time into the new time table before removing the old text column.
INSERT INTO medication_reminder_time (medication_reminder_id, reminder_time)
SELECT id, substring(dosage_schedule FROM '([0-9]{2}:[0-9]{2})')::time
FROM medication_reminder
WHERE substring(dosage_schedule FROM '([0-9]{2}:[0-9]{2})') IS NOT NULL
ON CONFLICT (medication_reminder_id, reminder_time) DO NOTHING;

ALTER TABLE medication_reminder
    DROP COLUMN dosage_schedule;
