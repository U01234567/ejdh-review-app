"""Values every template gets: the app's version, the journal and the brand colours."""

from django.conf import settings

from review.settings_files import load_brand, load_review


def app(request) -> dict:
    return {
        "app_version": settings.APP_VERSION,
        "repository_url": settings.REPOSITORY_URL,
        "journal": load_review()["journal"],
        "brand": load_brand(),
        "logo_svg": logo_svg(),
    }


def logo_svg() -> str:
    """The logo's SVG markup, without the XML declaration, so it can sit inside the page."""
    text = (settings.BASE_DIR / "brand" / "logo-only-ejdh.svg").read_text(encoding="utf-8")
    return text[text.index("<svg"):]
