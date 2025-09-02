from django.apps import AppConfig


class MarketplaceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'marketplace'

    def ready(self):
        from django.contrib import admin
        admin.site.site_header = 'Kuku Soko Admin'
        admin.site.site_title = 'Kuku Soko Admin Portal'
        admin.site.index_title = 'Welcome to Kuku Soko Administration'
