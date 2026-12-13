from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from vehicules.models import EvaluationVehicule

from .forms import DemandeTrajetForm, EvaluationForm, IncidentForm
from .models import Avis, DemandeTrajet, Reservation
from .services import (
    ReservationRefusee,
    annuler_demande_trajet,
    annuler_reservation as annuler_reservation_service,
    attribuer_reservation,
    confirmer_paiement as confirmer_paiement_service,
    confirmer_prise_en_charge as confirmer_prise_en_charge_service,
    creer_demande_trajet,
    enregistrer_evaluation,
    obtenir_trajet_reservable,
    signaler_incident,
    terminer_reservation as terminer_reservation_service,
)


@login_required
@require_http_methods(["GET", "POST"])
def demander_trajet(request):
    if request.user.role != "PASSAGER":
        return redirect("tableau_bord")
    form = DemandeTrajetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            demande = creer_demande_trajet(
                request.user,
                form.cleaned_data["ligne"].pk,
                (
                    form.cleaned_data["regle_horaire"].pk
                    if form.cleaned_data["regle_horaire"]
                    else None
                ),
                form.cleaned_data["date_service"],
            )
        except ReservationRefusee as error:
            form.add_error(None, str(error))
        else:
            if demande.statut == DemandeTrajet.Statut.ATTRIBUEE:
                messages.success(request, "Un véhicule a été attribué à votre demande.")
            else:
                messages.info(request, "Votre demande est enregistrée dans la file d'attente.")
            return redirect("passager_dashboard")
    return render(request, "reservations/demande.html", {"form": form})


@login_required
@require_POST
def annuler_demande(request, demande_id):
    if request.user.role != "PASSAGER":
        return redirect("tableau_bord")
    try:
        annuler_demande_trajet(demande_id, request.user)
    except ReservationRefusee as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Votre demande en attente a été annulée.")
    return redirect("passager_dashboard")


@login_required
@require_POST
def annuler_reservation(request, reservation_id):
    if request.user.role != "PASSAGER":
        return redirect("tableau_bord")
    try:
        annuler_reservation_service(request.user, reservation_id)
    except ReservationRefusee as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Votre réservation a été annulée.")
    return redirect("passager_dashboard")


@login_required
def reserver(request, trajet_id):
    if request.user.role != "PASSAGER":
        return redirect("tableau_bord")
    try:
        trajet = obtenir_trajet_reservable(request.user, trajet_id)
    except ReservationRefusee as error:
        messages.error(request, str(error))
        return redirect("rechercher_trajets")
    if request.method == "POST":
        try:
            attribuer_reservation(request.user, trajet_id)
        except ReservationRefusee as error:
            messages.error(request, str(error))
            return redirect("rechercher_trajets")
        messages.success(request, "Votre réservation a été attribuée.")
        return redirect("passager_dashboard")
    return render(request, "reservations/confirmer.html", {"trajet": trajet})


@login_required
@require_POST
def confirmer_prise_charge(request, reservation_id, acteur):
    try:
        confirmer_prise_en_charge_service(reservation_id, request.user, acteur)
    except (PermissionDenied, Reservation.DoesNotExist) as error:
        messages.error(request, str(error))
    return redirect("tableau_bord")


@login_required
@require_POST
def terminer_reservation(request, reservation_id):
    try:
        terminer_reservation_service(reservation_id, request.user)
    except PermissionDenied as error:
        messages.error(request, str(error))
    return redirect("passager_dashboard")


@login_required
@require_POST
def confirmer_paiement(request, reservation_id):
    try:
        paiement = confirmer_paiement_service(reservation_id, request.user)
    except (PermissionDenied, Reservation.DoesNotExist) as error:
        messages.error(request, str(error))
        return redirect("tableau_bord")
    if paiement and paiement.confirme_le:
        messages.success(request, "Paiement enregistré.")
    else:
        messages.info(request, "Aucun paiement enregistré.")
    return redirect("tableau_bord")


@login_required
def signaler(request):
    if request.method == "POST":
        form = IncidentForm(request.POST, utilisateur=request.user)
        if form.is_valid():
            try:
                signaler_incident(
                    request.user,
                    form.cleaned_data["reservation"],
                    type_incident=form.cleaned_data["type"],
                    motif=form.cleaned_data["motif"],
                    explication=form.cleaned_data["explication"],
                )
            except (PermissionDenied, ValidationError) as error:
                form.add_error(None, error)
            else:
                return redirect("tableau_bord")
    else:
        form = IncidentForm(utilisateur=request.user)
    return render(request, "incidents/formulaire.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def evaluer(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        pk=reservation_id,
        passager=request.user,
        statut=Reservation.Statut.TERMINEE,
    )
    if Avis.objects.filter(reservation=reservation).exists() or EvaluationVehicule.objects.filter(
        reservation=reservation
    ).exists():
        return redirect("passager_dashboard")
    if request.method == "POST":
        form = EvaluationForm(request.POST)
        if not form.is_valid():
            return render(request, "evaluations/formulaire.html", {"reservation": reservation, "form": form})
        try:
            enregistrer_evaluation(
                request.user,
                reservation,
                note_conducteur=form.cleaned_data["note_conducteur"],
                note_vehicule=form.cleaned_data["note_vehicule"],
                commentaire_conducteur=form.cleaned_data["commentaire_conducteur"],
                commentaire_vehicule=form.cleaned_data["commentaire_vehicule"],
            )
        except (PermissionDenied, ValidationError) as error:
            form.add_error(None, error)
            return render(request, "evaluations/formulaire.html", {"reservation": reservation, "form": form})
        return redirect("passager_dashboard")
    return render(
        request,
        "evaluations/formulaire.html",
        {"reservation": reservation, "form": EvaluationForm()},
    )
