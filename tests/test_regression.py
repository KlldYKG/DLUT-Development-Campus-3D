from pathlib import Path
import sys, json, tempfile, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import kb_batch as kb
from kb_routes import LINKS,WALKS,split_route,check_walk


class Regression(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.frames=self.base/"frames"
        (self.base/"KB-Campus.blend").write_bytes(b"test")
        self.shots=self.base/"shots.json"
        self.shots.write_text(json.dumps(dict(fps=30,total_frames=1,shots=[
            dict(id="S01",start=1,end=1,frames=1)])))

    def test_changed_inputs(self):
        kb.batch(self.base,self.frames,{"scale":100})
        with self.assertRaises(ValueError):
            kb.batch(self.base,self.frames,{"scale":25})
        self.shots.write_text("changed")
        with self.assertRaises(ValueError):
            kb.batch(self.base,self.frames,{"scale":100})

    def test_model(self):
        kb.batch(self.base,self.frames,{})
        (self.base/"KB-Campus.blend").write_bytes(b"other")
        with self.assertRaises(ValueError):
            kb.batch(self.base,self.frames,{})

    def test_unmarked(self):
        self.frames.mkdir()
        (self.frames/"foreign.png").touch()
        with self.assertRaises(ValueError):
            kb.batch(self.base,self.frames,{})

    def test_frame_damage(self):
        path=self.base/"p.png"
        path.write_bytes(b"ok")
        path.with_suffix(".sha256").write_text(kb.receipt(path,"a"))
        self.assertTrue(kb.verified(path,"a"))
        path.write_bytes(b"bad")
        self.assertFalse(kb.verified(path,"a"))

    def test_timeline(self):
        meta=kb.timeline(self.base)
        meta["shots"][0]["start"]=2
        self.shots.write_text(json.dumps(meta))
        with self.assertRaises(ValueError):
            kb.timeline(self.base)

    def test_links(self):
        for rid in LINKS:
            pts=list(range(10))
            road,steps=split_route(rid,pts)
            if road:
                self.assertEqual(road[-1],steps[0],rid)
            self.assertEqual(road[:-1]+steps,pts,rid)
        with self.assertRaises(ValueError):
            split_route(1381503844,[1,2])

    def test_paths(self):
        for walk in WALKS:
            check_walk(walk)
        with self.assertRaisesRegex(ValueError,"Q01"):
            check_walk(dict(WALKS[0],line=[[0,0],[0,0]]))
