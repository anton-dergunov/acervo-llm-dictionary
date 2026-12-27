"""The families: the code that speaks to a provider, and every fact about one found the hard way.

A provider is a row the owner adds — one account, one credential — and its `family` names the entry
here that knows how to reach it. A family carries what a user should never have to know: the route
LiteLLM takes, the base URL, whether JSON mode is native, which parameter a provider refuses and
which it needs, how long it is worth waiting, where its usage page is. A family is code rather than
data because those facts were each discovered by a call that failed, and each is a fact about the
provider rather than about anybody's account.

What changes with the provider's own catalogue — its models and its voices — is *not* here: a family
asks the provider for those (`listing.py`), and only where a provider cannot list them does the owner
type them in.

Several families share one piece of code. Every OpenAI-compatible text service is the same LiteLLM
call with a different prefix, base URL and listing endpoint, so each is a preset: one entry here, no
code of its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

KINDS = ("text", "image", "audio", "ocr", "embed")
# `ocr` is reading the text on a photo, with where each word is. Its own kind rather than a use of
# `text`, because the answer is geometry and no language model gives geometry a reader can trust.
# `embed` is turning texts into vectors, which only a model made for it does.

# Whether a family understands a request for JSON *mode* — `{"type": "json_object"}`, meaning "answer
# with a JSON object" and nothing more. Not a schema: this package does not send schemas at all
# (`docs/architecture/models.md`, "Constrained decoding is not used, anywhere"). `native` sends the
# request; `prompt` leaves the asking to the prompt. The reply is parsed by the caller either way.
JSON_MODES = ("native", "prompt")

# How a family is signed in to. `key` needs one; `key-or-file` takes a key or a credentials file;
# `optional` takes a key when the service wants one; `none` takes nothing.
CREDENTIALS = ("key", "key-or-file", "optional", "none")

# The groups "Add a provider" shows, in order.
GROUPS = ("Free to start", "Popular", "On your own machines", "Any compatible service")

# The speech order that exists to carry a direction, and so may hold only models that take one.
EXPRESSIVE_CHAIN = "audioExpressive"

_EMPTY: Mapping[str, Any] = MappingProxyType({})


@dataclass(frozen=True)
class Field:
    """One non-secret value a family asks for: an account id, a project, a base URL.

    `needed` says when it must be filled in — `always`, only with a credentials `file`, or `never`.
    `choices` makes it a pick rather than free text.
    """

    name: str
    label: str
    needed: str = "always"
    default: str | None = None
    hint: str | None = None
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class Route:
    """How one kind is reached: through LiteLLM with a provider prefix, or by an adapter here.

    `file_only` is a kind only a credentials file reaches — Vertex, through Google Cloud — and
    `vertex` says LiteLLM is handed that file, its project and its location rather than a key.
    `file_only_models` names the models of a kind a key does reach that still need the file, by the
    start of their name.
    """

    via: str
    prefix: str = ""
    file_only: bool = False
    vertex: bool = False
    file_only_models: tuple[str, ...] = ()


@dataclass(frozen=True)
class Ready:
    """A model a family starts a new provider with, when the owner leaves "Add the usual models" on.

    The set is where a provider starts, not a mode it is in: the page is the same afterwards. Each
    is a model Acervo has called through this family with its own prompts. `listed` says whether the
    provider's own list names it; one it lists is added only while the list still holds it, so a set
    that ages costs a missing model and never a broken one. `allowance` is the free allowance where
    the provider publishes one, for the usage gauge. `preferred` is for the kind one model does all of
    (`embed`): where nothing is chosen it goes before models added earlier.
    """

    kind: str
    id: str
    direction: bool = False
    languages: tuple[str, ...] = ()
    allowance: Mapping[str, Any] | None = None
    listed: bool = True
    preferred: bool = False

    def document(self) -> dict[str, Any]:
        """The model as a provider document holds it."""
        found: dict[str, Any] = {"id": self.id}
        if self.direction:
            found["direction"] = True
        if self.languages:
            found["languages"] = list(self.languages)
        if self.allowance:
            found["allowance"] = dict(self.allowance)
        return found


def _per(amount: int, unit: str, per: str) -> Mapping[str, Any]:
    return MappingProxyType({"amount": amount, "unit": unit, "per": per})


@dataclass(frozen=True)
class Family:
    id: str
    label: str
    group: str
    hint: str
    routes: Mapping[str, Route]
    credential: str = "key"
    key_label: str = "API key"
    # Where the owner creates a key, and where they read their own usage and bill. Templates over
    # the provider's settings, never over its key.
    key_url: str | None = None
    usage_url: str | None = None
    # Where the owner reads a model's voices, for a provider that cannot list them and so has them
    # typed in.
    voices_url: str | None = None
    fields: tuple[Field, ...] = ()
    # The base URL LiteLLM is given, a template over the settings. None means LiteLLM's own default
    # for the prefix.
    base_url: str | None = None
    json_mode: str = "prompt"
    # Per-kind call parameters a provider needs, spread into the call after the caller's own wishes
    # so they win: a value here is here because the provider refused something without it.
    params: Mapping[str, Mapping[str, Any]] = _EMPTY
    # How long to wait on this family, per kind, when the caller does not insist. A family rather
    # than a constant because the spread is real: the same clip-selection call answers in 0.9-1.8 s
    # on the free Gemini tier and takes 21-37 s on Vertex.
    timeouts: Mapping[str, float] = _EMPTY
    # What the image route does with the parameters it is sent (see `call.image`).
    image: Mapping[str, Any] = _EMPTY
    # What the speech route needs: `inputField`, `encoding`, and `wire`, the provider's own spelling
    # of a locale where it differs (`cmn-CN` for `zh-Hans-CN`); `anyVoice`, a listed locale a voice
    # that speaks any is sent another in place of.
    audio: Mapping[str, Any] = _EMPTY
    # Which listing code asks this provider for its models and checks its key (`listing.py`), and
    # the base it asks when that differs from `base_url`.
    lister: str = "openai"
    list_url: str | None = None
    # Where the `/embeddings` route is, when that is under neither `list_url` nor `base_url`.
    embed_url: str | None = None
    # A route that says whether a key works when the model list does not — OpenRouter lists its
    # models to anyone.
    check_url: str | None = None
    # What "Add the usual models" adds (`Ready`).
    ready: tuple[Ready, ...] = ()

    def serves(self, kind: str) -> bool:
        return kind in self.routes

    def field(self, name: str) -> Field | None:
        return next((one for one in self.fields if one.name == name), None)


def _frozen(value: Mapping[str, Any]) -> Mapping[str, Any]:
    return MappingProxyType({key: (MappingProxyType(dict(inner)) if isinstance(inner, Mapping) else inner)
                             for key, inner in value.items()})


def _text(prefix: str) -> Mapping[str, Route]:
    return MappingProxyType({"text": Route("litellm", prefix)})


def _text_and_embed(prefix: str) -> Mapping[str, Route]:
    """A service that answers OpenAI's `/embeddings` beside its text."""
    return MappingProxyType({"text": Route("litellm", prefix), "embed": Route("openai-embeddings")})


