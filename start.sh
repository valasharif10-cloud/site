#!/bin/sh
set -e

# First deploy: copy seed images into the Volume (never overwrites existing files)
if [ -n "$MEDIA_ROOT" ] && [ -d seed_media ]; then
  mkdir -p "$MEDIA_ROOT"
  cp -rn seed_media/. "$MEDIA_ROOT"/
fi

python manage.py collectstatic --noinput
python manage.py migrate --noinput

# First deploy: load initial data (categories, products, admin user) only if DB is empty
python manage.py shell -c "
from product.models import Product
from django.core.management import call_command
import os
if not Product.objects.exists() and os.path.exists('initial_data.json'):
    call_command('loaddata', 'initial_data.json')
    print('Initial data loaded')
"

exec gunicorn shop.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 2 --access-logfile -
