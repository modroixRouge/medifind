package com.medifind;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class MediFindApplication {

    // Starts the Spring Boot application and its built-in web server.
    public static void main(String[] args) {
        SpringApplication.run(MediFindApplication.class, args);
    }
}
