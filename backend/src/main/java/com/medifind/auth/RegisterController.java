package com.medifind.auth;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/auth")
public class RegisterController {

    private final JdbcTemplate databaseAccess;
    private final PasswordEncoder passwordHasher;

    // Receives the database helper and password tool needed to create accounts.
    public RegisterController(JdbcTemplate databaseAccess, PasswordEncoder passwordHasher) {
        this.databaseAccess = databaseAccess;
        this.passwordHasher = passwordHasher;
    }

    // Checks the registration form, saves a customer account, and returns its summary.
    @PostMapping("/register")
    @Transactional
    public AccountSummary register(@RequestBody RegisterRequest request) {
        if (request.fullName() == null || request.fullName().isBlank() || request.fullName().length() > 150
                || request.email() == null || request.email().isBlank() || request.email().length() > 255
                || request.phone() == null || request.phone().isBlank() || request.phone().length() > 30
                || request.password() == null || request.password().length() < 12
                || request.password().getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Enter your name, email, phone number, and a password between 12 and 72 bytes.");
        }

        if (!hasText(request.addressLine())
                || request.latitude() == null || request.longitude() == null
                || request.latitude() < -90 || request.latitude() > 90
                || request.longitude() < -180 || request.longitude() > 180
                || (request.digitalAddress() != null && request.digitalAddress().length() > 50)
                ) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Choose your location, enter your delivery address, and check that any GhanaPost GPS address is no longer than 50 characters.");
        }
        try {
            String fullName = request.fullName().trim();
            String email = request.email().trim().toLowerCase(Locale.ROOT);
            String phone = request.phone().trim();

            Integer existingAccounts = databaseAccess.queryForObject(
                    "SELECT COUNT(*) FROM users WHERE LOWER(email) = LOWER(?) OR phone = ?",
                    Integer.class, email, phone);
            if (existingAccounts != null && existingAccounts > 0) {
                throw new ResponseStatusException(HttpStatus.CONFLICT,
                        "That email or phone number is already registered.");
            }

            Integer userId = databaseAccess.queryForObject("""
                    INSERT INTO users (email, phone, password_hash, full_name)
                    VALUES (?, ?, ?, ?)
                    RETURNING id
                    """, Integer.class, email, phone, passwordHasher.encode(request.password()), fullName);

            databaseAccess.update("INSERT INTO customer (user_id) VALUES (?)", userId);
            databaseAccess.update("""
                    INSERT INTO user_role (user_id, role_id)
                    SELECT ?, id FROM roles WHERE role_name = 'customer'
                    """, userId);

            saveDefaultAddress(userId, request);

            return new AccountSummary(userId, fullName, email, request.latitude(), request.longitude());
        } catch (DataIntegrityViolationException error) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "That email or phone number is already registered.");
        }
    }

    // Saves the required address and map point as the customer's default Home location.
    private void saveDefaultAddress(Integer userId, RegisterRequest request) {
        Integer customerId = databaseAccess.queryForObject(
                "SELECT id FROM customer WHERE user_id = ?", Integer.class, userId);
        String digitalAddress = null;
        if (request.digitalAddress() != null) {
            digitalAddress = request.digitalAddress().trim();
        }

        // PostGIS expects longitude first, then latitude.
        databaseAccess.update("""
                INSERT INTO customer_address
                    (customer_id, label, address_line, digital_address, location, is_default)
                VALUES (?, 'Home', ?, ?,
                    extensions.ST_SetSRID(
                        extensions.ST_MakePoint(?, ?), 4326
                    )::extensions.geography,
                    TRUE)
                """, customerId, request.addressLine().trim(), digitalAddress,
                request.longitude(), request.latitude());
    }

    // Reports whether a value contains at least one non-space character.
    private boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    // Describes the account information returned to the frontend after registration.
    public record AccountSummary(Integer id, String fullName, String email, Double latitude, Double longitude) { }
    // Describes the fields the frontend sends when someone creates an account.
    public record RegisterRequest(String fullName, String email, String phone, String password,
            String addressLine, String digitalAddress, Double latitude, Double longitude) { }
}
