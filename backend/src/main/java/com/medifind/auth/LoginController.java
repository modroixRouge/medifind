package com.medifind.auth;

import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@RestController
@RequestMapping("/api/auth")
public class LoginController {

    private final AuthenticationManager authenticationManager;
    private final SecurityContextRepository contextRepository;
    private final JdbcTemplate jdbcTemplate;

    public LoginController(AuthenticationManager authenticationManager,
            SecurityContextRepository contextRepository, JdbcTemplate jdbcTemplate) {
        this.authenticationManager = authenticationManager;
        this.contextRepository = contextRepository;
        this.jdbcTemplate = jdbcTemplate;
    }

    @GetMapping("/csrf")
    public CsrfToken csrfToken(CsrfToken token) {
        return token;
    }

    @PostMapping("/login")
    public RegisterController.AccountSummary login(@RequestBody LoginRequest request,
            HttpServletRequest servletRequest, HttpServletResponse response) {
        if (request.email() == null || request.password() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter your email and password.");
        }
        try {
            Authentication authentication = authenticationManager.authenticate(
                    UsernamePasswordAuthenticationToken.unauthenticated(request.email(), request.password()));
            if (servletRequest.getSession(false) != null) {
                servletRequest.changeSessionId();
            }
            SecurityContext context = SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);
            contextRepository.saveContext(context, servletRequest, response);
            return findAccount(authentication.getName());
        } catch (BadCredentialsException error) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Email or password is incorrect.");
        }
    }

    @GetMapping("/me")
    public RegisterController.AccountSummary currentAccount(Authentication authentication) {
        return findAccount(authentication.getName());
    }

    private RegisterController.AccountSummary findAccount(String email) {
        return jdbcTemplate.queryForObject("""
                SELECT users.id, users.full_name, users.email,
                       extensions.ST_Y(customer_address.location::extensions.geometry) AS latitude,
                       extensions.ST_X(customer_address.location::extensions.geometry) AS longitude
                FROM users
                JOIN customer ON customer.user_id = users.id
                LEFT JOIN customer_address
                    ON customer_address.customer_id = customer.id
                    AND customer_address.is_default = TRUE
                WHERE LOWER(users.email) = LOWER(?)
                """, (result, row) -> new RegisterController.AccountSummary(
                result.getInt("id"), result.getString("full_name"), result.getString("email"),
                (Double) result.getObject("latitude"), (Double) result.getObject("longitude")), email);
    }

    public record LoginRequest(String email, String password) { }
}
