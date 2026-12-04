"""python manage.py review: open the app in your browser, on this computer only."""

import threading
import webbrowser

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from review.settings_files import projects_dir


class Command(BaseCommand):
    """python manage.py review [--port 8765]"""

    help = "Open the EJDH Review App in your browser (this computer only)."

    def add_arguments(self, parser):
        """--port changes the port, when 8765 is taken."""
        parser.add_argument("--port", type=int, default=8765)

    def handle(self, *args, port, **options):
        """Make sure projects/ exists, then serve the app on 127.0.0.1 and open it in the browser."""
        projects_dir().mkdir(parents=True, exist_ok=True)
        url = f"http://127.0.0.1:{port}/"
        self.stdout.write(f"EJDH Review App (v{settings.APP_VERSION}): {url}  (Ctrl+C stops it)")
        threading.Timer(1.5, webbrowser.open, [url]).start()
        call_command("runserver", f"127.0.0.1:{port}", use_reloader=False)
