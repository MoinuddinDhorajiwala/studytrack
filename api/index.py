# Vercel Python Function entry point.
# The Flask application and all page routes live in the project-root main.py.
from main import app

# Vercel detects this exported Flask application as the serverless handler.
