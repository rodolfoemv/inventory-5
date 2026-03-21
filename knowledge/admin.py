from django.contrib import admin
from .models import KBCategory, Article
@admin.register(KBCategory)
class KBCategoryAdmin(admin.ModelAdmin):
    list_display = ['name','icon','order','article_count']
@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ['title','category','author','is_published','views_count','updated_at']
    list_filter = ['category','is_published']
