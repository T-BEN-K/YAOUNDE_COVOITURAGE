from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError
from django.db import transaction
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
from .services import (
    annuler_reservation,
    confirmer_prise_en_charge,
    creer_reservation,
)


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
            except IntegrityError:
                form.add_error(
                    None,
                    "Une réservation active existe déjà pour ce compte.",
                )
    else:
        form = ReservationForm()
    return render(
        request,
        "reservations/confirmer.html",
        {"form": form, "trajet": trajet},
    )


@login_required
@require_POST
def annuler_reservation_view(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if (
        not request.user.est_passager()
        or reservation.passager_id != request.user.pk
    ):
        messages.error(request, "Vous ne pouvez pas annuler cette réservation.")
        return redirect("tableau_bord")
    try:
        annuler_reservation(reservation)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            "Réservation annulée; les places sont de nouveau disponibles.",
        )
    return redirect("passager_dashboard")


@login_required
@require_POST
def confirmer_prise(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if request.user not in (reservation.passager, reservation.trajet.conducteur):
        messages.error(request, "Vous ne participez pas à cette réservation.")
        return redirect("tableau_bord")
    try:
        confirmer_prise_en_charge(reservation, request.user)
    except ValueError as error:
        messages.error(request, str(error))
    return redirect("tableau_bord")


@login_required
@require_POST
def confirmer_paiement(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    if request.user not in (reservation.passager, reservation.trajet.conducteur):
        messages.error(request, "Vous ne participez pas à cette réservation.")
        return redirect("tableau_bord")
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(
            pk=reservation.pk,
        )
        if (
            not reservation.prise_en_charge
            or reservation.statut
            not in {
                Reservation.Statut.CONFIRMEE,
                Reservation.Statut.EN_COURS,
                Reservation.Statut.TERMINEE,
            }
        ):
            messages.error(
                request,
                "Le paiement ne peut être confirmé qu'après la prise en charge.",
            )
            return redirect("tableau_bord")
        paiement, _ = Paiement.objects.get_or_create(
            reservation=reservation,
            defaults={"montant": reservation.prix},
        )
        maintenant = timezone.now()
        if request.user.pk == reservation.passager_id:
            if not paiement.confirmation_passager:
                paiement.confirmation_passager_le = maintenant
            paiement.confirmation_passager = True
        else:
            if not paiement.confirmation_conducteur:
                paiement.confirmation_conducteur_le = maintenant
            paiement.confirmation_conducteur = True
        if (
            paiement.confirmation_passager
            and paiement.confirmation_conducteur
            and paiement.confirme_le is None
        ):
            paiement.confirme_le = maintenant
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
