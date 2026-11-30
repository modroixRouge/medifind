package com.medifind.customer;

import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

// Checks saved medicine schedules and creates private in-app notifications when they are due.
@Component
public class CustomerReminderNotificationScheduler {

    private static final ZoneId GHANA_TIME_ZONE = ZoneId.of("Africa/Accra");

    private final JdbcTemplate databaseAccess;

    // Receives database access so the scheduler can read reminders and save notifications.
    public CustomerReminderNotificationScheduler(JdbcTemplate databaseAccess) {
        this.databaseAccess = databaseAccess;
    }

    // Runs once each minute using Ghana time, even if no customer is viewing the page.
    @Scheduled(cron = "0 * * * * *", zone = "Africa/Accra")
    public void createDueReminderNotifications() {
        LocalDate todayInGhana = LocalDate.now(GHANA_TIME_ZONE);
        LocalTime currentTimeInGhana = LocalTime.now(GHANA_TIME_ZONE)
                .withSecond(0)
                .withNano(0);

        // Save today's due reminders once. Older due times are caught up if the API starts late.
        databaseAccess.update("""
                INSERT INTO customer_notification
                    (customer_id, reminder_time_id, scheduled_date,
                     scheduled_for, title, message)
                SELECT reminder.customer_id,
                       reminder_time.id,
                       clock.local_date,
                       clock.local_date + reminder_time.reminder_time,
                       CASE
                           WHEN reminder.reminder_type = 'Dose' THEN 'Dose reminder'
                           ELSE 'Refill reminder'
                       END,
                       CASE
                           WHEN reminder.reminder_type = 'Dose'
                               THEN 'It is time for your scheduled dose of ' || reminder.medicine_name || '.'
                           ELSE 'It is time for your scheduled refill reminder for ' || reminder.medicine_name || '.'
                       END
                FROM medication_reminder AS reminder
                JOIN medication_reminder_time AS reminder_time
                    ON reminder_time.medication_reminder_id = reminder.id
                CROSS JOIN (SELECT ?::date AS local_date, ?::time AS checked_time) AS clock
                WHERE reminder.is_active = TRUE
                  AND reminder.reminder_start_date <= clock.local_date
                  AND (reminder.reminder_end_date IS NULL
                       OR reminder.reminder_end_date >= clock.local_date)
                  AND reminder_time.reminder_time <= clock.checked_time
                ON CONFLICT (reminder_time_id, scheduled_date) DO NOTHING
                """, todayInGhana, currentTimeInGhana);
    }
}
