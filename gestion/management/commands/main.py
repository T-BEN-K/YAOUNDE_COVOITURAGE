from getpass import getpass

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import IntegrityError
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.forms import modelform_factory

from reservations.forms import AvisForm, EvaluationVehiculeForm, IncidentForm
from reservations.models import (
    Avis,
    EvaluationVehicule,
    Incident,
    Paiement,
    Reservation,
)
from reservations.services import creer_reservation
from trajets.forms import (
    DisponibiliteForm,
    LigneForm,
    TrajetForm,
    VarianteEtapeForm,
    VarianteForm,
)
from trajets.models import (
    Disponibilite,
    Etape,
    Ligne,
    Trajet,
    Variante,
    VarianteEtape,
)
from utilisateurs.forms import InscriptionForm
from utilisateurs.models import Conducteur, Passager, Personne
from utilisateurs.services import synchroniser_profil_role
from vehicules.models import Vehicule


ENTITES = (
    Personne,
    Conducteur,
    Passager,
    Vehicule,
    Ligne,
    Etape,
    Variante,
    VarianteEtape,
    Disponibilite,
    Trajet,
    Reservation,
    Paiement,
    Incident,
    Avis,
    EvaluationVehicule,
)


def main(input_fn=None, password_fn=None, output_fn=print):
    input_fn = input_fn or input
    password_fn = password_fn or getpass

    while True:
        output_fn("\n=== Gestion du covoiturage ===")
        output_fn("1. Créer une instance")
        output_fn("2. Supprimer une instance")
        output_fn("3. Lister les instances")
        output_fn("4. Rechercher des instances")
        output_fn("0. Quitter")
        action = input_fn("Choix : ").strip()
        if action == "0":
            return
        if action not in {"1", "2", "3", "4"}:
            output_fn("Choix invalide.")
            continue

        model = _choisir_entite(input_fn, output_fn)
        if model is None:
            continue
        try:
            if action == "1":
                _creer(model, input_fn, password_fn, output_fn)
            elif action == "2":
                _supprimer(model, input_fn, output_fn)
            elif action == "3":
                _lister(model, output_fn)
            else:
                _rechercher(model, input_fn, output_fn)
        except IntegrityError:
            output_fn(
                "Opération refusée : les données entrent en conflit avec "
                "une contrainte de la base."
            )
        except ProtectedError:
            output_fn(
                "Suppression refusée : cette instance est encore utilisée "
                "par d'autres données."
            )
        except ValidationError as error:
            output_fn(f"Données invalides : {error}")


def _choisir_entite(input_fn, output_fn):
    output_fn("\nClasses disponibles :")
    for index, model in enumerate(ENTITES, start=1):
        output_fn(f"{index}. {model.__name__}")
    choix = input_fn("Classe (0 pour annuler) : ").strip()
    if choix == "0":
        return None
    try:
        return ENTITES[int(choix) - 1]
    except (ValueError, IndexError):
        output_fn("Classe invalide.")
        return None


def _lister(model, output_fn):
    instances = list(model.objects.all()[:50])
    if not instances:
        output_fn("Aucune instance trouvée.")
        return
    for instance in instances:
        output_fn(f"ID {instance.pk} — {instance}")
    if model.objects.count() > len(instances):
        output_fn("Affichage limité aux 50 premières instances.")


def _rechercher(model, input_fn, output_fn):
    terme = input_fn("Texte ou identifiant à rechercher : ").strip()
    if not terme:
        output_fn("La recherche ne peut pas être vide.")
        return

    champs_texte = [
        field.name
        for field in model._meta.concrete_fields
        if field.get_internal_type() in {"CharField", "TextField", "EmailField"}
        and not field.is_relation
    ]
    filtres = Q()
    for champ in champs_texte:
        filtres |= Q(**{f"{champ}__icontains": terme})
    if terme.isdigit():
        identifiant = int(terme)
        filtres |= Q(pk=identifiant)
        for field in model._meta.concrete_fields:
            if field.is_relation and not field.many_to_many:
                filtres |= Q(**{field.attname: identifiant})
    if not champs_texte and not terme.isdigit():
        output_fn(
            "Cette classe n'a pas de champ textuel indexable; recherchez par ID."
        )
        return

    instances = list(model.objects.filter(filtres).distinct()[:50])
    if not instances:
        output_fn("Aucun résultat.")
        return
    for instance in instances:
        output_fn(f"ID {instance.pk} — {instance}")


