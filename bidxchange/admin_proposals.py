from django.contrib import admin

from .models import Proposal, SupplierReview


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_select_related = ("supplier", "quote")


@admin.register(SupplierReview)
class SupplierReviewAdmin(admin.ModelAdmin):
    list_select_related = ("supplier",)
