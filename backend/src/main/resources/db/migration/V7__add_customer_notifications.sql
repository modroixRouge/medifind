-- Save private notifications for the customer who owns each reminder.
CREATE TABLE IF NOT EXISTS customer_notification (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id) ON DELETE CASCADE,
    reminder_time_id INTEGER NOT NULL
        REFERENCES medication_reminder_time(id) ON DELETE CASCADE,
    scheduled_date DATE NOT NULL,
    scheduled_for TIMESTAMP NOT NULL,
    title VARCHAR(120) NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at TIMESTAMP WITH TIME ZONE,
    UNIQUE (reminder_time_id, scheduled_date)
);

-- Keep each customer's newest notifications quick to load.
CREATE INDEX IF NOT EXISTS customer_notification_customer_created_index
    ON customer_notification (customer_id, created_at DESC);

-- Keep unread notification counts quick to calculate.
CREATE INDEX IF NOT EXISTS customer_notification_customer_unread_index
    ON customer_notification (customer_id, read_at)
    WHERE read_at IS NULL;
