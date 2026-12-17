from sqlmodel import Session, select

from ..models import User


def get_or_create_google_user(
    session: Session, *, google_sub: str, email: str, name: str, admin_emails: list[str]
) -> User:
    """The account for this Google identity; created on the first sign-in.

    Google's "sub" identifies the person, not the e-mail: an address can change,
    the sub cannot. A new account gets is_admin when its e-mail is on the list.
    """
    user = session.exec(select(User).where(User.google_sub == google_sub)).first()
    if user is not None:
        return user

    user = User.model_validate(
        {
            "google_sub": google_sub,
            "email": email,
            "name": name,
            "is_admin": email.lower() in {admin.lower() for admin in admin_emails},
        }
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
