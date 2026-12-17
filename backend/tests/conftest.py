"""Test setup. Runs before any test file imports the app.

Real environment variables win over backend/.env, so setting them here makes every
test run the same way on every laptop: mock data, real clock, a throwaway database.
"""
import os
import tempfile
from pathlib import Path

os.environ["DATA_MODE"] = "mock"
os.environ["DEMO_CLOCK"] = ""  # tests that need a fixed time pass it in explicitly
os.environ["ALLOW_REAL_ORDERS"] = "false"
os.environ["DB_FILE"] = str(Path(tempfile.gettempdir()) / "squadsync_test.db")
