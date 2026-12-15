from django.contrib import messages
from django.contrib.auth import login
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import InscriptionForm, ConnexionForm, ProfilForm, ConducteurForm
from .models import Conducteur
from .services import (
    enregistrer_echec,
    enregistrer_profil_conducteur,
    est_limite,
    reinitialiser,
    synchroniser_profil_role,
)


@transaction.atomic
def inscription(request):
    if request.method == "POST":
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            synchroniser_profil_role(user)
            login(
                request,
                user,
                backend="django.contrib.auth.backends.ModelBackend",
            )
            return redirect("tableau_bord")
    else:
        form = InscriptionForm()
    return render(request, "utilisateurs/inscription.html", {"form": form})


def connexion(request):
    next_url = request.GET.get("next") or request.POST.get("next")
    if request.method == "POST":
        if est_limite(request):
            messages.error(request, "Trop de tentatives. Réessayez dans quelques minutes.")
            form = ConnexionForm(request)
            return render(
                request,
                "utilisateurs/connexion.html",
                {"form": form, "next": next_url},
                status=429,
            )
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            reinitialiser(request)
            login(request, form.get_user())
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("tableau_bord")
        enregistrer_echec(request)
    else:
        form = ConnexionForm(request)
    return render(request, "utilisateurs/connexion.html", {"form": form, "next": next_url})


@login_required
def profil(request):
    conducteur_profile = None
    if request.user.role == "CONDUCTEUR":
        conducteur_profile = Conducteur.objects.filter(utilisateur=request.user).first()
    if request.method == "POST":
        form = ProfilForm(request.POST, request.FILES, instance=request.user)
        conducteur_form = (
            ConducteurForm(request.POST, instance=conducteur_profile)
            if request.user.role == "CONDUCTEUR"
            else None
        )
        if form.is_valid() and (conducteur_form is None or conducteur_form.is_valid()):
            form.save()
            if conducteur_form:
                enregistrer_profil_conducteur(request.user, conducteur_form)
            return redirect("profil")
    else:
        form = ProfilForm(instance=request.user)
        conducteur_form = (
            ConducteurForm(instance=conducteur_profile)
            if request.user.role == "CONDUCTEUR"
            else None
        )
    return render(request, "utilisateurs/profil.html", {"form": form, "conducteur_form": conducteur_form})
