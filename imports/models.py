from django.db import models
from django.conf import settings

class ImportLog(models.Model):
    filename = models.CharField(max_length=255)
    rows_total = models.IntegerField(default=0)
    rows_success = models.IntegerField(default=0)
    rows_error = models.IntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    def __str__(self): return f"{self.filename} ({self.rows_success}/{self.rows_total})"
