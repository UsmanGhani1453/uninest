from app.core.config import Settings


def unsafe_settings(settings: Settings) -> list[str]:
    """Explain what is wrong with the settings for this environment, without repeating secret values."""
    problems = []
    if settings.ENVIRONMENT == "local":
        return problems
    if len(settings.JWT_SECRET) < 32 or settings.JWT_SECRET.startswith("replace-this"):
        problems.append("JWT_SECRET must be a random value of at least 32 characters.")
    if settings.SAFEPAY_PUBLIC_KEY or settings.SAFEPAY_SECRET_KEY:
        problems.append("Online payments only work in test mode, with pretend money. Remove the SAFEPAY keys.")
    if settings.ENVIRONMENT != "production":
        return problems

    if "localhost" in settings.MONGODB_URL or "127.0.0.1" in settings.MONGODB_URL:
        problems.append("MONGODB_URL still points to this computer.")
    if "<" in settings.MONGODB_URL:
        problems.append("MONGODB_URL still contains a placeholder such as <db_password>.")
    origins = settings.frontend_origins_list
    if not origins or not all(origin.startswith("https://") and origin.count("/") == 2 for origin in origins):
        problems.append("FRONTEND_ORIGINS must be the website's address, such as https://example.com.")
    elif not settings.frontend_url.startswith("https://"):
        problems.append("FRONTEND_URL must start with https://, or be left blank.")
    if settings.SMTP_SECURITY == "none":
        problems.append("SMTP_SECURITY must be starttls or ssl.")
    if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        problems.append("SMTP_USERNAME and SMTP_PASSWORD are needed to send email.")
    if "uninest.example" in settings.EMAIL_FROM:
        problems.append("EMAIL_FROM must be the address you verified with your email provider.")
    if settings.SERVERLESS and len(settings.CRON_SECRET) < 16:
        problems.append("CRON_SECRET must be a random value of at least 16 characters.")
    return problems


def check_settings(settings: Settings) -> None:
    problems = unsafe_settings(settings)
    if problems:
        raise RuntimeError("UniNest can't start with these settings:\n- " + "\n- ".join(problems))
