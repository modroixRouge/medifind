package com.medifind.config;

import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRepository;

@Configuration
public class SecurityConfig {

    // Creates the password tool Spring uses to safely store and check passwords.
    @Bean
    PasswordEncoder createPasswordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    // Gives Spring a way to verify login details using the database user lookup.
    @Bean
    AuthenticationManager createLoginVerifier(
            UserDetailsService accountDetailsService,
            PasswordEncoder passwordHandlingTool
    ) {
        DaoAuthenticationProvider loginProvider = new DaoAuthenticationProvider(accountDetailsService);
        loginProvider.setPasswordEncoder(passwordHandlingTool);
        return loginProvider::authenticate;
    }

    // Spring Security calls this to load the saved password and roles for an email address.
    @Bean
    UserDetailsService createAccountDetailsService(JdbcTemplate databaseAccess) {
        return email -> {
            List<AccountLogin> accounts = databaseAccess.query(
                    "SELECT email, password_hash, is_active FROM users WHERE LOWER(email) = LOWER(?)",
                    (result, row) -> new AccountLogin(result.getString("email"),
                            result.getString("password_hash"), result.getBoolean("is_active")),
                    email);

            if (accounts.isEmpty()) {
                throw new UsernameNotFoundException("Account was not found.");
            }

            AccountLogin account = accounts.getFirst();
            
            List<String> roles = databaseAccess.queryForList("""
                    SELECT roles.role_name
                    FROM roles
                    JOIN user_role ON user_role.role_id = roles.id
                    JOIN users ON users.id = user_role.user_id
                    WHERE LOWER(users.email) = LOWER(?)
                    """, String.class, account.email()).stream()
                    .map(role -> "ROLE_" + role.toUpperCase())
                    .toList();

            return User.withUsername(account.email())
                    .password(account.passwordHash())
                    .disabled(!account.isActive())
                    .authorities(roles.toArray(String[]::new))
                    .build();
        };
    }

    // Holds the sign-in fields read from the users table.
    private record AccountLogin(String email, String passwordHash, boolean isActive) { }

    // Saves the signed-in customer's security details in the browser session.
    @Bean
    SecurityContextRepository createSignedInSessionStorage() {
        return new HttpSessionSecurityContextRepository();
    }

    // Stores the request token that helps protect account-changing requests.
    @Bean
    CsrfTokenRepository createCsrfProtectionTokenStorage() {
        HttpSessionCsrfTokenRepository repository = new HttpSessionCsrfTokenRepository();
        repository.setHeaderName("X-CSRF-TOKEN");
        return repository;
    }

    // Sets public API routes, protects the others, and configures sign-out behavior.
    @Bean
    SecurityFilterChain configureApiSecurityRules(HttpSecurity http,
            SecurityContextRepository contextRepository, CsrfTokenRepository csrfRepository) throws Exception {
        http
                .cors(Customizer.withDefaults())
                .csrf(csrf -> csrf.csrfTokenRepository(csrfRepository))
                .securityContext(context -> context.securityContextRepository(contextRepository))
                .sessionManagement(session -> session.sessionCreationPolicy(
                        org.springframework.security.config.http.SessionCreationPolicy.IF_REQUIRED))
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/api/health", "/api/catalog/**", "/api/auth/csrf",
                                "/api/auth/register", "/api/auth/login").permitAll()
                        .anyRequest().authenticated())
                .exceptionHandling(errors -> errors.authenticationEntryPoint(
                        new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)))
                .formLogin(login -> login.disable())
                .httpBasic(basic -> basic.disable())
                .logout(logout -> logout.logoutUrl("/api/auth/logout")
                        .invalidateHttpSession(true)
                        .clearAuthentication(true)
                        .deleteCookies("JSESSIONID")
                        .logoutSuccessHandler((request, response, authentication) ->
                                response.setStatus(HttpStatus.NO_CONTENT.value())));
        return http.build();
    }
}
