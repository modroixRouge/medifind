from html import escape
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUTPUT = ROOT / "documents" / "backend"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

SUMMARIES = {
    "backend/.env": "Private local backend settings. The real file is deliberately not read or copied because it may contain the database password.",
    "backend/.env.example": "Safe example of the database URL setting the backend expects.",
    "backend/package.json": "npm metadata found in the backend folder. Spring Boot itself is built with Maven using pom.xml.",
    "backend/package-lock.json": "npm's exact-version record for the small backend npm package. This is generated metadata, not Java source code.",
    "backend/pom.xml": "Maven's project file: it selects Java and lists the libraries used by Spring Boot, PostgreSQL, and Flyway.",
    "backend/src/main/java/com/medifind/MediFindApplication.java": "The entry point that starts Spring Boot and enables scheduled work such as reminder notification checks.",
    "backend/src/main/java/com/medifind/customer/CustomerNotificationController.java": "Signed-in routes that list a customer's in-app notifications and mark one or all as read.",
    "backend/src/main/java/com/medifind/customer/CustomerReminderNotificationScheduler.java": "Runs every minute in Ghana time and saves each due reminder notification once per day.",
    "backend/src/main/java/com/medifind/auth/LoginController.java": "API routes for obtaining a CSRF token, signing in, and asking for the current customer account.",
    "backend/src/main/java/com/medifind/auth/RegisterController.java": "Registration API route, input checks, customer creation, and saving the required default address.",
    "backend/src/main/java/com/medifind/catalog/CatalogController.java": "Public medicine, pharmacy, and nearby-search routes. It runs SQL through JdbcTemplate and PostGIS.",
    "backend/src/main/java/com/medifind/customer/CustomerAccountLookup.java": "Shared helper that finds a customer's database id from the signed-in session email.",
    "backend/src/main/java/com/medifind/customer/CustomerCartController.java": "Signed-in cart routes that list, add, update, and remove items while checking available stock and hiding prices.",
    "backend/src/main/java/com/medifind/customer/CustomerHistoryController.java": "Signed-in routes that read a customer's order and prescription status without exposing private data.",
    "backend/src/main/java/com/medifind/customer/CustomerReminderController.java": "Signed-in routes that save, list, and remove dose/refill reminder details with a required start date and optional end date. Notifications are not scheduled yet.",
    "backend/src/main/java/com/medifind/config/SecurityConfig.java": "Spring Security rules for password checking, roles, sessions, CSRF, public routes, and sign-out.",
    "backend/src/main/java/com/medifind/config/WebConfig.java": "Browser cross-origin rules that allow the local React development server to call the Java API.",
    "backend/src/main/java/com/medifind/health/HealthController.java": "API status route and database connection check route.",
    "backend/src/main/resources/application.properties": "Spring Boot settings such as server port, private database URL name, and Flyway behavior.",
    "backend/src/main/resources/db/migration/V1__create_initial_schema.sql": "First Flyway migration: creates the database's initial tables, relationships, location support, and indexes.",
    "backend/src/main/resources/db/migration/V2__prepare_customer_accounts.sql": "Second Flyway migration: adds the customer role and prevents email duplicates that differ only by letter case.",
    "backend/src/main/resources/db/migration/V4__add_test_medicines_and_pharmacies.sql": "Adds fictional test categories and medicines, two test pharmacies in Takoradi, test prices, and pretend stock batches so the team can try catalogue searches.",
    "backend/src/main/resources/db/migration/V5__prepare_customer_dashboard.sql": "Adds a database rule for one active cart per customer and pharmacy while keeping closed carts as history.",
    "backend/src/main/resources/db/migration/V6__support_multiple_reminder_times.sql": "Adds a linked table for multiple daily reminder times, copies times from existing reminders, and keeps each reminder's type in its own column.",
    "backend/src/main/resources/db/migration/V7__add_customer_notifications.sql": "Creates private in-app customer notifications, links them to a scheduled reminder time, prevents duplicates, and adds indexes for listing and counting unread notifications.",
}


def explain_comment(text):
    return "This is a comment for people reading the file. It does not execute. It says: " + text


def explain_sql_line(text, state):
    line = text.strip()
    if not line:
        return "Blank line: separates parts of the SQL so they are easier to read."
    if line.startswith("--"):
        return explain_comment(line[2:].strip())
    if line.startswith("CREATE SCHEMA"):
        return "Create the PostgreSQL schema (a named container for database objects) if it does not exist already."
    if line.startswith("CREATE EXTENSION"):
        return "Enable the named PostgreSQL extension if it is not already enabled. Here the extension is PostGIS, which adds geographic data and distance functions."
    match = re.match(r"CREATE TABLE IF NOT EXISTS\s+(\w+)", line, re.I)
    if match:
        state["table"] = match.group(1)
        return f"Begin creating the `{match.group(1)}` table if it is not already present. This does not add missing columns to an existing table."
    match = re.match(r"CREATE (UNIQUE )?INDEX IF NOT EXISTS\s+(\w+)", line, re.I)
    if match:
        kind = "unique index" if match.group(1) else "index"
        return f"Begin creating the {kind} named `{match.group(2)}` if it is missing. An index helps PostgreSQL find rows faster; a unique index also rejects duplicate indexed values."
    if line.startswith("INSERT INTO"):
        return "Begin adding a row to the named table. The following lines say which columns and values to insert."
    if line.startswith("VALUES"):
        return "Start listing the values for the new database row, in the same order as the column names above."
    if line.startswith("ON CONFLICT"):
        return "Tell PostgreSQL what to do if this insert would duplicate a value protected by a unique rule. `DO NOTHING` leaves the existing row alone."
    if line.startswith("ON ") and "(" in line:
        return "Name the column or expression used by this index. PostgreSQL can use it to find matching rows efficiently."
    if line.startswith("SELECT"):
        return "Start a query that reads data. The listed expressions or columns are what the query will return."
    if line.startswith("FROM"):
        return "Name the table (or query result) the SELECT reads from."
    if line.startswith("JOIN") or line.startswith("LEFT JOIN") or line.startswith("CROSS JOIN"):
        return "Connect rows from another table or query result. The next `ON` line explains how matching rows are related."
    if line.startswith("ON "):
        return "Give the matching condition for the join or conflict rule above."
    if line.startswith("WHERE"):
        return "Begin conditions that limit which rows the query affects or returns."
    if line.startswith("AND ") or line.startswith("OR "):
        return "Add another condition to the WHERE clause. `AND` requires both conditions; `OR` accepts either condition."
    if line.startswith("GROUP BY"):
        return "Group rows with the same listed values. This is commonly used with totals such as SUM or COUNT."
    if line.startswith("ORDER BY"):
        return "Choose the order in which matching rows are returned."
    if line.startswith("LIMIT"):
        return "Set the maximum number of rows this query returns."
    if "PRIMARY KEY" in line:
        return "Mark this column or group as the table's primary key: the value that uniquely identifies each row."
    if "REFERENCES" in line:
        return "Create a foreign-key relationship to another table. PostgreSQL uses it to prevent references to a missing row."
    if "UNIQUE" in line:
        return "Require this value or combination of values to be unique, so duplicates are rejected."
    if "CHECK" in line:
        return "Add a rule that each saved value must satisfy the condition in parentheses."
    if line.startswith("CONSTRAINT"):
        if "CHECK" in line:
            state["inside_check"] = True
        return "Give a database rule a readable name. The rest of this line or the next lines define what the rule checks."
    if line.startswith("AND ") and state.get("inside_check"):
        return f"Add this second requirement (`{line[4:]}`) to the table CHECK rule. The row is accepted only when both this requirement and the earlier one are true."
    if line == ");" or line == ");":
        state["inside_check"] = False
        return "Close the CREATE TABLE or CREATE INDEX statement."
    if line.startswith("CREATE "):
        return "Start creating a database object. The following lines specify its name and settings."
    if line.startswith("WITH ") or line.endswith(" AS ("):
        return "Start a named temporary query result (a common table expression) that the main query can use."
    if line.startswith("RETURNING"):
        return "Ask PostgreSQL to return the listed value from the inserted row, such as its newly assigned id."
    if line.startswith(";"):
        return "The semicolon marks the end of this SQL statement."
    if line.startswith(")"):
        return "Close a parenthesized list or expression in this SQL statement."
    if line.startswith("("):
        return "Open a grouped list of columns, values, or conditions."
    if line == "TRUE" or line == "FALSE" or " DEFAULT " in f" {line} ":
        return "Set a default or boolean value used by this table definition."
    if line.startswith("extensions.") or "extensions.ST_" in line:
        return "Use a PostGIS geographic function or type in the `extensions` schema. This part creates or compares map locations."
    if re.match(r"[a-zA-Z_][\w]*\s+[A-Za-z][A-Za-z0-9_.]*(\s*\([^)]*\))?(\s|,|$)", line):
        name = line.split()[0].rstrip(",")
        purpose = {
            "id": "This is the row's unique id.",
            "user_id": "This links this row to the corresponding user account.",
            "customer_id": "This links this row to the customer record that owns it.",
            "pharmacy_id": "This links this row to the pharmacy it belongs to.",
            "medicine_id": "This links this row to the medicine it describes.",
            "inventory_id": "This links this row to the pharmacy inventory item it describes.",
            "order_id": "This links this row to the order it belongs to.",
            "rider_id": "This links this row to a rider account or rider record.",
            "email": "This stores the account email used to identify and contact a user.",
            "phone": "This stores a user's phone number.",
            "password_hash": "This stores the encoded password value, not the original password text.",
            "full_name": "This stores the person's display name.",
            "name": "This stores the human-readable name of this record, such as a pharmacy or medicine category.",
            "brand_name": "This stores the medicine's brand name shown in search results.",
            "generic_name": "This stores the medicine's generic/active-ingredient name.",
            "strength": "This stores the medicine strength, such as the amount of active ingredient per unit.",
            "description": "This stores optional explanatory text about the record.",
            "address": "This stores the pharmacy or destination's human-readable address.",
            "address_line": "This stores the customer's street, area, or delivery directions.",
            "digital_address": "This stores the optional GhanaPost GPS address.",
            "location": "This stores a PostGIS map point used for nearby-distance searches.",
            "latitude": "This stores the north/south coordinate of a location.",
            "longitude": "This stores the east/west coordinate of a location.",
            "price": "This stores the amount charged for this inventory item.",
            "quantity": "This stores how many units are in this stock batch or movement.",
            "available_quantity": "This stores or calculates how many units can currently be offered.",
            "prescription_required": "This records whether a pharmacist prescription is required for the medicine.",
            "is_active": "This records whether the account or catalogue entry is enabled.",
            "is_available": "This records whether the pharmacy currently offers this inventory item.",
            "is_default": "This records whether this is the customer's default saved address.",
            "is_open": "This records whether the pharmacy is currently marked open.",
            "status": "This records the current state of this workflow or record.",
            "verification_status": "This records whether the platform has reviewed and verified the pharmacy.",
            "created_at": "This records when the row was created.",
            "updated_at": "This records when the row was last changed.",
            "expiry_date": "This records the date after which the medicine batch must no longer be treated as available.",
            "delivery_fee": "This stores the charge for delivering the order.",
            "distance_bonus": "This stores the extra rider-pay amount calculated from delivery distance.",
            "base_delivery_fee": "This stores the starting portion of the rider's delivery pay.",
            "password_hash": "This stores a one-way protected password value.",
        }.get(name, f"This stores the `{name.replace('_', ' ')}` value used by the `{state.get('table', 'current')}` records.")
        details = line[len(name):].strip().rstrip(",")
        sql_type = details.split()[0] if details else ""
        type_meanings = {
            "SERIAL": "PostgreSQL automatically assigns the next whole-number id.",
            "INTEGER": "Stores a whole number.",
            "BIGINT": "Stores a large whole number.",
            "SMALLINT": "Stores a small whole number.",
            "VARCHAR": "Stores text up to the character limit in parentheses.",
            "TEXT": "Stores text without a fixed short character limit.",
            "BOOLEAN": "Stores true or false.",
            "DATE": "Stores a calendar date.",
            "TIME": "Stores a time of day.",
            "TIMESTAMP": "Stores a date and time.",
            "NUMERIC": "Stores an exact decimal number, suitable for prices and money amounts.",
            "DECIMAL": "Stores an exact decimal number, suitable for prices and money amounts.",
            "extensions.geography": "Stores a geographic point or shape that PostGIS can measure in real-world distances.",
            "JSONB": "Stores structured JSON data in PostgreSQL's binary JSON format.",
        }
        type_note = type_meanings.get(sql_type, f"The declared type is `{sql_type}`.")
        rules = []
        if "NOT NULL" in details:
            rules.append("`NOT NULL` means a row must provide a value")
        if "DEFAULT" in details:
            rules.append("`DEFAULT` provides a value when the insert leaves this column out")
        if "PRIMARY KEY" in details:
            rules.append("`PRIMARY KEY` makes this the unique row id")
        if "UNIQUE" in details:
            rules.append("`UNIQUE` rejects duplicate values")
        if "REFERENCES" in details:
            rules.append("`REFERENCES` links this value to an existing row in another table")
        if "CHECK" in details:
            rules.append("`CHECK` requires the value to satisfy its condition")
        rule_note = "; ".join(rules)
        if rule_note:
            rule_note = " Its rules say " + rule_note + "."
        return f"Declare `{name}` in the `{state.get('table', 'current')}` table. {purpose} {type_note}{rule_note}"
    if ">=" in line or "<=" in line or re.search(r"\s[<>]\s", line):
        return f"This is part of a database CHECK condition: `{line}`. PostgreSQL uses it to reject a row when the stated allowed range/rule is broken."
    if line in {")", "),", "END", "END;", "$$;", "$$"}:
        return "Close the grouped SQL expression or statement that began above."
    return "This line continues the SQL statement above. Read it together with the surrounding lines to see the complete database rule or query."


