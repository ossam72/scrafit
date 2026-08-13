from django.contrib import admin
from .models import Tag, CustomerTag, CustomerNote

admin.site.register(Tag)
admin.site.register(CustomerTag)
admin.site.register(CustomerNote)