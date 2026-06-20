from django.contrib import admin
from django import forms
from .models import Competition, CompetitionRegistration

class CompetitionForm(forms.ModelForm):
    class Meta:
        model = Competition
        fields = '__all__'
        widgets = {
            'start_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'end_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # HTML5 datetime-local requires this specific format
        if self.instance and self.instance.start_date:
            self.initial['start_date'] = self.instance.start_date.strftime('%Y-%m-%dT%H:%M')
        if self.instance and self.instance.end_date:
            self.initial['end_date'] = self.instance.end_date.strftime('%Y-%m-%dT%H:%M')


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    form = CompetitionForm
    list_display = ('title', 'status', 'start_date', 'end_date', 'prize_pool', 'is_active')
    list_filter = ('status', 'is_active')
    search_fields = ('title',)
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('status', 'is_active')
    filter_horizontal = ('challenges',)
    fieldsets = (
        ("Asosiy ma'lumotlar", {
            'fields': ('title', 'description', 'rules', 'is_active', 'status', 'challenges')
        }),
        ("Vaqt va sovrin", {
            'fields': ('start_date', 'end_date', 'prize_pool')
        }),
        ("Tizim", {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(CompetitionRegistration)
class CompetitionRegistrationAdmin(admin.ModelAdmin):
    list_display = ('user', 'competition', 'challenge', 'status', 'registered_at')
    list_filter = ('status', 'competition', 'challenge')
    search_fields = ('user__email', 'user__phone', 'competition__title', 'challenge__name')
    readonly_fields = ('registered_at', 'updated_at')
