from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.forms import modelform_factory
from django.db.models import Count, Q
from django.utils.dateparse import parse_date
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from gestion.models import Annonce, ParametreSysteme
from utilisateurs.forms import ConnexionForm
from reservations.models import DemandeTrajet, Incident, Paiement, Reservation
from reservations.services import (
    annoter_notes_moyennes,
    annoter_places_restantes,
    changer_etat_incident,
)
from trajets.forms import VarianteForm
from trajets.models import Disponibilite, Etape, Ligne, RegleHoraire, Tarif, Trajet, Variante
from trajets.services import initialiser_horaires_ligne, initialiser_tarifs_ligne
from utilisateurs.models import Utilisateur
from utilisateurs.services import synchroniser_profil_role
from vehicules.forms import VehiculeForm
from vehicules.models import Categorie, CritereCategorie, Vehicule
from vehicules.services import changer_statut_vehicule


def accueil(request):
    if request.user.is_authenticated:
        return redirect("tableau_bord")
    form = ConnexionForm(request)
    return render(request, "gestion/accueil.html", {
        "connexion_form": form,
    })


def liste_annonces(request):
    maintenant = timezone.now()
    annonces = Annonce.objects.filter(active=True, publie_le__lte=maintenant).filter(
        Q(expire_le__isnull=True) | Q(expire_le__gte=maintenant)
    )
    return render(request, "annonces/liste.html", {"annonces": annonces})


@login_required
def tableau_bord(request):
    if request.user.role == Utilisateur.Role.CONDUCTEUR:
        return redirect("conducteur_dashboard")
    if request.user.role == Utilisateur.Role.ADMINISTRATEUR or request.user.is_staff:
        return redirect("admin_dashboard")
    return redirect("passager_dashboard")


@login_required
def conducteur_dashboard(request):
    if request.user.role != Utilisateur.Role.CONDUCTEUR:
        return redirect("tableau_bord")
    return render(request, "gestion/conducteur_dashboard.html", {
        "vehicules": Vehicule.objects.filter(conducteur=request.user),
        "trajets": Trajet.objects.filter(conducteur=request.user)
        .select_related("disponibilite__regle_horaire")
        .order_by("-depart_prevu"),
        "reservations": Reservation.objects.filter(trajet__conducteur=request.user)
        .exclude(statut="ANNULEE")
        .select_related("passager", "trajet__ligne", "trajet__variante"),
    })


