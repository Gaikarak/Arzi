"""Hear a video in your language: what is measured, refused and limited before Sarvam Dubbing is asked."""
import io
import struct
from dataclasses import replace
from types import SimpleNamespace as N

import httpx
import pytest

from app import content_studio, main, sarvam_client as sc, video
from app.lang import LANGS


def box(kind, *inside):
    data = b"".join(inside)
    return struct.pack(">I4s", len(data) + 8, kind) + data


def head(seconds, new=False):
    return struct.pack(">B3xQQIQ", 1, 0, 0, 1000, int(seconds * 1000)) if new else struct.pack(">B3xIIII", 0, 0, 0, 1000, int(seconds * 1000))


def film(seconds=20, sound=True, says=None, last=True, new=False):
    """A tiny MP4 without pictures: only what describes it. `says` is a movie header that tells something else."""
    track = lambda kind: box(b"trak", box(b"mdia", box(b"mdhd", head(seconds, new)), box(b"hdlr", b"\0" * 8 + kind + b"\0" * 12)))
    moov = box(b"moov", box(b"mvhd", head(seconds if says is None else says, new)), track(b"vide"), track(b"soun") if sound else b"")
    parts = [box(b"mdat", b"x" * 5000), moov] if last else [moov, box(b"mdat", b"x" * 5000)]
    return b"".join([box(b"ftyp", b"isom"), *parts])


class Dubbing:
    """Stands in for Sarvam Dubbing."""
    def __init__(self):
        self.made, self.sent, self.started, self.fail = [], [], [], None
        self.now = N(status="in_progress", progress=40, error_message=None)
        self.exports = []

    def create(self, **k):
        if self.fail:
            raise self.fail
        self.made.append(k)
        return N(data=N(job_id=f"job{len(self.made)}", upload_url="https://store/in"))

    def upload(self, url, f, **k):
        self.sent.append(f.read())

    def start(self, job, **k):
        self.started.append(job)

    def get_live_status(self, job, **k):
        return N(data=self.now)

    def get_export_status(self, job, **k):
        return N(data=N(exports=self.exports))


@pytest.fixture
def dubbing(monkeypatch):
    d = Dubbing()
    monkeypatch.setattr(main, "S", replace(main.S, api_key="k", dubs_per_day=2, dub_minutes=15))
    monkeypatch.setattr(sc, "client", lambda s: N(dubbing=d))
    return d


def send(web, data, lang="ta-IN"):
    return web.post("/api/video", files={"film": ("v.mp4", data, "video/mp4")}, data={"lang": lang})


@pytest.mark.parametrize("last", [True, False])
@pytest.mark.parametrize("new", [True, False])
def test_the_length_is_read_from_the_file_wherever_its_header_stands(last, new):
    assert video.measure(io.BytesIO(film(42.5, last=last, new=new))) == (42.5, True)


def test_a_file_that_calls_itself_short_is_measured_by_its_tracks():
    assert video.measure(io.BytesIO(film(600, says=5)))[0] == 600


@pytest.mark.parametrize("data", [b"", b"hello", b"\xff\xd8" + b"x" * 90, film()[:40], box(b"ftyp", b"isom") + struct.pack(">I4s", 3, b"moov") + b"x" * 30,
                                  box(b"ftyp", b"isom") + box(b"moov", box(b"mvhd", b"\1"))])
def test_broken_files_are_refused_and_not_sent(web, dubbing, data):
    assert video.measure(io.BytesIO(data)) == (0, False)
    if data:
        assert send(web, data).json()["detail"] == "video_bad"
    assert not dubbing.made


def test_a_video_goes_to_dubbing_whole_in_the_persons_language(web, dubbing, fresh):
    r = send(web, film(), "od-IN")
    assert r.status_code == 200 and r.json() | {"id": ""} == {"id": "", "state": "working", "progress": 0, "lang": "od-IN"}
    assert dubbing.made[0]["target_language_codes"] == ["or-IN"] and dubbing.made[0]["register"] == "formal" and dubbing.made[0]["export_options"] == ["video"]
    assert dubbing.made[0]["voice_cloning"] is True   # the speaker still sounds like themselves
    assert dubbing.sent == [film()] and dubbing.started == ["job1"]
    assert "job1" not in r.text
    assert web.get("/api/video").json()["progress"] == 40


