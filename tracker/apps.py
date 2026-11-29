from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate

DEFAULT_CATEGORIES = [
    "Air conditioner",
    "Computer",
    "Electric fan",
    "Monitor",
    "Refrigerator",
    "Television",
    "Other",
]

def seed_categories(sender, using="default", **kwargs):
    """Create the default appliance categories after every migrate (safe to repeat)."""
    from .models import Category

    if Category._meta.db_table not in connections[using].introspection.table_names():
        return
    for name in DEFAULT_CATEGORIES:
        Category.objects.using(using).get_or_create(name=name)

class TrackerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = 'tracker'
    
    def ready(self):
        post_migrate.connect(seed_categories, sender=self)