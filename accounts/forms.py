from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.forms import AuthenticationForm
from .models import CustomUser
from django.contrib.auth.forms import PasswordChangeForm 

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("username", "email", "first_name", "last_name", "household_name")
        labels = {
            "first_name": "First name",
            "last_name": "Last name",
            "household_name": "Household name (optional)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hints = {
            "username": ("Choose a username", "username"),
            "email": ("you@example.com", "email"),
            "first_name": ("Juan", "given-name"),
            "last_name": ("Dela Cruz", "family-name"),
            "household_name": ("e.g. Dela Cruz family", "organization"),
            "password1": ("Create a password", "new-password"),
            "password2": ("Type it again", "new-password"),
        }
        for name, field in self.fields.items():
            placeholder, autocomplete = hints[name]
            field.widget.attrs.update(
                {
                    "class": "field-input",
                    "placeholder": placeholder,
                    "autocomplete": autocomplete,
                }
            )
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "field-input", "autocomplete": "username"}
        )
        self.fields["password"].widget.attrs.update(
            {"class": "field-input", "autocomplete": "current-password"}
        )

class ProfileForm(forms.ModelForm):
    """Lets a user edit their own details. Username and role are not editable here."""

    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = ("first_name", "last_name", "email", "household_name")
        labels = {
            "first_name": "First name",
            "last_name": "Last name",
            "household_name": "Household name (optional)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hints = {
            "first_name": ("Juan", "given-name"),
            "last_name": ("Dela Cruz", "family-name"),
            "email": ("you@example.com", "email"),
            "household_name": ("e.g. Dela Cruz family", "organization"),
        }
        for name, field in self.fields.items():
            placeholder, autocomplete = hints[name]
            field.widget.attrs.update(
                {"class": "field-input", "placeholder": placeholder, "autocomplete": autocomplete}
            )
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        taken = CustomUser.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if taken.exists():
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def clean_household_name(self):
        return " ".join((self.cleaned_data.get("household_name") or "").split()) or None


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        autocomplete = {
            "old_password": "current-password",
            "new_password1": "new-password",
            "new_password2": "new-password",
        }
        for name, field in self.fields.items():
            field.widget.attrs.update({"class": "field-input", "autocomplete": autocomplete[name]})


class NameForm(forms.ModelForm):
    """Used by the profile popup to change first and last name."""

    class Meta:
        model = CustomUser
        fields = ("first_name", "last_name")
        labels = {"first_name": "First name", "last_name": "Last name"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

    def clean_first_name(self):
        return " ".join(self.cleaned_data["first_name"].split())

    def clean_last_name(self):
        return " ".join(self.cleaned_data["last_name"].split())