@pytest.mark.parametrize("data, code", [(film(75), "video_long"), (film(600, says=5), "video_long"), (film(sound=False), "video_bad")])
def test_what_would_waste_minutes_is_refused_before_sarvam_is_asked(web, dubbing, data, code):
    r = send(web, data)
    assert r.status_code == 422 and r.json()["detail"] == code and not dubbing.made


def test_only_languages_that_dubbing_speaks_are_offered(web, dubbing):
    assert send(web, film(), "ur-IN").status_code == 422 and not dubbing.made
    assert set(web.get("/api/setup").json()["video"]) == set(content_studio.LANGS) <= set(LANGS)


def test_the_day_has_a_limit_for_everyone_together(web, dubbing):
    assert [send(web, film()).status_code for _ in range(3)] == [200, 200, 429]
    web.cookies.clear()
    assert send(web, film()).json()["detail"] == "video_limit" and len(dubbing.made) == 2


def test_the_free_minutes_have_a_limit_and_deleting_does_not_give_them_back(web, dubbing, monkeypatch):
    monkeypatch.setattr(main, "S", replace(main.S, dubs_per_day=99, dub_minutes=1))
    assert send(web, film(40)).status_code == 200
    assert web.delete("/api/me").status_code < 300
    assert web.get("/api/video").json() is None
    assert send(web, film(40)).status_code == 429 and send(web, film(15)).status_code == 200


def test_a_video_that_could_not_be_sent_gives_its_place_back(web, dubbing):
    dubbing.fail = RuntimeError("down")
    assert [send(web, film()).status_code for _ in range(2)] == [502, 502]
    dubbing.fail = None
    assert send(web, film()).status_code == 200


def test_the_finished_video_comes_through_arzi_and_only_to_its_owner(web, dubbing, monkeypatch):
    seen = []
    monkeypatch.setattr(video, "transport", httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200, content=b"new voice"))[1]))
    token = send(web, film()).json()["id"]
    assert web.get(f"/api/video/{token}/file").status_code == 409
    dubbing.now = N(status="completed", progress=100, error_message=None)
    assert web.get(f"/api/video/{token}").json()["state"] == "working", "the file comes a little later"
    dubbing.exports = [N(export_type="video", status="completed", download_url="https://store/out?sig=1")]
    r = web.get(f"/api/video/{token}")
    assert r.json()["state"] == "ready" and "store" not in r.text
    r = web.get(f"/api/video/{token}/file")
    assert r.content == b"new voice" and r.headers["content-type"] == "video/mp4" and seen == ["https://store/out?sig=1"]
    web.cookies.clear()
    assert web.get(f"/api/video/{token}").status_code == web.get(f"/api/video/{token}/file").status_code == 404


def test_a_failed_job_says_so(web, dubbing):
    token = send(web, film()).json()["id"]
    dubbing.now = N(status="failed", progress=30, error_message="no speech")
    assert web.get(f"/api/video/{token}").json()["state"] == "failed"
    assert web.get(f"/api/video/{token}/file").status_code == 409


def test_without_a_key_nothing_is_offered(web):
    assert web.get("/api/setup").json()["video"] == [] and web.get("/api/video").json() is None
    assert send(web, film()).status_code == 503


def test_the_film_of_the_first_page_is_sent_the_same_way(dubbing):
    job = content_studio.send(io.BytesIO(b"film"), "video/mp4", ["hi-IN", "od-IN"], 30, main.S, source="en-IN", export="audio", name="arzi-howto")
    assert job == "job1" and dubbing.sent == [b"film"] and dubbing.started == ["job1"]
    made = dubbing.made[0]
    assert made["source_language_code"] == "en-IN" and made["target_language_codes"] == ["hi-IN", "or-IN"] and made["export_options"] == ["audio"]