def explain_java_line(text, previous, path, blocks):
    line = text.strip()
    if not line:
        return "Blank line: separates declarations or logic to make the Java easier to read."
    if line.startswith("//"):
        return explain_comment(line[2:].strip())
    if line.startswith("package "):
        return "Declare the Java package, which groups this class with related project classes."
    if line.startswith("import "):
        name = line[len("import "):].rstrip(";")
        short = name.rsplit(".", 1)[-1]
        usage = {
            "JdbcTemplate": "This class uses it to send SQL to PostgreSQL and read or change rows.",
            "List": "This class uses it to hold lists of query results or roles.",
            "BigDecimal": "This class uses it for exact decimal medicine prices.",
            "Map": "This class uses it to return named status values as JSON.",
            "Locale": "This class uses it to lowercase emails consistently, regardless of the computer's language settings.",
            "StandardCharsets": "This class uses UTF-8 when checking a password's byte length.",
            "PasswordEncoder": "This class uses it to hash a password before it is stored.",
            "HttpStatus": "This class uses it to choose the HTTP result code for an error.",
            "ResponseStatusException": "This class uses it to stop a request with a chosen HTTP status and message.",
            "AuthenticationManager": "This class uses it to verify a submitted email and password.",
            "SecurityContextRepository": "This class uses it to save a successful login in the server session.",
            "Authentication": "This class uses it to access the identity Spring Security verified.",
            "CsrfToken": "This class returns a token that React must send with account-changing requests.",
            "HttpServletRequest": "This class uses it to inspect or rotate the browser's session id.",
            "HttpServletResponse": "This class passes it to Spring Security when it saves the login session.",
            "WebMvcConfigurer": "This class implements it to add cross-origin rules to Spring MVC.",
            "CorsRegistry": "This class uses it to set which website origins may call the API.",
            "HttpSecurity": "This class uses it to configure public and login-protected API routes.",
            "PasswordEncoderFactories": "This class uses it to create Spring Security's password hashing helper.",
            "SecurityFilterChain": "This class provides it to Spring to protect incoming API requests.",
            "UsernameNotFoundException": "This class throws it if the submitted email has no matching user row.",
            "GetMapping": "This controller uses it to connect a Java method to a GET route.",
            "PostMapping": "This controller uses it to connect a Java method to a POST route.",
            "PutMapping": "This controller uses it to connect a Java method to a route that updates a saved value.",
            "DeleteMapping": "This controller uses it to connect a Java method to a route that removes a saved value.",
            "PathVariable": "This controller uses it to read an id included in a URL path, such as a cart item's inventory id.",
            "ResponseStatus": "This controller uses it to choose the HTTP result code, such as a success response with no body after deleting a row.",
            "Component": "This annotation asks Spring to create and share the helper object with controller classes that need it.",
            "LocalDate": "This class represents a calendar date without a time of day.",
            "LocalDateTime": "This class represents a saved calendar date and clock time.",
            "LocalTime": "This class represents a clock time selected for a reminder.",
            "DateTimeParseException": "This error is raised when reminder time text does not match a valid clock-time format.",
            "RequestBody": "This controller uses it to convert submitted JSON into a Java request record.",
            "RequestParam": "This controller uses it to read values from the URL query string.",
        }.get(short, "This class uses it as part of its specific configuration or request handling.")
        return f"Import `{short}` from `{name.rsplit('.', 1)[0]}`. {usage}"
    row_match = re.search(r"(?:row|result)\.get(Int|Long|String|Boolean|BigDecimal|Double|Object)\(\"([^\"]+)\"\)", line)
    if row_match:
        getter, column = row_match.groups()
        meanings = {
            "medicine_id": "the matching medicine's id",
            "pharmacy_id": "the pharmacy offering the medicine",
            "brand_name": "the brand name shown to the customer",
            "generic_name": "the medicine's generic name",
            "strength": "the medicine strength",
            "prescription_required": "whether the medicine needs a prescription",
            "pharmacy_name": "the pharmacy name shown on the result card",
            "pharmacy_address": "where the customer can find that pharmacy",
            "available_quantity": "how many non-expired units are available",
            "inventory_id": "the pharmacy inventory row for the selected medicine",
            "quantity": "how many units the customer wants to keep in the cart",
            "reminder_start_date": "the date the saved reminder row starts",
            "reminder_end_date": "the optional end date for the saved reminder row",
            "dosage_schedule": "the reminder type and clock time saved by the customer",
            "medicine_name": "the medicine name attached to this reminder or prescription",
            "doctor_name": "the optional doctor name recorded on a prescription",
            "prescription_status": "the prescription's current review status",
            "uploaded_at": "the date and time the prescription row was saved",
            "order_status": "the order's current progress status",
            "delivery_status": "the delivery's current progress status, if one exists",
            "created_at": "the date and time the order was created",
            "distance_meters": "how far the pharmacy is from the chosen map point",
            "price": "the pharmacy's price for this medicine",
            "is_open": "whether the pharmacy is marked open",
            "id": "the account or customer id",
            "full_name": "the customer's display name",
            "email": "the customer's email address",
            "latitude": "the saved location's north/south coordinate",
            "longitude": "the saved location's east/west coordinate",
            "password_hash": "the stored encoded password",
            "is_active": "whether this account is enabled",
        }
        java_types = {"Int": "integer", "Long": "long whole number", "String": "text", "Boolean": "true/false value", "BigDecimal": "precise decimal", "Double": "decimal number", "Object": "object", "LocalDate": "calendar date", "LocalDateTime": "date and time", "LocalTime": "clock time"}
        meaning = meanings.get(column, f"the `{column}` column returned by this SQL query")
        return f"Read `{column}` from the current PostgreSQL row as a Java {java_types[getter]}. This argument supplies {meaning} to the response record being built."
    if line.startswith('"status", "ok"'):
        return "Set the JSON response field named `status` to `ok`, telling the caller that this API health check succeeded."
    if line.startswith('"application", "MediFind API"'):
        return "Set the JSON response field named `application` to `MediFind API`, identifying which service answered the health request."
    if line.startswith('"status", "connected"'):
        return "Set the database-health response field `status` to `connected` after the preceding `SELECT 1` query succeeds."
    if line.startswith('"database", "Supabase PostgreSQL"'):
        return "Label the connected data store in the response as Supabase PostgreSQL so the health page identifies what was checked."
    if line.startswith('"status", "'):
        return "Set the named JSON response field to the status text shown here; the frontend reads this value to show the operation's result."
    if line.startswith(".password("):
        return "Give Spring Security the stored encoded password so it can compare the submitted password with the saved hash. It never recovers the original password from the hash."
    if line.startswith(".disabled("):
        return "Tell Spring Security to disable the login account when its database `is_active` flag is false."
    if line.startswith(".authorities("):
        return "Attach this account's role names as Spring Security permissions so protected routes can check the user's access."
    if line.startswith(".build()"):
        return "Finish constructing Spring Security's user-details object from the email, password hash, active status, and role list set above."
    if line.startswith(".setHeaderName("):
        return "Configure Spring Security to read the CSRF protection value from the `X-CSRF-TOKEN` header, which matches the React request code."
    if line.startswith(".allowedOriginPatterns("):
        return "Allow the local React development website on localhost or 127.0.0.1, regardless of its port, to make API requests."
    if line.startswith(".allowedMethods("):
        return "Allow these request types from the frontend: read, create, update, partially update, delete, and browser preflight."
    if line.startswith(".allowedHeaders("):
        return "Allow the JSON content-type and CSRF-token headers that the frontend sends."
    if line.startswith(".allowCredentials("):
        return "Allow the browser to include the session cookie with requests, so the backend can recognize a signed-in customer."
    if line.startswith("registry.addMapping("):
        return "Apply the CORS rules being configured here to every URL beginning with `/api/`, which covers MediFind's API routes."
    if line.startswith(".allowedHeaders("):
        return "Allow the JSON content-type and CSRF-token headers that the React app sends."
    if line.startswith(".allowCredentials("):
        return "Allow the browser to include the session cookie when React calls the API."
    if line.startswith("provider.setPasswordEncoder("):
        return "Give the authentication provider the password encoder bean so it can compare the submitted password with the stored encoded password."
    if line.startswith("provider.set"):
        return "Configure the authentication provider with the named Spring Security setting shown in this method call."
    if line.startswith(".sessionCreationPolicy("):
        return "Configure Spring to create a login session only when an endpoint needs one; this is required for the project's session-cookie login."
    if line.startswith(".securityContext("):
        return "Tell Spring to use this project's session-backed repository when it saves or loads a signed-in user's identity."
    if line.startswith(".exceptionHandling("):
        return "Configure unauthenticated API requests to receive an HTTP error response instead of a browser login page."
    if line.startswith(".formLogin("):
        return "Turn off Spring Security's built-in HTML login form because MediFind has its own React login page and API route."
    if line.startswith(".httpBasic("):
        return "Turn off HTTP Basic authentication; MediFind uses a session cookie created by its login route instead."
    if line.startswith(".csrf("):
        return "Keep CSRF protection enabled and connect it to the token repository used by the React account forms."
    if line.startswith(".cors("):
        return "Enable the browser-origin rules configured in WebConfig so local React requests can reach the Java API."
    if line.startswith(".requestMatchers("):
        return "Mark health, catalogue, CSRF setup, registration, and login routes as public so guests can use them without an account."
    if line.startswith(".anyRequest().authenticated"):
        return "Require a valid signed-in session for every route not explicitly allowed above."
    if line.startswith(".logout("):
        return "Set `/api/auth/logout` as the sign-out route and configure the session cleanup actions that follow."
    if line.startswith(".invalidateHttpSession("):
        return "Delete the server-side login session when the customer signs out."
    if line.startswith(".clearAuthentication("):
        return "Remove the current signed-in identity from Spring Security's context during sign-out."
    if line.startswith(".deleteCookies("):
        return "Ask the browser to remove the `JSESSIONID` cookie that points to the signed-in session."
    if "logoutSuccessHandler" in line:
        return "Set a custom successful-logout response so the API returns 204 No Content rather than redirecting to a web page."
    if "response.setStatus(HttpStatus.NO_CONTENT.value())" in line:
        return "Return HTTP 204 No Content to tell React that logout succeeded and there is no JSON body to read."
    if line.startswith("@RestController"):
        return "Tell Spring this class handles web/API requests and returns response data, often as JSON."
    if line.startswith("@RequestMapping"):
        route = re.search(r'\("([^\"]+)"\)', line)
        path_text = route.group(1) if route else ""
        return f"Set `{path_text}` as the common starting part of this controller's URLs. The method annotations add the final route section."
    if line.startswith("@GetMapping"):
        route = re.search(r'\("([^\"]+)"\)', line)
        suffix = route.group(1) if route else ""
        return f"Connect the method below to the GET route ending in `{suffix}`. Combined with this controller's base route, this is the URL React visits to retrieve this information."
    if line.startswith("@PostMapping"):
        route = re.search(r'\("([^\"]+)"\)', line)
        suffix = route.group(1) if route else ""
        return f"Connect the method below to the POST route ending in `{suffix}`. This is the URL React uses to submit these details to the backend."
    if line.startswith("@PutMapping"):
        route = re.search(r'\("([^\"]+)"\)', line)
        suffix = route.group(1) if route else ""
        return f"Connect the method below to the PUT route ending in `{suffix}`. React uses this URL to save an updated value."
    if line.startswith("@DeleteMapping"):
        route = re.search(r'\("([^\"]+)"\)', line)
        suffix = route.group(1) if route else ""
        return f"Connect the method below to the DELETE route ending in `{suffix}`. React uses this URL to remove a saved row."
    if line.startswith("@PathVariable"):
        return "Read the id written in this part of the URL and pass it into the Java method. For example, `/items/12` supplies the number 12."
    if line.startswith("@ResponseStatus"):
        return "Choose the HTTP status returned by this method. `NO_CONTENT` means the action succeeded and has no JSON response body."
    if line.startswith("@RequestBody"):
        return "Tell Spring to read the request's JSON body and convert it into the Java value that follows."
    if line.startswith("@RequestParam"):
        setting = re.search(r"defaultValue\s*=\s*\"([^\"]+)\"", line)
        default = f" If the visitor omits it, use `{setting.group(1)}`." if setting else ""
        return f"Read this value from the URL query string and pass it into the Java method.{default}"
    if line.startswith("@Transactional"):
        return "Run this method's database changes as one transaction: if a step fails, the group of changes can be rolled back together."
    if line.startswith("@Component"):
        return "Ask Spring to create and share this helper so controllers can receive it through their constructors."
    if line.startswith("@Configuration"):
        return "Mark this class as a source of Spring application configuration."
    if line.startswith("@Bean"):
        return "Tell Spring to create and manage the object returned by the following method."
    if line.startswith("@Override"):
        return "Show that this method implements or replaces a method declared by a parent class or interface."
    if line.startswith("public class ") or line.startswith("public record ") or line.startswith("private record "):
        kind = "record" if " record " in f" {line} " else "class"
        name = re.search(r"(?:class|record)\s+(\w+)", line)
        label = name.group(1) if name else "this type"
        if kind == "record":
            return f"Declare the `{label}` record, a compact Java data holder. The names and types in parentheses are its fields."
        return f"Declare the `{label}` class, a named container for related Java data and behavior."
    if line.startswith("public interface "):
        return "Declare an interface: a list of behaviors a class promises to provide."
    if line.startswith("public static void main"):
        return "Declare Java's program starting method. The Java runtime calls this method when the application launches."
    if "SpringApplication.run" in line:
        return "Start the Spring Boot application and its web server, using this class as the application configuration root."
    if line.startswith("public ") and "(" in line and ("{" in line or line.endswith("{")):
        method = re.search(r"\b(\w+)\s*\(", line)
        method_name = method.group(1) if method else "method"
        if method_name == "main":
            return "Declare the Java startup method that the runtime calls first."
        if method_name in {"MediFindApplication", "HealthController", "LoginController", "RegisterController", "CatalogController", "CustomerAccountLookup", "CustomerCartController", "CustomerHistoryController", "CustomerReminderController"}:
            return f"Declare the `{method_name}` constructor. Spring supplies the required helper objects in its parameters, and this constructor stores them so the controller can use them later."
        method_purposes = {
            "getHealth": "reports that the API is running without checking PostgreSQL",
            "getDatabaseHealth": "runs a small query to check that Java can reach PostgreSQL",
            "searchMedicines": "searches medicine names and returns stocked listings from verified pharmacies",
            "searchPharmacies": "searches verified pharmacy names and addresses",
            "findNearbyPharmacies": "searches nearby pharmacies and retries up to 25 km if no pharmacies are found",
            "findNearbyMedicines": "searches nearby available medicine and retries up to 25 km if none is found",
            "register": "validates the submitted details, creates the customer records, and returns an account summary",
            "saveDefaultAddress": "saves the customer's Home address and PostGIS location point",
            "hasText": "checks that required address text is not null or blank",
            "login": "checks the credentials, stores the verified login in a session, and returns account details",
            "csrfToken": "returns the browser's CSRF protection token",
            "currentAccount": "returns details for the currently authenticated customer",
            "findAccount": "loads a customer's name, email, and saved coordinates from PostgreSQL",
            "addCorsMappings": "allows the local React development site to call the backend",
            "passwordEncoder": "provides Spring Security's password-hashing helper",
            "authenticationManager": "provides the credential-checking component to Spring Security",
            "userDetailsService": "loads the saved hash, account status, and roles for a login email",
            "securityContextRepository": "provides session storage for the verified login identity",
            "csrfTokenRepository": "provides session storage for CSRF protection tokens",
            "securityFilterChain": "defines public routes, protected routes, CSRF checks, sessions, and logout behavior",
            "getCart": "returns the signed-in customer's saved cart without medicine prices",
            "addCartItem": "checks stock, then saves a medicine in this customer's cart for the selected pharmacy",
            "updateCartItem": "checks that the cart item belongs to this customer and that the requested quantity is available",
            "removeCartItem": "removes the selected cart item only from this customer's active cart",
            "getReminders": "returns reminder rows owned by the signed-in customer",
            "addReminder": "checks and saves the customer's selected dose or refill reminder details",
            "removeReminder": "deletes only the selected reminder belonging to this customer",
            "getOrders": "returns this customer's latest order and delivery statuses",
            "getPrescriptions": "returns review status without exposing private prescription file keys",
            "findCustomerId": "uses the verified session email to find the matching customer database row",
            "findAvailableInventoryId": "checks whether the medicine is listed as available at the selected verified pharmacy",
            "findOrCreateActiveCart": "reuses the customer's active cart for a pharmacy or creates one if needed",
            "findCartItems": "reads the customer's saved items and current stock without selecting prices",
            "findCartItem": "returns one saved cart item after an add or update",
            "findCartIdForItem": "checks which active cart owns an item before changing its quantity",
            "findCartQuantity": "reads the existing quantity so adding a medicine can update the saved total",
            "checkRequestedStock": "rejects a requested quantity larger than the pharmacy's unexpired stock",
            "updateCartTime": "records when the customer last changed this cart",
        }.get(method_name, "performs the specific operation named by the method")
        return f"Declare `{method_name}`. Here it {method_purposes}. Its return type tells what it sends back to the caller."
    if line.startswith("private ") and "(" in line and ("{" in line or line.endswith("{")):
        method = re.search(r"\b(\w+)\s*\(", line)
        method_name = method.group(1) if method else "helper"
        helper_purposes = {
            "queryNearbyPharmacies": "runs the pharmacy distance query for a coordinate and radius",
            "queryNearbyMedicines": "runs the in-stock medicine distance query for a coordinate and radius",
            "checkCoordinates": "rejects invalid GPS values before a PostGIS search",
            "makeSearchTerm": "trims and shortens search text before it reaches SQL",
            "saveDefaultAddress": "writes the customer's address and geographic point during registration",
            "hasText": "checks that a required text value contains non-space characters",
            "findAccount": "retrieves one customer's account and saved location from the database",
            "findCustomerId": "looks up the customer row associated with the email in the verified login session",
            "findAvailableInventoryId": "checks that the selected medicine and verified pharmacy have an active inventory row",
            "findOrCreateActiveCart": "reuses or creates the customer's one active cart for a pharmacy",
            "findCartItems": "returns active cart items and current stock without exposing price columns",
            "findCartItem": "retrieves one customer's cart row after adding or changing it",
            "findCartIdForItem": "makes sure the requested cart item belongs to this customer before editing it",
            "findCartQuantity": "gets the existing quantity so adding the same item can update the saved total",
            "checkRequestedStock": "compares the requested quantity to unexpired pharmacy stock",
            "updateCartTime": "saves the time when the cart was last changed",
        }.get(method_name, "supports this class's account or catalogue operation")
        return f"Declare the private helper `{method_name}`. It {helper_purposes}. `private` means only this class can call it directly."
    if "AuthenticationManager loginVerifier" in line:
        return "This constructor parameter is Spring Security's login-checking service. Spring supplies the service when it creates LoginController, and the constructor saves it in the `loginVerifier` field."
    if "PasswordEncoder passwordHasher" in line:
        return "This constructor parameter is Spring Security's password-hashing helper. Spring supplies it, and the constructor saves it in the `passwordHasher` field for registration."
    if "JdbcTemplate databaseAccess" in line:
        return "This constructor parameter is Spring's database helper. Spring supplies the configured PostgreSQL connection, and the constructor saves the helper in `databaseAccess` so this controller can run SQL."
    if "SecurityContextRepository contextRepository" in line:
        return "This constructor parameter is Spring's session-storage helper. The constructor saves it so LoginController can keep a successful sign-in active across browser requests."
    if "@RequestParam double latitude" in line:
        return "Read the latitude query parameter (north/south position) from the URL and pass it into the nearby-search method."
    if "@RequestParam double longitude" in line:
        return "Read the longitude query parameter (east/west position) from the URL and pass it into the nearby-search method."
    if "@RequestParam(defaultValue = \"5000\") int radiusMeters" in line:
        return "Read the requested search radius in meters. If the URL omits it, start at 5,000 meters (5 km)."
    if "HttpServletRequest servletRequest" in line:
        return "Receive the current browser request so the login method can inspect and, when needed, renew its session id."
    if "HttpServletResponse response" in line:
        return "Receive the response being sent to the browser so Spring Security can save the new login session/cookie."
    field_explanations = {
        "private final AuthenticationManager loginVerifier;": "Declare a private field named `loginVerifier` that holds Spring Security's `AuthenticationManager`. Spring supplies this object through the LoginController constructor, and the login method calls `loginVerifier.authenticate(...)` to check the submitted email and password. `private` keeps this field inside LoginController; `final` means it is assigned once in the constructor and cannot later be replaced. `AuthenticationManager` is the object's type; `loginVerifier` is this field's descriptive name.",
        "private final JdbcTemplate databaseAccess;": "Declare a private field named `databaseAccess` that holds Spring's `JdbcTemplate`. The controller uses it to send SQL to PostgreSQL, such as looking up accounts or searching medicines. `private` keeps it inside this controller; `final` means the constructor sets it once and it cannot later be replaced. `JdbcTemplate` is the object's type; `databaseAccess` is this field's name.",
        "private final PasswordEncoder passwordHasher;": "Declare a private field named `passwordHasher` that holds Spring Security's password-encoding helper. RegisterController calls it to hash a new password before saving it, and Spring Security uses the same kind of helper when checking a login. `private` keeps it inside this controller; `final` means the constructor sets it once. `PasswordEncoder` is the object's type; `passwordHasher` is this field's descriptive name.",
        "private final SecurityContextRepository contextRepository;": "Declare a private field named `contextRepository` that holds the component used to save a verified login in the server session. LoginController uses it after successful authentication so later browser requests can remain signed in. `private` keeps it inside the controller; `final` means the constructor sets it once. `SecurityContextRepository` is the type; `contextRepository` is the field name.",
    }
    if line in field_explanations:
        return field_explanations[line]
    record_field = re.match(r"(Integer|String|Double|Boolean|Long|BigDecimal|LocalDate|LocalDateTime|LocalTime)\s+(\w+),?", line)
    if record_field:
        field_type, field_name = record_field.groups()
        meanings = {
            "id": "the database id for this record",
            "medicineId": "the matching medicine's database id",
            "pharmacyId": "the pharmacy's database id",
            "userId": "the newly created user's database id",
            "fullName": "the customer's name shown in the account",
            "email": "the customer's sign-in/contact email",
            "phone": "the customer's phone number",
            "password": "the password submitted for login or registration (it must never be returned to the browser)",
            "passwordHash": "the encoded password stored in the database, not the original password",
            "latitude": "the north/south coordinate for the saved location",
            "longitude": "the east/west coordinate for the saved location",
            "brandName": "the medicine brand displayed in search results",
            "genericName": "the medicine's generic name",
            "strength": "the medicine's strength or dose description",
            "prescriptionRequired": "whether a prescription is needed for this medicine",
            "pharmacyName": "the pharmacy offering this medicine",
            "pharmacyAddress": "the address of the pharmacy offering it",
            "availableQuantity": "the number of currently available units",
            "inventoryId": "the id of the pharmacy stock row used to update this cart item",
            "quantity": "the number of units the customer saved in the cart",
            "reminderStartDate": "the date this reminder row begins",
            "reminderEndDate": "the optional date this reminder row ends",
            "active": "whether this reminder is marked active in the database",
            "dosageSchedule": "the saved reminder type and selected clock time",
            "doctorName": "the optional doctor name recorded for this prescription",
            "status": "the current prescription review status",
            "uploadedAt": "when the prescription row was created",
            "orderId": "the database id identifying this order",
            "orderStatus": "the current order progress label",
            "deliveryStatus": "the current delivery progress label, if a delivery exists",
            "createdAt": "when this order was created",
            "reminderType": "whether the customer chose a dose or refill reminder",
            "reminderTime": "the clock time selected for the reminder",
            "distanceMeters": "the pharmacy's distance from the selected location, in meters",
            "price": "the pharmacy's price for this item",
            "open": "whether the pharmacy is marked open",
            "addressLine": "the customer's street/area/delivery directions",
            "digitalAddress": "the optional GhanaPost GPS address",
        }.get(field_name, f"the `{field_name}` value for this result")
        nullable = " It uses a wrapper type, so it can also be null when the database value is absent." if field_type in ("Integer", "Double", "Long", "Boolean") else ""
        return f"Declare the `{field_name}` field as a {field_type}. It carries {meanings}.{nullable}"
    specific_returns = {
        "return List.of();": "Return an empty list of results because the search text is blank. This means React receives no matching cards, and the backend avoids running a broad search with no search words.",
        "return nearbyPharmacies;": "Return the pharmacy results found in the first search radius. If this list was empty and the radius was below 25 km, the earlier branch returned a second search instead.",
        "return nearbyMedicines;": "Return the medicine results found in the first search radius. If this list was empty and the radius was below 25 km, the earlier branch returned a second search instead.",
        "return searchTerm.substring(0, 100);": "Return only characters 1 through 100 of the visitor's search text. This keeps a very long search from being sent to PostgreSQL.",
        "return searchTerm;": "Return the trimmed search words. The calling medicine or pharmacy method adds `%` around them so PostgreSQL can match the words inside a name.",
        "return token;": "Return the CSRF token for this browser session. React sends this value back in a request header when creating an account or signing in.",
        "return Map.of(": "Begin the JSON response object for this health check. The key/value pairs on the next lines give React the specific status and service name.",
        "return findAccount(authentication.getName());": "Use the email Spring Security just verified to look up the matching customer row and saved Home coordinates, then return that account summary to React.",
        "return http.build();": "Finish assembling these security rules and give the resulting filter chain to Spring. Spring uses it to check incoming requests before they reach controllers.",
        "return provider::authenticate;": "Give the AuthenticationManager a reference to this provider's password-checking method. Spring calls it when someone submits login details.",
        "return new HttpSessionSecurityContextRepository();": "Create the component that saves the signed-in identity in the server's HTTP session between browser requests.",
        "return repository;": "Give Spring the CSRF-token storage component configured just above, including its `X-CSRF-TOKEN` header name.",
        "return new AccountSummary(userId, fullName, email, request.latitude(), request.longitude());": "Create the registration response using the new user id, cleaned name and email, and the submitted map coordinates. The password is deliberately not included.",
        "return accounts.getFirst();": "Use the first account row PostgreSQL found for this email. The email uniqueness rule means there should be at most one such row.",
        "return id;": "Return the value of the id field from this record so Java or JSON serialization can read it.",
        "return null;": "Tell the caller that there is no current account value to return.",
        "return value != null && !value.isBlank();": "Return true only when `value` exists and contains at least one non-space character. The registration helper uses this to require a delivery address."
    }
    if line in specific_returns:
        return specific_returns[line]
    specific_lines = {
        "String searchTerm = makeSearchTerm(query);": "Take the text from the URL's `query` parameter, trim its outside spaces, and cap it at 100 characters using the helper below.",
        "Integer existingAccounts = databaseAccess.queryForObject(": "Ask PostgreSQL to count users with a matching email or phone number. The returned count decides whether registration should be rejected as a duplicate.",
        "Integer userId = databaseAccess.queryForObject(\"\"\"": "Insert the new user row, then use PostgreSQL's `RETURNING id` result to save the new account id for the customer, role, address, and response steps.",
        "Integer customerId = databaseAccess.queryForObject(": "Look up the customer-profile id linked to the new user id so the Home address can be attached to the correct customer.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Wrap the words in SQL `%` wildcards. PostgreSQL's `ILIKE` will then find brand or generic names containing those words, ignoring upper/lowercase.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Wrap the words in SQL `%` wildcards. PostgreSQL's `ILIKE` will then find brand or generic names containing those words, ignoring upper/lowercase.",
        "int safeRadius = Math.max(100, Math.min(radiusMeters, 25000));": "Clamp the radius to 100–25,000 metres so a caller cannot request a negative/tiny distance or an unbounded search.",
        "String fullName = request.fullName().trim();": "Remove spaces at the start and end of the submitted name before saving it.",
        "String email = request.email().trim().toLowerCase(Locale.ROOT);": "Remove outside spaces and lowercase the submitted email in a locale-independent way before checking duplicates and saving it.",
        "String phone = request.phone().trim();": "Remove outside spaces from the phone number before duplicate checking and saving.",
        "Authentication authentication = loginVerifier.authenticate(": "Ask Spring Security to verify the submitted email and password against the saved account and password hash. If they do not match, Spring throws an authentication error.",
        "SecurityContext context = SecurityContextHolder.createEmptyContext();": "Create an empty holder for the identity Spring has just verified; the next lines place that identity in it and save it to the browser session.",
        "List<AccountLogin> accounts = jdbcTemplate.query(": "Search the users table by email and convert the matching row into an AccountLogin containing its saved email, password hash, and active status.",
        "List<String> roles = jdbcTemplate.queryForList(\"\"\"": "Query the role tables for every role attached to this account. The resulting list becomes the account's Spring Security permissions.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Put SQL wildcard percent signs around the user's words. This lets ILIKE find those words anywhere inside a medicine or pharmacy name.",
        "List<NearbyPharmacyResult> nearbyPharmacies = queryNearbyPharmacies(": "Run the first nearby-pharmacy SQL search using the validated customer coordinates and the safely limited radius.",
        "List<NearbyMedicineResult> nearbyMedicines = queryNearbyMedicines(": "Run the first nearby-medicine SQL search using the validated customer coordinates and the safely limited radius.",
        "Integer existingAccounts = databaseAccess.queryForObject(": "Ask PostgreSQL to count users with this email or phone. The count is used immediately below to reject duplicate registration.",
        "Integer userId = databaseAccess.queryForObject(\"\"\"": "Insert the new user row and capture its generated id using PostgreSQL's `RETURNING id` clause. The id is then used for the customer, role, and address rows.",
        "Integer customerId = databaseAccess.queryForObject(": "Find the customer-profile id linked to this new user so the address is saved under the correct customer.",
        "String sql = \"\"\"": "Start the multi-line SQL used by this controller. The following lines select and filter exactly the data returned to the page.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Wrap the cleaned search phrase in SQL wildcards so PostgreSQL can find it inside a medicine/pharmacy name.",
        "if (searchTerm.isEmpty()) {": "Check whether trimming left no search words. The next line returns an empty result list instead of searching every medicine.",
        "if (nearbyPharmacies.isEmpty() && safeRadius < 25000) {": "If no pharmacy was found in the requested area and the area is smaller than 25 km, retry the pharmacy query at 25 km.",
        "if (nearbyMedicines.isEmpty() && safeRadius < 25000) {": "If no medicine was found in the requested area and the area is smaller than 25 km, retry the medicine query at 25 km.",
        "if (existingAccounts != null && existingAccounts > 0) {": "If the duplicate-check query found at least one account with this email or phone, stop and report that it is already registered.",
        "if (accounts.isEmpty()) {": "If the email lookup returned zero database rows, tell Spring Security that the account does not exist.",
        "if (servletRequest.getSession(false) != null) {": "If this browser already has a server session, rotate its id after successful login to make session-fixation attacks harder.",
        "if (request.digitalAddress() != null) {": "Only trim the GhanaPost GPS address when the user provided it; keep it null when the field was left optional and blank.",
        "if (query == null) {": "Handle a missing search value safely: return an empty string rather than calling `trim()` on null.",
        "if (searchTerm.length() > 100) {": "Check whether the visitor typed more than 100 characters; the next line shortens that input.",
        "if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90": "Reject missing/non-number-like or out-of-range latitude/longitude values before asking PostGIS to search.",
        "String digitalAddress = null;": "Start with no GhanaPost GPS value. If the optional field was supplied, the following `if` replaces null with its trimmed text.",
        "String sql = \"\"\"": "Begin a multi-line SQL string. The following SELECT/JOIN/WHERE lines define the exact search sent to PostgreSQL.",
        "databaseAccess.queryForObject(\"SELECT 1\", Integer.class);": "Send the tiny SQL query `SELECT 1` to PostgreSQL. If it succeeds, Java could connect and the endpoint can report the database as connected.",
        "String email = request.email().trim().toLowerCase(Locale.ROOT);": "Normalize the email so `Name@example.com` and `name@example.com` are treated consistently during lookup.",
    }
    if line in specific_lines:
        return specific_lines[line]
    if line.startswith("return jdbcTemplate.query("):
        return "Run this controller's SQL against PostgreSQL, turn every returned row into the result record described below, and return that list to the browser as JSON."
    if line.startswith("return databaseAccess.query("):
        return "Run this SQL through the configured PostgreSQL connection, convert each database row into the result record shown below, and return those results to the browser as JSON."
    if line.startswith("return jdbcTemplate.queryForObject("):
        return "Run this SQL and return its single mapped result. In this method the result is the matching customer's id, profile, or coordinate values."
    if line.startswith("return databaseAccess.queryForObject("):
        return "Run this SQL through the configured PostgreSQL connection and return the one account/profile value built from the matching database row."
    if line.startswith("databaseAccess.update(\"INSERT INTO customer (user_id)"):
        return "Insert the customer profile and connect it to the newly created user id using the `?` parameter."
    if line.startswith("databaseAccess.update("):
        return "Send this INSERT statement to PostgreSQL to save the registration data. The following SQL lines name the table and columns, and Java supplies each `?` value separately."
    if line.startswith('""", Integer.class, email, phone);'):
        return "Finish the duplicate-count query and bind the cleaned email to the first `?` and the cleaned phone to the second. The result is read as an Integer count."
    if line.startswith('""", Integer.class, email, phone, passwordHasher.encode'):
        return "Finish inserting the new account: bind email, phone, encoded password, and full name in the same order as the SQL columns, then read the generated id as an Integer."
    if line.startswith('""", Integer.class, userId);'):
        return "Finish the profile lookup by binding the new user's id to the SQL placeholder and reading the matching customer id as an Integer."
    if line.startswith('""", Integer.class, account.email()).stream()'):
        return "Finish loading role names for this email, then begin a stream so each lowercase database role can be converted to Spring's role naming format."
    if line.startswith('), searchPattern, searchPattern);'):
        return "Finish the medicine/pharmacy query and fill its two `ILIKE ?` placeholders with the same wildcard search pattern: one for brand name and one for generic name (or pharmacy name and address)."
    if line.startswith('), longitude, latitude, radiusMeters);'):
        return "Finish the PostGIS nearby query and bind longitude first, latitude second, and the distance limit in meters third; that ordering matches the SQL placeholders."
    if line.startswith('), customerId, request.addressLine().trim(), digitalAddress,'):
        return "Bind the address owner, trimmed street directions, and optional GhanaPost GPS address to the first three INSERT placeholders."
    if line.startswith('request.longitude(), request.latitude());'):
        return "Bind longitude before latitude to the PostGIS point placeholders, then complete the address INSERT."
    if line.startswith('""", customerId);'):
        return "Finish the address-owner lookup by binding the customer id to its `?` placeholder."
    if line.startswith('""", String.class, email);'):
        return "Bind the submitted email to the SQL placeholder and tell JdbcTemplate to read the matching value as text."
    if line.startswith('""", String.class, account.email()).stream()'):
        return "Bind this account's email to the role query, read role names as strings, then stream the names so the following line can format them as authorities."
    if line.startswith(".requestMatchers("):
        return "List routes that visitors may use without signing in: health, catalogue search, CSRF-token setup, registration, and login."
    if line.startswith(".anyRequest().authenticated()"):
        return "Require a signed-in session for every route not listed as public above."
    if line.startswith(".csrf(csrf ->"):
        return "Turn on CSRF protection and tell Spring to use the session-backed token repository configured in this project."
    if line.startswith(".logout(logout ->"):
        return "Configure logout at `/api/auth/logout`; the chained lines below clear the session and return a successful no-content response."
    if line.startswith(".invalidateHttpSession("):
        return "Destroy the server-side session during logout so the old browser session cannot remain signed in."
    if line.startswith(".clearAuthentication("):
        return "Remove the authenticated user from Spring Security's current context during logout."
    if line.startswith(".deleteCookies("):
        return "Ask the browser to delete the `JSESSIONID` cookie that identifies the signed-in session."
    if "response.setStatus(HttpStatus.NO_CONTENT.value())" in line:
        return "Respond with HTTP 204 No Content to show that logout succeeded and intentionally has no response body."
    exact_code_explanations = {
        "return customerId;": "Return the database id for this customer's profile. The caller uses it as the foreign key when saving the Home address.",
        "return isValid;": "Return true or false to tell the nearby-search method whether both coordinates are usable GPS values.",
        "return queryForObject;": "Return the one value read from PostgreSQL to the method that requested it.",
        "return response.json();": "Read the successful server response as JSON and give the resulting JavaScript object/list back to the page.",
        "return results;": "Return the matching catalogue rows from this search method so Spring can send them in the HTTP response.",
        "return provider::authenticate;": "Give Spring a reference to the provider's credential-checking method; the login flow uses it to verify email and password.",
        "return Map.of(": "Begin a JSON status object. The next lines provide the status word and service name returned by this health endpoint.",
        "return makeSearchTerm(query);": "Return the cleaned version of the visitor's search text so the controller can use it in its SQL search.",
        "return databaseAccess.queryForObject(\"SELECT 1\", Integer.class);": "Run `SELECT 1` and read its result as an Integer. The health endpoint uses successful completion to prove PostgreSQL is reachable.",
        "return servletResponse;": "Return the servlet response after the authentication/session action has updated it.",
        "return account;": "Return the account data that was loaded for the currently authenticated user.",
        "return searchResults;": "Return the list of search results built from the database rows.",
        "return List.of();": "Return an empty list because the search text is blank. React receives no result cards, and the backend avoids querying the entire catalogue without search words.",
        "if (coordinates) {": "Check whether the browser has supplied coordinates; the message/button should say a location is selected only when coordinates exist.",
        "if (isFindingLocation) {": "Check whether the browser is still looking up GPS. While it is, the location button shows a waiting message.",
        "if (isSubmitting) {": "Check whether the form request is in progress so the button can show that account creation/sign-in is underway.",
        "if (account) {": "Check whether the account lookup found a signed-in customer before choosing the signed-in version of this action/message.",
        "if (!account) {": "Check that no signed-in account was found before showing the guest links or redirecting to login.",
        "if (nearbyStatus === 'loading') {": "Check whether the nearby request is running so the page can show a waiting label and prevent a duplicate request.",
        "if (!accountLoaded) {": "Check whether the initial signed-in account lookup is still pending; until it finishes, the location action stays disabled.",
        "if (message) {": "If an account-loading or form error/status message exists, show it instead of the normal dashboard content.",
        "if (!message) {": "Show the placeholder dashboard controls only after there is no loading/error message to display.",
        "if (error instanceof TypeError) {": "Treat a browser fetch/network TypeError as an unreachable API and show the specific backend-not-running message.",
        "if (response.status === 204) {": "A 204 response means the server succeeded but intentionally sent no body (as logout does); return null instead of trying to parse empty text as JSON.",
        "if (!response.ok) {": "Detect an HTTP error response so the code can show the server's explanation instead of treating it as successful data.",
        "if (createdEmail) {": "Show the account-created confirmation only when the backend returned the new customer's email address.",
        "throw new ResponseStatusException(HttpStatus.BAD_REQUEST,": "Stop processing and send HTTP 400 (Bad Request) because the customer input failed validation. The following string is the message shown to the caller.",
        "throw new ResponseStatusException(HttpStatus.CONFLICT,": "Stop registration and send HTTP 409 (Conflict) because the email or phone is already in use.",
        "throw new ResponseStatusException(HttpStatus.UNAUTHORIZED,": "Stop login and send HTTP 401 (Unauthorized) because authentication failed or the account is not authorized.",
        "catch (DataIntegrityViolationException error) {": "Catch a PostgreSQL constraint violation, such as a duplicate email/phone, and translate it into a clear HTTP conflict response.",
        "catch (BadCredentialsException error) {": "Catch Spring Security's wrong-email/password failure and return the same safe login error instead of revealing which field was wrong.",
    }
    if line in exact_code_explanations:
        return exact_code_explanations[line]
    if ".map(role -> \"ROLE_\" + role.toUpperCase())" in line:
        return "Convert each stored role such as `customer` into Spring Security's authority form such as `ROLE_CUSTOMER` so access rules can compare it."
    if line.startswith("databaseAccess.update(\"INSERT INTO customer (user_id)"):
        return "Create the customer-profile row linked to the new user account. The `?` is replaced with the new user's id, not pasted into the SQL text."
    if line.startswith("saveDefaultAddress(userId, request)"):
        return "Call the helper that saves the required Home address and GPS point for the new customer."
    if line.startswith("passwordHasher.encode(request.password())"):
        return "Hash the submitted password before it is stored. Only the protected hash is saved in the users table."
    if line.startswith("extensions.ST_Distance("):
        return "Ask PostGIS to calculate the distance in meters between the pharmacy's saved point and the customer's point; this value is shown as 'distance away'."
    if line.startswith("extensions.ST_DWithin("):
        return "Ask PostGIS whether the pharmacy is within the radius supplied by the Java method; the radius is measured in meters."
    if line.startswith("extensions.ST_MakePoint("):
        return "Create a geographic point from the two supplied coordinates. PostGIS requires longitude first and latitude second."
    if line.startswith("extensions.ST_SetSRID("):
        return "Mark the new point as using GPS coordinate reference system 4326 so PostgreSQL interprets latitude/longitude correctly."
    sql_line_meanings = {
        "SELECT medicine.id AS medicine_id,": "Select the medicine's id and rename it `medicine_id` in the result so Java can tell it apart from the pharmacy id.",
        "medicine.brand_name,": "Add the medicine brand name to each search result so React can display it.",
        "medicine.generic_name,": "Add the medicine's generic name to the result for the detail line on the card.",
        "medicine.strength,": "Add the medicine's strength (for example, a dose amount) to the search result.",
        "medicine.prescription_required,": "Add the flag that tells the page whether a prescription is required.",
        "pharmacy.id AS pharmacy_id,": "Select the pharmacy's id and name it `pharmacy_id` to distinguish it from the medicine id.",
        "pharmacy.name AS pharmacy_name,": "Add the name of the pharmacy that stocks the matching medicine.",
        "pharmacy.address AS pharmacy_address,": "Add the address of the pharmacy that stocks the matching medicine.",
        "pharmacy_inventory.price,": "Add the price this pharmacy set for this medicine.",
        "SUM(inventory_batch.quantity) AS available_quantity": "Add the quantities from the pharmacy's eligible stock batches to calculate the available total.",
        "SELECT id, name, address, is_open": "Return each pharmacy's id, display name, address, and open/closed flag for pharmacy search.",
        "SELECT extensions.ST_SetSRID(": "Build a map point from the visitor's coordinates and assign it the WGS 84 coordinate system used by GPS latitude/longitude.",
        "extensions.ST_MakePoint(?, ?), 4326": "Create a PostGIS point using the longitude and latitude placeholders, then tag it with coordinate reference system 4326.",
        "SELECT pharmacy.id,": "Start returning the pharmacy's details for this nearby-pharmacy result.",
        "extensions.ST_Distance(pharmacy.location, visitor_location.point) AS distance_meters": "Calculate the actual distance between the pharmacy's stored point and the visitor's point in meters; include it in the result.",
        "AND extensions.ST_DWithin(pharmacy.location, visitor_location.point, ?)": "Keep only pharmacies whose stored location is inside the radius supplied by Java. PostGIS interprets this geography distance in meters.",
        "AND (medicine.brand_name ILIKE ? OR medicine.generic_name ILIKE ?)": "Match the search pattern against either brand or generic name, without case sensitivity. Each question mark is filled safely by Java.",
        "AND pharmacy.verification_status = 'verified'": "Exclude pharmacies until the platform has marked them verified.",
        "AND medicine.is_active = TRUE": "Exclude medicine records the platform has disabled.",
        "AND pharmacy_inventory.is_available = TRUE": "Exclude medicine listings the pharmacy has marked unavailable.",
        "AND inventory_batch.expiry_date >= CURRENT_DATE": "Only count stock whose expiry date is today or later.",
        "AND inventory_batch.quantity > 0": "Exclude stock batches with nothing left to sell.",
        "GROUP BY medicine.id, pharmacy.id, pharmacy_inventory.price": "Group the rows by medicine, pharmacy, and price so the SUM above calculates one available-stock total for that listing.",
        "ORDER BY medicine.brand_name, pharmacy.name": "Sort medicine results by brand, then pharmacy name, so they appear in a predictable order.",
        "ORDER BY distance_meters, pharmacy.name": "Show the nearest pharmacies first; if two are equally near, sort by pharmacy name.",
        "ORDER BY distance_meters, medicine.brand_name": "Show nearby medicine listings from nearest pharmacies first, then sort by brand name.",
        "LIMIT 50": "Return no more than 50 matches so a broad search does not create an excessively large response.",
        "LIMIT 20": "Return no more than the 20 closest pharmacy matches.",
        "FROM medicine": "Start from medicine records because the visitor is searching for medicines.",
        "FROM pharmacy": "Start from pharmacy records because the visitor is searching pharmacies or nearby pharmacies.",
        "JOIN pharmacy_inventory": "Connect each medicine to pharmacy listings so the search can show where it is offered.",
        "JOIN pharmacy": "Connect the pharmacy details to the medicine listing so its name, address, and location are available.",
        "JOIN inventory_batch": "Connect stock batches so the query can count only currently available, unexpired medicine units.",
        "CROSS JOIN visitor_location": "Make the one visitor-location point available to compare with every pharmacy row.",
        "WHERE pharmacy.verification_status = 'verified'": "Only include pharmacies that have passed the platform verification process.",
        "WHERE LOWER(users.email) = LOWER(?)": "Find the user row whose email matches the signed-in email, without treating upper/lowercase differences as different addresses.",
        "WHERE LOWER(email) = LOWER(?) OR phone = ?": "Count users with either the same email ignoring capitalization or the same phone number; the controller rejects the registration if the count is above zero.",
        "SELECT email, password_hash, is_active FROM users WHERE LOWER(email) = LOWER(?)": "Read the login email, saved password hash, and account-enabled flag for the user whose email matches the submitted email regardless of capitalization.",
        "SELECT COUNT(*) FROM users WHERE LOWER(email) = LOWER(?) OR phone = ?": "Count how many existing users share this email (ignoring case) or this phone number. A positive count means registration must stop.",
        "INSERT INTO users (email, phone, password_hash, full_name)": "Start creating the main sign-in account row using the cleaned email/phone/name and the encoded password hash.",
        "VALUES (?, ?, ?, ?)": "Fill the user table's email, phone, password_hash, and full_name columns in that same order. Java supplies each value separately to keep SQL safe.",
        "RETURNING id": "Ask PostgreSQL to return the id it just generated for the new user row, so the next inserts can link to it.",
        "INSERT INTO customer (user_id) VALUES (?)": "Create a customer profile connected to the user account id passed in this placeholder.",
        "INSERT INTO user_role (user_id, role_id)": "Begin assigning a role to the newly created user by inserting a user/role relationship row.",
        "SELECT ?, id FROM roles WHERE role_name = 'customer'": "Use the new user's id and look up the database id for the `customer` role; together they form the user's role assignment.",
        "SELECT id FROM customer WHERE user_id = ?": "Find the profile id for the newly created user so the Home address references the customer table's id.",
        "INSERT INTO customer_address": "Begin inserting the customer's saved delivery address and its geographic point.",
        "(customer_id, label, address_line, digital_address, location, is_default)": "Choose the address columns: owning customer, label, street/directions, optional GhanaPost GPS code, map point, and whether this is the default.",
        "VALUES (?, 'Home', ?, ?,": "Set the address owner from the customer id, label this first address `Home`, then bind the typed street address and optional digital address.",
        "TRUE)": "Mark this newly saved Home address as the customer's default address.",
        "SELECT roles.role_name": "Read the role name so the result can be turned into a Spring Security permission.",
        "FROM roles": "Use the roles table as the source of role names assigned to the user.",
        "JOIN user_role ON user_role.role_id = roles.id": "Connect a role to users through the join table that records which users hold which roles.",
        "JOIN users ON users.id = user_role.user_id": "Connect each role assignment back to the actual user account.",
        "SELECT users.id, users.full_name, users.email,": "Load the account id, display name, and email that the frontend needs to show the signed-in customer.",
        "extensions.ST_Y(customer_address.location::extensions.geometry) AS latitude,": "Convert the saved geographic point to geometry and read its Y coordinate (latitude) for the account response.",
        "extensions.ST_X(customer_address.location::extensions.geometry) AS longitude": "Read the X coordinate (longitude) from the saved geographic point for the account response.",
        "customer_address.location::extensions.geometry) AS latitude,": "Treat the stored geographic location as geometry so PostGIS can read its latitude coordinate.",
        "customer_address.location::extensions.geometry) AS longitude": "Treat the stored geographic location as geometry so PostGIS can read its longitude coordinate.",
        ")::extensions.geography,": "Convert the generated GPS point to PostGIS geography so distance calculations use real-world meters.",
        "TRUE)": "Set the new address row's `is_default` value to true, making this Home address the default one for this customer.",
        "LEFT JOIN customer_address": "Include the customer even if no default address row exists; if one does, its coordinates are returned.",
        "AND customer_address.is_default = TRUE": "Match only the address the customer marked as their default Home location.",
        "(row, rowNumber) -> new MedicineSearchResult(": "For each matching medicine database row, start building one MedicineSearchResult object to send to React.",
        "(row, rowNumber) -> new PharmacySearchResult(": "For each matching pharmacy row, start building one PharmacySearchResult object for the browser response.",
        "(row, rowNumber) -> new NearbyPharmacyResult(": "For each nearby pharmacy row, build the result object that includes its address, open status, and distance.",
        "(row, rowNumber) -> new NearbyMedicineResult(": "For each nearby medicine row, build the result object that includes the stock, price, pharmacy, and distance.",
        "(result, row) -> new AccountLogin(": "Convert the matched users-table row into an AccountLogin object containing the fields Spring Security needs to verify login.",
        "(result, row) -> new RegisterController.AccountSummary(": "Convert the selected database columns into the account summary returned to React; this summary contains no password.",
    }
    if line in sql_line_meanings:
        return sql_line_meanings[line]
    if line.startswith("if ") or line.startswith("if("):
        condition = line[line.find("(") + 1:].removesuffix("{").strip().rstrip(")")
        return f"Evaluate `{condition}`. If it is true, execute the indented block immediately below; if false, skip that block."
    if line.startswith("else if"):
        return "If the earlier condition was false, check this next condition."
    if line == "else {":
        return "Begin the alternative block used when the previous `if` condition was false."
    if line.startswith("try {"):
        return "Begin a block of work that may fail; a matching catch block below handles a specific failure."
    if line.startswith("catch ("):
        return "Begin handling the named type of error if it happened in the preceding try block."
    if line.startswith("return "):
        expression = line[len("return "):].rstrip(";").strip()
        meanings = {
            "true": "the validation passed",
            "false": "the validation failed",
            "phone": "the cleaned phone number",
            "fullName": "the cleaned customer's name",
            "email": "the normalized lowercase email address",
            "account.email()": "the email belonging to the account Spring Security loaded",
            "nearbyPharmacies": "the nearby pharmacy results assembled by the query above",
            "nearbyMedicines": "the nearby medicine results assembled by the query above",
            "searchTerm": "the trimmed, length-limited search text",
            "response.json()": "the response body decoded from JSON",
        }
        meaning = meanings.get(expression, f"the expression `{expression}`, evaluated by this method")
        return f"Return {meaning} to the code that called this method."
    if line == "return;":
        return "Finish this method now without returning a value."
    if line.startswith("throw new "):
        return "Create and raise an error so Spring or the caller can report that this request could not continue."
    if line.startswith("final ") or re.match(r"(?:private|public|protected)\s+final\s+", line):
        return "Declare a value that cannot be reassigned after it is set. This line defines a variable or class field."
    if line.startswith("private final ") or line.startswith("private "):
        return "Declare a field or helper value used inside this class. `private` keeps it accessible only within the class."
    if line.startswith("this.") and "=" in line:
        return "Save the value passed into the constructor in this object's field. `this` means this particular object."
    if "jdbcTemplate.queryForObject" in line:
        return "Use JdbcTemplate to run SQL that should return one value or one row from PostgreSQL."
    if "jdbcTemplate.queryForList" in line:
        return "Use JdbcTemplate to run SQL and collect the returned values into a Java list."
    if "jdbcTemplate.query(" in line:
        return "Use JdbcTemplate to run a SQL query and convert each returned database row into a Java result object."
    if "jdbcTemplate.update" in line:
        return "Use JdbcTemplate to send a database change, such as INSERT, UPDATE, or DELETE."
    if "String sql =" in line:
        return "Begin storing the SQL instruction in a Java text block so it can be sent to PostgreSQL below."
    if line.startswith("SELECT "):
        return "SQL: begin reading the listed columns or calculated values from PostgreSQL."
    if line.startswith("FROM "):
        return "SQL: name the main table or query result that supplies rows."
    if line.startswith("JOIN ") or line.startswith("LEFT JOIN ") or line.startswith("CROSS JOIN "):
        return "SQL: combine rows from another table with the rows already being read."
    if line.startswith("WHERE ") or line.startswith("AND "):
        return "SQL: add a condition that limits which rows match the query."
    if line.startswith("INSERT INTO"):
        return "SQL: begin adding a row to the named database table."
    if line.startswith("VALUES"):
        return "SQL: list the values to insert. Each `?` is a safe placeholder whose value Java supplies separately."
    if line.startswith("GROUP BY"):
        return "SQL: group matching rows so aggregate calculations, such as SUM, can be computed for each group."
    if line.startswith("ORDER BY"):
        return "SQL: choose the order of the rows returned to the application."
    if line.startswith("LIMIT"):
        return "SQL: cap how many rows the query returns."
    if "@" in line and line.endswith("{"):
        return "This annotation gives Spring metadata about the class or method that follows."
    if line == "}":
        if blocks:
            what = blocks.pop()
            return f"Close the `{what}` block that began above."
        return "Close the current Java code block."
    if line.startswith(".map(") or ".map(" in line:
        return "Transform each item in the stream into a new value."
    if ".toList()" in line:
        return "Collect the stream's results into a Java list."
    if "::" in line:
        return "Use a method reference: a short way to point to an existing method instead of writing a longer function."
    if line.endswith("{"):
        name = re.search(r"(?:class|record|if|try|switch|for|while)\s+(\w+)", line)
        blocks.append(name.group(1) if name else "method or control-flow")
        return "Open a code block. The statements inside belong to the class, method, or control structure declared here."
    if line.endswith(";"):
        if " = " in line:
            left, right = line[:-1].split(" = ", 1)
            variable = left.rsplit(" ", 1)[-1]
            return f"Set `{variable}` (declared as `{left.rsplit(' ', 1)[0]}`) to the value of `{right}`. The rest of this method uses `{variable}` for its named purpose."
        call = line[:-1]
        method = call.split("(", 1)[0]
        return f"Call `{method}` with the arguments shown on this line. In this method, that call performs the named update/action; the semicolon ends the instruction."
    if line.endswith(","):
        return "Continue the argument or field list; the next line supplies another item."
    if line.startswith("}"):
        return "Close a Java block or grouped expression opened earlier."
    if line.startswith(". ") or line.startswith("."):
        return "Continue the method-call chain above by configuring or calling another method."
    return f"This line is the Java fragment `{line}`. It supplies an argument or continuation to the method call/declaration immediately above; the exact value shown here is part of that operation."


