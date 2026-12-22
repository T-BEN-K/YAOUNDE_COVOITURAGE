from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import VehiculeForm
from .models import Vehicule


@login_required
def mes_vehicules(request):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    return render(
        request,
        "vehicules/liste.html",
        {"vehicules": Vehicule.objects.filter(conducteur=request.user)},
    )


@login_required
def ajouter_vehicule(request):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    if request.method == "POST":
        form = VehiculeForm(request.POST, request.FILES)
        if form.is_valid():
            vehicule = form.save(commit=False)
            vehicule.conducteur = request.user
            vehicule.save()
            return redirect("mes_vehicules")
    else:
        form = VehiculeForm()
    return render(request, "vehicules/formulaire.html", {"form": form})


@login_required
def modifier_vehicule(request, vehicule_id):
    if not request.user.est_conducteur():
        return redirect("tableau_bord")
    vehicule = get_object_or_404(
        Vehicule,
        pk=vehicule_id,
        conducteur=request.user,
    )
    if request.method == "POST":
        form = VehiculeForm(request.POST, request.FILES, instance=vehicule)
        if form.is_valid():
            form.save()
            return redirect("mes_vehicules")
    else:
        form = VehiculeForm(instance=vehicule)
    return render(
        request,
        "vehicules/formulaire.html",
        {"form": form, "vehicule": vehicule},
    )
