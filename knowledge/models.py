from django.db import models
from django.conf import settings

class KBCategory(models.Model):
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=50, default='bi-lightbulb')
    order = models.IntegerField(default=0)
    class Meta:
        ordering = ['order','name']
        verbose_name = 'Categoría KB'
        verbose_name_plural = 'Categorías KB'
    def __str__(self): return self.name
    @property
    def article_count(self): return self.articles.count()

class Article(models.Model):
    """Matches knowledge_articles from original schema."""
    class ArticleCategory(models.TextChoices):
        HARDWARE = 'hardware_failure', 'Fallas de Hardware'
        SOFTWARE = 'software_issue', 'Problemas de Software'
        NETWORK = 'network', 'Red y Conectividad'
        PRINTER = 'printer', 'Impresoras'
        EMAIL = 'email', 'Correo Electrónico'
        ACCESS = 'access_permissions', 'Permisos de Acceso'
        INSTALLATION = 'installation', 'Instalación'
        MAINTENANCE = 'maintenance', 'Mantenimiento'
        GENERAL = 'general', 'General'
        OTHER = 'other', 'Otro'

    title = models.CharField(max_length=256)
    content = models.TextField()
    summary = models.TextField(blank=True)
    category = models.ForeignKey(KBCategory, on_delete=models.CASCADE, related_name='articles', null=True, blank=True)
    article_category = models.CharField(max_length=30, choices=ArticleCategory.choices, default=ArticleCategory.GENERAL)
    tags = models.CharField(max_length=500, blank=True, help_text='Separados por comas')
    source_ticket_id = models.IntegerField(null=True, blank=True, help_text='ID del ticket que generó este artículo')
    is_published = models.BooleanField(default=True)
    views_count = models.IntegerField(default=0)
    helpful_count = models.IntegerField(default=0)
    not_helpful_count = models.IntegerField(default=0)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self): return self.title

    @property
    def tags_list(self): return [t.strip() for t in self.tags.split(',') if t.strip()] if self.tags else []

    @property
    def helpfulness_pct(self):
        total = self.helpful_count + self.not_helpful_count
        return round(self.helpful_count / total * 100) if total > 0 else 0