def explain_xml_line(text):
    line = text.strip()
    if not line:
        return "Blank line: visually separates Maven settings."
    if line.startswith("<?xml"):
        return "Identify this file as XML and state the text encoding. XML is a structured format that uses named tags."
    if line.startswith("<!--"):
        return explain_comment(line.strip("<!-> "))
    if line.startswith("<") and not line.startswith("</"):
        tag = re.match(r"<([\w:.-]+)", line)
        name = tag.group(1) if tag else "setting"
        return f"Open or define the Maven XML `{name}` setting. Its contents or attributes configure the project."
    if line.startswith("</"):
        tag = re.match(r"</([\w:.-]+)", line)
        name = tag.group(1) if tag else "setting"
        return f"Close the `{name}` XML setting opened above."
    if ">" in line and "<" in line:
        tag = re.match(r"<([\w:.-]+)>(.*?)</", line)
        if tag:
            name, value = tag.groups()
            explanations = {
                "groupId": "The organization/project namespace used to identify this dependency or project.",
                "artifactId": "The name of the project or library Maven should use.",
                "version": "The version Maven should use.",
                "java.version": "The Java language/runtime version expected by this project.",
                "scope": "When this library is needed; `runtime` means it is needed while the application runs.",
                "description": "A human-readable description of this project.",
                "name": "A readable name for this project.",
                "modelVersion": "The Maven project-file format version.",
                "relativePath": "An empty relative parent path tells Maven to locate the parent from its repository rather than nearby files.",
            }
            why = explanations.get(name, "The value for this Maven setting.")
            return f"Set `{name}` to `{value}`. {why}"
    return "This line provides an XML attribute or value for the Maven setting around it."


