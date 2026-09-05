from datetime import UTC, timedelta

from django.test import SimpleTestCase, override_settings
from django.utils import timezone, translation

from accounts.models import Organization
from bidxchange.forms.proposals import ProposalForm
from bidxchange.forms.quotes import PollForm, QuoteForm
from bidxchange.models import InternalPoll, Proposal, Quote


@override_settings(TIME_ZONE="America/Sao_Paulo")
class DateWidgetTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(translation.override("pt-br"))
        self.enterContext(timezone.override("America/Sao_Paulo"))
        self.delivery_date = timezone.localdate() + timedelta(days=3)
        self.date_fields = (
            (QuoteForm, Quote, "delivery_deadline"),
            (ProposalForm, Proposal, "delivery_date"),
        )

    def test_edit_forms_render_saved_dates_as_html_date_values(self):
        for form_class, model_class, field_name in self.date_fields:
            with self.subTest(form=form_class.__name__):
                form = form_class(
                    instance=model_class(**{field_name: self.delivery_date})
                )

                html = str(form[field_name])

                self.assertIn('type="date"', html)
                self.assertIn(f'value="{self.delivery_date.isoformat()}"', html)

    def test_date_submission_survives_validation_errors_in_other_fields(self):
        for form_class, _model_class, field_name in self.date_fields:
            with self.subTest(form=form_class.__name__):
                form = form_class(data={field_name: self.delivery_date.isoformat()})

                self.assertFalse(form.is_valid())
                self.assertNotIn(field_name, form.errors)
                self.assertEqual(form.cleaned_data[field_name], self.delivery_date)
                self.assertIn(
                    f'value="{self.delivery_date.isoformat()}"', str(form[field_name])
                )

    def test_invalid_calendar_dates_are_rejected(self):
        for form_class, _model_class, field_name in self.date_fields:
            with self.subTest(form=form_class.__name__):
                form = form_class(data={field_name: "2030-02-30"})

                self.assertFalse(form.is_valid())
                self.assertIn(field_name, form.errors)

    def test_poll_edit_renders_local_datetime_in_html_format(self):
        local_closing = (timezone.localtime() + timedelta(days=2)).replace(
            hour=23, minute=45, second=0, microsecond=0
        )
        form = PollForm(
            organization=Organization(),
            instance=InternalPoll(closes_at=local_closing.astimezone(UTC)),
        )

        html = str(form["closes_at"])

        self.assertIn('type="datetime-local"', html)
        self.assertIn(f'value="{local_closing:%Y-%m-%dT%H:%M}"', html)

    def test_poll_local_datetime_submission_survives_other_errors(self):
        local_closing = (timezone.localtime() + timedelta(days=2)).replace(
            second=0, microsecond=0
        )
        submitted_value = local_closing.strftime("%Y-%m-%dT%H:%M")
        form = PollForm(
            organization=Organization(), data={"closes_at": submitted_value}
        )

        self.assertFalse(form.is_valid())
        self.assertNotIn("closes_at", form.errors)
        self.assertEqual(form.cleaned_data["closes_at"], local_closing)
        self.assertIn(f'value="{submitted_value}"', str(form["closes_at"]))
