"""python -m sewer [--port 8775] [--no-browser]: the sewer page on its own server."""
from sewer.web.server import main

if __name__ == "__main__":
    main()
