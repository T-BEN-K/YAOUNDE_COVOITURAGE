from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from reservations.models import Incident, Paiement, Reservation
from trajets.forms import LigneForm, VarianteEtapeForm, VarianteForm
from trajets.models import (
    Disponibilite,
    Ligne,
    Trajet,
    Variante,
    VarianteEtape,
)
from utilisateurs.models import Personne
from utilisateurs.services import role_modifiable, synchroniser_profil_role
from vehicules.forms import AdminVehiculeForm
from vehicules.models import Vehicule
from .forms import AdminUtilisateurForm


def _paginate(queryset, request, per_page=20):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


def accueil(request):
    if request.user.is_authenticated:
        return redirect("tableau_bord")
    return render(request, "gestion/accueil.html")


@login_required
def tableau_bord(request):
    if request.user.est_conducteur():
        return redirect("conducteur_dashboard")
    if request.user.est_administrateur():
        return redirect("admin_dashboard")
    return redirect("passager_dashboard")


@login_required
def conducteur_dashboard(request):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    trajets = Trajet.objects.filter(conducteur=request.user).select_related(
        "ligne",
        "variante",
        "vehicule",
    )
    trajets_a_demarrer = set(
        Trajet.objects.filter(
            conducteur=request.user,
            statut__in=[Trajet.Statut.OUVERT, Trajet.Statut.COMPLET],
            depart_prevu__lte=timezone.now(),
            echeance__gt=timezone.now(),
            reservations__prise_en_charge=True,
            reservations__statut__in=[
                Reservation.Statut.ATTRIBUEE,
                Reservation.Statut.CONFIRMEE,
            ],
        )
        .values_list("pk", flat=True)
        .distinct()
    )
    return render(
        request,
        "gestion/conducteur_dashboard.html",
        {
            "vehicules": Vehicule.objects.filter(conducteur=request.user),
            "trajets": trajets,
            "trajets_a_demarrer": trajets_a_demarrer,
            "reservations": _paginate(
                Reservation.objects.filter(
                    trajet__conducteur=request.user,
                )
                .exclude(statut=Reservation.Statut.ANNULEE)
                .select_related("passager", "trajet__ligne", "paiement")
                .order_by("-date_reservation", "-pk"),
                request,
            ),
            "disponibilites": Disponibilite.objects.filter(
                conducteur=request.user,
                active=True,
                depart_prevu__gt=timezone.now(),
            ).select_related("ligne", "vehicule"),
        },
    )


@login_required
def passager_dashboard(request):
    if not request.user.est_passager():
        return redirect("tableau_bord")
    reservation_active = (
        Reservation.objects.filter(
            passager=request.user,
            statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"],
        )
        .select_related(
            "trajet__ligne",
            "trajet__conducteur",
            "trajet__vehicule",
            "paiement",
        )
        .first()
    )
    peut_annuler = bool(
        reservation_active
        and reservation_active.statut
        in {Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE}
        and reservation_active.trajet.depart_prevu > timezone.now()
        and not reservation_active.prise_en_charge
        and not Paiement.objects.filter(
            reservation=reservation_active,
            confirme_le__isnull=False,
        ).exists()
    )
    return render(
        request,
        "gestion/passager_dashboard.html",
        {
            "reservation_active": reservation_active,
            "peut_annuler": peut_annuler,
            "reservations_terminees": _paginate(
                Reservation.objects.filter(
                    passager=request.user,
                    statut=Reservation.Statut.TERMINEE,
                )
                .select_related("trajet__ligne")
                .order_by("-trajet__depart_prevu", "-pk"),
                request,
            ),
        },
    )


def _admin_only(request):
    return request.user.is_authenticated and request.user.est_administrateur()