def _creer(model, input_fn, password_fn, output_fn):
    if model is Personne:
        return _creer_personne(input_fn, password_fn, output_fn)
    if model is Conducteur:
        return _creer_conducteur(input_fn, output_fn)
    if model is Passager:
        return _creer_passager(input_fn, output_fn)
    if model is Reservation:
        return _creer_reservation(input_fn, output_fn)
    if model is Paiement:
        return _creer_paiement(input_fn, output_fn)
    if model in {Avis, EvaluationVehicule, Incident}:
        return _creer_signalement_ou_avis(model, input_fn, output_fn)
    if model is Trajet:
        return _creer_trajet(input_fn, output_fn)

    form = _nouveau_formulaire(model)
    if form is None:
        output_fn(f"La création de {model.__name__} n'est pas disponible.")
        return
    _configurer_querysets(form, model)
    data = _saisir_formulaire(form, input_fn, password_fn, output_fn)
    if data is None:
        return
    form = _nouveau_formulaire(model, data=data)
    _configurer_querysets(form, model)
    if not form.is_valid():
        output_fn(form.errors.as_text())
        return

    instance = form.save(commit=False)
    if model is Disponibilite:
        if instance.vehicule.conducteur_id != instance.conducteur_id:
            output_fn("Le véhicule doit appartenir au conducteur sélectionné.")
            return
    instance.full_clean()
    instance.save()
    form.save_m2m()
    output_fn(f"Instance créée : ID {instance.pk} — {instance}")


def _nouveau_formulaire(model, data=None):
    if model is Personne:
        return InscriptionForm(data=data)
    if model is Vehicule:
        form_class = modelform_factory(
            Vehicule,
            fields=(
                "conducteur",
                "marque",
                "modele",
                "couleur",
                "immatriculation",
                "capacite_max",
            ),
        )
        return form_class(data=data)
    if model is Ligne:
        return LigneForm(data=data)
    if model is Etape:
        form_class = modelform_factory(Etape, fields=("ligne", "nom"))
        return form_class(data=data)
    if model is Variante:
        return VarianteForm(data=data)
    if model is VarianteEtape:
        return VarianteEtapeForm(data=data)
    if model is Disponibilite:
        form_class = modelform_factory(
            Disponibilite,
            fields=("conducteur", "ligne", "vehicule", "depart_prevu", "active"),
        )
        return form_class(data=data)
    return None


def _configurer_querysets(form, model):
    User = get_user_model()
    if model is Vehicule:
        form.fields["conducteur"].queryset = User.objects.filter(
            role=Personne.Role.CONDUCTEUR,
        )
    elif model is Disponibilite:
        form.fields["conducteur"].queryset = User.objects.filter(
            role=Personne.Role.CONDUCTEUR,
        )
        form.fields["vehicule"].queryset = Vehicule.objects.filter(
            conducteur__role=Personne.Role.CONDUCTEUR,
        )


def _saisir_formulaire(form, input_fn, password_fn, output_fn):
    data = {}
    for name, field in form.fields.items():
        if isinstance(field, forms.ModelChoiceField):
            output_fn(f"{field.label} — choisissez un ID parmi :")
            for instance in field.queryset.all()[:30]:
                output_fn(f"  {instance.pk}. {instance}")
            if not field.queryset.exists() and field.required:
                output_fn(f"Aucune instance disponible pour {field.label}.")
                return None

        if (
            not isinstance(field, forms.ModelChoiceField)
            and getattr(field, "choices", ())
        ):
            output_fn(f"Valeurs possibles pour {field.label} :")
            for value, label in field.choices:
                if value != "":
                    output_fn(f"  {value}: {label}")

        prompt = f"{field.label}"
        if isinstance(field, forms.DateTimeField):
            prompt += " (AAAA-MM-JJ HH:MM)"
        elif isinstance(field, forms.BooleanField):
            prompt += " (True/False)"
        if not field.required:
            prompt += " (facultatif, Entrée pour laisser vide)"
        prompt += " : "
        reader = password_fn if isinstance(field.widget, forms.PasswordInput) else input_fn
        value = reader(prompt)
        while field.required and not value.strip():
            output_fn("Ce champ est obligatoire.")
            value = reader(prompt)
        data[name] = value
    return data


