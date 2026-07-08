release: python manage.py migrate && python create_superuser.py
web: gunicorn myproject.wsgi:application --log-file -
