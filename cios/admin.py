from django.contrib import admin
from .models import CIO, ExecMember, Favorite, Event, EventRSVP


@admin.register(CIO)
class CIOAdmin(admin.ModelAdmin):
	list_display = ('name', 'email', 'website', 'updated_at', 'created_by')
	search_fields = ('name', 'email')


@admin.register(ExecMember)
class ExecMemberAdmin(admin.ModelAdmin):
	list_display = ('cio', 'role', 'can_edit', 'user_profile')
	search_fields = ('role',)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
	list_display = ('user_profile', 'cio', 'created_at')
	search_fields = ('user_profile__computing_id', 'cio__name')


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
	list_display = ('title', 'cio', 'event_date', 'event_time', 'location', 'created_by')
	search_fields = ('title', 'cio__name', 'location')
	list_filter = ('event_date', 'cio')


@admin.register(EventRSVP)
class EventRSVPAdmin(admin.ModelAdmin):
	list_display = ('event', 'user_profile', 'created_at')
	search_fields = ('event__title', 'event__cio__name', 'user_profile__computing_id')
