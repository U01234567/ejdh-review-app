"""python manage.py criteria_doc: write docs/criteria.md from criteria.toml (a test checks it is up to date)."""

from django.conf import settings
from django.core.management.base import BaseCommand

from review import criteria


class Command(BaseCommand):
    help = "Write docs/criteria.md from criteria.toml."

    def handle(self, *args, **options):
        data = criteria.load(settings.BASE_DIR / "criteria.toml")
        target = settings.BASE_DIR / "docs" / "criteria.md"
        target.write_text(criteria.as_markdown(data), encoding="utf-8")
        self.stdout.write(f"Wrote {target.relative_to(settings.BASE_DIR)}")
