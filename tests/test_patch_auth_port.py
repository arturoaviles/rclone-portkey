import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path


MODULE = Path(__file__).resolve().parents[1] / 'scripts' / 'patch_auth_port.py'
spec = importlib.util.spec_from_file_location('patch_auth_port', MODULE)
patch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patch)


SOURCE = '''package oauthutil
import (
    "net"
    "net/url"
    "strconv"
    "fmt"
    "github.com/rclone/rclone/fs/config/configmap"
)
var (
\t// templateString is the template used in the authorization webserver
    templateString string
)
const (
    RedirectURL = "http://127.0.0.1:53682/"
    RedirectLocalhostURL = "http://localhost:53682/"
    RedirectPublicURL = "http://localhost.rclone.org:53682/"
    bindAddress = "127.0.0.1:53682"
)
var OpenURL = open.Start
func (conf *Config) MakeOauth2Config() *oauth2.Config {
 return &oauth2.Config{
  RedirectURL:  conf.RedirectURL,
 }
}
func logRedirectNotice(oauthConfig *Config) {
  fs.Logf(nil, "Make sure your Redirect URL is set to %q in your custom config.\\n", oauthConfig.RedirectURL)
}
func configSetup(ctx context.Context, id, name string, m configmap.Mapper, oauthConfig *Config, opt *Options) (code string, pkceVerifier string, err error) {
\tauthorizeNoAutoBrowserValue, ok := m.Get(config.ConfigAuthNoBrowser)
 authURL, state := "", ""
 server := newAuthServer(opt, bindAddress, state, authURL)
 _ = server
 authURL = "http://" + bindAddress + "/auth?state=" + state
 _ = authorizeNoAutoBrowserValue
 _ = ok
 return "", "", nil
}
'''


# rclone v1.69.1 through v1.75.x: configSetup returns only (string, error).
LEGACY_SOURCE = SOURCE.replace(
    '(code string, pkceVerifier string, err error) {',
    '(string, error) {',
).replace(' return "", "", nil\n', ' return "", nil\n')


class PatcherTest(unittest.TestCase):
    def test_patch_and_gofmt(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'oauthutil.go'
            path.write_text(SOURCE)
            result = subprocess.run(['python3', str(MODULE), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            subprocess.run(['gofmt', '-w', str(path)], check=True)
            content = path.read_text()
            self.assertIn('flags.IntP("auth-port"', content)
            self.assertIn('portkeyRedirectURL(conf.RedirectURL)', content)
            self.assertIn('newAuthServer(opt, authBindAddress', content)
            self.assertIn('return "", "", fmt.Errorf("invalid --auth-port', content)
            # A second run must never silently double-patch.
            second = subprocess.run(['python3', str(MODULE), str(path)], capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)

    def test_patch_matches_legacy_config_setup_results(self):
        self.assertNotEqual(LEGACY_SOURCE, SOURCE)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'oauthutil.go'
            path.write_text(LEGACY_SOURCE)
            result = subprocess.run(['python3', str(MODULE), str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            subprocess.run(['gofmt', '-w', str(path)], check=True)
            content = path.read_text()
            self.assertIn('\t\treturn "", fmt.Errorf("invalid --auth-port', content)
            self.assertNotIn('return "", "", fmt.Errorf', content)

    def test_unexpected_config_setup_results_fail(self):
        source = SOURCE.replace('(code string, pkceVerifier string, err error) {', '(code []byte, err error) {')
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'oauthutil.go'
            path.write_text(source)
            result = subprocess.run(['python3', str(MODULE), str(path)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unsupported configSetup result', result.stderr)
            self.assertEqual(path.read_text(), source)

    def test_missing_anchor_fails(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'oauthutil.go'
            path.write_text('package oauthutil\n')
            result = subprocess.run(['python3', str(MODULE), str(path)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_text(), 'package oauthutil\n')


if __name__ == '__main__':
    unittest.main()
