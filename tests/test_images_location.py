"""Pictures in the chat (image_search) and the user's location (window GPS, this computer, IP address)."""

import asyncio
import json

import httpx

from conftest import API, data
from secondme.application.brain.runtime import _found_images, _location_text
from secondme.infrastructure.services.location import LocationService
from secondme.infrastructure.services.web_search import WebSearch


class Store:
    def __init__(self, **values):
        self.values = values

    def get(self):
        return self.values


def test_duckduckgo_images():
    def handler(request: httpx.Request):
        if request.url.path == "/":
            return httpx.Response(200, text="<script>vqd='4-123456'</script>")
        assert request.url.path == "/i.js" and request.url.params["vqd"] == "4-123456"
        return httpx.Response(200, json={"results": [
            {"title": "Cat <b>one</b>", "image": "https://img.example/cat1.jpg", "thumbnail": "//tse.example/t1",
             "url": "https://site.example/cat1"},
            {"title": "dup", "image": "https://img.example/cat1.jpg"},
            {"title": "bad", "image": "javascript:alert(1)"},
            {"title": "Cat two", "image": "https://img.example/cat2.jpg", "url": "https://site.example/cat2"}]})

    web = WebSearch(Store(), "duckduckgo", transport=httpx.MockTransport(handler))
    images = asyncio.run(web.search_images("cats", 5))
    assert [i["image"] for i in images] == ["https://img.example/cat1.jpg", "https://img.example/cat2.jpg"]
    assert images[0] == {"title": "Cat one", "image": "https://img.example/cat1.jpg", "thumbnail": "https://tse.example/t1",
                         "source": "https://site.example/cat1"}


def test_images_fall_back_to_wikimedia_commons():
    def handler(request: httpx.Request):
        if request.url.host == "duckduckgo.com":
            return httpx.Response(403)
        assert request.url.host == "commons.wikimedia.org"
        return httpx.Response(200, json={"query": {"pages": {
            "2": {"index": 2, "title": "File:Cat b.png", "imageinfo": [{"thumburl": "https://upload.example/b.png",
                                                                        "descriptionurl": "https://commons.example/b"}]},
            "1": {"index": 1, "title": "File:Cat a.jpg", "imageinfo": [{"thumburl": "https://upload.example/a.jpg",
                                                                        "descriptionurl": "https://commons.example/a"}]}}}})

    web = WebSearch(Store(), "duckduckgo", transport=httpx.MockTransport(handler))
    images = asyncio.run(web.search_images("cat", 2))
    assert [(i["title"], i["image"]) for i in images] == [("Cat a", "https://upload.example/a.jpg"),
                                                         ("Cat b", "https://upload.example/b.png")]


def test_found_images_reads_the_full_tool_result():
    class Execution:
        def __init__(self, name, result, is_error=False):
            self.name, self.result, self.is_error = name, result, is_error

    pics = [{"title": f"cat {n}", "image": f"https://img.example/{n}.jpg" + "?x" * 200} for n in range(5)]
    executions = [Execution("web_search", "[]"), Execution("image_search", json.dumps(pics)),
                  Execution("image_search", "No pictures", is_error=True)]
    assert _found_images(executions) == pics  # longer than the 1500 characters tool_calls keeps


def test_report_and_current_location(tmp_path):
    def handler(request: httpx.Request):
        assert request.url.host == "nominatim.openstreetmap.org"
        return httpx.Response(200, json={"display_name": "Nilüfer, Bursa, Türkiye",
                                         "address": {"town": "Nilüfer", "province": "Bursa", "country": "Türkiye"}})

    service = LocationService(tmp_path, is_server=True, transport=httpx.MockTransport(handler))
    assert service.current("u1") is None
    here = asyncio.run(service.report("u1", 40.2134567, 28.9876543, 25.4))
    assert here["source"] == "gps" and here["accuracy_m"] == 25 and here["city"] == "Nilüfer"
    assert service.current("u1")["address"] == "Nilüfer, Bursa, Türkiye"
    assert service.current("u2") is None  # never someone else's location
    # it survives a restart
    assert LocationService(tmp_path, is_server=True).current("u1")["latitude"] == 40.213457
    assert "Nilüfer, Bursa, Türkiye" in _location_text(here) and "GPS" in _location_text(here)


def test_refresh_uses_the_ip_address_when_windows_location_is_off(tmp_path, monkeypatch):
    def handler(request: httpx.Request):
        assert request.url.host == "ipwho.is"
        return httpx.Response(200, json={"success": True, "latitude": 40.19, "longitude": 29.06, "city": "Bursa",
                                         "region": "Bursa", "country": "Turkey", "timezone": {"id": "Europe/Istanbul"}})

    service = LocationService(tmp_path, is_server=False, transport=httpx.MockTransport(handler))

    async def no_windows_location():
        return None

    monkeypatch.setattr(service, "_windows_location", no_windows_location)
    here = asyncio.run(service.refresh())
    assert here["source"] == "ip" and here["city"] == "Bursa" and here["timezone"] == "Europe/Istanbul"
    assert service.current("anyone")["city"] == "Bursa"  # this computer's location, for its local users


def test_location_endpoints(client, monkeypatch):
    container = client.app.state.container

    async def no_place(latitude, longitude):
        return {"city": "Bursa", "region": "", "country": "Türkiye", "address": "Bursa, Türkiye"}

    monkeypatch.setattr(container.location, "_place", no_place)
    here = data(client.post(f"{API}/location", json={"latitude": 40.19, "longitude": 29.06, "accuracy": 30}))
    assert here["address"] == "Bursa, Türkiye"
    assert data(client.get(f"{API}/location"))["location"]["source"] == "gps"
    assert client.post(f"{API}/location", json={"latitude": 123, "longitude": 0}).status_code == 422
