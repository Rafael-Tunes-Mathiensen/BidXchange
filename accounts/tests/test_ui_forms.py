from html.parser import HTMLParser

from django import forms
from django.contrib.messages import constants as message_levels
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.test import SimpleTestCase

from accounts.templatetags.ui_forms import bootstrap_field, bootstrap_message_tone


class FieldDescriptionParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.descriptions = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if attrs.get("aria-describedby"):
            self.descriptions.extend(attrs["aria-describedby"].split())


def assert_descriptions_resolve(test_case, html):
    parsed = FieldDescriptionParser()
    parsed.feed(html)
    for description_id in parsed.descriptions:
        test_case.assertEqual(parsed.ids.count(description_id), 1, description_id)
    return parsed


class BootstrapFieldTests(SimpleTestCase):
    def test_help_and_error_ids_resolve_with_and_without_validation_errors(self):
        class ExampleForm(forms.Form):
            title = forms.CharField(help_text="Dê um título curto.")

        for data in (None, {"title": ""}):
            with self.subTest(data=data):
                form = ExampleForm(data)
                html = render_to_string(
                    "bidxchange/workspace/form_field.html", {"field": form["title"]}
                )
                parsed = assert_descriptions_resolve(self, html)
                self.assertIn("id_title_helptext", parsed.descriptions)
                self.assertEqual(
                    "id_title_error" in parsed.descriptions, data is not None
                )

    def test_choice_group_has_legend_and_resolvable_feedback(self):
        class ExampleForm(forms.Form):
            participants = forms.MultipleChoiceField(
                choices=[("1", "Ana"), ("2", "João")],
                widget=forms.CheckboxSelectMultiple,
                help_text="Selecione participantes.",
            )

        for data in (None, {"participants": []}):
            with self.subTest(data=data):
                form = ExampleForm(data)
                html = render_to_string(
                    "bidxchange/workspace/form_field.html",
                    {"field": form["participants"]},
                )
                parsed = assert_descriptions_resolve(self, html)
                self.assertIn("fieldset", parsed.tags)
                self.assertIn("legend", parsed.tags)
                self.assertEqual(html.count("<legend"), 1)
                self.assertEqual(
                    "id_participants_error" in parsed.descriptions, data is not None
                )

    def test_signup_password_guidance_is_present_and_associated(self):
        class ExampleForm(forms.Form):
            password1 = forms.CharField(help_text="Use uma senha forte.")

        for data in (None, {"password1": ""}):
            with self.subTest(data=data):
                form = ExampleForm(data)
                field_html = render_to_string(
                    "accounts/partials/signup_field.html", {"field": form["password1"]}
                )
                feedback_html = render_to_string(
                    "accounts/partials/signup_field_feedback.html",
                    {"field": form["password1"]},
                )
                html = field_html + feedback_html
                parsed = assert_descriptions_resolve(self, html)
                self.assertIn("id_password1_helptext", parsed.descriptions)
                self.assertIn('id="id_password1_helptext"', field_html)
                self.assertNotIn('id="id_password1_helptext"', feedback_html)
                self.assertEqual(
                    "id_password1_error" in parsed.descriptions, data is not None
                )

    def test_invalid_field_preserves_value_constraints_and_accessible_error(self):
        class ExampleForm(forms.Form):
            quantity = forms.IntegerField(
                min_value=1,
                help_text="Informe a quantidade.",
                widget=forms.NumberInput(attrs={"class": "quantity-input", "step": 1}),
            )

        form = ExampleForm({"quantity": "0"})
        html = bootstrap_field(form["quantity"])

        self.assertIn('class="quantity-input form-control is-invalid"', html)
        self.assertIn('value="0"', html)
        self.assertIn('min="1"', html)
        self.assertIn('step="1"', html)
        self.assertIn('aria-invalid="true"', html)
        self.assertIn('aria-describedby="id_quantity_helptext id_quantity_error"', html)
        self.assertEqual(
            form.fields["quantity"].widget.attrs["class"], "quantity-input"
        )
        self.assertEqual(bootstrap_field(form["quantity"]), html)

    def test_widget_types_keep_selection_and_do_not_style_hidden_values(self):
        class ExampleForm(forms.Form):
            kind = forms.ChoiceField(
                choices=[("a", "Instituição"), ("b", "Fornecedor")]
            )
            members = forms.MultipleChoiceField(
                choices=[("1", "Ana"), ("2", "João")],
                widget=forms.CheckboxSelectMultiple,
            )
            accepted = forms.BooleanField()
            token = forms.CharField(widget=forms.HiddenInput)

        form = ExampleForm(
            {"kind": "b", "members": ["2"], "accepted": "on", "token": "draft"}
        )
        self.assertTrue(form.is_valid())
        self.assertIn('class="form-select"', bootstrap_field(form["kind"]))
        self.assertIn('<option value="b" selected>', bootstrap_field(form["kind"]))
        members = bootstrap_field(form["members"])
        self.assertEqual(members.count('class="form-check-input"'), 2)
        self.assertEqual(members.count(" checked"), 1)
        self.assertIn('type="checkbox"', bootstrap_field(form["accepted"]))
        self.assertNotIn("form-control", bootstrap_field(form["token"]))

    def test_custom_wizard_description_and_escaped_input_are_preserved(self):
        class ExampleForm(forms.Form):
            title = forms.CharField(
                widget=forms.TextInput(attrs={"aria-describedby": "title-hint"})
            )

        html = bootstrap_field(
            ExampleForm({"title": '<script>alert("x")</script>'})["title"]
        )
        self.assertIn('aria-describedby="title-hint"', html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)


class BootstrapMessageTests(SimpleTestCase):
    def test_message_severity_does_not_depend_on_extra_tags(self):
        message = Message(
            message_levels.ERROR, "Revise os dados.", extra_tags="account-flow"
        )
        self.assertEqual(bootstrap_message_tone(message), "danger")
        self.assertEqual(
            bootstrap_message_tone(Message(message_levels.SUCCESS, "Salvo.")), "success"
        )
