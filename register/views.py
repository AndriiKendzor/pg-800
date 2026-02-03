from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import LoginForm, RegisterForm

def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("/app/")
    else:
        form = RegisterForm()

    return render(request, "register/register.html", {"form": form})


def sign_in(request):
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.authenticate_user()
            if user is not None:
                # ensure backend for manual api_key auth
                if not hasattr(user, "backend"):
                    user.backend = "django.contrib.auth.backends.ModelBackend"
                login(request, user)
                return redirect("/app/")
            form.add_error(None, "Invalid credentials.")
    else:
        form = LoginForm()

    return render(request, "register/login.html", {"form": form})