def explain_properties_line(text):
    line = text.strip()
    if not line:
        return "Blank line: separates groups of backend settings."
    if line.startswith("#"):
        return explain_comment(line[1:].strip())
    key, _, value = line.partition("=")
    descriptions = {
        "spring.application.name": "Give this Spring Boot application its internal name.",
        "server.port": "Choose the network port where the API listens. 8080 is the local backend port used by the project.",
        "server.address": "Choose which network interfaces accept server connections. 0.0.0.0 means all available interfaces.",
        "spring.config.import": "Ask Spring to optionally read local .env-style settings from the listed locations.",
        "spring.datasource.url": "Tell Spring to use the private database connection URL supplied by the SUPABASE_DB_URL setting.",
        "spring.datasource.driver-class-name": "Name the PostgreSQL JDBC driver that lets Java communicate with PostgreSQL.",
        "spring.flyway.enabled": "Turn Flyway database migrations on or off; true means enabled.",
        "spring.flyway.baseline-on-migrate": "Allow Flyway to record a starting baseline when it finds a database that already contains objects.",
        "spring.flyway.baseline-version": "Set the baseline number. Version 0 leaves migration V1 eligible to run.",
    }
    return f"Set `{key}` to `{value}`. {descriptions.get(key, 'This is a Spring Boot application setting.') }"


