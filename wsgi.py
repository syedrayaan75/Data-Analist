"""Production WSGI entrypoint for Gunicorn, Render, and Railway."""

from bookmyshow.web import create_app

app = create_app(auto_init_seed=True)
