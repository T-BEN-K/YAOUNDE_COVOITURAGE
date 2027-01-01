from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from vehicules.models import Vehicule
from .forms import DisponibiliteForm, TrajetForm
from .models import Disponibilite, Ligne, Trajet


def rechercher_trajets(request):
    trajets = (
        Trajet.objects.filter(
            statut=Trajet.Statut.OUVERT,
            depart_prevu__gt=timezone.now(),
            ligne__active=True,
        )
        .select_related("ligne", "variante", "conducteur", "vehicule")
    )
    selected_ligne = request.GET.get("ligne", "")
    selected_sens = request.GET.get("sens", "")
    selected_date = request.GET.get("date", "")
    erreur_recherche = ""
    if selected_ligne:
        try:
            ligne_id = int(selected_ligne)
        except ValueError:
            erreur_recherche = "La ligne sélectionnée n’est pas valide."
            trajets = trajets.none()
        else:
            trajets = trajets.filter(ligne_id=ligne_id)
    if selected_sens in Trajet.Sens.values:
        trajets = trajets.filter(sens=selected_sens)
    else:
        selected_sens = ""
    if selected_date:
        try:
            date_obj = datetime.strptime(selected_date, "%Y-%m-%d").date()
        except ValueError:
            erreur_recherche = "La date doit être au format valide."
            trajets = trajets.none()
    if selected_date and not erreur_recherche:
        trajets = trajets.filter(depart_prevu__date=date_obj)
    return render(
        request,
        "trajets/recherche.html",
        {
            "trajets": trajets,
            "lignes": Ligne.objects.filter(active=True),
            "selected_ligne": selected_ligne,
            "selected_sens": selected_sens,
            "selected_date": selected_date,
            "erreur_recherche": erreur_recherche,
        },
    )


@login_required
def publier_trajet(request):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    if request.method == "POST":
        form = TrajetForm(request.POST)
        if form.is_valid():
            trajet = form.save(commit=False)
            trajet.conducteur = request.user
            if trajet.vehicule.conducteur_id != request.user.pk:
                form.add_error("vehicule", "Ce véhicule ne vous appartient pas.")
            elif not Disponibilite.objects.filter(
                conducteur=request.user,
                vehicule=trajet.vehicule,
                ligne=trajet.ligne,
                depart_prevu=trajet.depart_prevu,
                active=True,
            ).exists():
                form.add_error(
                    None,
                    "Déclarez d'abord votre disponibilité pour ce départ.",
                )
            else:
                trajet.save()
                return redirect("conducteur_dashboard")
    else:
        form = TrajetForm()
    form.fields["vehicule"].queryset = Vehicule.objects.filter(
        conducteur=request.user,
    )
    return render(request, "trajets/publier.html", {"form": form})


@login_required
def declarer_disponibilite(request):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    if request.method == "POST":
        form = DisponibiliteForm(request.POST)
        if form.is_valid():
            disponibilite = form.save(commit=False)
            disponibilite.conducteur = request.user
            if disponibilite.vehicule.conducteur_id != request.user.pk:
                form.add_error("vehicule", "Ce véhicule ne vous appartient pas.")
            else:
                disponibilite.save()
                return redirect("conducteur_dashboard")
    else:
        form = DisponibiliteForm()
    form.fields["vehicule"].queryset = Vehicule.objects.filter(
        conducteur=request.user,
    )
    return render(request, "trajets/disponibilite.html", {"form": form})
