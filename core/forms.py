from django import forms

from .models import DbServer


class DbServerCreateForm(forms.ModelForm):
    db_password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = DbServer
        fields = ("server_name", "host", "dbname", "db_user", "port", "schema")

    def save(self, user, commit=True):
        server = super().save(commit=False)
        server.user = user
        server.set_db_password(self.cleaned_data["db_password"])
        if commit:
            server.save()
        return server

