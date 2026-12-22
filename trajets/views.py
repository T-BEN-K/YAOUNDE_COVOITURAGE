from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from vehicules.models import Vehicule
from .forms import DisponibiliteForm, TrajetForm
from .models import Disponibilite, Ligne, Trajet


def rechercher_trajets(request):
    trajets = Trajet.objects.filter(statut=Trajet.Statut.OUVERT).select_related(
        "ligne",
        "variante",
        "conducteur",
        "vehicule",
    )
    ligne_id = request.GET.get("ligne")
    sens = request.GET.get("sens")
    date = request.GET.get("date")
    if ligne_id:
        trajets = trajets.filter(ligne_id=ligne_id)
    if sens in Trajet.Sens.values:
        trajets = trajets.filter(sens=sens)
    if date:
        try:
            date_obj = datetime.strptime(date, "%Y-%m-%d").date()
            trajets = trajets.filter(depart_prevu__date=date_obj)
        except ValueError:
            pass
    return render(
        request,
        "trajets/recherche.html",
        {"trajets": trajets, "lignes": Ligne.objects.filter(active=True)},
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
