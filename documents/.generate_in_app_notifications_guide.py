from pathlib import Path
import subprocess
import tempfile
import uuid


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "documents" / "10_MediFind_InApp_Reminder_Notifications_Beginners_Guide.pdf"
HTML_PATH = ROOT / "documents" / ".in-app-notifications-guide.html"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

html = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>MediFind in-app reminder notifications</title>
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
<p class="eyebrow">MediFind · Beginner guide 10</p>
<h1>In-app reminder notifications</h1>
<p class="lead">This guide follows a saved medicine schedule from its due time to the Notifications section in the customer dashboard.</p>

<div class="box"><strong>In-app notification</strong> means an alert saved inside the MediFind account and shown on the dashboard. It is not an operating-system pop-up. Email, SMS, and browser push are separate channels and are not connected.</div>

<h2>What happens</h2>
<div class="step"><span class="num">1.</span>The customer creates a reminder with a start date, optional end date, and one or more daily times. Guide 09 explains this form and how the times are stored.</div>
<div class="step"><span class="num">2.</span>Spring Boot runs a scheduled check once a minute using Ghana time (<code>Africa/Accra</code>). It finds active reminders whose date range includes today and whose selected time has arrived.</div>
<div class="step"><span class="num">3.</span>The Java scheduler saves a notification row in PostgreSQL. A database uniqueness rule allows only one notification for each selected reminder time on one date, even if the scheduler checks that time again.</div>
<div class="step"><span class="num">4.</span>The signed-in dashboard loads recent notifications and the unread count. While the dashboard stays open, React checks for updates every minute.</div>
<div class="step"><span class="num">5.</span>The customer can mark one notification or all notifications as read. The Java API updates only notifications belonging to that signed-in customer.</div>

<h2>Backend files</h2>
<table><thead><tr><th>File</th><th>Its job</th></tr></thead><tbody>
<tr><td><code>MediFindApplication.java</code></td><td><code>@EnableScheduling</code> tells Spring Boot to run methods marked for scheduled work.</td></tr>
<tr><td><code>CustomerReminderNotificationScheduler.java</code></td><td>Runs the due-time SQL each minute, observes reminder start/end dates, and inserts today's alert once.</td></tr>
<tr><td><code>CustomerNotificationController.java</code></td><td>Provides the signed-in routes to list notifications and mark one or all as read.</td></tr>
<tr><td><code>V7__add_customer_notifications.sql</code></td><td>Creates the notification table and indexes used to look up a customer's recent notifications and unread count.</td></tr>
</tbody></table>

<h2>Database safety</h2>
<p>Each notification stores its owner, the reminder time that caused it, the date it was due, a title, a short message, and whether it has been read. Its reminder-time link is removed automatically if the reminder is deleted. The unique pair of reminder-time ID and scheduled date prevents duplicate alerts for the same daily time.</p>
<p>Every list and read-change request checks the signed-in customer's database ID. A customer cannot list or mark another customer's notification through these routes. The API uses the existing session cookie and CSRF protection for PATCH requests.</p>

<h2>Dashboard behavior</h2>
<p>The new Notifications navigation item shows an unread count. The section shows up to the 100 most recent notifications, while the count includes all unread notification rows. Unread items have a highlighted background. Marking an item as read removes its unread count and updates the screen.</p>

<div class="box"><strong>Important limitation:</strong> the backend must be running to check schedules and create notifications. If a due time passes while the backend is stopped, the next scheduler run can save that missed time for today. The notification will appear when the customer opens the dashboard again. The dashboard refreshes once per minute while it is open; it does not ring or display a phone-level alert.</div>
<p class="small">The text reminds the customer about the schedule they entered. It does not decide a dose or replace directions from a pharmacist or clinician.</p>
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
