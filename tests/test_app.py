import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from cinephiles.server import App
from cinephiles.store import Store
from cinephiles.media import BASE, run, probe, capabilities, tracks
from cinephiles.engine import metrics, preview


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.video = cls.root / "película 'A' 🎬.mkv"
        (cls.root / "es.srt").write_text("1\n00:00:00,200 --> 00:00:02,000\nHola\n", encoding="utf8")
        run(BASE + ["-f",
                    "lavfi",
                    "-i",
                    "testsrc2=s=320x180:d=4",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=d=4",
                    "-i",
                    cls.root / "es.srt",
                    "-map",
                    "0",
                    "-map",
                    "1",
                    "-map",
                    "1",
                    "-map",
                    "2",
                    "-metadata:s:a:1",
                    "language=spa",
                    "-c:v",
                    "libx264",
                    "-g",
                    "25",
                    "-c:a",
                    "aac",
                    "-c:s",
                    "srt",
                    cls.video])
        cls.original = cls.video.read_bytes()
        cls.cap = capabilities()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = App(self.temp.name)
        self.s = self.app.s
        self.q = self.app.q
        self.addCleanup(self.s.db.close)
        self.m = self.s.register(probe(self.video))
        self.ids = [self.m["id"]]
        self.cfg = dict(self.s.cfg["profiles"]["HD"], tool="video", speed="fast", sample=0, start=0, length=2)

    def tearDown(self):
        self.assertEqual(self.original, self.video.read_bytes())

    def wait(self):
        start = time.time()
        while True:
            # Leer el fin del lote solo cuando el planificador haya liberado el bloqueo.
            with self.s.lock:
                if not self.q.live:
                    return
            time.sleep(.03)
            self.assertLess(time.time() - start, 100)

    def job(self, ids=None, **kwargs):
        self.q.prepare(ids or self.ids, dict(self.cfg, **kwargs), True)
        self.q.action("start")
        self.wait()
        j = list(self.q.jobs.values())[-1]
        self.assertEqual("done", j["status"], j.get("error"))
        return [self.s.get(i) for i in j["outputs"]]

    def test_video_name(self):
        name = "Película 🎬 {res} {codec} {idioma}.MP4"
        cfg = dict(self.cfg, outputName=name)
        expected = "Película 🎬 180p HEVC spa.mkv"
        self.assertEqual(expected, self.q.prepare(self.ids, cfg)[0]["outputName"])
        out = self.job(outputName=name)[0]
        self.assertEqual(out["name"], expected)
        original = Path(out["path"]).read_bytes()
        repeated = self.job(outputName=name)[0]
        self.assertEqual(repeated["name"], expected.replace(".mkv", " (1).mkv"))
        self.assertEqual(original, Path(out["path"]).read_bytes())
        sample = self.job(outputName="Viaje.mkv", format="mp4", sample=30)[0]
        self.assertEqual("Viaje - muestra.mp4", sample["name"])
        self.assertEqual(self.video.stem+" - video.mkv", self.q.prepare(self.ids, self.cfg)[0]["outputName"])

    def test_batch_names(self):
        cfg = dict(self.cfg, outputName="Mi serie")
        plans = self.q.prepare(self.ids * 2, cfg, True)
        self.q.action("start")
        self.wait()
        for j, p, n in zip(self.q.jobs.values(), plans, ("01", "02")):
            self.assertEqual("Mi serie - "+n+".mkv", p["outputName"])
            self.assertEqual(p["outputName"], self.s.get(j["outputs"][0])["name"])
        cfg.update(outputName="{n} {titulo} {formato} {firma}")
        name = self.q.prepare(self.ids * 2, cfg)[1]["outputName"]
        self.assertEqual(name, f"02 {self.video.stem} MKV {self.s.cfg['signature']}.mkv")

    def test_unsafe_name(self):
        for name in ("../fuera", "/tmp/copia", r"carpeta\nombre", ".", "..", ".mkv",
                     "AUX", "nulo\x00x", "🎬"*65, "{idioma}"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.q.prepare(self.ids, dict(self.cfg, outputName=name, audioIds=[]), True)
        self.assertFalse(self.q.jobs)

    def test_encoders(self):
        for enc in self.cap["enc"]:
            with self.subTest(enc=enc):
                out = self.job(encoder=enc, audio="copy")[0]
                self.assertEqual(len(tracks(out, "audio")), 2)
                self.assertEqual(len(tracks(out, "subtitle")), 1)
                self.assertEqual(out["video"]["h"], 180)

    def test_twopass(self):
        for enc in ("libx264", "libx265", "libaom-av1", "libvpx-vp9"):
            if enc not in self.cap["enc"]:
                continue
            with self.subTest(enc=enc):
                out = self.job(encoder=enc, mode="size", mb=.28, audioIds=[1])[0]
                self.assertLess(out["size"], .35e6)
        self.job(mode="percent", percent=25, audioIds=[], subIds=[])

    def test_tools(self):
        self.job(encoder="copy", format="mp4", audio="copy")
        self.job(tool="cut", encoder="libx264", start=.4)
        self.job(tool="audio", track=1)
        self.job(tool="sub", track=3, subformat="srt")
        for tool in ("frame", "thumb"):
            self.job(tool=tool, start=1)
        self.assertGreater(len(self.job(tool="split", encoder="copy", audio="copy", subIds=[])), 1)
        self.job(ids=self.ids * 2, tool="join", encoder="copy", audio="copy")
        self.job(encoder="libx264", burn=3, normalize=True, lang="spa")
        ext = self.s.register(probe(self.root / "es.srt"))
        self.job(encoder="libx264", externalId=ext["id"], defaultSub=-1)

    def test_compare(self):
        out = self.job(sample=30)[0]
        self.assertTrue(preview(out, 0))
        self.assertTrue(preview(out, 0, True))
        self.assertTrue(metrics(self.m, out, 0, self.cap["metrics"]))

    def test_batch(self):
        self.q.prepare(self.ids * 2, self.cfg, True)
        self.q.action("start")
        self.wait()
        a, b = self.q.jobs.values()
        self.assertEqual([a["status"], b["status"]], ["done", "done"])
        self.assertNotEqual(self.s.get(a["outputs"][0])["path"], self.s.get(b["outputs"][0])["path"])

    def test_cancel(self):
        self.q.prepare(self.ids, self.cfg, True)
        self.q.action("start")
        i = next(iter(self.q.jobs))
        for _ in range(100):
            if self.q.live.get(i):
                break
            time.sleep(.01)
        self.assertTrue(self.q.live.get(i))
        if self.cap["pause"]:
            self.q.action("pause", i)
            self.q.action("resume", i)
        self.q.action("cancel", i)
        self.wait()
        self.assertEqual(self.q.jobs[i]["status"], "cancelled")
        self.assertFalse(list(Path(self.s.cfg["output"]).iterdir()))

    def test_invalid(self):
        bad = self.root / "roto.mp4"
        bad.write_bytes(b"no")
        with self.assertRaises(ValueError):
            probe(bad)
        with self.assertRaises(ValueError):
            self.q.prepare(self.ids, dict(self.cfg, format="webm"))
        with patch("cinephiles.queue.shutil.disk_usage") as disk:
            disk.return_value.free = 0
            self.q.prepare(self.ids, self.cfg, True)
            self.q.action("start")
            self.wait()
            self.assertIn("Espacio insuficiente", next(iter(self.q.jobs.values()))["error"])

    def test_persistence(self):
        self.s.settings(dict(self.s.cfg, lang="spa"))
        self.cfg.update(outputName="Pendiente {res}")
        self.q.prepare(self.ids, self.cfg, True)
        j = next(iter(self.q.jobs.values()))
        self.s.save("jobs", dict(j, status="running"))
        fresh = Store(self.temp.name)
        self.assertEqual(fresh.cfg["lang"], "spa")
        self.assertEqual(fresh.items["jobs"][j["id"]]["status"], "waiting")
        self.assertEqual(fresh.items["jobs"][j["id"]]["plan"]["outputName"], "Pendiente 180p.mkv")
        fresh.db.close()

    def test_report(self):
        r = self.s.report(dict(ids=self.ids, author="G", forward=True, original="A", credit="Autor",
                               movies=1, episodes=0, docs=0, title="Prueba", organizer="G"))
        self.assertIn("APORTE REENVIADO", r["message"])
        self.assertIn("A · Autor", r["message"])
        self.assertFalse(r["delivered"])
        self.assertTrue(self.app.api("deliver", r)["delivered"])

    def test_rename(self):
        d = dict(
            ids=self.ids,
            title="A",
            year="",
            series="",
            season="",
            lang="",
            template="{n} {titulo}",
            folder="cine")
        d["apply"] = self.s.rename(d)
        self.s.rename(d)
        self.assertTrue(Path(d["apply"][0]["dest"]).is_file())
        self.s.rename(dict(undo=True, apply=self.s.rename(dict(undo=True))))

    def test_batch_order_and_limits(self):
        self.s.settings(dict(self.s.cfg, workers=2))
        self.q.prepare(self.ids * 3, self.cfg, True)
        a, b, c = list(self.q.jobs)
        self.q.action("up", b)
        self.assertLess(self.q.jobs[b]["order"], self.q.jobs[a]["order"])
        self.q.action("remove", a)
        self.q.action("start")
        self.assertEqual(len(self.q.live), 2)
        self.wait()
        self.assertTrue(all(x["status"] == "done" for x in self.q.jobs.values()))
        self.assertFalse(self.q.enabled)

    def test_resolution_audio_and_formats(self):
        out = self.job(height=90, depth=10, fps=20, encoder="libx265", audioIds=[2], defaultSub=3)[0]
        self.assertEqual((out["video"]["w"], out["video"]["h"]), (160, 90))
        self.assertIn("10", out["video"]["pix"])
        self.assertEqual(tracks(out, "audio")[0]["lang"], "spa")
        self.assertTrue(tracks(out, "subtitle")[0]["default"])
        self.job(encoder="libvpx-vp9", format="webm", audio="libopus")
        self.job(encoder="libx264", format="avi", audio="libmp3lame", subIds=[])
        self.job(encoder="libx264", format="mov", audio="aac")

    def test_sample_real(self):
        source = self.root / "largo.mp4"
        run(BASE + ["-f", "lavfi", "-i", "testsrc2=s=160x90:r=10:d=65", "-c:v", "libx264", source])
        m = self.s.register(probe(source))
        for n in (30, 60):
            out = self.job(ids=[m["id"]], sample=n, encoder="libx264")[0]
            self.assertAlmostEqual(out["duration"], n, delta=.2)
            self.assertLess(out["size"], m["size"])

    def test_conflict(self):
        d = dict(
            ids=self.ids,
            title="B",
            year="",
            series="",
            season="",
            lang="",
            template="{titulo}",
            folder="")
        d["apply"] = self.s.rename(d)
        dest = Path(d["apply"][0]["dest"])
        dest.write_text("reservado")
        with self.assertRaises(ValueError):
            self.s.rename(d)
        self.assertEqual(dest.read_text(), "reservado")

    def test_changed_source(self):
        bad = self.root / "cambiado.mkv"
        bad.write_bytes(self.original)
        m = self.s.register(probe(bad))
        self.q.prepare([m["id"]], self.cfg, True)
        bad.write_bytes(b"otro contenido")
        self.q.action("start")
        self.wait()
        self.assertEqual(next(iter(self.q.jobs.values()))["status"], "failed")
        self.assertEqual(bad.read_bytes(), b"otro contenido")
