"""python -m launcher [--no-browser]: the start page on its own server."""
import sys

from launcher.server import main

main(sys.argv[1:])
