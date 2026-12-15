from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.shortcuts import redirect, render
from django.utils import timezone

from reservations.services import annoter_notes_moyennes, annoter_places_restantes

from .forms import TrajetForm
from .models import Ligne, Trajet, Variante, VarianteEtape
from .services import publier_trajet


def rechercher(request):
    lignes = Ligne.objects.filter(active=True)
    ligne_id = request.GET.get("ligne")
    variante_id = request.GET.get("variante")
    variante_selectionnee = None
    if ligne_id and not ligne_id.isdecimal():
        return render(
            request,
            "trajets/recherche.html",
            {
                "lignes": lignes,
                "trajets": [],
                "variantes": [],
                "ligne_selectionnee": None,
                "filtre_invalide": True,
            },
        )
    ligne_selectionnee = lignes.filter(pk=ligne_id).first() if ligne_id else None
    if ligne_id and ligne_selectionnee is None:
        return render(
            request,
            "trajets/recherche.html",
            {
                "lignes": lignes,
                "trajets": [],
                "variantes": [],
                "ligne_selectionnee": None,
                "filtre_invalide": True,
            },
        )

    ordered_steps = Prefetch(
        "etape_liaisons",
        queryset=VarianteEtape.objects.select_related("etape").order_by("ordre", "pk"),
    )
    variantes = Variante.objects.none()
    trajets = Trajet.objects.none()
    if ligne_selectionnee:
        variantes = (
            ligne_selectionnee.variantes.filter(active=True)
            .prefetch_related(ordered_steps)
            .order_by("nom", "pk")
        )
        variante_selectionnee = variantes.filter(pk=variante_id).first() if variante_id else None
        if variante_id and variante_selectionnee is None:
            return render(
                request,
                "trajets/recherche.html",
                {
                    "lignes": lignes,
                    "trajets": [],
                    "variantes": variantes,
                    "ligne_selectionnee": ligne_selectionnee,
                    "variante_selectionnee": None,
                    "filtre_invalide": True,
                },
            )
        trajets = Trajet.objects.filter(
            statut=Trajet.Statut.OUVERT,
            depart_prevu__gt=timezone.now(),
            ligne=ligne_selectionnee,
            variante__active=True,
        )
        if variante_selectionnee:
            trajets = trajets.filter(variante=variante_selectionnee)
        trajets = trajets.select_related(
            "conducteur",
            "vehicule__categorie",
            "ligne",
            "variante",
        ).prefetch_related(
            Prefetch(
                "variante__etape_liaisons",
                queryset=VarianteEtape.objects.select_related("etape").order_by("ordre", "pk"),
            )
        )
    trajets = annoter_notes_moyennes(annoter_places_restantes(trajets)).filter(
        places_restantes_calc__gt=0
    ).order_by("depart_prevu", "pk")
    page_obj = Paginator(trajets, 9).get_page(request.GET.get("page"))
    for trajet in page_obj.object_list:
        trajet.prix_affiche = trajet.prix if trajet.prix is not None else trajet.obtenir_prix()
    return render(
        request,
        "trajets/recherche.html",
        {
            "lignes": lignes,
            "trajets": page_obj.object_list,
            "page_obj": page_obj,
            "ligne_selectionnee": ligne_selectionnee,
            "variantes": variantes,
            "variante_selectionnee": variante_selectionnee,
        },
    )


@login_required
def publier(request):
    if request.user.role != "CONDUCTEUR":
        return redirect("tableau_bord")
    if request.method == "POST":
        form = TrajetForm(request.POST, conducteur=request.user)
        if form.is_valid():
            try:
                publier_trajet(
                    request.user,
                    ligne=form.cleaned_data["ligne"],
                    variante=form.cleaned_data["variante"],
                    vehicule=form.cleaned_data["vehicule"],
                    depart_prevu=form.cleaned_data["depart_prevu"],
                    programmer_automatiquement=(
                        form.cleaned_data["mode_programmation"]
                        == TrajetForm.Programmation.AUTOMATIQUE
                    ),
                )
                return redirect("conducteur_dashboard")
            except ValidationError as error:
                form.add_error(None, error)
    else:
        form = TrajetForm(conducteur=request.user)
    return render(request, "trajets/publier.html", {"form": form})
