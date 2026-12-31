import sys
import unittest
from unittest.mock import Mock, patch

import play


class StopTest(unittest.TestCase):
    def test_windows_stop(self):
        for key in ("escape", "interrupt", "end"):
            sound = Mock(SND_FILENAME=1, SND_ASYNC=2)
            keys = Mock()
            keys.getwch.return_value = "\x1b"
            keys.kbhit.return_value = key == "escape"
            times = [0, 100] if key == "end" else [0, 0]
            with self.subTest(key=key), patch.dict(sys.modules, winsound=sound, msvcrt=keys), \
                    patch.object(sys, "platform", "win32"), patch.object(sys, "stdin", Mock()), \
                    patch.object(play.wave, "open") as wav, \
                    patch.object(play.time, "monotonic", side_effect=times), \
                    patch.object(play.time, "sleep", side_effect=KeyboardInterrupt):
                stream = wav.return_value.__enter__.return_value
                stream.getnframes.return_value = 44100
                stream.getframerate.return_value = 44100
                if key == "interrupt":
                    with self.assertRaises(KeyboardInterrupt):
                        play.play("test.wav")
                else:
                    play.play("test.wav")
                sound.PlaySound.assert_any_call("test.wav", 3)
                sound.PlaySound.assert_called_with(None, 0)
