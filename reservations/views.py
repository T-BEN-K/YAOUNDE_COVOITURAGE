from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from trajets.models import Trajet
from .forms import (
    AvisForm,
    EvaluationVehiculeForm,
    IncidentForm,
    ReservationForm,
)
from .models import Avis, EvaluationVehicule, Paiement, Reservation
from .services import confirmer_prise_en_charge, creer_reservation


@login_required
def reserver(request, trajet_id):
    trajet = get_object_or_404(Trajet, pk=trajet_id)
    if request.method == "POST":
        form = ReservationForm(request.POST)
        if form.is_valid():
            try:
                creer_reservation(
                    request.user,
                    trajet,
                    form.cleaned_data["nombre_places"],
                )
                return redirect("passager_dashboard")
            except ValueError as error:
                form.add_error(None, str(error))
    else:
        form = ReservationForm()
    return render(
        request,
        "reservations/confirmer.html",
        {"form": form, "trajet": trajet},
    )


@login_required
@require_POST
def confirmer_prise(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if request.user not in (reservation.passager, reservation.trajet.conducteur):
        return redirect("tableau_bord")
    confirmer_prise_en_charge(reservation, request.user)
    return redirect("tableau_bord")


@login_required
@require_POST
def confirmer_paiement(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if request.user not in (reservation.passager, reservation.trajet.conducteur):
        return redirect("tableau_bord")
    paiement, _ = Paiement.objects.get_or_create(
        reservation=reservation,
        defaults={"montant": reservation.prix},
    )
    if request.user == reservation.passager:
        paiement.confirmation_passager = True
    else:
        paiement.confirmation_conducteur = True
    if paiement.confirmation_passager and paiement.confirmation_conducteur:
        paiement.confirme_le = timezone.now()
    paiement.save()
    return redirect("tableau_bord")


@login_required
def signaler_incident(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if request.user not in (reservation.passager, reservation.trajet.conducteur):
        return redirect("tableau_bord")
    if request.method == "POST":
        form = IncidentForm(request.POST)
        if form.is_valid():
            incident = form.save(commit=False)
            incident.auteur = request.user
            incident.reservation = reservation
            incident.save()
            return redirect("tableau_bord")
    else:
        form = IncidentForm()
    return render(request, "incidents/formulaire.html", {"form": form})


@login_required
def evaluer(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        pk=reservation_id,
        passager=request.user,
        statut=Reservation.Statut.TERMINEE,
    )
    try:
        avis = reservation.avis
    except ObjectDoesNotExist:
        avis = None
    try:
        evaluation = reservation.evaluation_vehicule
    except ObjectDoesNotExist:
        evaluation = None

    if request.method == "POST":
        avis_form = AvisForm(request.POST, instance=avis)
        vehicule_form = EvaluationVehiculeForm(
            request.POST,
            instance=evaluation,
        )
        if avis_form.is_valid() and vehicule_form.is_valid():
            avis = avis_form.save(commit=False)
            avis.reservation = reservation
            avis.save()
            evaluation = vehicule_form.save(commit=False)
            evaluation.reservation = reservation
            evaluation.save()
            return redirect("passager_dashboard")
    else:
        avis_form = AvisForm(instance=avis)
        vehicule_form = EvaluationVehiculeForm(
            instance=evaluation,
        )
    return render(
        request,
        "evaluations/formulaire.html",
        {"avis_form": avis_form, "vehicule_form": vehicule_form},
    )
