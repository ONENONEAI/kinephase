"""Public WSGI contract for access to the KinePhase package."""

import hashlib
import io
import tempfile
import unittest
import zipfile
from html.parser import HTMLParser
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode
from wsgiref.headers import Headers
from wsgiref.util import setup_testing_defaults

from portal import VERSION, create_app


def skill_header(version):
    return f'---\nname: kinephase\nmetadata:\n  version: "{version}"\n---\n'


class HiddenFields(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "hidden":
            self.fields[attrs.get("name")] = attrs.get("value")


def request(app, path, form=None, cookie=""):
    env = {}
    setup_testing_defaults(env)
    env["PATH_INFO"] = path
    if cookie:
        env["HTTP_COOKIE"] = cookie
    if form is not None:
        payload = urlencode(form).encode("ascii")
        env["REQUEST_METHOD"] = "POST"
        env["CONTENT_TYPE"] = "application/x-www-form-urlencoded"
        env["CONTENT_LENGTH"] = str(len(payload))
        env["wsgi.input"] = io.BytesIO(payload)
    body = io.BytesIO()

    code, response_headers = None, None

    def start_response(status, headers, exc_info=None):
        nonlocal code, response_headers
        code = int(status.split()[0])
        response_headers = Headers(headers)
        return body.write

    response = app(env, start_response)
    try:
        for chunk in response:
            body.write(chunk)
    finally:
        if hasattr(response, "close"):
            response.close()
    return code, response_headers, body.getvalue()


class PortalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.package = Path(tmp.name) / "kinephase.zip"
        terms = Path(__file__).with_name("KINEPHASE-TERMS.txt").read_bytes()
        with zipfile.ZipFile(self.package, "w") as archive:
            archive.writestr("kinephase/SKILL.md", skill_header(VERSION))
            archive.writestr("kinephase/LICENSE", terms)
        self.data = self.package.read_bytes()
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.app = create_app(package=self.package, sha256=self.digest)

    def consent_form(self):
        status, headers, page = request(self.app, "/")
        self.assertEqual(status, 200)
        parser = HiddenFields()
        parser.feed(page.decode("utf-8"))
        parser.close()
        self.assertIn(f"v{VERSION}", page.decode("utf-8"))
        terms = request(self.app, "/terms")[2]
        self.assertIn(terms.decode("utf-8").splitlines()[1], page.decode("utf-8").split("<label>")[1])
        self.assertEqual(parser.fields["terms"], hashlib.sha256(terms).hexdigest())
        for name in ("token", "terms"):
            self.assertTrue(parser.fields.get(name))
        cookies = SimpleCookie()
        for header in headers.get_all("Set-Cookie"):
            cookies.load(header)
        self.assertTrue(cookies)
        cookie = "; ".join(f"{c.key}={c.coded_value}" for c in cookies.values())
        return dict(parser.fields, agree="yes"), cookie

    def assert_denied(self, response):
        self.assertNotIn(response[0], range(200, 300))

    def test_agreement_returns_exact_package(self):
        form, cookie = self.consent_form()
        status, headers, data = request(self.app, "/download", form, cookie)
        self.assertEqual(status, 200)
        self.assertEqual(data, self.data)
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertIn(f"kinephase-{VERSION}.zip", headers["Content-Disposition"])
        self.assert_denied(request(self.app, "/download", form, cookie))

    def test_expiration(self):
        with patch("portal.time.monotonic", return_value=100):
            form, cookie = self.consent_form()
        with patch("portal.time.monotonic", return_value=1001):
            self.assert_denied(request(self.app, "/download", form, cookie))

    def test_wrong_or_ambiguous_consent(self):
        for value in ("no", "", "yes&agree=no"):
            form, cookie = self.consent_form()
            form["agree"] = value
            self.assert_denied(request(self.app, "/download", form, cookie))

    def test_requires_agreement_and_matching_form(self):
        for field in ("agree", "terms", "token", "cookie"):
            with self.subTest(field=field):
                form, cookie = self.consent_form()
                if field == "agree":
                    del form[field]
                elif field == "cookie":
                    cookie = "; ".join(f"{key}=invalid" for key in SimpleCookie(cookie))
                else:
                    form[field] = "invalid"
                self.assert_denied(request(self.app, "/download", form, cookie))

    def test_direct_access_is_denied(self):
        for path in ("/download", "/kinephase.zip", "/unlisted", "/../portal.py", "/SKILL.md"):
            with self.subTest(path=path):
                self.assert_denied(request(self.app, path))

    def test_disabled_by_default(self):
        disabled = create_app()
        status, _, body = request(disabled, "/")
        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        releases = "https://github.com/ONENONEAI/kinephase/releases"
        release = f"{releases}/latest/download/kinephase.zip"
        readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
        self.assertIn(f'href="{release}"', page)
        self.assertIn(release, readme)
        self.assertIn(f"{releases}/download/v{VERSION}/kinephase.zip", readme)
        self.assertIn("首次使用", page)
        self.assertNotIn("下载暂未开放", page)
        form, cookie = self.consent_form()
        self.assert_denied(request(disabled, "/download", form, cookie))

    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            create_app(package=self.package, sha256="0" * 64)
        with self.assertRaises(ValueError):
            create_app(package=self.package.with_name("missing.zip"), sha256=self.digest)

    def test_terms_must_match_even_when_digest_is_valid(self):
        with zipfile.ZipFile(self.package, "w") as z:
            z.writestr("kinephase/SKILL.md", skill_header(VERSION))
            z.writestr("kinephase/LICENSE", "other terms")
        digest = hashlib.sha256(self.package.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "identical terms"):
            create_app(self.package, digest)

    def test_other_skill_version_with_current_terms_is_rejected(self):
        with zipfile.ZipFile(self.package, "w") as z:
            z.writestr("kinephase/SKILL.md", skill_header("0.0.0") + skill_header(VERSION))
            z.writestr("kinephase/LICENSE", request(self.app, "/terms")[2])
        digest = hashlib.sha256(self.package.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Wrong skill version"):
            create_app(self.package, digest)


if __name__ == "__main__":
    unittest.main()
