import os
import sys
from pathlib import Path

# Make "import app..." work when running pytest from the backend folder
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Tests must never call real APIs or download the model
os.environ["MATCHER_MODE"] = "simple"
for key in ("JSEARCH_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY", "GREENHOUSE_COMPANIES", "LEVER_COMPANIES"):
    os.environ[key] = ""

FIXTURES = Path(__file__).resolve().parent / "fixtures"
