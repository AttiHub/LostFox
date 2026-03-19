import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app, render_template_string
from config.settings import SMTP_HOST, SMTP_PORT, SMTP_USE_TLS


def send_password_reset_email(to_email, display_name, reset_url):
    subject = "Meridian Platform - Password Reset"
    body = """
    <html>
    <body>
    <p>Hello %(name)s,</p>
    <p>A password reset was requested for your Meridian account.</p>
    <p>Click here to reset: <a href="%(url)s">%(url)s</a></p>
    <p>This link expires in 24 hours.</p>
    <p>- Meridian Platform</p>
    </body>
    </html>
    """ % {"name": display_name, "url": reset_url}

    _send_email(to_email, subject, body)


def send_ticket_notification(to_email, ticket_id, title, action, actor_name):
    subject = "[%s] %s - %s" % (ticket_id, title, action)
    body = """
    <html>
    <body>
    <p>Ticket <strong>%s</strong> was %s by %s.</p>
    <p>Title: %s</p>
    <p><a href="https://meridian.calloway-hughes.local/tickets/%s">View Ticket</a></p>
    </body>
    </html>
    """ % (ticket_id, action, actor_name, title, ticket_id)

    _send_email(to_email, subject, body)


def send_alert(to_email, alert_type, details):
    subject = "[ALERT] %s" % alert_type
    body = render_template_string(
        "<html><body><h2>Security Alert: {{ alert_type }}</h2>"
        "<p>{{ details }}</p>"
        "<p>Please investigate immediately.</p></body></html>",
        alert_type=alert_type,
        details=details,
    )
    _send_email(to_email, subject, body)


def _send_email(to_addr, subject, html_body, from_addr="meridian@calloway-hughes.local"):
    msg = MIMEMultipart("alternative")
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    try:
        smtp = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10)
        if SMTP_USE_TLS:
            smtp.starttls()
        smtp.send_message(msg)
        smtp.quit()
    except Exception as e:
        current_app.logger.error("Failed to send email to %s: %s", to_addr, str(e))
