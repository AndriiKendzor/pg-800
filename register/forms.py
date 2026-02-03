from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import UserCreationForm


User = get_user_model()


class RegisterForm(UserCreationForm):
    api_key = forms.CharField(required=True, widget=forms.PasswordInput(render_value=True))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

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
            user.save(update_fields=["api_key_hash"])

        return user

