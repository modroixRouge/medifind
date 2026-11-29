# Backend file-by-file guides

Each PDF in this folder contains the relevant backend file's lines and a beginner-friendly explanation beside each line. The PDF name starts with the source file name. For example, `LoginController.java.pdf` explains `backend/src/main/java/com/medifind/auth/LoginController.java`.

## Suggested reading order

Start with the application settings and startup files, then read the database and request-handling files:

1. [pom.xml.pdf](pom.xml.pdf) - Maven project, Java version, and backend libraries.
2. [application.properties.pdf](application.properties.pdf) - Spring Boot settings and database URL lookup.
3. [MediFindApplication.java.pdf](MediFindApplication.java.pdf) - how the server starts.
4. [V1__create_initial_schema.sql.pdf](V1__create_initial_schema.sql.pdf) - the first database migration and tables.
5. [V2__prepare_customer_accounts.sql.pdf](V2__prepare_customer_accounts.sql.pdf) - the next database migration.
6. [V3__add_staff_and_platform_roles.sql.pdf](V3__add_staff_and_platform_roles.sql.pdf) - adds roles and links pharmacy staff to one or more roles.
7. [V4__add_test_medicines_and_pharmacies.sql.pdf](V4__add_test_medicines_and_pharmacies.sql.pdf) - adds test catalogue items, pharmacies, stored test prices, and stock. Prices are not shown in public search.
8. [SecurityConfig.java.pdf](SecurityConfig.java.pdf) and [WebConfig.java.pdf](WebConfig.java.pdf) - access, login sessions, CSRF, and browser access rules.
9. [HealthController.java.pdf](HealthController.java.pdf) - checking the API and database connection.
10. [CatalogController.java.pdf](CatalogController.java.pdf) - medicine, pharmacy, and nearby searches.
11. [RegisterController.java.pdf](RegisterController.java.pdf) and [LoginController.java.pdf](LoginController.java.pdf) - customer account creation and sign-in.
12. [V5__prepare_customer_dashboard.sql.pdf](V5__prepare_customer_dashboard.sql.pdf) - makes sure each customer has only one active cart per pharmacy.
13. [CustomerAccountLookup.java.pdf](CustomerAccountLookup.java.pdf) - finds the signed-in customer's database id.
14. [CustomerCartController.java.pdf](CustomerCartController.java.pdf) - reads and updates the customer's saved cart and checks stock.
15. [CustomerReminderController.java.pdf](CustomerReminderController.java.pdf) - reads, saves, and removes dose/refill reminders with start and optional end dates.
16. [CustomerHistoryController.java.pdf](CustomerHistoryController.java.pdf) - reads the signed-in customer's order and prescription statuses.
17. Review the environment and npm metadata PDFs as needed.

## All files covered

- [`.env.pdf`](.env.pdf) - safe explanation of private settings. The real `.env` values are not copied into the PDF.
- [`.env.example.pdf`](.env.example.pdf) - safe example setting names and placeholders.
- [`package.json.pdf`](package.json.pdf) and [`package-lock.json.pdf`](package-lock.json.pdf) - npm metadata present in the backend folder. The Java backend build is defined in `pom.xml` and uses Maven.
- [`pom.xml.pdf`](pom.xml.pdf)
- [`MediFindApplication.java.pdf`](MediFindApplication.java.pdf)
- [`LoginController.java.pdf`](LoginController.java.pdf)
- [`RegisterController.java.pdf`](RegisterController.java.pdf)
- [`CatalogController.java.pdf`](CatalogController.java.pdf)
- [`CustomerAccountLookup.java.pdf`](CustomerAccountLookup.java.pdf)
- [`CustomerCartController.java.pdf`](CustomerCartController.java.pdf)
- [`CustomerHistoryController.java.pdf`](CustomerHistoryController.java.pdf)
- [`CustomerReminderController.java.pdf`](CustomerReminderController.java.pdf)
- [`SecurityConfig.java.pdf`](SecurityConfig.java.pdf)
- [`WebConfig.java.pdf`](WebConfig.java.pdf)
- [`HealthController.java.pdf`](HealthController.java.pdf)
- [`application.properties.pdf`](application.properties.pdf)
- [`V1__create_initial_schema.sql.pdf`](V1__create_initial_schema.sql.pdf)
- [`V2__prepare_customer_accounts.sql.pdf`](V2__prepare_customer_accounts.sql.pdf)
- [`V3__add_staff_and_platform_roles.sql.pdf`](V3__add_staff_and_platform_roles.sql.pdf)
- [`V4__add_test_medicines_and_pharmacies.sql.pdf`](V4__add_test_medicines_and_pharmacies.sql.pdf)
- [`V5__prepare_customer_dashboard.sql.pdf`](V5__prepare_customer_dashboard.sql.pdf)

Never share or commit a real `.env` file. Use `.env.example` to understand the names and format of settings without sharing passwords.
