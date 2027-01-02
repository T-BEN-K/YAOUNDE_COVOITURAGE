from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import ExpressionWrapper, F, IntegerField
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from vehicules.models import Vehicule
from .forms import DisponibiliteForm, TrajetForm
from .models import Disponibilite, Ligne, Trajet
from .services import creer_trajet_depuis_disponibilite, demarrer_trajet


def rechercher_trajets(request):
    trajets = (
        Trajet.objects.filter(
            statut=Trajet.Statut.OUVERT,
            depart_prevu__gt=timezone.now(),
            ligne__active=True,
            variante__active=True,
            vehicule__etat_general__isnull=False,
            vehicule__proprete_interieure__isnull=False,
            vehicule__etat_sieges__isnull=False,
            vehicule__niveau_confort__isnull=False,
        )
        .select_related("ligne", "variante", "conducteur", "vehicule")
    )
    selected_ligne = request.GET.get("ligne", "")
    selected_sens = request.GET.get("sens", "")
    selected_date = request.GET.get("date", "")
    selected_categorie = request.GET.get("categorie", "")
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
    if selected_categorie in Vehicule.Categorie.values:
        score = ExpressionWrapper(
            F("vehicule__etat_general")
            + F("vehicule__proprete_interieure")
            + F("vehicule__etat_sieges")
            + F("vehicule__niveau_confort"),
            output_field=IntegerField(),
        )
        trajets = trajets.annotate(score_confort=score)
        plages_score = {
            Vehicule.Categorie.ECO: (4, 6),
            Vehicule.Categorie.CONFORT: (7, 10),
            Vehicule.Categorie.CONFORT_PLUS: (11, 13),
            Vehicule.Categorie.PRESTIGE: (14, 16),
        }
        minimum, maximum = plages_score[selected_categorie]
        trajets = trajets.filter(score_confort__gte=minimum, score_confort__lte=maximum)
    else:
        selected_categorie = ""
    return render(
        request,
        "trajets/recherche.html",
        {
            "trajets": trajets,
            "lignes": Ligne.objects.filter(active=True),
            "selected_ligne": selected_ligne,
            "selected_sens": selected_sens,
            "selected_date": selected_date,
            "categories_vehicule": Vehicule.Categorie.choices,
            "selected_categorie": selected_categorie,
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
                variante=trajet.variante,
                depart_prevu=trajet.depart_prevu,
                active=True,
            ).exists():
                form.add_error(
                    None,
                    "Déclarez d'abord votre disponibilité pour ce départ.",
                )
            elif Trajet.objects.filter(
                conducteur=request.user,
                vehicule=trajet.vehicule,
                ligne=trajet.ligne,
                variante=trajet.variante,
                depart_prevu=trajet.depart_prevu,
            ).exists():
                form.add_error(
                    None,
                    "Ce départ est déjà publié à partir de votre disponibilité.",
                )
            else:
                trajet.prix = trajet.variante.tarif
                trajet.sens = trajet.variante.sens
                trajet.echeance = trajet.depart_prevu + timedelta(
                    minutes=trajet.variante.duree_estimee_minutes,
                )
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
                try:
                    creer_trajet_depuis_disponibilite(disponibilite)
                except ValueError as error:
                    form.add_error(None, str(error))
                except IntegrityError:
                    form.add_error(
                        None,
                        "Cette disponibilité ou ce trajet existe déjà.",
                    )
                else:
                    messages.success(
                        request,
                        "Disponibilité enregistrée et trajet publié automatiquement.",
                    )
                    return redirect("conducteur_dashboard")
    else:
        form = DisponibiliteForm()
    form.fields["vehicule"].queryset = Vehicule.objects.filter(
        conducteur=request.user,
    )
    return render(request, "trajets/disponibilite.html", {"form": form})


@login_required
@require_POST
def demarrer_trajet_view(request, trajet_id):
    if not request.user.est_conducteur():
        messages.error(request, "Seul un conducteur peut démarrer un trajet.")
        return redirect("tableau_bord")
    trajet = get_object_or_404(Trajet, pk=trajet_id)
    try:
        demarrer_trajet(trajet, request.user)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Trajet démarré.")
    return redirect("conducteur_dashboard")
