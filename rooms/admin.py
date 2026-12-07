from django.contrib import admin

from .models import Availability, Meeting, Membership, Notification, Room

admin.site.register([Room, Membership, Availability, Meeting, Notification])
