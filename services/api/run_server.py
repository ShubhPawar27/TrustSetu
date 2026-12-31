"""Entry point to run FastAPI server with Windows-compatible asyncio event loop."""

import asyncio
import os
import sys

# On Windows, psycopg3 async requires SelectorEventLoop instead of ProactorEventLoop
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

src_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

import uvicorn

if __name__ == "__main__":
    config = uvicorn.Config(
        "trustsetu.main:app",
        host="0.0.0.0",
        port=8000,
        loop="none",
        log_level="info",
    )
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        server.run()
