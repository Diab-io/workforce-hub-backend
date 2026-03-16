from django.db import models

# Create your models here.
class Job(models.Model):
    title = models.CharField(max_length=75)
    description = models.TextField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True, auto_now=True)
    updated_at = models.DateTimeField(auto_now=True)


class Applications(models.Model):
    job_id = models.ForeignKey(Job, related_name="applications")
    full_name = models.CharField(max_length=50)
    resume = models.FileField()
    created_at = models.DateTimeField(auto_now_add=True, auto_now=True)
    updated_at = models.DateTimeField(auto_now=True)
