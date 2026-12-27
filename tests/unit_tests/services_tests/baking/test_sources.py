import httpx
import pytest

from mealie.services.baking import sources
from mealie.services.baking.sources import SourceImportError, fetch_page

URL = "https://www.thefreshloaf.com/node/1/formula"


def use_site(monkeypatch, handler):
    monkeypatch.setattr(sources, "_transport", lambda: httpx.MockTransport(handler))


def site(robots: tuple[int, str] = (200, "User-agent: *\nAllow: /\n"), page: tuple[int, str] = (200, "<h1>Bread</h1>")):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        status, body = robots if request.url.path == "/robots.txt" else page
        return httpx.Response(status, text=body)

    return handler, seen


@pytest.mark.asyncio
async def test_fetch_reads_page_after_robots(monkeypatch):
    handler, seen = site()
    use_site(monkeypatch, handler)
    assert await fetch_page(URL) == "<h1>Bread</h1>"
    assert [r.url.path for r in seen] == ["/robots.txt", "/node/1/formula"]
    assert seen[1].headers["User-Agent"] == sources.USER_AGENT


@pytest.mark.asyncio
async def test_fetch_obeys_robots(monkeypatch):
    handler, seen = site(robots=(200, "User-agent: *\nDisallow: /node/\n"))
    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError) as error:
        await fetch_page(URL)
    assert error.value.status_code == 403
    assert len(seen) == 1


@pytest.mark.asyncio
async def test_fetch_without_robots_file(monkeypatch):
    handler, _ = site(robots=(404, ""))
    use_site(monkeypatch, handler)
    assert await fetch_page(URL) == "<h1>Bread</h1>"


@pytest.mark.asyncio
@pytest.mark.parametrize("status, expected", [(403, 403), (429, 403), (503, 403), (404, 400)])
async def test_fetch_reports_blocks(monkeypatch, status: int, expected: int):
    handler, _ = site(page=(status, "no"))
    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError) as error:
        await fetch_page(URL)
    assert error.value.status_code == expected


@pytest.mark.asyncio
async def test_fetch_rejects_large_page(monkeypatch):
    handler, _ = site(page=(200, "x" * (sources.MAX_PAGE_BYTES + 1)))
    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError, match="too large"):
        await fetch_page(URL)


@pytest.mark.asyncio
async def test_fetch_network_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError) as error:
        await fetch_page(URL)
    assert error.value.status_code == 502


@pytest.mark.asyncio
@pytest.mark.parametrize("url", ["ftp://www.thefreshloaf.com/x", "thefreshloaf.com/node/1"])
async def test_fetch_needs_full_link(url: str):
    with pytest.raises(SourceImportError) as error:
        await fetch_page(url)
    assert error.value.status_code == 400


def test_source_for_url():
    assert sources.source_for_url(None) is None
    assert sources.source_for_url("https://example.com/bread") is None
    assert sources.source_for_url(URL).key == "fresh_loaf"


def test_transport_uses_the_safe_transport():
    assert isinstance(sources._transport(), sources.AsyncSafeTransport)


def test_plain_text_without_ingredients():
    with pytest.raises(SourceImportError) as error:
        sources.draft_from_plain_text("Mix everything and bake it.")
    assert error.value.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/node/1",
        "https://www.kingarthurbaking.com/recipes/bread",
        "ftp://www.thefreshloaf.com/node/1",
    ],
)
async def test_fetch_refuses_links_outside_the_sources(monkeypatch, url: str):
    handler, seen = site()
    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError) as error:
        await fetch_page(url)
    assert error.value.status_code == 400
    assert seen == []


@pytest.mark.asyncio
async def test_fetch_uses_the_source_host(monkeypatch):
    handler, seen = site()
    use_site(monkeypatch, handler)
    await fetch_page("http://thefreshloaf.com/node/1/formula?page=2")
    assert [str(r.url) for r in seen] == [
        "https://www.thefreshloaf.com/robots.txt",
        "https://www.thefreshloaf.com/node/1/formula?page=2",
    ]


@pytest.mark.asyncio
async def test_fetch_does_not_follow_a_redirect_to_another_site(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data"})

    use_site(monkeypatch, handler)
    with pytest.raises(SourceImportError) as error:
        await fetch_page(URL)
    assert error.value.status_code == 400
    assert [r.url.host for r in seen] == ["www.thefreshloaf.com", "www.thefreshloaf.com"]
