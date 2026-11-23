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
    "backend/src/main/java/com/medifind/config/SecurityConfig.java": "Spring Security rules for password checking, roles, sessions, CSRF, public routes, and sign-out.",
    "backend/src/main/java/com/medifind/config/WebConfig.java": "Browser cross-origin rules that allow the local React development server to call the Java API.",
    "backend/src/main/java/com/medifind/health/HealthController.java": "API status route and database connection check route.",
    "backend/src/main/resources/application.properties": "Spring Boot settings such as server port, private database URL name, and Flyway behavior.",
    "backend/src/main/resources/db/migration/V1__create_initial_schema.sql": "First Flyway migration: creates the database's initial tables, relationships, location support, and indexes.",
    "backend/src/main/resources/db/migration/V2__prepare_customer_accounts.sql": "Second Flyway migration: adds the customer role and prevents email duplicates that differ only by letter case.",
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
        return "Give a database rule a readable name. The rest of this line or the next lines define what the rule checks."
    if line == ");" or line == ");":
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
    if re.match(r"[a-zA-Z_][\w]*\s+[A-Z][A-Z0-9_]*(\(|\s|,|$)", line):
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
        return f"Declare `{name}` in the `{state.get('table', 'current')}` table. {purpose} Its SQL type and rules are `{details}`."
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
        java_types = {"Int": "integer", "Long": "long whole number", "String": "text", "Boolean": "true/false value", "BigDecimal": "precise decimal", "Double": "decimal number", "Object": "object"}
        meaning = meanings.get(column, f"the `{column}` column returned by this SQL query")
        return f"Read `{column}` from the current PostgreSQL row as a Java {java_types[getter]}. This argument supplies {meaning} to the response record being built."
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
    if line.startswith("@RequestBody"):
        return "Tell Spring to read the request's JSON body and convert it into the Java value that follows."
    if line.startswith("@RequestParam"):
        return "Tell Spring to read this value from the URL query parameters."
    if line.startswith("@Transactional"):
        return "Run this method's database changes as one transaction: if a step fails, the group of changes can be rolled back together."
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
        return f"Declare the `{method_name}` method. Its return type tells what value it gives back, and the parentheses list information it receives."
    if line.startswith("private ") and "(" in line and ("{" in line or line.endswith("{")):
        method = re.search(r"\b(\w+)\s*\(", line)
        method_name = method.group(1) if method else "helper"
        return f"Declare a private helper method named `{method_name}`. Private means other classes cannot call it directly."
    record_field = re.match(r"(Integer|String|Double|Boolean|Long|BigDecimal)\s+(\w+),?", line)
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
        "return null;": "Tell the caller that there is no current account value to return."
    }
    if line in specific_returns:
        return specific_returns[line]
    specific_lines = {
        "String searchTerm = makeSearchTerm(query);": "Take the text from the URL's `query` parameter, trim its outside spaces, and cap it at 100 characters using the helper below.",
        "Integer existingAccounts = jdbcTemplate.queryForObject(": "Ask PostgreSQL to count users with a matching email or phone number. The returned count decides whether registration should be rejected as a duplicate.",
        "Integer userId = jdbcTemplate.queryForObject(\"\"\"": "Insert the new user row, then use PostgreSQL's `RETURNING id` result to save the new account id for the customer, role, address, and response steps.",
        "Integer customerId = jdbcTemplate.queryForObject(": "Look up the customer-profile id linked to the new user id so the Home address can be attached to the correct customer.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Wrap the words in SQL `%` wildcards. PostgreSQL's `ILIKE` will then find brand or generic names containing those words, ignoring upper/lowercase.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Wrap the words in SQL `%` wildcards. PostgreSQL's `ILIKE` will then find brand or generic names containing those words, ignoring upper/lowercase.",
        "int safeRadius = Math.max(100, Math.min(radiusMeters, 25000));": "Clamp the radius to 100–25,000 metres so a caller cannot request a negative/tiny distance or an unbounded search.",
        "String fullName = request.fullName().trim();": "Remove spaces at the start and end of the submitted name before saving it.",
        "String email = request.email().trim().toLowerCase(Locale.ROOT);": "Remove outside spaces and lowercase the submitted email in a locale-independent way before checking duplicates and saving it.",
        "String phone = request.phone().trim();": "Remove outside spaces from the phone number before duplicate checking and saving.",
        "Authentication authentication = authenticationManager.authenticate(": "Ask Spring Security to verify the submitted email and password against the saved user and password hash. If they do not match, Spring throws an authentication error.",
        "SecurityContext context = SecurityContextHolder.createEmptyContext();": "Create an empty holder for the identity Spring has just verified; the next lines place that identity in it and save it to the browser session.",
        "List<AccountLogin> accounts = jdbcTemplate.query(": "Search the users table by email and convert each matching row into an AccountLogin containing its saved email, password hash, and active status.",
        "List<String> roles = jdbcTemplate.queryForList(\"\"\"": "Query the role tables for every role attached to this account. The resulting list becomes the account's Spring Security permissions.",
        "String searchPattern = \"%\" + searchTerm + \"%\";": "Put SQL wildcard percent signs around the user's words. This lets ILIKE find those words anywhere inside a medicine or pharmacy name.",
        "List<NearbyPharmacyResult> nearbyPharmacies = queryNearbyPharmacies(": "Run the first nearby-pharmacy SQL search using the validated customer coordinates and the safely limited radius.",
        "List<NearbyMedicineResult> nearbyMedicines = queryNearbyMedicines(": "Run the first nearby-medicine SQL search using the validated customer coordinates and the safely limited radius.",
        "Integer existingAccounts = jdbcTemplate.queryForObject(": "Ask PostgreSQL to count users with this email or phone. The count is used immediately below to reject duplicate registration.",
        "Integer userId = jdbcTemplate.queryForObject(\"\"\"": "Insert the new user row and capture its generated id using PostgreSQL's `RETURNING id` clause. The id is then used for the customer, role, and address rows.",
        "Integer customerId = jdbcTemplate.queryForObject(": "Find the customer-profile id linked to this new user so the address is saved under the correct customer.",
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
        "jdbcTemplate.queryForObject(\"SELECT 1\", Integer.class);": "Send the tiny SQL query `SELECT 1` to PostgreSQL. If it succeeds, Java could connect and the endpoint can report the database as connected.",
        "String email = request.email().trim().toLowerCase(Locale.ROOT);": "Normalize the email so `Name@example.com` and `name@example.com` are treated consistently during lookup.",
    }
    if line in specific_lines:
        return specific_lines[line]
    if line.startswith("return jdbcTemplate.query("):
        return "Run this controller's SQL against PostgreSQL, turn every returned row into the result record described below, and return that list to the browser as JSON."
    if line.startswith("return jdbcTemplate.queryForObject("):
        return "Run this SQL and return its single mapped result. In this method the result is the matching customer's id, profile, or coordinate values."
    if ".map(role -> \"ROLE_\" + role.toUpperCase())" in line:
        return "Convert each stored role such as `customer` into Spring Security's authority form such as `ROLE_CUSTOMER` so access rules can compare it."
    if line.startswith("jdbcTemplate.update(\"INSERT INTO customer (user_id)"):
        return "Create the customer-profile row linked to the new user account. The `?` is replaced with the new user's id, not pasted into the SQL text."
    if line.startswith("saveDefaultAddress(userId, request)"):
        return "Call the helper that saves the required Home address and GPS point for the new customer."
    if line.startswith("passwordEncoder.encode(request.password())"):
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
    }
    if line in sql_line_meanings:
        return sql_line_meanings[line]
    if line.startswith("if ") or line.startswith("if("):
        return "Check the condition in parentheses. The indented block runs only when that condition is true."
    if line.startswith("else if"):
        return "If the earlier condition was false, check this next condition."
    if line == "else {":
        return "Begin the alternative block used when the previous `if` condition was false."
    if line.startswith("try {"):
        return "Begin a block of work that may fail; a matching catch block below handles a specific failure."
    if line.startswith("catch ("):
        return "Begin handling the named type of error if it happened in the preceding try block."
    if line.startswith("return "):
        return "Return the value or result from this method to the code that called it."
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
            return "Assign the result on the right to the variable on the left. The semicolon ends this Java statement."
        return "Complete this Java instruction. The semicolon marks the end of the statement."
    if line.endswith(","):
        return "Continue the argument or field list; the next line supplies another item."
    if line.startswith("}"):
        return "Close a Java block or grouped expression opened earlier."
    if line.startswith(". ") or line.startswith("."):
        return "Continue the method-call chain above by configuring or calling another method."
    return "This line continues the Java declaration or expression above. Read it with the neighboring lines to understand the complete instruction."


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