@login_required
def admin_dashboard(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    return render(request, "gestion/admin_dashboard.html")


@login_required
def admin_incidents(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    incidents = (
        Incident.objects.filter(traite=False)
        .select_related("auteur", "reservation__trajet__ligne")
        .order_by("cree_le", "pk")
    )
    return render(
        request,
        "gestion/admin_incidents.html",
        {"incidents": _paginate(incidents, request)},
    )


@login_required
@require_POST
def admin_marquer_incident_traite(request, incident_id):
    if not _admin_only(request):
        return redirect("tableau_bord")
    incident = get_object_or_404(Incident, pk=incident_id)
    if incident.traite:
        messages.info(request, "Cet incident est déjà traité.")
    else:
        incident.traite = True
        incident.traite_le = timezone.now()
        incident.traite_par = request.user
        incident.save(update_fields=["traite", "traite_le", "traite_par"])
        messages.success(request, "Incident marqué comme traité.")
    return redirect("admin_incidents")


@login_required
def admin_utilisateurs(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    utilisateur_id = request.POST.get("utilisateur_id") or request.GET.get("utilisateur_id")
    utilisateur = (
        get_object_or_404(Personne, pk=utilisateur_id)
        if utilisateur_id
        else None
    )
    if request.method == "POST" and utilisateur is None:
        messages.error(request, "Sélectionnez un compte avant de l’enregistrer.")
        return redirect("admin_utilisateurs")

    if utilisateur and utilisateur.pk == request.user.pk:
        messages.info(request, "Modifiez votre compte depuis la page Profil.")
        return redirect("profil")

    action = request.POST.get("action") if request.method == "POST" else None
    if action in {"suspendre", "reactiver"}:
        if action == "suspendre" and utilisateur.is_active:
            utilisateur.is_active = False
            utilisateur.save(update_fields=["is_active"])
            messages.success(
                request,
                f"Le compte {utilisateur.username} est suspendu. "
                "Il ne peut plus se connecter.",
            )
        elif action == "reactiver" and not utilisateur.is_active:
            utilisateur.is_active = True
            utilisateur.save(update_fields=["is_active"])
            messages.success(
                request,
                f"Le compte {utilisateur.username} est réactivé.",
            )
        else:
            messages.info(request, "Le statut de ce compte est déjà à jour.")
        return redirect("admin_utilisateurs")

    if request.method == "POST":
        ancien_role = utilisateur.role
        form = AdminUtilisateurForm(request.POST, instance=utilisateur)
        if form.is_valid():
            cible = form.save(commit=False)
            if (
                cible.role != ancien_role
                and not role_modifiable(utilisateur)
            ):
                form.add_error(
                    "role",
                    "Le rôle ne peut pas changer après la création de véhicules, "
                    "disponibilités, trajets, réservations ou incidents.",
                )
            else:
                if cible.role == Personne.Role.ADMINISTRATEUR:
                    cible.is_staff = True
                else:
                    cible.is_staff = False
                    cible.is_superuser = False
                cible.save()
                synchroniser_profil_role(cible)
                messages.success(request, "Compte enregistré.")
                return redirect("admin_utilisateurs")
    else:
        form = AdminUtilisateurForm(instance=utilisateur) if utilisateur else None

    return render(
        request,
        "gestion/admin_utilisateurs.html",
        {
            "utilisateurs": _paginate(
                Personne.objects.order_by("username", "pk"),
                request,
            ),
            "utilisateur": utilisateur,
            "form": form,
        },
    )


@login_required
def admin_parametres(request, section):
    if not _admin_only(request):
        return redirect("tableau_bord")
    configurations = {
        "lignes": (Ligne, LigneForm, "active"),
        "variantes": (Variante, VarianteForm, "active"),
        "etapes": (VarianteEtape, VarianteEtapeForm, None),
        "vehicules": (Vehicule, AdminVehiculeForm, None),
    }
    if section not in configurations:
        return redirect("admin_dashboard")

    model, form_class, active_field = configurations[section]
    section_titles = {
        "lignes": "Lignes",
        "variantes": "Variantes",
        "etapes": "Étapes",
        "vehicules": "Véhicules",
    }
    item_id = request.POST.get("item_id") or request.GET.get("item_id")
    item = get_object_or_404(model, pk=item_id) if item_id else None

    if request.method == "POST" and request.POST.get("action") == "toggle" and item:
        if active_field is None:
            messages.error(request, "Cet élément ne peut pas être activé ou désactivé.")
            return redirect("admin_parametres", section=section)
        setattr(item, active_field, not getattr(item, active_field))
        item.save(update_fields=[active_field])
        messages.success(request, "Statut modifié.")
        return redirect("admin_parametres", section=section)

    if request.method == "POST" and request.POST.get("action") == "delete" and item:
        if section not in {"variantes", "etapes", "vehicules"}:
            messages.error(request, "La suppression n'est pas autorisée pour cette section.")
            return redirect("admin_parametres", section=section)
        try:
            item.delete()
        except ProtectedError:
            messages.error(
                request,
                "Cet élément est utilisé par un trajet ou une réservation.",
            )
        else:
            messages.success(request, "Élément supprimé.")
        return redirect("admin_parametres", section=section)

    if request.method == "POST":
        form = form_class(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, "Élément enregistré.")
            return redirect("admin_parametres", section=section)
    else:
        form = form_class(instance=item) if item else form_class()

    queryset = model.objects.all()
    if section == "variantes":
        queryset = queryset.select_related("ligne")
    elif section == "etapes":
        queryset = queryset.select_related("variante", "etape")
    elif section == "vehicules":
        queryset = queryset.select_related("conducteur")

    items = _paginate(queryset.order_by("pk"), request)
    return render(
        request,
        "gestion/admin_parametres.html",
        {
            "section": section,
            "section_title": section_titles[section],
            "form": form,
            "item": item,
            "items": items,
        },
    )
