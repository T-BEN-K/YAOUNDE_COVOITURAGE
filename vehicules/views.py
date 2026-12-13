from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from .forms import VehiculeForm
from .models import Vehicule


@login_required
def mes_vehicules(request):
    if request.user.role != "CONDUCTEUR":
        return redirect("tableau_bord")
    return render(request, "vehicules/liste.html", {"vehicules": Vehicule.objects.filter(conducteur=request.user)})


@login_required
def ajouter_vehicule(request):
    if request.user.role != "CONDUCTEUR":
        return redirect("tableau_bord")
    if request.method == "POST":
        form = VehiculeForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                form.save(conducteur=request.user)
                return redirect("mes_vehicules")
            except ValidationError as error:
                form.add_error(None, error)
    else:
        form = VehiculeForm()
    return render(request, "vehicules/formulaire.html", {"form": form})


@login_required
def modifier_vehicule(request, vehicule_id):
    if request.user.role != "CONDUCTEUR":
        return redirect("tableau_bord")
    vehicule = get_object_or_404(Vehicule, pk=vehicule_id, conducteur=request.user)
    if request.method == "POST":
        form = VehiculeForm(request.POST, request.FILES, instance=vehicule)
        if form.is_valid():
            try:
                updated = form.save(conducteur=request.user, commit=False)
                updated.statut = vehicule.statut
                updated.save()
                return redirect("mes_vehicules")
            except ValidationError as error:
                form.add_error(None, error)
    else:
        form = VehiculeForm(instance=vehicule)
    return render(request, "vehicules/formulaire.html", {"form": form, "vehicule": vehicule})
