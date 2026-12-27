"""Which embedding model draws the maps (`docs/features/meaning-map.md`, "Which model").

**One model, never an order.** Vectors from two models cannot be compared, so falling through to the
next one would read a whole vocabulary again and draw another map every time an allowance ran out. The
owner's choice is kept with the orders (`model_selection`, kind `map`) as a list of one, and a choice
that cannot answer says so rather than being replaced.

The server's own encoder is one of the choices where it is installed. It is no provider, so it is
named `@server`, which no provider can be called.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.util import find_spec

from acervo.meaning.encoder import load_pin
from acervo.models.providers import Provider, Providers
from acervo.repository import model_selection
from acervo.services import providers as stored_providers
from acervo.settings import Settings

ORDER = "map"
SERVER = "@server"


@dataclass(frozen=True)
class Choice:
    """The model that draws the maps: a provider's, or the server's own when `provider` is None."""

    provider: Provider | None
    model: str

    @property
    def pair(self) -> tuple[str, str]:
        return (self.provider.id if self.provider else SERVER, self.model)


def own_model() -> str | None:
    """The encoder this server carries, or None. Looking for the library does not load it."""
    return load_pin().model if find_spec("sentence_transformers") is not None else None


def offered(catalogue: Providers) -> list[Choice]:
    """Every model that could draw a map: the server's own, then the providers' in the order added."""
    own = own_model()
    return [*([Choice(None, own)] if own else []),
            *(Choice(row, model) for row in catalogue.serving("embed") for model in row.models_for("embed"))]


def _rank(choice: Choice) -> int:
    """What draws the maps where nobody has chosen: a model its family puts first, then the server's
    own, then whatever was added first. The server's own goes before a model that is merely there,
    because it costs nothing and waits on no allowance."""
    if choice.provider is None:
        return 1
    preferred = any(one.kind == "embed" and one.id == choice.model and one.preferred
                    for one in choice.provider.family.ready)
    return 0 if preferred else 2


def choose(settings: Settings, owner: str | None, catalogue: Providers | None = None) -> tuple[Choice | None, bool]:
    """The model that draws this owner's maps, and whether they chose it. None when nothing can.

    A provider whose key is refused still counts: switching models by itself would redraw every map.
    """
    choices = offered(stored_providers.load(settings) if catalogue is None else catalogue)
    if owner is not None:
        stored = model_selection.chains(owner).get(ORDER) or ()
        named = next((choice for choice in choices if choice.pair in stored), None)
        if named is not None:
            return named, True
    return min(choices, key=_rank, default=None), False
