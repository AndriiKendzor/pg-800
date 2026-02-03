from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Chat, DbServer, SqlQuery, Table, TableEmbedding, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("API", {"fields": ("api_key_hash",)}),)


admin.site.register(DbServer)
admin.site.register(Table)
admin.site.register(TableEmbedding)
admin.site.register(SqlQuery)
admin.site.register(Chat)
