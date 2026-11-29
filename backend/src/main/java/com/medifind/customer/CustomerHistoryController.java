package com.medifind.customer;

import java.time.LocalDateTime;
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customer")
public class CustomerHistoryController {

    private final JdbcTemplate databaseAccess;
    private final CustomerAccountLookup customerAccountLookup;

    // Receives database access and the helper that identifies the signed-in customer.
    public CustomerHistoryController(JdbcTemplate databaseAccess,
            CustomerAccountLookup customerAccountLookup) {
        this.databaseAccess = databaseAccess;
        this.customerAccountLookup = customerAccountLookup;
    }

    // Returns recent order and delivery statuses owned by the signed-in customer.
    @GetMapping("/orders")
    public List<OrderSummary> getOrders(Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        return databaseAccess.query("""
                SELECT orders.id, pharmacy.name AS pharmacy_name, orders.order_status,
                       deliveries.delivery_status, orders.created_at
                FROM orders
                JOIN pharmacy ON pharmacy.id = orders.pharmacy_id
                LEFT JOIN deliveries ON deliveries.order_id = orders.id
                WHERE orders.customer_id = ?
                ORDER BY orders.created_at DESC
                LIMIT 50
                """, (row, rowNumber) -> new OrderSummary(
                row.getInt("id"),
                row.getString("pharmacy_name"),
                row.getString("order_status"),
                row.getString("delivery_status"),
                row.getTimestamp("created_at").toLocalDateTime()), customerId);
    }

    // Returns prescription review status without exposing private file-storage keys.
    @GetMapping("/prescriptions")
    public List<PrescriptionSummary> getPrescriptions(Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        return databaseAccess.query("""
                SELECT id, doctor_name, prescription_status, uploaded_at
                FROM prescription
                WHERE customer_id = ?
                ORDER BY uploaded_at DESC
                LIMIT 50
                """, (row, rowNumber) -> new PrescriptionSummary(
                row.getInt("id"),
                row.getString("doctor_name"),
                row.getString("prescription_status"),
                row.getTimestamp("uploaded_at").toLocalDateTime()), customerId);
    }

    // Describes one order without including payment details or rider location data.
    public record OrderSummary(Integer orderId, String pharmacyName, String orderStatus,
            String deliveryStatus, LocalDateTime createdAt) { }

    // Describes a prescription's review state without its private file reference.
    public record PrescriptionSummary(Integer prescriptionId, String doctorName,
            String status, LocalDateTime uploadedAt) { }
}
