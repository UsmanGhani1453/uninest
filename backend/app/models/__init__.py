from app.models.user import User
from app.models.listing import Listing
from app.models.booking import Booking
from app.models.review import Review
from app.models.notification import Notification
from app.models.password_reset import PasswordReset
from app.models.email_confirmation import EmailConfirmation
from app.models.stored_image import StoredImage
from app.models.attempt_count import AttemptCount

DOCUMENT_MODELS = [
    User, Listing, Booking, Review, Notification, PasswordReset, EmailConfirmation, StoredImage, AttemptCount,
]

__all__ = [
    "User", "Listing", "Booking", "Review", "Notification", "PasswordReset", "EmailConfirmation",
    "StoredImage", "AttemptCount", "DOCUMENT_MODELS",
]
