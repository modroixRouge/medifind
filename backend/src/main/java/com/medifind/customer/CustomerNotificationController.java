package com.medifind.customer;

import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customer/notifications")
public class CustomerNotificationController {

    private final JdbcTemplate databaseAccess;
    private final CustomerAccountLookup customerIdFinder;

    // Receives database access and the helper that identifies the signed-in customer.
    public CustomerNotificationController(JdbcTemplate databaseAccess,
            CustomerAccountLookup customerIdFinder) {
        this.databaseAccess = databaseAccess;
        this.customerIdFinder = customerIdFinder;
    }

    // Returns recent notifications and the total number the customer has not read.
    @GetMapping
    public NotificationInbox getNotifications(Authentication signedInUser) {
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        List<NotificationSummary> notifications = databaseAccess.query("""
                SELECT id, title, message, scheduled_for, created_at, read_at
                FROM customer_notification
                WHERE customer_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT 100
                """, (row, rowNumber) -> new NotificationSummary(
                row.getInt("id"),
                row.getString("title"),
                row.getString("message"),
                row.getObject("scheduled_for", LocalDateTime.class),
                row.getObject("created_at", OffsetDateTime.class),
                row.getObject("read_at", OffsetDateTime.class)), customerId);

        Long unreadCount = databaseAccess.queryForObject("""
                SELECT COUNT(*)
                FROM customer_notification
                WHERE customer_id = ? AND read_at IS NULL
                """, Long.class, customerId);

        return new NotificationInbox(notifications, unreadCount);
    }

    // Marks one notification as read only when it belongs to the signed-in customer.
    @PatchMapping("/{notificationId}/read")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void markNotificationAsRead(@PathVariable Integer notificationId,
            Authentication signedInUser) {
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        databaseAccess.update("""
                UPDATE customer_notification
                SET read_at = CURRENT_TIMESTAMP
                WHERE id = ? AND customer_id = ? AND read_at IS NULL
                """, notificationId, customerId);
    }

    // Marks all unread notifications as read for this customer only.
    @PatchMapping("/read-all")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void markAllNotificationsAsRead(Authentication signedInUser) {
        Integer customerId = customerIdFinder.findCustomerId(signedInUser);
        databaseAccess.update("""
                UPDATE customer_notification
                SET read_at = CURRENT_TIMESTAMP
                WHERE customer_id = ? AND read_at IS NULL
                """, customerId);
    }

    // Holds notification details returned to the dashboard.
    public record NotificationSummary(Integer id, String title, String message,
            LocalDateTime scheduledFor, OffsetDateTime createdAt, OffsetDateTime readAt) { }

    // Holds the visible notifications and the unread count shown in navigation.
    public record NotificationInbox(List<NotificationSummary> notifications, Long unreadCount) { }
}
