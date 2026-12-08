"""Optional native distribution for the signed portable catalog.

No installer, network request or signing operation runs during rendering.
Metadata is validated here; exact published artifacts are verified separately
with the signed manifests before a ready deployment.
"""
import html,json,re,shlex
from pathlib import Path
from urllib.parse import quote

FINGERPRINT="69D0E9D83699F96AB986B06F3C24F85D892A517E"
SITE="https://framebridge.betancourt.one"
PROFILES=(
    ("debian13-amd64-py313","Debian 13","System Python 3.13"),
    ("ubuntu24.04-amd64-py312","Ubuntu 24.04","System Python 3.12"),
    ("mint22-amd64-py312","Linux Mint 22.x","System Python 3.12"),
)
E=lambda s:html.escape(str(s),quote=True)

def require(ok,message):
    if not ok:raise ValueError(message)

def validate(meta,native):
    require(meta.get("state")=="ready" and meta.get("package_mode")=="portable","Native addendum requires a ready portable release")
    require(isinstance(native,dict) and type(native.get("schema")) is int and native["schema"]==1 and native.get("state")=="ready","Native catalog state mismatch")
    version=native.get("version","")
    pattern=r"(\d+)\.(\d+)\.(\d+)\+fbterm\.([1-9]\d*)"
    match=re.fullmatch(pattern,version)
    portable=re.fullmatch(pattern,meta.get("version",""))
    require(match is not None and portable is not None,"Unsupported release version")
    require(tuple(map(int,match.groups())) <= tuple(map(int,portable.groups())),"Native release must not be newer than the portable stable release")
    prefix="/downloads/fbterm"+match.group(4)+"/"
    require(meta.get("site_url")==SITE and meta.get("signing_fingerprint")==FINGERPRINT and native.get("signing_fingerprint")==FINGERPRINT,"Native signing identity mismatch")
    require(native.get("distribution_mode")=="optional-native-direct-download" and native.get("universal_recommended") is True and native.get("stable_apt_unchanged") is True,"Native packages must remain separate from stable APT")
    require(native.get("checksums_url")==prefix+"SHA256SUMS-native" and native.get("checksums_signature_url")==prefix+"SHA256SUMS-native.asc","Native checksums must be separate")
    def asset(p,name):
        require(isinstance(p,dict),"Native asset metadata missing")
        require(p.get("filename")==name and p.get("url")==prefix+name and p.get("signature_url")==prefix+name+".asc","Native artifact name or URL mismatch")
        require(type(p.get("size_bytes")) is int and p["size_bytes"]>0,"Native artifact size missing")
        require(isinstance(p.get("sha256"),str) and re.fullmatch(r"[0-9a-f]{64}",p["sha256"]),"Native artifact digest missing")
    profiles=native.get("profiles")
    require(isinstance(profiles,list) and len(profiles)==3,"Exactly three native profiles required")
    by_id={p.get("profile_id"):p for p in profiles if isinstance(p,dict)}
    require(len(by_id)==3 and set(by_id)=={i[0] for i in PROFILES},"Unexpected or duplicate native profile")
    for identity,label,runtime in PROFILES:
        p=by_id[identity]
        require((p.get("label"),p.get("runtime"),p.get("architecture"))==(label,runtime,"amd64"),"Native profile does not match distribution")
        asset(p,"FrameBridge-"+version+"-"+identity+".deb")
    asset(native.get("source"),"FrameBridge-"+version+"-native-source.tar.gz")
    asset(native.get("source_manifest"),"FrameBridge-"+version+"-native-source-manifest.json")
    existing=meta.get("profiles",[])+[meta.get("source",{}),meta.get("source_manifest",{})]
    new=profiles+[native["source"],native["source_manifest"]]
    require(not ({p.get("filename") for p in existing}&{p["filename"] for p in new}),"Native and portable filenames overlap")
    require(not ({p.get("sha256") for p in existing}&{p["sha256"] for p in new}),"Native and portable digests overlap")
    require(len({p["sha256"] for p in new})==len(new),"Native digests must be distinct")
    return [by_id[i[0]] for i in PROFILES]

def load(meta,directory):
    """A configured ready catalog must exist and match the current version."""
    name=meta.get("native_catalog_file")
    if name is None:return None
    require(name=="native-release.json","Invalid native catalog filename")
    if meta.get("state")!="ready":return None
    p=Path(directory)/name
    require(p.is_file(),"Configured native catalog missing; refusing portable-only regeneration")
    value=json.loads(p.read_text(encoding="utf-8"))
    validate(meta,value)
    return value

