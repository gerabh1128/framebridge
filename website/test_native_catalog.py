"""Tests for the optional native addendum and unchanged portable catalog."""
import copy,json,runpy,subprocess,tempfile,unittest
from pathlib import Path
from html.parser import HTMLParser
BASE=Path(__file__).resolve().parent
N=runpy.run_path(str(BASE/"native_catalog.py"))
C=runpy.run_path(str(BASE/"release_catalog.py"))
def fixture():
    return json.loads((BASE/"release.json").read_text()),json.loads((BASE/"native-release.json").read_text())
class Links(HTMLParser):
    def __init__(self):super().__init__();self.href=[];self.ids=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and "href" in a:self.href.append(a["href"])
        if "id" in a:self.ids.append(a["id"])
class NativeCatalog(unittest.TestCase):
    def test_exact_catalog(self):
        m,n=fixture()
        C["validate"](m,True)
        self.assertEqual(len(N["validate"](m,n)),3)
        self.assertEqual(N["load"](m,BASE),n)
    def test_render_links_and_preserve_portable(self):
        m,n=fixture()
        portable=C["download"](m)
        dual=N["decorate_download"](m,portable,n)
        parser=Links();parser.feed(dual)
        for p in n["profiles"]+[n["source"],n["source_manifest"]]:
            self.assertEqual(parser.href.count(p["url"]),1)
            self.assertEqual(parser.href.count(p["signature_url"]),1)
        self.assertEqual(parser.href.count(n["checksums_url"]),1)
        self.assertEqual(parser.href.count(n["checksums_signature_url"]),1)
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertIn("native-packages",parser.ids)
        self.assertIn(C["code"](C["portable_install_commands"](m)),dual)
        self.assertIn("sudo apt install --only-upgrade framebridge-original-expanded",dual)
        self.assertIn(n["source"]["sha256"],dual)
    def test_portable_only_unchanged(self):
        m,n=fixture();m.pop("native_catalog_file")
        body=C["download"](m)
        self.assertIsNone(N["load"](m,BASE))
        self.assertEqual(N["decorate_download"](m,body,None),body)
    def test_preparation_no_native_links(self):
        m,n=fixture();m["state"]="preparing"
        self.assertIsNone(N["load"](m,BASE))
        self.assertNotIn("SHA256SUMS-native",N["decorate_download"](m,C["download"](m),None))
    def test_fail_closed_missing_or_bad_catalog(self):
        m,n=fixture()
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):N["load"](m,td)
            n["version"]="0.3.9+fbterm.999"
            (Path(td)/"native-release.json").write_text(json.dumps(n))
            with self.assertRaises(ValueError):N["load"](m,td)
        m["native_catalog_file"]="../native-release.json"
        with self.assertRaises(ValueError):N["load"](m,BASE)
    def test_independent_native_release(self):
        m,n=fixture(); self.assertEqual(m["version"],"0.3.9+fbterm.19"); self.assertEqual(n["version"],"0.3.9+fbterm.18")
        self.assertEqual(len(N["validate"](m,n)),3)
        self.assertIn("0.3.9+fbterm.18",N["install_commands"](m,n))
        self.assertNotIn("0.3.9+fbterm.19",N["install_commands"](m,n))
    def test_reject_duplicate_profile(self):
        m,n=fixture();n["profiles"][1]=copy.deepcopy(n["profiles"][0])
        with self.assertRaises(ValueError):N["validate"](m,n)
    def test_reject_profile_and_path_drift(self):
        for key,value in [("architecture","arm64"),("runtime","System Python 3.13"),("url","https://invalid.example/file.deb"),("signature_url","/downloads/other.asc"),("size_bytes",True),("sha256","wrong")]:
            m,n=fixture();n["profiles"][1][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):N["validate"](m,n)
    def test_reject_portable_overlap(self):
        m,n=fixture();n["source"]["sha256"]=m["source"]["sha256"]
        with self.assertRaises(ValueError):N["validate"](m,n)
    def test_reject_wrong_signing_or_apt_policy(self):
        for key,value in [("signing_fingerprint","a"*40),("stable_apt_unchanged",False),("checksums_url","/downloads/fbterm18/SHA256SUMS")]:
            m,n=fixture();n[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):N["validate"](m,n)
    def test_install_shell_and_supported_distributions(self):
        m,n=fixture();cmd=N["install_commands"](m,n)
        self.assertEqual(subprocess.run(["bash","-n"],input=cmd,text=True,capture_output=True).returncode,0)
        self.assertIn("set -euo pipefail",cmd)
        self.assertIn(N["FINGERPRINT"],cmd)
        for p in n["profiles"]:self.assertIn(p["filename"],cmd)
        self.assertIn("SHA256SUMS-native.asc",cmd)
        self.assertIn("dpkg --compare-versions",cmd)
        self.assertIn("sudo apt install --no-remove",cmd)
        self.assertIn("/usr/lib/framebridge-expanded/release-profile.json",cmd)
        self.assertNotIn("apt-key",cmd)
    def test_announcement(self):
        m,n=fixture()
        original='<aside> — signed portable Linux release<p>One amd64 DEB and a permanent signed APT channel for Debian 13, Ubuntu 24.04 and Linux Mint 22.x.</p><p><a href="/download/">Download and verify</a></p></aside>'
        self.assertIn('/download/#native-packages',N["decorate_announcement"](m,original,n))
if __name__=="__main__":unittest.main()
