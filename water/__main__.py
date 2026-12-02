"""python -m water [--port 8776] [--no-browser]: the water page on its own server."""
from water.web.server import main

if __name__ == "__main__":
    main()
