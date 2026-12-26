"""python -m unittest test_poem_qwen"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import poem_qwen as q


class TestPoem(unittest.TestCase):
    def test_select_qwen_defaults(self):
        import io
        response = {"choices":[{"message":{"content":"A dark river bends around the small golden island at dusk."}}]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(q, "ROOT", Path(tmp)), \
             patch.dict(q.os.environ, {"LM_API_TOKEN":"test-token"}, clear=True), \
             patch.object(q, "urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as send, \
             patch("sys.argv", ["poem_qwen.py", "--prompts-only"]):
            (Path(tmp)/"poem.txt").write_text("Закат", encoding="utf-8")
            q.main()
            send.assert_called_once()
            req = send.call_args.args[0]
            self.assertEqual(req.full_url, "http://192.168.1.71:1234/v1/chat/completions")
            self.assertEqual(req.get_header("Authorization"), "Bearer test-token")
            self.assertEqual(json.loads(req.data)["model"], "qwen/qwen3.5-9b")

    def test_discovery(self):
        with patch.object(q, "api", side_effect=[RuntimeError("refused"),
                {"data":[{"id":"qwen3"}]}, {"data":[]}]) as api:
            self.assertEqual(q.discover("auto"), [("http://127.0.0.1:8005/v1","qwen3")])
            self.assertTrue(all(c.kwargs["probe"] for c in api.call_args_list))

    def test_refused(self):
        with patch.object(q, "urlopen", side_effect=q.URLError("WinError 10061")):
            with self.assertRaisesRegex(RuntimeError, "1234/v1/models"):
                q.detect("http://127.0.0.1:1234/v1")

    def test_sequence(self):
        rows = q.plan(q.ROOT/"poem.txt")
        self.assertEqual(len(rows), 84)
        self.assertEqual([r["method"] for r in rows],list(range(1,11))*8+[1,2,3,4])
        self.assertEqual(len(set(r["instruction"] for r in rows)),10)

    def test_checkpoint_and_barrier(self):
        events = []
        def fake_api(base, route, data=None):
            if route == "/models":
                return {"data":[{"id":"qwen3"}]}
            line = json.loads(data["messages"][1]["content"].splitlines()[0])["целевая строка"]
            events.append(line)
            if len(events)==2:
                raise InterruptedError("stop")
            return {"choices":[{"message":{"content":"<think>скрыто</think>A quiet lake with a silver fish beneath a single golden leaf."}}]}

        def fake_comfy(client, route, data=None, **kwargs):
            if route=="/prompt":
                events.append("render")
                graph=json.loads(data)["prompt"]
                self.assertEqual(graph["92:102"]["inputs"]["steps"],6)
                self.assertEqual(graph["poem_scale"]["inputs"]["width"],300)
                self.assertEqual(graph["poem_scale"]["inputs"]["height"],400)
                self.assertNotIn("think",graph["92:109"]["inputs"]["text"])
                return {"prompt_id":"id"}
            if route.startswith("/history"):
                return {"id":{"outputs":{"94":{"images":[dict(filename="out.png",subfolder="",type="output")]}}}}
            self.assertTrue(route.startswith("/view"))
            return b"fixture"

        with tempfile.TemporaryDirectory() as tmp, patch.object(q,"ROOT",Path(tmp)), \
             patch.object(q,"api",fake_api), patch.object(q.Print,"request",fake_comfy):
            src = Path(tmp)/"poem.txt"
            src.write_text("# Часть\nВода\n\nСвет\nЛист",encoding="utf-8-sig")
            def call(*args):
                with patch("sys.argv",["poem_qwen.py",*args]):
                    q.main()
            with self.assertRaises(KeyboardInterrupt), patch.object(q.time,"sleep",side_effect=KeyboardInterrupt):
                call(str(src))
            out=next((Path(tmp)/"results").iterdir())
            self.assertEqual(events,["Вода","Свет"])
            with self.assertRaises(ValueError):
                call("--resume",str(out),"--render-only")
            call("--resume",str(out))
            call("--resume",str(out),"--render-only")
            self.assertEqual(events,["Вода","Свет","Свет","Лист"]+["render"]*3)
            self.assertEqual((out/"index.html").read_text(encoding="utf-8").count("<img"),3)


if __name__=="__main__":
    unittest.main()