def explain_json_line(text, path):
    line = text.strip()
    if not line:
        return "Blank line: separates JSON sections."
    if line in ("{", "}", "},", "[", " ]", "],"):
        return "JSON punctuation: opens or closes an object/list, or separates entries. It is structure, not executable application code."
    match = re.match(r'"([^"]+)"\s*:\s*(.*?)[,]?$' , line)
    if match:
        key, value = match.groups()
        meaning = {
            "name": "The package/project name recorded by npm.",
            "lockfileVersion": "The format version of npm's lock file.",
            "requires": "Whether npm should resolve the package requirements.",
            "packages": "The list of packages included in the lock file.",
            "dependencies": "The packages this project asks npm to install.",
            "maven": "The npm package named maven; this metadata is separate from the Java Maven build configured in pom.xml.",
            "version": "The exact version of the listed npm package.",
            "resolved": "The download address npm used for this package.",
            "integrity": "A checksum npm uses to check that the downloaded package matches the expected content.",
            "license": "The package's declared license.",
            "engines": "The runtime versions the package says it supports.",
            "node": "The minimum Node.js version accepted by that package.",
        }.get(key, "A metadata value used by npm.")
        return f"Set the JSON property `{key}` to `{value}`. {meaning}"
    return "This line is JSON punctuation or a nested package-name key that organizes the lock-file data."


