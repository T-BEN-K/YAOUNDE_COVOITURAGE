from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import ConducteurForm, ConnexionForm, InscriptionForm, ProfilForm
from .models import Conducteur
from .services import synchroniser_profil_role


def inscription(request):
    if request.method == "POST":
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            synchroniser_profil_role(user)
            login(request, user)
            return redirect("tableau_bord")
    else:
        form = InscriptionForm()
    return render(request, "utilisateurs/inscription.html", {"form": form})


def connexion(request):
    next_url = request.GET.get("next") or request.POST.get("next")
    if request.method == "POST":
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            if user.est_administrateur():
                return redirect("admin_dashboard")
            if user.est_conducteur():
                return redirect("conducteur_dashboard")
            return redirect("passager_dashboard")
    else:
        form = ConnexionForm(request)
    return render(
        request,
        "utilisateurs/connexion.html",
        {"form": form, "next": next_url},
    )


@login_required
def profil(request):
    conducteur = (
        Conducteur.objects.filter(personne_ptr=request.user).first()
        if request.user.est_conducteur()
        else None
    )
    if request.method == "POST":
        form = ProfilForm(request.POST, request.FILES, instance=request.user)
        conducteur_form = (
            ConducteurForm(request.POST, instance=conducteur)
            if conducteur
            else None
        )
        if form.is_valid() and (conducteur_form is None or conducteur_form.is_valid()):
            form.save()
            if conducteur_form:
                conducteur_form.save()
            return redirect("profil")
    else:
        form = ProfilForm(instance=request.user)
        conducteur_form = ConducteurForm(instance=conducteur) if conducteur else None
    return render(
        request,
        "utilisateurs/profil.html",
        {"form": form, "conducteur_form": conducteur_form},
    )
