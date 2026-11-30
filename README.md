# MediFind

MediFind is a Ghana-focused medicine discovery and delivery platform. The group is building it as a React Progressive Web App (PWA) with a Java / Spring Boot backend and PostgreSQL on Supabase.

## Repository layout

- `frontend/` - React PWA built with Vite.
- `backend/` - Java / Spring Boot REST API built with Maven.
- `database/schema.sql` - readable reference copy of the database schema.
- `backend/src/main/resources/db/migration/` - Flyway migrations run automatically by the backend.

## Beginner guide reading order

Read the numbered guides in order. They start with installing and running the project, then explain its database and how the Java backend connects to it, before covering the pages people use and the files that make up the repository.

1. [System setup guide](documents/01_MediFind_System_Setup_Beginners_Guide.pdf) - install the tools, configure Supabase, and run the apps.
2. [Database schema guide](documents/02_MediFind_Database_Schema_Guide.pdf) - understand the database tables and their relationships.
3. [Java and PostgreSQL connection guide](documents/03_MediFind_Java_PostgreSQL_Connection_Beginners_Guide.pdf) - follow the connection from Spring Boot settings to PostgreSQL queries and results.
4. [Homepage guide](documents/04_MediFind_Homepage_Beginners_Guide.pdf) - understand public medicine/pharmacy discovery and its backend requests.
5. [Sign-in and registration guide](documents/05_MediFind_SignIn_Registration_Beginners_Guide.pdf) - understand account creation, login, and their backend flow.
6. [Project file guide](documents/06_MediFind_Project_File_Guide.pdf) - understand what the repository's source, settings, database, and documentation files do.
7. [Backend workflow guide](documents/07_MediFind_Backend_Workflow_Beginners_Guide.pdf) - follow the current Spring Boot backend from startup through security, customer dashboard routes, and PostgreSQL.
8. [Customer dashboard guide](documents/08_MediFind_Customer_Dashboard_Beginners_Guide.pdf) - understand the signed-in customer workspace and which features are connected or still previews.
9. [Multiple daily reminders guide](documents/09_MediFind_Multiple_Daily_Reminders_Beginners_Guide.pdf) - follow how one reminder stores several times and how the React page, Java API, and PostgreSQL tables work together.
10. [In-app reminder notifications guide](documents/10_MediFind_InApp_Reminder_Notifications_Beginners_Guide.pdf) - understand how Spring Boot creates due alerts and how customers read them in the dashboard.

For an explanation of every backend source/configuration line, see the [backend file-by-file PDF guides](documents/backend/README.md).

The unnumbered [Platform Architecture Summary](documents/MediFind%20Platform%20Architecture%20Summary.pdf) contains the group's original idea. The [Project Overview](documents/MediFind_Project_Overview.pdf) is a companion reference. Consult both when checking product requirements; the numbered guides explain implementation.

## What is implemented so far

- The PWA includes a responsive public landing page in `frontend/src/pages/` and can cache its built app shell for offline opening.
- Visitors can switch between light and dark themes. MediFind remembers their choice and otherwise follows their device setting.
- The signed-in customer dashboard uses a fixed bottom navigation bar on mobile screens and a side navigation rail on larger screens.
- Guests can search active medicines with available stock and verified pharmacies. They can also choose to share their location to see nearby results within 5 km. If either nearby list is empty, that search expands to 25 km. Nearby lookups use PostGIS. Results come from the Spring Boot API and PostgreSQL database; no sample results are shown.
- Guests can search without an account. Registration and sign-in are connected to the backend. The customer dashboard provides signed-in medicine/pharmacy search and nearby discovery using the catalogue API.
- The signed-in dashboard saves each customer's cart and reminder entries in PostgreSQL. A reminder can contain several daily times, a required start date, and an optional end date. Flyway migration V6 moves existing reminder times into the new linked time table. Cart routes check current unexpired stock and do not return medicine prices. Order and prescription status routes read only records belonging to the signed-in customer.
- A Spring scheduler checks due reminders once per minute in Ghana time and saves each daily alert once in PostgreSQL. The dashboard has a Notifications section, unread count, read actions, and refreshes the inbox while open. Email, SMS, and browser push are not connected.
- Prescription selection still does not upload a file. Checkout price display, Paystack payment, order creation, live rider tracking, delivery OTP, and email/SMS/browser-push reminder delivery are not connected yet.
- Pharmacy ratings, opening-hours details, and prescription validation are not included in the current catalogue API responses yet.
- The Spring Boot API has `/api/health` to check that the API is running and `/api/health/database` to check its PostgreSQL connection.
- The PWA has a button that checks whether the local backend is reachable.

Payment processing, email sending, and order workflows have not been implemented yet. The backend database connection is configured through a private `.env` file or the `SUPABASE_DB_URL` environment variable.

## Start the frontend

Install Node.js and npm, then open a terminal in the `frontend` folder and run:

```powershell
npm.cmd install
npm.cmd run dev
```

Open the local address printed by Vite (normally `http://localhost:5173`). The `.cmd` form also works when PowerShell blocks the `npm.ps1` script.

To build the PWA files for production:

```powershell
npm.cmd run build
```

## Start the backend

Install Java 25 or newer and Maven 3.9 or newer. Open a terminal in the `backend` folder and run:

```powershell
mvn spring-boot:run
```

The API starts at `http://localhost:8080`. On startup, Flyway applies any database migrations that have not run yet. Check `http://localhost:8080/api/health` to see whether the API is running, and `http://localhost:8080/api/health/database` to check its database connection.

### Connect the backend to Supabase and create the schema

1. In the Supabase dashboard, open your project and select **Connect**. Copy the **Session pooler** connection string in the **JDBC** format. The session pooler is suitable for IPv4-only networks.
2. In the `backend` folder, copy the example environment file to make your private file:

```powershell
Copy-Item .env.example .env
```

3. Open `backend/.env` and replace the example `SUPABASE_DB_URL` value with the JDBC connection string from Supabase, including your database password and `sslmode=require`. If your password has reserved characters such as `&`, `#`, `?`, or spaces, URL-encode those characters. Keep the real `.env` file private; Git ignores it.

4. Start the backend from the `backend` folder:

```powershell
mvn spring-boot:run
```

5. Open `http://localhost:8080/api/health/database`. On first startup, Flyway records baseline version `0` for existing Supabase objects, then runs `backend/src/main/resources/db/migration/V1__create_initial_schema.sql` to create MediFind's tables. Version 0 is below V1, so it does not skip the initial migration. Flyway records completed migrations in `flyway_schema_history` and does not run them again on later starts.

Spring Boot loads the private `.env` file at startup. The committed `.env.example` is only a template and contains no real credentials. The old `database/schema.sql` is kept as a reference copy; the migration file is the one Flyway executes.

### Add a future database change

Create a new SQL file in `backend/src/main/resources/db/migration/` with the next number, for example `V2__add_pharmacy_description.sql`. Put only the new SQL change in that file. When the backend next starts, Flyway applies V2 once. Never edit a migration that has already run; add a new numbered migration instead.

## Beginner-friendly development notes

- Keep frontend screens and backend business rules in their own folders.
- Add a feature in small steps and keep names clear.
- Ask the group before changing an idea or requirement from the original project materials.
- Do not put passwords, Paystack keys, or the email app password in frontend files or commit them to the repository.
