package com.medifind.customer;

import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/customer/reminders")
public class CustomerReminderController {

    private final JdbcTemplate databaseAccess;
    private final CustomerAccountLookup customerAccountLookup;

    // Receives database access and the helper that identifies the signed-in customer.
    public CustomerReminderController(JdbcTemplate databaseAccess,
            CustomerAccountLookup customerAccountLookup) {
        this.databaseAccess = databaseAccess;
        this.customerAccountLookup = customerAccountLookup;
    }

    // Returns only reminders that belong to the signed-in customer.
    @GetMapping
    public List<ReminderSummary> getReminders(Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        return databaseAccess.query("""
                SELECT id, medicine_name, dosage_schedule,
                       reminder_start_date, reminder_end_date, is_active
                FROM medication_reminder
                WHERE customer_id = ?
                ORDER BY reminder_start_date DESC, id DESC
                """, (row, rowNumber) -> new ReminderSummary(
                row.getInt("id"),
                row.getString("medicine_name"),
                row.getString("dosage_schedule"),
                row.getObject("reminder_start_date", LocalDate.class),
                row.getObject("reminder_end_date", LocalDate.class),
                row.getBoolean("is_active")), customerId);
    }

    // Saves the medicine, reminder type, time, and chosen date range.
    @PostMapping
    public ReminderSummary addReminder(@RequestBody AddReminderRequest request,
            Authentication signedInUser) {
        if (request.medicineName() == null || request.medicineName().isBlank()
                || request.medicineName().trim().length() > 150) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Enter a medicine name with no more than 150 characters.");
        }
        if (!"Dose".equals(request.reminderType()) && !"Refill".equals(request.reminderType())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Choose either a Dose or Refill reminder.");
        }
        if (request.reminderStartDate() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Choose a start date for the reminder.");
        }
        if (request.reminderEndDate() != null
                && request.reminderEndDate().isBefore(request.reminderStartDate())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "The end date must be the same as or later than the start date.");
        }

        LocalTime reminderTime;
        try {
            reminderTime = LocalTime.parse(request.reminderTime());
        } catch (DateTimeParseException | NullPointerException error) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Enter a valid reminder time.");
        }

        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        String savedSchedule = request.reminderType() + " at " + reminderTime;
        return databaseAccess.queryForObject("""
                INSERT INTO medication_reminder
                    (customer_id, medicine_name, dosage_schedule,
                     reminder_start_date, reminder_end_date)
                VALUES (?, ?, ?, ?::date, ?::date)
                RETURNING id, medicine_name, dosage_schedule,
                          reminder_start_date, reminder_end_date, is_active
                """, (row, rowNumber) -> new ReminderSummary(
                row.getInt("id"),
                row.getString("medicine_name"),
                row.getString("dosage_schedule"),
                row.getObject("reminder_start_date", LocalDate.class),
                row.getObject("reminder_end_date", LocalDate.class),
                row.getBoolean("is_active")), customerId, request.medicineName().trim(), savedSchedule,
                request.reminderStartDate(), request.reminderEndDate());
    }

    // Deletes a reminder only if it belongs to the signed-in customer.
    @DeleteMapping("/{reminderId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void removeReminder(@PathVariable Integer reminderId, Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        databaseAccess.update("""
                DELETE FROM medication_reminder
                WHERE id = ? AND customer_id = ?
                """, reminderId, customerId);
    }

    // Describes a saved reminder. Saving it does not schedule an email or phone alert yet.
    public record ReminderSummary(Integer id, String medicineName, String dosageSchedule,
            LocalDate reminderStartDate, LocalDate reminderEndDate, Boolean active) { }

    // Describes the reminder details sent by the customer dashboard form.
    public record AddReminderRequest(String medicineName, String reminderType, String reminderTime,
            LocalDate reminderStartDate, LocalDate reminderEndDate) { }
}
