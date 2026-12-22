"""Production WSGI entry point. Use a fresh, configured database."""
from portal import application, init
init()
