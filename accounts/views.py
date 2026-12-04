from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .decorators import role_required
from .forms import LoginForm, ProfileForm, RegistrationForm
from .models import StoredFile, User
from django.db.models import Sum
from machinery.models import Machine, Reservation
from proxylog.models import CropDeposit


def home(request):
    if request.user.is_authenticated:
        return redirect(request.user.dashboard_url_name)
    return render(request, "home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect(request.user.dashboard_url_name)

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(
                request,
                f"Account created successfully, {user.first_name}! You can now log in.",
            )
            return redirect("accounts:login")
        messages.error(request, "We couldn't create your account. Please fix the errors below.")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form})


class AniLoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Welcome back, {form.get_user().display_name}!")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Invalid username/email or password. Please try again.")
        return super().form_invalid(form)


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("accounts:login")


@login_required
def dashboard_redirect(request):
    return redirect(request.user.dashboard_url_name)


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    cooperative = request.user.cooperative
    farmers = User.objects.none()
    if cooperative is not None:
        farmers = cooperative.members.filter(role=User.Role.FARMER)
    machines = Machine.objects.none()
    if cooperative is not None:
        machines = cooperative.machines.all()
    pending_reservations = Reservation.objects.none()
    if cooperative is not None:
        pending_reservations = Reservation.objects.filter(
            machine__cooperative=cooperative, status=Reservation.Status.PENDING
        ).select_related("machine", "farmer").order_by("date", "start_time")
    recent_deposits, yield_totals = CropDeposit.objects.none(), []
    if cooperative is not None:
        deposits = CropDeposit.objects.filter(cooperative=cooperative)
        recent_deposits = deposits.select_related("farmer")[:5]
        labels = dict(CropDeposit.CropType.choices)
        yield_totals = [
            (labels[row["crop_type"]], row["total"])
            for row in deposits.values("crop_type").annotate(total=Sum("weight_kg")).order_by("-total")
        ]
    context = {
        "cooperative": cooperative,
        "farmer_count": farmers.count(),
        "recent_farmers": farmers.order_by("-date_joined")[:5],
        "machines": machines,
        "pending_reservations": pending_reservations,
        "recent_deposits": recent_deposits,
        "yield_totals": yield_totals,
    }
    return render(request, "accounts/dashboard_admin.html", context)


@role_required(User.Role.FARMER)
def farmer_dashboard(request):
    upcoming = (
        Reservation.objects.filter(
            farmer=request.user,
            date__gte=timezone.localdate(),
            status__in=[Reservation.Status.PENDING, Reservation.Status.APPROVED],
        )
        .select_related("machine")
        .order_by("date", "start_time")[:5]
    )
    return render(
        request,
        "accounts/dashboard_farmer.html",
        {
            "cooperative": request.user.cooperative,
            "upcoming_reservations": upcoming,
            "my_deposits": request.user.crop_deposits.all()[:3],
            "my_total_kg": request.user.crop_deposits.aggregate(t=Sum("weight_kg"))["t"] or 0,
        },
    )


@login_required
def profile(request):
    return render(request, "accounts/profile.html", {"profile_user": request.user})


@login_required
def profile_edit(request):
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
        messages.error(request, "Error! Profile not saved.")
    else:
        form = ProfileForm(instance=request.user)
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
def media_file(request, path):
    """Serve an uploaded file (profile photo) stored in the database by DatabaseStorage."""
    stored = StoredFile.objects.filter(name=path).first()
    if stored is None:
        raise Http404("File not found")
    response = HttpResponse(bytes(stored.content), content_type=stored.content_type)
    response["Content-Length"] = stored.size
    response["Cache-Control"] = "private, max-age=86400"
    return response