def _creer_personne(input_fn, password_fn, output_fn):
    form = InscriptionForm()
    data = _saisir_formulaire(form, input_fn, password_fn, output_fn)
    if data is None:
        return
    form = InscriptionForm(data=data)
    if not form.is_valid():
        output_fn(form.errors.as_text())
        return
    user = form.save()
    synchroniser_profil_role(user)
    output_fn(f"Personne créée : ID {user.pk} — {user}")


def _creer_conducteur(input_fn, output_fn):
    identifiant = _lire_identifiant(input_fn, output_fn, "ID de la personne conductrice")
    if identifiant is None:
        return
    conducteur = Personne.objects.filter(
        pk=identifiant,
        role=Personne.Role.CONDUCTEUR,
    ).first()
    if conducteur is None:
        output_fn("Aucun conducteur trouvé avec cet ID.")
        return
    profil, created = Conducteur.objects.get_or_create(personne_ptr=conducteur)
    numero_cni = input_fn("Numéro CNI (facultatif) : ").strip()
    numero_permis = input_fn("Numéro de permis (facultatif) : ").strip()
    if numero_cni:
        profil.numero_cni = numero_cni
    if numero_permis:
        profil.numero_permis = numero_permis
    if created or numero_cni or numero_permis:
        profil.save()
    output_fn(f"Profil conducteur prêt : ID {profil.pk} — {profil}")


def _creer_passager(input_fn, output_fn):
    identifiant = _lire_identifiant(input_fn, output_fn, "ID de la personne passagère")
    if identifiant is None:
        return
    passager = Personne.objects.filter(
        pk=identifiant,
        role=Personne.Role.PASSAGER,
    ).first()
    if passager is None:
        output_fn("Aucun passager trouvé avec cet ID.")
        return
    profil, _ = Passager.objects.get_or_create(personne_ptr=passager)
    output_fn(f"Profil passager prêt : ID {profil.pk} — {profil}")


def _creer_trajet(input_fn, output_fn):
    identifiant = _lire_identifiant(input_fn, output_fn, "ID du conducteur")
    if identifiant is None:
        return
    conducteur = Personne.objects.filter(
        pk=identifiant,
        role=Personne.Role.CONDUCTEUR,
    ).first()
    if conducteur is None:
        output_fn("Aucun conducteur trouvé avec cet ID.")
        return

    form = TrajetForm()
    form.fields["vehicule"].queryset = Vehicule.objects.filter(
        conducteur=conducteur,
    )
    data = _saisir_formulaire(form, input_fn, getpass, output_fn)
    if data is None:
        return
    form = TrajetForm(data=data)
    form.fields["vehicule"].queryset = Vehicule.objects.filter(
        conducteur=conducteur,
    )
    if not form.is_valid():
        output_fn(form.errors.as_text())
        return
    trajet = form.save(commit=False)
    trajet.conducteur = conducteur
    if not Disponibilite.objects.filter(
        conducteur=conducteur,
        vehicule=trajet.vehicule,
        ligne=trajet.ligne,
        depart_prevu=trajet.depart_prevu,
        active=True,
    ).exists():
        output_fn("Déclarez d'abord une disponibilité pour ce départ.")
        return
    trajet.full_clean()
    trajet.save()
    output_fn(f"Trajet créé : ID {trajet.pk} — {trajet}")