def install_commands(meta,native):
    profiles=validate(meta,native)
    v=native["version"]
    base=SITE+native["checksums_url"].rsplit("/",1)[0]
    lines=[
        "# Bash. Install ca-certificates, curl and gnupg first if needed.",
        "(",
        "  set -euo pipefail",
        "  test \"$(dpkg --print-architecture)\" = amd64",
        "  . /etc/os-release",
        "  case \"$ID:$VERSION_ID\" in",
        "    debian:13) file="+shlex.quote(profiles[0]["filename"])+"; profile=debian13-amd64-py313 ;;",
        "    ubuntu:24.04) file="+shlex.quote(profiles[1]["filename"])+"; profile=ubuntu24.04-amd64-py312 ;;",
        "    linuxmint:22|linuxmint:22.*) file="+shlex.quote(profiles[2]["filename"])+"; profile=mint22-amd64-py312 ;;",
        "    *) printf '%s\\n' 'Unsupported native distribution.' >&2; exit 1 ;;",
        "  esac",
        "  base="+shlex.quote(base),
        "  work=$(mktemp -d ./framebridge-native-verified.XXXXXXXX)",
        "  cd \"$work\"",
        "  curl -fsSL "+shlex.quote(SITE+meta["signing_key_url"])+" -o framebridge-stable-archive.gpg",
        "  curl -fsSL \"$base/SHA256SUMS-native\" -o SHA256SUMS-native",
        "  curl -fsSL \"$base/SHA256SUMS-native.asc\" -o SHA256SUMS-native.asc",
        "  curl -fsSL \"$base/$file\" -o \"$file\"",
        "  curl -fsSL \"$base/$file.asc\" -o \"$file.asc\"",
        "  info=\"$(gpg --batch --show-keys --with-colons framebridge-stable-archive.gpg 2>/dev/null)\"",
        "  test \"$(printf '%s\\n' \"$info\" | awk -F: '$1==\"pub\"{n++} END{print n+0}')\" = 1",
        "  test \"$(printf '%s\\n' \"$info\" | awk -F: '$1==\"fpr\"{print $10;exit}')\" = "+shlex.quote(FINGERPRINT),
        "  gpgv --keyring \"$PWD/framebridge-stable-archive.gpg\" SHA256SUMS-native.asc SHA256SUMS-native",
        "  awk -v target=\"$file\" '$2==target {print; n++} END{if(n!=1)exit 1}' SHA256SUMS-native | sha256sum -c -",
        "  gpgv --keyring \"$PWD/framebridge-stable-archive.gpg\" \"$file.asc\" \"$file\"",
        "  printf '%s\\n' 'Verified native package. Use the cold-maintenance procedure before installation.'",
        "  # For an existing installation, do not proceed while FrameBridge is active.",
        "  # The stable APT channel serves the universal variant, not these native bytes.",
        "  # Same-version variant changes need an explicit reviewed cold reinstall.",
        "  installed=$(dpkg-query -W -f='"+chr(36)+"{Version}' framebridge-original-expanded 2>/dev/null || true)",
        "  if [ -n \"$installed\" ] && ! dpkg --compare-versions \"$installed\" lt "+shlex.quote(v)+"; then",
        "    printf '%s\\n' 'Existing equal/newer version: do not switch or downgrade using this example.' >&2",
        "    exit 1",
        "  fi",
        "  sudo apt install --no-remove \"./$file\"",
        "  python3 -c 'import json,sys; p=json.load(open(\"/usr/lib/framebridge-expanded/release-profile.json\")); assert p[\"profile_id\"]==sys.argv[1] and p[\"package_version\"]==sys.argv[2], \"Installed variant does not match\"; print(\"Native profile verified:\",p[\"profile_id\"])' \"$profile\" "+shlex.quote(v),
        ")",
    ]
    return "\n".join(lines)

