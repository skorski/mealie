"""Recipe sources for Bread and Pizza (PRD section 3.10).

Every import is one page for one user action. There is no crawling, no sitemap reading and no
scheduled refresh. A source in `browser_capture` mode is never contacted by the server: the user
pastes the page instead.
"""

import re
from dataclasses import dataclass, field
from urllib import robotparser
from urllib.parse import urlparse

import httpx

from mealie.core.config import get_app_settings
from mealie.core.root_logger import get_logger
from mealie.lang.providers import Translator
from mealie.pkgs.safehttp.transport import AsyncSafeTransport
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.recipe.recipe import RecipeDraft, RecipeStep
from mealie.schema.recipe.recipe_settings import RecipeSettings
from mealie.services.scraper import fresh_loaf, ingredient_sections

USER_AGENT = "MealieBreadLab/1.0 (+https://github.com/mealie-recipes/mealie)"
FETCH_TIMEOUT = 20
MAX_PAGE_BYTES = 5_000_000
_HTML_RE = re.compile(r"<\s*(?:html|body|div|script|ul|li|p|article|head)\b", re.I)


@dataclass(frozen=True)
class RecipeSource:
    key: str
    name: str
    home_url: str
    domains: tuple[str, ...]
    mode: str
    note: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)
    fetch_host: str | None = None
    """The only host that the server contacts for a `single_url` source."""

    def owns(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in self.domains)


SOURCES: tuple[RecipeSource, ...] = (
    RecipeSource(
        key="king_arthur",
        name="King Arthur Baking",
        home_url="https://www.kingarthurbaking.com/recipes",
        domains=("kingarthurbaking.com",),
        mode="browser_capture",
        note=(
            "The site terms do not allow automated access. Open a recipe in your browser, "
            "then paste the page source or the ingredient list here."
        ),
    ),
    RecipeSource(
        key="fresh_loaf",
        name="The Fresh Loaf",
        home_url="https://www.thefreshloaf.com/",
        domains=fresh_loaf.DOMAINS,
        mode="single_url",
        fetch_host="www.thefreshloaf.com",
        note="Paste the link to one post. Mealie reads that page only, and never the comments.",
    ),
)


class SourceImportError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def get_source(key: str) -> RecipeSource | None:
    return next((s for s in SOURCES if s.key == key), None)


def source_for_url(url: str | None) -> RecipeSource | None:
    if not url:
        return None
    return next((s for s in SOURCES if s.owns(url)), None)


def looks_like_html(text: str) -> bool:
    return bool(_HTML_RE.search(text[:5000]))


def _transport() -> AsyncSafeTransport:
    settings = get_app_settings()
    return AsyncSafeTransport(
        allow_hosts=settings.http_allow_list,
        deny_hosts=settings.http_disallow_list,
        timeout=FETCH_TIMEOUT,
    )


