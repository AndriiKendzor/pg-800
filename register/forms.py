from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.conf import settings


User = get_user_model()


class RegisterForm(UserCreationForm):
    api_key = forms.CharField(required=True, widget=forms.PasswordInput(render_value=True))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def clean_api_key(self):
        api_key = (self.cleaned_data.get("api_key") or "").strip()
        if not getattr(settings, "PG800_FERNET_KEY", ""):
            raise forms.ValidationError("Server misconfigured: PG800_FERNET_KEY is not set.")
        return api_key

    def save(self, commit=True):
        user = super().save(commit=False)
        api_key = self.cleaned_data.get("api_key") or ""
        user.set_api_key(api_key)
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    username = forms.CharField()
    password = forms.CharField(widget=forms.PasswordInput)
    api_key = forms.CharField(required=False, widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        api_key = (cleaned.get("api_key") or "").strip()
        if api_key and not getattr(settings, "PG800_FERNET_KEY", ""):
            raise forms.ValidationError("Server misconfigured: PG800_FERNET_KEY is not set, cannot update API key.")
        return cleaned

    def authenticate_user(self):
        username = self.cleaned_data["username"]
        password = (self.cleaned_data.get("password") or "").strip()
        api_key = (self.cleaned_data.get("api_key") or "").strip()

        user = authenticate(username=username, password=password)
        if not user:
            return None

        # Optional update: if user typed an api_key, store a new hash for future use.
        if api_key and hasattr(user, "set_api_key"):
            user.set_api_key(api_key)
            user.save(update_fields=["api_key_hash", "api_key_enc"])

        return user