def section(meta,native):
    profiles=validate(meta,native)
    version=native["version"]
    checks=native["checksums_url"]; sig=native["checksums_signature_url"]
    mirror="https://github.com/gerabh1128/framebridge/releases/tag/v"+quote(version,safe=".")
    parts=['<article class="prose" id="native-packages"><h2>Optional signed native packages — '+E(version)+'</h2><p>These are the separately versioned native release; the recommended universal stable release is '+E(meta["version"])+'. Do not downgrade an installed newer version. These smaller amd64 DEBs use the distribution’s system Python. Choose only the matching package. The universal DEB and stable APT channel remain the recommended default. Native and portable variants share one package identity: switching variants is a deliberate cold-maintenance operation, not a normal upgrade or a second installation. Do not add native variants to the stable portable APT index.</p><p><a href="'+E(mirror)+'">GitHub release mirror</a> · <a href="/assets/native-release.json">Native release metadata</a></p></article><div class="profiles">']
    for p in profiles:
        parts.append('<section class="profile-card" id="'+E(p["profile_id"])+'"><p class="section-label">amd64 · '+E(p["runtime"])+'</p><h2>'+E(p["label"])+'</h2><p class="hash">SHA-256: '+E(p["sha256"])+'</p><p>'+E(p["filename"])+' · '+format(p["size_bytes"],",")+' bytes</p><div class="actions"><a class="button primary" href="'+E(p["url"])+'" download>Download .deb</a><a class="button" href="'+E(p["signature_url"])+'">Package signature</a></div></section>')
    parts.append('</div><article class="prose"><h2>Verify and install a native DEB</h2><p>Before updating an existing installation, review jobs and detached effects, back up profiles and stop affected services and supervisors normally. Use an independent terminal. Follow the <a href="/docs/">command guide</a> and <a href="https://github.com/gerabh1128/framebridge/blob/main/docs/PACKAGE-MAINTENANCE.md">cold package maintenance guide</a>.</p><p><a href="'+E(checks)+'">Native SHA256SUMS</a> · <a href="'+E(sig)+'">Checksum signature</a> · <a href="'+E(meta["signing_key_url"])+'">Official archive key</a></p><p>The native examples select the matching amd64 distribution. Use Bash; install <code>ca-certificates curl gnupg</code> if needed. Do not use the normal install command to switch an already installed same-version variant. The stable APT origin publishes the universal package; if you elect to keep the native variant, review your enabled sources and future update candidates before maintenance.</p><div class="codebox"><pre><code>'+E(install_commands(meta,native))+'</code></pre></div>')
    s=native["source"];m=native["source_manifest"]
    original="FrameBridge-"+version+"-source.tar.gz"
    parts.append('<h2>Native corresponding source</h2><p><a href="'+E(s["url"])+'">Native source archive</a> · <a href="'+E(s["signature_url"])+'">Source signature</a> · <a href="'+E(m["url"])+'">Native source manifest</a> · <a href="'+E(m["signature_url"])+'">Manifest signature</a>. The source notice inside the native DEBs names <code>'+E(original)+'</code> with SHA-256 <code>'+E(s["sha256"])+'</code>. Obtain the native file linked here; the public portable file with that original name has a different digest. After verification, copy the native source and manifest into a new directory under the original offline builder names <code>'+E(original)+'</code> and <code>SOURCE-ARCHIVE-MANIFEST.json</code>. Do not replace portable source files.</p>')
    if version=="0.3.9+fbterm.18":
        parts.append('<p>Native QA: cold installation, reboot, live-replacement refusal, cold reinstall, signed .15 rollback, .18 recovery and verified local FBTERM receipts passed on Debian 13, Ubuntu 24.04 and Linux Mint 22.3. The informational GTK menu passed on Mint X11. No new full graphical Debian/Ubuntu certification or external ChatGPT connection test is claimed.</p>')
    parts.append('</article>')
    return ''.join(parts)

def replace_once(body,old,new):
    require(body.count(old)==1,"Portable renderer changed; review the native insertion point")
    return body.replace(old,new,1)

def decorate_download(meta,body,native):
    if native is None:return body
    validate(meta,native)
    body=replace_once(body,"<h1>One Linux package.</h1>","<h1>Choose your Linux package.</h1>")
    body=replace_once(body,"Debian 13, Ubuntu 24.04 and Linux Mint 22.x — one amd64 binary and one signed APT channel.","Debian 13, Ubuntu 24.04 and Linux Mint 22.x — a recommended universal package, optional native packages and one signed stable APT channel.")
    body=replace_once(body,"<h2>FrameBridge for Linux</h2>","<h2>Universal Linux package (recommended)</h2>")
    anchor='</section></div><article class="prose"><h2>Verify and install</h2>'
    return replace_once(body,anchor,'</section></div>'+section(meta,native)+'<article class="prose"><h2>Verify and install the universal package</h2>')

def decorate_announcement(meta,body,native):
    if native is None:return body
    validate(meta,native)
    body=replace_once(body," — signed portable Linux release"," — signed Linux release")
    body=replace_once(body,"One amd64 DEB and a permanent signed APT channel for Debian 13, Ubuntu 24.04 and Linux Mint 22.x.","Recommended universal amd64 DEB and permanent signed APT channel, plus optional native packages ("+E(native["version"])+") for Debian 13, Ubuntu 24.04 and Linux Mint 22.x.")
    return replace_once(body,'<p><a href="/download/">Download and verify</a></p></aside>','<p><a href="/download/">Download and verify</a> · <a href="/download/#native-packages">Native packages</a></p></aside>')
