from django.contrib import admin

from todo.models import User


@admin.register(User)
class CustomUserAdmin(admin.ModelAdmin):
    fields = ("id", "avatar_url", "is_staff")
    list_display = ("id", "avatar_url", "is_staff")
    search_fields = ("id",)
    ordering = ("id",)
