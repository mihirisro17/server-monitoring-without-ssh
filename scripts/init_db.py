import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app

app = create_app()
with app.app_context():
    pass
print('db initialized')
