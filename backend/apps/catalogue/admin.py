from django.contrib import admin

from .models import Service, ServiceArea


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price_kes", "duration_minutes", "is_active", "sort_order")
    list_filter = ("category", "is_active")
    search_fields = ("name", "summary")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("sort_order", "name")


@admin.register(ServiceArea)
class ServiceAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "sub_county", "delivery_fee_kes", "is_active")
    list_filter = ("is_active", "sub_county")
    search_fields = ("name", "sub_county")
    ordering = ("name",)