async def _get(client: httpx.AsyncClient, url: str) -> httpx.Response:
    return await client.get(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.5"})


def _fetch_target(url: str) -> tuple[RecipeSource, str, str]:
    """Return the source, the page URL and the robots.txt URL. Only the source's own host is contacted."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise SourceImportError(400, "Enter a full link that starts with https://.")
    source = source_for_url(url)
    if source is None or source.mode != "single_url" or not source.fetch_host:
        raise SourceImportError(400, "Mealie reads links only from the sources in the list.")
    base = f"https://{source.fetch_host}"
    page = base + (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    return source, page, f"{base}/robots.txt"


async def fetch_page(url: str) -> str:
    """Fetch one page after checking robots.txt. A block is reported, never worked around."""
    source, page_url, robots_url = _fetch_target(url)

    async def stay_on_source(request: httpx.Request) -> None:
        if not source.owns(str(request.url)):
            raise SourceImportError(
                400, f"The link goes to a page that is not on {source.name}. Paste the page instead."
            )

    try:
        async with httpx.AsyncClient(
            transport=_transport(),
            follow_redirects=True,
            timeout=FETCH_TIMEOUT,
            event_hooks={"request": [stay_on_source]},
        ) as client:
            robots = await _get(client, robots_url)
            if robots.status_code == 200:
                parser = robotparser.RobotFileParser()
                parser.parse(robots.text.splitlines())
                if not parser.can_fetch(USER_AGENT, page_url):
                    raise SourceImportError(
                        403, "This site does not allow automated reading of that page. Paste the page instead."
                    )
            response = await _get(client, page_url)
    except SourceImportError:
        raise
    except Exception as e:
        get_logger().info(f"Bread source fetch failed for {url}: {e}")
        raise SourceImportError(502, "Mealie could not open that page. Paste the page instead.") from e
    if response.status_code in (401, 403, 429) or response.status_code >= 500:
        raise SourceImportError(403, "The site blocked the request. Paste the page instead.")
    if response.status_code != 200:
        raise SourceImportError(400, f"The page returned status {response.status_code}.")
    if len(response.content) > MAX_PAGE_BYTES:
        raise SourceImportError(400, "The page is too large to read.")
    return response.text


def draft_from_plain_text(text: str) -> RecipeDraft:
    name, sections, steps = ingredient_sections.parse_plain_text(text)
    if not sections:
        raise SourceImportError(422, "No ingredient lines found in the pasted text.")
    return RecipeDraft(
        name=name or "Pasted Bread Formula",
        recipe_yield="1",
        recipe_ingredient=ingredient_sections.to_ingredients(sections),
        recipe_instructions=[RecipeStep(text=s) for s in steps],
    )


async def draft_from_pasted_html(
    html: str, url: str | None, repos: AllRepositories, translator: Translator
) -> RecipeDraft:
    """Read pasted page source with the schema.org scraper only. No AI and no network."""
    from mealie.services.scraper import cleaner
    from mealie.services.scraper.recipe_scraper import RecipeScraper
    from mealie.services.scraper.scraper_strategies import RecipeScraperPackage

    if url and fresh_loaf.is_fresh_loaf(url):
        try:
            return cleaner.clean(fresh_loaf.read_post(html, url), translator)
        except fresh_loaf.NoFormulaFoundError as e:
            raise SourceImportError(422, fresh_loaf.NO_FORMULA_MESSAGE) from e

    scraper = RecipeScraper(repos, translator, scrapers=[RecipeScraperPackage])
    draft, _ = await scraper.scrape(url or "", html)
    if draft is not None:
        return draft
    from bs4 import BeautifulSoup

    return draft_from_plain_text(BeautifulSoup(html, "html.parser").get_text("\n"))


async def build_draft(
    source: RecipeSource,
    url: str | None,
    text: str | None,
    repos: AllRepositories,
    translator: Translator,
) -> RecipeDraft:
    url = (url or "").strip() or None
    text = (text or "").strip() or None
    if url and not source.owns(url):
        raise SourceImportError(400, f"That link is not from {source.name}.")
    if source.mode == "browser_capture" and not text:
        raise SourceImportError(
            400,
            f"{source.name} does not allow automated access. Open the recipe in your browser, "
            "then paste the page source or the ingredient list.",
        )
    if not url and not text:
        raise SourceImportError(400, "Paste a link or the recipe text.")

    if text:
        draft = (
            await draft_from_pasted_html(text, url, repos, translator)
            if looks_like_html(text)
            else draft_from_plain_text(text)
        )
        # never download images for a pasted page
        draft.image = None
    else:
        assert url is not None
        from mealie.services.scraper import cleaner

        html = await fetch_page(url)
        try:
            draft = cleaner.clean(fresh_loaf.read_post(html, url), translator)
        except fresh_loaf.NoFormulaFoundError as e:
            raise SourceImportError(422, fresh_loaf.NO_FORMULA_MESSAGE) from e

    if url:
        draft.org_url = url
    draft.settings = RecipeSettings(public=False)
    draft.extras = {**(draft.extras or {}), "bakingSource": source.key}
    return draft