def _creer_reservation(input_fn, output_fn):
    passager_id = _lire_identifiant(input_fn, output_fn, "ID du passager")
    trajet_id = _lire_identifiant(input_fn, output_fn, "ID du trajet")
    if passager_id is None or trajet_id is None:
        return
    passager = Personne.objects.filter(
        pk=passager_id,
        role=Personne.Role.PASSAGER,
    ).first()
    trajet = Trajet.objects.filter(pk=trajet_id).first()
    if passager is None or trajet is None:
        output_fn("Passager ou trajet introuvable.")
        return
    try:
        nombre_places = int(input_fn("Nombre de places : ").strip())
        reservation = creer_reservation(passager, trajet, nombre_places)
    except ValueError as error:
        output_fn(f"Réservation refusée : {error}")
        return
    output_fn(f"Réservation créée : ID {reservation.pk} — {reservation}")


def _creer_paiement(input_fn, output_fn):
    reservation_id = _lire_identifiant(input_fn, output_fn, "ID de la réservation")
    if reservation_id is None:
        return
    reservation = Reservation.objects.filter(pk=reservation_id).first()
    if reservation is None:
        output_fn("Réservation introuvable.")
        return
    paiement, created = Paiement.objects.get_or_create(
        reservation=reservation,
        defaults={"montant": reservation.prix},
    )
    message = "créé" if created else "déjà existant"
    output_fn(f"Paiement {message} : ID {paiement.pk} — {paiement}")


def _creer_signalement_ou_avis(model, input_fn, output_fn):
    reservation_id = _lire_identifiant(input_fn, output_fn, "ID de la réservation")
    if reservation_id is None:
        return
    reservation = Reservation.objects.filter(pk=reservation_id).first()
    if reservation is None:
        output_fn("Réservation introuvable.")
        return

    if model is Incident:
        User = get_user_model()
        auteur_id = _lire_identifiant(input_fn, output_fn, "ID de l'auteur")
        auteur = User.objects.filter(pk=auteur_id).first()
        if auteur is None or auteur not in (
            reservation.passager,
            reservation.trajet.conducteur,
        ):
            output_fn("L'auteur doit participer à cette réservation.")
            return
        form_class = IncidentForm
    else:
        if (
            reservation.passager_id is None
            or reservation.statut != Reservation.Statut.TERMINEE
        ):
            output_fn("Une évaluation exige une réservation terminée.")
            return
        form_class = AvisForm if model is Avis else EvaluationVehiculeForm

    form = form_class()
    data = _saisir_formulaire(form, input_fn, getpass, output_fn)
    if data is None:
        return
    form = form_class(data=data)
    if not form.is_valid():
        output_fn(form.errors.as_text())
        return
    instance = form.save(commit=False)
    instance.reservation = reservation
    if model is Incident:
        instance.auteur = auteur
    instance.full_clean()
    instance.save()
    output_fn(f"Instance créée : ID {instance.pk} — {instance}")


def _lire_identifiant(input_fn, output_fn, label):
    valeur = input_fn(f"{label} (0 pour annuler) : ").strip()
    if valeur == "0":
        return None
    try:
        identifiant = int(valeur)
    except ValueError:
        output_fn("L'identifiant doit être un nombre entier.")
        return None
    if identifiant < 1:
        output_fn("L'identifiant doit être positif.")
        return None
    return identifiant


def _supprimer(model, input_fn, output_fn):
    identifiant = _lire_identifiant(input_fn, output_fn, f"ID de {model.__name__}")
    if identifiant is None:
        return
    instance = model.objects.filter(pk=identifiant).first()
    if instance is None:
        output_fn("Instance introuvable.")
        return
    output_fn(
        f"Attention : une suppression peut aussi supprimer des données liées."
    )
    confirmation = input_fn(
        f"Tapez SUPPRIMER pour effacer ID {instance.pk} — {instance} : "
    ).strip()
    if confirmation != "SUPPRIMER":
        output_fn("Suppression annulée.")
        return
    instance.delete()
    output_fn("Instance supprimée.")


class Command(BaseCommand):
    help = (
        "Ouvre le menu principal en console pour créer, supprimer, lister "
        "et rechercher des instances."
    )

    def handle(self, *args, **options):
        main(output_fn=self.stdout.write)
