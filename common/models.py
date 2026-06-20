from django.db import models


class BaseModel(models.Model):
    """Abstract base model providing common timestamp fields.

    All other models can inherit from this to get ``created_at`` and ``updated_at``
    automatically managed by Django.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# You can still add additional shared utilities or methods here.
