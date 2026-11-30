from pathlib import Path
import subprocess
import tempfile
import uuid


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "documents" / "09_MediFind_Multiple_Daily_Reminders_Beginners_Guide.pdf"
HTML_PATH = ROOT / "documents" / ".multiple-reminders-guide.html"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

html = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>MediFind multiple daily reminders</title>
<style>
@page { size:A4; margin:16mm 17mm; }
body { color:#26352b; font:10pt/1.5 Arial,sans-serif; }
h1,h2 { color:#19492d; }
h1 { font-size:25pt; line-height:1.15; margin:10px 0; }
h2 { font-size:15pt; margin:22px 0 7px; break-after:avoid; }
p { margin:7px 0; }
.eyebrow { color:#2f7047; font-weight:bold; letter-spacing:.08em; text-transform:uppercase; }
.lead { color:#53665a; font-size:12pt; }
.box { background:#eff5ef; border-left:4px solid #2f7047; margin:12px 0; padding:10px 13px; }
.step { break-inside:avoid; margin:10px 0; padding-left:31px; position:relative; }
.num { position:absolute; left:0; color:#2f7047; font-weight:bold; }
code, pre { background:#f3f5f3; font:9pt Consolas,monospace; }
pre { border:1px solid #dce5dc; padding:10px; white-space:pre-wrap; }
table { border-collapse:collapse; margin:10px 0; width:100%; }
th,td { border:1px solid #dce5dc; padding:7px; text-align:left; vertical-align:top; }
th { background:#eff5ef; color:#19492d; }
.small { color:#68776c; font-size:8.5pt; }
</style></head><body>
<p class="eyebrow">MediFind · Beginner guide 09</p>
<h1>One medicine, several reminder times</h1>
<p class="lead">This guide explains how a customer can save more than one daily dose time for the same medicine, for example 8:00 AM and 2:00 PM.</p>

<div class="box"><strong>What this feature does now:</strong> saves a reminder with one or more daily times and a date range in PostgreSQL. MediFind can also create a private in-app notification when a time is due. The next guide explains that delivery. Email, SMS, and browser push are not connected.</div>

<h2>What the customer does</h2>
<div class="step"><span class="num">1.</span>Open the dashboard's Reminders section and choose Dose or Refill.</div>
<div class="step"><span class="num">2.</span>Enter the medicine name, then choose the first daily time.</div>
<div class="step"><span class="num">3.</span>Select <b>Add another time</b> for every additional daily time. Each time has its own input and can be removed before saving. At least one time is required.</div>
<div class="step"><span class="num">4.</span>Choose a start date and, if known, an end date. The end date cannot be before the start date.</div>
<div class="step"><span class="num">5.</span>Submit the form. The page sends the medicine, reminder type, all selected times, and dates to the Java backend. After a successful response, the dashboard displays the saved schedule.</div>

<h2>How the browser sends the information</h2>
<p>The React page keeps the entered times in a list named <code>reminderTimes</code>. The API helper in <code>frontend/src/api.js</code> sends a POST request to <code>/api/customer/reminders</code>. POST means “send these new details to the server.” The request body is JSON, a text format for named data values:</p>
<pre>{
  "medicineName": "Example medicine",
  "reminderType": "Dose",
  "reminderTimes": ["08:00", "14:00"],
  "reminderStartDate": "2026-11-30",
  "reminderEndDate": null
}</pre>
<p>The two time strings are entries in one list. A null end date means the customer did not set an end date.</p>

<h2>What the Java backend does</h2>
<p><code>CustomerReminderController.java</code> receives this request. The URL path and POST method direct Spring Boot to its <code>addReminder</code> method. The controller:</p>
<ul>
<li>checks the medicine name, reminder type, dates, and times;</li>
<li>requires at least one time and rejects invalid or repeated times;</li>
<li>uses the signed-in session to find which customer owns the reminder;</li>
<li>saves one reminder row and then one linked time row for each selected time;</li>
<li>returns the saved reminder and its times so the page can show them.</li>
</ul>
<p>The save method uses a database transaction. A transaction groups database changes: if saving one of the times fails, PostgreSQL undoes the reminder and any times already saved, so the database does not keep half a schedule.</p>

<h2>How the database stores the schedule</h2>
<table><thead><tr><th>Table</th><th>What one row means</th><th>Example</th></tr></thead><tbody>
<tr><td><code>medication_reminder</code></td><td>The medicine, reminder type, customer, start date, and optional end date.</td><td>Example medicine · Dose · starts Nov 30</td></tr>
<tr><td><code>medication_reminder_time</code></td><td>One daily time connected to a reminder.</td><td>08:00, then a second row for 14:00</td></tr>
</tbody></table>
<p>The time table's <code>medication_reminder_id</code> connects each time to its parent reminder. A database rule prevents the same time being entered twice for one reminder. If a reminder is deleted, its linked time rows are deleted automatically.</p>

<h2>What Flyway migration V6 changes</h2>
<p>On the next backend startup, Flyway runs <code>V6__support_multiple_reminder_times.sql</code> once. Flyway is the tool that applies numbered database changes in order. V6 adds a reminder type column, creates the time table, copies the old single time from existing reminder text into that table, and then removes the old text column. Existing saved reminders keep their original time.</p>

<div class="box"><strong>Files to read:</strong> <code>CustomerDashboardPage.jsx</code> (form and display), <code>api.js</code> (HTTP request helper), <code>CustomerReminderController.java</code> (validation and database work), and <code>V6__support_multiple_reminder_times.sql</code> (database update). Their line-by-line backend PDFs are in <code>documents/backend/</code>.</div>
<p class="small">This schedule records the times entered by the customer. It does not verify a medicine label or replace instructions from a pharmacist or clinician. The in-app notification delivery flow is explained in guide 10.</p>
</body></html>'''

HTML_PATH.write_text(html, encoding="utf-8")
profile = Path(tempfile.gettempdir()) / ("medifind-edge-" + uuid.uuid4().hex)
subprocess.run([
    str(EDGE), "--headless", "--disable-gpu", "--no-sandbox",
    f"--user-data-dir={profile}", f"--print-to-pdf={OUTPUT}",
    "--no-pdf-header-footer", HTML_PATH.resolve().as_uri(),
], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
HTML_PATH.unlink(missing_ok=True)
if profile.exists():
    import shutil
    shutil.rmtree(profile, ignore_errors=True)
print(f"Created {OUTPUT} ({OUTPUT.stat().st_size:,} bytes)")
