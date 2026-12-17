"""Brand settings (who is posting where). BRAND env picks brands/<name>.json; default jisu."""
import json, os
from pathlib import Path

KEY = os.environ.get('BRAND', 'jisu').strip() or 'jisu'
BRAND = json.loads(Path(f'brands/{KEY}.json').read_text())
