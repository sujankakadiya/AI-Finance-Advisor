#!/usr/bin/env python3
"""
Server runner for local development and Render deployment.
"""
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def find_free_port(start_port=8000):
    """Find a free port starting from start_port."""
    for port in range(start_port, start_port + 10):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    return None


if __name__ == "__main__":
    os.environ["PYTHONPATH"] = str(Path(__file__).parent)

    env_port = os.getenv("PORT")
    if env_port:
        host = os.getenv("HOST", "0.0.0.0")
        port = int(env_port)
    else:
        host = os.getenv("HOST", "127.0.0.1")
        port = find_free_port(8000)
        if not port:
            print("❌ No available ports found between 8000-8009")
            sys.exit(1)

    try:
        import uvicorn

        print(f"🚀 Starting server on http://{host}:{port}")
        uvicorn.run("backend.main:app", host=host, port=port, reload=False)
    except ImportError as e:
        print(f"❌ Error: {e}")
        print("💡 Please install requirements: pip install -r requirements.txt")
    except KeyboardInterrupt:
        print("\n🛑 Server stopped.")
    except Exception as e:
        print(f"❌ Error: {e}")
