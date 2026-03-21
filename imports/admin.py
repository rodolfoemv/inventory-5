from django.contrib import admin
from .models import ImportLog
@admin.register(ImportLog)
class ImportLogAdmin(admin.ModelAdmin):
    list_display = ['filename','rows_total','rows_success','rows_error','user','created_at']
