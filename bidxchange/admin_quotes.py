from django.contrib import admin

from .models import (
    Category,
    FavoriteSupplier,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Quote,
    SupplierCategory,
)

admin.site.register(Category)
admin.site.register(Quote)
admin.site.register(InternalPoll)
admin.site.register(PollOption)


@admin.register(SupplierCategory)
class SupplierCategoryAdmin(admin.ModelAdmin):
    list_select_related = ("supplier", "category")


@admin.register(FavoriteSupplier)
class FavoriteSupplierAdmin(admin.ModelAdmin):
    list_select_related = ("institution", "supplier")


@admin.register(PollParticipant)
class PollParticipantAdmin(admin.ModelAdmin):
    list_select_related = ("membership__user", "membership__organization", "poll")


@admin.register(PollVote)
class PollVoteAdmin(admin.ModelAdmin):
    list_select_related = (
        "participant__membership__user",
        "participant__membership__organization",
        "participant__poll",
        "option",
    )
