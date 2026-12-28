"""The site with its rate limits lifted, for the browser tests and the ZAP scan. Never run it anywhere else.

python -m tests.open_server [port]
"""

import os
import sys

import uvicorn

from khanya import security
from khanya.app import create_app

if os.getenv("KHANYA_ENV") != "development":
    sys.exit("This is for tests only. Set KHANYA_ENV=development first.")
for limiter in security.LIMITS.values():
    limiter.limit = 10**9
uvicorn.run(create_app(), host="127.0.0.1", port=int((sys.argv + ["8100"])[1]), log_level="warning")
