package com.medifind.customer;

import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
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
    private final CustomerAccountLookup customerIdFinder;

    // Receives database access and the helper that identifies the signed-in customer.
    public CustomerReminderController(JdbcTemplate databaseAccess,
            CustomerAccountLookup customerIdFinder) {
        this.databaseAccess = databaseAccess;
        this.customerIdFinder = customerIdFinder;
    }

    // Returns each reminder together with all of its daily times.
    @GetMapping
    public List<ReminderSummary> getReminders(Authentication signedInUser) {
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        List<ReminderSummary> savedReminders = databaseAccess.query("""
                SELECT id, medicine_name, reminder_type,
                       reminder_start_date, reminder_end_date, is_active
                FROM medication_reminder
                WHERE customer_id = ?
                ORDER BY reminder_start_date DESC, id DESC
                """, (row, rowNumber) -> new ReminderSummary(
                row.getInt("id"),
                row.getString("medicine_name"),
                row.getString("reminder_type"),
                List.of(),
                row.getObject("reminder_start_date", LocalDate.class),
                row.getObject("reminder_end_date", LocalDate.class),
                row.getBoolean("is_active")), customerId);

        List<ReminderSummary> remindersWithTimes = new ArrayList<>();
        for (ReminderSummary reminder : savedReminders) {
            List<LocalTime> savedTimes = findReminderTimes(reminder.id());
            remindersWithTimes.add(new ReminderSummary(
                    reminder.id(),
                    reminder.medicineName(),
                    reminder.reminderType(),
                    savedTimes,
                    reminder.reminderStartDate(),
                    reminder.reminderEndDate(),
                    reminder.active()));
        }
        return remindersWithTimes;
    }

    // Saves one medicine reminder and all of the times selected for it.
    @PostMapping
    @Transactional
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

        List<LocalTime> chosenTimes = parseReminderTimes(request.reminderTimes());
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        Integer reminderId = databaseAccess.queryForObject("""
                INSERT INTO medication_reminder
                    (customer_id, medicine_name, reminder_type,
                     reminder_start_date, reminder_end_date)
                VALUES (?, ?, ?, ?, ?)
                RETURNING id
                """, Integer.class, customerId, request.medicineName().trim(), request.reminderType(),
                request.reminderStartDate(), request.reminderEndDate());

        for (LocalTime reminderTime : chosenTimes) {
            databaseAccess.update("""
                    INSERT INTO medication_reminder_time
                        (medication_reminder_id, reminder_time)
                    VALUES (?, ?)
                    """, reminderId, reminderTime);
        }

        return new ReminderSummary(
                reminderId,
                request.medicineName().trim(),
                request.reminderType(),
                chosenTimes,
                request.reminderStartDate(),
                request.reminderEndDate(),
                true);
    }

    // Rejects a reminder with no times, invalid times, or duplicate times.
    private List<LocalTime> parseReminderTimes(List<String> requestedTimes) {
        if (requestedTimes == null || requestedTimes.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Add at least one reminder time.");
        }

        List<LocalTime> parsedTimes = new ArrayList<>();
        Set<LocalTime> uniqueTimes = new HashSet<>();
        for (String requestedTime : requestedTimes) {
            LocalTime parsedTime;
            try {
                parsedTime = LocalTime.parse(requestedTime);
            } catch (DateTimeParseException | NullPointerException error) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Enter a valid time for every reminder.");
            }

            if (!uniqueTimes.add(parsedTime)) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Each reminder time must be different.");
            }
            parsedTimes.add(parsedTime);
        }
        return parsedTimes;
    }

    // Reads the times attached to one reminder in time order.
    private List<LocalTime> findReminderTimes(Integer reminderId) {
        return databaseAccess.query("""
                SELECT reminder_time
                FROM medication_reminder_time
                WHERE medication_reminder_id = ?
                ORDER BY reminder_time
                """, (row, rowNumber) -> row.getObject("reminder_time", LocalTime.class), reminderId);
    }

    // Deletes a reminder only if it belongs to the signed-in customer.
    @DeleteMapping("/{reminderId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void removeReminder(@PathVariable Integer reminderId, Authentication signedInUser) {
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        databaseAccess.update("""
                DELETE FROM medication_reminder
                WHERE id = ? AND customer_id = ?
                """, reminderId, customerId);
    }

    // Describes a saved reminder and the times selected for it.
    public record ReminderSummary(Integer id, String medicineName, String reminderType,
            List<LocalTime> reminderTimes, LocalDate reminderStartDate,
            LocalDate reminderEndDate, Boolean active) { }

    // Describes the reminder details sent by the customer dashboard form.
    public record AddReminderRequest(String medicineName, String reminderType, List<String> reminderTimes,
            LocalDate reminderStartDate, LocalDate reminderEndDate) { }
}