SPECIFIC_FILE_LINE_EXPLANATIONS = {
    "backend/src/main/java/com/medifind/customer/CustomerNotificationController.java": {
        3: "Import the Java type that represents the reminder's scheduled calendar date and clock time before JSON sends it to React.",
        4: "Import the Java type used for database timestamps that include a time-zone offset, such as when the notification was created or read.",
        5: "Import `List` so this controller can return several notification records together.",
        7: "Import Spring's HTTP status names so this controller can answer a successful read request with `NO_CONTENT`.",
        8: "Import Spring's `JdbcTemplate`, which this controller uses to query and update the PostgreSQL notification table.",
        9: "Import the signed-in user's identity supplied by Spring Security for each protected notification request.",
        10: "Import the annotation that connects the notification-listing method to an HTTP GET request.",
        11: "Import the annotation that connects mark-as-read methods to HTTP PATCH requests.",
        12: "Import the annotation that reads a notification number from the URL, such as `/notifications/12/read`.",
        13: "Import the annotation used to give every route in this controller the `/api/customer/notifications` starting path.",
        14: "Import the annotation used to return HTTP 204 after a read-status update succeeds.",
        15: "Import the annotation that makes this class a Spring REST controller whose returned records become JSON.",
        17: "Register this class as a web controller so Spring can route browser/API requests to its methods.",
        18: "Give every notification route this shared starting URL; method annotations add paths such as `/read-all`.",
        19: "Declare the controller that reads a customer's notifications and changes their read status.",
        21: "Keep the configured PostgreSQL helper in this controller so its methods can send SQL queries.",
        22: "Keep the helper that converts the signed-in email into this customer's database id. That id scopes every query to the owner.",
        24: "This comment explains the two constructor dependencies: PostgreSQL access and signed-in customer lookup.",
        25: "Declare the constructor Spring calls when creating the notification controller and supplying its dependencies.",
        26: "Receive the helper that finds which customer owns the browser's signed-in session.",
        27: "Save Spring's database helper in this controller's field so its route methods can use it later.",
        28: "Save the customer-id lookup helper so each route can limit notifications to the signed-in customer.",
        29: "Finish the constructor; Spring now has a controller with its database and owner-lookup helpers.",
        31: "This comment describes that the next GET request returns both recent notification rows and their unread total.",
        32: "Connect the next method to `GET /api/customer/notifications`, which React calls to load the inbox.",
        33: "Handle the inbox request and return a `NotificationInbox` containing notification records and the unread count.",
        34: "Read the database id belonging to the user's verified session; all queries below use it as the ownership filter.",
        35: "Start a PostgreSQL query and map each returned notification row into a Java `NotificationSummary` record.",
        36: "Ask PostgreSQL for each alert's id, title, message, scheduled time, creation time, and read time.",
        37: "Read notification rows from the table created by Flyway migration V7.",
        38: "Return only rows whose `customer_id` matches the signed-in person; `?` is filled with `customerId` below.",
        39: "Show the newest-created notification first; use the row id to make ordering stable when creation times match.",
        40: "Limit the displayed inbox to the 100 most recently created notifications instead of loading the whole history.",
        41: "Finish the SQL and begin converting each result row into the response shape React expects.",
        42: "Copy this notification's database id into the `id` field sent to React.",
        43: "Copy the notification heading, such as `Dose reminder`, into the response.",
        44: "Copy the reminder message text into the response so the dashboard can show it.",
        45: "Read the planned Ghana calendar date and clock time as `LocalDateTime` for display in the inbox.",
        46: "Read the time PostgreSQL created the notification, including its time-zone offset.",
        47: "Read when the customer marked it as read; this value is null while it is still unread, then finish the owner-filtered query.",
        49: "Start a second SQL query to count every unread notification for this customer, including rows older than the 100 displayed items.",
        50: "Count matching database rows; PostgreSQL returns this total as a whole number.",
        51: "Use the same notification table used by the inbox query.",
        52: "Count only this customer's rows that have no `read_at` time, which means they are unread.",
        53: "Finish the count query, read the result as a Java `Long`, and bind the signed-in customer's id to `?`.",
        55: "Return both the recent notification list and the full unread count as one JSON response to React.",
        56: "Finish the inbox method after returning the customer's notification data.",
        58: "This comment explains that the next route changes a notification only if it belongs to this signed-in customer.",
        59: "Connect this method to `PATCH /api/customer/notifications/{notificationId}/read`.",
        60: "Return HTTP 204 after updating the notification; this success response intentionally contains no JSON body.",
        61: "Declare the method that marks one notification as read and receive its id from the URL.",
        62: "Receive the identity Spring Security verified for the request, so the method can enforce ownership.",
        63: "Find the signed-in customer's own database id before attempting the update.",
        64: "Start the PostgreSQL update that changes the chosen notification's read time.",
        65: "Change the matching notification row in the database.",
        66: "Set `read_at` to the current database time, marking this notification as read.",
        67: "Require the URL id and the signed-in customer's id to match, and update only unread rows; this prevents changing another customer's alert.",
        68: "Bind the URL notification id to the first `?` and the owner's customer id to the second `?`.",
        69: "Finish the one-notification update method after the owner-limited SQL command completes.",
        71: "This comment says the next operation marks every unread alert for this one customer as read.",
        72: "Connect this method to `PATCH /api/customer/notifications/read-all`.",
        73: "Return HTTP 204 after the bulk read-status update, with no response body.",
        74: "Declare the method React calls when the customer chooses `Mark all as read`.",
        75: "Find the signed-in customer's database id so the bulk update cannot affect anyone else.",
        76: "Start the SQL update for this customer's unread notifications.",
        77: "Change notification rows in PostgreSQL rather than only changing their appearance in React.",
        78: "Save the database's current time as the read time for each row matched below.",
        79: "Select only unread notifications owned by this customer; read notifications and other customers' rows stay unchanged.",
        80: "Bind the current customer's id to the SQL placeholder that limits the bulk update.",
        81: "Finish the mark-all method after changing this customer's unread notification rows.",
        83: "This comment explains that the following record is the data shape for one notification returned to React.",
        84: "Define a Java record that carries one notification's id, heading, message, scheduled time, created time, and read time.",
        85: "Declare the scheduled local time, time-zone-aware creation time, and nullable read time included in each notification response.",
        87: "This comment explains that the next record packages the recent rows together with their unread total.",
        88: "Define the JSON response shape: a list of notifications plus the total unread count shown by the dashboard navigation.",
        89: "Finish the controller class after defining the private notification routes and response records.",
    },
    "backend/src/main/java/com/medifind/customer/CustomerReminderNotificationScheduler.java": {
        3: "Import the Java date type used to decide which reminder start/end dates include today in Ghana.",
        4: "Import the Java clock-time type used to compare saved reminder times with the current Ghana time.",
        5: "Import the time-zone type so the scheduler uses Ghana's `Africa/Accra` clock, not the computer's default zone.",
        7: "Import the database helper used to run the SQL that creates due notification rows.",
        8: "Import Spring's scheduled-task annotation, which makes Spring call the method automatically at the configured times.",
        9: "Import the annotation that asks Spring to create this scheduler class when the backend starts.",
        11: "This comment states the scheduler's project job: turn due customer reminders into saved in-app alerts.",
        12: "Have Spring create one managed scheduler object so it can run the reminder check.",
        13: "Declare the class responsible for checking scheduled medicine reminders and saving notifications.",
        15: "Keep Ghana's time-zone setting in one named value used to calculate today's date and current time.",
        17: "Keep the PostgreSQL helper the scheduler needs to insert due notifications.",
        19: "This comment explains why Spring supplies database access to this scheduler.",
        20: "Declare the constructor Spring uses to provide this scheduler with database access.",
        21: "Save the supplied database helper so the scheduled method can run its SQL later.",
        24: "This comment says the following method runs every minute in Ghana time, without needing a customer to keep the page open.",
        25: "Schedule the method at second zero of every minute and interpret the schedule in Ghana time.",
        26: "Declare the automatic job that checks today's reminder times and inserts any due notifications.",
        27: "Calculate today's calendar date in Ghana; this date is compared with each reminder's start and end dates.",
        28: "Read the current clock time in Ghana so the database query can find reminders that are due.",
        29: "Remove seconds from the comparison time because saved reminder inputs use minute precision.",
        30: "Remove nanoseconds too, leaving a clock time aligned to the scheduled minute.",
        32: "This comment explains that missed times earlier today are added on the next run and will not be duplicated.",
        33: "Run one PostgreSQL insert statement to create notification rows for reminders that are due today.",
        34: "Add rows to the persistent notification table so customers can see due alerts later in the dashboard.",
        35: "Set the customer owner, the linked selected reminder time, and the date this alert is for.",
        36: "Also save the scheduled local time, notification heading, and message text.",
        37: "Start selecting notification values from the customer's saved reminder rows.",
        38: "Use the reminder-time row's id to tie this alert to the exact daily time that caused it.",
        39: "Save the current Ghana date as the date this occurrence of the reminder belongs to.",
        40: "Combine today's Ghana date with the saved reminder clock time to record when the reminder was due.",
        41: "Choose the notification heading based on whether this is a dose or refill reminder.",
        42: "Give dose reminders the short heading `Dose reminder`.",
        43: "Give refill reminders the short heading `Refill reminder`.",
        44: "Finish the heading choice before beginning the customer-facing message text.",
        45: "Choose a different plain-language message for a dose reminder and a refill reminder.",
        46: "Check the saved reminder type before writing the dose message.",
        47: "Build a message using the medicine name the customer entered; the system does not invent dosage instructions.",
        48: "Build the refill message using the medicine name saved in the customer's reminder.",
        49: "Finish the message choice before specifying where eligible reminder data comes from.",
        50: "Read the customer's id, reminder type, medicine name, dates, and active status from their reminder row.",
        51: "Join each reminder to all of its saved daily times.",
        52: "Match a time row to the reminder that owns it by their linked database ids.",
        53: "Pass today's date and current time as SQL parameters so PostgreSQL compares against Ghana's clock values.",
        54: "Skip reminders the customer has marked inactive.",
        55: "Include a reminder only on or after its selected start date.",
        56: "Begin checking the optional end date; a missing end date means the reminder has no set end yet.",
        57: "If an end date exists, include the reminder through that date, then stop creating future alerts.",
        58: "Select only saved times that have already arrived today; this also catches up earlier times if the backend started late.",
        59: "If this time for this reminder and date was already inserted, leave the existing notification unchanged instead of creating a duplicate.",
        60: "Bind today's Ghana date and the current minute to the query's two placeholders.",
        61: "Finish the scheduled check after PostgreSQL inserts any due notification rows.",
        62: "Finish the scheduler class that Spring calls automatically.",
    },
    "backend/src/main/java/com/medifind/MediFindApplication.java": {
        3: "Import Spring Boot's launcher, which starts the MediFind server from the `main` method.",
        4: "Import the annotation that lets Spring Boot find the app's controllers and configuration below this package.",
        5: "Import the annotation that activates methods scheduled to run automatically, including reminder checks.",
        7: "Mark this as the root Spring Boot application so component discovery starts from the `com.medifind` package.",
        8: "Enable Spring's timed jobs so the reminder notification scheduler can run once each minute.",
        9: "Declare the main MediFind application class that Spring Boot starts first.",
        11: "This comment explains that Java starts the Spring Boot server from the method below.",
        12: "Declare Java's required startup method; the Java runtime calls it when this application is launched.",
        13: "Start the MediFind application, embedded web server, database setup, and Spring-managed components.",
        14: "Finish the Java startup method after asking Spring Boot to run the application.",
        15: "Finish the MediFind application class.",
    },
    "backend/src/main/java/com/medifind/customer/CustomerReminderController.java": {
        3: "Place this controller in the customer package with the other signed-in dashboard features.",
        4: "Import the date type used for reminder start and optional end dates.",
        5: "Import the clock-time type used to validate and return each daily dose/refill time.",
        6: "Import the exception raised when a customer submits a time that Java cannot parse.",
        7: "Import a growable list for collecting parsed reminder times and returned reminder records.",
        8: "Import a set so the backend can detect duplicate times before saving them.",
        9: "Import the list type used in the dashboard request and response.",
        11: "Import HTTP status codes used when reminder details fail validation.",
        12: "Import Spring's SQL helper for reading reminders and writing their times to PostgreSQL.",
        13: "Import the signed-in identity so reminder changes can be connected to the requesting customer.",
        14: "Import transaction support so saving the reminder and all its times succeeds or rolls back together.",
        15: "Import the annotation for connecting reminder deletion to an HTTP DELETE route.",
        16: "Import the annotation for connecting reminder listing to an HTTP GET route.",
        17: "Import the annotation for connecting reminder creation to an HTTP POST route.",
        18: "Import the annotation for reading a reminder id from the delete URL.",
        19: "Import the annotation that converts the submitted JSON body into the request record.",
        20: "Import the shared URL-path annotation used by the reminder routes.",
        21: "Import the annotation used to return a success status with no response body after deletion.",
        22: "Import the annotation that registers this class as a JSON API controller.",
        23: "Import the exception used to stop an invalid request and send a clear HTTP error to React.",
        25: "Register this class with Spring as an API controller whose records are returned as JSON.",
        26: "Set `/api/customer/reminders` as the start of the list, create, and delete reminder URLs.",
        27: "Declare the controller that handles reminder requests for signed-in customers.",
        29: "Keep Spring's database helper so the controller can query reminder rows and save daily times.",
        30: "Keep the helper that finds the signed-in customer's database id, used to protect each customer's reminders.",
        32: "This comment explains that the GET route returns reminders belonging to the current signed-in customer.",
        33: "Declare the constructor Spring calls to connect this reminder controller to PostgreSQL and the customer-id helper.",
        34: "Receive the lookup helper that identifies the owner of the current signed-in session.",
        35: "Store Spring's configured database helper in the controller so the reminder routes can run SQL.",
        36: "Store the customer-id helper so every reminder query can be restricted to its owner.",
        37: "Finish constructing the reminder controller with both required helpers set.",
        40: "Connect the next method to GET `/api/customer/reminders`, which React calls to load saved schedules.",
        41: "Declare the route handler that returns reminder records for the verified browser session.",
        42: "Look up the signed-in customer's database id before reading any reminder rows.",
        43: "Start reading the customer's reminder records and map each database row into a Java response object.",
        44: "Select the reminder's id, medicine name, and Dose/Refill type from PostgreSQL.",
        45: "Also select the reminder's required start date, optional end date, and active flag.",
        46: "Read the main reminder details from the parent reminder table.",
        47: "Filter out every other customer's reminders by matching this row's customer id to the signed-in customer.",
        48: "Put the newest-starting reminders first, using the id to keep equal-date rows in a stable order.",
        49: "Finish the parent query and begin making one `ReminderSummary` for each saved reminder row.",
        50: "Copy this reminder's id into its response object.",
        51: "Copy the customer's medicine name into the response.",
        52: "Copy whether the schedule is for a Dose or a Refill.",
        53: "Initially put an empty time list here; the following loop loads the times linked to this reminder.",
        54: "Read the reminder's required starting calendar date from PostgreSQL.",
        55: "Read the optional ending calendar date; it becomes null if the customer did not choose one.",
        56: "Copy the active flag, finish mapping this database row, and bind the signed-in customer id to the SQL placeholder.",
        58: "Create the list that will hold final reminder responses after their separate time rows are loaded.",
        59: "Visit each parent reminder returned by the customer-only SQL query.",
        60: "Load the clock times linked to the current reminder's id.",
        61: "Add a complete response for the current reminder to the list being returned to React.",
        62: "Preserve the reminder id so this response still identifies the same database row.",
        63: "Preserve the medicine name the customer entered.",
        64: "Preserve whether this reminder is a Dose or Refill schedule.",
        65: "Attach the saved times from the child time table to this reminder response.",
        66: "Preserve the date the customer wants this reminder to start.",
        67: "Preserve the optional date this reminder ends.",
        68: "Preserve whether the database marks this reminder active, then finish adding the response.",
        70: "Return all of this customer's reminders, each with its time list, as the JSON body for the GET request.",
        73: "This comment explains that one saved reminder and every selected time are written together.",
        74: "Connect the next method to POST `/api/customer/reminders`, the URL React uses to save a new schedule.",
        75: "Make all inserts in this method one transaction so a failed time insert also rolls back the parent reminder.",
        76: "Declare the create route handler and receive the JSON reminder values in `AddReminderRequest`.",
        78: "Reject a missing or blank medicine name and a name longer than the database's 150-character limit.",
        79: "Trim outside spaces before checking the medicine name's length.",
        80: "Stop this request with HTTP 400 when the medicine name does not pass validation.",
        81: "Give React the specific reason the new reminder was rejected: the medicine name is missing or too long.",
        83: "Accept only the two reminder categories this form currently offers: Dose and Refill.",
        84: "Stop with HTTP 400 when a request contains any other reminder category.",
        85: "Explain which reminder types the customer may choose.",
        87: "Require a start date because a reminder without a start day cannot be scheduled correctly.",
        88: "Stop with HTTP 400 when the submitted start date is missing.",
        89: "Tell React that a start date must be selected before saving.",
        91: "Check the end date only when the customer supplied one; the end date is allowed to be optional.",
        92: "Reject an end date that comes before the selected start date.",
        93: "Stop with HTTP 400 when the date range is backward.",
        94: "Tell the customer the end date must be the same as or later than the start date.",
        97: "Validate and convert each time string from the form into a Java clock-time value before saving.",
        98: "Find the signed-in customer's database id so the inserted reminder belongs to that account.",
        99: "Insert the parent reminder row and ask PostgreSQL to return the new reminder id.",
        100: "Start inserting the customer, medicine, reminder type, and selected date range into the parent table.",
        101: "Choose which parent reminder columns receive the customer's information.",
        102: "Add the required start date and optional end date to the inserted reminder fields.",
        103: "Use five safe SQL placeholders; Java supplies their values separately in the same order.",
        104: "Ask PostgreSQL to send back the newly generated reminder id for linking the time rows.",
        105: "Finish the SQL and begin passing the result type and customer/medicine/type values to JdbcTemplate.",
        106: "Supply the start and end dates for the last two SQL placeholders and finish the insert call.",
        108: "Repeat the following insert once for every distinct daily time the customer chose.",
        109: "Start the SQL command that stores one time linked to the new parent reminder.",
        110: "Insert into the child table where each row represents one selected reminder time.",
        111: "Choose the link to the parent reminder and the actual clock-time column.",
        112: "Use one safe placeholder for the reminder id and another for this time value.",
        113: "Bind the new parent's id and the current time to the two placeholders, saving this time row.",
        116: "Build the response for the just-created schedule so React can display it without reloading the page.",
        117: "Return the database id generated for the new parent reminder.",
        118: "Return the trimmed medicine name that was stored.",
        119: "Return the selected Dose or Refill type.",
        120: "Return the validated times now saved in the child time table.",
        121: "Return the schedule's required starting date.",
        122: "Return its optional ending date.",
        123: "Mark this new reminder active in the response, then finish constructing the record.",
        126: "This comment summarizes the validation performed by the helper below before times reach PostgreSQL.",
        127: "Declare the helper that parses the submitted strings and returns valid, distinct Java clock times.",
        128: "Reject a missing list or an empty list; every saved reminder needs at least one time.",
        129: "Stop with HTTP 400 when no time was supplied.",
        130: "Tell React that the customer must add at least one daily time.",
        133: "Create an ordered list for the validated time values that will be stored and returned.",
        134: "Create a set used to detect a time that was already entered in this same request.",
        135: "Check each submitted time string one by one.",
        136: "Reserve a variable for the parsed clock time; the following try block assigns it.",
        137: "Begin parsing work that can fail if the submitted text is not a valid time.",
        138: "Convert a form value such as `08:00` into a Java `LocalTime` value.",
        139: "Catch both an invalid time string and a null time value so they become a clear customer error.",
        140: "Stop the request with HTTP 400 rather than saving an invalid schedule.",
        141: "Tell React that every time field must contain a valid clock time.",
        144: "Try adding this time to the set; `add` returns false when the same time is already there.",
        145: "Reject duplicate times with HTTP 400 instead of saving the same daily alert twice.",
        146: "Explain that each time in one schedule must be different.",
        148: "Add this validated, non-duplicate time to the list that will be saved and returned.",
        150: "Return all parsed unique times to the reminder creation method.",
        153: "This comment explains that the helper loads time rows for one reminder in clock order.",
        154: "Declare the helper that reads a reminder's saved times from PostgreSQL.",
        155: "Run a query and turn each returned database time into a Java `LocalTime` value.",
        156: "Select only the clock-time column from the reminder-time table.",
        157: "Read child rows from the table containing each reminder's daily times.",
        158: "Keep only times linked to the reminder id passed into this helper.",
        159: "Return the times earliest to latest so React receives a predictable display order.",
        160: "Convert each row's SQL time into Java's `LocalTime`, bind the requested reminder id, and return that list.",
        163: "This comment explains that deletion is limited to the signed-in customer's own reminder.",
        164: "Connect the deletion method to DELETE `/api/customer/reminders/{reminderId}`.",
        165: "Return HTTP 204 after a successful removal; the response intentionally has no body.",
        166: "Declare the method that removes one reminder, taking its id from the URL and the owner from the session.",
        167: "Find the signed-in customer's database id before attempting to delete anything.",
        168: "Start the owner-limited PostgreSQL delete command.",
        169: "Remove the parent reminder row; the database's `ON DELETE CASCADE` rule also removes its times and linked notifications.",
        170: "Require both the selected reminder id and the current customer's id to match before deleting.",
        171: "Bind the URL reminder id and authenticated customer's id to the two ownership-check placeholders.",
        174: "This comment says the next record is the Java/JSON shape of a saved reminder and its time list.",
        175: "Declare the response record and begin listing the values React receives for each saved reminder.",
        176: "Include all daily clock times and the required start date in the reminder response.",
        177: "Include the optional end date and whether this reminder is active, then finish the response record.",
        179: "This comment identifies the record that receives the JSON fields posted by the dashboard form.",
        180: "Declare the incoming request shape: medicine name, Dose/Refill type, and a list of time strings.",
        181: "Receive the required start date and optional end date, then finish the request record.",
        182: "Finish the reminder controller class.",
    },
    "backend/src/main/resources/db/migration/V7__add_customer_notifications.sql": {
        1: "This comment states that the new table stores alerts privately under the customer who owns the reminder.",
        2: "Create the table where MediFind saves each in-app notification; leave an existing table intact if V7 is reapplied manually.",
        3: "Give every notification its own automatically generated integer id, which becomes its primary key.",
        4: "Require each notification to belong to an existing customer, and remove that customer's notifications if the customer row is deleted.",
        5: "Add a required integer column that will point to the exact daily reminder-time row that caused this alert.",
        6: "Enforce that the reminder-time id exists; delete its notifications if that reminder-time row is removed.",
        7: "Store the Ghana calendar date for this occurrence so the same schedule can create one new notification each day.",
        8: "Store the local date and clock time when this reminder was due, so the inbox can show its scheduled time.",
        9: "Store a short heading such as `Dose reminder` or `Refill reminder`; require the heading for every row.",
        10: "Store the full message shown to the customer and require the message text.",
        11: "Record when the notification row was created; PostgreSQL fills in the current timestamp automatically.",
        12: "Keep the time the customer reads this alert; SQL NULL means it has not been read yet.",
        13: "Forbid a second notification for the same reminder-time row on the same date, even if the scheduler runs more than once.",
        14: "End the `CREATE TABLE` statement after all notification columns and rules have been declared.",
        16: "This comment explains that the next index helps load a customer's most recent notifications in order.",
        17: "Create a database index for quickly locating notifications by customer and creation time; leave it if it already exists.",
        18: "Put the customer id first for owner filtering, then creation time in descending order for newest-first display.",
        20: "This comment explains that the next index helps count only notifications the customer has not read.",
        21: "Create an index for a customer's unread-notification lookup; do not create it twice if it already exists.",
        22: "Index each customer's read timestamp so PostgreSQL can find that customer's unread rows efficiently.",
        23: "Keep this index only for unread rows, where `read_at` is NULL; read notifications do not take space in this partial index.",
    },
    "backend/src/main/resources/db/migration/V6__support_multiple_reminder_times.sql": {
        1: "This comment describes the purpose of V6: replace one text schedule with separate rows that can hold several daily times.",
        2: "Start changing the existing reminder table; Flyway runs this migration against reminders already saved in PostgreSQL.",
        3: "Add a column that stores `Dose` or `Refill` separately from its clock times.",
        5: "This comment explains that existing schedule text contains the reminder type, which the next update copies into the new column.",
        6: "Update every existing reminder row so old data still has its Dose/Refill type after the text schedule is replaced.",
        7: "Choose the value to store in `reminder_type` for each existing row.",
        8: "If the old schedule text begins with `Refill`, keep the reminder classified as a refill.",
        9: "Treat other old schedule labels as a dose reminder, which matches the previous form's two allowed choices.",
        10: "Finish the conditional value selection used to update the existing reminder rows.",
        12: "Continue altering the existing reminder table after its rows have been given a type.",
        13: "Require every reminder to have a type now that the old text field will be removed.",
        15: "Start adding a database rule to the existing reminder table.",
        16: "Name the rule so PostgreSQL rejects unexpected reminder types.",
        17: "Allow only the same two types supported by the dashboard form: Dose and Refill.",
        19: "This comment explains the new child table: a separate row will represent each daily time for one reminder.",
        20: "Create the table used to store one or more times for each medicine reminder.",
        21: "Give every saved time row its own generated id.",
        22: "Require each time row to identify the parent reminder it belongs to.",
        23: "Check that the parent reminder exists and remove its child times automatically if that reminder is deleted.",
        24: "Store the actual daily clock time and require it to be supplied.",
        25: "Prevent the same clock time from being saved twice for one reminder, while allowing it for a different reminder.",
        26: "Finish creating the reminder-time table and its database rules.",
        28: "This comment explains that V6 copies old single-time schedules before deleting their old text column.",
        29: "Start copying each existing reminder's single time into the new linked time table.",
        30: "Read the reminder id and extract a value such as `08:30` from the old text, then convert it to PostgreSQL TIME.",
        31: "Use existing reminder rows as the source of the values being copied.",
        32: "Copy only old schedules that actually contain a time in the expected hour-and-minute format.",
        33: "If the same reminder-time pair is already present, leave it unchanged instead of failing the migration.",
        35: "Begin removing the old single-string schedule after its type and time have been copied to structured fields.",
        36: "Delete the `dosage_schedule` text column because reminder type and each clock time now have dedicated columns/rows.",
    },
    "backend/src/main/java/com/medifind/auth/LoginController.java": {
        41: "Handle GET `/api/auth/csrf`; Spring supplies this browser session's token as the method argument.",
        47: "Declare the login handler and let Spring fill `request` from the JSON email/password sent by React.",
        53: "Ask Spring Security to check the submitted credentials, building the authentication input from this request's email and password below.",
        54: "Create an unauthenticated email/password token and pass it to `loginVerifier`; it is only trusted if verification succeeds.",
        56: "Rotate an existing browser session id after successful login to reduce session-fixation risk.",
        59: "Place the credentials Spring just verified into the new signed-in security context.",
        60: "Make the verified context current for the rest of this request so account lookup sees the signed-in identity.",
        61: "Save that signed-in identity in the server session so future frontend requests remain authenticated.",
        83: "Match a customer address to its profile id and return only the address marked as that customer's default.",
        86: "Finish the account SQL and convert the matched row into the response record, then bind the verified email to `?`.",
    },
    "backend/src/main/java/com/medifind/auth/RegisterController.java": {
        35: "Reject a missing, blank, or over-255-character email as part of registration form validation.",
        36: "Reject a missing, blank, or over-30-character phone number before writing the account.",
        37: "Require a password and reject one shorter than the team's 12-character minimum.",
        40: "Return this specific HTTP 400 message so the form can tell the user which registration details to check.",
        44: "Require both chosen map coordinates; registration cannot continue without the customer's default discovery location.",
        45: "Reject latitude outside the valid south/north range from -90 to 90 degrees.",
        46: "Reject longitude outside the valid west/east range from -180 to 180 degrees.",
        47: "Allow a blank optional GhanaPost GPS address, but reject one longer than the database's 50-character limit.",
        50: "Return the location/address validation message explaining the values required by this registration form.",
        58: "Count existing user rows with the same email or phone; the next line binds those two normalized values.",
        59: "Tell JdbcTemplate the count is an Integer and bind the cleaned email and phone to their SQL placeholders.",
        62: "Tell the frontend the email or phone is already in use instead of creating a duplicate customer.",
        75: "Finish linking the new user to the customer role, using the new user's id for the `?` placeholder.",
        82: "Translate a database uniqueness conflict into the same clear duplicate email/phone message as the earlier check.",
        104: "Finish saving the required Home address by binding the customer id, trimmed address, and optional GhanaPost GPS value.",
    },
    "backend/src/main/java/com/medifind/customer/CustomerAccountLookup.java": {
        24: "Search for the customer profile linked to the email Spring Security verified, and collect matching customer ids.",
        33: "Return HTTP 403 with this explanation when the signed-in account has no customer profile and cannot use customer routes.",
    },
    "backend/src/main/java/com/medifind/catalog/CatalogController.java": {
        41: "This SQL comment explains why the query selects a pharmacy's map position: the frontend needs it to open directions.",
        42: "This SQL comment reminds readers that PostGIS Y is latitude and X is longitude; the response keeps them in the correct fields.",
        48: "Join medicine inventory to its medicine row so the search can return medicine names and strengths.",
        50: "Join each inventory listing to its pharmacy so search results include the pharmacy's name and address.",
        52: "Join stock batches to the inventory listing so the result can total unexpired available quantities.",
        62: "End the medicine search SQL text so JdbcTemplate can execute it with the two search patterns below.",
        90: "Return the pharmacy's display name from the database row being selected.",
        91: "Return the pharmacy's street/area address for the search-result card.",
        92: "Return whether the database currently marks this pharmacy open.",
        93: "This SQL comment explains that map coordinates are included so the customer can navigate to the pharmacy.",
        101: "End the pharmacy search SQL text before it is sent to PostgreSQL.",
        116: "Declare the nearby-pharmacy API route method and begin listing the location and radius inputs it receives.",
        121: "Reject latitude or longitude outside valid map-coordinate ranges before PostGIS uses the point.",
        125: "Pass the customer's latitude, longitude, and safely limited distance to the nearby-pharmacy query.",
        135: "Declare the private query helper that searches pharmacies within one chosen radius.",
        136: "Receive the visitor's north/south coordinate for constructing the PostGIS search point.",
        137: "Receive the visitor's east/west coordinate for constructing the PostGIS search point.",
        138: "Receive the search distance in meters after the public route limits its allowed range.",
        141: "Begin a PostGIS common-table expression that turns the visitor's coordinates into one geography point.",
        145: "Finish defining the visitor's geography point before selecting nearby pharmacy data.",
        147: "Select the pharmacy's name to display on each nearby result card.",
        148: "Select the pharmacy's address to display under its name.",
        149: "Select the pharmacy's open/closed status for the result card.",
        150: "This SQL comment explains that the response needs the pharmacy's saved coordinates for its Navigate link.",
        160: "End the nearby-pharmacy SQL text before passing in map coordinates and radius.",
        175: "Declare the public nearby-medicine route and begin listing the visitor location/radius inputs.",
        180: "Validate the visitor coordinates before constructing a PostGIS point from them.",
        184: "Run the medicine query with the visitor's latitude, longitude, and approved search radius.",
        194: "Declare the private query helper that finds stocked medicines inside one radius.",
        195: "Receive the visitor's latitude so PostGIS can build its search point.",
        196: "Receive the visitor's longitude so PostGIS can build its search point.",
        197: "Receive the maximum search distance in meters for this query.",
        200: "Start a PostGIS common-table expression that builds the visitor's geography point.",
        204: "Start a second common-table expression that totals medicine units in unexpired positive-stock batches.",
        209: "Finish calculating available stock before joining it to medicine/pharmacy search rows.",
        218: "This SQL comment explains that pharmacy coordinates must be returned for the result's Navigate link.",
        221: "Include the total usable units calculated for this inventory listing, without returning its price.",
        225: "Match each inventory row to the medicine whose id it stores.",
        227: "Match the inventory row to the pharmacy offering that medicine.",
        229: "Attach the calculated unexpired stock total to the matching inventory listing.",
        237: "End the nearby-medicine SQL string before the coordinate and radius parameters are supplied.",
        290: "Finish the medicine search result record after declaring its stock count.",
        300: "Finish the pharmacy search result record after declaring its map coordinates.",
        311: "Finish the nearby-pharmacy result record after declaring distance in meters.",
        327: "Finish the nearby-medicine result record after declaring available stock and distance.",
    },
    "backend/src/main/java/com/medifind/config/SecurityConfig.java": {
        36: "Declare the Spring bean method that builds the `AuthenticationManager` used to verify login credentials.",
        37: "Receive the service that looks up a user's stored account details by email.",
        38: "Receive the password checker used to compare the submitted password with its saved hash.",
        41: "Give the authentication provider Spring's password encoder so login checks use the same hashing format as registration.",
        49: "Look up the user's saved email, password hash, and active flag when Spring receives login credentials.",
        50: "Query only the account fields needed to verify the password and whether the account is enabled.",
        53: "Bind the email supplied to Spring Security to the query placeholder and finish mapping matching accounts.",
        61: "Query all role names assigned to this user so Spring can authorize role-restricted requests.",
        76: "Finish the email-to-account lookup function supplied as the `UserDetailsService` implementation.",
        92: "Configure CSRF responses to use the `X-CSRF-TOKEN` header expected by the React request helper.",
        98: "Declare the bean method that builds Spring's rules for CORS, CSRF, sessions, public routes, and sign-out.",
        100: "Start applying the security settings to Spring's `HttpSecurity` configuration object.",
        105: "Allow Spring to create a server session only when a request needs one, such as after a successful sign-in.",
        108: "Allow public health, catalogue, CSRF, registration, and login routes without a prior session.",
        111: "Return HTTP 401 for protected API requests when the browser has no valid signed-in session.",
    },
    "backend/src/main/java/com/medifind/customer/CustomerCartController.java": {
        25: "Keep the helper that finds this customer's database id; the cart's customer rows are always owner-filtered.",
        44: "Declare the add-to-cart route and receive the requested medicine, pharmacy, and quantity from React.",
        49: "Return the reason an add request is rejected when the medicine, pharmacy, or positive quantity is missing.",
        54: "Check that the requested amount does not exceed current available stock before creating/updating a cart row.",
        60: "If this medicine is already in this cart, add the requested amount to its saved quantity.",
        62: "Check the combined quantity again so merging an existing cart item cannot exceed stock.",
        67: "Detect when this cart already contains this inventory listing instead of inserting a duplicate row.",
        68: "When a duplicate cart row exists, replace its quantity with the checked combined amount.",
        69: "Bind this active cart id, inventory id, and final quantity to the insert/update SQL placeholders.",
        77: "Declare the route that updates one cart item; its inventory id comes from the URL.",
        81: "Tell React that the updated cart quantity must be at least one unit.",
        86: "Confirm the newly requested quantity is still within the pharmacy's current stock.",
        89: "Change the quantity column on the selected cart-item row.",
        90: "Set the cart item's quantity to the value bound by Java.",
        92: "Bind the requested amount, inventory id, and this customer's cart id to the update statement.",
        93: "Refresh the cart's updated timestamp after its item quantity changes.",
        104: "Remove the selected medicine row from the active cart-item table.",
        109: "Close the nested owner-filtered cart lookup used by the DELETE query.",
        110: "Bind the inventory id and owner id so deletion affects only the signed-in customer's active cart.",
        115: "Search for the inventory row matching the requested medicine and pharmacy, and collect its database id.",
        129: "Tell React no add-to-cart action can continue because that medicine isn't listed at the chosen pharmacy.",
        139: "Reuse an existing active cart only for the same customer/pharmacy pair; closed carts are unaffected.",
        140: "If that active cart already exists, refresh its last-updated time instead of creating another cart.",
        142: "Read the active cart id returned by PostgreSQL and bind the current customer and pharmacy ids.",
        149: "Select the medicine id so the cart response tells React which medicine was saved.",
        156: "Select how many units of this medicine the customer currently has in the cart.",
        157: "Return available stock, using zero when the inventory query found no usable stock batches.",
        169: "Finish the lateral stock subquery and keep the cart row even when no matching stock row exists.",
        172: "Finish the cart query and start creating one response record for every saved item.",
        187: "Load this customer's cart and begin filtering it to the requested inventory id.",
        198: "Find active cart ids containing the selected inventory item for this customer.",
        214: "Look up the saved quantity for this inventory item in this particular cart.",
        234: "Finish the active-listing count query and bind the selected inventory row id.",
        237: "Tell the customer their selected medicine listing is no longer available for purchase.",
        244: "Finish summing unexpired, positive-quantity stock batches for this inventory id.",
        248: "Tell the customer to lower the quantity because it exceeds the pharmacy's current stock.",
    },
    "backend/src/main/java/com/medifind/customer/CustomerHistoryController.java": {
        17: "Keep the helper that finds the signed-in customer's database id for owner-filtered order and prescription history.",
        32: "Also read delivery progress, when present, and the order creation time for the history card.",
        39: "Finish the owner-filtered order query and begin mapping each row to an `OrderSummary` response.",
        44: "Convert the database order timestamp into Java's local date/time value, then finish the query for this customer.",
        57: "Finish the private prescription query and start creating one summary record per prescription.",
        61: "Convert the upload timestamp for display in the dashboard and finish filtering by the signed-in customer id.",
    },
    "backend/src/main/resources/db/migration/V4__add_test_medicines_and_pharmacies.sql": {
        23: "Set the medicine category foreign-key column from the category row matched below.",
        24: "Set the brand-name column using each fictional medicine's sample brand label.",
        25: "Set the generic-name column using each fictional medicine's active-ingredient label.",
        26: "Set the strength/form text column, such as `500 mg tablet`, for each sample medicine.",
        27: "Set whether each fictional test medicine is prescription-only.",
        28: "Set the catalogue active flag so these test rows can appear in public searches.",
        33: "Select the sample medicine's brand name for insertion into the shared catalogue.",
        34: "Select its generic/ingredient name for the medicine table.",
        35: "Select its displayed strength or form.",
        36: "Select its prescription-required flag from the temporary test list.",
        69: "Set the pharmacy's display name for each fictional Takoradi test record.",
        70: "Store the fake license label used later to match test inventory rows to this test pharmacy.",
        71: "Store the clearly labeled test address; it is not presented as a real business address.",
        72: "Store the PostGIS geography point used by nearby searches and map navigation.",
        73: "Set the sample pharmacy status to verified so public catalogue queries can return it during testing.",
        74: "Set the sample pharmacy's open/closed flag for test search cards.",
        78: "Name the first fictional test pharmacy as Takoradi Central.",
        79: "Assign its fake test license identifier; this key is used by later sample inventory rows.",
        80: "Use a label that clearly identifies this location as test data, not a real address.",
        83: "Mark this fictional test pharmacy verified so the existing public-search filter includes it.",
        87: "Name the second fictional test pharmacy as Takoradi East.",
        88: "Assign a different fake test license to distinguish the second location.",
        89: "Use the same explicit test-only address notice for the second sample location.",
        92: "Mark the second test pharmacy verified so nearby searches can return it.",
        104: "Use the matched catalogue medicine's database id for the pharmacy inventory row.",
        105: "Store this fictional price for the matched pharmacy/medicine pair; the public API still hides it before checkout.",
        147: "Create a clearly fake batch number from the inventory row id so each test stock batch is distinct.",
        148: "Give the pretend batch an expiry date 365 days after the migration runs.",
        149: "Give each fictional inventory batch 50 pretend units for testing stock and quantity displays.",
    },
}


