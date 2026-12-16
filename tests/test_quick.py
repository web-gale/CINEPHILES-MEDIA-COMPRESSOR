import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cinephiles.acceleration import probe_android, route
from cinephiles.engine import command
from cinephiles.media import capabilities, plan, probe, run, BASE
from cinephiles.server import App
from cinephiles.store import Store


class Quick(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.app = App(self.root)
        self.addCleanup(self.app.s.db.close)
        self.c = dict(self.app.s.cfg["profiles"]["Rápido"], tool="video", sample=0)
        self.m = probe(Path("android/app/src/androidTest/assets/sample.mp4"))
        self.m["video"].update(w=640, h=360, fps=24)
        self.m.update(duration=6000, size=480_000_000)

    def test_360p_plan(self):
        p = plan(self.m, self.c)
        self.assertEqual((640, 360, 1, "h264"), (p["w"], p["h"], p["passes"], p["codec"]))
        self.assertEqual(308, p["budget"])
        self.assertTrue(334e6 < p["estimate"] < 337e6)
        self.assertEqual(1, plan(self.m, dict(self.c, mode="percent", percent=25))["passes"])
        for mode in ("size","percent"):
            hd = dict(self.app.s.cfg["profiles"]["HD"],mode=mode, mb=350)
            self.assertEqual(2,plan(self.m,hd)["passes"])
        self.assertIsNone(route("hw", 640, 358, 24, 307, self.c))

    def test_hardware_probe_and_command(self):
        def fake(args, timeout):
            if args[0]=="probe":
                return json.dumps({"streams":[{"width":640,"height":360,"codec_name":"h264","nb_read_frames":"6"}]})
            self.assertIn("-ndk_codec",args)
            self.assertIn("nv12",args)
        with patch.dict(os.environ,CINE_AVC_DEVICES='["test.encoder"]'):
            names={"h264_mediacodec"}
            self.assertIsNone(probe_android(names, lambda *a, **kw: '{"streams":[]}', ["ff"], "probe"))
            self.assertEqual("test.encoder",probe_android(names,fake,["ff"],"probe"))
        with patch.dict(capabilities(),android_avc="test.encoder"):
            p=plan(self.m,self.c)
        self.assertEqual("MediaCodec", p["engine"])
        p.update(duration=6000, ext="mkv")
        args=command([self.m],self.c,p,self.root,1,2)
        for opt in ("test.encoder","h264_mediacodec","308k","nv12"):
            self.assertIn(opt,args)
        for opt in ("-crf","-preset","-pass","-vf","-global_quality"):
            self.assertNotIn(opt,args)

    def test_previous_preferences(self):
        with patch.dict(os.environ,CINE_ANDROID="1"):
            old=copy.deepcopy(self.app.s.cfg)
            old["profile"]="HD"
            del old["profiles"]["Rápido"]
            self.assertEqual("Rápido", self.app.s.settings(copy.deepcopy(old))["profile"])
            old["profiles"]["HD"]["crf"]=28
            self.assertEqual("HD", self.app.s.settings(old)["profile"])
            self.assertEqual(28,self.app.s.cfg["profiles"]["HD"]["crf"])
            old["id"]="settings"
            old["profile"]="Anime"
            del old["profiles"]["Rápido"]
            self.app.s.save("prefs",old)
            second=Store(self.root)
            self.addCleanup(second.db.close)
            self.assertIn("Rápido", second.cfg["profiles"])
            self.assertEqual("Anime", second.cfg["profile"])

    def test_cpu_recovery(self):
        src=self.root/"test.mp4"
        run(BASE+["-f","lavfi","-i","testsrc2=s=640x360:d=1","-c:v","libx264","-threads","1",src])
        old=src.read_bytes()
        m=self.app.s.register(probe(src))
        q=self.app.q
        with patch.dict(capabilities(),android_avc="deliberately-missing"):
            q.prepare([m["id"]], self.c, True)
        job=next(iter(q.jobs.values()))
        job.update(status="running",log="",progress={})
        self.assertEqual("MediaCodec",job["plan"]["engine"])
        q.live[job["id"]]=None
        q.process(job)
        self.assertEqual("done",job["status"],job.get("error"))
        self.assertIn("Reintento por CPU",job["log"])
        self.assertEqual("CPU · x264",job["plan"]["engine"])
        self.assertEqual(len(job["outputs"]),1)
        self.assertEqual(src.read_bytes(),old)
        self.assertEqual(self.app.s.get(job["outputs"][0])["video"]["codec"],"h264")