@login_required
def passager_dashboard(request):
    if request.user.role != Utilisateur.Role.PASSAGER:
        return redirect("tableau_bord")
    reservation_active = (
        Reservation.objects.filter(
            passager=request.user,
            statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"],
        )
        .select_related("trajet__ligne", "trajet__variante", "trajet__conducteur", "trajet__vehicule")
        .first()
    )
    demande_en_attente = (
        DemandeTrajet.objects.filter(
            passager=request.user,
            statut=DemandeTrajet.Statut.EN_ATTENTE,
        )
        .select_related("ligne", "regle_horaire")
        .first()
    )
    reservation_active_annulable = bool(
        reservation_active
        and reservation_active.statut in [Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE]
        and timezone.now() < reservation_active.trajet.depart_prevu
        and not reservation_active.confirmation_paiement_passager
        and not reservation_active.confirmation_paiement_conducteur
    )
    trajets = Trajet.objects.filter(
        statut="OUVERT",
        depart_prevu__gt=timezone.now(),
    ).select_related("conducteur", "vehicule__categorie", "ligne")
    return render(request, "gestion/passager_dashboard.html", {
        "trajets": annoter_notes_moyennes(trajets),
        "reservation_active": reservation_active,
        "reservation_active_annulable": reservation_active_annulable,
        "demande_en_attente": demande_en_attente,
        "paiement_actif": Paiement.objects.filter(reservation=reservation_active).first() if reservation_active else None,
        "historique": Reservation.objects.filter(passager=request.user)
        .exclude(statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"])
        .select_related("paiement", "trajet__ligne", "trajet__variante"),
        "historique_demandes": DemandeTrajet.objects.filter(passager=request.user)
        .exclude(statut=DemandeTrajet.Statut.EN_ATTENTE)
        .select_related("ligne", "regle_horaire", "reservation")
        .order_by("-date_demande")[:10],
    })


@login_required
def admin_dashboard(request):
    if request.user.role != Utilisateur.Role.ADMINISTRATEUR and not request.user.is_staff:
        return redirect("tableau_bord")
    paiements = Paiement.objects.all()
    reservations = Reservation.objects.all()
    vehicules = Vehicule.objects.all()
    trajets = Trajet.objects.all()
    return render(request, "gestion/admin_dashboard.html", {
        "utilisateurs": Utilisateur.objects.count(),
        "conducteurs": Utilisateur.objects.filter(role=Utilisateur.Role.CONDUCTEUR).count(),
        "passagers": Utilisateur.objects.filter(role=Utilisateur.Role.PASSAGER).count(),
        "vehicules": vehicules.count(),
        "vehicules_actifs": vehicules.filter(statut=Vehicule.Etat.VERIFIER).count(),
        "trajets": trajets.count(),
        "trajets_ouverts": trajets.filter(statut=Trajet.Statut.OUVERT).count(),
        "trajets_en_cours": trajets.filter(statut=Trajet.Statut.EN_COURS).count(),
        "reservations": reservations.count(),
        "reservations_attente": reservations.filter(statut=Reservation.Statut.ATTRIBUEE).count(),
        "reservations_confirmees": reservations.filter(statut=Reservation.Statut.CONFIRMEE).count(),
        "reservations_en_cours": reservations.filter(statut=Reservation.Statut.EN_COURS).count(),
        "reservations_terminees": reservations.filter(statut=Reservation.Statut.TERMINEE).count(),
        "reservations_annulees": reservations.filter(statut=Reservation.Statut.ANNULEE).count(),
        "termines": trajets.filter(statut=Trajet.Statut.TERMINE).count(),
        "paiements_en_attente": paiements.filter(confirme_le__isnull=True).count(),
        "paiements_confirmes": paiements.filter(confirme_le__isnull=False).count(),
        "incidents": Incident.objects.exclude(etat__in=[Incident.Etat.RESOLU, Incident.Etat.REJETE]).count(),
        "vehicules_verification": vehicules.filter(statut=Vehicule.Etat.EN_ATTENTE).count(),
        "activite": Reservation.objects.select_related(
            "passager",
            "trajet__ligne",
            "trajet__variante",
        ).order_by("-date_reservation")[:8],
    })


@login_required
def admin_files(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    date_service = parse_date(request.GET.get("date", "")) or timezone.localdate()
    lignes = Ligne.objects.filter(active=True)
    disponibilites = (
        Disponibilite.objects.filter(date_service=date_service)
        .select_related(
            "conducteur",
            "vehicule__categorie",
            "ligne",
            "regle_horaire",
            "trajet",
        )
        .prefetch_related("trajet__reservations__passager")
        .annotate(
            passagers_attribues=Count(
                "trajet__reservations",
                filter=~Q(trajet__reservations__statut=Reservation.Statut.ANNULEE),
            )
        )
        .order_by("ligne__nom", "regle_horaire__heure_ouverture", "rang_file", "depart_prevu")
    )
    demandes_en_attente = (
        DemandeTrajet.objects.filter(
            date_service=date_service,
            statut=DemandeTrajet.Statut.EN_ATTENTE,
        )
        .select_related("passager", "ligne", "regle_horaire")
        .order_by("ligne__nom", "regle_horaire__heure_ouverture", "date_demande")
    )
    ligne_id = request.GET.get("ligne")
    if ligne_id:
        if not ligne_id.isdecimal():
            disponibilites = disponibilites.none()
            demandes_en_attente = demandes_en_attente.none()
        else:
            disponibilites = disponibilites.filter(ligne_id=ligne_id)
            demandes_en_attente = demandes_en_attente.filter(ligne_id=ligne_id)
    return render(
        request,
        "gestion/admin_files.html",
        {
            "lignes": lignes,
            "disponibilites": disponibilites,
            "demandes_en_attente": demandes_en_attente,
            "date_service": date_service,
            "ligne_selectionnee": ligne_id or "",
        },
    )


def _admin_only(request):
    return request.user.is_authenticated and (request.user.role == Utilisateur.Role.ADMINISTRATEUR or request.user.is_staff)


@login_required
@transaction.atomic
def admin_utilisateurs(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    UserForm = modelform_factory(
        Utilisateur,
        fields=["first_name", "last_name", "email", "telephone", "role", "is_active"],
    )
    selected = None
    form = None
    if request.method == "POST":
        user = Utilisateur.objects.filter(pk=request.POST.get("utilisateur_id")).first()
        action = request.POST.get("action")
        if user and action == "modifier":
            form = UserForm(request.POST, instance=user)
            if form.is_valid():
                updated_user = form.save()
                synchroniser_profil_role(updated_user)
                return redirect("admin_utilisateurs")
            selected = user
        elif user:
            if action == "suspendre":
                if user.pk == request.user.pk:
                    messages.error(request, "Vous ne pouvez pas suspendre votre propre compte.")
                else:
                    user.is_active = False
            elif action == "reactiver":
                user.is_active = True
            elif action == "role":
                role = request.POST.get("role")
                if role in Utilisateur.Role.values:
                    user.role = role
                    synchroniser_profil_role(user)
            user.save()
    if request.method != "POST":
        selected = Utilisateur.objects.filter(pk=request.GET.get("utilisateur_id")).first()
        form = UserForm(instance=selected) if selected else None
    lignes = Utilisateur.objects.all()
    recherche = request.GET.get("q", "").strip()
    role_filtre = request.GET.get("role", "").strip()
    statut_filtre = request.GET.get("statut", "").strip()
    if recherche:
        lignes = lignes.filter(
            Q(username__icontains=recherche)
            | Q(first_name__icontains=recherche)
            | Q(last_name__icontains=recherche)
            | Q(email__icontains=recherche)
        )
    if role_filtre in Utilisateur.Role.values:
        lignes = lignes.filter(role=role_filtre)
    if statut_filtre == "actif":
        lignes = lignes.filter(is_active=True)
    elif statut_filtre == "suspendu":
        lignes = lignes.filter(is_active=False)
    return render(request, "gestion/admin_liste.html", {
        "titre": "Gestion des utilisateurs",
        "lignes": lignes.order_by("-date_joined"),
        "type_liste": "utilisateurs",
        "edit_form": form,
        "editing_user": selected,
        "recherche": recherche,
        "role_filtre": role_filtre,
        "statut_filtre": statut_filtre,
        "roles": Utilisateur.Role.choices,
    })


@login_required
def admin_vehicules(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    if request.method == "POST":
        etats = {
            "verifier": Vehicule.Etat.VERIFIER,
            "refuser": Vehicule.Etat.REFUSE,
            "suspendre": Vehicule.Etat.SUSPENDU,
        }
        try:
            changer_statut_vehicule(
                request.POST.get("vehicule_id"),
                etats[request.POST.get("action")],
            )
        except KeyError:
            messages.error(request, "Action de vérification invalide.")
        except ValidationError as error:
            messages.error(request, str(error))
    lignes = Vehicule.objects.select_related("conducteur", "categorie").all()
    recherche = request.GET.get("q", "").strip()
    statut = request.GET.get("statut", "").strip()
    if recherche:
        lignes = lignes.filter(
            Q(marque__icontains=recherche)
            | Q(modele__icontains=recherche)
            | Q(immatriculation__icontains=recherche)
            | Q(conducteur__username__icontains=recherche)
        )
    if statut in Vehicule.Etat.values:
        lignes = lignes.filter(statut=statut)
    return render(request, "gestion/admin_liste.html", {
        "titre": "Gestion des véhicules",
        "lignes": lignes.order_by("-cree_le"),
        "type_liste": "vehicules",
        "recherche": recherche,
        "statut_filtre": statut,
        "statuts_vehicule": Vehicule.Etat.choices,
    })


@login_required
def admin_modifier_vehicule(request, vehicule_id):
    if not _admin_only(request):
        return redirect("tableau_bord")
    vehicule = get_object_or_404(Vehicule, pk=vehicule_id)
    if request.method == "POST":
        form = VehiculeForm(request.POST, request.FILES, instance=vehicule)
        if form.is_valid():
            try:
                updated = form.save(conducteur=vehicule.conducteur, commit=False)
                updated.statut = vehicule.statut
                updated.save()
                messages.success(request, "Véhicule mis à jour; catégorie recalculée.")
                return redirect("admin_vehicules")
            except ValidationError as error:
                form.add_error(None, error)
    else:
        form = VehiculeForm(instance=vehicule)
    return render(request, "gestion/admin_vehicule_form.html", {"form": form, "vehicule": vehicule})


@login_required
def admin_incidents(request):
    if not _admin_only(request):
        return redirect("tableau_bord")
    if request.method == "POST":
        incident = Incident.objects.filter(pk=request.POST.get("incident_id")).first()
        if incident:
            etat = request.POST.get("etat")
            try:
                changer_etat_incident(incident, etat)
            except ValidationError:
                messages.error(request, "État d'incident invalide.")
    return render(request, "gestion/admin_liste.html", {
        "titre": "Gestion des incidents",
        "lignes": Incident.objects.select_related("auteur", "reservation").order_by("-cree_le"),
        "type_liste": "incidents",
        "etats": Incident.Etat.choices,
    })


@login_required
def admin_parametres(request, section):
    if not _admin_only(request):
        return redirect("tableau_bord")
    modeles = {
        "lignes": (
            Ligne,
            ["nom", "description", "duree_estimee_minutes", "duree_embarquement_minutes", "active"],
        ),
        "etapes": (Etape, ["ligne", "nom"]),
        "variantes": (Variante, []),
        "horaires": (RegleHoraire, ["ligne", "jour_semaine", "heure_ouverture", "heure_fermeture", "heure_premier_depart", "intervalle_minutes", "duree_estimee_minutes", "ouverture_reservations_avant_minutes", "active"]),
        "tarifs": (Tarif, ["ligne", "categorie", "prix", "actif"]),
        "categories": (Categorie, ["description", "active"]),
        "criteres": (CritereCategorie, ["categorie", "nom", "poids", "seuil", "actif"]),
        "annonces": (Annonce, ["titre", "contenu", "publie_le", "expire_le", "active"]),
        "parametres": (ParametreSysteme, ["cle", "valeur", "description"]),
    }
    if section not in modeles:
        return redirect("admin_dashboard")
    model, champs = modeles[section]
    Formulaire = VarianteForm if section == "variantes" else modelform_factory(model, fields=champs)
    objet_id = request.POST.get("objet_id") or request.GET.get("objet_id")
    instance = model.objects.filter(pk=objet_id).first() if objet_id else None
    if request.method == "POST" and request.POST.get("action") == "supprimer" and instance:
        if hasattr(instance, "active"):
            instance.active = False
            instance.save(update_fields=["active"])
            messages.success(request, "L'élément a été désactivé sans supprimer son historique.")
            return redirect("admin_parametres", section=section)
        if isinstance(instance, Etape) and Trajet.objects.filter(variante__etapes=instance).exists():
            messages.error(request, "Cette étape est utilisée par un trajet historique; elle est conservée.")
        else:
            try:
                instance.delete()
                return redirect("admin_parametres", section=section)
            except ProtectedError:
                messages.error(request, "Cet élément est encore utilisé et ne peut pas être supprimé.")
    if request.method == "POST" and request.POST.get("action") not in ["supprimer", "modifier"]:
        form = Formulaire(request.POST, instance=instance)
        if form.is_valid():
            try:
                with transaction.atomic():
                    objet = form.save()
                    if section == "lignes" and objet.pk and objet.active:
                        initialiser_horaires_ligne(objet)
                        initialiser_tarifs_ligne(objet)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Les paramètres ont été enregistrés.")
                return redirect("admin_parametres", section=section)
    else:
        form = Formulaire(instance=instance)
    return render(request, "gestion/admin_parametres.html", {
        "titre": f"Gestion des {section}",
        "form": form,
        "objets": model.objects.all()[:100],
        "section": section,
    })
