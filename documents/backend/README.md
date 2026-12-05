# Backend file-by-file guides

Each PDF in this folder contains the relevant backend file's non-blank source lines in order and a beginner-friendly explanation beside each line. Original line numbers are preserved; blank or whitespace-only lines are omitted. Explanations break down relevant keywords and syntax, then connect them to MediFind behavior. The PDF name starts with the source file name. For example, `LoginController.java.pdf` explains `backend/src/main/java/com/medifind/auth/LoginController.java`.

These PDFs are built with [`../guidegen.py`](../guidegen.py). The editable explanations are stored in [`guide-data/`](guide-data/), with one JSON file per backend source file. [CatalogController.java.pdf](CatalogController.java.pdf) is the team's approved example for organization and line-by-line explanations. A line explanation should say what the code does, define the important words and symbols, explain its MediFind purpose and nearby connections, and describe likely effects of changing it when that can be determined from the code. Include a section recap, questions, and a small practice exercise. Never invent behavior or potential problems. Never put real `.env` values in a guide; `.env.pdf` is built from a redacted placeholder.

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
13. [V6__support_multiple_reminder_times.sql.pdf](V6__support_multiple_reminder_times.sql.pdf) - adds a linked table so one reminder can store several times each day and moves existing saved times into it.
14. [V7__add_customer_notifications.sql.pdf](V7__add_customer_notifications.sql.pdf) - creates the table for private in-app notifications and prevents duplicate reminder alerts on the same day.
15. [CustomerReminderNotificationScheduler.java.pdf](CustomerReminderNotificationScheduler.java.pdf) - checks due reminders once per minute using Ghana time and saves each in-app alert once.
16. [CustomerNotificationController.java.pdf](CustomerNotificationController.java.pdf) - lists notifications and lets the signed-in customer mark them as read.
17. [CustomerReminderController.java.pdf](CustomerReminderController.java.pdf) - reads and saves reminders with multiple daily times and start/end dates.
18. [CustomerAccountLookup.java.pdf](CustomerAccountLookup.java.pdf) - finds the signed-in customer's database id.
19. [CustomerCartController.java.pdf](CustomerCartController.java.pdf) - reads and updates the customer's saved cart and checks stock.
20. [CustomerHistoryController.java.pdf](CustomerHistoryController.java.pdf) - reads the signed-in customer's order and prescription statuses.
21. Review the environment and npm metadata PDFs as needed.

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
- [`CustomerReminderNotificationScheduler.java.pdf`](CustomerReminderNotificationScheduler.java.pdf)
- [`CustomerNotificationController.java.pdf`](CustomerNotificationController.java.pdf)
- [`SecurityConfig.java.pdf`](SecurityConfig.java.pdf)
- [`WebConfig.java.pdf`](WebConfig.java.pdf)
- [`HealthController.java.pdf`](HealthController.java.pdf)
- [`application.properties.pdf`](application.properties.pdf)
- [`V1__create_initial_schema.sql.pdf`](V1__create_initial_schema.sql.pdf)
- [`V2__prepare_customer_accounts.sql.pdf`](V2__prepare_customer_accounts.sql.pdf)
- [`V3__add_staff_and_platform_roles.sql.pdf`](V3__add_staff_and_platform_roles.sql.pdf)
- [`V4__add_test_medicines_and_pharmacies.sql.pdf`](V4__add_test_medicines_and_pharmacies.sql.pdf)
- [`V5__prepare_customer_dashboard.sql.pdf`](V5__prepare_customer_dashboard.sql.pdf)
- [`V6__support_multiple_reminder_times.sql.pdf`](V6__support_multiple_reminder_times.sql.pdf)
- [`V7__add_customer_notifications.sql.pdf`](V7__add_customer_notifications.sql.pdf)

Never share or commit a real `.env` file. Use `.env.example` to understand the names and format of settings without sharing passwords.
