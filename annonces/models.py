def __getattr__(name):
    if name == "Annonce":
        from gestion.models import Annonce
        return Annonce
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")