def explain_line(path, text, previous, blocks, sql_state, line_number=None):
    specific_explanation = SPECIFIC_FILE_LINE_EXPLANATIONS.get(path, {}).get(line_number)
    if specific_explanation is not None:
        return specific_explanation
    if path.endswith(".java"):
        return explain_java_line(text, previous, path, blocks)
    if path.endswith(".sql"):
        return explain_sql_line(text, sql_state)
    if path.endswith(".xml"):
        return explain_xml_line(text)
    if path.endswith(".properties"):
        return explain_properties_line(text)
    if path.endswith(".json"):
        return explain_json_line(text, path)
    if path.endswith(".env.example"):
        line = text.strip()
        if not line or line.startswith("#"):
            return explain_comment(line.lstrip("# ")) if line else "Blank line separating settings."
        key, _, value = line.partition("=")
        if key == "SUPABASE_DB_URL":
            return "Set the database URL setting. The value is an example with placeholders, not a real password. Spring Boot reads this setting to connect to Supabase PostgreSQL."
        return f"Set the example environment value `{key}`."
    return "This line is part of the file's configuration or metadata."


GENERIC_EXPLANATION_PHRASES = (
    "This line is the Java fragment",
    "Continue the argument or field list",
    "with the arguments shown on this line",
    "performs the specific operation named by the method",
    "Declare a value that cannot be reassigned",
    "Declare a field or helper value used inside this class",
    "This line continues the SQL statement above",
)


