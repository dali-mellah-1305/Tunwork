# -*- coding: utf-8 -*-
"""
QuickHire TtjoB - Application principale (Multi-Scraper)
Lancement : python app.py
"""
import os
import sys
import io

# Force UTF-8 output to avoid UnicodeEncodeError on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dashboard.interface import create_app
from dashboard.theme import get_theme, CSS

if __name__ == "__main__":
    print("=" * 60)
    print("  QuickHire TtjoB - Intelligence Dashboard")
    print("=" * 60)
    print("  Sources   : Keejob + TunisieTravail")
    print("  Interface : http://127.0.0.1:7861")
    print("=" * 60)
    app = create_app()
    app.launch(server_name="0.0.0.0", server_port=7861, theme=get_theme(), css=CSS)
