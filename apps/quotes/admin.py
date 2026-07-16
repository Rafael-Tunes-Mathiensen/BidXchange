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
admin.site.register(SupplierCategory)
admin.site.register(Quote)
admin.site.register(FavoriteSupplier)
admin.site.register(InternalPoll)
admin.site.register(PollOption)
admin.site.register(PollParticipant)
admin.site.register(PollVote)
