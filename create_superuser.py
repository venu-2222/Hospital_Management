"""
Idempotent superuser creation script for deployment.
Run with: python create_superuser.py
Reads credentials from environment variables:
    ADMIN_USERNAME, ADMIN_EMAIL, ADMIN_PASSWORD
"""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

User = get_user_model()

username = os.environ.get("ADMIN_USERNAME", "admin")
email = os.environ.get("ADMIN_EMAIL", "admin@hospital.com")
password = os.environ.get("ADMIN_PASSWORD", "admin123")

if not User.objects.filter(username=username).exists():
    User.objects.create_superuser(username=username, email=email, password=password)
    print(f"Superuser '{username}' created.")
else:
    print(f"Superuser '{username}' already exists. Skipping.")
