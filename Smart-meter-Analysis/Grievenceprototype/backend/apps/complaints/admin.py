from django.contrib import admin

from .models import Complaint, ComplaintAttachment, ComplaintEvent


class EventInline(admin.TabularInline):
    model = ComplaintEvent
    extra = 0
    can_delete = False
    readonly_fields = [field.name for field in ComplaintEvent._meta.fields]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        "tracking_id",
        "title",
        "category",
        "status",
        "urgency",
        "district",
        "assigned_office",
        "created_at",
    )
    list_filter = ("status", "category", "urgency", "district", "safety_critical")
    search_fields = ("tracking_id", "title", "consumer_name", "district", "locality")
    readonly_fields = (
        "tracking_id",
        "created_at",
        "updated_at",
        "resolved_at",
        "model_version",
        "prediction_confidence",
    )
    inlines = [EventInline]

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ComplaintAttachment)
class ComplaintAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "complaint", "content_type", "uploaded_by", "uploaded_at")
    readonly_fields = [field.name for field in ComplaintAttachment._meta.fields]


@admin.register(ComplaintEvent)
class ComplaintEventAdmin(admin.ModelAdmin):
    list_display = ("complaint", "event_type", "actor", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("complaint__tracking_id", "note", "to_value")
    readonly_fields = [field.name for field in ComplaintEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
