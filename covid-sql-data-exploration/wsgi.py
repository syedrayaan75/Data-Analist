"""Production WSGI entrypoint for Railway / Gunicorn."""

from covid_eda.web import create_app

app = create_app(auto_init_seed=True)
