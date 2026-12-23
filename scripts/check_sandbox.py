"""Exercise the optional macOS coding sandbox with synthetic source."""

from agora.coding import Path, asyncio, run_tests, tempfile

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "test_sample.py").write_text("""import unittest,os,socket
class Test(unittest.TestCase):
 def test_boundary(self):
  with self.assertRaises(PermissionError): open("new","w")
  with self.assertRaises(PermissionError): open("/etc/hosts")
  with socket.socket() as sock:
   with self.assertRaises(PermissionError): sock.connect(("127.0.0.1",1))
 def test_example(self): self.assertEqual(4,2+2)
""")
    output = asyncio.run(run_tests(d))
    print(output)
    assert "Ran 2 tests" in output and "OK" in output
