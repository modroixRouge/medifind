package com.medifind.health;

import java.util.Map;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HealthController {

    private final JdbcTemplate databaseAccess;

    // Receives database access from Spring so this controller can check PostgreSQL.
    public HealthController(JdbcTemplate databaseAccess) {
        this.databaseAccess = databaseAccess;
    }

    // Confirms that the Spring Boot API is running. It does not check the database.
    @GetMapping("/api/health")
    public Map<String, String> getHealth() {
        return Map.of(
                "status", "ok",
                "application", "MediFind API");
    }

    // Runs a tiny query so the team can confirm the API can reach PostgreSQL.
    @GetMapping("/api/health/database")
    public Map<String, String> getDatabaseHealth() {
        databaseAccess.queryForObject("SELECT 1", Integer.class);

        return Map.of(
                "status", "connected",
                "database", "Supabase PostgreSQL");
    }
}
