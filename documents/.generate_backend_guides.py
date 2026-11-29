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
    "backend/src/main/java/com/medifind/MediFindApplication.java": "The entry point that starts the Spring Boot server.",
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


def explain_line(path, text, previous, blocks, sql_state):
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


def make_html(path, source_lines, is_redacted=False):
    rel = path.relative_to(ROOT).as_posix()
    name = path.name
    summary = SUMMARIES.get(rel, "Backend project file.")
    blocks = []
    sql_state = {}
    rows = []
    previous = ""
    for number, source in enumerate(source_lines, 1):
        explanation = explain_line(rel, source, previous, blocks, sql_state)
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