def find_generic_explanations(path, source_lines):
    """Find boilerplate explanations that do not explain this source line's MediFind purpose."""
    generic_lines = []
    previous = ""
    sql_state = {}
    for number, source in enumerate(source_lines, 1):
        explanation = explain_line(path, source, previous, [], sql_state, number)
        if any(phrase in explanation for phrase in GENERIC_EXPLANATION_PHRASES):
            generic_lines.append(number)
        previous = source
    return generic_lines


def make_html(path, source_lines, is_redacted=False):
    rel = path.relative_to(ROOT).as_posix()
    name = path.name
    summary = SUMMARIES.get(rel, "Backend project file.")
    blocks = []
    sql_state = {}
    rows = []
    previous = ""
    for number, source in enumerate(source_lines, 1):
        explanation = explain_line(rel, source, previous, blocks, sql_state, number)
        rows.append(
            '<tr><td class="num">%d</td><td class="src"><pre>%s</pre></td><td class="why">%s</td></tr>'
            % (number, escape(source) if source else "&nbsp;", escape(explanation))
        )
        previous = source
    note = "<div class='notice'><strong>Redacted:</strong> This PDF does not contain the private source value. The real file was not opened. Its database URL and password must remain private. Use backend/.env.example to understand the setting's shape.</div>" if is_redacted else ""
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>{escape(name)} - MediFind line guide</title>
<style>
@page {{ size:A4; margin:12mm 12mm 14mm; }}
body {{ color:#24332a; font:9pt/1.35 Arial,sans-serif; margin:0; }}
header {{ border-bottom:1px solid #cad8cc; padding-bottom:6px; margin-bottom:14px; color:#54705d; }}
h1 {{ color:#183d27; font:700 22pt Arial,sans-serif; margin:12px 0 5px; }}
.path {{ color:#2f7047; font:8pt Consolas,monospace; overflow-wrap:anywhere; }}
.summary {{ font-size:10pt; margin:10px 0; }}
.notice {{ background:#fff3df; border-left:4px solid #b57522; padding:9px; margin:10px 0; }}
table {{ border-collapse:collapse; width:100%; table-layout:fixed; }}
thead {{ display:table-header-group; }}
th {{ background:#eaf2e9; color:#244b30; text-align:left; font-size:8pt; padding:5px; }}
td {{ border-bottom:1px solid #e1e8e1; vertical-align:top; padding:3px 5px; break-inside:avoid; }}
td.num {{ width:5%; text-align:right; color:#748176; font:7.5pt Consolas,monospace; }}
td.src {{ width:43%; }}
td.why {{ width:52%; font-size:8pt; }}
pre {{ white-space:pre-wrap; overflow-wrap:anywhere; margin:0; color:#174f32; font:7.2pt/1.3 Consolas,monospace; }}
tr {{ break-inside:avoid; }}
.small {{ color:#68796d; font-size:7.5pt; margin-top:12px; }}
</style></head><body>
<header><strong>MediFind · Backend source explanation</strong> · One source line at a time</header>
<h1>{escape(name)}</h1><div class="path">{escape(rel)}</div>
<p class="summary">{escape(summary)}</p>{note}
<p class="small">Each row shows the original line number, its source text, and a plain-language explanation. Blank lines are listed as layout separators. This guide explains the current file; it does not authorize changing project requirements.</p>
<table><thead><tr><th class="num">Line</th><th class="src">Source line</th><th class="why">What this line means</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
</body></html>'''


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    requested_names = set(sys.argv[1:])
    files = sorted(
        p for p in BACKEND.rglob("*")
        if p.is_file()
        and "target" not in p.parts
        and "node_modules" not in p.parts
        and (not requested_names or p.name in requested_names)
    )
    made = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        is_secret = path.name == ".env"
        if is_secret:
            # Never open the secret file; create a safe explanatory placeholder only.
            lines = ["# Private settings exist here; values redacted and original file not read.", "SUPABASE_DB_URL=[REDACTED - see backend/.env.example for a safe format example]"]
        else:
            lines = path.read_text(encoding="utf-8").splitlines()
        generic_lines = find_generic_explanations(rel, lines)
        if generic_lines:
            joined_lines = ", ".join(str(number) for number in generic_lines)
            raise ValueError(
                f"Add MediFind-specific explanations for {rel} lines {joined_lines} "
                "before generating its PDF."
            )
        html = make_html(path, lines, is_secret)
        temp_html = OUTPUT / ".temporary-guide.html"
        temp_html.write_text(html, encoding="utf-8")
        pdf = OUTPUT / f"{path.name}.pdf"
        profile = Path(tempfile.gettempdir()) / ("medifind-edge-" + uuid.uuid4().hex)
        subprocess.run([
            str(EDGE), "--headless", "--disable-gpu", "--no-sandbox",
            f"--user-data-dir={profile}", f"--print-to-pdf={pdf}",
            "--no-pdf-header-footer", temp_html.resolve().as_uri(),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        made.append((rel, pdf.name, pdf.stat().st_size))
        if profile.exists():
            import shutil
            shutil.rmtree(profile, ignore_errors=True)
    (OUTPUT / ".temporary-guide.html").unlink(missing_ok=True)
    for source, pdf, size in made:
        print(f"{source} -> {pdf} ({size:,} bytes)")
    print(f"Created {len(made)} PDFs in {OUTPUT}")


if __name__ == "__main__":
    main()
