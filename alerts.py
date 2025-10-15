import smtplib
from email.message import EmailMessage
import json

def send_email(smtp_host, smtp_port, smtp_user, smtp_pass, to_email, subject, body):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.set_content(body)
    # TLS
    with smtplib.SMTP(smtp_host, smtp_port) as s:
        s.starttls()
        s.login(smtp_user, smtp_pass)
        s.send_message(msg)

def check_and_alert(forecasts, thresholds, smtp_config):
    """
    forecasts: dict with keys like 'cpu', 'memory', 'disk', 'network' each containing forecast frames or predictions
    thresholds: dict with percentage thresholds e.g. {'cpu':85, 'memory':90, 'disk':90}
    smtp_config: dict with smtp_host, smtp_port, smtp_user, smtp_pass, to_email
    """
    alerts = []
    # CPU & memory & network: check top predicted yhat if > threshold
    for k in ['cpu','memory','network']:
        fc = forecasts.get(k)
        if fc is None:
            continue
        # fc expected to be DataFrame-like with yhat column
        try:
            max_pred = fc['yhat'].max()
            if max_pred >= thresholds.get(k, 1000):
                alerts.append(f"{k.upper()} forecast peak {max_pred:.2f} exceeds threshold {thresholds[k]}")
        except Exception:
            continue

    # disk: fc could be dict with predicted_full_date
    disk_fc = forecasts.get('disk')
    if isinstance(disk_fc, dict) and disk_fc.get('predicted_full_date'):
        # check days_needed
        if 'days_needed' in disk_fc and disk_fc['days_needed'] <= thresholds.get('disk_warning_days', 30):
            alerts.append(f"Disk predicted to reach threshold in {disk_fc['days_needed']:.1f} days (by {disk_fc['predicted_full_date']})")

    # send email if any alerts and smtp_config present
    if alerts and smtp_config:
        subj = "Capacity Advisor: Forecast Alerts"
        body = "The following forecast alerts were generated:\n\n" + "\n".join(alerts)
        send_email(
            smtp_config['smtp_host'],
            smtp_config['smtp_port'],
            smtp_config['smtp_user'],
            smtp_config['smtp_pass'],
            smtp_config['to_email'],
            subj,
            body
        )
    return alerts