_BASE_URL = Field("baseUrl", "Address", hint="Where the service answers")


FAMILIES: tuple[Family, ...] = (
    # ── free to start ──
    Family(
        # Two Flash-Lite models at 500 requests a day each, which is why a provider holds several
        # models per kind: they are separate buckets, and the second is reached by the first one's
        # 429. Temperature is deliberately unset: LiteLLM recommends leaving Gemini 3+ at its
        # default, and a caller's temperature reaches only the models its table says take one
        # (3.5 Flash-Lite and later take none; `call._not_taken`). Speech goes through the Interactions API (`gemini_tts.py`), not LiteLLM: reached
        # through LiteLLM a Gemini voice drops its direction before the request is built. The free
        # tier's speech is three requests a minute per model (measured on Flash-Lite TTS,
        # 6 Nov 2026) and ten a day (Google's own 429, 7 Nov 2026), and the 429 says when to come
        # back, which the cooldown reads.
        id="gemini-api", label="Gemini API", group="Free to start",
        hint="Text, and voices that take a direction",
        routes=MappingProxyType({
            "text": Route("litellm", "gemini/"),
            "audio": Route("gemini-tts"),
            # A free key counts every text rather than every request, 100 a minute (measured 27 Dec
            # 2026), so a first map of a vocabulary waits minutes here (`embeddings.py`).
            "embed": Route("gemini-embeddings"),
        }),
        json_mode="native", lister="gemini",
        timeouts=MappingProxyType({"audio": 30}),
        ready=(
            Ready("text", "gemini-3.5-flash-lite", allowance=_per(500, "calls", "day")),
            Ready("text", "gemini-3.1-flash-lite", allowance=_per(500, "calls", "day")),
            Ready("audio", "gemini-3.8-flash-tts", direction=True),
            Ready("audio", "gemini-3.8-flash-lite-tts", direction=True),
            Ready("embed", "gemini-embedding-2"),
        ),
        key_url="https://aistudio.google.com/apikey",
        usage_url="https://aistudio.google.com/rate-limit?timeRange=last-28-days",
    ),
    Family(
        # Workers AI has no account-less endpoint, so the account id is a setting as well as the
        # token. LiteLLM covers text only; pictures and voices go through `cloudflare.py`, because
        # FLUX.2 Klein needs multipart/form-data even for a text-only prompt. `max_tokens` is set
        # because Workers AI defaults it to about 256, which silently truncates a composed article
        # mid-JSON — the reply then parses or not depending on how long the model felt like being.
        id="cloudflare", label="Cloudflare", group="Free to start",
        hint="Text, pictures and voices, a daily allowance",
        key_label="API token",
        routes=MappingProxyType({
            "text": Route("litellm", "cloudflare/"),
            "image": Route("cloudflare"),
            "audio": Route("cloudflare"),
            "embed": Route("openai-embeddings"),
        }),
        fields=(Field("accountId", "Account ID", hint="On the Workers AI page"),),
        base_url="https://api.cloudflare.com/client/v4/accounts/{accountId}/ai/v1",
        params=_frozen({"text": {"max_tokens": 4096}}),
        # Aura takes `text` where MeloTTS took `prompt`, and refuses `prompt`.
        audio=_frozen({"inputField": "text"}),
        # FLUX.2 klein takes up to four input pictures as `input_image_0…3`, each smaller than
        # 512×512 (Cloudflare's FLUX.2 klein 9B launch note, 28 Jan 2026); `referenceSide` is
        # what the adapter shrinks a larger one to, since a story's pictures are 1024 wide.
        image=_frozen({"size": "native", "seed": "native", "references": 4, "referenceSide": 511}),
        lister="cloudflare",
        ready=(
            Ready("text", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
            Ready("image", "@cf/black-forest-labs/flux-2-klein-4b"),
            Ready("audio", "@cf/deepgram/aura-1", languages=("en",)),
            # As good as Gemini's for the map, sorts less by part of speech, and a whole vocabulary is
            # under a hundredth of a free day (`experiments/map-embeddings/`).
            Ready("embed", "@cf/qwen/qwen3-embedding-0.6b", preferred=True),
        ),
        key_url="https://dash.cloudflare.com/profile/api-tokens",
        usage_url="https://dash.cloudflare.com/{accountId}/ai/workers-ai",
        voices_url="https://developers.cloudflare.com/workers-ai/models/?tasks=Text-to-Speech",
    ),
    Family(
        id="groq", label="Groq", group="Free to start", hint="Fast text",
        routes=_text("groq/"), json_mode="native",
        list_url="https://api.groq.com/openai/v1",
        ready=(Ready("text", "openai/gpt-oss-120b"), Ready("text", "qwen/qwen3.8-27b")),
        key_url="https://console.groq.com/keys",
        usage_url="https://console.groq.com/dashboard/usage",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        # One key in front of many models. Whether JSON mode is honoured depends on the model
        # behind it, so this family claims the weaker guarantee. Its model list answers anyone, so
        # a key is checked against its own route.
        id="openrouter", label="OpenRouter", group="Free to start",
        hint="Text from many models, some free",
        routes=_text_and_embed("openrouter/"),
        list_url="https://openrouter.ai/api/v1",
        check_url="https://openrouter.ai/api/v1/key",
        key_url="https://openrouter.ai/settings/keys",
        usage_url="https://openrouter.ai/activity",
        timeouts=MappingProxyType({"text": 60}),
    ),
    # ── popular ──
    Family(
        id="openai", label="OpenAI", group="Popular", hint="Text",
        routes=_text_and_embed("openai/"), json_mode="native",
        list_url="https://api.openai.com/v1",
        key_url="https://platform.openai.com/api-keys",
        usage_url="https://platform.openai.com/usage",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        # Anthropic ignores `response_format`, so JSON is asked for in the prompt.
        id="anthropic", label="Anthropic", group="Popular", hint="Text",
        routes=_text("anthropic/"), lister="anthropic",
        key_url="https://console.anthropic.com/settings/keys",
        usage_url="https://console.anthropic.com/settings/usage",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        # A key reaches Cloud Text-to-Speech and Cloud Vision, which both take one; a credentials
        # file adds Vertex text and pictures, which take nothing else
        # (`docs/providers.md`). Location stays `global` by default: the Gemini image
        # models 404 in a named region.
        #
        # Vertex image facts, each measured against the installed LiteLLM: `response_format` is
        # refused outright; `size` reaches it only as an aspect ratio, so the resolution travels in
        # `imageConfig`, the one channel that survives into `generationConfig`; `seed` is never read;
        # and Gemini 3.1 Flash Lite Image takes up to 14 reference pictures
        # (`experiments/story-picture-reference/`).
        #
        # Cloud TTS facts: `LINEAR16` is the uncompressed master, because Google's MP3 is 32 kbps
        # for a Gemini voice and a listener picked that out every time
        # (`experiments/pronunciation-encoding/`); Chinese is spelled `cmn-` on the wire; and a
        # Gemini voice is named once (`Kore`) and selected with `voice.modelName`. `anyVoice` is a
        # locale Cloud TTS lists that a voice speaking any locale is refused, and what it takes in its
        # place: Arabic is listed only as `ar-XA`, and a Gemini voice answers "Requested language code
        # 'ar-XA' is not supported for Gemini voices" and speaks `ar-EG` (4 Dec 2026). A Gemini
        # voice now and then refuses words as against "Vertex AI's usage guidelines", a 400 that
        # passes on asking again, so it is said as `unavailable` (`google_tts.PASSING_REFUSALS`).
        id="google-cloud", label="Google Cloud", group="Popular",
        hint="Voices and reading photos; text and pictures too",
        credential="key-or-file",
        routes=MappingProxyType({
            "text": Route("litellm", "vertex_ai/", file_only=True, vertex=True),
            "image": Route("litellm", "vertex_ai/", file_only=True, vertex=True),
            # A Gemini voice on Cloud TTS runs on Vertex, and a key is refused it
            # ("Permission 'aiplatform.endpoints.predict' denied", measured 6 Nov 2026), even one
            # that reaches WaveNet and Chirp 3 HD. With a key, Gemini voices are the Gemini API's.
            # Cloud TTS has no 3.8 voices: `gemini-3.8-flash-tts` and `-flash-lite-tts` are "not
            # supported" there (7 Nov 2026); they are the Gemini API's alone.
            "audio": Route("google-tts", file_only_models=("gemini-",)),
            "ocr": Route("google-vision"),
            "embed": Route("vertex-embeddings", file_only=True),
        }),
        fields=(
            Field("project", "Project", needed="file", hint="The Google Cloud project that is billed"),
            Field("location", "Location", needed="file", default="global",
                  choices=("global", "europe-west1", "us-central1")),
        ),
        json_mode="native",
        params=_frozen({"image": {"imageConfig": {"imageSize": "1K"}}}),
        timeouts=MappingProxyType({"text": 90, "image": 180, "audio": 30, "ocr": 15}),
        image=_frozen({"responseFormat": None, "size": "fixed", "seed": "ignored", "references": 14}),
        audio=_frozen({"encoding": "LINEAR16",
                       "wire": {"zh-Hans-CN": "cmn-CN", "zh-Hant-TW": "cmn-TW"},
                       "anyVoice": {"ar-XA": "ar-EG"}}),
        lister="google-cloud",
        # The set the owner runs: everything Acervo does, from one account. Vertex lists nothing a
        # key or a file can read cheaply, and Cloud TTS lists no Gemini voice, so those are kept as
        # they are; the text and pictures, and the Gemini voices, come only with the file.
        ready=(
            Ready("text", "gemini-3.8-flash", listed=False),
            Ready("text", "gemini-3.5-flash", listed=False),
            Ready("image", "gemini-3.1-flash-lite-image", listed=False),
            Ready("audio", "Wavenet", allowance=_per(4_000_000, "characters", "month")),
            Ready("audio", "Chirp3-HD", allowance=_per(1_000_000, "characters", "month")),
            Ready("audio", "gemini-3.1-flash-tts-preview", direction=True, listed=False),
            Ready("audio", "gemini-2.5-flash-tts", direction=True, listed=False),
            Ready("ocr", "document-text-detection", allowance=_per(1000, "photos", "month")),
            Ready("embed", "gemini-embedding-2", listed=False),
        ),
        key_url="https://console.cloud.google.com/apis/credentials",
        usage_url="https://console.cloud.google.com/billing?project={project}",
    ),
    Family(
        # Voices only. Eleven v3 and v4 take a direction as a free-text tag in square brackets at the
        # head of the words — ElevenLabs' own guide shows `[Warm, conversational tone]` — so a
        # direction is a tag here, and an older model (multilingual v2, flash) is a plain voice.
        #
        # Facts measured on the free plan, 6 Nov 2026: `wav_24000` is the best master it allows
        # (44.1 kHz PCM and WAV need Pro, 192 kbps MP3 needs Creator, each refused with a 403), and
        # every model takes `language_code`. A month's credits spent is a 402
        # `insufficient_credits`, which is an allowance spent rather than a refusal
        # (`elevenlabs.py`). The free plan is for non-commercial use, with attribution.
        #
        # Eleven v4 alone is added: heard blind, 7 Nov 2026, it carried a feeling on every example and
        # read no tag aloud, where v3 lost the feeling on 14 of 15, got 4 of 9 Spanish sentences
        # wrong and read its tag aloud once (`experiments/expressive-voice/`).
        id="elevenlabs", label="ElevenLabs", group="Popular",
        hint="Voices that take a direction",
        routes=MappingProxyType({"audio": Route("elevenlabs")}),
        # `direction: tag`: sent the short form of a direction, which is billed as words are
        # (`pronunciation/speak.Direction`).
        audio=_frozen({"format": "wav_24000", "direction": "tag"}),
        timeouts=MappingProxyType({"audio": 30}),
        lister="elevenlabs",
        ready=(Ready("audio", "eleven_v4", direction=True),),
        key_url="https://elevenlabs.io/app/settings/api-keys",
        usage_url="https://elevenlabs.io/app/usage",
    ),
    Family(
        # Plain voices: Azure's styles are a fixed SSML list, not a free-text direction. The key
        # belongs to one region's Speech resource and answers only there, so the region is a
        # setting. Written from Microsoft's REST reference; see `azure_speech.py`.
        id="azure-speech", label="Azure Speech", group="Popular",
        hint="Voices in over a hundred languages",
        key_label="Key",
        routes=MappingProxyType({"audio": Route("azure-speech")}),
        fields=(Field("region", "Region", hint="As Keys and Endpoint shows it, such as westeurope"),),
        audio=_frozen({"format": "riff-24khz-16bit-mono-pcm"}),
        timeouts=MappingProxyType({"audio": 30}),
        lister="azure-speech",
        key_url="https://portal.azure.com/#create/Microsoft.CognitiveServicesSpeechServices",
        usage_url="https://portal.azure.com/#view/Microsoft_Azure_CostManagement/Menu/~/overview",
    ),
    Family(
        id="mistral", label="Mistral", group="Popular", hint="Text",
        routes=_text_and_embed("mistral/"), json_mode="native",
        list_url="https://api.mistral.ai/v1",
        key_url="https://console.mistral.ai/api-keys",
        usage_url="https://admin.mistral.ai/organization/usage",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        id="deepseek", label="DeepSeek", group="Popular", hint="Text",
        routes=_text("deepseek/"), json_mode="native",
        list_url="https://api.deepseek.com",
        key_url="https://platform.deepseek.com/api_keys",
        usage_url="https://platform.deepseek.com/usage",
        timeouts=MappingProxyType({"text": 60}),
    ),
    # ── on your own machines ──
    Family(
        # No credential, but an address: the provider answers only where a server is listening.
        id="ollama", label="Ollama", group="On your own machines",
        hint="Text from a model on your computer",
        credential="none",
        routes=_text_and_embed("ollama_chat/"), json_mode="native", lister="ollama",
        fields=(Field("baseUrl", "Address", default="http://localhost:11434",
                      hint="Where Ollama answers"),),
        base_url="{baseUrl}", embed_url="{baseUrl}/v1",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        id="lm-studio", label="LM Studio", group="On your own machines",
        hint="Text from a model on your computer",
        credential="none",
        routes=_text_and_embed("openai/"),
        fields=(Field("baseUrl", "Address", default="http://localhost:1234/v1",
                      hint="Where LM Studio answers"),),
        base_url="{baseUrl}", list_url="{baseUrl}",
        timeouts=MappingProxyType({"text": 60}),
    ),
    Family(
        # Anything that answers OpenAI's speech route: Kokoro-FastAPI (port 8880) and Speaches,
        # which serves Piper. Kokoro on a Mac's CPU reads a word in about a second (measured,
        # 6 Nov 2026). Voices are the server's own list; their names say their language.
        id="speech-server", label="Speech server", group="On your own machines",
        hint="Kokoro or Piper voices on your computer",
        credential="optional",
        routes=MappingProxyType({"audio": Route("openai-speech")}),
        fields=(Field("baseUrl", "Address", default="http://localhost:8880/v1",
                      hint="Where the speech server answers"),),
        base_url="{baseUrl}", list_url="{baseUrl}",
        audio=_frozen({"format": "wav"}),
        timeouts=MappingProxyType({"audio": 60}),
        lister="speech-server",
        ready=(Ready("audio", "kokoro"),),
    ),
    Family(
        # A Mac drawing with Draw Things, its API server switched on (HTTP, port 7860). It lists
        # no models, and says which it has loaded; see `a1111.py` for how it differs from A1111.
        id="draw-things", label="Draw Things", group="On your own machines",
        hint="Pictures drawn on your Mac",
        credential="none",
        routes=MappingProxyType({"image": Route("a1111")}),
        fields=(Field("baseUrl", "Address", default="http://localhost:7860",
                      hint="Where Draw Things' API server answers"),),
        base_url="{baseUrl}",
        image=_frozen({"size": "native", "seed": "native", "modelField": "model"}),
        timeouts=MappingProxyType({"image": 300}),
        lister="draw-things",
    ),
    Family(
        # Forge or A1111 on a machine with a GPU. Written from A1111's API reference and not yet
        # tried: the same route as Draw Things, choosing its model through `override_settings`.
        id="a1111", label="Forge or A1111", group="On your own machines",
        hint="Pictures drawn on a computer with a graphics card",
        credential="none",
        routes=MappingProxyType({"image": Route("a1111")}),
        fields=(Field("baseUrl", "Address", default="http://localhost:7860",
                      hint="Where its API answers (started with --api)"),),
        base_url="{baseUrl}",
        image=_frozen({"size": "native", "seed": "native", "modelField": "override"}),
        timeouts=MappingProxyType({"image": 300}),
        lister="a1111",
    ),
    # ── any compatible service ──
    Family(
        # Anything that speaks OpenAI's chat route. Whether it understands JSON mode is the one
        # fact the owner has to say, because nothing about the address tells.
        id="openai-compatible", label="Any compatible service", group="Any compatible service",
        hint="Give its address and key",
        credential="optional",
        routes=_text_and_embed("openai/"),
        fields=(
            _BASE_URL,
            Field("jsonMode", "Understands JSON mode", needed="never", default="prompt",
                  choices=("native", "prompt")),
        ),
        base_url="{baseUrl}", list_url="{baseUrl}",
        timeouts=MappingProxyType({"text": 60}),
    ),
)

_BY_ID = {family.id: family for family in FAMILIES}


def find(identifier: str) -> Family:
    """The family by id. KeyError for one this release does not know."""
    return _BY_ID[identifier]


def _check() -> None:
    for family in FAMILIES:
        assert family.group in GROUPS, family.id
        assert all(family.serves(one.kind) for one in family.ready), family.id
        assert family.credential in CREDENTIALS, family.id
        assert family.json_mode in JSON_MODES, family.id
        assert set(family.routes) <= set(KINDS), family.id


_check()
