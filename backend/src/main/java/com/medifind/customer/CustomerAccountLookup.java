package com.medifind.customer;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

// Shares the small account lookup used by the customer's dashboard controllers.
@Component
public class CustomerAccountLookup {

    private final JdbcTemplate databaseAccess;

    // Receives the database helper used to look up the customer account.
    public CustomerAccountLookup(JdbcTemplate databaseAccess) {
        this.databaseAccess = databaseAccess;
    }

    // Finds the customer row using the email from the signed-in Spring session.
    public Integer findCustomerId(Authentication signedInUser) {
        List<Integer> customerIds = databaseAccess.query("""
                SELECT customer.id
                FROM customer
                JOIN users ON users.id = customer.user_id
                WHERE LOWER(users.email) = LOWER(?)
                """, (row, rowNumber) -> row.getInt("id"), signedInUser.getName());

        if (customerIds.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN,
                    "This dashboard is available to customer accounts.");
        }
        return customerIds.getFirst();
    }
}
