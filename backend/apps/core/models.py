import uuid

from django.db import models


class UUIDModel(models.Model):
    """Abstract base with a non-guessable primary key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True
